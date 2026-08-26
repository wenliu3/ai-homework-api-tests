"""通用接口用例执行器。

根据 Excel 用例完成：渲染请求参数 → 发送请求 → JSONPath 断言 → 提取变量。
"""
import json
import logging
import random
import re
import time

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

# 需要脱敏的字段名（不区分大小写）
_SENSITIVE_KEYS = (
    "token",
    "authorization",
    "password",
    "refreshtoken",
    "accesstoken",
)


def _mask_sensitive(value):
    """递归脱敏 dict / list 中的敏感字段，避免 Token、密码进入附件。"""
    if isinstance(value, dict):
        masked = {}
        for key, item in value.items():
            if any(s in str(key).lower() for s in _SENSITIVE_KEYS):
                masked[key] = "***"
            else:
                masked[key] = _mask_sensitive(item)
        return masked
    if isinstance(value, list):
        return [_mask_sensitive(item) for item in value]
    return value


def _mask_sensitive_text(text):
    """对纯文本响应做正则脱敏。"""
    pattern = re.compile(
        r'((?:accessToken|refreshToken|token|password|authorization)"?\s*[:=]\s*"?)[^"\s,}]+',
        re.IGNORECASE,
    )
    return pattern.sub(r"\1***", text)


def _truncate(text, limit):
    text = str(text)
    return text if len(text) <= limit else text[: limit - 1] + "…"


class ApiExecutor:
    """按 Excel 用例执行一次接口调用。"""

    def __init__(self, context, base_url=config.BASE_URL, timeout=15):
        self.context = context
        self.base_url = base_url
        self.timeout = timeout
        self.session = requests.Session()

    def execute(self, case):
        case_id = str(case.get("id") or "")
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
        rendered_path = Template(
            str(case["path"]), undefined=StrictUndefined
        ).render(**template_vars)
        params = kwargs.get("params") or {}
        query_params = {}
        for key, value in params.items():
            token = "{" + key + "}"
            if token in rendered_path:
                rendered_path = rendered_path.replace(token, str(value))
            else:
                query_params[key] = value
        if query_params:
            kwargs["params"] = query_params
        elif "params" in kwargs:
            kwargs.pop("params")

        url = self.base_url + rendered_path

        start = time.perf_counter()
        resp = None
        try:
            # 1. 发送请求
            with allure.step(f"发送请求：{method} {rendered_path}"):
                logger.info("[%s] %s %s", case_id, method, rendered_path)
                resp = self.session.request(method, url, **kwargs)

            # 响应摘要：只提取 HTTP 状态码、业务 code、message/msg、耗时
            code, message = self._resp_summary(resp)
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            self._log_response_summary(case_id, resp.status_code, code, message, elapsed_ms)

            # 2. 校验响应
            check, expected = case.get("check"), case.get("expected")
            if check:
                with allure.step(f"校验响应：{check} == {expected}"):
                    try:
                        resp_json = resp.json()
                    except (ValueError, json.JSONDecodeError):
                        self._attach_failure_response(resp)
                        raise
                    matches = check_jsonpath(resp_json, str(check))
                    if not matches or matches[0] != expected:
                        self._attach_failure_response(resp)
                        assert matches and matches[0] == expected, (
                            f"{check} 实际 {matches}，预期 {expected}"
                        )
            elif expected is not None:
                with allure.step(f"校验响应：响应包含 {expected}"):
                    if str(expected) not in resp.text:
                        self._attach_failure_response(resp)
                        assert str(expected) in resp.text, (
                            f"响应内容中未找到预期文本：{expected!r}\n响应内容：{resp.text[:500]}"
                        )

            # 3. JSON 提取变量
            if case.get("jsonExData"):
                json_var_names = self._parse_var_names(case["jsonExData"])
                with allure.step(f"提取变量：{'、'.join(json_var_names)}"):
                    try:
                        json_extractor(resp, case["jsonExData"], self.context, case_id=case_id)
                    except Exception:
                        self._attach_failure_response(resp)
                        raise

            # 4. 等待 AI 批改完成
            if case.get("jsonExData") and "grading_run_id" in str(case["jsonExData"]):
                run_id = self.context.data.get("grading_run_id")
                token = self.context.data.get("student_token")
                if run_id and token:
                    with allure.step("等待AI批改完成"):
                        wait_for_grading(
                            self.session, self.base_url, run_id, token, case_id=case_id
                        )

            # 5. SQL 提取变量
            if case.get("sqlExData"):
                sql_var_names = self._parse_var_names(case["sqlExData"])
                with allure.step(f"SQL提取变量：{'、'.join(sql_var_names)}"):
                    try:
                        sql_extractor(case["sqlExData"], self.context, case_id=case_id)
                    except Exception:
                        self._attach_failure_response(resp)
                        raise

            # 成功用例：只添加一个简短的响应摘要附件，不添加完整响应
            self._attach_success_summary(resp.status_code, code, message, elapsed_ms)

            return resp

        finally:
            # 关闭上传文件句柄
            for _, (_, file_obj, _) in kwargs.get("files") or ():
                file_obj.close()

    def _resp_summary(self, resp):
        """提取响应摘要：业务 code 与 message/msg，不输出完整响应。"""
        code = ""
        message = ""
        try:
            body = resp.json()
            if isinstance(body, dict):
                code_value = body.get("code")
                code = "" if code_value is None else str(code_value)
                message = body.get("message") or body.get("msg") or ""
        except (ValueError, json.JSONDecodeError):
            pass
        return code, str(message)

    def _log_response_summary(self, case_id, status_code, code, message, elapsed_ms):
        parts = [f"[{case_id}] HTTP {status_code}"]
        if code:
            parts.append(f"code={code}")
        if message:
            parts.append(f"message={_truncate(message, 50)}")
        parts.append(f"{elapsed_ms}ms")
        logger.info(" | ".join(parts))

    def _attach_success_summary(self, status_code, code, message, elapsed_ms):
        summary = {
            "HTTP状态码": status_code,
            "业务code": code,
            "message": _truncate(message, 100),
            "耗时ms": elapsed_ms,
        }
        allure.attach(
            json.dumps(summary, ensure_ascii=False),
            name="响应摘要",
            attachment_type=allure.attachment_type.JSON,
        )

    def _attach_failure_response(self, resp):
        """断言/解析/提取失败时，附加脱敏后的失败响应，最多保留 5000 字符。"""
        if resp is None:
            return
        try:
            body = resp.json()
            text = json.dumps(_mask_sensitive(body), ensure_ascii=False, indent=2)
            attachment_type = allure.attachment_type.JSON
        except (ValueError, json.JSONDecodeError):
            text = _mask_sensitive_text(resp.text)
            attachment_type = allure.attachment_type.TEXT
        allure.attach(text[:5000], name="失败响应", attachment_type=attachment_type)

    @staticmethod
    def _parse_var_names(ex_data):
        """解析 jsonExData / sqlExData 的变量名列表。"""
        try:
            cleaned = str(ex_data).replace("“", '"').replace("”", '"')
            return list(json.loads(cleaned).keys())
        except (ValueError, json.JSONDecodeError):
            return []
