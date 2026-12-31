"""
core/archive/html_render.py - 生成自包含的存档 HTML（浏览器可直接打开阅读）

特点：
  - 单文件、无外部依赖（CSS 内联，不加载网络资源），双击即可在任意浏览器打开；
  - 正文包含：档案头（术数/时间/所问事项/地点）+ 排盘信息 + AI 解读与追问记录；
  - 页面末尾嵌入机器可读的原始数据（<script id="divination-archive" type="application/json">），
    供玄学工具箱「📂 存档记录」重新读回并继续追问。
"""
import html
import json
from string import Template

from core.app_paths import APP_VERSION
from .markdown import md_to_html

ARCHIVE_SCRIPT_ID = "divination-archive"


def _pan_text(method: str, result) -> str:
    """按术数类型生成排盘文本（复用送给 LLM 的格式化结果）"""
    try:
        from core.llm.prompt_templates import (
            format_qimen_result, format_meihua_result, format_tarot_result,
            format_liuren_result, format_bazi_result,
        )
        if method == "qimen":
            return format_qimen_result(result)
        if method == "meihua":
            return format_meihua_result(result)
        if method == "tarot":
            return format_tarot_result(result)
        if method == "liuren":
            return format_liuren_result(result)
        if method == "bazi":
            return format_bazi_result(result)
    except Exception as e:  # 存档不能因排版异常失败
        return f"（排盘文本生成失败：{e}）"
    return ""


_CSS = """
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body {
  margin: 0; padding: 28px 14px 48px;
  background: #f3efe6;
  color: #2b2620;
  font-family: "Microsoft YaHei", "PingFang SC", "Hiragino Sans GB", "Noto Sans CJK SC", sans-serif;
  font-size: 15px; line-height: 1.75;
}
.page { max-width: 880px; margin: 0 auto; background: #fffdf8;
  border: 1px solid #e2d8c5; border-radius: 12px;
  box-shadow: 0 6px 24px rgba(70, 50, 20, .08);
  padding: 34px 40px 30px; }
header { border-bottom: 2px solid #b08a5a; padding-bottom: 16px; margin-bottom: 22px; }
.kicker { font-size: 12px; letter-spacing: .18em; color: #9a8567; margin-bottom: 6px; }
h1 { font-family: "Songti SC", "SimSun", "STSong", serif; font-size: 26px; margin: 0 0 10px;
  font-weight: 600; color: #3a2c1c; }
.badge { display: inline-block; padding: 2px 12px; border-radius: 999px;
  background: #f0e4cf; color: #7a5626; font-size: 13px; margin-right: 8px; }
.meta-line { color: #8b7a63; font-size: 13px; }
.facts { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 24px;
  background: #faf5ea; border: 1px solid #eadfc9; border-radius: 8px;
  padding: 14px 18px; margin: 0 0 24px; }
.facts .k { color: #9a8567; font-size: 12px; }
.facts .v { color: #2b2620; word-break: break-word; }
section { margin-bottom: 26px; }
h2.sec { font-family: "Songti SC", "SimSun", serif; font-size: 19px; color: #5a4223;
  margin: 0 0 12px; padding-left: 10px; border-left: 4px solid #b08a5a; }
.pan { background: #fbf8f1; border: 1px solid #ebe1cd; border-radius: 8px;
  padding: 14px 18px; }
.md h3 { font-size: 16px; margin: 18px 0 8px; color: #5a4223; }
.md h4 { font-size: 15px; margin: 14px 0 6px; color: #6a5334; }
.md p { margin: 6px 0; }
.md ul, .md ol { margin: 6px 0 6px 22px; padding: 0; }
.md li { margin: 3px 0; }
.md strong { color: #8a4b17; }
.md code { background: #f0eadc; padding: 1px 5px; border-radius: 4px; font-size: 13px; }
.md pre { background: #2f2a22; color: #f3ecdf; padding: 12px 14px; border-radius: 8px;
  overflow-x: auto; font-size: 13px; line-height: 1.55; }
.md pre code { background: transparent; color: inherit; padding: 0; }
.md blockquote { margin: 8px 0; padding: 4px 12px; border-left: 3px solid #d5c6aa;
  color: #7b6a52; background: #faf5ea; }
.md table { border-collapse: collapse; width: 100%; margin: 10px 0; font-size: 14px; }
.md th, .md td { border: 1px solid #dfd3bd; padding: 6px 10px; text-align: left; vertical-align: top; }
.md th { background: #f2e9d8; color: #5a4223; }
.md hr { border: 0; border-top: 1px dashed #d5c6aa; margin: 14px 0; }
.msg { margin: 14px 0; border-radius: 10px; padding: 12px 16px; }
.msg .role { font-size: 12px; letter-spacing: .08em; margin-bottom: 4px; font-weight: 600; }
.msg.user { background: #eef4fb; border-left: 4px solid #6b93c4; }
.msg.user .role { color: #3f6ea8; }
.msg.user .content { white-space: pre-wrap; word-break: break-word; }
.msg.assistant { background: #fcfaf4; border: 1px solid #ebe1cd; border-left: 4px solid #b08a5a; }
.msg.assistant .role { color: #8a6a3a; }
.muted { color: #a2917a; font-size: 13px; }
footer { margin-top: 26px; padding-top: 14px; border-top: 1px solid #e8ddc8;
  color: #a2917a; font-size: 12px; display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
@media (max-width: 640px) {
  .page { padding: 22px 18px; }
  .facts { grid-template-columns: 1fr; }
  h1 { font-size: 22px; }
}
@media print {
  body { background: #fff; padding: 0; }
  .page { box-shadow: none; border: none; max-width: none; padding: 0; }
  .msg, .pan, table { break-inside: avoid; }
}
"""

_TEMPLATE = Template("""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$page_title</title>
<style>$css</style>
</head>
<body>
<main class="page">
<header>
  <div class="kicker">玄学工具箱 · 本地存档</div>
  <h1>$method_cn <span style="font-size:16px;color:#9a8567;font-weight:400;">· 排盘与解读档案</span></h1>
  <div class="meta-line">
    <span class="badge">$method_cn</span>
    保存于 $saved_at$created_note
  </div>
</header>

<div class="facts">
  <div><div class="k">所问事项</div><div class="v">$question</div></div>
  <div><div class="k">地点 / 背景</div><div class="v">$background</div></div>
</div>

<section>
  <h2 class="sec">排盘 / 卦象 / 命盘</h2>
  <div class="pan md">$pan_html</div>
</section>

<section>
  <h2 class="sec">AI 解读与追问记录$chat_count_note</h2>
  $chat_block
</section>

<footer>
  <span>本档案由 玄学工具箱 v$app_version 生成 · 内容仅供传统文化参考，不构成医疗、法律、财务等专业建议。</span>
  <span>用玄学工具箱「📂 存档记录」打开本文件可继续追问</span>
</footer>
</main>
<script id="$script_id" type="application/json">$payload</script>
</body>
</html>
""")


def render_archive_html(data: dict) -> str:
    """把存档数据渲染为完整的自包含 HTML 文本"""
    meta = data.get("meta") or {}
    chat = data.get("chat") or []
    method_cn = meta.get("method_cn") or meta.get("method") or "术数"
    question = meta.get("question") or "（未填写所问事项）"
    background = meta.get("background") or "（未填写）"
    saved_at = meta.get("saved_at", "")
    created_at = meta.get("created_at") or saved_at

    pan_text = _pan_text(meta.get("method", ""), data.get("result"))
    pan_html = md_to_html(pan_text) if pan_text else "<p class='muted'>（无排盘数据）</p>"

    chat_parts = []
    for m in chat:
        role = m.get("role")
        content = m.get("content", "") or ""
        if role == "user":
            chat_parts.append(
                "<div class='msg user'><div class='role'>追问</div>"
                f"<div class='content'>{html.escape(content)}</div></div>"
            )
        else:
            chat_parts.append(
                "<div class='msg assistant'><div class='role'>AI 解读</div>"
                f"<div class='md'>{md_to_html(content)}</div></div>"
            )
    chat_block = "\n".join(chat_parts) if chat_parts else \
        "<p class='muted'>（保存时尚未进行 AI 分析，可在程序中打开后点击「智能分析」）</p>"

    created_note = (f" · 首次创建 {created_at}" if created_at and created_at != saved_at else "")
    chat_count_note = f"（{len(chat)} 条）" if chat else ""
    page_title = f"{method_cn} · {question if meta.get('question') else saved_at}"

    # 嵌入原始数据：把 < 转义为 \\u003c，避免内容里出现 </script> 破坏文档
    payload = json.dumps(data, ensure_ascii=False, default=str).replace("<", "\\u003c")

    return _TEMPLATE.safe_substitute(
        css=_CSS,
        page_title=html.escape(page_title),
        method_cn=html.escape(method_cn),
        saved_at=html.escape(saved_at),
        created_note=html.escape(created_note),
        question=html.escape(question),
        background=html.escape(background),
        pan_html=pan_html,
        chat_block=chat_block,
        chat_count_note=chat_count_note,
        app_version=html.escape(APP_VERSION),
        script_id=ARCHIVE_SCRIPT_ID,
        payload=payload,
    )
