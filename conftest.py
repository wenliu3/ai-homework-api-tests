import logging

import pytest

from utils.context import Context
from utils.db_cleanup import cleanup_user_relations
from utils.excel import read_excel
from utils.request_util import ApiExecutor


logger = logging.getLogger(__name__)


@pytest.fixture(scope="session")
def context():
    return Context()


@pytest.fixture(scope="session", autouse=True)
def final_cleanup(context):
    """所有用例结束后执行数据清理。"""

    yield

    # 先清理数据库关联
    for variable_name in ("student_id", "teacher_id"):
        user_id = context.data.get(variable_name)

        if not user_id:
            continue

        try:
            cleanup_user_relations(user_id)

        except Exception as exc:
            logger.warning(
                "关联数据清理失败：%s=%s, error=%s",
                variable_name,
                user_id,
                exc,
            )

    # 再运行teardown中的删除用户接口
    executor = ApiExecutor(context)

    for case in read_excel("teardown"):
        try:
            executor.execute(case)

        except Exception as exc:
            logger.warning(
                "清理失败：%s, error=%s",
                case.get("title"),
                exc,
            )