"""AI 批改任务状态查询工具。

背景：
    学生提交作业后，响应会返回 gradingRunId（批改运行 ID）。
    批改是异步任务：
      1. 轮询 GET /api/assistant/runs/{run_id} 直到 status == completed；
      2. 再查询 GET /api/students/submissions/my/{assignment_id} 获取 AI 评分。

    注意：
      - 必须使用提交作业的学生的 token，该接口按运行任务所属用户查询；
      - 查询结果要校验 data.intent == "grading"，防止误查成普通助手任务。
"""
import logging
import time

logger = logging.getLogger(__name__)

# 批改运行状态
RUNNING = "running"          # 任务已创建，等待执行
PROCESSING = "processing"    # 正在进行 AI 批改
COMPLETED = "completed"      # 批改已完成
FAILED = "failed"            # 批改失败
CANCELLED = "cancelled"      # 批改被取消

_WAITING = {RUNNING, PROCESSING}
_DONE = {COMPLETED, FAILED, CANCELLED}


class GradingError(RuntimeError):
    """AI 批改异常结束、超时或查到的不是批改任务。"""


def wait_for_grading(
    session,
    base_url,
    run_id,
    token,
    timeout=240,
    interval=2,
    case_id="",
):
    """轮询查询 AI 批改运行状态，直到批改结束。

    参数:
        session: requests.Session
        base_url: 接口基础地址，如 http://localhost:8000
        run_id: 批改运行 ID（提交作业响应的 gradingRunId）
        token: 提交作业的学生的 access token
        timeout: 最长等待秒数，默认 240
        interval: 轮询间隔秒数，默认 2
        case_id: 用例编号，仅用于日志前缀

    返回:
        status == "completed" 时的 data（含 runId / intent / status / finalOutput 等）

    异常:
        GradingError: 批改 failed/cancelled、超时、或查到非批改任务（intent != grading）
    """
    deadline = time.monotonic() + timeout
    headers = {"Authorization": f"Bearer {token}"}
    last_status = None
    started = time.monotonic()

    run_id_short = str(run_id)[:8]
    prefix = f"[{case_id}] " if case_id else ""

    while time.monotonic() < deadline:
        resp = session.get(
            f"{base_url}/api/assistant/runs/{run_id}",
            headers=headers,
            timeout=15,
        )
        assert resp.status_code == 200, f"状态码异常：{resp.status_code}"
        body = resp.json()
        assert body.get("code") == 200, "业务码异常"

        data = body["data"]

        # 防止误查成普通助手任务
        if data.get("intent") != "grading":
            raise GradingError("该运行任务不是 AI 批改任务")

        status = data.get("status")

        # 只有状态变化时才输出，避免同一状态重复刷屏
        if status != last_status:
            if status != COMPLETED:
                logger.info(
                    "%sAI批改状态：%s（run_id=%s）",
                    prefix,
                    status,
                    run_id_short,
                )
            last_status = status

        if status == COMPLETED:
            elapsed = time.monotonic() - started
            logger.info("%sAI批改状态：completed | 耗时%.1f秒", prefix, elapsed)
            return data

        if status in {FAILED, CANCELLED}:
            message = data.get("message") or data.get("msg") or ""
            raise GradingError(
                f"AI 批改结束但未成功：status={status}, "
                f"message={message}, run_id={run_id_short}"
            )

        if status not in _WAITING:
            raise GradingError(f"未知的批改状态：{status}")

        time.sleep(interval)

    raise GradingError(
        f"AI 批改在 {timeout} 秒内未结束，最后状态：{last_status}"
    )
