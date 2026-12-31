"""
ui/archive_dialog.py - 存档记录对话框

列出本地存档（按保存时间倒序），支持：
  - 在程序中打开（恢复盘面与对话历史，可继续追问）
  - 用浏览器打开（阅读/打印自包含 HTML 报告）
  - 从任意位置选择 .html 存档打开
  - 打开存档文件夹
"""
from pathlib import Path

from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QPushButton,
                               QFileDialog)
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices

from core.archive import archive_dir, list_archives


class ArchiveDialog(QDialog):
    """存档记录浏览/打开对话框"""

    def __init__(self, parent=None, directory=None):
        super().__init__(parent)
        self.setWindowTitle("📂 存档记录")
        self.resize(720, 520)
        self.directory = Path(directory) if directory else archive_dir()
        self.selected_path = None
        self.has_items = False

        layout = QVBoxLayout(self)

        self.path_label = QLabel()
        self.path_label.setStyleSheet("color: #888; font-size: 11px;")
        self.path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.path_label)

        hint = QLabel("双击条目在程序中打开（恢复盘面与对话，可继续追问）；"
                      "存档是独立的 HTML 文件，也可在文件夹中直接双击用浏览器查看。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #999; font-size: 11px;")
        layout.addWidget(hint)

        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self._open_selected_in_app)
        layout.addWidget(self.list, 1)

        self.empty_label = QLabel("还没有存档。排盘/起卦并「智能分析」（或先保存盘面）后，"
                                  "点击结果页底部「💾 保存存档」即可生成本地档案。")
        self.empty_label.setWordWrap(True)
        self.empty_label.setStyleSheet("color: #999; padding: 14px;")
        self.empty_label.setVisible(False)
        layout.addWidget(self.empty_label)

        row1 = QHBoxLayout()
        self.open_btn = QPushButton("在程序中打开")
        self.open_btn.clicked.connect(self._open_selected_in_app)
        self.browser_btn = QPushButton("用浏览器打开")
        self.browser_btn.clicked.connect(self._open_selected_in_browser)
        self.other_btn = QPushButton("从其他位置打开...")
        self.other_btn.clicked.connect(self._browse_other)
        row1.addWidget(self.open_btn)
        row1.addWidget(self.browser_btn)
        row1.addWidget(self.other_btn)
        row1.addStretch()
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.folder_btn = QPushButton("打开存档文件夹")
        self.folder_btn.clicked.connect(self._open_folder)
        self.cancel_btn = QPushButton("取消")
        self.cancel_btn.clicked.connect(self.reject)
        row2.addWidget(self.folder_btn)
        row2.addStretch()
        row2.addWidget(self.cancel_btn)
        layout.addLayout(row2)

        self.refresh()

    def refresh(self):
        """重新扫描存档目录并刷新列表"""
        self.list.clear()
        items = list_archives(self.directory)
        self.has_items = bool(items)
        self.path_label.setText(f"存档目录：{self.directory}")
        self.empty_label.setVisible(not items)
        self.list.setVisible(bool(items))
        for path, meta in items:
            saved = (meta.get("saved_at") or "")[:16]
            method = meta.get("method_cn") or meta.get("method") or "存档"
            question = meta.get("question") or "（未填写事项）"
            chat_n = meta.get("chat_count", 0) or 0
            status = f"对话 {chat_n} 条" if chat_n else "未分析"
            item = QListWidgetItem(f"{saved}  ·  {method}  ·  {question}  ·  {status}")
            item.setData(Qt.UserRole, str(path))
            item.setToolTip(f"{path}\n（在文件夹中双击该 HTML 也可用浏览器直接打开）")
            self.list.addItem(item)
        self.open_btn.setEnabled(bool(items))
        self.browser_btn.setEnabled(bool(items))
        if items:
            self.list.setCurrentRow(0)

    # ---- 操作 ----
    def _selected(self):
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item is not None else None

    def _open_selected_in_app(self, *args):
        path = self._selected()
        if not path:
            return
        self.selected_path = path
        self.accept()

    def _open_selected_in_browser(self):
        path = self._selected()
        if not path:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def _browse_other(self):
        start = str(self.directory) if self.directory.exists() else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(
            self, "选择存档文件", start,
            "玄学工具箱存档 (*.html);;所有文件 (*)")
        if path:
            self.selected_path = path
            self.accept()

    def _open_folder(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.directory)))
