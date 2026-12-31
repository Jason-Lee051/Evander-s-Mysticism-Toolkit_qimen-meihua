"""
core/archive/markdown.py - 轻量 Markdown -> HTML（供存档 HTML 报告在浏览器中渲染）

只覆盖 LLM 输出常见语法：标题、加粗、行内代码、代码块、无序/有序列表、表格、引用、分隔线、段落。
不依赖第三方库；所有原文先做 HTML 转义，避免 XSS / 结构破坏。
"""
import html
import re

_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_CODE_RE = re.compile(r"`([^`]+)`")
_HEADING_RE = re.compile(r"^(#{1,4})\s+(.*)$")
_UL_RE = re.compile(r"^\s*[-*]\s+(.*)$")
_OL_RE = re.compile(r"^\s*\d+\.\s+(.*)$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")


def _inline(text: str) -> str:
    t = html.escape(text, quote=False)
    t = _CODE_RE.sub(r"<code>\1</code>", t)
    t = _BOLD_RE.sub(r"<strong>\1</strong>", t)
    return t


def _split_row(line: str) -> list:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def md_to_html(text: str) -> str:
    """把一段 Markdown 文本转换为 HTML 片段（块级元素 + 内联格式）"""
    if not text:
        return ""
    lines = (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out = []
    i = 0
    n = len(lines)

    def close_list():
        nonlocal list_type
        if list_type:
            out.append(f"</{list_type}>")
            list_type = None

    list_type = None
    while i < n:
        line = lines[i]

        # 空行
        if not line.strip():
            close_list()
            i += 1
            continue

        # 代码围栏
        if line.strip().startswith("```"):
            close_list()
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # 跳过结束围栏
            out.append("<pre><code>" + html.escape("\n".join(code_lines), quote=False) + "</code></pre>")
            continue

        # 分隔线
        if line.strip() in ("---", "***", "___"):
            close_list()
            out.append("<hr>")
            i += 1
            continue

        # 标题
        m = _HEADING_RE.match(line)
        if m:
            close_list()
            level = min(len(m.group(1)) + 1, 4)  # ## -> h3，保持页面 h1/h2 留给档案标题
            out.append(f"<h{level}>{_inline(m.group(2))}</h{level}>")
            i += 1
            continue

        # 引用块
        if line.lstrip().startswith(">"):
            close_list()
            quote_lines = []
            while i < n and lines[i].lstrip().startswith(">"):
                quote_lines.append(re.sub(r"^\s*>\s?", "", lines[i]))
                i += 1
            inner = "<br>".join(_inline(x) for x in quote_lines)
            out.append(f"<blockquote>{inner}</blockquote>")
            continue

        # 表格：当前行以 | 开头，下一行是分隔行
        if line.strip().startswith("|") and i + 1 < n and _TABLE_SEP_RE.match(lines[i + 1]):
            close_list()
            header = _split_row(line)
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(_split_row(lines[i]))
                i += 1
            parts = ["<table><thead><tr>"]
            parts.extend(f"<th>{_inline(c)}</th>" for c in header)
            parts.append("</tr></thead><tbody>")
            for row in rows:
                parts.append("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in row) + "</tr>")
            parts.append("</tbody></table>")
            out.append("".join(parts))
            continue

        # 无序列表
        m = _UL_RE.match(line)
        if m:
            if list_type != "ul":
                close_list()
                out.append("<ul>")
                list_type = "ul"
            out.append(f"<li>{_inline(m.group(1))}</li>")
            i += 1
            continue

        # 有序列表
        m = _OL_RE.match(line)
        if m:
            if list_type != "ol":
                close_list()
                out.append("<ol>")
                list_type = "ol"
            out.append(f"<li>{_inline(m.group(1))}</li>")
            i += 1
            continue

        # 普通段落：连续非空、非块级起始行合并
        close_list()
        para = [line.strip()]
        i += 1
        while i < n:
            nxt = lines[i]
            if not nxt.strip():
                break
            if (_HEADING_RE.match(nxt) or _UL_RE.match(nxt) or _OL_RE.match(nxt)
                    or nxt.strip().startswith("|") or nxt.lstrip().startswith(">")
                    or nxt.strip().startswith("```") or nxt.strip() in ("---", "***", "___")):
                break
            para.append(nxt.strip())
            i += 1
        out.append("<p>" + "<br>".join(_inline(x) for x in para) + "</p>")

    close_list()
    return "\n".join(out)
