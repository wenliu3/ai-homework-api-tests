import logging

import pymysql

from config import DB_CONFIG


logger = logging.getLogger(__name__)


def cleanup_user_relations(user_id):
    """清理用户关联数据，不删除用户本人。"""

    user_id = int(user_id)

    connection = pymysql.connect(
        **DB_CONFIG,
        autocommit=False,
    )

    try:
        with connection.cursor() as cursor:
            # 防止误清理超级管理员
            cursor.execute(
                "SELECT role FROM users WHERE id = %s",
                (user_id,),
            )
            user = cursor.fetchone()

            if user is None:
                logger.info(
                    "用户不存在，无需清理：user_id=%s",
                    user_id,
                )
                return

            if user.get("role") == "superadmin":
                raise ValueError("不允许清理超级管理员数据")

            # 删除该学生提交的记录；
            # 或者删除该教师作业、班级下的提交记录
            cursor.execute(
                """
                DELETE FROM submissions
                WHERE student_id = %s
                   OR assignment_id IN (
                       SELECT id
                       FROM assignments
                       WHERE teacher_id = %s
                   )
                   OR class_id IN (
                       SELECT id
                       FROM classes
                       WHERE teacher_id = %s
                   )
                """,
                (user_id, user_id, user_id),
            )
            logger.info(
                "清理 submissions（提交记录）：user_id=%s，删除 %s 行",
                user_id,
                cursor.rowcount,
            )

            # 删除学生加入班级的关系；
            # 或者删除教师名下班级的学生关系
            cursor.execute(
                """
                DELETE FROM class_students
                WHERE student_id = %s
                   OR class_id IN (
                       SELECT id
                       FROM classes
                       WHERE teacher_id = %s
                   )
                """,
                (user_id, user_id),
            )
            logger.info(
                "清理 class_students（班级-学生关系）：user_id=%s，删除 %s 行",
                user_id,
                cursor.rowcount,
            )

            # 如果是教师，删除教师创建的作业
            cursor.execute(
                """
                DELETE FROM assignments
                WHERE teacher_id = %s
                """,
                (user_id,),
            )
            logger.info(
                "清理 assignments（作业）：user_id=%s，删除 %s 行",
                user_id,
                cursor.rowcount,
            )

            # 如果是教师，删除教师创建的班级
            cursor.execute(
                """
                DELETE FROM classes
                WHERE teacher_id = %s
                """,
                (user_id,),
            )
            logger.info(
                "清理 classes（班级）：user_id=%s，删除 %s 行",
                user_id,
                cursor.rowcount,
            )

            # 学生和教师登录后都可能产生RefreshToken
            cursor.execute(
                """
                DELETE FROM refresh_tokens
                WHERE user_id = %s
                """,
                (user_id,),
            )
            logger.info(
                "清理 refresh_tokens（刷新令牌）：user_id=%s，删除 %s 行",
                user_id,
                cursor.rowcount,
            )

        connection.commit()

        logger.info(
            "用户关联数据清理完成：user_id=%s",
            user_id,
        )

    except Exception:
        connection.rollback()
        logger.exception(
            "用户关联数据清理失败：user_id=%s",
            user_id,
        )
        raise

    finally:
        connection.close()
