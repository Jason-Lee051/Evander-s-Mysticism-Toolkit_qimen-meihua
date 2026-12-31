"""
core/archive/__init__.py - 本地存档模块

单个 .html 文件同时满足：
  1. 本地直接打开（浏览器查看完整报告）；
  2. 程序内打开（解析内嵌 JSON 恢复盘面、对话历史，可继续追问）。
"""
from .store import (
    archive_dir, build_archive, default_filename, save_archive, read_archive,
    list_archives, METHOD_CN, ARCHIVE_VERSION, APP_NAME,
)
from .html_render import render_archive_html, ARCHIVE_SCRIPT_ID
from .markdown import md_to_html
