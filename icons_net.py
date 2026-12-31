#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""آیکون‌های تازه‌ی «دستیار شبکه».

مجموعه‌ی آیکون‌های اصلی در `widgets_basic.py` نوشته شده و برای DNS کافی بود؛
ابزارهای شبکه‌ی تازه (ترمینال، مسیریابی، فایروال، پورت، اسکنر و…) گلیف
خودشان را لازم دارند. به‌جای بزرگ‌تر کردن آن فایل چندصدخطی، همه‌ی گلیف‌های تازه
اینجا جمع شده‌اند و `widgets_basic` فقط در انتهای زنجیره‌ی خودش این تابع را
به‌عنوان مسیر پشتیبان صدا می‌زند.

همه‌ی گلیف‌ها در مختصات مرکز-صفر و در محدوده‌ی [-a, +a] کشیده می‌شوند تا با
آیکون‌های موجود دقیقاً هم‌مقیاس باشند.
"""

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QPainterPath


def draw_extra_icon(p, name, a, color):
    """گلیف‌های تازه را می‌کشد. اگر نام ناشناخته باشد `False` برمی‌گرداند."""
    drawer = _DRAWERS.get(name)
    if drawer is None:
        return False
    drawer(p, a, color)
    return True


def has_icon(name):
    return name in _DRAWERS


# ---------------------------------------------------------------------------
# گلیف‌ها
# ---------------------------------------------------------------------------

def _wifi(p, a, color):
    for radius in (0.62, 0.4):
        rect = QRectF(-a * radius, -a * radius * 0.8, a * radius * 2, a * radius * 1.6)
        p.drawArc(rect, 30 * 16, 120 * 16)
    p.setBrush(color)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(0, a * 0.42), a * 0.1, a * 0.1)


def _manage(p, a, color):
    """سه اسلایدر افقی — نماد «تنظیم و مدیریت»."""
    for index, dy in enumerate((-a * 0.42, 0, a * 0.42)):
        p.drawLine(QPointF(-a * 0.6, dy), QPointF(a * 0.6, dy))
        knob_x = (-a * 0.22, a * 0.28, -a * 0.05)[index]
        p.setBrush(color)
        p.drawEllipse(QPointF(knob_x, dy), a * 0.13, a * 0.13)
        p.setBrush(Qt.BrushStyle.NoBrush)


def _info(p, a, color):
    p.drawEllipse(QRectF(-a * 0.62, -a * 0.62, a * 1.24, a * 1.24))
    p.setBrush(color)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(0, -a * 0.3), a * 0.09, a * 0.09)
    p.drawRoundedRect(QRectF(-a * 0.08, -a * 0.08, a * 0.16, a * 0.52), a * 0.08, a * 0.08)


def _plus(p, a, color):
    p.drawLine(QPointF(-a * 0.55, 0), QPointF(a * 0.55, 0))
    p.drawLine(QPointF(0, -a * 0.55), QPointF(0, a * 0.55))


def _power(p, a, color):
    p.drawArc(QRectF(-a * 0.55, -a * 0.5, a * 1.1, a * 1.1), 300 * 16, 300 * 16)
    p.drawLine(QPointF(0, -a * 0.62), QPointF(0, -a * 0.05))


def _gear(p, a, color):
    p.drawEllipse(QRectF(-a * 0.26, -a * 0.26, a * 0.52, a * 0.52))
    for index in range(8):
        angle = math.radians(index * 45)
        inner, outer = a * 0.42, a * 0.66
        p.drawLine(QPointF(math.cos(angle) * inner, math.sin(angle) * inner),
                   QPointF(math.cos(angle) * outer, math.sin(angle) * outer))


def _grid(p, a, color):
    cell = a * 0.5
    gap = a * 0.1
    for dx in (-1, 1):
        for dy in (-1, 1):
            p.drawRoundedRect(
                QRectF(dx * (gap / 2) - (cell if dx < 0 else 0), dy * (gap / 2) - (cell if dy < 0 else 0),
                       cell, cell), 2, 2)


def _terminal(p, a, color):
    p.drawRoundedRect(QRectF(-a * 0.7, -a * 0.55, a * 1.4, a * 1.1), a * 0.16, a * 0.16)
    path = QPainterPath()
    path.moveTo(-a * 0.42, -a * 0.22)
    path.lineTo(-a * 0.14, a * 0.02)
    path.lineTo(-a * 0.42, a * 0.26)
    p.drawPath(path)
    p.drawLine(QPointF(a * 0.02, a * 0.28), QPointF(a * 0.44, a * 0.28))


def _route(p, a, color):
    """دو گره و یک مسیر پله‌ای بینشان — نماد جدول مسیریابی."""
    p.setBrush(color)
    p.drawEllipse(QPointF(-a * 0.5, -a * 0.45), a * 0.15, a * 0.15)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(a * 0.5, a * 0.45), a * 0.16, a * 0.16)
    path = QPainterPath()
    path.moveTo(-a * 0.5, -a * 0.28)
    path.lineTo(-a * 0.5, a * 0.1)
    path.lineTo(a * 0.5, a * 0.1)
    path.lineTo(a * 0.5, a * 0.26)
    p.drawPath(path)


def _firewall(p, a, color):
    """دیوار آجری — بلافاصله به‌عنوان فایروال خوانده می‌شود."""
    p.drawRoundedRect(QRectF(-a * 0.68, -a * 0.55, a * 1.36, a * 1.1), a * 0.1, a * 0.1)
    p.drawLine(QPointF(-a * 0.68, -a * 0.18), QPointF(a * 0.68, -a * 0.18))
    p.drawLine(QPointF(-a * 0.68, a * 0.18), QPointF(a * 0.68, a * 0.18))
    p.drawLine(QPointF(-a * 0.22, -a * 0.55), QPointF(-a * 0.22, -a * 0.18))
    p.drawLine(QPointF(a * 0.22, -a * 0.55), QPointF(a * 0.22, -a * 0.18))
    p.drawLine(QPointF(0, -a * 0.18), QPointF(0, a * 0.18))
    p.drawLine(QPointF(-a * 0.44, a * 0.18), QPointF(-a * 0.44, a * 0.55))
    p.drawLine(QPointF(a * 0.44, a * 0.18), QPointF(a * 0.44, a * 0.55))


def _plug(p, a, color):
    """دوشاخه — نماد پورت و اتصال."""
    p.drawLine(QPointF(-a * 0.26, -a * 0.66), QPointF(-a * 0.26, -a * 0.24))
    p.drawLine(QPointF(a * 0.26, -a * 0.66), QPointF(a * 0.26, -a * 0.24))
    p.drawRoundedRect(QRectF(-a * 0.46, -a * 0.24, a * 0.92, a * 0.5), a * 0.1, a * 0.1)
    p.drawArc(QRectF(-a * 0.36, a * 0.04, a * 0.72, a * 0.7), 180 * 16, 180 * 16)
    p.drawLine(QPointF(0, a * 0.48), QPointF(0, a * 0.68))


def _tools(p, a, color):
    """آچار — دسته‌ی «ابزارها»."""
    path = QPainterPath()
    path.moveTo(a * 0.52, -a * 0.56)
    path.lineTo(a * 0.2, -a * 0.24)
    path.lineTo(a * 0.38, -a * 0.06)
    path.lineTo(a * 0.7, -a * 0.38)
    p.drawPath(path)
    p.drawArc(QRectF(a * 0.16, -a * 0.62, a * 0.6, a * 0.6), 30 * 16, 260 * 16)
    p.drawLine(QPointF(a * 0.28, -a * 0.14), QPointF(-a * 0.56, a * 0.62))
    p.drawLine(QPointF(-a * 0.62, a * 0.42), QPointF(-a * 0.4, a * 0.68))


def _rocket(p, a, color):
    path = QPainterPath()
    path.moveTo(0, -a * 0.68)
    path.cubicTo(a * 0.42, -a * 0.28, a * 0.36, a * 0.18, a * 0.2, a * 0.44)
    path.lineTo(-a * 0.2, a * 0.44)
    path.cubicTo(-a * 0.36, a * 0.18, -a * 0.42, -a * 0.28, 0, -a * 0.68)
    p.drawPath(path)
    p.drawLine(QPointF(-a * 0.2, a * 0.2), QPointF(-a * 0.52, a * 0.56))
    p.drawLine(QPointF(a * 0.2, a * 0.2), QPointF(a * 0.52, a * 0.56))
    p.setBrush(color)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(0, -a * 0.16), a * 0.11, a * 0.11)


def _radar(p, a, color):
    for radius in (0.28, 0.5, 0.7):
        p.drawArc(QRectF(-a * radius, -a * radius, a * radius * 2, a * radius * 2), 0, 360 * 16)
    p.drawLine(QPointF(0, 0), QPointF(a * 0.52, -a * 0.46))
    p.setBrush(color)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(0, 0), a * 0.08, a * 0.08)


def _list(p, a, color):
    for dy in (-a * 0.42, 0, a * 0.42):
        p.setBrush(color)
        p.drawEllipse(QPointF(-a * 0.52, dy), a * 0.08, a * 0.08)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(-a * 0.28, dy), QPointF(a * 0.6, dy))


def _download(p, a, color):
    p.drawLine(QPointF(0, -a * 0.62), QPointF(0, a * 0.24))
    path = QPainterPath()
    path.moveTo(-a * 0.3, -a * 0.06)
    path.lineTo(0, a * 0.26)
    path.lineTo(a * 0.3, -a * 0.06)
    p.drawPath(path)
    p.drawLine(QPointF(-a * 0.55, a * 0.58), QPointF(a * 0.55, a * 0.58))


def _upload(p, a, color):
    p.drawLine(QPointF(0, a * 0.28), QPointF(0, -a * 0.58))
    path = QPainterPath()
    path.moveTo(-a * 0.3, -a * 0.26)
    path.lineTo(0, -a * 0.6)
    path.lineTo(a * 0.3, -a * 0.26)
    p.drawPath(path)
    p.drawLine(QPointF(-a * 0.55, a * 0.6), QPointF(a * 0.55, a * 0.6))


def _activity(p, a, color):
    """خط ضربان — نماد پایش زنده و کیفیت اتصال."""
    path = QPainterPath()
    path.moveTo(-a * 0.68, 0)
    path.lineTo(-a * 0.3, 0)
    path.lineTo(-a * 0.12, -a * 0.5)
    path.lineTo(a * 0.1, a * 0.5)
    path.lineTo(a * 0.28, 0)
    path.lineTo(a * 0.68, 0)
    p.drawPath(path)


def _link(p, a, color):
    p.drawArc(QRectF(-a * 0.66, -a * 0.34, a * 0.72, a * 0.68), 60 * 16, 240 * 16)
    p.drawArc(QRectF(-a * 0.06, -a * 0.34, a * 0.72, a * 0.68), 240 * 16, 240 * 16)
    p.drawLine(QPointF(-a * 0.2, 0), QPointF(a * 0.2, 0))


def _filter(p, a, color):
    path = QPainterPath()
    path.moveTo(-a * 0.62, -a * 0.5)
    path.lineTo(a * 0.62, -a * 0.5)
    path.lineTo(a * 0.16, a * 0.02)
    path.lineTo(a * 0.16, a * 0.56)
    path.lineTo(-a * 0.16, a * 0.34)
    path.lineTo(-a * 0.16, a * 0.02)
    path.closeSubpath()
    p.drawPath(path)


def _clock(p, a, color):
    p.drawEllipse(QRectF(-a * 0.62, -a * 0.62, a * 1.24, a * 1.24))
    p.drawLine(QPointF(0, 0), QPointF(0, -a * 0.34))
    p.drawLine(QPointF(0, 0), QPointF(a * 0.28, a * 0.12))


def _play(p, a, color):
    path = QPainterPath()
    path.moveTo(-a * 0.32, -a * 0.55)
    path.lineTo(a * 0.55, 0)
    path.lineTo(-a * 0.32, a * 0.55)
    path.closeSubpath()
    p.drawPath(path)


def _stop(p, a, color):
    p.drawRoundedRect(QRectF(-a * 0.44, -a * 0.44, a * 0.88, a * 0.88), a * 0.12, a * 0.12)


def _save(p, a, color):
    p.drawRoundedRect(QRectF(-a * 0.6, -a * 0.6, a * 1.2, a * 1.2), a * 0.12, a * 0.12)
    p.drawRoundedRect(QRectF(-a * 0.3, -a * 0.6, a * 0.6, a * 0.42), a * 0.05, a * 0.05)
    p.drawRoundedRect(QRectF(-a * 0.36, a * 0.06, a * 0.72, a * 0.54), a * 0.05, a * 0.05)


def _sparkle(p, a, color):
    for angle in (0, 90, 180, 270):
        rad = math.radians(angle)
        p.drawLine(QPointF(math.cos(rad) * a * 0.18, math.sin(rad) * a * 0.18),
                   QPointF(math.cos(rad) * a * 0.62, math.sin(rad) * a * 0.62))
    for angle in (45, 135, 225, 315):
        rad = math.radians(angle)
        p.drawLine(QPointF(math.cos(rad) * a * 0.12, math.sin(rad) * a * 0.12),
                   QPointF(math.cos(rad) * a * 0.32, math.sin(rad) * a * 0.32))


def _file(p, a, color):
    path = QPainterPath()
    path.moveTo(-a * 0.44, -a * 0.66)
    path.lineTo(a * 0.16, -a * 0.66)
    path.lineTo(a * 0.5, -a * 0.3)
    path.lineTo(a * 0.5, a * 0.66)
    path.lineTo(-a * 0.44, a * 0.66)
    path.closeSubpath()
    p.drawPath(path)
    p.drawLine(QPointF(a * 0.16, -a * 0.66), QPointF(a * 0.16, -a * 0.3))
    p.drawLine(QPointF(a * 0.16, -a * 0.3), QPointF(a * 0.5, -a * 0.3))


_DRAWERS = {
    "wifi": _wifi, "manage": _manage, "info": _info, "plus": _plus,
    "power": _power, "gear": _gear, "grid": _grid, "terminal": _terminal,
    "route": _route, "firewall": _firewall, "plug": _plug, "tools": _tools,
    "rocket": _rocket, "radar": _radar, "list": _list, "download": _download,
    "upload": _upload, "activity": _activity, "link": _link, "filter": _filter,
    "clock": _clock, "play": _play, "stop": _stop, "save": _save, "file": _file,
    "sparkle": _sparkle,
}
