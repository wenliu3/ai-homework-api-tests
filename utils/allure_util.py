import allure


def allure_info(case):
    case_id = str(case.get("id", ""))
    title = str(case.get("title", ""))
    method = str(case.get("method", "")).upper()
    path = str(case.get("path", ""))
    check = case.get("check")
    expected = case.get("expected")

    allure.dynamic.feature(case.get("feature", "未分类"))
    allure.dynamic.story(case.get("story", "未分类"))
    allure.dynamic.title(f"[{case_id}] {title}")

    allure.dynamic.description(
        f"**用例编号**：`{case_id}`  \n"
        f"**请求接口**：`{method} {path}`  \n"
        f"**校验内容**：`{check} == {expected}`"
    )
