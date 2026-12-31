"""
core/archive/store.py - 存档的构建、保存、读取与列举

存档格式：单个 .html 文件
  - 直接双击 → 浏览器打开：完整排盘信息 + AI 解读 + 追问记录（自包含 CSS）；
  - 程序内「📂 存档记录」打开 → 解析页面内嵌 JSON（id=divination-archive）→ 恢复原会话，
    可继续追问，再次保存时覆盖同一文件（保留首次创建时间）。

默认存档目录：用户「文档」下的「玄学工具箱存档」；
可用环境变量 MYSTICISM_ARCHIVE_DIR 覆盖（测试/自定义目录）。
"""
import json
import os
import re
from datetime import datetime
from pathlib import Path

from core.app_paths import APP_VERSION
from .html_render import ARCHIVE_SCRIPT_ID, render_archive_html

ARCHIVE_VERSION = 1
APP_NAME = "玄学工具箱"

METHOD_CN = {
    "qimen": "奇门遁甲",
    "meihua": "梅花易数",
    "tarot": "塔罗牌",
    "liuren": "小六壬",
    "bazi": "八字四柱",
}

_INVALID_FILENAME_RE = re.compile(r'[\\/:*?"<>|\s]+')

_SCRIPT_RE = re.compile(
    r'<script[^>]*\bid\s*=\s*["\']' + re.escape(ARCHIVE_SCRIPT_ID) +
    r'["\'][^>]*>(.*?)</script>',
    re.S,
)


def archive_dir() -> Path:
    """默认存档目录（可用 MYSTICISM_ARCHIVE_DIR 覆盖）"""
    override = os.environ.get("MYSTICISM_ARCHIVE_DIR", "").strip()
    if override:
        return Path(override)
    return Path.home() / "Documents" / "玄学工具箱存档"


def build_archive(method: str, result, chat=None, question: str = "",
                  background: str = "", saved_at: str = None) -> dict:
    """
    构建存档数据字典（可直接 json 序列化）。
    chat: [{'role': 'user'|'assistant', 'content': str}, ...]
    """
    now = saved_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    chat_list = [
        {"role": m.get("role"), "content": m.get("content", "") or ""}
        for m in (chat or [])
        if m.get("role") in ("user", "assistant")
    ]
    return {
        "meta": {
            "app": APP_NAME,
            "app_version": APP_VERSION,
            "archive_version": ARCHIVE_VERSION,
            "method": method,
            "method_cn": METHOD_CN.get(method, method),
            "saved_at": now,
            "created_at": now,
            "question": question or "",
            "background": background or "",
            "chat_count": len(chat_list),
        },
        "result": result,
        "chat": chat_list,
    }


def _slug(text: str, max_len: int = 12) -> str:
    s = _INVALID_FILENAME_RE.sub("", (text or "").strip())
    return s[:max_len]


def default_filename(method: str, saved_at: str, question: str = "") -> str:
    cn = METHOD_CN.get(method, method or "存档")
    try:
        ts = datetime.strptime(saved_at, "%Y-%m-%d %H:%M:%S").strftime("%Y%m%d-%H%M%S")
    except Exception:
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    slug = _slug(question)
    return f"{cn}_{ts}_{slug}.html" if slug else f"{cn}_{ts}.html"


def save_archive(data: dict, path=None, directory=None) -> Path:
    """
    保存存档为 .html 文件。
      - path 指定时写入该路径（用于更新已有存档，保留原 created_at）；
      - 否则在 directory/默认存档目录下按「术数_时间_事项.html」新建（同名自动追加序号）。
    返回最终写入的文件路径。
    """
    meta = data.setdefault("meta", {})
    meta.setdefault("saved_at", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    meta["app_version"] = APP_VERSION
    meta["archive_version"] = ARCHIVE_VERSION
    meta["chat_count"] = len(data.get("chat") or [])

    if path is not None:
        target = Path(path)
        # 更新已有文件：保留首次创建时间，刷新保存时间
        if target.exists():
            try:
                old = read_archive(target)
                old_created = (old.get("meta") or {}).get("created_at")
                if old_created:
                    meta["created_at"] = old_created
            except Exception:
                pass
    else:
        base_dir = Path(directory) if directory else archive_dir()
        base_dir.mkdir(parents=True, exist_ok=True)
        name = default_filename(meta.get("method", ""), meta["saved_at"], meta.get("question", ""))
        target = base_dir / name
        stem, suffix, idx = target.stem, target.suffix, 2
        while target.exists():
            target = target.with_name(f"{stem}_{idx}{suffix}")
            idx += 1

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_archive_html(data), encoding="utf-8")
    return target


def read_archive(path) -> dict:
    """读取 .html 存档，返回 {'meta', 'result', 'chat'}；格式不对时抛出 ValueError"""
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    m = _SCRIPT_RE.search(text)
    if not m:
        raise ValueError("不是有效的玄学工具箱存档文件（未找到嵌入的存档数据）")
    try:
        data = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        raise ValueError(f"存档内嵌数据解析失败：{e}")
    if not isinstance(data, dict) or "meta" not in data or "result" not in data:
        raise ValueError("存档数据结构不完整")
    data.setdefault("chat", [])
    return data


def list_archives(directory=None) -> list:
    """
    列出存档目录下所有有效存档，按保存时间倒序。
    返回 [(Path, meta_dict), ...]；无法解析的 html 自动跳过。
    """
    base_dir = Path(directory) if directory else archive_dir()
    if not base_dir.is_dir():
        return []
    items = []
    for p in base_dir.glob("*.html"):
        try:
            data = read_archive(p)
        except Exception:
            continue
        meta = dict(data.get("meta") or {})
        meta["chat_count"] = len(data.get("chat") or [])
        items.append((p, meta))
    items.sort(key=lambda x: (x[1].get("saved_at", ""), x[0].stat().st_mtime), reverse=True)
    return items
