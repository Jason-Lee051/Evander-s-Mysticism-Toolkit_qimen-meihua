"""
ui/tarot_view.py — 塔罗牌阵可视化控件（Unicode 符号 + 正逆位标注）
支持任意张数牌阵：1/3/5 张单行，10 张（凯尔特十字）自动 5×2 网格布局。
"""
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QFont

from .common import BG_COLOR


class TarotView(QWidget):
    """牌阵可视化：展示每张牌的符号、牌名、正逆位与位置标签"""

    def __init__(self, drawn_cards: list, parent=None):
        super().__init__(parent)
        self.drawn_cards = drawn_cards or []
        self.setMinimumSize(400, 260)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        h = self.height()

        if w < 100 or h < 100 or not self.drawn_cards:
            return

        painter.fillRect(self.rect(), QColor(BG_COLOR))

        n = len(self.drawn_cards)
        cols = n if n <= 5 else 5
        rows = (n + cols - 1) // cols

        margin_x = int(w * 0.04)
        top = 40
        bottom = 8

        cell_w = (w - 2 * margin_x) / cols
        cell_h = (h - top - bottom) / rows
        gap = 10
        card_w = max(cell_w - gap, 24)
        # 卡片下方留出位置标签高度
        card_h = max(min(cell_h - 28, cell_h * 0.84), 40)

        # 字号随卡片宽度自适应（10 张牌时自动缩小）
        sym_px = int(max(12, min(32, card_w * 0.30)))
        name_px = int(max(8, min(13, card_w * 0.15)))
        ori_px = int(max(7, min(11, card_w * 0.12)))
        kw_px = int(max(7, min(10, card_w * 0.11)))
        pos_px = int(max(7, min(11, card_w * 0.12)))

        for i, card in enumerate(self.drawn_cards):
            r, c = divmod(i, cols)
            cell_x = margin_x + c * cell_w
            cell_y = top + r * cell_h
            x0 = cell_x + gap / 2
            y0 = cell_y + 2

            is_rev = card.get("is_reversed", False)
            symbol = card.get("symbol", "?")
            name_cn = card.get("name_cn", "")
            kw = card.get("keywords_r", "") if is_rev else card.get("keywords_u", "")

            # 卡牌背景与边框
            bg = QColor("#1a2a3a" if not is_rev else "#2a1a1a")
            painter.fillRect(QRectF(x0, y0, card_w, card_h), bg)
            border = QColor("#ffd479" if not is_rev else "#e06c75")
            painter.setPen(QPen(border, 2))
            painter.drawRect(int(x0 + 1), int(y0 + 1), int(card_w) - 2, int(card_h) - 2)

            # 牌符号
            painter.setPen(QColor("#e8e8e8"))
            painter.setFont(QFont("Segoe UI Emoji", sym_px))
            painter.drawText(QRectF(x0 + 2, y0 + 4, card_w - 4, card_h * 0.24),
                             Qt.AlignCenter, symbol)

            # 牌名（中文）
            painter.setPen(QColor("#ffd479" if not is_rev else "#e06c75"))
            painter.setFont(QFont("Microsoft YaHei", name_px, QFont.Bold))
            painter.drawText(QRectF(x0 + 2, y0 + card_h * 0.25, card_w - 4, card_h * 0.18),
                             Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, name_cn)

            # 正/逆位标注
            painter.setPen(QColor("#e06c75" if is_rev else "#98c379"))
            painter.setFont(QFont("Microsoft YaHei", ori_px))
            painter.drawText(QRectF(x0 + 2, y0 + card_h * 0.40, card_w - 4, card_h * 0.08),
                             Qt.AlignCenter, "逆" if is_rev else "正")

            # 关键词
            painter.setPen(QColor("#a9b4c0"))
            painter.setFont(QFont("Microsoft YaHei", kw_px))
            painter.drawText(QRectF(x0 + 4, y0 + card_h * 0.48, card_w - 8, card_h * 0.50),
                             Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, kw)

            # 位置标签（卡牌下方）
            pos_name = card.get("position") or f"第{i + 1}张"
            painter.setPen(QColor("#7fd1ff"))
            painter.setFont(QFont("Microsoft YaHei", pos_px, QFont.Bold))
            painter.drawText(QRectF(cell_x - 2, y0 + card_h + 2, cell_w + 4, 22),
                             Qt.AlignCenter, f"【{pos_name}】")

        # 顶部标题
        spread_name = self.drawn_cards[0].get("spread") or "塔罗牌阵"
        painter.setPen(QColor("#7fd1ff"))
        painter.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        painter.drawText(QRectF(0, 4, w, 28), Qt.AlignCenter, f"塔罗牌 · {spread_name}")
