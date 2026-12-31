#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صفحه‌ی «امنیت شبکه»: فایروال ویندوز، فایل hosts و پراکسی سیستم."""

from i18n import tr, ui_direction

from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from PyQt6.QtGui import QFont

from theme import COLORS
from ui_utils import StyledComboBox, right_hug, rlabel, style_combobox
import ui_kit as kit
from ui_kit import (
    DataTable, EmptyState, KeyValueGrid, PageHeader, ProgressStrip, SearchBox,
    SectionCard, SegmentedTabs, StatusPill, checkbox, confirm, form_row,
    ghost_button, input_field, primary_button, danger_button, toast,
)
from widgets_basic import ToggleSwitch
from tasks import run_task

from netkit import security as nk_security

PROFILE_LABELS = {"Domain": tr('دامنه'), "Private": tr('خصوصی'), "Public": tr('عمومی')}


class SecurityPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(ui_direction())
        self._hosts_entries = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.header = PageHeader(
            tr('امنیت شبکه'), tr('فایروال، فایل hosts و پراکسی سیستم — همه در یک جا'),
            icon="firewall", accent=COLORS["danger"])
        root.addWidget(self.header)

        self.tabs = SegmentedTabs([tr('فایروال'), tr('فایل hosts'), tr('پراکسی سیستم')], accent=COLORS["danger"])
        self.tabs.changed.connect(self._on_tab)
        root.addWidget(self.tabs)

        host = QWidget()
        host.setStyleSheet("background: transparent;")
        self.stack_layout = QVBoxLayout(host)
        self.stack_layout.setContentsMargins(0, 0, 0, 0)
        self.stack_layout.setSpacing(0)
        root.addWidget(host, 1)

        self.panels = [self._build_firewall_panel(), self._build_hosts_panel(), self._build_proxy_panel()]
        for panel in self.panels:
            self.stack_layout.addWidget(panel)
            panel.hide()
        self.panels[0].show()

        self.reload_firewall()

    def _on_tab(self, index):
        for i, panel in enumerate(self.panels):
            panel.setVisible(i == index)
        if index == 0:
            self.reload_firewall()
        elif index == 1:
            self.reload_hosts()
        else:
            self.reload_proxy()

    # ------------------------------------------------------ تب ۱: فایروال
    def _build_firewall_panel(self):
        body, layout = kit.page_body()

        state_card = SectionCard(tr('وضعیت پروفایل‌های فایروال'), "shield", accent=COLORS["danger"],
                                 subtitle=tr('ویندوز برای هر نوع شبکه یک پروفایل جدا دارد'))
        self.profile_row = QHBoxLayout()
        self.profile_row.setSpacing(9)
        self.profile_tiles = {}
        for profile in nk_security.PROFILES:
            tile = _FirewallProfileTile(profile, self._set_profile_state)
            self.profile_tiles[profile] = tile
            self.profile_row.addWidget(tile, 1)
        state_card.body.addLayout(self.profile_row)
        layout.addWidget(state_card)

        rules_card = SectionCard(tr('قوانین فایروال'), "list", accent=COLORS["warning"],
                                 subtitle=tr('خواندن کامل فهرست چند ثانیه طول می‌کشد — ویندوز صدها قانون دارد'))
        self.rule_search = SearchBox(tr('جست‌وجوی نام قانون…'), COLORS["warning"], width=240)
        self.rule_search.changed.connect(lambda text: self.rule_table.filter(text))
        controls = QHBoxLayout()
        controls.addWidget(self.rule_search)
        controls.addStretch()
        rules_card.body.addLayout(controls)
        self.direction_combo = style_combobox(StyledComboBox(), COLORS["warning"], height=34)
        self.direction_combo.addItem(tr('ورودی'), "Inbound")
        self.direction_combo.addItem(tr('خروجی'), "Outbound")
        self.direction_combo.addItem(tr('هر دو'), "")
        self.direction_combo.setFixedWidth(120)
        self.direction_combo.currentIndexChanged.connect(lambda _index: self.reload_rules())
        controls.addWidget(self.direction_combo)
        self.enabled_only = checkbox(tr('فقط فعال‌ها'), True, COLORS["warning"])
        self.enabled_only.stateChanged.connect(lambda _state: self.reload_rules())
        controls.addWidget(self.enabled_only)
        load_button = rules_card.add_action(ghost_button(tr('بارگذاری'), icon="refresh", width=112))
        load_button.clicked.connect(self.reload_rules)

        self.rule_progress = ProgressStrip(COLORS["warning"])
        rules_card.body.addWidget(self.rule_progress)
        self.rule_table = DataTable([
            (tr('نام قانون'), 0), (tr('جهت'), 96), (tr('اقدام'), 96), (tr('وضعیت'), 96),
            (tr('پروفایل'), 150), (tr('گروه'), 220),
        ], accent=COLORS["warning"])
        self.rule_table.setMinimumHeight(240)
        rules_card.body.addWidget(self.rule_table, 1)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        toggle_button = ghost_button(tr('فعال/غیرفعال‌کردن'), icon="power", width=162)
        delete_button = danger_button(tr('حذف قانون'), icon="trash", width=124)
        toggle_button.clicked.connect(self._toggle_rule)
        delete_button.clicked.connect(self._delete_rule)
        actions.addStretch(1)
        actions.addWidget(delete_button)
        actions.addWidget(toggle_button)
        rules_card.body.addLayout(actions)
        layout.addWidget(rules_card, 1)

        add_card = SectionCard(
            tr('بازکردن یک پورت'), "plus", accent=COLORS["primary_lime"],
            subtitle=tr('متداول‌ترین کارِ برنامه‌نویس‌ها: در دسترس‌کردن سرور محلی برای بقیه‌ی دستگاه‌های شبکه'))
        self.rule_name = input_field("Dev Server", COLORS["primary_lime"])
        self.rule_port = input_field("3000", COLORS["primary_lime"], ltr=True)
        self.rule_proto = style_combobox(StyledComboBox(), COLORS["primary_lime"], height=36)
        self.rule_proto.addItems(["TCP", "UDP"])
        add_card.body.addWidget(form_row(tr('نام قانون'), self.rule_name))
        add_card.body.addWidget(form_row(tr('پورت'), self.rule_port))
        add_card.body.addWidget(form_row(tr('پروتکل'), self.rule_proto))
        create_button = primary_button(tr('ساخت قانون'), COLORS["primary_lime"], icon="plus", width=140)
        create_button.clicked.connect(self._add_rule)
        add_card.body.addLayout(kit.button_row(create_button))
        layout.addWidget(add_card)
        return kit.scroll_page(body)

    def reload_firewall(self):
        if getattr(self, "_firewall_busy", False):
            return
        self._firewall_busy = True
        for tile in self.profile_tiles.values():
            tile.switch.setEnabled(False)
        run_task(self, nk_security.firewall_state, on_done=self._on_firewall_state,
                 on_error=lambda _message: self._on_firewall_state({}))

    def _on_firewall_state(self, state):
        self._firewall_busy = False
        for profile, tile in self.profile_tiles.items():
            data = (state or {}).get(profile, {})
            tile.set_state(data.get("enabled"), data.get("inbound", ""))

    def _set_profile_state(self, profile, enabled):
        if not enabled and not confirm(self, tr('خاموش کردن فایروال'),
                tr('فایروال شبکهٔ {} خاموش شود؟').format(PROFILE_LABELS.get(profile, profile)),
                danger=True, confirm_text=tr('خاموش کن')):
            self.profile_tiles[profile].switch.setChecked(True)
            return
        self._firewall_busy = True
        for tile in self.profile_tiles.values():
            tile.switch.setEnabled(False)
        run_task(self, nk_security.set_firewall_profile, profile, enabled,
                 on_done=self._on_firewall_result,
                 on_error=lambda message: self._on_firewall_result((False, message)))

    def _on_firewall_result(self, result):
        self._firewall_busy = False
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        toast(self, message, "ok" if ok else "error")
        self.reload_firewall()

    def reload_rules(self):
        self._rules_request = getattr(self, "_rules_request", 0) + 1
        request = self._rules_request
        self.rule_table.set_rows([])
        self.rule_progress.start()
        run_task(self, nk_security.list_rules,
                 self.direction_combo.currentData() or None,
                 self.enabled_only.isChecked(),
                 on_done=lambda rows: self._on_rules(rows) if request == self._rules_request else None,
                 on_error=lambda message: self._rule_error(message) if request == self._rules_request else None)

    def _rule_error(self, message):
        self.rule_progress.stop()
        toast(self, message, "error")

    def _on_rules(self, rules):
        self.rule_progress.stop()
        rows, payloads, colors = [], [], {}
        for index, rule in enumerate(rules or []):
            rows.append([
                rule["display"],
                tr('ورودی') if rule["direction"] == "Inbound" else tr('خروجی'),
                tr('اجازه') if rule["action"] == "Allow" else tr('مسدود'),
                tr('فعال') if rule["enabled"] else tr('غیرفعال'),
                _profile_text(rule["profile"]), rule["group"] or "—",
            ])
            payloads.append(rule)
            colors[(index, 2)] = COLORS["success"] if rule["action"] == "Allow" else COLORS["danger"]
            colors[(index, 3)] = COLORS["primary_lime"] if rule["enabled"] else COLORS["muted_text"]
        self.rule_table.set_rows(rows, payloads, colors)
        self.rule_table.filter(self.rule_search.text())

    def _toggle_rule(self):
        rule = self.rule_table.selected_payload()
        if not rule:
            toast(self, tr('اول یک قانون را انتخاب کنید.'), "warn")
            return
        run_task(self, nk_security.set_rule_enabled, rule["name"], not rule["enabled"],
                 on_done=self._on_rule_result,
                 on_error=lambda message: self._on_rule_result((False, message)))

    def _delete_rule(self):
        rule = self.rule_table.selected_payload()
        if not rule:
            toast(self, tr('اول یک قانون را انتخاب کنید.'), "warn")
            return
        if not confirm(self, tr('حذف قانون فایروال'),
                       tr('قانون «{}» برای همیشه حذف شود؟ اگر قانونِ خودِ ویندوز باشد، ممکن است سرویسی از کار بیفتد.').format(rule['display']),
                       danger=True, confirm_text=tr('حذف')):
            return
        run_task(self, nk_security.delete_rule, rule["name"], on_done=self._on_rule_result,
                 on_error=lambda message: self._on_rule_result((False, message)))

    def _add_rule(self):
        name = self.rule_name.text().strip()
        port = self.rule_port.text().strip()
        if not name or not port.isdigit():
            toast(self, tr('نام قانون و شماره‌ی پورت را درست وارد کنید.'), "warn")
            return
        run_task(self, nk_security.add_rule, name, "Inbound", "Allow",
                 self.rule_proto.currentText(), port,
                 on_done=self._on_rule_result,
                 on_error=lambda message: self._on_rule_result((False, message)))

    def _on_rule_result(self, result):
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        toast(self, message, "ok" if ok else "error")
        if ok:
            self.reload_rules()

    # ---------------------------------------------------- تب ۲: فایل hosts
    def _build_hosts_panel(self):
        body, layout = kit.page_body()

        info = SectionCard(tr('فایل hosts'), "file", accent=COLORS["cyan"],
                           subtitle=nk_security.hosts_path())
        info.body.addWidget(rlabel(
            tr('فایل hosts پیش از هر پرس‌وجوی DNS خوانده می‌شود: هر دامنه‌ای که اینجا به یک IP نگاشت شود، مستقیم به همان می‌رود. کاربردهای رایج: نگاشت دامنه‌ی پروژه به سرور محلی هنگام توسعه، و مسدودکردن دامنه‌های تبلیغاتی با نگاشت به 127.0.0.1. پیش از هر ذخیره، یک نسخه‌ی پشتیبان کنار فایل اصلی ساخته می‌شود.'),
            11, COLORS["muted_text"], wrap=True))
        layout.addWidget(info)

        card = SectionCard(tr('ورودی‌ها'), "list", accent=COLORS["primary_lime"])
        self.hosts_search = SearchBox(tr('جست‌وجوی دامنه یا IP…'), COLORS["primary_lime"], width=240)
        self.hosts_search.changed.connect(lambda text: self.hosts_table.filter(text))
        card.actions.addWidget(self.hosts_search)
        backup_button = card.add_action(ghost_button(tr('بازگردانی پشتیبان'), icon="history", width=160))
        backup_button.clicked.connect(self._restore_hosts)

        self.hosts_table = DataTable([
            (tr('وضعیت'), 100), (tr('آدرس IP'), 158), (tr('دامنه‌ها'), 0), (tr('توضیح'), 220),
        ], accent=COLORS["primary_lime"])
        self.hosts_table.setMinimumHeight(250)
        card.body.addWidget(self.hosts_table, 1)
        self.hosts_empty = EmptyState(tr('فایل hosts خالی است'),
                                       tr('با فرم پایین اولین نگاشت را اضافه کنید.'), icon="file")
        self.hosts_empty.hide()
        card.body.addWidget(self.hosts_empty)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        toggle_button = ghost_button(tr('فعال/غیرفعال‌کردن'), icon="power", width=162)
        delete_button = danger_button(tr('حذف ورودی'), icon="trash", width=124)
        toggle_button.clicked.connect(self._toggle_host)
        delete_button.clicked.connect(self._delete_host)
        actions.addStretch(1)
        actions.addWidget(delete_button)
        actions.addWidget(toggle_button)
        card.body.addLayout(actions)
        layout.addWidget(card, 1)

        add_card = SectionCard(tr('افزودن نگاشت تازه'), "plus", accent=COLORS["magenta"])
        self.host_ip = input_field("127.0.0.1", COLORS["magenta"], ltr=True)
        self.host_names = input_field("myapp.local  api.myapp.local", COLORS["magenta"], ltr=True)
        self.host_comment = input_field(tr('توضیح اختیاری'), COLORS["magenta"])
        add_card.body.addWidget(form_row(tr('آدرس IP'), self.host_ip))
        add_card.body.addWidget(form_row(tr('دامنه‌ها'), self.host_names,
                                          hint=tr('چند دامنه را با فاصله از هم جدا کنید')))
        add_card.body.addWidget(form_row(tr('توضیح'), self.host_comment))
        quick = QHBoxLayout()
        quick.setSpacing(6)
        quick.addWidget(rlabel(tr('میان‌بر:'), 10, COLORS["muted_text"]), 0)
        for label, value in ((tr('سرور محلی'), "127.0.0.1"), (tr('مسدودسازی'), "0.0.0.0")):
            chip = ghost_button(label, height=28, width=104)
            chip.clicked.connect(lambda _checked=False, ip=value: self.host_ip.setText(ip))
            quick.addWidget(chip)
        quick.addStretch(1)
        add_card.body.addLayout(quick)
        add_button = primary_button(tr('افزودن و ذخیره'), COLORS["magenta"], icon="save", width=152)
        add_button.clicked.connect(self._add_host)
        add_card.body.addLayout(kit.button_row(add_button))
        layout.addWidget(add_card)
        return kit.scroll_page(body)

    def reload_hosts(self):
        run_task(self, nk_security.read_hosts, on_done=self._on_hosts,
                 on_error=lambda _message: self._on_hosts(([], "")))

    def _on_hosts(self, result):
        entries, _raw = result if isinstance(result, tuple) else ([], "")
        self._hosts_entries = entries or []
        rows, payloads, colors = [], [], {}
        for index, entry in enumerate(self._hosts_entries):
            rows.append([
                tr('فعال') if entry["enabled"] else tr('غیرفعال'),
                entry["ip"], "  ".join(entry["hosts"]), entry["comment"] or "—",
            ])
            payloads.append(entry)
            colors[(index, 0)] = COLORS["primary_lime"] if entry["enabled"] else COLORS["muted_text"]
        self.hosts_table.set_rows(rows, payloads, colors)
        self.hosts_table.filter(self.hosts_search.text())
        has_any = bool(self._hosts_entries)
        self.hosts_table.setVisible(has_any)
        self.hosts_empty.setVisible(not has_any)

    def _write_hosts(self):
        run_task(self, nk_security.write_hosts, list(self._hosts_entries),
                 on_done=self._on_hosts_written,
                 on_error=lambda message: self._on_hosts_written((False, message)))

    def _on_hosts_written(self, result):
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        toast(self, message, "ok" if ok else "error")
        self.reload_hosts()

    def _add_host(self):
        ip = self.host_ip.text().strip()
        names = self.host_names.text().split()
        if not ip or not names:
            toast(self, tr('آدرس IP و حداقل یک دامنه لازم است.'), "warn")
            return
        self._hosts_entries.append({
            "enabled": True, "ip": ip, "hosts": names,
            "comment": self.host_comment.text().strip(),
        })
        self._write_hosts()
        self.host_names.clear()
        self.host_comment.clear()

    def _toggle_host(self):
        entry = self.hosts_table.selected_payload()
        if not entry:
            toast(self, tr('اول یک ورودی را انتخاب کنید.'), "warn")
            return
        entry["enabled"] = not entry.get("enabled", True)
        self._write_hosts()

    def _delete_host(self):
        entry = self.hosts_table.selected_payload()
        if not entry:
            toast(self, tr('اول یک ورودی را انتخاب کنید.'), "warn")
            return
        if not confirm(self, tr('حذف ورودی hosts'),
                       tr('نگاشت {} → {} حذف شود؟').format(entry['ip'], ' '.join(entry['hosts'])),
                       danger=True, confirm_text=tr('حذف')):
            return
        self._hosts_entries = [e for e in self._hosts_entries if e is not entry]
        self._write_hosts()

    def _restore_hosts(self):
        if not confirm(self, tr('بازگردانی نسخه‌ی پشتیبان'),
                       tr('فایل hosts از آخرین نسخه‌ی پشتیبانی که این برنامه ساخته بازگردانی شود؟ تغییرات فعلی از بین می‌روند.')):
            return
        run_task(self, nk_security.restore_hosts, on_done=self._on_hosts_written,
                 on_error=lambda message: self._on_hosts_written((False, message)))

    # --------------------------------------------------- تب ۳: پراکسی
    def _build_proxy_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(tr('پراکسی سیستم'), "globe", accent=COLORS["blue"],
                           subtitle=tr('همان تنظیماتی که مرورگرها و بیشتر ابزارهای ویندوز از آن پیروی می‌کنند'))
        self.proxy_pill = StatusPill(tr('در حال بررسی…'), COLORS["muted_text"])
        card.add_action(self.proxy_pill)

        self.proxy_grid = KeyValueGrid(columns=2)
        card.body.addWidget(self.proxy_grid)
        card.body.addWidget(kit.divider())

        self.proxy_server = input_field("127.0.0.1:8080", COLORS["blue"], ltr=True)
        self.proxy_bypass = input_field("<local>", COLORS["blue"], ltr=True)
        card.body.addWidget(form_row(tr('آدرس پراکسی'), self.proxy_server,
                                      hint=tr('قالب host:port — مثلاً 127.0.0.1:8080')))
        card.body.addWidget(form_row(tr('استثناها'), self.proxy_bypass,
                                      hint=tr('آدرس‌هایی که نباید از پراکسی رد شوند؛ با ; جدا کنید')))
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        enable_button = primary_button(tr('فعال‌کردن پراکسی'), COLORS["blue"], icon="bolt", width=162)
        disable_button = ghost_button(tr('غیرفعال‌کردن'), icon="power", width=132)
        enable_button.clicked.connect(self._enable_proxy)
        disable_button.clicked.connect(self._disable_proxy)
        buttons.addStretch(1)
        buttons.addWidget(disable_button)
        buttons.addWidget(enable_button)
        card.body.addLayout(buttons)
        layout.addWidget(card)

        pac_card = SectionCard(tr('اسکریپت پیکربندی خودکار (PAC)'), "file", accent=COLORS["purple"],
                               subtitle=tr('به‌جای یک پراکسی ثابت، یک اسکریپت تصمیم می‌گیرد هر آدرس از کجا برود'))
        self.pac_url = input_field("http://example.com/proxy.pac", COLORS["purple"], ltr=True)
        pac_card.body.addWidget(form_row(tr('آدرس PAC'), self.pac_url))
        pac_button = primary_button(tr('اعمال PAC'), COLORS["purple"], icon="bolt", width=134)
        pac_button.clicked.connect(self._apply_pac)
        pac_card.body.addLayout(kit.button_row(pac_button))
        layout.addWidget(pac_card)
        layout.addStretch(1)
        return kit.scroll_page(body)

    def reload_proxy(self):
        run_task(self, nk_security.get_proxy, on_done=self._on_proxy,
                 on_error=lambda _message: self._on_proxy({}))

    def _on_proxy(self, info):
        enabled = bool(info.get("enabled"))
        self.proxy_pill.set_state(tr('فعال') if enabled else tr('غیرفعال'),
                                   COLORS["success"] if enabled else COLORS["muted_text"])
        self.proxy_grid.set_pairs([
            (tr('وضعیت'), tr('فعال') if enabled else tr('غیرفعال')),
            (tr('سرور پراکسی'), info.get("server") or "—"),
            (tr('استثناها'), info.get("bypass") or "—"),
            (tr('اسکریپت PAC'), info.get("pac") or "—"),
        ])
        if info.get("server"):
            self.proxy_server.setText(info["server"])
        if info.get("bypass"):
            self.proxy_bypass.setText(info["bypass"])
        if info.get("pac"):
            self.pac_url.setText(info["pac"])

    def _enable_proxy(self):
        run_task(self, nk_security.set_proxy, self.proxy_server.text().strip(),
                 self.proxy_bypass.text().strip() or "<local>",
                 on_done=self._on_proxy_result,
                 on_error=lambda message: self._on_proxy_result((False, message)))

    def _disable_proxy(self):
        run_task(self, nk_security.disable_proxy, on_done=self._on_proxy_result,
                 on_error=lambda message: self._on_proxy_result((False, message)))

    def _apply_pac(self):
        run_task(self, nk_security.set_pac, self.pac_url.text().strip(),
                 on_done=self._on_proxy_result,
                 on_error=lambda message: self._on_proxy_result((False, message)))

    def _on_proxy_result(self, result):
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        toast(self, message, "ok" if ok else "error")
        self.reload_proxy()


class _FirewallProfileTile(QWidget):
    """کاشی یک پروفایل فایروال با کلید روشن/خاموش."""

    def __init__(self, profile, on_toggle, parent=None):
        super().__init__(parent)
        self._profile = profile
        self._on_toggle = on_toggle
        self.setStyleSheet("background: transparent;")

        from PyQt6.QtWidgets import QFrame
        frame = QFrame()
        frame.setObjectName("fwTile")
        frame.setStyleSheet(f"""
            QFrame#fwTile {{
                background-color: {COLORS['inner_card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 11px;
            }}
        """)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)

        column = QVBoxLayout(frame)
        column.setContentsMargins(13, 11, 13, 11)
        column.setSpacing(7)
        column.addLayout(right_hug(rlabel(PROFILE_LABELS.get(profile, profile), 12,
                                           COLORS["primary_text"], QFont.Weight.Bold)))
        self.detail = rlabel("—", 10, COLORS["muted_text"])
        column.addLayout(right_hug(self.detail))

        row = QHBoxLayout()
        row.setSpacing(8)
        self.pill = StatusPill("—", COLORS["muted_text"])
        self.switch = ToggleSwitch(False)
        self.switch.hide()
        self.switch.setAccessibleName(PROFILE_LABELS.get(profile, profile))
        self.switch.toggled_signal.connect(self._toggled)
        row.addWidget(self.pill, 0)
        row.addStretch(1)
        row.addWidget(self.switch, 0)
        column.addLayout(row)

    def set_state(self, enabled, inbound):
        # `setChecked` سیگنال نمی‌فرستد (فقط کلیک کاربر می‌فرستد)، پس اینجا
        # حلقه‌ی بازخوردیِ «به‌روزرسانی وضعیت → اعمال دوباره» پیش نمی‌آید.
        self.switch.setVisible(enabled is not None)
        self.switch.setEnabled(enabled is not None)
        if enabled is None:
            self.pill.set_state(tr('نامشخص'), COLORS["muted_text"])
            self.detail.setText(tr('وضعیت خوانده نشد'))
            return
        self.switch.setChecked(bool(enabled))
        self.pill.set_state(tr('روشن') if enabled else tr('خاموش'),
                            COLORS["success"] if enabled else COLORS["danger"])
        self.detail.setText(tr('ورودی پیش‌فرض: {}').format(_action_label(inbound)) if inbound else "—")

    def _toggled(self, checked):
        self._on_toggle(self._profile, checked)


def _action_label(value):
    return {"Block": tr('مسدود'), "Allow": tr('اجازه'), "NotConfigured": tr('تنظیم‌نشده')}.get(
        str(value), str(value) or "—")


def _profile_text(value):
    text = str(value or "Any")
    for english, persian in PROFILE_LABELS.items():
        text = text.replace(english, persian)
    return text.replace("Any", tr('همه'))
