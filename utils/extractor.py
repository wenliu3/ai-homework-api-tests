import json
import logging

import pymysql
from jsonpath_ng import parse

logger = logging.getLogger(__name__)


def json_extractor(response, json_str, context, case_id=""):
    """按 JSONPath 表达式从响应中提取变量存入 context。

    例：jsonExData = {"token": "$..token"}
    提取到的变量可在后续用例的模板中用 {{token}} 引用。
    """
    # Excel 里可能录入中文引号，统一替换为英文引号
    cleaned = json_str.replace("“", '"').replace("”", '"')
    extracted = []
    for key, expr in json.loads(cleaned).items():
        matches = parse(expr).find(response.json())
        if not matches:
            logger.warning("未提取到变量：%s = %s", key, expr)
            continue
        context.set(key, matches[0].value)
        extracted.append(key)

    if extracted:
        prefix = f"[{case_id}] " if case_id else ""
        logger.info("%sJSON提取变量：%s", prefix, "、".join(extracted))


def format_sql_result(rows):
    """根据SQL实际返回的数据自动整理结果。"""

    if not rows:
        return []

    column_count = len(rows[0])

    # 只查询了一个字段
    if column_count == 1:
        column_name = next(iter(rows[0]))
        values = [row[column_name] for row in rows]

        return values
    # 查询了多个字段
    records = [dict(row) for row in rows]

    return records


def sql_extractor(sql_ex_data, context, case_id=""):
    """执行Excel的sqlExData提取规则。"""

    if not sql_ex_data:
        return

    # 延迟导入，避免 config 与 extractor 循环依赖
    from config import DB_CONFIG

    # Excel 里可能录入中文引号，统一替换为英文引号
    extract_rules = json.loads(sql_ex_data.replace("“", '"').replace("”", '"'))

    connection = pymysql.connect(
        **DB_CONFIG,
    )

    try:
        with connection.cursor() as cursor:
            extracted = []
            for variable_name, sql in extract_rules.items():
                cursor.execute(sql)
                rows = cursor.fetchall()

                value = format_sql_result(rows)

                context.set(variable_name, value)

                extracted.append(variable_name)

            if extracted:
                prefix = f"[{case_id}] " if case_id else ""
                logger.info("%sSQL提取变量：%s", prefix, "、".join(extracted))

    finally:
        connection.close()
