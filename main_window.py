#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""کلاس MainWindow: سایدبار+صفحات را با هم ترکیب و مدیریت می‌کند."""

from i18n import tr, ui_direction

import os

from PyQt6.QtWidgets import (
    QApplication, QHBoxLayout, QMainWindow, QMenu, QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget
)

from PyQt6.QtCore import (
    QRect, Qt
)

from PyQt6.QtGui import (
    QAction, QIcon, QKeySequence, QShortcut
)

import dns_backend as backend
import nav_registry as nav

from theme import COLORS
from signals import GLOBAL_SIGNALS, HotkeyBridge
from workers import DNSApplyWorker, DNSDisconnectWorker
from services import DNS_SERVICE, CONNECTION_MONITOR
from dashboard_page import DashboardPage
from page_lab import ResolverLab
from page_dns_catalog import DNSCatalogPage
from page_custom_dns import CustomDNSPage
from page_gameping import GamePingPage
from page_auto import AutoModePage
from page_settings import SettingsPage
from page_support import AboutPage, HelpPage
from page_tools import NetworkToolsPage
from page_stats import ConnectionStatsPage
from page_netadapters import NetworkAdaptersPage
from page_wifi import WifiPage
from page_routing import RoutingPage
from page_ports import PortsPage
from page_security import SecurityPage
from page_diagnostics import DiagnosticsPage
from page_optimizer import OptimizerPage
from page_devtools import DevToolsPage
from page_terminal import TerminalPage
from page_toolbox import ToolboxPage
from command_palette import CommandPalette
from shell import ConnectingOverlay, CustomTitleBar, Sidebar, TopBar
from app_state import _APP_REF



class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Routivyx — Network Studio")
        _ico = backend.resource_path("icon.ico")
        if os.path.exists(_ico):
            self.setWindowIcon(QIcon(_ico))
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        # Size to fit the actual screen instead of a hardcoded 1366x892.
        # The old fixed minimum (1200x824) was taller than the usable desktop
        # area on very common 1366x768 laptop screens, so the window could
        # never fully fit / would get clipped by the taskbar.
        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else None
        if avail:
            margin_w, margin_h = 40, 60
            target_w = min(1366, avail.width() - margin_w)
            target_h = min(944, avail.height() - margin_h)
            min_w = min(1000, target_w)
            min_h = min(640, target_h)
        else:
            target_w, target_h = 1366, 892
            min_w, min_h = 1000, 640

        self.resize(target_w, target_h)
        self.setMinimumSize(min_w, min_h)

        if avail:
            x = avail.x() + (avail.width() - target_w) // 2
            y = avail.y() + (avail.height() - target_h) // 2
            self.move(max(avail.x(), x), max(avail.y(), y))

        central = QWidget()
        central.setObjectName("centralBg")
        central.setStyleSheet(f"""
            #centralBg {{
                background-color: {COLORS['background']};
                border: 1px solid {COLORS['border_hover']};
                border-radius: 14px;
            }}
        """)
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)

        self.title_bar = CustomTitleBar(self)
        root.addWidget(self.title_bar)

        body = QWidget()
        body_lay = QHBoxLayout(body)
        body_lay.setContentsMargins(0, 0, 0, 0)
        body_lay.setSpacing(0)
        body.setLayoutDirection(ui_direction())

        self.sidebar = Sidebar()
        body_lay.addWidget(self.sidebar)

        content_wrap = QWidget()
        content_lay = QVBoxLayout(content_wrap)
        content_lay.setContentsMargins(12, 8, 12, 8)
        content_lay.setSpacing(8)

        self.top_bar = TopBar()
        content_lay.addWidget(self.top_bar)

        self.stack = QStackedWidget()
        # ساخت تنبل (Lazy): هر صفحه فقط وقتی کاربر واقعاً به آن سر می‌زند ساخته
        # می‌شود، نه همه‌ی ۸ صفحه از همون لحظه‌ی استارتاپ (که باعث ده‌ها ترد پینگ
        # هم‌زمان و لگ اولیه‌ی محسوس می‌شد). فقط Dashboard از ابتدا ساخته می‌شود.
        self.page_classes = {
            "dashboard": DashboardPage,
            "lab": ResolverLab,
            "dns_list": DNSCatalogPage,
            "custom_dns": CustomDNSPage,
            "game_ping": GamePingPage,
            "auto_mode": AutoModePage,
            "net_tools": NetworkToolsPage,
            "connection_stats": ConnectionStatsPage,
            "settings": SettingsPage,
            "about": AboutPage, "help": HelpPage,
            # ابزارهای «دستیار شبکه» — همه‌شان تنبل ساخته می‌شوند
            "net_adapters": NetworkAdaptersPage,
            "wifi": WifiPage,
            "routing": RoutingPage,
            "ports": PortsPage,
            "security": SecurityPage,
            "diagnostics": DiagnosticsPage,
            "optimizer": OptimizerPage,
            "devtools": DevToolsPage,
            "terminal": TerminalPage,
            "toolbox": ToolboxPage,
        }
        # ترتیب نمایش (برای ناوبری با کیبورد) — از همان فهرست مرکزی می‌آید.
        self.page_order = [page["id"] for page in nav.PAGES if page["id"] in self.page_classes]
        self.pages = {}
        self.views = {}
        self.history = []
        self.current_key = "dashboard"
        for keys,action in (("F1", lambda:self._navigate("help")), ("Ctrl+,",lambda:self._navigate("settings")),
                            ("Ctrl+Home",lambda:self._navigate("dashboard")),
                            ("Ctrl+Tab",lambda:self.step(1)),
                            ("Ctrl+Shift+Tab",lambda:self.step(-1)),
                            ("Alt+Left",self.back),
                            ("Ctrl+B",lambda:self.sidebar.setVisible(self.sidebar.isHidden()))):
            shortcut=QShortcut(QKeySequence(keys),self)
            shortcut.activated.connect(action)
        dashboard_page = self._get_or_create_page("dashboard")

        content_lay.addWidget(self.stack, 1)
        body_lay.addWidget(content_wrap)

        root.addWidget(body, 1)

        dashboard_page.navigate_requested.connect(self._navigate)

        self.sidebar.nav_changed.connect(self._navigate)

        # پالت دستور (Ctrl+K) — جست‌وجوی سراسری صفحه‌ها و دستورها
        self.palette = CommandPalette(self)
        self.palette.activated.connect(self._navigate)
        self.top_bar.search_clicked.connect(self.palette.open_palette)
        palette_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        palette_shortcut.activated.connect(self.palette.open_palette)
        search_shortcut = QShortcut(QKeySequence("Ctrl+Shift+P"), self)
        search_shortcut.activated.connect(self.palette.open_palette)

        # سایه‌ی بیرونی پنجره عمداً حذف شد: یک QGraphicsDropShadowEffect روی
        # کل ویجت مرکزی یعنی Qt در هر رسم، تمام پنجره را در یک pixmap آفلاین
        # می‌کشد و نرم‌افزاری بلور می‌کند. اندازه‌گیری‌شده روی همین پنجره:
        # ۷۱.۶ms در هر فریم با سایه در برابر ۳۷.۷ms بدون آن — یعنی اسکرول‌کردن
        # سایدبار و داشبورد محسوس لگ می‌زد.

        self._tray = None
        self._setup_tray()
        self._hotkey_bridge = HotkeyBridge()
        self._hotkey_bridge.trigger.connect(self._apply_dns_key)
        self._setup_hotkeys()
        GLOBAL_SIGNALS.shortcuts_changed.connect(self._setup_hotkeys)
        from services import AUTO_ENGINE
        if AUTO_ENGINE.enabled and not AUTO_ENGINE.timer.isActive():
            AUTO_ENGINE._start()

        # پوشش انیمیشنی «در حال اتصال» — روی کل پنجره، برای هر اعمال واقعی DNS
        self.connect_overlay = ConnectingOverlay(central)
        GLOBAL_SIGNALS.connecting_started.connect(self.connect_overlay.show_for)
        GLOBAL_SIGNALS.connecting_finished.connect(self.connect_overlay.finish)

        # پایشگرِ واقعیِ وضعیت DNS سیستم (هر ۲۰ ثانیه) — تشخیص تغییر/حذفِ DNS
        # فعال از هر مسیری و هماهنگ‌سازیِ کل UI. یک نمونه در کل برنامه.
        CONNECTION_MONITOR.start(20000)

    def _get_or_create_page(self, item_id):
        if item_id not in self.pages:
            page = self.page_classes[item_id]()
            # صفحه‌هایی مثل جعبه‌ابزار خودشان درخواست ناوبری می‌دهند.
            signal = getattr(page, "navigate_requested", None)
            if signal is not None and item_id != "dashboard":
                signal.connect(self._navigate)
            self.pages[item_id] = page
            if item_id in ("terminal","custom_dns","auto_mode","dns_list","game_ping"):
                from ui_utils import make_scroll_area
                page = make_scroll_area(page,vertical_only=False)
            self.stack.addWidget(page)
            self.views[item_id] = page
        return self.pages[item_id]

    def back(self):
        if self.history:
            self._navigate(self.history.pop(),remember=False)

    def step(self,direction):
        index = self.page_order.index(self.current_key)
        self._navigate(self.page_order[(index+direction)%len(self.page_order)])

    def _navigate(self, item_id, remember=True):
        """رفتن به یک صفحه.

        شناسه می‌تواند شکل «terminal:<command_id>» هم داشته باشد — یعنی برو به
        صفحه‌ی ترمینال و همان دستور را از کتابخانه باز کن (از جعبه‌ابزار و پالت).
        """
        target, _, argument = item_id.partition(":")
        if target not in self.page_classes:
            return
        page = self._get_or_create_page(target)
        if remember and target != self.current_key:
            self.history = self.history[-49:] + [self.current_key]
        self.current_key = target
        self.stack.setCurrentWidget(self.views[target])
        if target in self.sidebar.items:
            self.sidebar.scroll.ensureWidgetVisible(self.sidebar.items[target],0,12)
        # «تنظیمات» دکمه‌ی خودش را در فوتر دارد و در فهرست سایدبار نیست؛ در آن
        # حالت هم باید هایلایتِ آیتم قبلی برداشته شود.
        for key, item in self.sidebar.items.items():
            item.set_active(key == target)
        if argument and hasattr(page, "open_command"):
            page.open_command(argument)

    # ---- سیستم واقعی Tray (به‌جای بسته‌شدن، برنامه پنهان می‌شود) ----
    def _setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon_path = backend.resource_path("icon.ico")
        icon = QIcon(icon_path) if os.path.exists(icon_path) else self.windowIcon()
        self._tray = QSystemTrayIcon(icon, self)
        self._tray.setToolTip("Routivyx — Network Studio")

        menu = QMenu()
        show_action = QAction(tr('نمایش برنامه'), self)
        show_action.triggered.connect(self._restore_from_tray)
        menu.addAction(show_action)

        disconnect_action = QAction(tr('قطع اتصال DNS'), self)
        disconnect_action.triggered.connect(self._tray_disconnect)
        menu.addAction(disconnect_action)

        menu.addSeparator()
        quit_action = QAction(tr('خروج کامل'), self)
        quit_action.triggered.connect(self._quit_app)
        menu.addAction(quit_action)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_tray_activated)
        QApplication.instance().routivyx_tray = self._tray
        self._tray.show()

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.DoubleClick, QSystemTrayIcon.ActivationReason.Trigger):
            self._restore_from_tray()

    def _restore_from_tray(self):
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _tray_disconnect(self):
        self._tray_disc_worker = DNSDisconnectWorker()
        self._tray_disc_worker.finished_disconnect.connect(
            self._tray_reset_finished)
        self._tray_disc_worker.start()

    def _tray_reset_finished(self,ok):
        if ok:
            DNS_SERVICE.disconnect()
            GLOBAL_SIGNALS.connection_state_changed.emit(None)
        elif self._tray:
            backend.notify("Routivyx",tr('بازگشت به DHCP ناموفق بود.'))

    def _quit_app(self):
        backend.clear_hotkeys()
        if self._tray:
            self._tray.hide()
        QApplication.quit()

    def closeEvent(self, event):
        settings = backend.load_settings()
        if settings.get("system_tray", True) and self._tray and self._tray.isVisible():
            event.ignore()
            self.hide()
            if settings.get("notifications", True):
                self._tray.showMessage("Routivyx", tr('برنامه در پس‌زمینه (Tray) در حال اجراست.'),
                                        self._tray.icon(), 2500)
        else:
            self._quit_app()
            event.accept()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "connect_overlay") and self.connect_overlay.isVisible():
            self.connect_overlay.setGeometry(self.connect_overlay.parent().rect())

    def rebuild_after_theme_change(self):
        """
        برای اعمال زنده‌ی تم (بدون بستن/بازکردن کل برنامه): چون رنگ‌ها مستقیم
        داخل استایل‌شیت هر ویجت در لحظه‌ی ساخت نوشته می‌شوند، تنها راه واقعی
        برای بازرنگ‌آمیزی کامل، ساخت دوباره‌ی پنجره‌ی اصلی با مقادیر تازه‌ی
        COLORS است. این کار پنجره‌ی قدیمی را (بدون افکت جانبی روی Tray/هات‌کی)
        با پنجره‌ای تازه و هم‌اندازه جایگزین می‌کند — کاربر هیچ‌وقت مجبور به
        بستن کامل برنامه و اجرای دوباره‌اش نمی‌شود.
        """
        geo = QRect(self.geometry())
        was_fake_max = getattr(self, "_is_fake_maximized", False)
        restore_geo = QRect(getattr(self, "_restore_geometry", geo))

        try:
            backend.clear_hotkeys()
        except Exception:
            pass
        if self._tray:
            self._tray.hide()

        new_win = MainWindow()
        _APP_REF["window"] = new_win
        if was_fake_max:
            new_win._restore_geometry = restore_geo
            new_win._is_fake_maximized = True
            screen = new_win.screen() or QApplication.primaryScreen()
            new_win.setGeometry(screen.availableGeometry())
        else:
            new_win.setGeometry(geo)
        new_win._navigate("settings")
        new_win.show()

        self.hide()
        self.deleteLater()

    # ---- شورتکات‌های سراسری واقعی (Shift+Alt+1/2/3) ----
    def _setup_hotkeys(self):
        settings = backend.load_settings()
        if not settings.get('hotkeys', True):
            backend.clear_hotkeys()
            return
        mapping = {}
        combos = {"shortcut_1": "shift+alt+1", "shortcut_2": "shift+alt+2", "shortcut_3": "shift+alt+3"}
        for setting_key, combo in combos.items():
            dns_key = settings.get(setting_key)
            if dns_key and dns_key in backend.DNS_CATALOG:
                mapping[combo] = (lambda k=dns_key: self._hotkey_bridge.trigger.emit(k))
        if mapping:
            backend.bind_hotkeys(mapping)

    def _apply_dns_key(self, dns_key):
        """این تابع توسط سیگنال Qt (نه مستقیم توسط ترد keyboard) صدا زده می‌شود."""
        info = dict(backend.DNS_CATALOG.get(dns_key, {}))
        if not info:
            return
        self._hotkey_apply_worker = DNSApplyWorker(info)

        def _done(ok, err, d):
            if ok:
                DNS_SERVICE.set_connected(d["name"])
                GLOBAL_SIGNALS.dns_connected.emit(d)
                if self._tray:
                    self._tray.showMessage("Routivyx", tr('DNS «{}» با شورتکات وصل شد.').format(d['name']),
                                            self._tray.icon(), 2000)
        self._hotkey_apply_worker.finished_apply.connect(_done)
        self._hotkey_apply_worker.start()
