#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ویجت‌های سفارشی پایه (رسم‌شده با QPainter): آیکون، سوییچ، گیج پینگ، لوگو، بج‌ها و چیدمان‌های ریسپانسیو/فلو."""

from i18n import tr

import math

from PyQt6.QtWidgets import (
    QBoxLayout, QLayout, QSizePolicy, QWidget
)

from PyQt6.QtCore import (
    QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRect, QRectF, QSize, QTimer, QVariantAnimation, Qt, pyqtProperty, pyqtSignal
)

from PyQt6.QtGui import (
    QBrush, QColor, QConicalGradient, QCursor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
)

from icons_net import draw_extra_icon
from theme import COLORS
from ui_utils import pick_font, qc



class ResponsiveRow(QWidget):
    """
    یک ردیف افقی از کارت‌ها که وقتی عرض واقعی پنجره کافی نباشد، به‌جای فشرده
    و کلیپ‌شدن کارت‌ها (تجربه‌ی بد روی لپ‌تاپ/دسکتاپ با صفحه‌ی کوچیک‌تر)، خودش
    را به‌صورت زنده به چیدمان عمودی (زیر هم) تغییر می‌دهد.
    """

    def __init__(self, widgets_with_stretch, breakpoint_width, spacing=12, parent=None):
        super().__init__(parent)
        self._breakpoint = max(breakpoint_width, sum(
            max(w.minimumWidth(), w.minimumSizeHint().width()) for w, _ in widgets_with_stretch
        ) + spacing * (len(widgets_with_stretch) - 1))
        self.setSizePolicy(QSizePolicy.Policy.Ignored, self.sizePolicy().verticalPolicy())
        dir_ = QBoxLayout.Direction.RightToLeft if self.isRightToLeft() else QBoxLayout.Direction.LeftToRight
        self._lay = QBoxLayout(dir_, self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(spacing)
        for w, stretch in widgets_with_stretch:
            self._lay.addWidget(w, stretch)
        self._stacked = False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        stacked = self.width() < self._breakpoint
        if stacked != self._stacked:
            self._stacked = stacked
            dir_ = QBoxLayout.Direction.TopToBottom if stacked else (
                QBoxLayout.Direction.RightToLeft if self.isRightToLeft() else QBoxLayout.Direction.LeftToRight)
            self._lay.setDirection(dir_)

class FlowLayout(QLayout):
    def __init__(self, parent=None, margin=0, hspacing=10, vspacing=10):
        super().__init__(parent)
        self._hspacing = hspacing
        self._vspacing = vspacing
        self._items = []
        self.setContentsMargins(margin, margin, margin, margin)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        size += QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    def _do_layout(self, rect, test_only):
        m = self.contentsMargins()
        effective = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())

        # پاس اول: تقسیم آیتم‌ها به ردیف‌ها + محاسبه‌ی عرض کل هر ردیف
        rows = []
        current_row = []
        current_w = 0
        for item in self._items:
            w = item.widget()
            if w is not None and w.isHidden():
                continue  # آیتم‌های مخفی (فیلترشده) جایی اشغال نکنند
            iw = item.sizeHint().width()
            added_w = iw if not current_row else iw + self._hspacing
            if current_row and current_w + added_w > effective.width():
                rows.append(current_row)
                current_row = [item]
                current_w = iw
            else:
                current_row.append(item)
                current_w += added_w
        if current_row:
            rows.append(current_row)

        # پاس دوم: هر ردیف را افقی وسط‌چین می‌کند (نه چسبیده به یک لبه)
        y = effective.top()
        for row in rows:
            row_w = sum(it.sizeHint().width() for it in row) + self._hspacing * (len(row) - 1)
            row_h = max(it.sizeHint().height() for it in row)
            x = effective.right() - max(0, (effective.width() - row_w) // 2)
            rtl = self.parentWidget() is None or self.parentWidget().isRightToLeft()
            for item in (row if rtl else reversed(row)):
                iw = item.sizeHint().width()
                ih = item.sizeHint().height()
                x -= iw
                if not test_only:
                    item.setGeometry(QRect(QPoint(x, y), QSize(iw, ih)))
                x -= self._hspacing
            y += row_h + self._vspacing

        total_h = (y - self._vspacing) - effective.top() if rows else 0
        return total_h + m.top() + m.bottom()

class Icon(QWidget):
    def __init__(self, name, size=18, color=None, stroke=1.6, filled=False, parent=None):
        super().__init__(parent)
        self.name = name
        self.color = QColor(color) if color else QColor(COLORS["secondary_text"])
        self.stroke = stroke
        self.filled = filled
        self.setFixedSize(size, size)

    def set_color(self, color):
        self.color = QColor(color)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.translate(w / 2, h / 2)
        a = min(w, h) / 2 * 0.82
        pen = QPen(self.color, self.stroke)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        name = self.name

        if name == "grid":
            cell, gap = a * 0.5, a * 0.18
            for dx in (-1, 1):
                for dy in (-1, 1):
                    x = dx * (cell / 2 + gap / 2)
                    y = dy * (cell / 2 + gap / 2)
                    p.drawRoundedRect(QRectF(x - cell / 2, y - cell / 2, cell, cell), 2, 2)
        elif name == "layers":
            for dy in (-a * 0.32, 0, a * 0.32):
                path = QPainterPath()
                path.moveTo(-a * 0.7, dy)
                path.lineTo(0, dy - a * 0.2)
                path.lineTo(a * 0.7, dy)
                path.lineTo(0, dy + a * 0.2)
                path.closeSubpath()
                p.drawPath(path)
        elif name == "plus":
            p.drawLine(QPointF(-a * 0.6, 0), QPointF(a * 0.6, 0))
            p.drawLine(QPointF(0, -a * 0.6), QPointF(0, a * 0.6))
        elif name == "gamepad":
            p.drawRoundedRect(QRectF(-a * 0.85, -a * 0.35, a * 1.7, a * 0.75), a * 0.35, a * 0.35)
            p.drawLine(QPointF(-a * 0.5, -a * 0.08), QPointF(-a * 0.5, a * 0.14))
            p.drawLine(QPointF(-a * 0.62, 0.03 * a), QPointF(-a * 0.38, 0.03 * a))
            p.setBrush(self.color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(a * 0.32, -0.02 * a), a * 0.06, a * 0.06)
            p.drawEllipse(QPointF(a * 0.55, 0.1 * a), a * 0.06, a * 0.06)
        elif name == "brain":
            p.drawEllipse(QRectF(-a * 0.6, -a * 0.55, a * 1.2, a * 1.15))
            p.drawLine(QPointF(0, -a * 0.5), QPointF(0, a * 0.55))
            p.drawArc(QRectF(-a * 0.32, -a * 0.28, a * 0.5, a * 0.42), 200 * 16, 160 * 16)
            p.drawArc(QRectF(-a * 0.18, a * 0.02, a * 0.5, a * 0.42), 20 * 16, 160 * 16)
        elif name == "chat":
            p.drawRoundedRect(QRectF(-a * 0.75, -a * 0.55, a * 1.5, a * 0.95), a * 0.22, a * 0.22)
            tail = QPainterPath()
            tail.moveTo(-a * 0.2, a * 0.4)
            tail.lineTo(-a * 0.4, a * 0.72)
            tail.lineTo(a * 0.05, a * 0.4)
            p.drawPath(tail)
        elif name == "gear":
            p.drawEllipse(QRectF(-a * 0.32, -a * 0.32, a * 0.64, a * 0.64))
            for i in range(8):
                ang = math.radians(i * 45)
                x1, y1 = math.cos(ang) * a * 0.42, math.sin(ang) * a * 0.42
                x2, y2 = math.cos(ang) * a * 0.68, math.sin(ang) * a * 0.68
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        elif name == "crown":
            path = QPainterPath()
            path.moveTo(-a * 0.62, a * 0.35)
            path.lineTo(-a * 0.62, -a * 0.02)
            path.lineTo(-a * 0.28, a * 0.16)
            path.lineTo(0, -a * 0.5)
            path.lineTo(a * 0.28, a * 0.16)
            path.lineTo(a * 0.62, -a * 0.02)
            path.lineTo(a * 0.62, a * 0.35)
            path.closeSubpath()
            p.drawPath(path)
        elif name == "refresh":
            r = a * 0.52
            p.drawArc(QRectF(-r, -r, r * 2, r * 2), 35 * 16, 135 * 16)
            ang1 = math.radians(35)
            x1, y1 = math.cos(ang1) * r, -math.sin(ang1) * r
            arr1 = QPainterPath()
            arr1.moveTo(x1, y1)
            arr1.lineTo(x1 + a * 0.24, y1 - a * 0.02)
            arr1.lineTo(x1 + a * 0.06, y1 + a * 0.22)
            arr1.closeSubpath()
            p.setBrush(self.color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawPath(arr1)

            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(pen)
            p.drawArc(QRectF(-r, -r, r * 2, r * 2), 215 * 16, 135 * 16)
            ang2 = math.radians(215)
            x2, y2 = math.cos(ang2) * r, -math.sin(ang2) * r
            arr2 = QPainterPath()
            arr2.moveTo(x2, y2)
            arr2.lineTo(x2 - a * 0.24, y2 + a * 0.02)
            arr2.lineTo(x2 - a * 0.06, y2 - a * 0.22)
            arr2.closeSubpath()
            p.setBrush(self.color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawPath(arr2)
        elif name == "power":
            p.drawArc(QRectF(-a * 0.5, -a * 0.5, a, a), -60 * 16, 300 * 16)
            p.drawLine(QPointF(0, -a * 0.55), QPointF(0, -a * 0.02))
        elif name == "copy":
            p.drawRoundedRect(QRectF(-a * 0.55, -a * 0.3, a * 0.72, a * 0.72), 2, 2)
            p.drawRoundedRect(QRectF(-a * 0.2, -a * 0.6, a * 0.72, a * 0.72), 2, 2)
        elif name == "clock":
            p.drawEllipse(QRectF(-a * 0.6, -a * 0.6, a * 1.2, a * 1.2))
            p.drawLine(QPointF(0, 0), QPointF(0, -a * 0.35))
            p.drawLine(QPointF(0, 0), QPointF(a * 0.28, a * 0.1))
        elif name == "chart":
            bars = [(-a * 0.5, a * 0.25), (-a * 0.15, a * 0.55), (a * 0.2, a * 0.4), (a * 0.55, a * 0.65)]
            base = a * 0.55
            for x, hgt in bars:
                p.drawLine(QPointF(x, base), QPointF(x, base - hgt))
        elif name == "shield":
            path = QPainterPath()
            path.moveTo(0, -a * 0.6)
            path.lineTo(a * 0.5, -a * 0.35)
            path.lineTo(a * 0.5, a * 0.05)
            path.cubicTo(a * 0.5, a * 0.42, a * 0.22, a * 0.58, 0, a * 0.68)
            path.cubicTo(-a * 0.22, a * 0.58, -a * 0.5, a * 0.42, -a * 0.5, a * 0.05)
            path.lineTo(-a * 0.5, -a * 0.35)
            path.closeSubpath()
            p.drawPath(path)
            p.drawLine(QPointF(-a * 0.18, 0.02 * a), QPointF(-a * 0.02, a * 0.2))
            p.drawLine(QPointF(-a * 0.02, a * 0.2), QPointF(a * 0.25, -a * 0.15))
        elif name == "pin":
            p.drawEllipse(QRectF(-a * 0.38, -a * 0.62, a * 0.76, a * 0.76))
            p.setBrush(self.color)
            p.drawEllipse(QPointF(0, -a * 0.24), a * 0.13, a * 0.13)
            p.setBrush(Qt.BrushStyle.NoBrush)
            path = QPainterPath()
            path.moveTo(-a * 0.22, a * 0.05)
            path.lineTo(0, a * 0.62)
            path.lineTo(a * 0.22, a * 0.05)
            p.drawPath(path)
        elif name == "info":
            p.drawEllipse(QRectF(-a * 0.6, -a * 0.6, a * 1.2, a * 1.2))
            p.drawLine(QPointF(0, -a * 0.05), QPointF(0, a * 0.35))
            p.setBrush(self.color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(0, -a * 0.3), a * 0.06, a * 0.06)
        elif name == "headset":
            p.drawArc(QRectF(-a * 0.55, -a * 0.55, a * 1.1, a * 1.05), 0, 180 * 16)
            p.drawLine(QPointF(-a * 0.55, 0), QPointF(-a * 0.55, a * 0.28))
            p.drawLine(QPointF(a * 0.55, 0), QPointF(a * 0.55, a * 0.28))
            p.drawRoundedRect(QRectF(-a * 0.68, a * 0.12, a * 0.24, a * 0.32), 3, 3)
            p.drawRoundedRect(QRectF(a * 0.44, a * 0.12, a * 0.24, a * 0.32), 3, 3)
        elif name == "exit":
            p.drawRoundedRect(QRectF(-a * 0.55, -a * 0.6, a * 0.6, a * 1.2), 3, 3)
            p.drawLine(QPointF(-a * 0.15, 0), QPointF(a * 0.55, 0))
            p.drawLine(QPointF(a * 0.28, -a * 0.22), QPointF(a * 0.55, 0))
            p.drawLine(QPointF(a * 0.28, a * 0.22), QPointF(a * 0.55, 0))
        elif name in ("star", "star_filled"):
            pts = []
            for i in range(10):
                ang = math.radians(-90 + i * 36)
                rad = a * 0.62 if i % 2 == 0 else a * 0.25
                pts.append(QPointF(math.cos(ang) * rad, math.sin(ang) * rad))
            path = QPainterPath()
            path.moveTo(pts[0])
            for pt in pts[1:]:
                path.lineTo(pt)
            path.closeSubpath()
            if name == "star_filled" or self.filled:
                p.setBrush(self.color)
                p.setPen(Qt.PenStyle.NoPen)
            p.drawPath(path)
        elif name == "wifi":
            for rad in (a * 0.68, a * 0.42, a * 0.16):
                span = 120
                p.drawArc(QRectF(-rad, -rad + a * 0.15, rad * 2, rad * 2), int((90 - span / 2) * 16), int(span * 16))
            p.setBrush(self.color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(0, a * 0.55), a * 0.07, a * 0.07)
        elif name == "bolt":
            path = QPainterPath()
            path.moveTo(a * 0.1, -a * 0.62)
            path.lineTo(-a * 0.35, a * 0.05)
            path.lineTo(0, a * 0.05)
            path.lineTo(-a * 0.12, a * 0.62)
            path.lineTo(a * 0.35, -a * 0.08)
            path.lineTo(a * 0.02, -a * 0.08)
            path.closeSubpath()
            p.setBrush(self.color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawPath(path)
        elif name == "cloud":
            p.drawEllipse(QRectF(-a * 0.55, -a * 0.1, a * 0.48, a * 0.48))
            p.drawEllipse(QRectF(-a * 0.15, -a * 0.38, a * 0.58, a * 0.58))
            p.drawEllipse(QRectF(a * 0.2, -a * 0.08, a * 0.42, a * 0.42))
            p.drawRoundedRect(QRectF(-a * 0.55, a * 0.1, a * 1.1, a * 0.32), a * 0.14, a * 0.14)
        elif name == "signal":
            bars = [a * 0.22, a * 0.42, a * 0.62, a * 0.82]
            for i, hgt in enumerate(bars):
                x = -a * 0.5 + i * a * 0.35
                p.drawLine(QPointF(x, a * 0.5), QPointF(x, a * 0.5 - hgt))
        elif name == "globe":
            p.drawEllipse(QRectF(-a * 0.55, -a * 0.55, a * 1.1, a * 1.1))
            p.drawLine(QPointF(-a * 0.55, 0), QPointF(a * 0.55, 0))
            p.drawEllipse(QRectF(-a * 0.25, -a * 0.55, a * 0.5, a * 1.1))
        elif name == "target":
            p.drawEllipse(QRectF(-a * 0.58, -a * 0.58, a * 1.16, a * 1.16))
            p.drawEllipse(QRectF(-a * 0.3, -a * 0.3, a * 0.6, a * 0.6))
            p.setBrush(self.color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(0, 0), a * 0.09, a * 0.09)
        elif name == "trend_up":
            path = QPainterPath()
            path.moveTo(-a * 0.55, a * 0.3)
            path.lineTo(-a * 0.1, -a * 0.05)
            path.lineTo(a * 0.15, a * 0.15)
            path.lineTo(a * 0.55, -a * 0.35)
            p.drawPath(path)
            arrow = QPainterPath()
            arrow.moveTo(a * 0.55, -a * 0.35)
            arrow.lineTo(a * 0.28, -a * 0.35)
            arrow.moveTo(a * 0.55, -a * 0.35)
            arrow.lineTo(a * 0.55, -a * 0.1)
            p.drawPath(arrow)
        elif name == "lock":
            p.drawRoundedRect(QRectF(-a * 0.42, -a * 0.02, a * 0.84, a * 0.62), 4, 4)
            p.drawArc(QRectF(-a * 0.26, -a * 0.55, a * 0.52, a * 0.56), 0, 180 * 16)
        elif name == "manage":
            p.drawEllipse(QRectF(-a * 0.3, -a * 0.3, a * 0.6, a * 0.6))
            for i in range(6):
                ang = math.radians(i * 60)
                x1, y1 = math.cos(ang) * a * 0.38, math.sin(ang) * a * 0.38
                x2, y2 = math.cos(ang) * a * 0.6, math.sin(ang) * a * 0.6
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        elif name == "dot":
            p.setBrush(self.color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(0, 0), a * 0.35, a * 0.35)
        elif name == "chevron_left":
            path = QPainterPath()
            path.moveTo(a * 0.25, -a * 0.55)
            path.lineTo(-a * 0.3, 0)
            path.lineTo(a * 0.25, a * 0.55)
            p.drawPath(path)
        elif name == "chevron_right":
            path = QPainterPath()
            path.moveTo(-a * 0.25, -a * 0.55)
            path.lineTo(a * 0.3, 0)
            path.lineTo(-a * 0.25, a * 0.55)
            p.drawPath(path)
        elif name == "search":
            p.drawEllipse(QRectF(-a * 0.55, -a * 0.55, a * 0.85, a * 0.85))
            p.drawLine(QPointF(a * 0.28, a * 0.28), QPointF(a * 0.62, a * 0.62))
        elif name == "sparkle":
            for ang, ln in ((0, 0.62), (90, 0.62), (180, 0.62), (270, 0.62)):
                rad = math.radians(ang)
                p.drawLine(QPointF(math.cos(rad) * a * 0.18, math.sin(rad) * a * 0.18),
                           QPointF(math.cos(rad) * a * ln, math.sin(rad) * a * ln))
            for ang in (45, 135, 225, 315):
                rad = math.radians(ang)
                p.drawLine(QPointF(math.cos(rad) * a * 0.12, math.sin(rad) * a * 0.12),
                           QPointF(math.cos(rad) * a * 0.32, math.sin(rad) * a * 0.32))
        elif name == "history":
            p.drawEllipse(QRectF(-a * 0.58, -a * 0.58, a * 1.16, a * 1.16))
            p.drawLine(QPointF(0, 0), QPointF(0, -a * 0.32))
            p.drawLine(QPointF(0, 0), QPointF(a * 0.26, a * 0.1))
        elif name == "key":
            p.drawEllipse(QRectF(-a * 0.62, -a * 0.3, a * 0.6, a * 0.6))
            p.drawLine(QPointF(-a * 0.08, a * 0.16), QPointF(a * 0.62, a * 0.16))
            p.drawLine(QPointF(a * 0.4, a * 0.16), QPointF(a * 0.4, a * 0.4))
            p.drawLine(QPointF(a * 0.62, a * 0.16), QPointF(a * 0.62, a * 0.36))
        elif name == "server":
            p.drawRoundedRect(QRectF(-a * 0.55, -a * 0.6, a * 1.1, a * 0.5), 3, 3)
            p.drawRoundedRect(QRectF(-a * 0.55, a * 0.1, a * 1.1, a * 0.5), 3, 3)
            p.setBrush(self.color)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(a * 0.3, -a * 0.35), a * 0.05, a * 0.05)
            p.drawEllipse(QPointF(a * 0.3, a * 0.35), a * 0.05, a * 0.05)
        elif name == "mic":
            p.drawRoundedRect(QRectF(-a * 0.2, -a * 0.6, a * 0.4, a * 0.72), a * 0.2, a * 0.2)
            p.drawArc(QRectF(-a * 0.42, -a * 0.25, a * 0.84, a * 0.72), 180 * 16, 180 * 16)
            p.drawLine(QPointF(0, a * 0.47), QPointF(0, a * 0.62))
            p.drawLine(QPointF(-a * 0.22, a * 0.62), QPointF(a * 0.22, a * 0.62))
        elif name == "user":
            p.drawEllipse(QRectF(-a * 0.28, -a * 0.62, a * 0.56, a * 0.56))
            path = QPainterPath()
            path.moveTo(-a * 0.5, a * 0.62)
            path.cubicTo(-a * 0.5, a * 0.12, a * 0.5, a * 0.12, a * 0.5, a * 0.62)
            p.drawPath(path)
        elif name == "trash":
            p.drawLine(QPointF(-a * 0.55, -a * 0.42), QPointF(a * 0.55, -a * 0.42))
            p.drawLine(QPointF(-a * 0.22, -a * 0.42), QPointF(-a * 0.16, -a * 0.62))
            p.drawLine(QPointF(a * 0.22, -a * 0.42), QPointF(a * 0.16, -a * 0.62))
            p.drawLine(QPointF(-a * 0.16, -a * 0.62), QPointF(a * 0.16, -a * 0.62))
            p.drawRoundedRect(QRectF(-a * 0.4, -a * 0.42, a * 0.8, a * 1.02), 3, 3)
            p.drawLine(QPointF(-a * 0.14, -a * 0.2), QPointF(-a * 0.14, a * 0.36))
            p.drawLine(QPointF(a * 0.14, -a * 0.2), QPointF(a * 0.14, a * 0.36))
        else:
            # گلیف‌های ابزارهای شبکه (ترمینال، مسیریابی، پورت و…) در icons_net.py هستند.
            draw_extra_icon(p, name, a, self.color)

class ToggleSwitch(QWidget):
    toggled_signal = pyqtSignal(bool)

    def __init__(self, checked=True, parent=None):
        super().__init__(parent)
        self.setFixedSize(42, 22)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._checked = checked
        self._pos = 1.0 if checked else 0.0
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._anim = QPropertyAnimation(self, b"pos")
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)

    def get_pos(self):
        return self._pos

    def set_pos(self, v):
        self._pos = v
        self.update()

    pos = pyqtProperty(float, get_pos, set_pos)

    def isChecked(self):
        return self._checked

    def setChecked(self, checked):
        self._checked = checked
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._toggle()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Space:
            if not event.isAutoRepeat():
                self._toggle()
            return
        super().keyPressEvent(event)

    def _toggle(self):
        self.setChecked(not self._checked)
        self.toggled_signal.emit(self._checked)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect()
        on_c = QColor(COLORS["primary_lime"])
        off_c = QColor(COLORS["off"])
        r = int(off_c.red() + (on_c.red() - off_c.red()) * self._pos)
        g = int(off_c.green() + (on_c.green() - off_c.green()) * self._pos)
        b = int(off_c.blue() + (on_c.blue() - off_c.blue()) * self._pos)
        p.setPen(Qt.PenStyle.NoPen)
        if self.hasFocus():
            p.setPen(QPen(QColor(COLORS["primary_text"]), 2))
        p.setBrush(QColor(r, g, b))
        p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        thumb_d = rect.height() - 6
        x = 3 + self._pos * (rect.width() - thumb_d - 6)
        p.setBrush(QColor(COLORS.get("thumb", "#FFFFFF")))
        p.setPen(QPen(qc("#000000", 28), 0.7))
        p.drawEllipse(QRectF(x, 3.0, float(thumb_d), float(thumb_d)))

class SparklineWidget(QWidget):
    def __init__(self, color=COLORS["primary_lime"], samples=30, parent=None):
        super().__init__(parent)
        self.color = QColor(color)
        # شروع با یک خط صاف و خنثی (نه دیتای رندوم ساختگی)؛ به‌محض اولین پینگ
        # واقعی، مقدار واقعی جایگزین می‌شود.
        self.data = [0.0 for _ in range(samples)]
        self.setMinimumSize(50, 16)

    def set_data(self, data):
        self.data = data
        self.update()

    def push(self, value):
        """افزودن یک مقدار واقعی جدید؛ اگر این اولین مقدار واقعی است (چارت هنوز
        صاف/خالی است)، کل چارت با همین مقدار پر می‌شود تا یک خط صاف واقعی
        داشته باشیم، نه یک پرش ناگهانی و گمراه‌کننده."""
        if all(v == 0.0 for v in self.data):
            self.data = [value] * len(self.data)
        else:
            self.data = self.data[1:] + [value]
        self.update()

    def set_color(self, color):
        self.color = QColor(color)
        self.update()

    def paintEvent(self, event):
        if not self.data:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        n = len(self.data)
        lo, hi = min(self.data), max(self.data)
        span = (hi - lo) or 1
        pts = []
        for i, v in enumerate(self.data):
            x = i / (n - 1) * (w - 10) + 5
            y = h - 3 - (v - lo) / span * (h - 6)
            pts.append(QPointF(x, y))
        path = QPainterPath()
        path.moveTo(pts[0])
        for i in range(1, len(pts)):
            prev, cur = pts[i - 1], pts[i]
            mid_x = (prev.x() + cur.x()) / 2
            path.cubicTo(mid_x, prev.y(), mid_x, cur.y(), cur.x(), cur.y())

        # subtle area fill below the curve for depth
        if h >= 18:
            fill_path = QPainterPath(path)
            fill_path.lineTo(pts[-1].x(), h)
            fill_path.lineTo(pts[0].x(), h)
            fill_path.closeSubpath()
            grad = QLinearGradient(0, 0, 0, h)
            grad.setColorAt(0.0, qc(self.color.name(), 58))
            grad.setColorAt(1.0, qc(self.color.name(), 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(grad)
            p.drawPath(fill_path)

        glow_pen = QPen(qc(self.color.name(), 48), 3.6)
        glow_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        glow_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(glow_pen)
        p.drawPath(path)
        pen = QPen(self.color, 1.7)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawPath(path)

class PingGauge(QWidget):
    def __init__(self, value=18, max_value=100, size=170, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.value = value               # مقدار هدف واقعی (برای منطق/متن دقیق بیرون از این ویجت)
        self._display_value = value      # مقدار در حال انیمیشن (برای رسم نرم)
        self.max_value = max_value
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(550)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_tick)

    def set_value(self, v):
        old = self._display_value
        self.value = v
        self._anim.stop()
        self._anim.setStartValue(float(old))
        self._anim.setEndValue(float(v))
        self._anim.start()

    def _on_anim_tick(self, val):
        self._display_value = val
        self.update()

    def quality(self):
        v = self._display_value
        if v <= 30:
            return tr('عالی'), COLORS["primary_lime"]
        elif v <= 70:
            return tr('متوسط'), COLORS["warning"]
        return tr('ضعیف'), COLORS["danger"]

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.width()
        margin = s * 0.09
        rect = QRectF(margin, margin, s - 2 * margin, s - 2 * margin)
        start_angle = 135
        span_angle = 270

        track_c = QColor(COLORS["primary_text"])
        p.save()
        p.translate(s / 2, s / 2)
        rad_out = rect.width() / 2 + 5
        rad_in = rect.width() / 2 - 1
        for i in range(17):
            ang = start_angle + span_angle * i / 16
            rr = math.radians(ang)
            x1, y1 = math.cos(-rr) * rad_in, math.sin(-rr) * rad_in
            x2, y2 = math.cos(-rr) * rad_out, math.sin(-rr) * rad_out
            tick_c = QColor(track_c)
            tick_c.setAlpha(40 if i % 4 == 0 else 20)
            p.setPen(QPen(tick_c, 1.6 if i % 4 == 0 else 1.2))
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        p.restore()

        bg_arc_c = QColor(track_c)
        bg_arc_c.setAlpha(24)
        pen_bg = QPen(bg_arc_c)
        pen_bg.setWidth(max(6, int(s * 0.068)))
        pen_bg.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen_bg)
        p.drawArc(rect, -start_angle * 16, -span_angle * 16)

        q_text, q_color = self.quality()
        has_val = self._display_value > 0.1
        if has_val:
            gradient = QConicalGradient(QPointF(rect.center()), 135)
            gradient.setColorAt(0.0, QColor(COLORS["primary_lime"]))
            gradient.setColorAt(0.55, QColor(COLORS["warning"]))
            gradient.setColorAt(1.0, QColor(COLORS["danger"]))
            pen_fg = QPen(QBrush(gradient), max(7, int(s * 0.072)))
            pen_fg.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen_fg)
            ratio = max(0.03, min(self._display_value / self.max_value, 1.0))
            p.drawArc(rect, -start_angle * 16, int(-span_angle * ratio * 16))
        p.setPen(QColor(COLORS["primary_text"] if has_val else COLORS["muted_text"]))
        p.setFont(pick_font(max(13, int(s * 0.19)), QFont.Weight.Bold))
        val_rect = QRectF(0, s * 0.27, s, s * 0.28)
        p.drawText(val_rect, Qt.AlignmentFlag.AlignCenter, str(int(round(self._display_value))) if has_val else "—")

        p.setPen(QColor(COLORS["secondary_text"]))
        p.setFont(pick_font(max(8, int(s * 0.072))))
        p.drawText(QRectF(0, s * 0.53, s, s * 0.11), Qt.AlignmentFlag.AlignCenter, "ms")

        p.setPen(QColor(q_color if has_val else COLORS["muted_text"]))
        p.setFont(pick_font(max(8, int(s * 0.082)), QFont.Weight.Bold))
        p.drawText(QRectF(0, s * 0.65, s, s * 0.14), Qt.AlignmentFlag.AlignCenter, q_text if has_val else tr('آماده'))

        p.setPen(QColor(COLORS["muted_text"]))
        p.setFont(pick_font(max(7, int(s * 0.058))))
        p.drawText(QRectF(margin, s * 0.83, 28, 16), Qt.AlignmentFlag.AlignLeft, "0")
        p.drawText(QRectF(s - margin - 28, s * 0.83, 28, 16),
                   Qt.AlignmentFlag.AlignRight, str(int(self.max_value)))

class LogoWidget(QWidget):
    def __init__(self,size=44,parent=None):
        super().__init__(parent)
        from PyQt6.QtGui import QIcon
        from dns_backend import resource_path
        self.logo = QIcon(resource_path("icon.ico"))
        self.setFixedSize(size,size)

    def paintEvent(self,event):
        self.logo.paint(QPainter(self),self.rect())

class NeuralOrbWidget(QWidget):
    def __init__(self, size=56, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(70)

    def _tick(self):
        self._phase = (self._phase + 0.012) % 1.0
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.width()
        cx, cy = s / 2, s / 2
        pulse = 0.5 + 0.5 * math.sin(self._phase * 2 * math.pi)

        glow = QRadialGradient(cx, cy, s * 0.55)
        glow.setColorAt(0, qc(COLORS["primary_lime"], int(55 + 35 * pulse)))
        glow.setColorAt(1, qc(COLORS["primary_lime"], 0))
        p.setBrush(QBrush(glow))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), s * 0.5, s * 0.5)

        for i, rad in enumerate([s * 0.4, s * 0.3, s * 0.2]):
            pen = QPen(qc(COLORS["cyan"] if i % 2 else COLORS["primary_lime"], 120), 1.2)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), rad, rad)

        nodes = []
        for i in range(6):
            ang = self._phase * 2 * math.pi + i * (2 * math.pi / 6)
            rr = s * 0.28
            nodes.append(QPointF(cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
        pen = QPen(qc(COLORS["cyan"], 80), 1)
        p.setPen(pen)
        for i in range(len(nodes)):
            p.drawLine(nodes[i], nodes[(i + 1) % len(nodes)])
            p.drawLine(QPointF(cx, cy), nodes[i])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(COLORS["primary_lime"]))
        for n in nodes:
            p.drawEllipse(n, 2.6, 2.6)
        p.setBrush(QColor(COLORS["cyan"]))
        p.drawEllipse(QPointF(cx, cy), 4, 4)

class AvatarBadge(QWidget):
    """Circular avatar hosting a unified line icon."""

    def __init__(self, icon_name, color, size=44, parent=None):
        super().__init__(parent)
        self.icon_name = icon_name
        self.color = QColor(color)
        self.setFixedSize(size, size)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.width()
        p.setBrush(qc(self.color.name(), 28))
        p.setPen(QPen(qc(self.color.name(), 120), 1))
        p.drawEllipse(1, 1, s - 2, s - 2)
        p.translate(s / 2, s / 2)
        a = s * 0.28
        pen = QPen(self.color, 1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        _draw_mini_icon(p, self.icon_name, a, self.color)

def _draw_mini_icon(p, name, a, color):
    """Small subset of icon drawing reused inline (avatar / badges)."""
    if name == "gamepad":
        p.drawRoundedRect(QRectF(-a * 0.85, -a * 0.35, a * 1.7, a * 0.75), a * 0.35, a * 0.35)
        p.setBrush(color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(a * 0.32, -0.02 * a), a * 0.07, a * 0.07)
        p.drawEllipse(QPointF(a * 0.55, 0.1 * a), a * 0.07, a * 0.07)
    elif name == "bolt":
        path = QPainterPath()
        path.moveTo(a * 0.1, -a * 0.62)
        path.lineTo(-a * 0.35, a * 0.05)
        path.lineTo(0, a * 0.05)
        path.lineTo(-a * 0.12, a * 0.62)
        path.lineTo(a * 0.35, -a * 0.08)
        path.lineTo(a * 0.02, -a * 0.08)
        path.closeSubpath()
        p.setBrush(color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPath(path)
    elif name == "shield":
        path = QPainterPath()
        path.moveTo(0, -a * 0.6)
        path.lineTo(a * 0.5, -a * 0.35)
        path.lineTo(a * 0.5, a * 0.05)
        path.cubicTo(a * 0.5, a * 0.42, a * 0.22, a * 0.58, 0, a * 0.68)
        path.cubicTo(-a * 0.22, a * 0.58, -a * 0.5, a * 0.42, -a * 0.5, a * 0.05)
        path.lineTo(-a * 0.5, -a * 0.35)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "cloud":
        p.drawEllipse(QRectF(-a * 0.55, -a * 0.1, a * 0.48, a * 0.48))
        p.drawEllipse(QRectF(-a * 0.15, -a * 0.38, a * 0.58, a * 0.58))
        p.drawEllipse(QRectF(a * 0.2, -a * 0.08, a * 0.42, a * 0.42))
        p.drawRoundedRect(QRectF(-a * 0.55, a * 0.1, a * 1.1, a * 0.32), a * 0.14, a * 0.14)
    elif name == "signal":
        bars = [a * 0.22, a * 0.42, a * 0.62, a * 0.82]
        for i, hgt in enumerate(bars):
            x = -a * 0.5 + i * a * 0.35
            p.drawLine(QPointF(x, a * 0.5), QPointF(x, a * 0.5 - hgt))
    elif name == "globe":
        p.drawEllipse(QRectF(-a * 0.55, -a * 0.55, a * 1.1, a * 1.1))
        p.drawLine(QPointF(-a * 0.55, 0), QPointF(a * 0.55, 0))
        p.drawEllipse(QRectF(-a * 0.25, -a * 0.55, a * 0.5, a * 1.1))
    elif name == "lock":
        p.drawRoundedRect(QRectF(-a * 0.42, -a * 0.02, a * 0.84, a * 0.62), 4, 4)
        p.drawArc(QRectF(-a * 0.26, -a * 0.55, a * 0.52, a * 0.56), 0, 180 * 16)
    elif name == "target":
        p.drawEllipse(QRectF(-a * 0.58, -a * 0.58, a * 1.16, a * 1.16))
        p.drawEllipse(QRectF(-a * 0.3, -a * 0.3, a * 0.6, a * 0.6))
        p.setBrush(color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(0, 0), a * 0.09, a * 0.09)
    elif name == "crown":
        path = QPainterPath()
        path.moveTo(-a * 0.6, a * 0.35)
        path.lineTo(-a * 0.6, -a * 0.05)
        path.lineTo(-a * 0.28, a * 0.18)
        path.lineTo(0, -a * 0.45)
        path.lineTo(a * 0.28, a * 0.18)
        path.lineTo(a * 0.6, -a * 0.05)
        path.lineTo(a * 0.6, a * 0.35)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "server":
        p.drawRoundedRect(QRectF(-a * 0.55, -a * 0.55, a * 1.1, a * 0.44), 3, 3)
        p.drawRoundedRect(QRectF(-a * 0.55, a * 0.08, a * 1.1, a * 0.44), 3, 3)
        p.setBrush(color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(a * 0.3, -a * 0.33), a * 0.05, a * 0.05)
        p.drawEllipse(QPointF(a * 0.3, a * 0.3), a * 0.05, a * 0.05)
    elif name == "key":
        p.drawEllipse(QRectF(-a * 0.55, -a * 0.28, a * 0.55, a * 0.55))
        p.drawLine(QPointF(-a * 0.05, a * 0.14), QPointF(a * 0.58, a * 0.14))
        p.drawLine(QPointF(a * 0.35, a * 0.14), QPointF(a * 0.35, a * 0.36))
    elif name == "brain":
        p.drawEllipse(QRectF(-a * 0.55, -a * 0.5, a * 1.1, a * 1.0))
        p.drawLine(QPointF(0, -a * 0.5), QPointF(0, a * 0.5))
    elif name == "user":
        p.drawEllipse(QRectF(-a * 0.28, -a * 0.62, a * 0.56, a * 0.56))
        path = QPainterPath()
        path.moveTo(-a * 0.5, a * 0.62)
        path.cubicTo(-a * 0.5, a * 0.12, a * 0.5, a * 0.12, a * 0.5, a * 0.62)
        p.drawPath(path)
    elif name == "trend_up":
        path = QPainterPath()
        path.moveTo(-a * 0.6, a * 0.35)
        path.lineTo(-a * 0.15, -a * 0.15)
        path.lineTo(a * 0.15, a * 0.15)
        path.lineTo(a * 0.6, -a * 0.45)
        p.drawPath(path)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(a * 0.25, -a * 0.45), QPointF(a * 0.6, -a * 0.45))
        p.drawLine(QPointF(a * 0.6, -a * 0.45), QPointF(a * 0.6, -a * 0.1))
    elif name == "refresh":
        p.drawArc(QRectF(-a * 0.5, -a * 0.5, a * 1.0, a * 1.0), 40 * 16, 280 * 16)
        p.setBrush(color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(a * 0.42, -a * 0.28), a * 0.09, a * 0.09)
    elif name == "chart":
        p.drawLine(QPointF(-a * 0.5, a * 0.55), QPointF(-a * 0.5, -a * 0.55))
        p.drawLine(QPointF(-a * 0.5, a * 0.55), QPointF(a * 0.55, a * 0.55))
        p.drawLine(QPointF(-a * 0.3, a * 0.25), QPointF(-a * 0.05, -a * 0.05))
        p.drawLine(QPointF(-a * 0.05, -a * 0.05), QPointF(a * 0.2, a * 0.15))
        p.drawLine(QPointF(a * 0.2, a * 0.15), QPointF(a * 0.5, -a * 0.35))
    elif name == "search":
        p.drawEllipse(QRectF(-a * 0.5, -a * 0.5, a * 0.75, a * 0.75))
        p.drawLine(QPointF(a * 0.18, a * 0.18), QPointF(a * 0.55, a * 0.55))
    elif name == "pin":
        path = QPainterPath()
        path.moveTo(0, a * 0.6)
        path.cubicTo(-a * 0.5, a * 0.05, -a * 0.4, -a * 0.6, 0, -a * 0.6)
        path.cubicTo(a * 0.4, -a * 0.6, a * 0.5, a * 0.05, 0, a * 0.6)
        p.drawPath(path)
    elif name == "trash":
        p.drawLine(QPointF(-a * 0.55, -a * 0.42), QPointF(a * 0.55, -a * 0.42))
        p.drawLine(QPointF(-a * 0.22, -a * 0.42), QPointF(-a * 0.16, -a * 0.62))
        p.drawLine(QPointF(a * 0.22, -a * 0.42), QPointF(a * 0.16, -a * 0.62))
        p.drawLine(QPointF(-a * 0.16, -a * 0.62), QPointF(a * 0.16, -a * 0.62))
        p.drawRoundedRect(QRectF(-a * 0.4, -a * 0.42, a * 0.8, a * 1.02), 3, 3)
        p.drawLine(QPointF(-a * 0.14, -a * 0.2), QPointF(-a * 0.14, a * 0.36))
        p.drawLine(QPointF(a * 0.14, -a * 0.2), QPointF(a * 0.14, a * 0.36))
        p.setBrush(color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(0, -a * 0.18), a * 0.13, a * 0.13)
    elif name == "layers":
        for dy in (-a * 0.22, 0, a * 0.22):
            path = QPainterPath()
            path.moveTo(-a * 0.5, dy)
            path.lineTo(0, dy - a * 0.16)
            path.lineTo(a * 0.5, dy)
            path.lineTo(0, dy + a * 0.16)
            path.closeSubpath()
            p.drawPath(path)
    else:
        draw_extra_icon(p, name, a, color)

class CountryBadge(QWidget):
    """Compact country indicator (letters + quality-colored ring) — replaces flag emoji."""

    def __init__(self, code, color, size=36, parent=None):
        super().__init__(parent)
        self.code = code
        self.color = QColor(color)
        self.setFixedSize(size, size)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        s = self.width()
        bg_c = QColor(COLORS["primary_text"])
        bg_c.setAlpha(12)
        p.setBrush(bg_c)
        p.setPen(QPen(qc(self.color.name(), 150), 1.4))
        p.drawEllipse(1, 1, s - 2, s - 2)
        p.setPen(QColor(COLORS["primary_text"]))
        p.setFont(pick_font(max(9, int(s * 0.33)), QFont.Weight.Bold))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.code)

class FlagIcon(QWidget):
    """Small rounded flag swatch (horizontal stripes) — avoids relying on emoji flag glyphs."""

    STRIPES = {
        "IR": ["#239F40", "#FFFFFF", "#DA0000"],
        "DE": ["#000000", "#DD0000", "#FFCE00"],
        "TR": ["#E30A17", "#E30A17", "#E30A17"],
        "NL": ["#21468B", "#FFFFFF", "#AE1C28"],
        "US": ["#B22234", "#FFFFFF", "#3C3B6E"],
        "GB": ["#00247D", "#FFFFFF", "#CF142B"],
    }

    def __init__(self, code, w=20, h=14, parent=None):
        super().__init__(parent)
        self.code = (code or "").upper()
        self.setFixedSize(w, h)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        stripes = self.STRIPES.get(self.code, ["#556070", "#556070", "#556070"])
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), 3, 3)
        p.setClipPath(path)
        band_h = h / 3
        for i, col in enumerate(stripes):
            p.fillRect(QRectF(0, i * band_h, w, band_h + 0.5), QColor(col))
        p.setClipping(False)
        bc = QColor(COLORS["primary_text"])
        bc.setAlpha(38)
        p.setPen(QPen(bc, 0.8))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 3, 3)
