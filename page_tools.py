#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صفحه‌ی ابزارهای شبکه (ping/traceroute/lookup/flush و ...)."""

from i18n import tr

import ipaddress

from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel, QLineEdit, QSizePolicy, QVBoxLayout, QWidget
)

from PyQt6.QtCore import (
    QTimer, Qt
)

from PyQt6.QtGui import (
    QColor, QCursor, QFont
)

import dns_backend as backend

from theme import COLORS
from ui_utils import ltr_label, make_scroll_area, qc, right_hug, rlabel
from widgets_basic import AvatarBadge, FlowLayout, Icon
from workers import CurrentDNSWorker, DNSBenchmarkWorker, DNSLookupWorker, FlushDNSWorker, IPInfoWorker, PingWorker, PublicIPWorker, TraceRouteWorker
from buttons import IconButton, PillButton
from dashboard_page import SimplePageHeader



class ToolCard(QFrame):
    """قاب یکسان و شیک برای هر ابزار شبکه، با آیکون رنگی و نوار تاکید بالا."""

    def __init__(self, icon, title, subtitle="", accent=None, help_text="", parent=None):
        super().__init__(parent)
        accent = accent or COLORS["primary_lime"]
        self.setObjectName("toolcard")
        # عرض ثابت + ارتفاع ثابت یکسان برای همه‌ی کارت‌های این صفحه: قبلاً هر
        # کارت فقط به‌اندازه‌ی محتوای خودش بلند می‌شد و چون FlowLayout هر آیتم
        # را با sizeHint خودش (نه ارتفاعِ ردیف) می‌چیند، کارت‌های کنار هم
        # ارتفاع‌های ناهماهنگ و لبه‌ی پایین ناصاف داشتند. یک ارتفاع ثابت که
        # حتی بلندترین کارت (ردیابی مسیر) هم در آن جا شود، این را کاملاً رفع می‌کند.
        self.setFixedWidth(430)
        self.setFixedHeight(346)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setStyleSheet(f"""
            QFrame#toolcard {{
                background-color: {COLORS['card_background']};
                border: 1px solid {COLORS['border']};
                border-top: 3px solid {accent};
                border-radius: 16px;
            }}
            QFrame#toolcard:hover {{ border: 1px solid {qc(QColor(accent), 150).name(QColor.NameFormat.HexArgb)}; border-top: 3px solid {accent}; }}
        """)
        # بدون drop-shadow (چند کارت در یک صفحه‌ی اسکرول‌شونده = لگ). به‌جایش
        # نوار تاکید بالای کارت + هاور مرزی، ظاهر شیک و سبک می‌دهد.
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(18, 15, 18, 18)
        self.outer.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(AvatarBadge(icon, accent, 36), 0, Qt.AlignmentFlag.AlignVCenter)
        tcol = QVBoxLayout()
        tcol.setSpacing(2)
        tcol.addLayout(right_hug(rlabel(title, 13, COLORS["primary_text"], QFont.Weight.Bold)))
        if subtitle:
            tcol.addLayout(right_hug(rlabel(subtitle, 10, COLORS["muted_text"], wrap=True)))
        head.addLayout(tcol, 1)
        if help_text:
            info_btn = Icon("info", 15, COLORS["muted_text"])
            info_btn.setToolTip(help_text)
            info_btn.setCursor(QCursor(Qt.CursorShape.WhatsThisCursor))
            head.addWidget(info_btn, 0, Qt.AlignmentFlag.AlignTop)
        self.outer.addLayout(head)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
        self.outer.addWidget(sep)

def tool_input(placeholder, accent=None):
    accent = accent or COLORS["primary_lime"]
    e = QLineEdit()
    e.setPlaceholderText(placeholder)
    e.setFixedHeight(38)
    e.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    e.setAlignment(Qt.AlignmentFlag.AlignLeft)
    e.setStyleSheet(f"""
        QLineEdit {{
            background-color: {COLORS['inner_card_background']};
            border: 1px solid {COLORS['border']}; border-radius: 10px;
            color: {COLORS['primary_text']}; padding: 0 12px; font-size: 12px; font-family: Consolas;
        }}
        QLineEdit:focus {{ border: 1.5px solid {accent}; }}
    """)
    return e

def tool_result_label(accent=None):
    """جعبه‌ی نتیجه به‌شکل یک ترمینال کوچک شیک، با نوار عنوان «خروجی»."""
    accent = accent or COLORS["primary_lime"]
    wrap = QFrame()
    wrap.setObjectName("result_box")
    wrap.setStyleSheet(f"""
        QFrame#result_box {{
            background-color: {COLORS['inner_card_background']};
            border: 1px solid {COLORS['border']};
            border-radius: 10px;
        }}
    """)
    v = QVBoxLayout(wrap)
    v.setContentsMargins(12, 8, 12, 10)
    v.setSpacing(6)

    head = QHBoxLayout()
    head.setSpacing(6)
    dot = QFrame()
    dot.setFixedSize(7, 7)
    dot.setStyleSheet(f"background-color: {accent}; border-radius: 3px; border: none;")
    head.addWidget(dot, 0, Qt.AlignmentFlag.AlignVCenter)
    cap = QLabel(tr("خروجی"))
    cap.setStyleSheet(f"color: {COLORS['muted_text']}; font-size: 10px; font-weight: 600;")
    head.addWidget(cap)
    head.addStretch()
    v.addLayout(head)

    lbl = QLabel("—")
    lbl.setWordWrap(True)
    lbl.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
    lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    lbl.setStyleSheet(f"color: {COLORS['secondary_text']}; font-size: 11px; font-family: Consolas; background: transparent;")
    lbl.setMinimumHeight(50)
    v.addWidget(lbl)

    wrap.result_label = lbl  # دسترسی مستقیم برای بروزرسانی متن
    wrap.setText = lbl.setText  # سازگاری با فراخوانی‌های قبلی result.setText(...)
    return wrap

class NetworkToolsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer_root = QVBoxLayout(self)
        outer_root.setContentsMargins(4, 4, 4, 4)
        outer_root.setSpacing(14)
        outer_root.addLayout(SimplePageHeader(
            tr('ابزارهای شبکه و DNS'), tr('مجموعه‌ای از ابزارهای واقعی برای عیب‌یابی شبکه و DNS')))

        content = QWidget()
        flow = FlowLayout(content, margin=2, hspacing=14, vspacing=14)
        for builder in (self._build_current_dns_card, self._build_ip_card, self._build_benchmark_card,
                        self._build_flush_card, self._build_dns_lookup_card,
                        self._build_reverse_lookup_card, self._build_ping_card, self._build_trace_card):
            flow.addWidget(builder())

        outer_root.addWidget(make_scroll_area(content), 1)

    # ---- DNS فعلی سیستم ----
    def _build_current_dns_card(self):
        card = ToolCard("server", tr('\u200fDNS فعلی سیستم'), tr('آی‌پی‌های DNS تنظیم‌شده روی آداپتور فعال'), accent=COLORS["cyan"],
                         help_text=tr('نشان می‌دهد همین حالا چه DNSهایی روی کارت‌شبکه‌ی فعال شما ست شده‌اند.\nبرای مطمئن‌شدن از اینکه تغییر DNS واقعاً اعمال شده کاربردی است.'))
        self._cur_dns_box = tool_result_label(COLORS["cyan"])
        self._cur_dns_box.setText(tr('در حال خواندن...'))
        card.outer.addWidget(self._cur_dns_box)
        row = QHBoxLayout()
        row.setSpacing(8)
        refresh_btn = PillButton(tr('بروزرسانی'), COLORS["hover_subtle"], COLORS["border"],
                                  COLORS["cyan"], COLORS["card_background_elevated"], h=32, icon="refresh")
        refresh_btn.clicked.connect(self._refresh_current_dns)
        copy_btn = PillButton(tr('کپی'), COLORS["hover_subtle"], COLORS["border"],
                              COLORS["primary_text"], COLORS["card_background_elevated"], w=84, h=32, icon="copy")
        self._dns_copy = copy_btn
        self._dns_copy.setEnabled(False)
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(
            self._cur_dns_box.result_label.text().replace("\n", ", ")))
        row.addWidget(refresh_btn, 1)
        row.addWidget(copy_btn)
        card.outer.addLayout(row)
        card.outer.addStretch()
        from signals import GLOBAL_SIGNALS
        GLOBAL_SIGNALS.connection_state_changed.connect(self._refresh_current_dns)
        GLOBAL_SIGNALS.dns_connected.connect(self._refresh_current_dns)
        QTimer.singleShot(500, self._refresh_current_dns)
        return card

    def _refresh_current_dns(self):
        self._cur_dns_box.setText(tr('در حال خواندن...'))
        self._dns_copy.setEnabled(False)
        self._cur_dns_worker = CurrentDNSWorker()
        self._cur_dns_worker.finished_dns.connect(self._dns_ready)
        self._cur_dns_worker.start()

    def _dns_ready(self, ips):
        if self.sender() is not None and self.sender() is not self._cur_dns_worker:
            return
        self._cur_dns_box.setText("\n".join(ips) if ips else tr('نشانی DNS خوانده نشد. کارت شبکه را بررسی کنید.'))
        self._dns_copy.setEnabled(bool(ips))

    # ---- بنچمارک سرعت DNS ----
    def _build_benchmark_card(self):
        card = ToolCard("bolt", tr('بنچمارک سرعت DNS'), tr('زمان واقعی resolve یک دامنه توسط DNS فعلی'), accent=COLORS["magenta"],
                         help_text=tr('یک دامنه وارد کنید تا اندازه‌گیری شود DNS فعلی شما چند میلی‌ثانیه طول\nمی‌کشد آن را به IP تبدیل کند. عدد کمتر = DNS سریع‌تر و بازکردن سریع‌تر سایت‌ها.'))
        self._bench_input = tool_input(tr('مثلاً google.com'), COLORS["magenta"])
        self._bench_input.setText("google.com")
        card.outer.addWidget(self._bench_input)
        self._bench_btn = PillButton(tr('سنجش سرعت'), COLORS["hover_subtle"], COLORS["border_hover"],
                                     COLORS["magenta"], COLORS["card_background_elevated"], h=34)
        self._bench_btn.clicked.connect(self._do_benchmark)
        self._bench_input.returnPressed.connect(self._do_benchmark)
        card.outer.addWidget(self._bench_btn)
        self._bench_result = tool_result_label(COLORS["magenta"])
        self._bench_result.setText(tr('آماده'))
        card.outer.addWidget(self._bench_result)
        card.outer.addStretch()
        return card

    def _do_benchmark(self):
        host = self._bench_input.text().strip() or "google.com"
        self._bench_btn.setEnabled(False)
        self._bench_result.setText(tr('در حال سنجش...'))
        self._bench_worker = DNSBenchmarkWorker(host)
        self._bench_worker.finished_bench.connect(self._on_benchmark_done)
        self._bench_worker.start()

    def _on_benchmark_done(self, avg, ok, total):
        self._bench_btn.setEnabled(True)
        if avg is None:
            self._bench_result.setText(tr('resolve نشد — دامنه یا اتصال را بررسی کنید.'))
            return
        rating = tr('عالی ✓') if avg < 40 else (tr('خوب') if avg < 120 else tr('کند'))
        self._bench_result.setText(tr('میانگین: {} ms  ({}/{})   وضعیت: {}').format(avg, ok, total, rating))

    # ---- IP من (محلی + عمومی) ----
    def _build_ip_card(self):
        card = ToolCard("globe", tr('آدرس IP من'), tr('آدرس محلی و عمومی واقعی این دستگاه'), accent=COLORS["cyan"],
                         help_text=tr('IP محلی: آدرس شما داخل شبکه‌ی خانگی/اداری (برای اتصال دستگاه‌های دیگر به شما).\nIP عمومی: آدرسی که سایت‌ها روی اینترنت شما را با آن می‌شناسند.'))
        def ip_row(label_text, color):
            wrap = QFrame()
            wrap.setObjectName("ipRow")
            wrap.setStyleSheet(f"""
                QFrame#ipRow {{
                    background-color: {COLORS['inner_card_background']};
                    border: 1px solid {COLORS['border']};
                    border-radius: 10px;
                }}
            """)
            row = QHBoxLayout(wrap)
            row.setContentsMargins(12, 8, 8, 8)
            row.setSpacing(8)
            row.addLayout(right_hug(rlabel(label_text, 10, COLORS["muted_text"])))
            lbl = ltr_label(tr('در حال دریافت...'), 12, color, QFont.Weight.DemiBold, family="Consolas")
            row.addWidget(lbl, 1)
            copy_btn = IconButton("copy", 26, COLORS["secondary_text"], hover_bg=qc(color, 26).name(QColor.NameFormat.HexArgb))
            copy_btn.setToolTip(tr('کپی'))
            row.addWidget(copy_btn, 0, Qt.AlignmentFlag.AlignVCenter)
            return wrap, lbl, copy_btn

        local_wrap, self.local_ip_lbl, local_copy_btn = ip_row(tr('آدرس محلی'), COLORS["primary_text"])
        card.outer.addWidget(local_wrap)
        public_wrap, self.public_ip_lbl, public_copy_btn = ip_row(tr('آدرس عمومی'), COLORS["primary_lime"])
        card.outer.addWidget(public_wrap)

        self._copy_local = local_copy_btn
        self._copy_public = public_copy_btn
        public_copy_btn.setEnabled(False)
        local_copy_btn.clicked.connect(lambda: self._copy_ip(self.local_ip_lbl, local_copy_btn))
        public_copy_btn.clicked.connect(lambda: self._copy_ip(self.public_ip_lbl, public_copy_btn))

        refresh_btn = PillButton(tr('بروزرسانی'), COLORS["hover_subtle"], COLORS["border"],
                                  COLORS["primary_text"], COLORS["card_background_elevated"], h=30, icon="refresh")
        self._ip_refresh = refresh_btn
        refresh_btn.clicked.connect(self._refresh_ip_info)
        card.outer.addWidget(refresh_btn)
        card.outer.addStretch()

        self._set_ip(self.local_ip_lbl, self._copy_local, backend.get_local_ip())
        self.public_ip_lbl.setText(tr('برای دریافت، بروزرسانی را بزنید'))
        return card

    @staticmethod
    def _set_ip(label, button, value):
        try:
            address = ipaddress.ip_address(str(value).strip())
        except ValueError:
            label.setText(tr('نشانی دریافت نشد'))
            button.setEnabled(False)
            return
        label.setText(str(address))
        button.setEnabled(True)

    def _copy_ip(self, label, btn):
        text = label.text().strip()
        if not text or "..." in text:
            return
        QApplication.clipboard().setText(text)
        btn.icon.name = "shield"
        btn.icon.set_color(COLORS["success"])
        QTimer.singleShot(900, lambda: self._reset_copy_icon(btn))

    def _reset_copy_icon(self, btn):
        btn.icon.name = "copy"
        btn.icon.set_color(btn._base_color)
        btn.icon.update()

    def _refresh_ip_info(self):
        self._set_ip(self.local_ip_lbl, self._copy_local, backend.get_local_ip())
        self._ip_refresh.setEnabled(False)
        self._copy_public.setEnabled(False)
        self.public_ip_lbl.setText(tr('در حال دریافت...'))
        self._pub_ip_worker = PublicIPWorker()
        self._pub_ip_worker.finished_ip.connect(self._public_ready)
        self._pub_ip_worker.start()

    def _public_ready(self, ip):
        self._ip_refresh.setEnabled(True)
        self._set_ip(self.public_ip_lbl, self._copy_public, ip)

    # ---- پاکسازی کش DNS ----
    def _build_flush_card(self):
        card = ToolCard("refresh", tr('پاکسازی کش DNS'), tr('رفع مشکلات اتصال با خالی‌کردن حافظه‌ی موقت DNS'), accent=COLORS["primary_lime"],
                         help_text=tr('اگر بعد از تغییر DNS هنوز سایت‌های قدیمی/اشتباه باز می‌شوند، این دکمه را بزنید.\nمعادل دستور ipconfig /flushdns که کش DNS ویندوز را پاک می‌کند.'))
        self.flush_btn = PillButton("Flush DNS", COLORS["accent_soft"], COLORS["accent_border"],
                                     COLORS["primary_lime"], COLORS["card_background_elevated"], h=36)
        self.flush_btn.clicked.connect(self._do_flush)
        card.outer.addWidget(self.flush_btn)
        self.flush_result = tool_result_label(COLORS["primary_lime"])
        self.flush_result.setText(tr('آماده'))
        card.outer.addWidget(self.flush_result)
        card.outer.addStretch()
        return card

    def _do_flush(self):
        self.flush_btn.setEnabled(False)
        self.flush_result.setText(tr('در حال پاکسازی...'))
        self._flush_worker = FlushDNSWorker()
        self._flush_worker.finished_flush.connect(self._on_flush_done)
        self._flush_worker.start()

    def _on_flush_done(self, ok, out):
        self.flush_btn.setEnabled(True)
        self.flush_result.setText(tr('کش DNS با موفقیت پاک شد ✓') if ok else (out or tr('خطا در پاکسازی؛ دسترسی ادمین لازم است.')))

    # ---- DNS Lookup ----
    def _build_dns_lookup_card(self):
        card = ToolCard("search", "DNS Lookup", tr('یک دامنه را به تمام IPهای واقعی آن تبدیل کنید'), accent=COLORS["blue"],
                         help_text=tr('یک دامنه مثل google.com وارد کنید تا همه‌ی IPهای واقعی که آن دامنه به آن‌ها\nاشاره می‌کند را ببینید. برای بررسی اینکه DNS شما درست کار می‌کند مفید است.'))
        self.dns_lookup_input = tool_input(tr('مثلاً google.com'), COLORS["blue"])
        card.outer.addWidget(self.dns_lookup_input)
        btn = PillButton(tr('جست‌وجو'), COLORS["hover_subtle"], COLORS["border_hover"],
                          COLORS["cyan"], COLORS["card_background_elevated"], h=34)
        btn.clicked.connect(self._do_dns_lookup)
        self.dns_lookup_input.returnPressed.connect(self._do_dns_lookup)
        card.outer.addWidget(btn)
        self.dns_lookup_result = tool_result_label(COLORS["blue"])
        card.outer.addWidget(self.dns_lookup_result)
        return card

    def _do_dns_lookup(self):
        host = self.dns_lookup_input.text().strip()
        if not host:
            return
        self.dns_lookup_result.setText(tr('در حال جست‌وجو...'))
        self._dns_lookup_worker = DNSLookupWorker(host)
        self._dns_lookup_worker.finished_lookup.connect(self._on_dns_lookup_done)
        self._dns_lookup_worker.start()

    def _on_dns_lookup_done(self, ips):
        self.dns_lookup_result.setText("\n".join(ips) if ips else tr('چیزی پیدا نشد یا دامنه معتبر نیست.'))

    # ---- Reverse / IP Lookup ----
    def _build_reverse_lookup_card(self):
        card = ToolCard("pin", "IP Lookup", tr('اطلاعات جغرافیایی و ISP یک آی‌پی یا دامنه'), accent=COLORS["warning"],
                         help_text=tr('یک IP یا دامنه وارد کنید تا کشور، شهر و ارائه‌دهنده‌ی اینترنت (ISP) واقعی\nآن را ببینید. مثلاً برای شناسایی محل واقعی یک سرور بازی یا سایت.'))
        self.ip_lookup_input = tool_input(tr('مثلاً 8.8.8.8'), COLORS["warning"])
        card.outer.addWidget(self.ip_lookup_input)
        btn = PillButton(tr('بررسی'), COLORS["hover_subtle"], COLORS["border_hover"],
                          COLORS["cyan"], COLORS["card_background_elevated"], h=34)
        btn.clicked.connect(self._do_ip_lookup)
        self.ip_lookup_input.returnPressed.connect(self._do_ip_lookup)
        card.outer.addWidget(btn)
        self.ip_lookup_result = tool_result_label(COLORS["warning"])
        card.outer.addWidget(self.ip_lookup_result)
        return card

    def _do_ip_lookup(self):
        target = self.ip_lookup_input.text().strip()
        if not target:
            return
        self.ip_lookup_result.setText(tr('در حال دریافت اطلاعات...'))
        self._ip_info_worker = IPInfoWorker(target)
        self._ip_info_worker.finished_info.connect(self._on_ip_lookup_done)
        self._ip_info_worker.start()

    def _on_ip_lookup_done(self, info):
        if not info or info.get("status") == "fail":
            self.ip_lookup_result.setText(tr('اطلاعاتی پیدا نشد.'))
            return
        lines = [
            f"IP: {info.get('query', '—')}",
            tr('کشور: {} ({})').format(info.get('country', '—'), info.get('countryCode', '—')),
            tr('شهر: {}').format(info.get('city', '—')),
            f"ISP: {info.get('isp', '—')}",
            tr('سازمان: {}').format(info.get('org', '—')),
        ]
        self.ip_lookup_result.setText("\n".join(lines))

    # ---- پینگ دستی ----
    def _build_ping_card(self):
        card = ToolCard("bolt", tr('پینگ دستی'), tr('پینگ واقعی به هر آی‌پی یا دامنه‌ای که بخواهید'), accent=COLORS["success"],
                         help_text=tr('هر IP یا دامنه‌ای وارد کنید تا زمان واقعی رفت‌وبرگشت (ms) بسته‌ها\nبه آن اندازه‌گیری شود. عدد کمتر یعنی اتصال سریع‌تر و بهتر.'))
        self.ping_input = tool_input(tr('مثلاً 1.1.1.1 یا example.com'), COLORS["success"])
        card.outer.addWidget(self.ping_input)
        btn = PillButton(tr('پینگ بگیر'), COLORS["accent_soft"], COLORS["accent_border"],
                          COLORS["primary_lime"], COLORS["card_background_elevated"], h=34)
        btn.clicked.connect(self._do_manual_ping)
        self.ping_input.returnPressed.connect(self._do_manual_ping)
        card.outer.addWidget(btn)
        self.ping_result = tool_result_label(COLORS["success"])
        card.outer.addWidget(self.ping_result)
        return card

    def _do_manual_ping(self):
        host = self.ping_input.text().strip()
        if not host:
            return
        self.ping_result.setText(tr('در حال پینگ...'))
        self._manual_ping_worker = PingWorker(host)
        self._manual_ping_worker.finished_ping.connect(
            lambda ms: self.ping_result.setText(f"{ms} ms" if ms is not None else tr('بی‌پاسخ / غیرقابل‌دسترس')))
        self._manual_ping_worker.start()

    # ---- Traceroute ----
    def _build_trace_card(self):
        card = ToolCard("layers", tr('ردیابی مسیر (Traceroute)'), tr('مسیر واقعی بسته‌ها تا مقصد را قدم‌به‌قدم ببینید'), accent=COLORS["purple"],
                         help_text=tr('نشان می‌دهد بسته‌های شما برای رسیدن به یک آدرس، از چه مسیرها و\nچند مرحله (Hop) عبور می‌کنند. برای پیداکردن محل دقیق کندی شبکه کاربردی است.'))
        self.trace_input = tool_input(tr('مثلاً 8.8.8.8 یا google.com'), COLORS["purple"])
        card.outer.addWidget(self.trace_input)
        self.trace_btn = PillButton(tr('شروع ردیابی'), "rgba(154,107,255,0.10)", "rgba(154,107,255,0.4)",
                                     COLORS["purple"], "rgba(154,107,255,0.18)", h=34)
        self.trace_btn.clicked.connect(self._do_trace)
        card.outer.addWidget(self.trace_btn)
        self.trace_result = tool_result_label(COLORS["purple"])
        self.trace_result.setMinimumHeight(110)
        card.outer.addWidget(self.trace_result)
        return card

    def _do_trace(self):
        host = self.trace_input.text().strip()
        if not host:
            return
        self.trace_btn.setEnabled(False)
        self.trace_result.setText(tr('در حال ردیابی مسیر (ممکن است چند ثانیه طول بکشد)...'))
        self._trace_worker = TraceRouteWorker(host)
        self._trace_worker.finished_trace.connect(self._on_trace_done)
        self._trace_worker.start()

    def _on_trace_done(self, text):
        self.trace_btn.setEnabled(True)
        self.trace_result.setText(text or tr('اطلاعاتی دریافت نشد.'))
