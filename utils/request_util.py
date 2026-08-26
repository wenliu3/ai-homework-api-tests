"""通用接口用例执行器。

根据 Excel 用例完成：渲染请求参数 → 发送请求 → JSONPath 断言 → 提取变量。
"""
import json
import logging
import random
import re

import allure
import requests
from jinja2 import StrictUndefined, Template

import config
from utils.check_util import check_jsonpath
from utils.extractor import json_extractor, sql_extractor
from utils.file_util import build_files
from utils.grading_util import wait_for_grading
from utils.time_utils import get_assignment_time_vars

logger = logging.getLogger(__name__)


class ApiExecutor:
    """按 Excel 用例执行一次接口调用。"""

    def __init__(self, context, base_url=config.BASE_URL, timeout=15):
        self.context = context
        self.base_url = base_url
        self.timeout = timeout
        self.session = requests.Session()

    def execute(self, case):
        # strip 去掉首尾空白，防止 Excel 里 method 带空格（如 "PATCH "）导致报错
        method = str(case["method"]).strip().upper()
        template_vars = {
            "admin_user": config.ADMIN,
            "admin_password": config.ADMIN_PASSWORD,
            "teacher_user": config.TEACHER,
            "teacher_password": config.TEACHER_PASSWORD,
            # 随机数变量，供创建类用例生成唯一数据，保证可重复执行
            "rand": random.randint(10000, 99999),
            # 创建作业用例的起止时间变量，供 {{start_date}} / {{end_date}} 使用
            **get_assignment_time_vars(),
            **self.context.data,
        }

        # 渲染请求字段：params / data / json / headers 都支持模板变量
        kwargs = {"timeout": self.timeout}
        for field in ("params", "data", "json", "headers"):
            if case.get(field):
                # Excel 里可能录入中文引号，统一替换为英文引号
                text = str(case[field]).replace("“", '"').replace("”", '"')
                # 容错：去掉 JSON 尾随逗号（如 "role": "student", }）
                text = re.sub(r",\s*([}\]])", r"\1", text)
                rendered = Template(text, undefined=StrictUndefined).render(**template_vars)
                try:
                    kwargs[field] = json.loads(rendered)
                except json.JSONDecodeError:
                    # 容错：Excel 多行文本带真实换行，JSON 字符串内允许控制字符
                    kwargs[field] = json.JSONDecoder(strict=False).decode(rendered)

        # 文件参数：Excel 的 files 列有内容时，按 multipart/form-data 上传文件
        # 格式：{"files": ["data/files/check"], "template_file": "data/files/实验模板.docx"}
        # 键名即后端接收文件的参数名，值支持 {{var}} 模板变量
        if case.get("files"):
            text = str(case["files"]).replace("“", '"').replace("”", '"')
            text = re.sub(r",\s*([}\]])", r"\1", text)
            file_config = json.loads(
                Template(text, undefined=StrictUndefined).render(**template_vars)
            )

            if file_config:
                # multipart 请求中普通字段必须放 data，json 与 files 不能同时使用
                if "json" in kwargs:
                    raise ValueError(
                        "文件上传使用 multipart/form-data，普通字段应放 data，"
                        "不能与 json 同时使用：" + str(case.get("title"))
                    )
                kwargs["files"] = build_files(file_config)

        # 渲染 path，支持两种写法：
        # 1) {{var}}：Jinja 渲染，引用 context 变量，如 /api/users/{{id}}
        # 2) {var}：从 params 取值替换，如 /api/users/{user_id} + params {"user_id": "{{id}}"}
        url = self.base_url + Template(
            str(case["path"]), undefined=StrictUndefined
        ).render(**template_vars)
        params = kwargs.get("params") or {}
        query_params = {}
        for key, value in params.items():
            token = "{" + key + "}"
            if token in url:
                url = url.replace(token, str(value))
            else:
                query_params[key] = value
        if query_params:
            kwargs["params"] = query_params
        elif "params" in kwargs:
            kwargs.pop("params")

        try:
            with allure.step(f"{method} {url}"):
                logger.info("请求 %s %s", method, url)
                resp = self.session.request(method, url, **kwargs)
                logger.info("响应内容 %s", resp.text)

                # 断言：有 check 校验 JSONPath，无 check 但有 expected 则校验状态码，都空则跳过
                check, expected = case.get("check"), case.get("expected")
                if check:
                    resp_json = resp.json()
                    matches = check_jsonpath(resp_json, str(check))
                    assert matches and matches[0] == expected, (
                        f"{check} 实际 {matches}，预期 {expected}"
                    )
                elif expected is not None:
                    assert str(expected) in resp.text, (
                        f"响应内容中未找到预期文本：{expected!r}\n响应内容：{resp.text[:500]}"
                    )

                # 提取变量供后续用例使用
                if case.get("jsonExData"):
                    json_extractor(resp, case["jsonExData"], self.context)
                    logger.info("context 变量：%s", self.context.data)

                # 提交作业类用例：jsonExData 声明了 grading_run_id 时，自动等待 AI 批改完成
                if case.get("jsonExData") and "grading_run_id" in str(case["jsonExData"]):
                    run_id = self.context.data.get("grading_run_id")
                    token = self.context.data.get("student_token")
                    if run_id and token:
                        logger.info("检测到批改任务，等待 AI 批改完成：run_id=%s", run_id)
                        wait_for_grading(self.session, self.base_url, run_id, token)

                if case.get("sqlExData"):
                    sql_extractor(case["sqlExData"], self.context)
                    logger.info("context 变量：%s", self.context.data)

                return resp

        finally:
            # 关闭上传文件句柄
            for _, (_, file_obj, _) in kwargs.get("files") or ():
                file_obj.close()
