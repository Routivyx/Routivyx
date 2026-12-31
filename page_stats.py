#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صفحه‌ی «آمار اتصال»: نمودار بزرگ و کامل پینگ برای تا یک هفته‌ی اخیر
(داده‌های واقعی و بازیابی‌شده از SQLite محلی)، به‌همراه خلاصه‌ی آماری
هر DNS اندازه‌گیری‌شده. داده‌های قدیمی‌تر از یک هفته به‌صورت خودکار در
استارتاپ برنامه پاک می‌شوند (dns_backend.purge_old_ping_samples)."""

from i18n import tr

import datetime

from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QMessageBox, QSizePolicy, QVBoxLayout, QWidget
)

from PyQt6.QtCore import (
    QPointF, QTimer, Qt
)

from PyQt6.QtGui import (
    QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
)

import dns_backend as backend

from theme import COLORS
from ui_utils import add_shadow, card_frame, ltr_label, make_scroll_area, pick_font, qc, right_hug, rlabel
from buttons import PillButton
from dashboard_page import SimplePageHeader

DAY_NAMES_FA = [tr('دوشنبه'), tr('سه‌شنبه'), tr('چهارشنبه'), tr('پنج‌شنبه'), tr('جمعه'), tr('شنبه'), tr('یکشنبه')]


class StatsChartWidget(QWidget):
    """چارت خطی بزرگ برای میانگین پینگ در بازه‌های ساعتی طیِ تا ۷ روز اخیر.
    برخلاف اسپارک‌لاین‌های کوچک داشبورد، این‌جا محورها، گرید و برچسب‌های
    روز هم رسم می‌شوند تا واقعاً «کامل و با جزئیات» باشد."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.buckets = []  # لیستی از (datetime, avg_ms) مرتب بر اساس زمان
        self.setMinimumHeight(260)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        # این ویجت کاملاً با مختصات پیکسلیِ چپ‌به‌راستِ خودش کار می‌کند (محور Y
        # سمت چپ، زمان روی محور X از چپ به راست). چون کل اپ RTL است،
        # layoutDirection به‌صورت پیش‌فرض از پدر به ارث می‌رسید و باعث می‌شد
        # موتور Bidi متن ترکیبی فارسی+عدد/اسلش برچسب‌های تاریخ (مثلاً «جمعه
        # ۳۰/۷») را به‌هم‌ریخته و روی هم بچیند. قفل‌کردن جهت روی LTR این را
        # کاملاً رفع می‌کند.
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)

    def set_buckets(self, buckets):
        self.buckets = buckets
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        pad_l, pad_r, pad_t, pad_b = 46, 18, 18, 30
        plot_w = max(1, w - pad_l - pad_r)
        plot_h = max(1, h - pad_t - pad_b)

        if not self.buckets:
            p.setPen(QColor(COLORS["muted_text"]))
            p.setFont(pick_font(12))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       tr('هنوز داده‌ی آماری‌ای ثبت نشده — کمی صبر کنید تا چند پینگ ثبت شود'))
            return

        values = [v for _, v in self.buckets if v is not None]
        lo = min(values) if values else 0
        hi = max(values) if values else 100
        if hi - lo < 10:
            hi = lo + 10
        lo = max(0, lo - (hi - lo) * 0.12)
        hi = hi + (hi - lo) * 0.12
        span = (hi - lo) or 1

        # --- گرید افقی + برچسب محور Y (ms) ---
        grid_pen = QPen(QColor(255, 255, 255, 18))
        grid_pen.setWidthF(1)
        p.setPen(grid_pen)
        p.setFont(pick_font(9))
        steps = 4
        for i in range(steps + 1):
            y = pad_t + plot_h - (i / steps) * plot_h
            p.drawLine(QPointF(pad_l, y), QPointF(w - pad_r, y))
            val = lo + (i / steps) * span
            p.setPen(QColor(COLORS["muted_text"]))
            p.drawText(int(4), int(y + 4), f"{val:.0f}")
            p.setPen(grid_pen)

        n = len(self.buckets)
        pts = []
        for i, (ts, v) in enumerate(self.buckets):
            x = pad_l + (i / max(1, n - 1)) * plot_w
            if v is None:
                pts.append(None)
                continue
            y = pad_t + plot_h - (v - lo) / span * plot_h
            pts.append(QPointF(x, y))

        # --- ناحیه‌ی زیر نمودار با گرادیانت (همرنگ تم، حس «چارت واقعی») ---
        accent = QColor(COLORS["primary_lime"])
        segments = []
        current = []
        for pt in pts:
            if pt is None:
                if len(current) >= 2:
                    segments.append(current)
                current = []
            else:
                current.append(pt)
        if len(current) >= 2:
            segments.append(current)

        for seg in segments:
            area = QPainterPath()
            area.moveTo(seg[0].x(), pad_t + plot_h)
            for pt in seg:
                area.lineTo(pt)
            area.lineTo(seg[-1].x(), pad_t + plot_h)
            area.closeSubpath()
            grad = QLinearGradient(0, pad_t, 0, pad_t + plot_h)
            grad.setColorAt(0.0, qc(COLORS["primary_lime"], 90))
            grad.setColorAt(1.0, qc(COLORS["primary_lime"], 0))
            p.fillPath(area, grad)

            line_path = QPainterPath()
            line_path.moveTo(seg[0])
            for pt in seg[1:]:
                line_path.lineTo(pt)
            pen = QPen(accent, 2.4)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(line_path)

        # --- برچسب‌های محور X: روزهای اخیر ---
        # نکته‌ی مهم: اگر روز اول فقط یک سطلِ جزئی داشته باشد (مثلاً برنامه
        # وسط یک روز باز شده)، دو برچسبِ روزِ متوالی می‌توانند به‌شدت به هم
        # نزدیک بیفتند و کاملاً روی هم سوار شوند. با یک حداقل فاصله‌ی پیکسلی
        # بین برچسب‌های متوالی، این وضعیت را حذف می‌کنیم.
        p.setFont(pick_font(9))
        p.setPen(QColor(COLORS["muted_text"]))
        seen_days = {}
        for i, (ts, _v) in enumerate(self.buckets):
            day_key = ts.date()
            if day_key not in seen_days:
                seen_days[day_key] = i
        min_label_gap = 58
        last_x = -1e9
        for day_key, idx in seen_days.items():
            x = pad_l + (idx / max(1, n - 1)) * plot_w
            if x - last_x < min_label_gap:
                continue
            last_x = x
            label = f"{DAY_NAMES_FA[day_key.weekday()]} {day_key.day}/{day_key.month}"
            p.drawText(int(max(pad_l, x - 26)), h - 8, label)


class SummaryChip(QFrame):
    """کارت کوچک خلاصه‌ی آماری برای یک DNS خاص (میانگین/کمینه/بیشینه/تعداد نمونه)."""

    def __init__(self, name, stats, color, parent=None):
        super().__init__(parent)
        self.setObjectName("statChip")
        self.setStyleSheet(f"""
            QFrame#statChip {{
                background-color: {COLORS['inner_card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
            }}
        """)
        self.setMinimumWidth(150)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(6)
        dot = QLabel()
        dot.setFixedSize(9, 9)
        dot.setStyleSheet(f"background-color: {color}; border-radius: 4px;")
        head.addWidget(dot, 0, Qt.AlignmentFlag.AlignVCenter)
        name_lbl = rlabel(name, 12, COLORS["primary_text"], QFont.Weight.DemiBold)
        head.addWidget(name_lbl)
        head.addStretch()
        lay.addLayout(head)

        avg_lbl = ltr_label(tr('{} ms میانگین').format(f"{stats['avg']:.0f}"), 13, COLORS["primary_lime"], QFont.Weight.Bold)
        lay.addWidget(avg_lbl)

        detail = ltr_label(tr('کمینه {} · بیشینه {} · {} نمونه').format(f"{stats['min']:.0f}", f"{stats['max']:.0f}", stats['count']),
                            10, COLORS["muted_text"])
        lay.addWidget(detail)


class ConnectionStatsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer_root = QVBoxLayout(self)
        outer_root.setContentsMargins(4, 4, 4, 4)
        outer_root.setSpacing(14)

        header_row = QHBoxLayout()
        header_row.addLayout(SimplePageHeader(
            tr('آمار اتصال'), tr('روند پینگ DNSهای اندازه‌گیری‌شده در بازهٔ انتخابی تنظیمات')))
        header_row.addStretch()
        self.clear_btn = PillButton(tr('پاکسازی تاریخچه'), "rgba(255,90,90,0.08)", "rgba(255,90,90,0.30)",
                                     COLORS["danger"], "rgba(255,90,90,0.16)", h=34, icon="trash")
        self.clear_btn.clicked.connect(self._on_clear_clicked)
        header_row.addWidget(self.clear_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        outer_root.addLayout(header_row)

        content = QWidget()
        content_lay = QVBoxLayout(content)
        content_lay.setContentsMargins(0, 0, 0, 0)
        content_lay.setSpacing(14)

        chart_card = card_frame()
        add_shadow(chart_card)
        chart_lay = QVBoxLayout(chart_card)
        chart_lay.setContentsMargins(18, 16, 18, 14)
        chart_lay.setSpacing(10)

        chart_head = QHBoxLayout()
        chart_head.addLayout(right_hug(rlabel(tr('روند پینگ (میانگین ساعتی)'), 13, COLORS["primary_text"], QFont.Weight.DemiBold)))
        chart_head.addStretch()
        self.range_lbl = ltr_label(tr('بازهٔ اخیر'), 10, COLORS["muted_text"])
        chart_head.addWidget(self.range_lbl)
        chart_lay.addLayout(chart_head)

        self.chart = StatsChartWidget()
        chart_lay.addWidget(self.chart, 1)
        content_lay.addWidget(chart_card, 1)

        summary_card = card_frame()
        add_shadow(summary_card)
        s_lay = QVBoxLayout(summary_card)
        s_lay.setContentsMargins(18, 16, 18, 16)
        s_lay.setSpacing(10)
        s_lay.addLayout(right_hug(rlabel(tr('خلاصه‌ی هر DNS'), 13, COLORS["primary_text"], QFont.Weight.DemiBold)))

        from PyQt6.QtWidgets import QGridLayout
        self.summary_wrap = QGridLayout()
        self.summary_wrap.setSpacing(10)
        
        s_lay.addLayout(self.summary_wrap)
        self.empty_lbl = rlabel(
            tr('به‌محض ثبت چند پینگ از داشبورد یا کارت‌های DNS، آمار این‌جا نمایش داده می‌شود.'),
            11, COLORS["muted_text"])
        self.empty_lbl.setWordWrap(True)
        s_lay.addWidget(self.empty_lbl)
        content_lay.addWidget(summary_card)

        outer_root.addWidget(make_scroll_area(content), 1)

        QTimer.singleShot(200, self.reload)

    def _on_clear_clicked(self):
        box = QMessageBox(self)
        box.setWindowTitle(tr('پاکسازی تاریخچه'))
        box.setText(tr('تمام تاریخچه‌ی آماری پینگ‌ها برای همیشه حذف شود؟'))
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel)
        box.setIcon(QMessageBox.Icon.Warning)
        if box.exec() == QMessageBox.StandardButton.Yes:
            backend.clear_all_ping_samples()
            self.reload()

    def showEvent(self, event):
        super().showEvent(event)
        self.reload()

    def reload(self):
        days = backend.load_settings().get("retention_days",7)
        self.range_lbl.setText(tr('{} روز اخیر').format(days))
        try:
            rows = backend.get_ping_samples(days=days)
        except Exception as e:
            backend.log_and_report_error(e, context="ConnectionStatsPage.reload")
            rows = []

        # سطل‌بندی ساعتی: میانگین همه‌ی نمونه‌های هر ساعت (فارغ از این‌که مربوط
        # به کدام DNS بوده) تا یک روند کلی و خوانا از سلامت اتصال طی ۷ روز داشته باشیم.
        buckets_map = {}
        for ts, dns_key, dns_name, ms in rows:
            if ms is None:
                continue
            dt = datetime.datetime.fromtimestamp(ts)
            bucket_key = dt.replace(minute=0, second=0, microsecond=0)
            d = buckets_map.setdefault(bucket_key, [0.0, 0])
            d[0] += ms
            d[1] += 1
        ordered_keys = sorted(buckets_map.keys())
        buckets = [(k, buckets_map[k][0] / buckets_map[k][1]) for k in ordered_keys]
        self.chart.set_buckets(buckets)

        summary = backend.get_stats_summary(days=days)
        while self.summary_wrap.count():
            item = self.summary_wrap.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        palette = [COLORS["primary_lime"], COLORS["cyan"], COLORS["warning"],
                   COLORS["danger"], COLORS["success"], "#b18cff"]
        if summary:
            self.empty_lbl.hide()
            for i, (name, stats) in enumerate(sorted(summary.items(), key=lambda kv: kv[1]["avg"])):
                chip = SummaryChip(name, stats, palette[i % len(palette)])
                self.summary_wrap.addWidget(chip,i//3,i%3)
        else:
            self.empty_lbl.show()
