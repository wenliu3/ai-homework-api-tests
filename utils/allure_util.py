import html
import json

import allure

# HTTP 方法徽章配色（借鉴 Swagger 风格，深浅主题下都清晰）
_METHOD_BADGE_COLORS = {
    "GET": "#61affe",
    "POST": "#49cc90",
    "PUT": "#fca130",
    "PATCH": "#9a6dd7",
    "DELETE": "#f93e3e",
}


def _method_badge(method):
    color = _METHOD_BADGE_COLORS.get(method, "#8b959e")
    return (
        f'<span style="display:inline-block;padding:2px 10px;border-radius:4px;'
        f"background:{color};color:#fff;font-size:12px;font-weight:700;"
        f'letter-spacing:.5px">{html.escape(method)}</span>'
    )


def allure_info(case):
    """设置用例的 Allure 标题、套件层级、参数与描述。"""
    case_id = str(case.get("id", ""))
    title = str(case.get("title", ""))
    method = str(case.get("method", "")).upper()
    path = str(case.get("path", ""))
    check = case.get("check")
    expected = case.get("expected")

    feature_name = str(case.get("feature") or "未分类")
    story_name = str(case.get("story") or "未分类")

    allure.dynamic.feature(feature_name)
    allure.dynamic.story(story_name)
    # Suites 页与 Behaviors 页保持一致的层级：Epic > 模块 > 子功能
    allure.dynamic.parent_suite("AI智能作业批改系统")
    allure.dynamic.suite(feature_name)
    allure.dynamic.sub_suite(story_name)

    allure.dynamic.title(f"[{case_id}] {title}")

    # 用例编号已在标题中展示，隐藏 pytest 参数化自带的后缀（如 'submit_2'）
    allure.dynamic.parameter("case_id", case_id, mode=allure.parameter_mode.HIDDEN)

    check_text = f"{check} == {expected}" if check else f"{expected}"
    allure.dynamic.description_html(
        '<div style="line-height:2">'
        f"{_method_badge(method)} "
        f'<code style="padding:2px 6px;border-radius:4px;'
        f'background:rgba(127,127,127,.14)">{html.escape(path)}</code><br/>'
        '<span style="opacity:.75;font-size:13px">'
        f"用例编号 <strong>{html.escape(case_id)}</strong>"
        f" · 校验 <code>{html.escape(check_text)}</code>"
        "</span></div>"
    )


def attach_ai_reply(content):
    """附加 AI 助手（SSE）的完整回复文本。

    适用于 POST /api/assistant/runs/stream 等 SSE 接口：
    把拼接后的完整 AI 回复作为 TEXT 附件展示。
    """
    if not content:
        return

    allure.attach(
        str(content),
        name="🤖 AI回复",
        attachment_type=allure.attachment_type.TEXT,
    )


def attach_ai_run(run_data):
    """附加 AI 运行信息：runId / intent / status / finalOutput / 步骤数。

    run_data 通常来自：
      - wait_for_grading() 的返回值（GET /api/assistant/runs/{run_id} 的 data）；
      - GET /api/assistant/runs/{run_id} 响应中的 data。

    只提取摘要字段，不展开完整 steps，保持报告简洁。
    """
    if not run_data:
        return

    summary = {
        "runId": run_data.get("runId"),
        "intent": run_data.get("intent"),
        "status": run_data.get("status"),
        "finalOutput": run_data.get("finalOutput"),
        "stepsCount": len(run_data.get("steps") or []),
    }

    allure.attach(
        json.dumps(summary, ensure_ascii=False, indent=2),
        name="🤖 AI运行信息",
        attachment_type=allure.attachment_type.JSON,
    )


def _score_color(score):
    try:
        value = float(score)
    except (TypeError, ValueError):
        return "#94a3b8"
    if value >= 80:
        return "#16a34a"
    if value >= 60:
        return "#d97706"
    return "#dc2626"


def _score_ring(score):
    """SVG 环形分数图：pathLength=100 便于直接用百分比画弧。"""
    color = _score_color(score)
    try:
        percent = max(0, min(100, float(score)))
    except (TypeError, ValueError):
        percent = 0

    return f"""
    <svg width="120" height="120" viewBox="0 0 120 120">
      <circle cx="60" cy="60" r="50" fill="none" stroke="#e5e7eb" stroke-width="11"/>
      <circle cx="60" cy="60" r="50" fill="none" stroke="{color}" stroke-width="11"
              stroke-linecap="round" pathLength="100"
              stroke-dasharray="{percent} {100 - percent}"
              transform="rotate(-90 60 60)"/>
      <text x="60" y="58" text-anchor="middle"
            font-size="28" font-weight="700" fill="{color}">{html.escape(str(score))}</text>
      <text x="60" y="80" text-anchor="middle" font-size="12" fill="#94a3b8">/ 100</text>
    </svg>
    """


def _item_row(item):
    title = html.escape(str(item.get("title") or ""))
    item_score = item.get("score")
    max_score = item.get("maxScore")
    feedback = html.escape(str(item.get("feedback") or ""))
    color = _score_color(
        float(item_score) / float(max_score) * 100
        if isinstance(item_score, (int, float)) and isinstance(max_score, (int, float)) and max_score
        else None
    )
    try:
        percent = int(float(item_score) / float(max_score) * 100)
    except (TypeError, ValueError, ZeroDivisionError):
        percent = 0

    return f"""
    <tr>
      <td style="width:18%"><strong>{title}</strong></td>
      <td style="width:24%">
        <span style="font-weight:600;color:{color}">{html.escape(str(item_score))}</span>
        <span style="color:#94a3b8">/ {html.escape(str(max_score))}</span>
        <div class="bar"><span style="width:{percent}%;background:{color}"></span></div>
      </td>
      <td>{feedback}</td>
    </tr>
    """


def attach_grading_result(ai_review, model_type=None):
    """附加 AI 批改结果，HTML 卡片为主展示。

    ai_review 来自 GET /api/students/submissions/my/{assignment_id} 的
    data.aiReview，结构：
    {
      "content": "总体评语",
      "score": 86,
      "items": [{"title": "...", "score": 18, "maxScore": 20, "feedback": "..."}]
    }

    model_type 来自同一响应的 data.assignment.aiRule.modelType（如 deepseek），
    用于展示本次批改使用的模型类型。
    """
    if not ai_review:
        return

    score = ai_review.get("score")
    content = html.escape(str(ai_review.get("content") or ""))
    items = ai_review.get("items") or []

    model_badge = ""
    if model_type:
        model_badge = (
            f'<span class="model">模型：{html.escape(str(model_type))}</span>'
        )

    rows = "".join(_item_row(item) for item in items)
    items_table = (
        f"""
        <table>
          <thead>
            <tr><th>评分项</th><th>得分</th><th>评语</th></tr>
          </thead>
          <tbody>{rows}</tbody>
        </table>
        """
        if rows
        else '<p class="muted">无分项评分</p>'
    )

    body = f"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8"/>
<style>
  body {{
    font-family: -apple-system, "Segoe UI", "Microsoft YaHei", Arial, sans-serif;
    margin: 24px;
    background: #fff;
    color: #1f2937;
  }}
  .card {{
    max-width: 900px;
    margin: 0 auto;
    border: 1px solid #e5e7eb;
    border-radius: 12px;
    padding: 24px 28px;
    box-shadow: 0 1px 4px rgba(15, 23, 42, .08);
  }}
  .header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 14px;
    border-bottom: 1px solid #f1f5f9;
  }}
  .header h1 {{ margin: 0; font-size: 18px; }}
  .model {{
    padding: 4px 12px;
    border-radius: 999px;
    background: #eef2ff;
    color: #4338ca;
    font-size: 13px;
  }}
  .overview {{
    display: flex;
    align-items: center;
    gap: 28px;
    padding: 20px 0;
  }}
  .comment {{ flex: 1; min-width: 0; }}
  .comment h3 {{ margin: 0 0 8px; font-size: 14px; color: #64748b; }}
  .comment p {{
    margin: 0;
    line-height: 1.8;
    white-space: pre-wrap;
    font-size: 14px;
  }}
  h3.section {{ font-size: 14px; color: #64748b; margin: 4px 0 10px; }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
  }}
  th {{
    text-align: left;
    font-weight: 600;
    color: #475569;
    background: #f8fafc;
    padding: 10px 14px;
    border-bottom: 1px solid #e5e7eb;
  }}
  td {{
    padding: 12px 14px;
    border-bottom: 1px solid #f1f5f9;
    vertical-align: top;
    line-height: 1.65;
  }}
  tr:last-child td {{ border-bottom: none; }}
  .bar {{
    width: 140px;
    height: 6px;
    margin-top: 6px;
    border-radius: 999px;
    background: #e2e8f0;
    overflow: hidden;
  }}
  .bar span {{ display: block; height: 100%; border-radius: 999px; }}
  .muted {{ color: #94a3b8; }}
</style>
</head>
<body>
<div class="card">
  <div class="header">
    <h1>🤖 AI 批改结果</h1>
    {model_badge}
  </div>

  <div class="overview">
    {_score_ring(score)}
    <div class="comment">
      <h3>总体评语</h3>
      <p>{content}</p>
    </div>
  </div>

  <h3 class="section">分项评分</h3>
  {items_table}
</div>
</body>
</html>"""

    allure.attach(
        body,
        name="🤖 AI批改结果",
        attachment_type=allure.attachment_type.HTML,
    )


def attach_ai_review_raw(ai_review):
    """附加 AI 批改原始 JSON，供详细排查时使用（次要附件）。"""
    if not ai_review:
        return

    allure.attach(
        json.dumps(ai_review, ensure_ascii=False, indent=2),
        name="🤖 AI结构化原始结果",
        attachment_type=allure.attachment_type.JSON,
    )
