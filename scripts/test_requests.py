"""数据驱动接口测试入口。

用例定义在 data/my_interface.xlsx 中，新增接口只需在 Excel 新增一行，
无需修改代码；执行逻辑统一在 utils/request_util.py 的 ApiExecutor 中。
"""
import allure
import pytest

from utils.allure_util import allure_info
from utils.excel import read_excel
from utils.request_util import ApiExecutor

case_list = read_excel("Sheet1")


@allure.epic("AI智能作业批改系统")
class TestAuth:
    @pytest.mark.parametrize("case", case_list, ids=lambda c: c["title"])
    def test_case(self, case, context):
        allure_info(case)
        ApiExecutor(context).execute(case)
