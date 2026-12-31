"""
ui/liuren_view.py - 小六壬落宫绘制控件（QPainter）
"""
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QFont

from .common import BG_COLOR


class LiurenView(QWidget):
    """小六壬起课结果：中央落宫圆牌 + 宫义/歌诀/起课信息"""

    def __init__(self, result: dict, parent=None):
        super().__init__(parent)
        self.result = result or {}
        self.setMinimumSize(400, 400)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        h = self.height()
        if w < 100 or h < 100:
            return
        painter.fillRect(self.rect(), QColor(BG_COLOR))

        res = self.result
        luck = res.get('luck', '')

        # 顶部标题
        painter.setPen(QColor("#7fd1ff"))
        f = QFont("Microsoft YaHei")
        f.setPixelSize(18)
        f.setBold(True)
        painter.setFont(f)
        painter.drawText(QRectF(0, 10, w, 30), Qt.AlignCenter, "小六壬 · 马前课")

        # 中央落宫圆牌
        cx = w / 2
        cy = h * 0.34
        radius = min(w, h) * 0.14
        if luck == '吉':
            color = QColor("#98c379")
        elif luck == '凶':
            color = QColor("#e06c75")
        else:
            color = QColor("#ffd479")

        painter.setBrush(QColor("#1a1a1a"))
        painter.setPen(QPen(color, 3))
        painter.drawEllipse(QRectF(cx - radius, cy - radius, radius * 2, radius * 2))

        # 宫名
        painter.setPen(color)
        f = QFont("Microsoft YaHei")
        f.setPixelSize(int(max(22, min(46, radius * 0.55))))
        f.setBold(True)
        painter.setFont(f)
        painter.drawText(QRectF(cx - radius, cy - radius * 0.45, radius * 2, radius * 0.9),
                         Qt.AlignCenter, res.get('name', ''))

        # 吉凶标注
        painter.setPen(color)
        f = QFont("Microsoft YaHei")
        f.setPixelSize(13)
        painter.setFont(f)
        painter.drawText(QRectF(cx - radius, cy + radius * 0.32, radius * 2, 22),
                         Qt.AlignCenter, f"{luck} · {res.get('shen', '')}")

        # 信息区
        y = cy + radius + 24
        margin = int(w * 0.08)
        text_w = w - 2 * margin

        info = [
            ("#ffd479", 12, False,
             f"五行：{res.get('wuxing', '')}　方位：{res.get('direction', '')}　主数：{res.get('numbers', '')}"),
            ("#7fd1ff", 12, True, f"关键词：{res.get('keywords', '')}"),
            ("#e8e8e8", 12, False, f"宫义：{res.get('summary', '')}"),
            ("#a9b4c0", 11, False, f"歌诀：{res.get('poem', '')}"),
            ("#888888", 10, False,
             f"起课：{res.get('method', '')}　{res.get('lunar_text', '') or res.get('datetime', '')}"),
        ]
        for color_hex, px, bold, text in info:
            f = QFont("Microsoft YaHei")
            f.setPixelSize(px)
            f.setBold(bold)
            painter.setFont(f)
            painter.setPen(QColor(color_hex))
            fm = painter.fontMetrics()
            rect = fm.boundingRect(0, 0, text_w, 2000,
                                   Qt.AlignLeft | Qt.TextWordWrap, text)
            hh = max(rect.height(), px + 4)
            if y + hh > h - 6:
                break
            painter.drawText(QRectF(margin, y, text_w, hh),
                             Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, text)
            y += hh + 8
