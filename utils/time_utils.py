"""时间工具：生成接口用例需要的时间变量。"""
from datetime import datetime, timedelta, timezone


def get_assignment_time_vars(end_days=7):
    """生成创建作业需要的开始、结束时间（东八区，ISO 8601）。

    只负责生成时间，不读取 Excel，也不发送请求。
    start_date 为下一分钟，防止传到后端时已成为过去时间；
    end_date 默认在 start_date 基础上加 7 天。

    返回：
        {"start_date": "2026-08-25T09:00:00+08:00",
         "end_date": "2026-09-01T09:00:00+08:00"}
    """
    china_timezone = timezone(timedelta(hours=8))
    now = datetime.now(china_timezone)

    # 设置为下一分钟，防止传到后端时已成为过去时间
    start_date = (
        now.replace(second=0, microsecond=0)
        + timedelta(minutes=1)
    )

    end_date = start_date + timedelta(days=end_days)

    return {
        "start_date": start_date.isoformat(
            timespec="seconds"
        ),
        "end_date": end_date.isoformat(
            timespec="seconds"
        ),
    }
