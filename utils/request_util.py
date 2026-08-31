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
from utils.allure_util import attach_ai_review_raw, attach_ai_run, attach_grading_result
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
            with allure.step(f"📨 发送请求：{method} {rendered_path}"):
                logger.info("[%s] %s %s", case_id, method, rendered_path)
                resp = self.session.request(method, url, **kwargs)

            # 响应摘要：只提取 HTTP 状态码、业务 code、message/msg、耗时
            code, message = self._resp_summary(resp)
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            self._log_response_summary(case_id, resp.status_code, code, message, elapsed_ms)

            # 2. 校验响应
            check, expected = case.get("check"), case.get("expected")
            if check:
                with allure.step(f"✅ 校验响应：{check} == {expected}"):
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
                with allure.step(f"✅ 校验响应：响应包含 {expected}"):
                    if str(expected) not in resp.text:
                        self._attach_failure_response(resp)
                        assert str(expected) in resp.text, (
                            f"响应内容中未找到预期文本：{expected!r}\n响应内容：{resp.text[:500]}"
                        )

            # 3. JSON 提取变量
            if case.get("jsonExData"):
                json_var_names = self._parse_var_names(case["jsonExData"])
                with allure.step(f"📥 提取变量：{'、'.join(json_var_names)}"):
                    try:
                        json_extractor(resp, case["jsonExData"], self.context, case_id=case_id)
                    except Exception:
                        self._attach_failure_response(resp)
                        raise

            # 4. 等待 AI 批改完成（接住返回值，批改结果稍后展示）
            grading_run = None
            token = None
            if case.get("jsonExData") and "grading_run_id" in str(case["jsonExData"]):
                run_id = self.context.data.get("grading_run_id")
                token = self.context.data.get("student_token")
                if run_id and token:
                    with allure.step("⏳ 等待AI批改完成"):
                        grading_run = wait_for_grading(
                            self.session, self.base_url, run_id, token, case_id=case_id
                        )

            # 5. SQL 提取变量
            if case.get("sqlExData"):
                sql_var_names = self._parse_var_names(case["sqlExData"])
                with allure.step(f"💾 SQL提取变量：{'、'.join(sql_var_names)}"):
                    try:
                        sql_extractor(case["sqlExData"], self.context, case_id=case_id)
                    except Exception:
                        self._attach_failure_response(resp)
                        raise

            # 6. 批改完成后，再查一次提交详情，取出真正的 AI 评分结果
            ai_review = None
            ai_model_type = None
            if grading_run:
                ai_review, ai_model_type = self._fetch_ai_review(kwargs, token, case_id)

            # 成功用例：响应摘要 + AI 关键业务结果
            self._attach_success_summary(method, rendered_path, resp.status_code, code, message, elapsed_ms)

            if grading_run:
                attach_ai_run(grading_run)

            if ai_review:
                attach_grading_result(ai_review, model_type=ai_model_type)
                attach_ai_review_raw(ai_review)

            self._attach_ai_result_if_present(resp)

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

    def _attach_success_summary(self, method, path, status_code, code, message, elapsed_ms):
        summary = {
            "接口": f"{method} {path}",
            "HTTP状态码": status_code,
            "业务code": code,
            "message": _truncate(message, 100),
            "耗时ms": elapsed_ms,
        }
        allure.attach(
            json.dumps(summary, ensure_ascii=False, indent=2),
            name="📋 响应摘要",
            attachment_type=allure.attachment_type.JSON,
        )

    def _fetch_ai_review(self, kwargs, token, case_id=""):
        """批改完成后查询提交详情，校验并返回 data.aiReview。

        真正值得展示的批改结果不在 runs/{run_id} 的 finalOutput（只有
        “批改完成”），而在 GET /api/students/submissions/my/{assignment_id}
        的 data.aiReview。这里通过提交请求里的 assignmentId 反查该接口。
        """
        assignment_id = (
            (kwargs.get("json") or {}).get("assignmentId")
            or self.context.data.get("assignment_id")
        )
        if not assignment_id:
            return None

        with allure.step("🧠 获取AI批改结果"):
            review_resp = self.session.get(
                f"{self.base_url}/api/students/submissions/my/{assignment_id}",
                headers={"Authorization": f"Bearer {token}"},
                timeout=15,
            )
            if review_resp.status_code != 200:
                self._attach_failure_response(review_resp)
                assert review_resp.status_code == 200, (
                    f"查询提交详情失败：HTTP {review_resp.status_code}"
                )
            try:
                review_body = review_resp.json()
            except (ValueError, json.JSONDecodeError):
                self._attach_failure_response(review_resp)
                raise

            if review_body.get("code") != 200:
                self._attach_failure_response(review_resp)
                assert review_body.get("code") == 200, (
                    f"查询提交详情业务码异常：{review_body.get('code')}"
                )

            data = review_body.get("data") or {}
            ai_review = data.get("aiReview")
            if ai_review is None:
                self._attach_failure_response(review_resp)
                assert ai_review is not None, "AI 批改结果尚未写回提交详情，无法获取评分"

            self._assert_ai_review(ai_review)

            model_type = self._extract_model_type(data)
            return ai_review, model_type

    @staticmethod
    def _assert_ai_review(ai_review):
        """校验 AI 批改结果真正可用：分数合法、评语存在、分项评分合法。"""
        score = ai_review.get("score")
        assert isinstance(score, (int, float)), f"AI 批改缺少有效分数：{score!r}"
        assert 0 <= score <= 100, f"AI 批改分数越界：{score}"
        assert ai_review.get("content"), "AI 批改缺少总体评语"

        for item in ai_review.get("items") or []:
            title = item.get("title") or ""
            item_score = item.get("score")
            max_score = item.get("maxScore")
            assert isinstance(item_score, (int, float)), f"评分项「{title}」缺少得分"
            assert isinstance(max_score, (int, float)), f"评分项「{title}」缺少满分"
            assert item_score <= max_score, (
                f"评分项「{title}」得分 {item_score} 超过满分 {max_score}"
            )
            assert item.get("feedback"), f"评分项「{title}」缺少评语"

    @staticmethod
    def _extract_model_type(data):
        """从提交详情响应提取批改模型类型：data.assignment.aiRule.modelType。"""
        assignment = data.get("assignment") or {}
        ai_rule = assignment.get("aiRule") or {}
        if isinstance(ai_rule, dict):
            return ai_rule.get("modelType") or ai_rule.get("model_type")
        return None

    def _attach_ai_result_if_present(self, resp):
        """自动识别响应中的 AI 关键业务结果并展示，无需用例配置。

        规则：
          - data.aiReview 存在（如学生查看提交详情）→ 展示 AI 批改结果；
          - data.runId / data.intent 存在（如查询助手运行）→ 展示 AI 运行信息。
        """
        try:
            body = resp.json()
        except (ValueError, json.JSONDecodeError):
            return
        if not isinstance(body, dict):
            return

        data = body.get("data")
        if not isinstance(data, dict):
            return

        ai_review = data.get("aiReview")
        if isinstance(ai_review, dict) and ai_review:
            attach_grading_result(ai_review, model_type=self._extract_model_type(data))
            attach_ai_review_raw(ai_review)
            return

        if data.get("runId") or data.get("intent"):
            attach_ai_run(data)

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
