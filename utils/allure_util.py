import allure


def allure_info(case):
    """把用例的 feature / story / title 动态挂载到 Allure 报告。"""
    allure.dynamic.feature(case.get("feature", ""))
    allure.dynamic.story(case.get("story", ""))
    allure.dynamic.title(case.get("title", ""))
