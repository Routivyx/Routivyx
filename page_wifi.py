#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صفحه‌ی Wi-Fi: اتصال فعلی، شبکه‌های اطراف و پروفایل‌های ذخیره‌شده."""

from i18n import tr, ui_direction

from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices

from theme import COLORS
from ui_utils import rlabel
import ui_kit as kit
from ui_kit import (
    DataTable, KeyValueGrid, PageHeader, ProgressStrip, SearchBox,
    SectionCard, SegmentedTabs, StatTile, StatusPill, confirm, ghost_button,
    primary_button, danger_button, toast,
)
from tasks import run_task

from netkit import wifi as nk_wifi


def signal_color(percent):
    if percent >= 75:
        return COLORS["success"]
    if percent >= 50:
        return COLORS["primary_lime"]
    if percent >= 30:
        return COLORS["warning"]
    return COLORS["danger"]


class WifiPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(ui_direction())

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.header = PageHeader(
            tr('شبکه‌ی بی‌سیم'), tr('اتصال فعلی، شبکه‌های اطراف و مدیریت پروفایل‌ها'),
            icon="wifi", accent=COLORS["cyan"])
        refresh = self.header.add_action(ghost_button(tr('بروزرسانی'), icon="refresh", width=118))
        refresh.clicked.connect(lambda: (self.reload, self.scan, self.reload_profiles)[self.tabs.current()]())
        root.addWidget(self.header)

        self.tabs = SegmentedTabs([tr('وضعیت فعلی'), tr('شبکه‌های اطراف'), tr('پروفایل‌های ذخیره‌شده')],
                                   accent=COLORS["cyan"])
        self.tabs.changed.connect(self._on_tab)
        root.addWidget(self.tabs)

        host = QWidget()
        host.setStyleSheet("background: transparent;")
        self.stack_layout = QVBoxLayout(host)
        self.stack_layout.setContentsMargins(0, 0, 0, 0)
        self.stack_layout.setSpacing(0)
        root.addWidget(host, 1)

        self.panels = [self._build_status_panel(), self._build_scan_panel(), self._build_profiles_panel()]
        for panel in self.panels:
            self.stack_layout.addWidget(panel)
            panel.hide()
        self.panels[0].show()

        self.reload()

    def _on_tab(self, index):
        for i, panel in enumerate(self.panels):
            panel.setVisible(i == index)
        if index == 1:
            self.scan()
        elif index == 2:
            self.reload_profiles()

    # -------------------------------------------------- تب ۱: وضعیت فعلی
    def _build_status_panel(self):
        body, layout = kit.page_body()

        tiles = QHBoxLayout()
        tiles.setSpacing(9)
        self.tile_ssid = StatTile(tr('شبکه‌ی متصل'), "—", COLORS["cyan"], "wifi")
        self.tile_signal = StatTile(tr('قدرت سیگنال'), "—", COLORS["primary_lime"], "signal", suffix=tr('٪'))
        self.tile_band = StatTile(tr('باند'), "—", COLORS["purple"], "activity")
        self.tile_channel = StatTile(tr('کانال'), "—", COLORS["magenta"], "target")
        for tile in (self.tile_ssid, self.tile_signal, self.tile_band, self.tile_channel):
            tiles.addWidget(tile, 1)
        layout.addLayout(tiles)

        card = SectionCard(tr('جزئیات اتصال بی‌سیم'), "info", accent=COLORS["cyan"])
        self.status_pill = StatusPill(tr('در حال بررسی…'), COLORS["muted_text"])
        card.add_action(self.status_pill)
        self.status_grid = KeyValueGrid(columns=2)
        grid = self.status_grid.layout()
        grid.setColumnStretch(2, 0)
        for i in range(2):
            grid.setColumnStretch(i, 1)
        card.body.addWidget(self.status_grid)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        disconnect = danger_button(tr('قطع اتصال Wi-Fi'), icon="power", width=158)
        self.disconnect_button = disconnect
        disconnect.setEnabled(False)
        disconnect.clicked.connect(self._disconnect)
        actions.addStretch(1)
        actions.addWidget(disconnect)
        card.body.addLayout(actions)
        layout.addWidget(card)

        self.details = card
        self.notice = rlabel(tr('در حال بررسی کارت بی‌سیم…'), 13, COLORS["secondary_text"], wrap=True)
        self.notice.setMinimumHeight(52)
        layout.addWidget(self.notice)
        self.location = ghost_button(tr('تنظیمات مکان ویندوز'), width=190)
        self.location.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("ms-settings:privacy-location")))
        layout.addWidget(self.location)
        self.location.hide()
        card.hide()
        for i in range(tiles.count()):
            tiles.itemAt(i).widget().hide()
        self.tiles = tiles
        layout.addStretch(1)
        return kit.scroll_page(body)

    def reload(self):
        if getattr(self, "_checking", False):
            return
        self._checking = True
        self.disconnect_button.setEnabled(False)
        self.status_pill.set_state(tr('در حال بررسی…'), COLORS["muted_text"])
        run_task(self, nk_wifi.current_connection, on_done=self._on_current,
                 on_error=lambda _: self._on_current({"error":"unknown"}))

    def _on_current(self, info):
        self._checking = False
        ssid = info.get("ssid")
        self.interface = info.get("interface")
        error = info.get("error")
        message = {
            "location": tr('ویندوز دسترسی به مشخصات شبکه و اسکن را بسته است. برای دیدن نام شبکه و سیگنال، دسترسی مکان را فعال کنید و بروزرسانی را بزنید.'),
            "service": tr('سرویس WLAN AutoConfig اجرا نمی‌شود. وضعیت آن را در Services بررسی کنید.'),
            "missing": tr('رابط بی‌سیم فعالی پیدا نشد. فعال بودن کارت و نصب درایور را بررسی کنید.'),
            "unknown": tr('خواندن وضعیت وای‌فای ممکن نشد. دسترسی و وضعیت کارت را بررسی کنید.'),
        }.get(error, "" if ssid else tr('اتصال بی‌سیم گزارش نشد. شبکه‌های اطراف را بررسی کنید.'))
        self.notice.setText(message)
        self.notice.setVisible(bool(message))
        self.location.setVisible(error == "location")
        self.disconnect_button.setVisible(bool(ssid))
        self.disconnect_button.setEnabled(bool(ssid))
        for i in range(self.tiles.count()):
            self.tiles.itemAt(i).widget().setVisible(bool(ssid))
        signal = info.get("signal")
        self.tile_ssid.set_value(ssid)
        self.tile_ssid.value_label.setToolTip(ssid or "")
        self.tile_signal.set_value(signal, signal_color(signal) if signal is not None else None)
        self.tile_band.set_value(info.get("band"))
        self.tile_channel.set_value(info.get("channel"))
        self.status_pill.set_state(tr('متصل') if ssid else tr('اطلاعات کارت'),
                                   COLORS["success"] if ssid else COLORS["muted_text"])
        fields = [(tr('کارت شبکه'),"interface"),(tr('مدل'),"device"),(tr('وضعیت کارت'),"status"),
                  (tr('نشانی IPv4'),"address"),(tr('دسترسی IPv4'),"ipv4"),(tr('دسته شبکه'),"category"),
                  (tr('نام شبکه'),"ssid"),(tr('نقطه دسترسی'),"bssid"),(tr('استاندارد'),"radio"),
                  (tr('احراز هویت'),"auth"),(tr('دریافت (Mbps)'),"rx"),(tr('ارسال (Mbps)'),"tx")]
        pairs = [(label, _category_label(info[k]) if k=="category" else str(info[k]))
                 for label,k in fields if info.get(k)]
        self.status_grid.set_pairs(pairs)
        self.status_grid.layout().setColumnStretch(2, 0)
        for label in self.status_grid._rows.values():
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
            label.setToolTip(label.text())
        self.details.setVisible(bool(pairs))

    def _disconnect(self):
        if not confirm(self, tr('قطع اتصال بی‌سیم'), tr('اتصال Wi-Fi فعلی قطع شود؟'), danger=True,
                       confirm_text=tr('قطع کن')):
            return
        run_task(self, lambda interface=self.interface: nk_wifi.disconnect(interface), on_done=self._on_action_result,
                 on_error=lambda message: self._on_action_result((False, message)))

    # ---------------------------------------------- تب ۲: شبکه‌های اطراف
    def _build_scan_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(tr('شبکه‌های قابل مشاهده'), "radar", accent=COLORS["purple"],
                           subtitle=tr('کانال و باند هر شبکه — برای پیداکردن کانال شلوغ و تغییر آن روی مودم'))
        scan_button = card.add_action(primary_button(tr('اسکن مجدد'), COLORS["purple"],
                                                      icon="refresh", width=126))
        scan_button.clicked.connect(self.scan)
        self.scan_progress = ProgressStrip(COLORS["purple"])
        card.body.addWidget(self.scan_progress)

        self.scan_message = rlabel("", 12, COLORS["warning"], wrap=True)
        card.body.addWidget(self.scan_message)
        self.scan_table = DataTable([
            (tr('نام شبکه'), 0), (tr('سیگنال'), 104), (tr('کیفیت'), 104), (tr('امنیت'), 110),
            (tr('کانال'), 84), (tr('باند'), 96), ("BSSID", 168), (tr('ذخیره‌شده'), 104),
        ], accent=COLORS["purple"])
        self.scan_table.setMinimumHeight(320)
        card.body.addWidget(self.scan_table, 1)

        connect_button = primary_button(tr('اتصال به شبکه‌ی انتخاب‌شده'), COLORS["purple"],
                                         icon="bolt", width=222)
        connect_button.clicked.connect(self._connect_selected)
        card.body.addLayout(kit.button_row(connect_button))
        hint = rlabel(tr('اتصال فقط به شبکه‌هایی ممکن است که پروفایلشان قبلاً روی ویندوز ذخیره شده باشد؛ برای شبکه‌ی تازه یک‌بار از خود ویندوز وصل شوید تا رمز ذخیره شود.'),
                      10, COLORS["muted_text"], wrap=True)
        card.body.addWidget(hint)
        layout.addWidget(card, 1)
        return kit.scroll_page(body)

    def scan(self):
        self.scan_message.hide()
        self.scan_progress.start()
        run_task(self, nk_wifi.scan_networks, on_done=self._on_scan,
                 on_error=lambda _message: self._on_scan([]))

    def _on_scan(self, networks):
        self.scan_progress.stop()
        self.scan_message.setText(tr('شبکه‌ای گزارش نشد. روشن بودن وای‌فای و مجوز مکان در تب وضعیت فعلی را بررسی کنید.'))
        self.scan_message.setVisible(not networks)
        rows, payloads, colors = [], [], {}
        for index, network in enumerate(networks or []):
            rows.append([
                network["ssid"], tr('{}٪').format(network['signal']),
                nk_wifi.signal_quality(network["signal"]),
                network["auth"] or tr('نامشخص'), network["channel"] or "—",
                network["band"] or "—", network["bssid"] or "—",
                tr('بله') if network["saved"] else tr('خیر'),
            ])
            payloads.append(network)
            colors[(index, 1)] = signal_color(network["signal"])
            colors[(index, 2)] = signal_color(network["signal"])
            if network["auth"] == "Open":
                colors[(index, 3)] = COLORS["danger"]
        self.scan_table.set_rows(rows, payloads, colors)

    def _connect_selected(self):
        network = self.scan_table.selected_payload()
        if not network:
            toast(self, tr('اول یک شبکه را از جدول انتخاب کنید.'), "warn")
            return
        if not network["saved"]:
            toast(self, tr('پروفایل این شبکه ذخیره نشده — یک‌بار از خود ویندوز وصل شوید.'), "warn")
            return
        run_task(self, nk_wifi.connect, network["ssid"], on_done=self._on_action_result,
                 on_error=lambda message: self._on_action_result((False, message)))

    # ------------------------------------------ تب ۳: پروفایل‌های ذخیره‌شده
    def _build_profiles_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(
            tr('شبکه‌های ذخیره‌شده'), "key", accent=COLORS["magenta"],
            subtitle=tr('پروفایل‌ها و نوع اتصال بدون نمایش گذرواژه'))
        self.profile_search = SearchBox(tr('جست‌وجوی نام شبکه…'), COLORS["magenta"], width=230)
        self.profile_search.changed.connect(lambda text: self.profile_table.filter(text))
        card.actions.addWidget(self.profile_search)
        self.profile_progress = ProgressStrip(COLORS["magenta"])
        card.body.addWidget(self.profile_progress)

        self.profile_table = DataTable([
            (tr('نام شبکه'), 0), (tr('نوع احراز هویت'), 168), (tr('رمزنگاری'), 132), (tr('حالت اتصال'), 124),
        ], accent=COLORS["magenta"])
        self.profile_table.setMinimumHeight(320)
        card.body.addWidget(self.profile_table, 1)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        copy_button = ghost_button(tr('خروجی CSV'), icon="copy", width=130)
        delete_button = danger_button(tr('حذف پروفایل'), icon="trash", width=132)
        copy_button.clicked.connect(lambda:self.profile_table.export_csv("wifi.csv"))
        delete_button.clicked.connect(self._delete_profile)
        actions.addStretch(1)
        actions.addWidget(copy_button)
        actions.addWidget(delete_button)
        card.body.addLayout(actions)
        layout.addWidget(card, 1)
        return kit.scroll_page(body)

    def reload_profiles(self):
        self.profile_progress.start()
        run_task(self, nk_wifi.list_profiles, on_done=self._on_profiles,
                 on_error=lambda _message: self._on_profiles([]))

    def _on_profiles(self, profiles):
        self.profile_progress.stop()
        self._profiles = profiles or []
        self._render_profiles()

    def _render_profiles(self):
        rows, payloads = [], []
        for profile in getattr(self, "_profiles", []):
            rows.append([profile["name"], profile["auth"], profile["encryption"],
                         tr('خودکار') if profile["mode"] == "auto" else tr('دستی')])
            payloads.append(profile)
        self.profile_table.set_rows(rows, payloads)
        self.profile_table.filter(self.profile_search.text())

    def _delete_profile(self):
        profile = self.profile_table.selected_payload()
        if not profile:
            toast(self, tr('اول یک شبکه را انتخاب کنید.'), "warn")
            return
        if not confirm(self, tr('حذف پروفایل Wi-Fi'),
                       tr('پروفایل «{}» حذف شود؟ رمز ذخیره‌شده هم پاک می‌شود.').format(profile['name']),
                       danger=True, confirm_text=tr('حذف')):
            return
        run_task(self, nk_wifi.delete_profile, profile["name"], on_done=self._on_profile_deleted,
                 on_error=lambda message: self._on_profile_deleted((False, message)))

    def _on_profile_deleted(self, result):
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        toast(self, message, "ok" if ok else "error")
        self.reload_profiles()

    def _on_action_result(self, result):
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        toast(self, message, "ok" if ok else "error")
        self.reload()


def _category_label(value):
    return {"Private": tr('خصوصی'), "Public": tr('عمومی'), "DomainAuthenticated": tr('دامنه')}.get(
        str(value), str(value) or "—")
