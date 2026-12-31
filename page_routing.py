#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صفحه‌ی مسیریابی: جدول مسیرها و جدول ARP (همسایه‌های لایه‌ی ۲)."""

from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from PyQt6.QtCore import Qt

from theme import COLORS
from ui_utils import right_hug
import ui_kit as kit
from ui_kit import (
    DataTable, PageHeader, ProgressStrip, SearchBox, SectionCard, SegmentedTabs,
    StatTile, confirm, form_row, ghost_button, input_field, primary_button,
    danger_button, toast,
)
from tasks import run_task

from netkit import routing as nk_routing


class RoutingPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.header = PageHeader(
            "مسیریابی و ARP", "ترافیک شبکه از کدام مسیر می‌رود و چه دستگاه‌هایی همسایه‌ی شما هستند",
            icon="route", accent=COLORS["purple"])
        refresh = self.header.add_action(ghost_button("بروزرسانی", icon="refresh", width=118))
        refresh.clicked.connect(self.reload)
        root.addWidget(self.header)

        self.tabs = SegmentedTabs(["جدول مسیریابی", "جدول ARP"], accent=COLORS["purple"])
        self.tabs.changed.connect(self._on_tab)
        root.addWidget(self.tabs)

        host = QWidget()
        host.setStyleSheet("background: transparent;")
        self.stack_layout = QVBoxLayout(host)
        self.stack_layout.setContentsMargins(0, 0, 0, 0)
        self.stack_layout.setSpacing(0)
        root.addWidget(host, 1)

        self.panels = [self._build_routes_panel(), self._build_arp_panel()]
        for panel in self.panels:
            self.stack_layout.addWidget(panel)
            panel.hide()
        self.panels[0].show()

        self.reload()

    def _on_tab(self, index):
        for i, panel in enumerate(self.panels):
            panel.setVisible(i == index)
        if index == 1:
            self.reload_arp()
        else:
            self.reload()

    # ------------------------------------------------ تب ۱: جدول مسیریابی
    def _build_routes_panel(self):
        body, layout = kit.page_body()

        tiles = QHBoxLayout()
        tiles.setSpacing(9)
        self.tile_routes = StatTile("کل مسیرها", "—", COLORS["purple"], "route")
        self.tile_default = StatTile("Gateway پیش‌فرض", "—", COLORS["primary_lime"], "target")
        self.tile_metric = StatTile("Metric مسیر پیش‌فرض", "—", COLORS["cyan"], "activity")
        for tile in (self.tile_routes, self.tile_default, self.tile_metric):
            tiles.addWidget(tile, 1)
        layout.addLayout(tiles)

        card = SectionCard(
            "مسیرهای فعال", "route", accent=COLORS["purple"],
            subtitle="هر بسته بر اساس دقیق‌ترین مسیرِ منطبق فرستاده می‌شود — مسیر ۰.۰.۰.۰/۰ یعنی «بقیه‌ی اینترنت»")
        self.route_search = SearchBox("جست‌وجوی مقصد یا gateway…", COLORS["purple"], width=250)
        self.route_search.changed.connect(lambda text: self.route_table.filter(text))
        card.actions.addWidget(self.route_search)

        self.route_progress = ProgressStrip(COLORS["purple"])
        card.body.addWidget(self.route_progress)

        self.route_table = DataTable([
            ("مقصد", 168), ("ماسک", 150), ("Gateway", 150), ("Metric", 92),
            ("کارت شبکه", 0), ("منبع", 120), ("ماندگار", 100),
        ], accent=COLORS["purple"])
        self.route_table.setMinimumHeight(280)
        card.body.addWidget(self.route_table, 1)

        delete_button = danger_button("حذف مسیر انتخاب‌شده", icon="trash", width=178)
        delete_button.clicked.connect(self._delete_route)
        card.body.addLayout(kit.button_row(delete_button))
        layout.addWidget(card, 1)

        add_card = SectionCard(
            "افزودن مسیر ثابت", "plus", accent=COLORS["primary_lime"],
            subtitle="مثال کاربردی: فرستادن ترافیک یک زیرشبکه از VPN، بدون اینکه کل اینترنت از VPN رد شود")
        self.field_dest = input_field("10.0.0.0", COLORS["primary_lime"], ltr=True)
        self.field_mask = input_field("255.0.0.0", COLORS["primary_lime"], ltr=True)
        self.field_gateway = input_field("192.168.1.1", COLORS["primary_lime"], ltr=True)
        self.field_metric = input_field("1", COLORS["primary_lime"], ltr=True)
        add_card.body.addWidget(form_row("شبکه‌ی مقصد", self.field_dest))
        add_card.body.addWidget(form_row("ماسک", self.field_mask))
        add_card.body.addWidget(form_row("Gateway", self.field_gateway))
        add_card.body.addWidget(form_row("Metric", self.field_metric,
                                          hint="عدد کمتر یعنی اولویت بالاتر"))
        self.persistent = kit.checkbox("مسیر پس از ری‌استارت هم باقی بماند", True, COLORS["primary_lime"])
        add_card.body.addLayout(right_hug(self.persistent))
        add_button = primary_button("افزودن مسیر", COLORS["primary_lime"], icon="plus", width=140)
        add_button.clicked.connect(self._add_route)
        add_card.body.addLayout(kit.button_row(add_button))
        layout.addWidget(add_card)
        return kit.scroll_page(body)

    def reload(self):
        self.route_progress.start()
        run_task(self, nk_routing.list_routes, on_done=self._on_routes,
                 on_error=lambda _message: self._on_routes([]))

    def _on_routes(self, routes):
        self.route_progress.stop()
        rows, payloads, colors = [], [], {}
        default_route = None
        for index, route in enumerate(routes or []):
            is_default = route["prefix"] in ("0.0.0.0/0", "::/0")
            if is_default and default_route is None:
                default_route = route
            rows.append([
                route["destination"] or route["prefix"], route["mask"] or "—",
                route["gateway"] or "مستقیم", route["metric"], route["interface"] or "—",
                route["protocol"] or "—", "بله" if route["persistent"] else "خیر",
            ])
            payloads.append(route)
            if is_default:
                colors[index] = COLORS["primary_lime"]
        self.route_table.set_rows(rows, payloads, colors)
        self.route_table.filter(self.route_search.text())

        self.tile_routes.set_value(len(routes or []))
        self.tile_default.set_value(default_route["gateway"] if default_route else "—")
        self.tile_metric.set_value(default_route["metric"] if default_route else "—")

    def _add_route(self):
        run_task(self, nk_routing.add_route,
                 self.field_dest.text().strip(), self.field_mask.text().strip(),
                 self.field_gateway.text().strip(), self.field_metric.text().strip() or 1,
                 self.persistent.isChecked(),
                 on_done=self._on_route_result,
                 on_error=lambda message: self._on_route_result((False, message)))

    def _delete_route(self):
        route = self.route_table.selected_payload()
        if not route:
            toast(self, "اول یک مسیر را انتخاب کنید.", "warn")
            return
        if route["prefix"] in ("0.0.0.0/0", "::/0"):
            if not confirm(self, "حذف مسیر پیش‌فرض",
                           "این مسیرِ پیش‌فرضِ اینترنت است. با حذف آن، اتصال اینترنت این دستگاه "
                           "قطع می‌شود تا وقتی مسیر تازه‌ای اضافه یا کارت شبکه ری‌استارت شود. مطمئنید؟",
                           danger=True, confirm_text="بله، حذف کن"):
                return
        elif not confirm(self, "حذف مسیر", f"مسیر {route['prefix']} حذف شود؟",
                         danger=True, confirm_text="حذف"):
            return
        run_task(self, nk_routing.delete_route, route["destination"], route["mask"] or None,
                 on_done=self._on_route_result,
                 on_error=lambda message: self._on_route_result((False, message)))

    def _on_route_result(self, result):
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        toast(self, message, "ok" if ok else "error")
        self.reload()

    # ---------------------------------------------------- تب ۲: جدول ARP
    def _build_arp_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(
            "جدول ARP", "link", accent=COLORS["cyan"],
            subtitle="نگاشت IP به MAC برای دستگاه‌های شبکه‌ی محلی — کهنه‌شدن این جدول باعث قطعی‌های عجیب می‌شود")
        self.arp_search = SearchBox("جست‌وجوی IP، MAC یا سازنده…", COLORS["cyan"], width=250)
        self.arp_search.changed.connect(lambda text: self.arp_table.filter(text))
        card.actions.addWidget(self.arp_search)
        reload_button = card.add_action(ghost_button("بروزرسانی", icon="refresh", width=112))
        reload_button.clicked.connect(self.reload_arp)

        self.arp_progress = ProgressStrip(COLORS["cyan"])
        card.body.addWidget(self.arp_progress)

        self.arp_table = DataTable([
            ("آدرس IP", 158), ("MAC", 175), ("سازنده", 175), ("کارت شبکه", 0), ("وضعیت", 130),
        ], accent=COLORS["cyan"])
        self.arp_table.setMinimumHeight(330)
        card.body.addWidget(self.arp_table, 1)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        delete_button = ghost_button("حذف ورودی انتخاب‌شده", icon="trash", width=184)
        flush_button = danger_button("پاک‌کردن کل جدول ARP", icon="trash", width=196)
        delete_button.clicked.connect(self._delete_arp)
        flush_button.clicked.connect(self._flush_arp)
        actions.addStretch(1)
        actions.addWidget(delete_button)
        actions.addWidget(flush_button)
        card.body.addLayout(actions)
        layout.addWidget(card, 1)
        return kit.scroll_page(body)

    def reload_arp(self):
        self.arp_progress.start()
        run_task(self, nk_routing.list_arp, on_done=self._on_arp,
                 on_error=lambda _message: self._on_arp([]))

    def _on_arp(self, entries):
        self.arp_progress.stop()
        rows = [[e["ip"], e["mac"] or "—", e["vendor"] or "—", e["interface"] or "—",
                 _arp_state(e["state"])] for e in entries or []]
        self.arp_table.set_rows(rows, list(entries or []))
        self.arp_table.filter(self.arp_search.text())

    def _delete_arp(self):
        entry = self.arp_table.selected_payload()
        if not entry:
            toast(self, "اول یک ورودی را انتخاب کنید.", "warn")
            return
        run_task(self, nk_routing.delete_arp, entry["ip"], on_done=self._on_arp_result,
                 on_error=lambda message: self._on_arp_result((False, message)))

    def _flush_arp(self):
        if not confirm(self, "پاک‌کردن جدول ARP",
                       "کل جدول ARP پاک شود؟ ویندوز بلافاصله دوباره آن را می‌سازد؛ "
                       "این کار برای رفع تداخل IP در شبکه‌ی محلی مفید است.",
                       confirm_text="پاک کن"):
            return
        run_task(self, nk_routing.flush_arp, on_done=self._on_arp_result,
                 on_error=lambda message: self._on_arp_result((False, message)))

    def _on_arp_result(self, result):
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        toast(self, message, "ok" if ok else "error")
        self.reload_arp()


def _arp_state(state):
    return {
        "Reachable": "در دسترس", "Stale": "کهنه", "Permanent": "دائمی",
        "Incomplete": "ناقص", "Delay": "تاخیر", "Probe": "در حال بررسی",
        "Unreachable": "خارج از دسترس", "dynamic": "پویا", "static": "ثابت",
    }.get(str(state), str(state) or "—")
