#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صفحه‌ی «پورت‌ها و اتصالات» — ابزار روزمره‌ی برنامه‌نویس‌ها.

چهار بخش: اتصالات زنده (چه فرایندی چه پورتی را گرفته)، بررسی و اسکن پورت،
فوروارد پورت، و کشف دستگاه‌های شبکه‌ی محلی.
"""

from i18n import tr, ui_direction

from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from PyQt6.QtCore import QTimer

from theme import COLORS
from ui_utils import StyledComboBox, right_hug, rlabel, style_combobox
import ui_kit as kit
from ui_kit import (
    DataTable, EmptyState, OutputConsole, PageHeader, ProgressStrip,
    SearchBox, SectionCard, SegmentedTabs, StatTile, checkbox, confirm, form_row,
    ghost_button, input_field, primary_button, danger_button, toast,
)
from tasks import run_task

from netkit import ports as nk_ports

#: وضعیت سوکت‌ها به فارسی — «LISTEN» برای کاربر غیرمتخصص معنایی ندارد.
STATE_LABELS = {
    "LISTEN": tr('در حال گوش‌دادن'), "ESTABLISHED": tr('برقرار'), "TIME_WAIT": tr('در انتظار پایان'),
    "CLOSE_WAIT": tr('در حال بستن'), "SYN_SENT": tr('در حال اتصال'), "SYN_RECV": tr('دریافت اتصال'),
    "FIN_WAIT1": tr('خاتمه ۱'), "FIN_WAIT2": tr('خاتمه ۲'), "LAST_ACK": tr('آخرین تایید'),
    "CLOSING": tr('بسته‌شدن'), "NONE": "—",
}

STATE_COLORS = {
    "LISTEN": "primary_lime", "ESTABLISHED": "cyan", "TIME_WAIT": "muted_text",
    "CLOSE_WAIT": "warning", "SYN_SENT": "warning",
}


class PortsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(ui_direction())
        self._connections = []
        self._scan_task = None
        self._discover_task = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.header = PageHeader(
            tr('پورت‌ها و اتصالات'), tr('ببینید چه چیزی روی سیستم شما گوش می‌دهد و به کجا وصل است'),
            icon="plug", accent=COLORS["primary_lime"])
        root.addWidget(self.header)

        self.tabs = SegmentedTabs(
            [tr('اتصالات زنده'), tr('بررسی و اسکن پورت'), tr('فوروارد پورت'), tr('دستگاه‌های شبکه')],
            accent=COLORS["primary_lime"])
        self.tabs.changed.connect(self._on_tab)
        root.addWidget(self.tabs)

        host = QWidget()
        host.setStyleSheet("background: transparent;")
        self.stack_layout = QVBoxLayout(host)
        self.stack_layout.setContentsMargins(0, 0, 0, 0)
        self.stack_layout.setSpacing(0)
        root.addWidget(host, 1)

        self.panels = [
            self._build_connections_panel(),
            self._build_checker_panel(),
            self._build_forward_panel(),
            self._build_discovery_panel(),
        ]
        for panel in self.panels:
            self.stack_layout.addWidget(panel)
            panel.hide()
        self.panels[0].show()

        self.reload_connections()

    def _on_tab(self, index):
        for i, panel in enumerate(self.panels):
            panel.setVisible(i == index)
        if index == 0:
            self.reload_connections()
        elif index == 2:
            self._reload_forwards()

    # ------------------------------------------------ تب ۱: اتصالات زنده
    def _build_connections_panel(self):
        body, layout = kit.page_body()

        tiles = QHBoxLayout()
        tiles.setSpacing(9)
        self.tile_total = StatTile(tr('کل اتصالات'), "—", COLORS["cyan"], "link")
        self.tile_listen = StatTile(tr('در حال گوش‌دادن'), "—", COLORS["primary_lime"], "plug")
        self.tile_established = StatTile(tr('اتصال برقرار'), "—", COLORS["purple"], "activity")
        self.tile_processes = StatTile(tr('فرایند درگیر'), "—", COLORS["magenta"], "layers")
        for tile in (self.tile_total, self.tile_listen, self.tile_established, self.tile_processes):
            tiles.addWidget(tile, 1)
        layout.addLayout(tiles)

        card = SectionCard(tr('اتصالات شبکه'), "activity", accent=COLORS["primary_lime"],
                           subtitle=tr('روی هر ردیف دوبار کلیک کنید تا جزئیات فرایندش را ببینید'))
        self.search = SearchBox(tr('جست‌وجوی پورت، فرایند یا آدرس…'), COLORS["primary_lime"], width=250)
        self.search.changed.connect(lambda text: self.conn_table.filter(text))
        controls = QHBoxLayout()
        controls.addWidget(self.search)
        controls.addStretch()
        card.body.addLayout(controls)
        self.only_listen = checkbox(tr('فقط گوش‌دهنده‌ها'), False, COLORS["primary_lime"])
        self.only_listen.stateChanged.connect(lambda _state: self._render_connections())
        controls.addWidget(self.only_listen)
        self.auto_refresh = checkbox(tr('بروزرسانی خودکار'), False, COLORS["primary_lime"])
        self.auto_refresh.stateChanged.connect(self._toggle_auto_refresh)
        controls.addWidget(self.auto_refresh)
        refresh = ghost_button(tr('بروزرسانی'), icon="refresh", width=112)
        refresh.clicked.connect(self.reload_connections)
        card.add_action(refresh)

        self.conn_progress = ProgressStrip(COLORS["primary_lime"])
        card.body.addWidget(self.conn_progress)

        self.conn_table = DataTable([
            (tr('پروتکل'), 74), (tr('پورت محلی'), 92), (tr('آدرس محلی'), 128), (tr('مقصد'), 0),
            (tr('پورت مقصد'), 92), (tr('وضعیت'), 132), (tr('سرویس'), 108), (tr('فرایند'), 150), ("PID", 72),
        ], accent=COLORS["primary_lime"])
        self.conn_table.setMinimumHeight(300)
        self.conn_table.row_activated.connect(self._show_process)
        card.body.addWidget(self.conn_table, 1)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.btn_kill = danger_button(tr('بستن فرایند انتخاب‌شده'), icon="trash", width=200)
        self.btn_kill.clicked.connect(self._kill_selected)
        self.btn_copy_row = ghost_button(tr('کپی اطلاعات اتصال'), icon="copy", width=164)
        self.btn_copy_row.clicked.connect(self._copy_selected)
        actions.addStretch(1)
        actions.addWidget(self.btn_copy_row)
        actions.addWidget(self.btn_kill)
        card.body.addLayout(actions)
        layout.addWidget(card, 1)

        self._auto_timer = QTimer(self)
        self._auto_timer.timeout.connect(self._refresh_visible)
        return kit.scroll_page(body)

    def _toggle_auto_refresh(self):
        if self.auto_refresh.isChecked():
            self._auto_timer.start(4000)
        else:
            self._auto_timer.stop()

    def _refresh_visible(self):
        if self.isVisible() and self.tabs.current()==0 and not self._loading:
            self.reload_connections()

    _loading = False

    def reload_connections(self):
        if self._loading:
            return
        self._loading = True
        self.conn_progress.start()
        run_task(self, nk_ports.list_connections,
                 on_done=self._on_connections,
                 on_error=lambda message: self._on_connections([]))

    def _on_connections(self, rows):
        self._loading = False
        self.conn_progress.stop()
        self._connections = rows or []
        self._render_connections()

        listening = sum(1 for row in self._connections if row["status"] == "LISTEN")
        established = sum(1 for row in self._connections if row["status"] == "ESTABLISHED")
        processes = len({row["pid"] for row in self._connections if row["pid"]})
        self.tile_total.set_value(len(self._connections))
        self.tile_listen.set_value(listening)
        self.tile_established.set_value(established)
        self.tile_processes.set_value(processes)

    def _render_connections(self):
        rows, payloads, colors = [], [], {}
        source = self._connections
        if self.only_listen.isChecked():
            source = [row for row in source if row["status"] == "LISTEN"]
        for index, row in enumerate(source):
            rows.append([
                row["proto"], row["lport"] or "—", row["local"] or "—",
                row["remote"] or "—", row["rport"] or "—",
                STATE_LABELS.get(row["status"], row["status"]),
                row["service"] or "—", row["process"], row["pid"] or "—",
            ])
            payloads.append(row)
            colors[(index, 5)] = COLORS[STATE_COLORS.get(row["status"], "secondary_text")]
        self.conn_table.set_rows(rows, payloads, colors)
        self.conn_table.filter(self.search.text())

    def _kill_selected(self):
        row = self.conn_table.selected_payload()
        if not row or not row.get("pid"):
            toast(self, tr('اول یک اتصال با فرایند مشخص انتخاب کنید.'), "warn")
            return
        if not confirm(self, tr('بستن فرایند'),
                       tr('فرایند «{}» (PID {}) که پورت {} را گرفته، بسته شود؟ کار ذخیره‌نشده‌ی آن از بین می‌رود.').format(row['process'], row['pid'], row['lport']),
                       danger=True, confirm_text=tr('ببند')):
            return
        run_task(self, nk_ports.kill_process, row["pid"],
                 on_done=self._on_killed,
                 on_error=lambda message: self._on_killed((False, message)))

    def _on_killed(self, result):
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        toast(self, message, "ok" if ok else "error")
        self.reload_connections()

    def _copy_selected(self):
        row = self.conn_table.selected_payload()
        if not row:
            toast(self, tr('اول یک اتصال را انتخاب کنید.'), "warn")
            return
        from PyQt6.QtGui import QGuiApplication
        text = (f"{row['proto']} {row['local']}:{row['lport']} → "
                f"{row['remote'] or '-'}:{row['rport'] or '-'} "
                f"[{row['status']}] {row['process']} (PID {row['pid']})")
        QGuiApplication.clipboard().setText(text)
        toast(self, tr('اطلاعات اتصال کپی شد.'), "ok")

    def _show_process(self, row):
        if not row or not row.get("pid"):
            return
        run_task(self, nk_ports.process_details, row["pid"], on_done=self._on_process_details)

    def _on_process_details(self, info):
        if info.get("error"):
            toast(self, tr('خواندن جزئیات فرایند ناموفق بود: {}').format(info['error']), "error")
            return
        details = "\n".join([
            tr('نام: {}').format(info.get('name', '—')),
            f"PID: {info.get('pid')}",
            tr('کاربر: {}').format(info.get('user', '—')),
            tr('حافظه: {}').format(kit.human_bytes(info.get('memory', 0))),
            tr('مسیر: {}').format(info.get('exe') or '—'),
        ])
        toast(self, details.replace("\n", " · "), "info", duration=6000)

    # -------------------------------------------- تب ۲: بررسی و اسکن پورت
    def _build_checker_panel(self):
        body, layout = kit.page_body()

        local_card = SectionCard(
            tr('این پورت آزاد است؟'), "search", accent=COLORS["cyan"],
            subtitle=tr('پیش از اجرای سرور محلی چک کنید — و اگر اشغال بود، ببینید مقصر کیست'))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.local_port = input_field("3000", COLORS["cyan"], ltr=True)
        self.local_port.setFixedWidth(120)
        self.local_port.returnPressed.connect(self._check_local_port)
        check_button = primary_button(tr('بررسی پورت'), COLORS["cyan"], icon="search", width=138)
        check_button.clicked.connect(self._check_local_port)
        row.addWidget(rlabel(tr('شماره‌ی پورت:'), 11, COLORS["secondary_text"]), 0)
        row.addWidget(self.local_port, 0)
        row.addWidget(check_button, 0)
        row.addStretch(1)
        local_card.body.addLayout(row)

        quick = QHBoxLayout()
        quick.setSpacing(6)
        quick.addWidget(rlabel(tr('میان‌بر:'), 10, COLORS["muted_text"]), 0)
        for port in (3000, 5173, 8000, 8080, 5432, 3306, 6379, 27017):
            chip = ghost_button(str(port), height=28, width=64)
            chip.clicked.connect(lambda _checked=False, value=port: self._quick_port(value))
            quick.addWidget(chip)
        quick.addStretch(1)
        local_card.body.addLayout(quick)

        self.local_result = OutputConsole(tr('نتیجه‌ی بررسی پورت اینجا نشان داده می‌شود…'), height=130)
        local_card.body.addWidget(self.local_result)
        layout.addWidget(local_card)

        remote_card = SectionCard(
            tr('اسکن پورت روی یک میزبان'), "radar", accent=COLORS["purple"],
            subtitle=tr('بررسی می‌کند کدام پورت‌های یک سرور از دید شما باز هستند'))
        form = QHBoxLayout()
        form.setSpacing(8)
        self.scan_host = input_field("example.com  ·  192.168.1.1", COLORS["purple"], ltr=True)
        self.scan_preset = style_combobox(StyledComboBox(), COLORS["purple"])
        self.scan_preset.addItems(list(nk_ports.SCAN_PRESETS.keys()) + [tr('دلخواه')])
        self.scan_preset.currentTextChanged.connect(self._on_preset)
        form.addWidget(self.scan_host, 1)
        form.addWidget(self.scan_preset, 0)
        remote_card.body.addWidget(form_row(tr('میزبان'), _wrap(form)))

        self.scan_ports_field = input_field("80,443,8000-8100", COLORS["purple"], ltr=True)
        remote_card.body.addWidget(form_row(tr('پورت‌ها'), self.scan_ports_field,
                                             hint=tr('با کاما جدا کنید؛ بازه با خط تیره — مثلاً {}').format(kit.ltr('8000-8100'))))

        self.scan_progress = ProgressStrip(COLORS["purple"])
        remote_card.body.addWidget(self.scan_progress)
        self.scan_status = rlabel("", 11, COLORS["muted_text"])
        remote_card.body.addLayout(right_hug(self.scan_status))

        self.scan_table = DataTable([
            (tr('پورت'), 96), (tr('وضعیت'), 118), (tr('سرویس'), 0), (tr('تاخیر'), 110),
        ], accent=COLORS["purple"])
        self.scan_table.setMinimumHeight(190)
        remote_card.body.addWidget(self.scan_table, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.btn_scan = primary_button(tr('شروع اسکن'), COLORS["purple"], icon="radar", width=136)
        self.btn_scan_stop = ghost_button(tr('توقف'), icon="stop", width=92)
        self.btn_scan.clicked.connect(self._start_scan)
        self.btn_scan_stop.clicked.connect(self._stop_scan)
        self.btn_scan_stop.setEnabled(False)
        buttons.addStretch(1)
        buttons.addWidget(self.btn_scan_stop)
        buttons.addWidget(self.btn_scan)
        remote_card.body.addLayout(buttons)
        layout.addWidget(remote_card, 1)

        self._on_preset(self.scan_preset.currentText())
        return kit.scroll_page(body)

    def _on_preset(self, name):
        preset = nk_ports.SCAN_PRESETS.get(name)
        if preset:
            self.scan_ports_field.setText(",".join(str(p) for p in preset))
            self.scan_ports_field.setEnabled(False)
        else:
            self.scan_ports_field.setEnabled(True)

    def _quick_port(self, port):
        self.local_port.setText(str(port))
        self._check_local_port()

    def _check_local_port(self):
        text = self.local_port.text().strip()
        if not text.isdigit():
            toast(self, tr('شماره‌ی پورت معتبر نیست.'), "warn")
            return
        port = int(text)
        self.local_result.clear()
        self.local_result.append_line(tr('$ بررسی پورت {} …').format(port), "cmd")
        run_task(self, self._probe_local, port, on_done=self._on_local_port)

    @staticmethod
    def _probe_local(port):
        free = nk_ports.is_port_free(port)
        users = [] if free else nk_ports.who_uses_port(port)
        return port, free, users

    def _on_local_port(self, result):
        port, free, users = result
        service = nk_ports.WELL_KNOWN.get(port, "")
        if free:
            self.local_result.append_line(tr('✓ پورت {} آزاد است — می‌توانید رویش سرور بالا بیاورید.').format(port), "ok")
            if service:
                self.local_result.append_line(tr('  (پورت استاندارد {})').format(service), "dim")
            return
        self.local_result.append_line(tr('✗ پورت {} اشغال است.').format(port), "error")
        if not users:
            self.local_result.append_line(
                tr('  فرایند صاحب پورت شناسایی نشد — برنامه را با دسترسی ادمین اجرا کنید.'), "warn")
            return
        for user in users:
            self.local_result.append_line(
                f"  {user['process']} (PID {user['pid']}) — {user['proto']} "
                f"{user['local']}:{user['lport']} [{user['status']}]", "warn")
        self.local_result.append_line(
            tr('  برای آزادکردن پورت، از تب «اتصالات زنده» فرایند را ببندید.'), "dim")

    def _start_scan(self):
        host = self.scan_host.text().strip()
        if not host:
            toast(self, tr('میزبان مقصد را وارد کنید.'), "warn")
            return
        ports = nk_ports.parse_port_spec(self.scan_ports_field.text())
        if not ports:
            toast(self, tr('فهرست پورت‌ها معتبر نیست.'), "warn")
            return
        self.scan_table.set_rows([], [])
        self.scan_progress.set_value(0.0)
        self.scan_status.setText(tr('در حال اسکن {} پورت روی {} …').format(len(ports), host))
        self.btn_scan.setEnabled(False)
        self.btn_scan_stop.setEnabled(True)
        self._scan_done_count = 0
        self._scan_total = len(ports)
        self._scan_task = run_task(
            self, nk_ports.scan_ports, host, ports,
            on_progress=self._on_scan_progress,
            on_done=self._on_scan_done,
            on_error=lambda message: self._on_scan_done([]))

    def _on_scan_progress(self, payload):
        self._scan_done_count += 1
        self.scan_progress.set_value(self._scan_done_count / max(1, self._scan_total))

    def _stop_scan(self):
        if self._scan_task:
            self._scan_task.cancel()
        self.scan_status.setText(tr('اسکن متوقف شد.'))
        self.btn_scan.setEnabled(True)
        self.btn_scan_stop.setEnabled(False)

    def _on_scan_done(self, open_ports):
        self.btn_scan.setEnabled(True)
        self.btn_scan_stop.setEnabled(False)
        self.scan_progress.stop()
        rows, colors = [], {}
        for index, entry in enumerate(open_ports or []):
            rows.append([entry["port"], tr('باز'), entry["service"] or "—", f"{entry['latency']} ms"])
            colors[(index, 1)] = COLORS["success"]
        self.scan_table.set_rows(rows, list(open_ports or []), colors)
        count = len(open_ports or [])
        self.scan_status.setText(
            tr('{} پورت باز پیدا شد.').format(count) if count else tr('هیچ پورت بازی پیدا نشد.'))

    # ------------------------------------------------- تب ۳: فوروارد پورت
    def _build_forward_panel(self):
        body, layout = kit.page_body()

        info = SectionCard(
            tr('فوروارد پورت (portproxy)'), "link", accent=COLORS["blue"],
            subtitle=tr('ترافیک یک پورت روی این دستگاه را به آدرس دیگری هدایت می‌کند'))
        info.body.addWidget(rlabel(
            tr('کاربرد رایج: سرویسی که داخل WSL یا یک ماشین مجازی بالا آمده، از دید بقیه‌ی دستگاه‌های شبکه در دسترس نیست. با یک قانون فوروارد، پورت روی ویندوز باز می‌شود و ترافیک به‌صورت شفاف به مقصد داخلی می‌رسد. این قوانین به دسترسی ادمین نیاز دارند و پس از ری‌استارت هم باقی می‌مانند.'),
            11, COLORS["muted_text"], wrap=True))
        layout.addWidget(info)

        add_card = SectionCard(tr('افزودن قانون تازه'), "plus", accent=COLORS["primary_lime"])
        self.fwd_listen = input_field("8080", COLORS["primary_lime"], ltr=True)
        self.fwd_target = input_field("127.0.0.1", COLORS["primary_lime"], ltr=True)
        self.fwd_target_port = input_field("3000", COLORS["primary_lime"], ltr=True)
        add_card.body.addWidget(form_row(tr('پورت شنونده'), self.fwd_listen,
                                          hint=tr('پورتی که روی این دستگاه باز می‌شود')))
        add_card.body.addWidget(form_row(tr('آدرس مقصد'), self.fwd_target))
        add_card.body.addWidget(form_row(tr('پورت مقصد'), self.fwd_target_port))
        add_button = primary_button(tr('افزودن فوروارد'), COLORS["primary_lime"], icon="plus", width=152)
        add_button.clicked.connect(self._add_forward)
        add_card.body.addLayout(kit.button_row(add_button))
        layout.addWidget(add_card)

        list_card = SectionCard(tr('قوانین فعال'), "list", accent=COLORS["cyan"])
        reload_button = ghost_button(tr('بروزرسانی'), icon="refresh", width=112)
        reload_button.clicked.connect(self._reload_forwards)
        list_card.add_action(reload_button)
        self.fwd_table = DataTable([
            (tr('آدرس شنونده'), 0), (tr('پورت شنونده'), 118), (tr('آدرس مقصد'), 190), (tr('پورت مقصد'), 118),
        ], accent=COLORS["cyan"])
        self.fwd_table.setMinimumHeight(160)
        list_card.body.addWidget(self.fwd_table, 1)
        self.fwd_empty = EmptyState(tr('هیچ قانون فورواردی تعریف نشده'),
                                     tr('با فرم بالا اولین قانون را بسازید.'), icon="link")
        # تا وقتی نتیجه‌ی خواندن قوانین نرسیده، نه جدولِ خالی نشان بده نه پیامِ
        # «چیزی نیست» — هر دو با هم، کاربر را گمراه می‌کنند.
        self.fwd_empty.hide()
        list_card.body.addWidget(self.fwd_empty)
        delete_button = danger_button(tr('حذف قانون انتخاب‌شده'), icon="trash", width=176)
        delete_button.clicked.connect(self._delete_forward)
        list_card.body.addLayout(kit.button_row(delete_button))
        layout.addWidget(list_card, 1)
        return kit.scroll_page(body)

    def _add_forward(self):
        listen = self.fwd_listen.text().strip()
        target = self.fwd_target.text().strip()
        target_port = self.fwd_target_port.text().strip()
        if not (listen.isdigit() and target and target_port.isdigit()):
            toast(self, tr('پورت‌ها باید عددی و آدرس مقصد پر باشد.'), "warn")
            return
        run_task(self, nk_ports.add_portproxy, listen, target, target_port,
                 on_done=self._on_forward_result,
                 on_error=lambda message: self._on_forward_result((False, message)))

    def _delete_forward(self):
        rule = self.fwd_table.selected_payload()
        if not rule:
            toast(self, tr('اول یک قانون را انتخاب کنید.'), "warn")
            return
        if not confirm(self, tr('حذف قانون فوروارد'),
                       tr('قانون پورت {} حذف شود؟').format(rule['listen_port']), danger=True, confirm_text=tr('حذف')):
            return
        run_task(self, nk_ports.delete_portproxy, rule["listen_port"], rule["listen_address"],
                 on_done=self._on_forward_result,
                 on_error=lambda message: self._on_forward_result((False, message)))

    def _on_forward_result(self, result):
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        toast(self, message, "ok" if ok else "error")
        self._reload_forwards()

    def _reload_forwards(self):
        run_task(self, nk_ports.list_portproxy, on_done=self._on_forwards,
                 on_error=lambda _message: self._on_forwards([]))

    def _on_forwards(self, rules):
        rows = [[r["listen_address"], r["listen_port"], r["connect_address"], r["connect_port"]]
                for r in rules or []]
        self.fwd_table.set_rows(rows, list(rules or []))
        has_any = bool(rules)
        self.fwd_table.setVisible(has_any)
        self.fwd_empty.setVisible(not has_any)

    # ------------------------------------------- تب ۴: دستگاه‌های شبکه
    def _build_discovery_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(
            tr('دستگاه‌های شبکه‌ی محلی'), "radar", accent=COLORS["magenta"],
            subtitle=tr('چه کسی روی شبکه‌ی شماست — با IP، MAC، سازنده و نام دستگاه'))

        row = QHBoxLayout()
        row.setSpacing(8)
        self.subnet_field = input_field("192.168.1.0/24", COLORS["magenta"], ltr=True)
        self.btn_discover = primary_button(tr('شروع کشف'), COLORS["magenta"], icon="radar", width=134)
        self.btn_discover_stop = ghost_button(tr('توقف'), icon="stop", width=92)
        self.btn_discover.clicked.connect(self._start_discovery)
        self.btn_discover_stop.clicked.connect(self._stop_discovery)
        self.btn_discover_stop.setEnabled(False)
        row.addWidget(rlabel(tr('زیرشبکه:'), 11, COLORS["secondary_text"]), 0)
        row.addWidget(self.subnet_field, 1)
        row.addWidget(self.btn_discover_stop, 0)
        row.addWidget(self.btn_discover, 0)
        card.body.addLayout(row)

        self.discover_progress = ProgressStrip(COLORS["magenta"])
        card.body.addWidget(self.discover_progress)
        self.discover_status = rlabel("", 11, COLORS["muted_text"])
        card.body.addLayout(right_hug(self.discover_status))

        self.device_table = DataTable([
            (tr('آدرس IP'), 150), ("MAC", 168), (tr('سازنده'), 168), (tr('نام دستگاه'), 0), (tr('وضعیت'), 118),
        ], accent=COLORS["magenta"])
        self.device_table.setMinimumHeight(280)
        card.body.addWidget(self.device_table, 1)
        layout.addWidget(card, 1)

        run_task(self, nk_ports.local_subnet,
                 on_done=lambda subnet: self.subnet_field.setText(subnet or "192.168.1.0/24"))
        return kit.scroll_page(body)

    def _start_discovery(self):
        subnet = self.subnet_field.text().strip()
        self.device_table.set_rows([], [])
        self.discover_progress.set_value(0.0)
        self.discover_status.setText(tr('در حال جست‌وجوی دستگاه‌ها…'))
        self.btn_discover.setEnabled(False)
        self.btn_discover_stop.setEnabled(True)
        self._discover_task = run_task(
            self, nk_ports.discover_devices, subnet,
            on_progress=self._on_discovery_progress,
            on_done=self._on_devices,
            on_error=lambda message: self._on_devices([]))

    def _on_discovery_progress(self, payload):
        if isinstance(payload, tuple) and len(payload) == 2:
            done, total = payload
            self.discover_progress.set_value(done / max(1, total))
            self.discover_status.setText(tr('بررسی {} از {} آدرس…').format(done, total))

    def _stop_discovery(self):
        if self._discover_task:
            self._discover_task.cancel()
        self.discover_status.setText(tr('کشف متوقف شد.'))
        self.btn_discover.setEnabled(True)
        self.btn_discover_stop.setEnabled(False)

    def _on_devices(self, devices):
        self.btn_discover.setEnabled(True)
        self.btn_discover_stop.setEnabled(False)
        self.discover_progress.stop()
        rows = [[d["ip"], d["mac"], d["vendor"] or "—", d["hostname"] or "—", d["state"]]
                for d in devices or []]
        self.device_table.set_rows(rows, list(devices or []))
        count = len(devices or [])
        self.discover_status.setText(
            tr('{} دستگاه فعال پیدا شد.').format(count) if count else
            tr('دستگاهی پیدا نشد — زیرشبکه را بررسی کنید (حداکثر /22 پشتیبانی می‌شود).'))


def _wrap(layout):
    """یک لایه‌ی افقی را داخل ویجت می‌گذارد تا بشود در `form_row` استفاده شود."""
    widget = QWidget()
    widget.setStyleSheet("background: transparent;")
    widget.setLayout(layout)
    return widget
