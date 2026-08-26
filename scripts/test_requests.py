"""数据驱动接口测试入口。

用例定义在 data/AI智能作业批改系统-接口自动化测试用例.xlsx 的 Sheet1 中，
新增接口只需在 Excel 新增一行，无需修改代码；
执行逻辑统一在 utils/request_util.py 的 ApiExecutor 中。
"""
import allure
import pytest

from utils.allure_util import allure_info
from utils.excel import read_excel
from utils.request_util import ApiExecutor

case_list = read_excel("Sheet1")

case_map = {
    str(case["id"]): case
    for case in case_list
}

if len(case_map) != len(case_list):
    raise ValueError("Excel中存在重复的用例编号")

case_ids = [
    str(case["id"])
    for case in case_list
]

case_names = [
    f"{case['id']}-{case['title']}"
    for case in case_list
]


@allure.epic("AI智能作业批改系统")
class TestApi:
    @pytest.mark.parametrize(
        "case_id",
        case_ids,
        ids=case_names,
    )
    def test_case(self, case_id, context):
        case = case_map[case_id]
        allure_info(case)
        ApiExecutor(context).execute(case)
