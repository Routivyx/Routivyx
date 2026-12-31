#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صفحه‌ی «شبکه و آی‌پی»: کارت‌های شبکه، IP ثابت/DHCP، پروفایل‌ها، MAC و MTU.

این صفحه جایگزین کامل پنجره‌ی «Network Connections» ویندوز است: هر کاری که
آنجا با ۵ کلیک و سه پنجره‌ی تودرتو انجام می‌شود، اینجا در یک نما و با
اعتبارسنجی قبل از اعمال انجام می‌گیرد.
"""

from i18n import tr, ui_direction

from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from PyQt6.QtCore import Qt

from theme import COLORS
from ui_utils import StyledComboBox, right_hug, rlabel, style_combobox
import ui_kit as kit
from ui_kit import (
    DataTable, EmptyState, KeyValueGrid, PageHeader, SectionCard, SegmentedTabs,
    StatTile, StatusPill, confirm, form_row, ghost_button, input_field,
    primary_button, danger_button, toast,
)
from tasks import run_task

from netkit import adapters as nk_adapters
from netkit import profiles as nk_profiles

#: رنگ تاکید هر نوع کارت شبکه — کاربر باید با یک نگاه Wi-Fi را از VPN جدا کند.
KIND_STYLE = {
    "wifi": ("wifi", "cyan", tr('بی‌سیم')),
    "ethernet": ("server", "primary_lime", tr('کابلی')),
    "vpn": ("shield", "purple", "VPN"),
    "virtual": ("layers", "blue", tr('مجازی')),
    "bluetooth": ("signal", "magenta", tr('بلوتوث')),
    "other": ("globe", "muted_text", tr('سایر')),
}


#: وضعیت‌هایی که ویندوز به انگلیسی برمی‌گرداند، برای نمایش فارسی می‌شوند.
STATUS_LABELS = {
    "up": tr('فعال'),
    "disconnected": tr('قطع'),
    "not present": tr('موجود نیست'),
    "disabled": tr('غیرفعال'),
    "dormant": tr('خواب'),
    "lower layer down": tr('لینک قطع'),
}


def kind_visual(kind):
    icon, color_key, label = KIND_STYLE.get(kind, KIND_STYLE["other"])
    return icon, COLORS[color_key], label


def status_label(status):
    return STATUS_LABELS.get(str(status).strip().lower(), status or "—")


def join_ips(values):
    """چند IP را برای نمایش در یک خانه‌ی جدول کنار هم می‌گذارد."""
    return " · ".join(values) if values else "—"


class NetworkAdaptersPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(ui_direction())
        self._adapters = []

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.header = PageHeader(
            tr('شبکه و آی‌پی'), tr('کارت‌های شبکه، آدرس‌دهی، پروفایل‌ها و تنظیمات سخت‌افزاری'),
            icon="server", accent=COLORS["cyan"])
        self.refresh_btn = self.header.add_action(ghost_button(tr('بروزرسانی'), icon="refresh", width=118))
        self.refresh_btn.clicked.connect(self.reload)
        root.addWidget(self.header)

        self.tabs = SegmentedTabs(
            [tr('کارت‌های شبکه'), tr('آی‌پی و DHCP'), tr('پروفایل‌ها'), tr('MAC و MTU')], accent=COLORS["cyan"])
        self.tabs.changed.connect(self._on_tab)
        root.addWidget(self.tabs)

        self.stack_host = QWidget()
        self.stack_host.setStyleSheet("background: transparent;")
        self.stack_layout = QVBoxLayout(self.stack_host)
        self.stack_layout.setContentsMargins(0, 0, 0, 0)
        self.stack_layout.setSpacing(0)
        root.addWidget(self.stack_host, 1)

        self.panels = [
            self._build_overview_panel(),
            self._build_ip_panel(),
            self._build_profiles_panel(),
            self._build_hardware_panel(),
        ]
        for panel in self.panels:
            self.stack_layout.addWidget(panel)
            panel.hide()
        self.panels[0].show()

        self.reload()

    # ------------------------------------------------------------ چیدمان
    def _on_tab(self, index):
        for i, panel in enumerate(self.panels):
            panel.setVisible(i == index)
        if index == 2:
            self._reload_profiles()

    # ---------------------------------------------------- تب ۱: نمای کلی
    def _build_overview_panel(self):
        body, layout = kit.page_body()

        self.summary_row = QHBoxLayout()
        self.summary_row.setSpacing(9)
        self.tile_active = StatTile(tr('کارت فعال'), "—", COLORS["primary_lime"], "wifi")
        self.tile_ip = StatTile(tr('آدرس IP'), "—", COLORS["cyan"], "globe")
        self.tile_gateway = StatTile("Gateway", "—", COLORS["purple"], "target")
        self.tile_public = StatTile(tr('IP عمومی'), "…", COLORS["magenta"], "cloud")
        for tile in (self.tile_active, self.tile_ip, self.tile_gateway, self.tile_public):
            self.summary_row.addWidget(tile, 1)
        layout.addLayout(self.summary_row)

        card = SectionCard(tr('همه‌ی کارت‌های شبکه'), "layers", accent=COLORS["cyan"],
                           subtitle=tr('روی هر ردیف دوبار کلیک کنید تا جزئیات و اقدام‌هایش باز شود'))
        self.table = DataTable([
            (tr('نام'), 168), (tr('نوع'), 78), (tr('وضعیت'), 104), (tr('آدرس IP'), 128),
            ("Gateway", 124), ("DNS", 0), (tr('سرعت'), 96), ("MAC", 148),
        ], accent=COLORS["cyan"])
        self.table.setMinimumHeight(240)
        self.table.itemSelectionChanged.connect(self._on_select_adapter)
        card.body.addWidget(self.table, 1)
        layout.addWidget(card, 1)

        self.detail_card = SectionCard(tr('جزئیات و اقدام'), "manage", accent=COLORS["primary_lime"],
                                       subtitle=tr('یک کارت شبکه را از جدول بالا انتخاب کنید'))
        self.detail_grid = KeyValueGrid(columns=3)
        self.detail_card.body.addWidget(self.detail_grid)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.btn_toggle = ghost_button(tr('غیرفعال‌کردن'), icon="power", width=126)
        self.btn_restart = ghost_button(tr('ری‌استارت کارت'), icon="refresh", width=134)
        self.btn_release = ghost_button(tr('آزادسازی IP'), icon="trash", width=120)
        self.btn_renew = primary_button(tr('دریافت IP تازه'), COLORS["cyan"], icon="bolt", width=140)
        self.btn_toggle.clicked.connect(self._toggle_adapter)
        self.btn_restart.clicked.connect(self._restart_adapter)
        self.btn_release.clicked.connect(lambda: self._ip_lease(False))
        self.btn_renew.clicked.connect(lambda: self._ip_lease(True))
        actions.addStretch(1)
        for button in (self.btn_release, self.btn_renew, self.btn_restart, self.btn_toggle):
            button.setEnabled(False)
            actions.addWidget(button)
        self.detail_card.body.addLayout(actions)
        layout.addWidget(self.detail_card)

        return kit.scroll_page(body)

    def _on_select_adapter(self):
        adapter = self.table.selected_payload()
        enabled = adapter is not None
        for button in (self.btn_toggle, self.btn_restart, self.btn_release, self.btn_renew):
            button.setEnabled(enabled)
        if not adapter:
            self.detail_card.set_subtitle(tr('یک کارت شبکه را از جدول بالا انتخاب کنید'))
            self.detail_grid.set_pairs([])
            return

        _, _, kind_label = kind_visual(adapter["kind"])
        self.detail_card.set_subtitle(f"{adapter['name']} — {adapter['description']}")
        self.detail_grid.set_pairs([
            (tr('نوع اتصال'), kind_label),
            (tr('وضعیت'), status_label(adapter["status"])),
            (tr('سرعت لینک'), adapter["speed"] or "—"),
            (tr('آدرس IPv4'), adapter["ipv4"] or "—"),
            ("Subnet mask", adapter["mask"] or "—"),
            ("Gateway", adapter["gateway"] or "—"),
            (tr('حالت آدرس‌دهی'), tr('خودکار (DHCP)') if adapter["dhcp"] else tr('ثابت (Static)')),
            ("MTU", str(adapter["mtu"] or "—")),
            ("Interface index", str(adapter["index"] or "—")),
            ("MAC", adapter["mac"] or "—"),
            (tr('سرورهای DNS'), join_ips(adapter["dns"])),
            ("IPv6", adapter["ipv6"][0] if adapter["ipv6"] else "—"),
        ])
        self.btn_toggle.setText(tr('غیرفعال‌کردن') if adapter["up"] else tr('فعال‌کردن'))

    # ----------------------------------------------- تب ۲: آدرس‌دهی IP
    def _build_ip_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(tr('پیکربندی آدرس IP'), "globe", accent=COLORS["primary_lime"],
                           subtitle=tr('حالت خودکار یا آدرس ثابت — پیش از اعمال، مقادیر بررسی می‌شوند'))

        self.ip_adapter_combo = style_combobox(StyledComboBox(), COLORS["primary_lime"])
        self.ip_adapter_combo.currentTextChanged.connect(self._load_ip_form)
        card.body.addWidget(form_row(tr('کارت شبکه'), self.ip_adapter_combo))

        self.mode_tabs = SegmentedTabs([tr('خودکار (DHCP)'), tr('آدرس ثابت')], accent=COLORS["primary_lime"])
        self.mode_tabs.changed.connect(self._on_ip_mode)
        card.body.addWidget(form_row(tr('حالت آدرس‌دهی'), self.mode_tabs))

        self.static_box = QWidget()
        self.static_box.setStyleSheet("background: transparent;")
        static_layout = QVBoxLayout(self.static_box)
        static_layout.setContentsMargins(0, 0, 0, 0)
        static_layout.setSpacing(8)

        self.field_ip = input_field("192.168.1.50", ltr=True)
        self.field_mask = input_field("255.255.255.0", ltr=True)
        self.field_gateway = input_field("192.168.1.1", ltr=True)
        static_layout.addWidget(form_row(tr('آدرس IP'), self.field_ip))
        static_layout.addWidget(form_row("Subnet mask", self.field_mask,
                                          hint=tr('برای شبکه‌های خانگی معمولاً ۲۵۵.۲۵۵.۲۵۵.۰ است')))
        static_layout.addWidget(form_row("Gateway", self.field_gateway,
                                          hint=tr('آدرس مودم/روتر — باید در همان زیرشبکه‌ی IP باشد')))
        card.body.addWidget(self.static_box)

        self.field_dns1 = input_field("1.1.1.1", ltr=True)
        self.field_dns2 = input_field("1.0.0.1", ltr=True)
        dns_row = QHBoxLayout()
        dns_row.setSpacing(8)
        dns_row.addWidget(self.field_dns1, 1)
        dns_row.addWidget(self.field_dns2, 1)
        dns_wrap = QWidget()
        dns_wrap.setStyleSheet("background: transparent;")
        dns_wrap.setLayout(dns_row)
        card.body.addWidget(form_row(tr('سرورهای DNS'), dns_wrap,
                                      hint=tr('خالی بگذارید تا DNS هم از مودم گرفته شود')))

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.btn_apply_ip = primary_button(tr('اعمال پیکربندی'), COLORS["primary_lime"],
                                            icon="bolt", width=156, height=38)
        self.btn_apply_ip.clicked.connect(self._apply_ip)
        self.btn_save_profile = ghost_button(tr('ذخیره به‌عنوان پروفایل'), icon="pin", width=176)
        self.btn_save_profile.clicked.connect(self._save_current_as_profile)
        buttons.addStretch(1)
        buttons.addWidget(self.btn_save_profile)
        buttons.addWidget(self.btn_apply_ip)
        card.body.addLayout(buttons)
        layout.addWidget(card)

        current = SectionCard(tr('پیکربندی فعلی این کارت'), "info", accent=COLORS["blue"])
        self.current_grid = KeyValueGrid(columns=2)
        current.body.addWidget(self.current_grid)
        layout.addWidget(current)
        layout.addStretch(1)
        return kit.scroll_page(body)

    def _on_ip_mode(self, index):
        self.static_box.setVisible(index == 1)

    def _load_ip_form(self, name=None):
        name = name or self.ip_adapter_combo.currentText()
        adapter = next((a for a in self._adapters if a["name"] == name), None)
        if not adapter:
            return
        self.mode_tabs.set_current(0 if adapter["dhcp"] else 1)
        self.static_box.setVisible(not adapter["dhcp"])
        self.field_ip.setText(adapter["ipv4"])
        self.field_mask.setText(adapter["mask"] or "255.255.255.0")
        self.field_gateway.setText(adapter["gateway"])
        dns = adapter["dns"]
        self.field_dns1.setText(dns[0] if dns else "")
        self.field_dns2.setText(dns[1] if len(dns) > 1 else "")
        self.current_grid.set_pairs([
            (tr('آدرس فعلی'), adapter["ipv4"] or "—"),
            ("Gateway", adapter["gateway"] or "—"),
            (tr('حالت'), tr('خودکار (DHCP)') if adapter["dhcp"] else tr('ثابت')),
            ("DNS", join_ips(dns)),
            ("MTU", str(adapter["mtu"] or "—")),
            (tr('وضعیت'), status_label(adapter["status"])),
        ])

    def _collect_ip_form(self):
        return {
            "adapter": self.ip_adapter_combo.currentText(),
            "mode": "dhcp" if self.mode_tabs.current() == 0 else "static",
            "ip": self.field_ip.text().strip(),
            "mask": self.field_mask.text().strip(),
            "gateway": self.field_gateway.text().strip(),
            "dns": [v for v in (self.field_dns1.text().strip(), self.field_dns2.text().strip()) if v],
            "mtu": 0,
        }

    def _apply_ip(self):
        config = self._collect_ip_form()
        if not config["adapter"]:
            toast(self, tr('اول یک کارت شبکه انتخاب کنید.'), "warn")
            return
        if config["mode"] == "static":
            ok, message = nk_adapters.validate_static_config(
                config["ip"], config["mask"], config["gateway"])
            if not ok:
                toast(self, message, "error")
                return
        if not confirm(self, tr('اعمال پیکربندی شبکه'),
                       tr('پیکربندی روی «{}» اعمال شود؟ ممکن است اتصال شما چند ثانیه قطع شود.').format(config['adapter'])):
            return
        self.btn_apply_ip.setEnabled(False)
        run_task(self, nk_profiles.apply_profile, dict(config, name=tr('اعمال دستی')),
                 config["adapter"],
                 on_done=self._on_ip_applied,
                 on_error=lambda message: self._on_ip_applied((False, message)))

    def _on_ip_applied(self, result):
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        self.btn_apply_ip.setEnabled(True)
        toast(self, message, "ok" if ok else "error")
        self.reload()

    def _save_current_as_profile(self):
        config = self._collect_ip_form()
        name = _prompt_text(self, tr('نام پروفایل'), tr('این پیکربندی با چه نامی ذخیره شود؟'),
                            default=tr('پروفایل {}').format(config['adapter']))
        if not name:
            return
        config["name"] = name
        ok, message = nk_profiles.save_profile(config)
        toast(self, message, "ok" if ok else "error")
        if ok:
            self._reload_profiles()

    # ------------------------------------------------ تب ۳: پروفایل‌ها
    def _build_profiles_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(tr('پروفایل‌های ذخیره‌شده'), "layers", accent=COLORS["purple"],
                           subtitle=tr('یک پیکربندی کامل شبکه را با یک کلیک روی کارت انتخابی بنشانید'))
        self.btn_new_profile = card.add_action(
            ghost_button(tr('ساخت از وضعیت فعلی'), icon="plus", width=168))
        self.btn_new_profile.clicked.connect(self._create_profile_from_current)

        self.profile_table = DataTable([
            (tr('نام پروفایل'), 0), (tr('کارت پیشنهادی'), 150), (tr('حالت'), 92),
            ("IP", 130), ("Gateway", 125), ("DNS", 180), ("MTU", 70),
        ], accent=COLORS["purple"])
        self.profile_table.setMinimumHeight(190)
        self.profile_table.row_activated.connect(self._apply_profile)
        card.body.addWidget(self.profile_table, 1)

        self.profile_empty = EmptyState(
            tr('هنوز پروفایلی نساخته‌اید'),
            tr('پروفایل یعنی یک پیکربندی کامل شبکه (IP، Gateway، DNS و MTU) با یک نام. مثلاً «خانه»، «شرکت» و «آزمایشگاه» — و بعد جابه‌جایی بینشان فقط یک کلیک است.'),
            icon="layers")
        self.profile_empty.hide()
        card.body.addWidget(self.profile_empty)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.profile_target = style_combobox(StyledComboBox(), COLORS["purple"])
        self.profile_target.setFixedWidth(210)
        self.btn_apply_profile = primary_button(tr('اعمال روی کارت'), COLORS["purple"],
                                                 icon="bolt", width=152)
        self.btn_delete_profile = danger_button(tr('حذف پروفایل'), icon="trash", width=126)
        self.btn_apply_profile.clicked.connect(lambda: self._apply_profile(None))
        self.btn_delete_profile.clicked.connect(self._delete_profile)
        actions.addStretch(1)
        actions.addWidget(rlabel(tr('اعمال روی:'), 11, COLORS["muted_text"]))
        actions.addWidget(self.profile_target)
        actions.addWidget(self.btn_delete_profile)
        actions.addWidget(self.btn_apply_profile)
        card.body.addLayout(actions)
        layout.addWidget(card, 1)

        templates = SectionCard(tr('قالب‌های آماده'), "sparkle", accent=COLORS["cyan"],
                                subtitle=tr('نقطه‌ی شروع — بسازید و بعد دلخواه ویرایش کنید'))
        row = QHBoxLayout()
        row.setSpacing(9)
        for template in nk_profiles.builtin_templates():
            row.addWidget(self._template_chip(template), 1)
        templates.body.addLayout(row)
        layout.addWidget(templates)
        layout.addStretch(1)
        return kit.scroll_page(body)

    def _template_chip(self, template):
        chip = SectionCard(template["name"], "pin", accent=COLORS["cyan"])
        chip.body.addWidget(rlabel(template["hint"], 10, COLORS["muted_text"], wrap=True))
        button = kit.ghost_button(tr('افزودن به پروفایل‌ها'), icon="plus", height=30)
        button.clicked.connect(lambda: self._add_template(template))
        chip.body.addLayout(kit.button_row(button))
        return chip

    def _add_template(self, template):
        profile = {k: v for k, v in template.items() if k != "hint"}
        profile.setdefault("adapter", self.ip_adapter_combo.currentText())
        ok, message = nk_profiles.save_profile(dict(profile))
        toast(self, message, "ok" if ok else "error")
        self._reload_profiles()

    def _reload_profiles(self):
        profiles = nk_profiles.list_profiles()
        rows, payloads = [], []
        for profile in profiles:
            rows.append([
                profile.get("name", ""),
                profile.get("adapter", "") or "—",
                tr('خودکار') if profile.get("mode") == "dhcp" else tr('ثابت'),
                profile.get("ip", "") or "—",
                profile.get("gateway", "") or "—",
                join_ips(profile.get("dns") or []),
                str(profile.get("mtu") or "—"),
            ])
            payloads.append(profile)
        self.profile_table.set_rows(rows, payloads)
        has_any = bool(profiles)
        self.profile_table.setVisible(has_any)
        self.profile_empty.setVisible(not has_any)
        self.btn_apply_profile.setEnabled(has_any)
        self.btn_delete_profile.setEnabled(has_any)

    def _create_profile_from_current(self):
        adapter_name = self.ip_adapter_combo.currentText() or (
            self._adapters[0]["name"] if self._adapters else "")
        if not adapter_name:
            toast(self, tr('کارت شبکه‌ای پیدا نشد.'), "warn")
            return
        name = _prompt_text(self, tr('پروفایل تازه'),
                            tr('پیکربندی فعلی «{}» با چه نامی ذخیره شود؟').format(adapter_name),
                            default=tr('پروفایل من'))
        if not name:
            return
        profile = nk_profiles.capture_current(adapter_name, name)
        if not profile:
            toast(self, tr('خواندن پیکربندی فعلی ناموفق بود.'), "error")
            return
        ok, message = nk_profiles.save_profile(profile)
        toast(self, message, "ok" if ok else "error")
        self._reload_profiles()

    def _apply_profile(self, profile=None):
        profile = profile or self.profile_table.selected_payload()
        if not profile:
            toast(self, tr('اول یک پروفایل را انتخاب کنید.'), "warn")
            return
        target = self.profile_target.currentText() or profile.get("adapter")
        if not target:
            toast(self, tr('کارت شبکه‌ی مقصد مشخص نیست.'), "warn")
            return
        if not confirm(self, tr('اعمال پروفایل'),
                       tr('پروفایل «{}» روی «{}» اعمال شود؟').format(profile.get('name'), target)):
            return
        self.btn_apply_profile.setEnabled(False)
        run_task(self, nk_profiles.apply_profile, profile, target,
                 on_done=self._on_profile_applied,
                 on_error=lambda message: self._on_profile_applied((False, message)))

    def _on_profile_applied(self, result):
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        self.btn_apply_profile.setEnabled(True)
        toast(self, message, "ok" if ok else "error")
        self.reload()

    def _delete_profile(self):
        profile = self.profile_table.selected_payload()
        if not profile:
            toast(self, tr('اول یک پروفایل را انتخاب کنید.'), "warn")
            return
        if not confirm(self, tr('حذف پروفایل'), tr('پروفایل «{}» حذف شود؟').format(profile.get('name')),
                       danger=True, confirm_text=tr('حذف')):
            return
        nk_profiles.delete_profile(profile.get("name"))
        toast(self, tr('پروفایل حذف شد.'), "ok")
        self._reload_profiles()

    # ------------------------------------------------- تب ۴: MAC و MTU
    def _build_hardware_panel(self):
        body, layout = kit.page_body()

        self.hw_adapter_combo = style_combobox(StyledComboBox(), COLORS["magenta"])
        self.hw_adapter_combo.currentTextChanged.connect(self._load_hardware_form)
        picker = SectionCard(tr('کارت شبکه‌ی هدف'), "server", accent=COLORS["magenta"])
        picker.body.addWidget(form_row(tr('کارت شبکه'), self.hw_adapter_combo))
        layout.addWidget(picker)

        mac_card = SectionCard(
            tr('آدرس MAC'), "key", accent=COLORS["magenta"],
            subtitle=tr('تغییر MAC برای عبور از محدودیت‌های مبتنی بر دستگاه و حفظ حریم خصوصی در شبکه‌های عمومی'))
        self.mac_current = kit.mono_label("—", 13, COLORS["primary_text"])
        mac_card.body.addWidget(form_row(tr('MAC فعلی'), self.mac_current))
        self.field_mac = input_field("00:11:22:33:44:55", ltr=True)
        mac_card.body.addWidget(form_row(tr('MAC تازه'), self.field_mac,
                                          hint=tr('پس از اعمال، کارت شبکه خودکار ری‌استارت می‌شود')))
        mac_buttons = QHBoxLayout()
        mac_buttons.setSpacing(8)
        btn_random = ghost_button(tr('تولید تصادفی'), icon="sparkle", width=132)
        btn_reset_mac = ghost_button(tr('بازگشت به MAC کارخانه'), icon="refresh", width=186)
        btn_apply_mac = primary_button(tr('اعمال MAC'), COLORS["magenta"], icon="bolt", width=124)
        btn_random.clicked.connect(lambda: self.field_mac.setText(nk_adapters.random_mac()))
        btn_reset_mac.clicked.connect(self._reset_mac)
        btn_apply_mac.clicked.connect(self._apply_mac)
        mac_buttons.addStretch(1)
        for button in (btn_random, btn_reset_mac, btn_apply_mac):
            mac_buttons.addWidget(button)
        mac_card.body.addLayout(mac_buttons)
        layout.addWidget(mac_card)

        mtu_card = SectionCard(
            tr('MTU (بیشینه‌ی اندازه‌ی بسته)'), "layers", accent=COLORS["warning"],
            subtitle=tr('MTU نامناسب باعث کندی عجیب و قطعی‌های نامنظم می‌شود — کشف خودکار بهترین مقدار را پیدا می‌کند'))
        self.mtu_current = kit.mono_label("—", 13, COLORS["primary_text"])
        mtu_card.body.addWidget(form_row(tr('MTU فعلی'), self.mtu_current))
        self.field_mtu = input_field("1500", ltr=True)
        mtu_card.body.addWidget(form_row(tr('MTU تازه'), self.field_mtu,
                                          hint=tr('اترنت معمولی ۱۵۰۰ · ADSL/PPPoE معمولاً ۱۴۹۲')))
        self.mtu_status = rlabel("", 11, COLORS["muted_text"])
        mtu_card.body.addLayout(right_hug(self.mtu_status))
        mtu_buttons = QHBoxLayout()
        mtu_buttons.setSpacing(8)
        self.btn_discover_mtu = ghost_button(tr('کشف بهترین MTU'), icon="search", width=160)
        btn_apply_mtu = primary_button(tr('اعمال MTU'), COLORS["warning"], icon="bolt", width=124)
        self.btn_discover_mtu.clicked.connect(self._discover_mtu)
        btn_apply_mtu.clicked.connect(self._apply_mtu)
        mtu_buttons.addStretch(1)
        mtu_buttons.addWidget(self.btn_discover_mtu)
        mtu_buttons.addWidget(btn_apply_mtu)
        mtu_card.body.addLayout(mtu_buttons)
        layout.addWidget(mtu_card)

        ipv6_card = SectionCard(
            tr('IPv6 روی این کارت'), "globe", accent=COLORS["blue"],
            subtitle=tr('اگر ISP شما IPv6 ناقص می‌دهد، خاموش‌کردنش تاخیر اولِ هر اتصال را حذف می‌کند'))
        self.ipv6_status = StatusPill(tr('در حال بررسی…'), COLORS["muted_text"])
        row = QHBoxLayout()
        row.setSpacing(8)
        btn_ipv6_on = ghost_button(tr('فعال‌کردن IPv6'), width=136)
        btn_ipv6_off = ghost_button(tr('غیرفعال‌کردن IPv6'), width=150)
        btn_ipv6_on.clicked.connect(lambda: self._set_ipv6(True))
        btn_ipv6_off.clicked.connect(lambda: self._set_ipv6(False))
        row.addWidget(self.ipv6_status, 0)
        row.addStretch(1)
        row.addWidget(btn_ipv6_off)
        row.addWidget(btn_ipv6_on)
        ipv6_card.body.addLayout(row)
        layout.addWidget(ipv6_card)
        layout.addStretch(1)
        return kit.scroll_page(body)

    def _load_hardware_form(self, name=None):
        name = name or self.hw_adapter_combo.currentText()
        adapter = next((a for a in self._adapters if a["name"] == name), None)
        if not adapter:
            return
        self.mac_current.setText(adapter["mac"] or "—")
        self.mtu_current.setText(str(adapter["mtu"] or "—"))
        self.field_mtu.setText(str(adapter["mtu"] or 1500))
        self.ipv6_status.set_state(tr('در حال بررسی…'), COLORS["muted_text"])
        run_task(self, nk_adapters.is_ipv6_enabled, name,
                 on_done=lambda enabled: self.ipv6_status.set_state(
                     tr('IPv6 فعال است') if enabled else tr('IPv6 غیرفعال است'),
                     COLORS["success"] if enabled else COLORS["muted_text"]))

    def _apply_mac(self):
        name = self.hw_adapter_combo.currentText()
        mac = self.field_mac.text().strip()
        if not name or not mac:
            toast(self, tr('کارت شبکه و MAC تازه را مشخص کنید.'), "warn")
            return
        if not confirm(self, tr('تغییر آدرس MAC'),
                       tr('MAC کارت «{}» به {} تغییر کند؟ کارت شبکه ری‌استارت خواهد شد.').format(name, mac)):
            return
        run_task(self, nk_adapters.set_mac, name, mac, on_done=self._on_hardware_result,
                 on_error=lambda message: self._on_hardware_result((False, message)))

    def _reset_mac(self):
        name = self.hw_adapter_combo.currentText()
        if not name:
            return
        if not confirm(self, tr('بازگشت به MAC کارخانه'),
                       tr('MAC دستیِ کارت «{}» حذف و مقدار کارخانه بازگردانده شود؟').format(name)):
            return
        run_task(self, nk_adapters.reset_mac, name, on_done=self._on_hardware_result,
                 on_error=lambda message: self._on_hardware_result((False, message)))

    def _apply_mtu(self):
        name = self.hw_adapter_combo.currentText()
        run_task(self, nk_adapters.set_mtu, name, self.field_mtu.text().strip(),
                 on_done=self._on_hardware_result,
                 on_error=lambda message: self._on_hardware_result((False, message)))

    def _discover_mtu(self):
        self.btn_discover_mtu.setEnabled(False)
        self.mtu_status.setText(tr('در حال جست‌وجوی دودویی بهترین MTU…'))
        run_task(self, nk_adapters.discover_optimal_mtu, "8.8.8.8",
                 on_progress=lambda value: self.mtu_status.setText(tr('در حال آزمودن اندازه‌ی {}…').format(value)),
                 on_done=self._on_mtu_found,
                 on_error=lambda message: self._on_mtu_found(0))

    def _on_mtu_found(self, value):
        self.btn_discover_mtu.setEnabled(True)
        if not value:
            self.mtu_status.setText(tr('کشف MTU ناموفق بود — اتصال اینترنت را بررسی کنید.'))
            return
        self.field_mtu.setText(str(value))
        self.mtu_status.setText(tr('بهترین MTU برای این مسیر: {}').format(value))
        toast(self, tr('بهترین MTU کشف‌شده: {}').format(value), "ok")

    def _set_ipv6(self, enabled):
        name = self.hw_adapter_combo.currentText()
        if not name:
            return
        run_task(self, nk_adapters.set_ipv6_enabled, name, enabled,
                 on_done=self._on_hardware_result,
                 on_error=lambda message: self._on_hardware_result((False, message)))

    def _on_hardware_result(self, result):
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        toast(self, message, "ok" if ok else "error")
        self.reload()

    # ------------------------------------------------- اقدام‌های جدول
    def _toggle_adapter(self):
        adapter = self.table.selected_payload()
        if not adapter:
            return
        target_state = not adapter["up"]
        verb = tr('فعال') if target_state else tr('غیرفعال')
        if not confirm(self, tr('{}‌کردن کارت شبکه').format(verb),
                       tr('کارت «{}» {} شود؟').format(adapter['name'], verb),
                       danger=not target_state):
            return
        run_task(self, nk_adapters.set_enabled, adapter["name"], target_state,
                 on_done=self._on_hardware_result,
                 on_error=lambda message: self._on_hardware_result((False, message)))

    def _restart_adapter(self):
        adapter = self.table.selected_payload()
        if not adapter:
            return
        toast(self, tr('در حال ری‌استارت «{}»…').format(adapter['name']), "info")
        run_task(self, nk_adapters.restart_adapter, adapter["name"],
                 on_done=self._on_hardware_result,
                 on_error=lambda message: self._on_hardware_result((False, message)))

    def _ip_lease(self, renew):
        adapter = self.table.selected_payload()
        name = adapter["name"] if adapter else None
        function = nk_adapters.renew_ip if renew else nk_adapters.release_ip
        toast(self, tr('در حال دریافت IP تازه…') if renew else tr('در حال آزادسازی IP…'), "info")
        run_task(self, function, name, on_done=self._on_hardware_result,
                 on_error=lambda message: self._on_hardware_result((False, message)))

    # ------------------------------------------------------- بارگذاری
    def reload(self):
        self.refresh_btn.setEnabled(False)
        run_task(self, nk_adapters.list_adapters, on_done=self._on_adapters,
                 on_error=lambda message: self._on_adapters([]))
        import dns_backend
        if not dns_backend.load_settings().get("lookup_public", False):
            self.tile_public.set_value(tr('مخفی'))
            return
        run_task(self, nk_adapters.get_public_ip,
                 on_done=lambda ip: self.tile_public.set_value(ip or tr('نامشخص')),
                 on_error=lambda _message: self.tile_public.set_value(tr('نامشخص')))

    def _on_adapters(self, adapters):
        self.refresh_btn.setEnabled(True)
        self._adapters = adapters or []

        rows, payloads, colors = [], [], {}
        for index, adapter in enumerate(self._adapters):
            _, color, kind_label = kind_visual(adapter["kind"])
            rows.append([
                adapter["name"], kind_label, status_label(adapter["status"]),
                adapter["ipv4"] or "—", adapter["gateway"] or "—",
                join_ips(adapter["dns"]),
                adapter["speed"] or "—", adapter["mac"] or "—",
            ])
            payloads.append(adapter)
            colors[(index, 1)] = color
            colors[(index, 2)] = COLORS["success"] if adapter["up"] else COLORS["muted_text"]
        self.table.set_rows(rows, payloads, colors)

        active = next((a for a in self._adapters if a["up"] and a["gateway"]), None)
        self.tile_active.set_value(active["name"] if active else "—")
        self.tile_ip.set_value(active["ipv4"] if active else "—")
        self.tile_gateway.set_value(active["gateway"] if active else "—")

        names = [a["name"] for a in self._adapters]
        for combo in (self.ip_adapter_combo, self.hw_adapter_combo, self.profile_target):
            previous = combo.currentText()
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(names)
            if previous in names:
                combo.setCurrentText(previous)
            elif active:
                combo.setCurrentText(active["name"])
            combo.blockSignals(False)
        self._load_ip_form()
        self._load_hardware_form()
        self._on_select_adapter()


def _prompt_text(parent, title, message, default=""):
    """دیالوگ ورودی متنی هم‌سبک با برنامه (به‌جای QInputDialog که تم را نمی‌گیرد)."""
    from PyQt6.QtWidgets import QDialog

    dialog = QDialog(parent)
    dialog.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
    dialog.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    dialog.setModal(True)
    dialog.setLayoutDirection(ui_direction())

    shell = QVBoxLayout(dialog)
    shell.setContentsMargins(0, 0, 0, 0)
    card = SectionCard(title, "pin", accent=COLORS["primary_lime"])
    card.setMinimumWidth(420)
    shell.addWidget(card)

    card.body.addWidget(rlabel(message, 12, COLORS["secondary_text"], wrap=True))
    field = input_field(default, text=default)
    card.body.addWidget(field)

    cancel = ghost_button(tr('انصراف'), width=96)
    accept = primary_button(tr('ذخیره'), width=118)
    card.body.addLayout(kit.button_row(cancel, accept))
    cancel.clicked.connect(dialog.reject)
    accept.clicked.connect(dialog.accept)
    field.returnPressed.connect(dialog.accept)
    field.selectAll()
    field.setFocus()

    if dialog.exec() != QDialog.DialogCode.Accepted:
        return ""
    return field.text().strip()
