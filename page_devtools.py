#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ابزارهای توسعه‌دهنده: تستر HTTP، بازرس گواهی TLS و پرس‌وجوی رکوردهای DNS."""

from i18n import tr, ui_direction

from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from theme import COLORS
from ui_utils import StyledComboBox, right_hug, rlabel, style_combobox
import ui_kit as kit
from ui_kit import (
    DataTable, KeyValueGrid, OutputConsole, PageHeader, ProgressStrip, SectionCard,
    SegmentedTabs, StatTile, StatusPill, checkbox, form_row, input_field, primary_button, text_area, toast,
)
from tasks import run_task

from netkit import diag as nk_diag
from netkit import dnsq as nk_dnsq

HTTP_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]


class DevToolsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(ui_direction())

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.header = PageHeader(
            tr('ابزارهای توسعه'), tr('تست HTTP با تفکیک زمان‌ها، بازرسی گواهی TLS و پرس‌وجوی دقیق DNS'),
            icon="tools", accent=COLORS["blue"])
        root.addWidget(self.header)

        self.tabs = SegmentedTabs([tr('تستر HTTP'), tr('گواهی TLS'), tr('رکوردهای DNS')], accent=COLORS["blue"])
        self.tabs.changed.connect(self._on_tab)
        root.addWidget(self.tabs)

        host = QWidget()
        host.setStyleSheet("background: transparent;")
        self.stack_layout = QVBoxLayout(host)
        self.stack_layout.setContentsMargins(0, 0, 0, 0)
        self.stack_layout.setSpacing(0)
        root.addWidget(host, 1)

        self.panels = [self._build_http_panel(), self._build_tls_panel(), self._build_dns_panel()]
        for panel in self.panels:
            self.stack_layout.addWidget(panel)
            panel.hide()
        self.panels[0].show()

    def _on_tab(self, index):
        for i, panel in enumerate(self.panels):
            panel.setVisible(i == index)

    # ---------------------------------------------------- تب ۱: تستر HTTP
    def _build_http_panel(self):
        body, layout = kit.page_body()

        request_card = SectionCard(
            tr('درخواست'), "upload", accent=COLORS["blue"],
            subtitle=tr('برخلاف یک درخواست ساده، هر مرحله (DNS، اتصال، TLS، انتظار سرور) جدا اندازه‌گیری می‌شود'))

        url_row = QHBoxLayout()
        url_row.setSpacing(8)
        self.http_method = style_combobox(StyledComboBox(), COLORS["blue"], height=38)
        self.http_method.addItems(HTTP_METHODS)
        self.http_method.setFixedWidth(118)
        self.http_url = input_field("https://api.example.com/v1/status", COLORS["blue"],
                                     height=38, ltr=True)
        self.http_url.returnPressed.connect(self._send_request)
        self.btn_send = primary_button(tr('ارسال'), COLORS["blue"], icon="play", width=112, height=38)
        self.btn_send.clicked.connect(self._send_request)
        url_row.addWidget(self.http_method, 0)
        url_row.addWidget(self.http_url, 1)
        url_row.addWidget(self.btn_send, 0)
        request_card.body.addLayout(url_row)

        self.http_headers = text_area("Content-Type: application/json\nAuthorization: Bearer …", height=76)
        request_card.body.addWidget(form_row(tr('سرآیندها'), self.http_headers,
                                              hint=tr('هر خط یک سرآیند، به شکل «نام: مقدار»')))
        self.http_body = text_area('{\n  "key": "value"\n}', height=96)
        request_card.body.addWidget(form_row(tr('بدنه'), self.http_body))
        self.http_follow = checkbox(tr('دنبال‌کردن ریدایرکت‌ها'), True, COLORS["blue"])
        request_card.body.addLayout(right_hug(self.http_follow))
        self.http_progress = ProgressStrip(COLORS["blue"])
        request_card.body.addWidget(self.http_progress)
        layout.addWidget(request_card)

        timing_card = SectionCard(tr('زمان‌بندی پاسخ'), "clock", accent=COLORS["primary_lime"],
                                  subtitle=tr('اینجا معلوم می‌شود کندی از DNS است، از شبکه، یا از خود سرور'))
        self.http_status_pill = StatusPill("—", COLORS["muted_text"])
        timing_card.add_action(self.http_status_pill)
        tiles = QHBoxLayout()
        tiles.setSpacing(9)
        self.tile_dns = StatTile("DNS", "—", COLORS["cyan"], "globe", suffix=" ms")
        self.tile_connect = StatTile(tr('اتصال TCP'), "—", COLORS["purple"], "link", suffix=" ms")
        self.tile_tls = StatTile(tr('دست‌دادن TLS'), "—", COLORS["magenta"], "lock", suffix=" ms")
        self.tile_ttfb = StatTile(tr('انتظار سرور'), "—", COLORS["warning"], "clock", suffix=" ms")
        self.tile_total = StatTile(tr('کل'), "—", COLORS["primary_lime"], "activity", suffix=" ms")
        for tile in (self.tile_dns, self.tile_connect, self.tile_tls, self.tile_ttfb, self.tile_total):
            tiles.addWidget(tile, 1)
        timing_card.body.addLayout(tiles)
        self.http_meta = KeyValueGrid(columns=3)
        timing_card.body.addWidget(self.http_meta)
        layout.addWidget(timing_card)

        response_card = SectionCard(tr('پاسخ'), "download", accent=COLORS["cyan"])
        self.response_tabs = SegmentedTabs([tr('بدنه'), tr('سرآیندها')], accent=COLORS["cyan"])
        for index, button in enumerate(self.response_tabs.buttons):
            button.setShortcut("")
            button.setToolTip(button.text())
        self.response_tabs.changed.connect(self._on_response_tab)
        response_card.body.addWidget(self.response_tabs)
        self.response_body = OutputConsole(tr('پاسخ سرور اینجا نمایش داده می‌شود…'), height=250)
        self.response_headers = OutputConsole(tr('سرآیندهای پاسخ…'), height=250)
        self.response_headers.hide()
        response_card.body.addWidget(self.response_body, 1)
        response_card.body.addWidget(self.response_headers, 1)
        layout.addWidget(response_card, 1)
        return kit.scroll_page(body)

    def _on_response_tab(self, index):
        self.response_body.setVisible(index == 0)
        self.response_headers.setVisible(index == 1)

    def _parse_headers(self):
        headers = {}
        for line in self.http_headers.toPlainText().split("\n"):
            if ":" in line:
                name, _, value = line.partition(":")
                if name.strip():
                    headers[name.strip()] = value.strip()
        return headers

    def _send_request(self):
        url = self.http_url.text().strip()
        if not url:
            toast(self, tr('آدرس درخواست را وارد کنید.'), "warn")
            return
        self.btn_send.setEnabled(False)
        self.http_progress.start()
        self.response_body.clear()
        self.response_headers.clear()
        self.http_status_pill.set_state(tr('در حال ارسال…'), COLORS["muted_text"])
        body = self.http_body.toPlainText().strip() or None
        run_task(self, nk_diag.http_probe, url, self.http_method.currentText(),
                 self._parse_headers(), body,
                 follow=self.http_follow.isChecked(),
                 on_done=self._on_response,
                 on_error=lambda message: self._on_response({"error": message}))

    def _on_response(self, result):
        self.btn_send.setEnabled(True)
        self.http_progress.stop()
        if result.get("error"):
            self.http_status_pill.set_state(tr('خطا'), COLORS["danger"])
            self.response_body.append_line(result["error"], "error")
            return

        status = result["status"]
        color = (COLORS["success"] if status < 300 else
                 COLORS["warning"] if status < 400 else COLORS["danger"])
        self.http_status_pill.set_state(f"{status} {result.get('reason', '')}".strip(), color)

        timings = result.get("timings", {})
        self.tile_dns.set_value(timings.get("dns", "—"))
        self.tile_connect.set_value(timings.get("connect", "—"))
        self.tile_tls.set_value(timings.get("tls", "—"))
        self.tile_ttfb.set_value(timings.get("ttfb", "—"))
        self.tile_total.set_value(timings.get("total", "—"))

        tls = result.get("tls", {})
        redirects = result.get("redirects", [])
        self.http_meta.set_pairs([
            (tr('IP سرور'), result.get("resolved_ip", "—")),
            (tr('نوع محتوا'), (result.get("content_type") or "—").split(";")[0]),
            (tr('حجم پاسخ'), kit.human_bytes(result.get("size", 0))),
            (tr('نسخه‌ی TLS'), tls.get("protocol") or "—"),
            (tr('الگوریتم رمزنگاری'), tls.get("cipher") or "—"),
            (tr('تعداد ریدایرکت'), str(len(redirects))),
        ])

        self.response_body.set_text(result.get("pretty") or result.get("body") or "")
        self.response_headers.clear()
        for name, value in (result.get("headers") or {}).items():
            self.response_headers.append_line(f"{name}: {value}", "info")
        for hop in redirects:
            self.response_headers.append_line(
                f"↪ {hop['status']}  {hop['from']} → {hop['to']}", "warn")

    # ---------------------------------------------------- تب ۲: گواهی TLS
    def _build_tls_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(
            tr('بازرسی گواهی TLS'), "lock", accent=COLORS["magenta"],
            subtitle=tr('صادرکننده، تاریخ انقضا، دامنه‌های پوشش‌داده‌شده و نسخه‌ی پروتکل'))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.tls_host = input_field("example.com", COLORS["magenta"], height=38, ltr=True)
        self.tls_host.returnPressed.connect(self._inspect_tls)
        self.tls_port = input_field("443", COLORS["magenta"], height=38, ltr=True)
        self.tls_port.setFixedWidth(96)
        inspect_button = primary_button(tr('بازرسی'), COLORS["magenta"], icon="search", width=118, height=38)
        inspect_button.clicked.connect(self._inspect_tls)
        row.addWidget(self.tls_host, 1)
        row.addWidget(self.tls_port, 0)
        row.addWidget(inspect_button, 0)
        card.body.addLayout(row)
        self.tls_progress = ProgressStrip(COLORS["magenta"])
        card.body.addWidget(self.tls_progress)
        layout.addWidget(card)

        result_card = SectionCard(tr('نتیجه'), "shield", accent=COLORS["cyan"])
        self.tls_pill = StatusPill("—", COLORS["muted_text"])
        result_card.add_action(self.tls_pill)
        tiles = QHBoxLayout()
        tiles.setSpacing(9)
        self.tile_days = StatTile(tr('روز تا انقضا'), "—", COLORS["primary_lime"], "clock")
        self.tile_protocol = StatTile(tr('پروتکل'), "—", COLORS["cyan"], "lock")
        self.tile_issuer = StatTile(tr('صادرکننده'), "—", COLORS["purple"], "shield")
        for tile in (self.tile_days, self.tile_protocol, self.tile_issuer):
            tiles.addWidget(tile, 1)
        result_card.body.addLayout(tiles)
        self.tls_grid = KeyValueGrid(columns=2)
        result_card.body.addWidget(self.tls_grid)
        result_card.body.addWidget(kit.divider())
        result_card.body.addWidget(rlabel(tr('دامنه‌های پوشش‌داده‌شده (SAN)'), 11, COLORS["secondary_text"]))
        self.tls_sans = OutputConsole(tr('پس از بازرسی، فهرست دامنه‌ها اینجا می‌آید…'), height=140)
        result_card.body.addWidget(self.tls_sans, 1)
        layout.addWidget(result_card, 1)
        return kit.scroll_page(body)

    def _inspect_tls(self):
        host = self.tls_host.text().strip()
        if not host:
            toast(self, tr('نام میزبان را وارد کنید.'), "warn")
            return
        port = self.tls_port.text().strip()
        self.tls_progress.start()
        self.tls_pill.set_state(tr('در حال بررسی…'), COLORS["muted_text"])
        run_task(self, nk_diag.inspect_tls, host, int(port) if port.isdigit() else 443,
                 on_done=self._on_tls,
                 on_error=lambda message: self._on_tls({"error": message}))

    def _on_tls(self, info):
        self.tls_progress.stop()
        self.tls_sans.clear()
        if info.get("error") and not info.get("subject"):
            self.tls_pill.set_state(tr('ناموفق'), COLORS["danger"])
            self.tls_grid.set_pairs([(tr('خطا'), info["error"])])
            self.tile_days.set_value("—")
            self.tile_protocol.set_value("—")
            self.tile_issuer.set_value("—")
            return

        days = info.get("days_left")
        verified = info.get("verified", False)
        if not verified:
            self.tls_pill.set_state(tr('گواهی معتبر نیست'), COLORS["danger"])
        elif days is not None and days < 0:
            self.tls_pill.set_state(tr('منقضی شده'), COLORS["danger"])
        elif days is not None and days < 21:
            self.tls_pill.set_state(tr('نزدیک به انقضا'), COLORS["warning"])
        else:
            self.tls_pill.set_state(tr('معتبر'), COLORS["success"])

        day_color = (COLORS["danger"] if days is None or days < 0 else
                     COLORS["warning"] if days < 21 else COLORS["success"])
        self.tile_days.set_value(days if days is not None else "—", day_color)
        self.tile_protocol.set_value(info.get("protocol") or "—")
        self.tile_issuer.set_value(info.get("issuer") or info.get("issuer_org") or "—")

        self.tls_grid.set_pairs([
            (tr('دامنه‌ی گواهی'), info.get("subject") or "—"),
            (tr('سازمان'), info.get("organization") or "—"),
            (tr('صادرکننده'), info.get("issuer") or "—"),
            (tr('سازمان صادرکننده'), info.get("issuer_org") or "—"),
            (tr('معتبر از'), info.get("valid_from") or "—"),
            (tr('معتبر تا'), info.get("valid_to") or "—"),
            (tr('الگوریتم رمزنگاری'), info.get("cipher") or "—"),
            (tr('طول کلید'), tr('{} بیت').format(info.get('cipher_bits', 0))),
        ])
        sans = info.get("sans") or []
        if sans:
            for name in sans:
                self.tls_sans.append_line(name, "info")
            self.tls_sans.set_status(tr('{} دامنه').format(len(sans)))
        else:
            self.tls_sans.append_line(tr('دامنه‌ی جایگزینی اعلام نشده است.'), "dim")
        if info.get("error"):
            self.tls_sans.append_line(info["error"], "error")

    # -------------------------------------------------- تب ۳: رکوردهای DNS
    def _build_dns_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(
            tr('پرس‌وجوی رکورد DNS'), "search", accent=COLORS["primary_lime"],
            subtitle=tr('پرس‌وجوی مستقیم از سرور دلخواه، با TTL دقیق — دقیق‌تر از nslookup'))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.dns_name = input_field("example.com", COLORS["primary_lime"], height=38, ltr=True)
        self.dns_name.returnPressed.connect(self._query_dns)
        self.dns_type = style_combobox(StyledComboBox(), COLORS["primary_lime"], height=38)
        self.dns_type.addItems([t for t in nk_dnsq.RECORD_TYPES if t != "ANY"] + [tr('همه')])
        self.dns_type.setFixedWidth(110)
        self.dns_server = style_combobox(StyledComboBox(), COLORS["primary_lime"], height=38)
        for label, ip in nk_dnsq.PUBLIC_RESOLVERS:
            self.dns_server.addItem(label, ip)
        self.dns_server.setFixedWidth(178)
        query_button = primary_button(tr('پرس‌وجو'), COLORS["primary_lime"], icon="search",
                                       width=124, height=38)
        query_button.clicked.connect(self._query_dns)
        row.addWidget(self.dns_name, 1)
        row.addWidget(self.dns_type, 0)
        row.addWidget(self.dns_server, 0)
        row.addWidget(query_button, 0)
        card.body.addLayout(row)
        self.dns_progress = ProgressStrip(COLORS["primary_lime"])
        card.body.addWidget(self.dns_progress)

        self.dns_pill = StatusPill("—", COLORS["muted_text"])
        card.add_action(self.dns_pill)

        self.dns_table = DataTable([
            (tr('نام'), 0), (tr('نوع'), 90), ("TTL", 100), (tr('مقدار'), 420),
        ], accent=COLORS["primary_lime"])
        self.dns_table.setMinimumHeight(230)
        card.body.addWidget(self.dns_table, 1)
        layout.addWidget(card, 1)

        compare_card = SectionCard(
            tr('مقایسه‌ی ریزولورها'), "layers", accent=COLORS["danger"],
            subtitle=tr('اگر پاسخ سرورهای مختلف یکی نباشد، یعنی مسیر DNS شما دستکاری شده است'))
        compare_button = compare_card.add_action(
            primary_button(tr('مقایسه کن'), COLORS["danger"], icon="radar", width=126))
        compare_button.clicked.connect(self._compare_resolvers)
        self.compare_progress = ProgressStrip(COLORS["danger"])
        compare_card.body.addWidget(self.compare_progress)
        self.compare_table = DataTable([
            (tr('سرور DNS'), 190), (tr('وضعیت'), 130), (tr('زمان پاسخ'), 124), (tr('پاسخ'), 0),
        ], accent=COLORS["danger"])
        self.compare_table.setMinimumHeight(200)
        compare_card.body.addWidget(self.compare_table, 1)
        layout.addWidget(compare_card, 1)
        return kit.scroll_page(body)

    def _query_dns(self):
        name = self.dns_name.text().strip()
        if not name:
            toast(self, tr('نام دامنه را وارد کنید.'), "warn")
            return
        rtype = self.dns_type.currentText()
        server = self.dns_server.currentData() or ""
        self.dns_progress.start()
        self.dns_pill.set_state(tr('در حال پرس‌وجو…'), COLORS["muted_text"])
        if rtype == tr('همه'):
            run_task(self, nk_dnsq.query_all, name, server, on_done=self._on_dns_all,
                     on_error=lambda message: self._on_dns_error(message))
        else:
            run_task(self, nk_dnsq.query, name, rtype, server, on_done=self._on_dns_one,
                     on_error=lambda message: self._on_dns_error(message))

    def _on_dns_error(self, message):
        self.dns_progress.stop()
        self.dns_pill.set_state(tr('خطا'), COLORS["danger"])
        self.dns_table.set_rows([[message, "—", "—", "—"]], [None])

    def _on_dns_one(self, result):
        self.dns_progress.stop()
        status = result.get("status", "")
        self.dns_pill.set_state(f"{status} · {result.get('elapsed_ms', 0)} ms",
                                 COLORS["success"] if status == "NOERROR" else COLORS["danger"])
        rows = [[a["name"], a["type"], a["ttl"], a["value"]] for a in result.get("answers", [])]
        if not rows:
            rows = [[result.get("query", ""), result.get("type", ""), "—",
                     tr('پاسخی برای این نوع رکورد وجود ندارد.')]]
        self.dns_table.set_rows(rows, result.get("answers", []))

    def _on_dns_all(self, results):
        self.dns_progress.stop()
        rows, ok_count = [], 0
        for result in results:
            for answer in result.get("answers", []):
                rows.append([answer["name"], answer["type"], answer["ttl"], answer["value"]])
                ok_count += 1
        self.dns_pill.set_state(tr('{} رکورد').format(ok_count),
                                 COLORS["success"] if ok_count else COLORS["warning"])
        self.dns_table.set_rows(rows or [["—", "—", "—", tr('هیچ رکوردی پیدا نشد.')]], [])

    def _compare_resolvers(self):
        name = self.dns_name.text().strip()
        if not name:
            toast(self, tr('اول نام دامنه را در کادر بالا بنویسید.'), "warn")
            return
        self.compare_progress.start()
        rtype = self.dns_type.currentText()
        if rtype == tr('همه'):
            rtype = "A"
        run_task(self, nk_dnsq.compare_resolvers, name, None, rtype,
                 on_done=self._on_compare,
                 on_error=lambda _message: self._on_compare([]))

    def _on_compare(self, rows):
        self.compare_progress.stop()
        table_rows, colors = [], {}
        answers = set()
        for index, row in enumerate(rows or []):
            values = " · ".join(row["values"]) if row["values"] else (row["error"] or "—")
            table_rows.append([row["server"], row["status"], f"{row['ms']} ms", values])
            colors[(index, 1)] = (COLORS["success"] if row["status"] == "NOERROR"
                                   else COLORS["danger"])
            if row["values"]:
                answers.add(tuple(sorted(row["values"])))
        self.compare_table.set_rows(table_rows, list(rows or []), colors)
        if len(answers) > 1:
            toast(self, tr('پاسخ سرورهای مختلف یکسان نیست — احتمال دستکاری DNS توسط شبکه/ISP.'),
                  "warn", duration=6000)
