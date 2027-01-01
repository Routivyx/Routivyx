#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""توابع کمکی مشترک UI: فونت، انیمیشن عدد، سایه، کارت‌ها، لیبل‌های RTL/LTR، اسکرول."""

from i18n import ui_direction, leading_edge, TEXT_DIR, TEXT_ALIGN

import os

from PyQt6.QtWidgets import (
    QComboBox, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QScrollArea
)

from PyQt6.QtCore import (
    QEasingCurve, QVariantAnimation, Qt
)

from PyQt6.QtGui import (
    QColor, QFont, QFontDatabase, QPainter, QPainterPath
)

import dns_backend as backend

from theme import COLORS



FONT_FAMILY = "Vazirmatn"

FONT_FALLBACK_CHAIN = "'Vazirmatn', 'Tahoma', 'Segoe UI', Arial"

def load_app_fonts():
    """
    اگر فایل‌های واقعی فونت Vazirmatn کنار برنامه باشند (پوشه‌ی fonts یا کنار
    main.py/exe)، آن‌ها را واقعاً در Qt ثبت می‌کند. در غیر این صورت (فایل فونت
    موجود نیست)، برنامه‌ی خوانا و بدون کرش با Tahoma/Segoe UI ادامه می‌یابد،
    که برخلاف نبود ثبت فونت، برای فارسی واضح و خوانا هستند.
    """
    global FONT_FAMILY
    candidates = []
    search_dirs = [backend.resource_path("fonts"), backend.resource_path(""), os.path.dirname(os.path.abspath(__file__))]
    for d in search_dirs:
        if not os.path.isdir(d):
            continue
        for fname in os.listdir(d):
            if "vazirmatn" in fname.lower() and fname.lower().endswith((".ttf", ".otf")):
                candidates.append(os.path.join(d, fname))

    loaded_family = None
    for path in candidates:
        font_id = QFontDatabase.addApplicationFont(path)
        if font_id != -1:
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                loaded_family = families[0]

    if loaded_family:
        FONT_FAMILY = loaded_family
        return f"'{loaded_family}', 'Tahoma', 'Segoe UI', Arial"
    return FONT_FALLBACK_CHAIN

def animate_number_text(label, to_val, suffix=" ms", duration=450):
    """
    مقدار عددی یک QLabel را به‌جای پرش ناگهانی، با شمارش نرم به مقدار جدید
    می‌رساند (برای همه‌ی نمایش‌های پینگ در برنامه استفاده می‌شود).
    """
    to_val = float(to_val)
    try:
        current_text = label.text().split()[0]
        from_val = float(current_text) if current_text.replace(".", "", 1).isdigit() else to_val
    except Exception:
        from_val = to_val
    final_text = f"{int(round(to_val))}{suffix}"
    # اگر مبدأ و مقصد یکی باشند (مثلاً متن فعلی «...» یا «— ms» بوده و قابل‌تبدیل
    # به عدد نبوده)، QVariantAnimation هیچ valueChanged ای صادر نمی‌کند و عدد
    # هرگز نمایش داده نمی‌شود. در این حالت مستقیم متن نهایی را ست می‌کنیم.
    if abs(from_val - to_val) < 0.5:
        label.setText(final_text)
        return None
    anim = QVariantAnimation(label)
    anim.setDuration(duration)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    anim.setStartValue(from_val)
    anim.setEndValue(to_val)
    anim.valueChanged.connect(lambda v: label.setText(f"{int(round(v))}{suffix}"))
    anim.finished.connect(lambda: label.setText(final_text))  # تضمین متن نهایی درست
    label._number_anim = anim  # جلوگیری از garbage-collect شدن انیمیشن در حال اجرا
    anim.start()
    return anim

def qc(hexval, alpha=255):
    c = QColor(hexval)
    c.setAlpha(alpha)
    return c

def pick_font(size=13, weight=QFont.Weight.Normal):
    f = QFont(FONT_FAMILY, size)
    f.setWeight(weight)
    return f

def add_shadow(widget, blur=16, dx=0, dy=4, color=QColor(0, 0, 0, 70)):
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setOffset(dx, dy)
    eff.setColor(color)
    widget.setGraphicsEffect(eff)

def card_frame():
    """Global neutral card: same border/background system everywhere."""
    f = QFrame()
    f.setObjectName("card")
    return f

def inner_card_frame():
    """Bordered sub-panel used inside a larger card (e.g. connection identity/stats)."""
    f = QFrame()
    f.setObjectName("innercard")
    f.setStyleSheet(f"""
        QFrame#innercard {{
            background-color: {COLORS['inner_card_background']};
            border: 1px solid {COLORS['border']};
            border-radius: 12px;
        }}
    """)
    return f

def right_hug(widget):
    """Row that pins `widget` to the right edge, using pure add-order + stretch
    (never an explicit Left/Right/Leading/Trailing alignment flag). Those flags
    have proven unreliable with RTL containers / bidi text, so this sidesteps
    the whole issue: the widget is added first (rightmost under RTL) and the
    stretch absorbs whatever space is left, always to its left."""
    r = QHBoxLayout()
    r.setContentsMargins(0, 0, 0, 0)
    r.setSpacing(0)
    r.addWidget(widget)
    r.addStretch()
    return r

def left_hug(widget):
    """Mirror of right_hug: pins `widget` to the left edge (stretch first, then
    the widget), again with no alignment flag involved."""
    r = QHBoxLayout()
    r.setContentsMargins(0, 0, 0, 0)
    r.setSpacing(0)
    r.addStretch()
    r.addWidget(widget)
    return r

def ltr_label(text, size=12, color=None, weight=QFont.Weight.Normal, family=None):
    """A label showing LTR content (IPs, numbers) correctly aligned inside an RTL layout."""
    lbl = QLabel(text)
    lbl.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    lbl.setAlignment(leading_edge() | Qt.AlignmentFlag.AlignVCenter)
    fam = f"font-family: {family};" if family else ""
    col = color or COLORS["primary_text"]
    lbl.setStyleSheet(f"color: {col}; font-size: {size}px; {fam}")
    return lbl

def rlabel(text, size=12, color=None, weight=QFont.Weight.Normal, wrap=False):
    """A plain Persian/RTL text label with EXPLICIT right alignment.

    QLabel's own default alignment cannot be trusted to stay right-aligned
    once the label is stretched wider than its text by a sibling in the same
    column (e.g. a wide input field or a longer neighbouring label) - it can
    end up pinned to the absolute left edge of its own box. Every plain text
    label in this app should go through here (or ltr_label for LTR content)
    instead of a bare QLabel.

    For wrapped (multi-line) text specifically, plain-text wordWrap+alignment
    has proven unreliable for RTL Persian paragraphs, so we instead render
    through Qt's rich-text engine with an explicit dir="rtl" align="right"
    wrapper - a different code path that respects RTL alignment reliably.
    """
    col = color or COLORS["primary_text"]
    w = "600" if weight in (QFont.Weight.DemiBold, QFont.Weight.Bold) else "400"
    lbl = QLabel()
    lbl.setLayoutDirection(ui_direction())
    if wrap:
        safe_text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        lbl.setTextFormat(Qt.TextFormat.RichText)
        lbl.setWordWrap(True)
        lbl.setText(
            f'<div dir="{TEXT_DIR}" align="{TEXT_ALIGN}" '
            f'style="color:{col}; font-size:{size}px; font-weight:{w};">{safe_text}</div>'
        )
    else:
        lbl.setText(text)
        lbl.setAlignment(leading_edge() | Qt.AlignmentFlag.AlignVCenter)
        lbl.setStyleSheet(f"color: {col}; font-size: {size}px; font-weight: {w};")
    return lbl

class SmoothScrollArea(QScrollArea):
    """QScrollArea با اسکرول نرم و روان (kinetic-like) به‌جای پرش‌های تکه‌ای
    پیش‌فرض Qt روی هر چرخش ماوس. به‌جای jump کردنِ فوریِ مقدار اسکرول‌بار به
    مقدار جدید، بین مقدار فعلی و مقصد یک انیمیشن نرم (OutCubic) اجرا می‌شود؛
    چرخش‌های پیاپی ماوس هم به‌درستی مقصد را جمع می‌زنند (بدون پرش/لگ حس‌شده)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._v_anim = QVariantAnimation(self)
        # ۲۶۰ms یعنی حدود ۱۶ فریمِ رسمِ کامل برای هر چرخِ ماوس؛ روی صفحه‌هایی
        # که رسمِ سنگین دارند (گیج، نمودار) همین باعثِ حسِ لگ می‌شد.
        self._v_anim.setDuration(170)
        self._v_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._v_anim.valueChanged.connect(self._apply_v_value)
        self._v_target = 0

    def _apply_v_value(self, value):
        self.verticalScrollBar().setValue(int(value))

    def wheelEvent(self, event):
        bar = self.verticalScrollBar()
        if bar.maximum() == 0:
            super().wheelEvent(event)
            return
        delta = event.angleDelta().y()
        if delta == 0:
            super().wheelEvent(event)
            return
        # مقدار هر «قدم» چرخ ماوس تقریباً ۳ سطر (رفتار استاندارد ویندوز)،
        # تبدیل‌شده به پیکسل بر اساس singleStep فعلی اسکرول‌بار.
        step = max(bar.singleStep(), 1) * 3
        current_target = self._v_target if self._v_anim.state() == QVariantAnimation.State.Running else bar.value()
        new_target = current_target - int(delta / 120 * step)
        new_target = max(bar.minimum(), min(bar.maximum(), new_target))
        self._v_target = new_target
        self._v_anim.stop()
        self._v_anim.setStartValue(bar.value())
        self._v_anim.setEndValue(new_target)
        self._v_anim.start()
        event.accept()


def make_scroll_area(content, vertical_only=True):
    """A QScrollArea (با اسکرول نرم) که ویوپورتش کاملاً شفاف است تا هیچ‌وقت
    یک باکس خاکستری/سفید ناهماهنگ روی تم تیره نشان ندهد."""
    scroll = SmoothScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(
        Qt.ScrollBarPolicy.ScrollBarAlwaysOff if vertical_only else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
    scroll.viewport().setObjectName("scrollViewport")
    scroll.viewport().setStyleSheet("#scrollViewport { background: transparent; }")
    scroll.viewport().setAutoFillBackground(False)
    scroll.setWidget(content)
    content.setAutoFillBackground(False)
    return scroll


class StyledComboBox(QComboBox):
    """QComboBox با فلش پایین‌رونده‌ی سفارشیِ رسم‌شده با QPainter.
    چرا لازم بود: تریک معروف CSS برای مثلث (border سه‌طرفه با width:height:0)
    در QSS واقعی Qt کار نمی‌کند — فقط یک مربع/خط توپر رسم می‌شود، نه یک
    فلش. برای گرفتن یک فلش تمیز و واقعی، خودِ فلش را دستی می‌کشیم و فلشِ
    بومیِ استایل را کاملاً غیرفعال می‌کنیم (::down-arrow با اندازه‌ی صفر)."""

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(COLORS["muted_text"]))
        # ناحیه‌ی drop-down در QSS با subcontrol-position: top left رزرو شده
        # (که در RTL به‌طور طبیعی سمت چپِ باکس دیده می‌شود).
        cx, cy = 15.0, self.height() / 2.0
        s = 4.2
        path = QPainterPath()
        path.moveTo(cx - s, cy - s * 0.42)
        path.lineTo(cx + s, cy - s * 0.42)
        path.lineTo(cx, cy + s * 0.62)
        path.closeSubpath()
        p.drawPath(path)


def style_combobox(combo, accent=None, height=38):
    """استایل یکپارچه و شیک برای QComboBox در کل برنامه: گوشه‌های گرد واقعی،
    حالت hover/focus واضح، فلش سفارشی (به‌جای فلش پیش‌فرض مربعیِ استایل
    بومی ویندوز) و پاپ‌آپ گردِ هم‌رنگ تم — به‌جای ظاهر چهارگوش و کِیریِ قبلی."""
    accent = accent or COLORS["primary_lime"]
    combo.setFixedHeight(height)
    combo.setCursor(Qt.CursorShape.PointingHandCursor)
    combo.setStyleSheet(f"""
        QComboBox {{
            background-color: {COLORS['input_background']};
            border: 1px solid {COLORS['border']};
            border-radius: 10px;
            padding: 0 14px;
            color: {COLORS['primary_text']};
            font-size: 12px;
        }}
        QComboBox:hover {{ border: 1px solid {qc(accent, 140).name(QColor.NameFormat.HexArgb)}; }}
        QComboBox:focus {{ border: 1.5px solid {accent}; }}
        QComboBox::drop-down {{
            subcontrol-origin: padding;
            subcontrol-position: top left;
            width: 28px;
            border: none;
            background: transparent;
        }}
        QComboBox::down-arrow {{
            width: 0; height: 0;
            image: none;
            border: none;
        }}
        QComboBox QAbstractItemView {{
            background-color: {COLORS['card_background_elevated']};
            color: {COLORS['primary_text']};
            border: 1px solid {COLORS['border_hover']};
            border-radius: 10px;
            padding: 5px;
            outline: none;
        }}
        QComboBox QAbstractItemView::item {{
            min-height: 30px;
            border-radius: 7px;
            padding: 2px 10px;
        }}
        QComboBox QAbstractItemView::item:selected {{
            background-color: {qc(accent, 34).name(QColor.NameFormat.HexArgb)};
            color: {COLORS['primary_text']};
        }}
    """)
    return combo
