#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""پوسته‌ی اصلی پنجره: Sidebar، TopBar، CustomTitleBar، دیالوگ‌های Admin/Connecting."""

from i18n import tr, ui_direction, leading_edge, TEXT_ALIGN

from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QMenu,
    QPushButton, QSizePolicy, QVBoxLayout, QWidget
)

from PyQt6.QtCore import (
    QEasingCurve, QPoint, QTimer, QVariantAnimation, Qt, pyqtSignal
)

import os

from PyQt6.QtGui import (
    QColor, QCursor, QFont, QPainter, QPen, QPixmap
)

import dns_backend as backend

from theme import COLORS
from ui_utils import add_shadow, make_scroll_area, pick_font, qc, rlabel
import nav_registry as nav
from widgets_basic import AvatarBadge, Icon, LogoWidget, NeuralOrbWidget
from signals import GLOBAL_SIGNALS
from workers import PingWorker
from buttons import IconButton, PillButton



class SidebarNavItem(QFrame):
    clicked_signal = pyqtSignal(str)

    def __init__(self, item_id, label, icon_name, parent=None):
        super().__init__(parent)
        self.item_id = item_id
        self.active = False
        self.setFixedHeight(36)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 0, 10, 0)
        lay.setSpacing(10)

        # نوار عمودی باریک نشانگر صفحه‌ی فعال (در RTL لبه‌ی راست)
        self._indicator = QFrame()
        self._indicator.setFixedSize(3, 18)
        self._indicator.setStyleSheet("background: transparent; border-radius: 2px; border: none;")
        lay.addWidget(self._indicator, 0, Qt.AlignmentFlag.AlignVCenter)

        self.icon = Icon(icon_name, 16, COLORS["secondary_text"])
        self.text_lbl = QLabel(label)
        self.text_lbl.setStyleSheet("font-size: 12.5px; font-weight: 500; background: transparent; border: none;")
        lay.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(self.text_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addStretch()
        self._apply()

    def _apply(self):
        if self.active:
            self.setStyleSheet(f"""
                SidebarNavItem {{
                    background-color: {COLORS['accent_soft']};
                    border: 1px solid {COLORS['accent_border']};
                    border-radius: 10px;
                }}
            """)
            self._indicator.setStyleSheet(
                f"background-color: {COLORS['primary_lime']}; border-radius: 2px; border: none;")
            self.text_lbl.setStyleSheet(
                f"color: {COLORS['primary_lime']}; font-size: 12.5px; font-weight: 700; background: transparent; border: none;")
            self.icon.set_color(COLORS["primary_lime"])
        else:
            self.setStyleSheet(f"""
                SidebarNavItem {{ background-color: transparent; border: 1px solid transparent; border-radius: 10px; }}
                SidebarNavItem:hover {{ background-color: {COLORS['hover_subtle']}; }}
            """)
            self._indicator.setStyleSheet("background: transparent; border-radius: 2px; border: none;")
            self.text_lbl.setStyleSheet(
                f"color: {COLORS['secondary_text']}; font-size: 12.5px; font-weight: 500; background: transparent; border: none;")
            self.icon.set_color(COLORS["secondary_text"])

    def set_active(self, active):
        self.active = active
        self._apply()

    def mousePressEvent(self, event):
        self.clicked_signal.emit(self.item_id)

def _nav_section_header(text):
    """تیتر بخش در سایدبار با ارتفاع کافی تا متن فارسی هرگز بریده نشود."""
    host = QWidget()
    host.setLayoutDirection(ui_direction())
    host.setFixedHeight(30)
    host.setStyleSheet("background: transparent;")
    lay = QHBoxLayout(host)
    lay.setContentsMargins(8, 10, 8, 2)
    lay.setSpacing(8)

    label = QLabel(text)
    label.setLayoutDirection(ui_direction())
    label.setStyleSheet(
        f"color: {COLORS['muted_text']}; font-size: 10.5px; font-weight: 700; "
        f"background: transparent; border: none;")
    lay.addWidget(label, 0, Qt.AlignmentFlag.AlignVCenter)

    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet(f"background: {COLORS['border']}; border: none;")
    lay.addWidget(line, 1, Qt.AlignmentFlag.AlignVCenter)
    return host


class Sidebar(QFrame):
    nav_changed = pyqtSignal(str)

    SKIP_IDS = {"settings"}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(226)
        self.setObjectName("sidebar")
        self.setStyleSheet(f"""
            #sidebar {{
                background-color: {COLORS['sidebar_background']};
                border-left: 1px solid {COLORS['border']};
            }}
        """)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 14, 10, 12)
        outer.setSpacing(8)

        # ---- برند بالای سایدبار ----
        brand_card = QFrame()
        brand_card.setObjectName("brandCard")
        brand_card.setStyleSheet(f"""
            QFrame#brandCard {{
                background-color: {COLORS['hover_subtle']};
                border: 1px solid {COLORS['border']};
                border-radius: 13px;
            }}
        """)
        brand_lay = QHBoxLayout(brand_card)
        brand_lay.setContentsMargins(12, 10, 12, 10)
        brand_lay.setSpacing(10)
        _png_path = backend.resource_path(os.path.join("assets", "icon_256.png"))
        if os.path.exists(_png_path):
            _logo_lbl = QLabel()
            _logo_lbl.setFixedSize(36, 36)
            _logo_lbl.setStyleSheet("background: transparent; border: none;")
            _logo_lbl.setPixmap(
                QPixmap(_png_path).scaled(
                    36, 36, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation))
            brand_lay.addWidget(_logo_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        else:
            brand_lay.addWidget(LogoWidget(34), 0, Qt.AlignmentFlag.AlignVCenter)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        t = QLabel("Routivyx")
        t.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        t.setAlignment(leading_edge() | Qt.AlignmentFlag.AlignVCenter)
        t.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 16.5px; font-weight: 800; background: transparent;")
        s_row = QHBoxLayout()
        s_row.setSpacing(6)
        s = QLabel(tr('روتیویکس'))
        s.setStyleSheet(f"color: {COLORS['secondary_text']}; font-size: 10.5px; font-weight: 600; background: transparent;")
        ver = QLabel(f"v{backend.CURRENT_VERSION}")
        ver.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        ver.setStyleSheet(
            f"color: {COLORS['primary_lime']}; font-size: 9.5px; font-weight: 700; "
            f"background-color: {COLORS['accent_soft']}; border-radius: 5px; padding: 1px 6px;")
        s_row.addWidget(s)
        s_row.addStretch()
        s_row.addWidget(ver)
        title_col.addWidget(t)
        title_col.addLayout(s_row)
        brand_lay.addLayout(title_col, 1)
        outer.addWidget(brand_card)

        # ---- ناوبری گروه‌بندی‌شده و اسکرول‌شونده ----
        nav_host = QWidget()
        nav_host.setStyleSheet("background: transparent;")
        nav_lay = QVBoxLayout(nav_host)
        nav_lay.setContentsMargins(6, 0, 2, 4)
        nav_lay.setSpacing(2)

        self.items = {}
        for group_id, group_label, _group_icon in nav.GROUPS:
            pages = [p for p in nav.pages_in_group(group_id) if p["id"] not in self.SKIP_IDS]
            if not pages:
                continue
            nav_lay.addWidget(_nav_section_header(group_label))
            for page in pages:
                item = SidebarNavItem(page["id"], page["title"], page["icon"])
                item.clicked_signal.connect(self._on_click)
                self.items[page["id"]] = item
                nav_lay.addWidget(item)
                item.setToolTip(page["desc"])
        nav_lay.addStretch(1)
        self.scroll = make_scroll_area(nav_host)
        outer.addWidget(self.scroll, 1)
        self.items["dashboard"].set_active(True)

        # ---- خط جداکننده و فوتر ----
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background: {COLORS['border']}; border: none;")
        outer.addWidget(sep)
        self._build_footer(outer)

    def _build_footer(self, outer):
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(8)

        # دکمه‌ی تنظیمات: مرتب، هماهنگ با هر دو تم
        settings_btn = QFrame()
        settings_btn.setObjectName("settingsbtn")
        settings_btn.setFixedHeight(36)
        settings_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        settings_btn.setStyleSheet(f"""
            QFrame#settingsbtn {{
                background-color: {COLORS['accent_soft']};
                border: 1px solid {COLORS['accent_border']};
                border-radius: 10px;
            }}
            QFrame#settingsbtn:hover {{
                background-color: {qc(COLORS['primary_lime'], 38).name(QColor.NameFormat.HexArgb)};
            }}
        """)
        sb_lay = QHBoxLayout(settings_btn)
        sb_lay.setContentsMargins(12, 0, 12, 0)
        sb_lay.setSpacing(8)
        sb_lay.addWidget(Icon("gear", 15, COLORS["primary_lime"]), 0, Qt.AlignmentFlag.AlignVCenter)
        s_lbl = QLabel(tr("تنظیمات"))
        s_lbl.setStyleSheet(f"color: {COLORS['primary_lime']}; font-size: 12px; font-weight: 700; background: transparent; border: none;")
        sb_lay.addWidget(s_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        sb_lay.addStretch()
        settings_btn.mousePressEvent = lambda e: self.nav_changed.emit("settings")
        bottom_row.addWidget(settings_btn, 1)

        for icon_name, tip, handler in [
            ("info", tr('درباره'), lambda: self._show_about()),
            ("exit", tr('خروج'), lambda: QApplication.instance().quit()),
        ]:
            b = IconButton(icon_name, 36, COLORS["secondary_text"],
                            hover_bg=qc(COLORS["danger"], 28).name(QColor.NameFormat.HexArgb) if tip == tr('خروج') else COLORS["hover_subtle"])
            b.setToolTip(tip)
            b.clicked.connect(handler)
            bottom_row.addWidget(b)
        outer.addLayout(bottom_row)

    def _show_about(self):
        self.nav_changed.emit("about")

    def _on_click(self, item_id):
        for k, item in self.items.items():
            item.set_active(k == item_id)
        self.nav_changed.emit(item_id)

class AdapterSelector(QPushButton):
    """
    جایگزین کامل QComboBox برای انتخاب کارت شبکه.
    QComboBox داخل یک اپ RTL، متن انگلیسی/عددی مخلوط (مثل "Ethernet 8") را با
    الگوریتم bidi داخلی Qt به‌درستی رسم نمی‌کرد (حروف/عدد جابه‌جا و بریده
    می‌شدند) — چون رسم متنِ QComboBox از طریق QStyle انجام می‌شود و به‌طور
    کامل به layoutDirection ویجت احترام نمی‌گذارد. این ویجت سفارشی با QLabel
    ساده (که همیشه درست رسم می‌شود) + QMenu برای بازشو، این مشکل را کاملاً
    و قطعی حل می‌کند.
    """
    adapter_selected = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFixedSize(220, 36)
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS['card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 10px;
                text-align: left;
            }}
            QPushButton:hover {{
                border: 1px solid {COLORS['border_hover']};
                background-color: {COLORS['card_background_elevated']};
            }}
        """)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 0, 8, 0)
        lay.setSpacing(8)

        self.icon_lbl = QLabel()
        self.icon_lbl.setFixedSize(16, 16)
        lay.addWidget(self.icon_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        self.text_lbl = QLabel("...")
        self.text_lbl.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.text_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.text_lbl.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 12px; background: transparent; border: none;")
        lay.addWidget(self.text_lbl, 1)

        arrow_lbl = QLabel("▾")
        arrow_lbl.setStyleSheet(f"color: {COLORS['muted_text']}; font-size: 11px; background: transparent; border: none;")
        lay.addWidget(arrow_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        self._wifi_icon = Icon("wifi", 16, COLORS["primary_lime"]).grab()
        self._eth_icon = Icon("server", 16, COLORS["cyan"]).grab()

        self._menu = QMenu(self)
        self._menu.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.clicked.connect(self._show_menu)
        self._enabled_real = False

    def set_adapters(self, adapters, current_name):
        self._menu.clear()
        if not adapters:
            self.icon_lbl.setPixmap(self._eth_icon)
            self.text_lbl.setText(tr('آداپتور فعالی یافت نشد'))
            self.setToolTip("")
            self._enabled_real = False
            return
        self._enabled_real = True
        for a in adapters:
            action = self._menu.addAction(a["name"])
            action.triggered.connect(lambda checked=False, name=a["name"]: self._select(name))
        match = next((a for a in adapters if a["name"] == current_name), None)
        if match is None and current_name:
            self.text_lbl.setText(tr('کارت انتخاب‌شده غیرفعال است'))
            self.setToolTip(current_name)
            return
        match = match or adapters[0]
        self._apply_current(match)

    def _apply_current(self, adapter):
        self.icon_lbl.setPixmap(self._wifi_icon if adapter["is_wifi"] else self._eth_icon)
        name = adapter["name"]
        short = name if len(name) <= 24 else name[:22].rstrip() + "…"
        self.text_lbl.setText(short)
        self.setToolTip(name)

    def _select(self, name):
        is_wifi = "wi-fi" in name.lower() or "wlan" in name.lower() or "wireless" in name.lower()
        self._apply_current({"name": name, "is_wifi": is_wifi})
        self.adapter_selected.emit(name)

    def _show_menu(self):
        self.set_adapters(backend.list_active_adapters(), backend.get_default_adapter())
        if not self._enabled_real:
            return
        self._menu.exec(self.mapToGlobal(QPoint(0, self.height() + 4)))

class TopBar(QWidget):
    search_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(42)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        self.adapter = AdapterSelector()
        self.adapter.adapter_selected.connect(self._on_adapter_changed)
        lay.addWidget(self.adapter)

        # ---- نوار جست‌وجوی سریع (پالت دستور Ctrl+K) ----
        self.search_btn = QPushButton()
        self.search_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.search_btn.setFixedHeight(36)
        self.search_btn.setMinimumWidth(220)
        self.search_btn.setMaximumWidth(340)
        self.search_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS['card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 10px;
                text-align: {TEXT_ALIGN};
            }}
            QPushButton:hover {{
                border: 1px solid {COLORS['border_hover']};
                background-color: {COLORS['card_background_elevated']};
            }}
        """)
        sb_lay = QHBoxLayout(self.search_btn)
        sb_lay.setContentsMargins(10, 0, 12, 0)
        sb_lay.setSpacing(8)
        sb_lay.addWidget(Icon("search", 14, COLORS["muted_text"]), 0, Qt.AlignmentFlag.AlignVCenter)
        s_txt = QLabel(tr("جست‌وجوی ابزار یا دستور..."))
        s_txt.setStyleSheet(f"color: {COLORS['muted_text']}; font-size: 11.5px; background: transparent;")
        sb_lay.addWidget(s_txt, 1, Qt.AlignmentFlag.AlignVCenter)
        kbd = QLabel("Ctrl+K")
        kbd.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        kbd.setStyleSheet(f"""
            color: {COLORS['secondary_text']};
            background-color: {COLORS['hover_subtle']};
            border: 1px solid {COLORS['border']};
            border-radius: 5px;
            padding: 1px 6px;
            font-size: 10px;
            font-weight: 600;
        """)
        sb_lay.addWidget(kbd, 0, Qt.AlignmentFlag.AlignVCenter)
        self.search_btn.clicked.connect(self.search_clicked.emit)
        lay.addWidget(self.search_btn, 1)
        self.search_btn.setToolTip(tr('Ctrl+K   جست‌وجو  •  Ctrl+B   نوار کناری  •  Ctrl+Tab   صفحه بعد'))

        lay.addStretch()

        # ---- هشدار پروکسی سیستمی (فقط وقتی واقعاً روی سیستم ست شده باشد) ----
        self.proxy_pill = QFrame()
        self.proxy_pill.setObjectName("proxypill")
        self.proxy_pill.setStyleSheet(f"""
            QFrame#proxypill {{
                background-color: {qc(COLORS['warning'], 26).name(QColor.NameFormat.HexArgb)};
                border: 1px solid {qc(COLORS['warning'], 110).name(QColor.NameFormat.HexArgb)};
                border-radius: 10px;
            }}
        """)
        pp_lay = QHBoxLayout(self.proxy_pill)
        pp_lay.setContentsMargins(11, 0, 11, 0)
        pp_lay.setSpacing(7)
        pp_lay.addWidget(Icon("shield", 14, COLORS["warning"]), 0, Qt.AlignmentFlag.AlignVCenter)
        self.proxy_lbl = QLabel("")
        self.proxy_lbl.setStyleSheet(f"color: {COLORS['warning']}; font-size: 11px; font-weight: 600; background: transparent; border: none;")
        pp_lay.addWidget(self.proxy_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        self.proxy_pill.setFixedHeight(36)
        self.proxy_pill.hide()
        lay.addWidget(self.proxy_pill)

        status_pill = QFrame()
        status_pill.setObjectName("status_net_pill")
        status_pill.setStyleSheet(f"""
            QFrame#status_net_pill {{
                background-color: {COLORS['card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 10px;
            }}
            QFrame#status_net_pill:hover {{
                border: 1px solid {COLORS['border_hover']};
            }}
        """)
        status_pill.setFixedHeight(36)
        status_row = QHBoxLayout(status_pill)
        status_row.setContentsMargins(12, 0, 12, 0)
        status_row.setSpacing(8)
        self.dot = QFrame()
        self.dot.setFixedSize(8, 8)
        self.dot.setStyleSheet(f"background-color: {COLORS['muted_text']}; border-radius: 4px; border: none;")
        self.status_lbl = QLabel(tr("در حال بررسی اتصال..."))
        self.status_lbl.setStyleSheet(f"color: {COLORS['secondary_text']}; font-size: 11.5px; font-weight: 600; background: transparent; border: none;")
        status_row.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignVCenter)
        status_row.addWidget(self.status_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(status_pill)

        self._reload_adapters()
        self._refresh_proxy_status()
        self._proxy_timer = QTimer(self)
        self._proxy_timer.timeout.connect(self._refresh_proxy_status)
        self._proxy_timer.start(8000)

        self._pulse_timer = QTimer(self)
        self._pulse_state = True
        self._pulse_timer.timeout.connect(self._pulse)
        self._pulse_timer.start(700)

        # هر ۱۰ ثانیه یک بررسی واقعی اتصال اینترنت (نه صرفاً یک چشمک تزئینی)
        self._net_check_timer = QTimer(self)
        self._net_check_timer.timeout.connect(self._check_internet)
        self._net_check_timer.start(10000)
        QTimer.singleShot(300, self._check_internet)

    def _reload_adapters(self):
        adapters = backend.list_active_adapters()
        current_default = backend.get_default_adapter()
        if not current_default and adapters:
            current_default = adapters[0]["name"]
        if current_default:
            backend.set_active_adapter_override(current_default)
        self.adapter.set_adapters(adapters, current_default)

    def _on_adapter_changed(self, name):
        backend.set_active_adapter_override(name)
        GLOBAL_SIGNALS.adapter_changed.emit(name)

    def _refresh_proxy_status(self):
        """اگر پروکسی سیستمی ویندوز فعال باشد، یک هشدار زیبا با IP:Port نمایش می‌دهد."""
        try:
            info = backend.get_system_proxy()
        except Exception:
            info = {"enabled": False}
        if info.get("enabled") and info.get("server"):
            self.proxy_lbl.setText(tr('پروکسی سیستم فعال: {}').format(info['server']))
            self.proxy_pill.setToolTip(
                tr('یک پروکسی سیستمی روی ویندوز تنظیم شده است ({}).\nاین می‌تواند روی مسیر ترافیک و DNS شما اثر بگذارد.').format(info['server']))
            self.proxy_pill.show()
        else:
            self.proxy_pill.hide()

    def _check_internet(self):
        self._net_worker = PingWorker("1.1.1.1")
        self._net_worker.finished_ping.connect(self._on_internet_result)
        self._net_worker.start()

    def _on_internet_result(self, ms):
        connected = ms is not None
        color = COLORS["success"] if connected else COLORS["danger"]
        self.status_lbl.setText(tr('اینترنت: متصل') if connected else tr('پینگ بی‌پاسخ'))
        self.status_lbl.setStyleSheet(f"color: {COLORS['primary_text'] if connected else COLORS['danger']}; font-size: 11.5px; font-weight: 600; background: transparent; border: none;")
        self.dot.setStyleSheet(f"background-color: {color}; border-radius: 4px; border: none;")
        self._pulse_color = color

    def _pulse(self):
        self._pulse_state = not self._pulse_state
        base_color = getattr(self, "_pulse_color", COLORS["muted_text"])
        opacity = 255 if self._pulse_state else 110
        self.dot.setStyleSheet(
            f"background-color: {qc(base_color, opacity).name(QColor.NameFormat.HexArgb)}; border-radius: 4px; border: none;")

class _WinCtrlButton(QPushButton):
    """دکمه‌ی کنترل پنجره رسم‌شده با QPainter — مستقل از فونت و کاملاً سازگار با تم."""

    def __init__(self, kind, is_close=False, parent=None):
        super().__init__(parent)
        self.kind = kind  # "min" | "max" | "restore" | "close"
        self.is_close = is_close
        self._hovered = False
        self.setFixedSize(46, 38)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setStyleSheet("background: transparent; border: none;")

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._hovered:
            bg = QColor("#E11D48") if self.is_close else QColor(COLORS["hover_subtle"])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(bg)
            p.drawRect(self.rect())
        fg = QColor("#FFFFFF") if (self._hovered and self.is_close) else QColor(
            COLORS["primary_text"] if self._hovered else COLORS["secondary_text"])
        pen = QPen(fg, 1.35)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        cx, cy = self.width() / 2, self.height() / 2
        if self.kind == "min":
            p.drawLine(int(cx - 5), int(cy + 1), int(cx + 5), int(cy + 1))
        elif self.kind == "max":
            p.drawRoundedRect(int(cx - 5), int(cy - 5), 10, 10, 1.5, 1.5)
        elif self.kind == "restore":
            p.drawRoundedRect(int(cx - 6), int(cy - 3), 8, 8, 1.2, 1.2)
            p.drawLine(int(cx - 3), int(cy - 5), int(cx + 5), int(cy - 5))
            p.drawLine(int(cx + 5), int(cy - 5), int(cx + 5), int(cy + 3))
        elif self.kind == "close":
            p.drawLine(int(cx - 5), int(cy - 5), int(cx + 5), int(cy + 5))
            p.drawLine(int(cx + 5), int(cy - 5), int(cx - 5), int(cy + 5))

class CustomTitleBar(QWidget):
    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.setFixedHeight(38)
        self._drag_pos = None

        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("customTitleBar")
        self.setStyleSheet(f"""
            QWidget#customTitleBar {{
                background-color: {COLORS['sidebar_background']};
                border-bottom: 1px solid {COLORS['border']};
                border-top-left-radius: 13px;
                border-top-right-radius: 13px;
            }}
        """)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 2, 0)
        lay.setSpacing(8)

        _tb_ico = backend.resource_path(os.path.join("assets", "icon_256.png"))
        if os.path.exists(_tb_ico):
            ico_lbl = QLabel()
            ico_lbl.setFixedSize(16, 16)
            ico_lbl.setStyleSheet("background: transparent; border: none;")
            ico_lbl.setPixmap(
                QPixmap(_tb_ico).scaled(
                    16, 16, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation))
            lay.addWidget(ico_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        else:
            logo_dot = QFrame()
            logo_dot.setFixedSize(9, 9)
            logo_dot.setStyleSheet(f"background-color: {COLORS['primary_lime']}; border-radius: 4px; border: none;")
            lay.addWidget(logo_dot, 0, Qt.AlignmentFlag.AlignVCenter)

        title = QLabel("Routivyx  ·  Network Studio")
        title.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        title.setStyleSheet(f"color: {COLORS['secondary_text']}; font-size: 11.5px; font-weight: 600; background: transparent;")
        lay.addWidget(title)
        lay.addStretch()

        self.min_btn = _WinCtrlButton("min")
        self.max_btn = _WinCtrlButton("max")
        self.close_btn = _WinCtrlButton("close", is_close=True)

        self.min_btn.setToolTip(tr('کوچک کردن'))
        self.max_btn.setToolTip(tr('بزرگ کردن'))
        self.close_btn.setToolTip(tr('بستن'))

        self.min_btn.clicked.connect(self.window.showMinimized)
        self.max_btn.clicked.connect(self._toggle_max)
        self.close_btn.clicked.connect(self.window.close)

        for b in (self.min_btn, self.max_btn, self.close_btn):
            lay.addWidget(b)

    def _toggle_max(self):
        win = self.window
        if getattr(win, "_is_fake_maximized", False):
            win.setGeometry(win._restore_geometry)
            win._is_fake_maximized = False
            self.max_btn.kind = "max"
        else:
            win._restore_geometry = win.geometry()
            screen = win.screen() or QApplication.primaryScreen()
            win.setGeometry(screen.availableGeometry())
            win._is_fake_maximized = True
            self.max_btn.kind = "restore"
        self.max_btn.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.window.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos and event.buttons() & Qt.MouseButton.LeftButton:
            self.window.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseDoubleClickEvent(self, event):
        self._toggle_max()

class ConnectingOverlay(QWidget):
    """
    پوششی زیبا و متحرک که هنگام اعمال واقعی DNS (از هر بخشی از برنامه: داشبورد،
    کاتالوگ، DNS دستی، شورتکات یا DNS) روی کل پنجره نمایش داده می‌شود.
    یک نمونه در کل برنامه، به سیگنال‌های سراسری GLOBAL_SIGNALS وصل است.

    نکته‌ی فنی مهم: عمداً از QGraphicsEffect تودرتو (سایه روی کارت داخلی +
    شفافیت روی خود overlay) استفاده نمی‌شود، چون Qt این ترکیب را گاهی به‌درستی
    کامپوز نمی‌کند و باعث جابه‌جایی/برش دیداری می‌شود؛ به‌جایش محو‌شدن با
    انیمیشن مستقیم روی رنگ پس‌زمینه (stylesheet) پیاده شده است.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._bg_alpha = 0
        self._apply_bg()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.card = QFrame()
        self.card.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.card.setFixedSize(290, 230)
        self.card.setObjectName("connect_card")
        self.card.setStyleSheet(f"""
            QFrame#connect_card {{
                background-color: {COLORS['card_background']};
                border: 1.5px solid {COLORS['border_hover']};
                border-radius: 20px;
            }}
        """)
        # عمداً بدون add_shadow (QGraphicsDropShadowEffect) روی این کارت — دلیل
        # را در توضیح _card_pop_anim پایین‌تر ببینید.
        clay = QVBoxLayout(self.card)
        clay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        clay.setSpacing(16)

        orb_wrap = QWidget()
        orb_wrap.setFixedSize(86, 86)
        orb_wrap.setStyleSheet("background: transparent; border: none;")
        orb_wrap_lay = QVBoxLayout(orb_wrap)
        orb_wrap_lay.setContentsMargins(0, 0, 0, 0)
        orb_wrap_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.orb = NeuralOrbWidget(86)
        orb_wrap_lay.addWidget(self.orb)
        clay.addWidget(orb_wrap, 0, Qt.AlignmentFlag.AlignHCenter)

        # نکته‌ی مهم: بدون "background: transparent; border: none;" روی هر دو
        # لیبل، وقتی روی یک QFrame با stylesheet (پس‌زمینه‌ی تیره/گرد) قرار
        # می‌گیرند، Qt گاهی همچنان رنگ پس‌زمینه‌ی پیش‌فرض پالت (نه پس‌زمینه‌ی
        # واقعی کارت) را زیر متن رسم می‌کند — دقیقاً همان «ناهماهنگی بک‌گراند»
        # که این‌جا صریحاً رفع شده.
        self.title_lbl = QLabel(tr('در حال اتصال...'))
        self.title_lbl.setFont(pick_font(15, QFont.Weight.DemiBold))
        self.title_lbl.setStyleSheet(f"color: {COLORS['primary_text']}; background: transparent; border: none;")
        self.title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        clay.addWidget(self.title_lbl)

        self.name_lbl = QLabel("")
        self.name_lbl.setStyleSheet(
            f"color: {COLORS['primary_lime']}; font-size: 13px; font-weight: 700; "
            f"background: transparent; border: none;")
        self.name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        clay.addWidget(self.name_lbl)

        outer.addWidget(self.card, 0, Qt.AlignmentFlag.AlignCenter)

        self._bg_anim = QVariantAnimation(self)
        self._bg_anim.valueChanged.connect(self._on_bg_value)

        # انیمیشن ورود کارت: فقط با تغییر حاشیه‌ی داخلی (margin) از حالت
        # جمع‌شده به صفر با easing از نوع OutBack — یک حس «باز شدن/پاپ» واقعی
        # می‌دهد. عمداً از QGraphicsOpacityEffect/QGraphicsDropShadowEffect
        # روی این کارت استفاده نشده: وقتی این ویجت داخل یک پنجره‌ی
        # WA_TranslucentBackground قرار دارد، ترکیب «افکت گرافیکی + جایگزینیِ
        # افکت قبل از اولین نمایش» گاهی توسط Qt درست کامپوز نمی‌شود و کل
        # کارت را در گوشه‌ی پنجره (به‌جای وسط) رسم می‌کند — همان باگ واقعی‌ای
        # که قبلاً اینجا وجود داشت. راه‌حلِ امن: بدون QGraphicsEffect، فقط
        # جابه‌جاییِ مارجین که کاملاً در مسیر عادیِ layout انجام می‌شود.
        self._card_pop_anim = QVariantAnimation(self)
        self._card_pop_anim.setDuration(320)
        self._card_pop_anim.setEasingCurve(QEasingCurve.Type.OutBack)
        self._card_pop_anim.setStartValue(0.0)
        self._card_pop_anim.setEndValue(1.0)
        self._card_pop_anim.valueChanged.connect(self._on_pop_value)

        self.hide()

    def _on_pop_value(self, t):
        """حاشیه‌ی داخلی متحرک که حس ورود/باز شدن کارت را می‌دهد (بدون QGraphicsEffect)."""
        t = max(0.0, min(1.2, t))
        margin = max(0, int((1.0 - min(1.0, t)) * 14))
        self.card.layout().setContentsMargins(margin, margin, margin, margin)

    def _apply_bg(self):
        self.setStyleSheet(f"background-color: rgba(6,10,16,{self._bg_alpha});")

    def _on_bg_value(self, value):
        self._bg_alpha = int(value)
        self._apply_bg()

    def show_for(self, name):
        if self.parent():
            self.setGeometry(self.parent().rect())
        self.title_lbl.setText(tr('در حال اتصال...'))
        self.title_lbl.setStyleSheet(f"color: {COLORS['primary_text']}; background: transparent; border: none;")
        self.name_lbl.setText(name)
        self.card.setStyleSheet(f"""
            QFrame#connect_card {{
                background-color: {COLORS['card_background']};
                border: 1.5px solid {COLORS['border_hover']};
                border-radius: 20px;
            }}
        """)
        self.orb.show()
        self.raise_()
        self.show()
        self._bg_anim.stop()
        self._bg_anim.setDuration(200)
        self._bg_anim.setStartValue(self._bg_alpha)
        self._bg_anim.setEndValue(188)
        self._bg_anim.start()

        self._card_pop_anim.stop()
        self._on_pop_value(0.0)
        self._card_pop_anim.start()

    def finish(self, ok, name):
        if not self.isVisible():
            return
        color = COLORS["success"] if ok else COLORS["danger"]
        self.title_lbl.setText(tr('متصل شد ✓') if ok else tr('اتصال ناموفق ✕'))
        self.title_lbl.setStyleSheet(f"color: {color}; background: transparent; border: none;")
        # هاله‌ی رنگی متناسب با نتیجه (سبز موفق / قرمز ناموفق) دور کارت —
        # فیدبک لحظه‌ای واضح‌تر از قبل که فقط رنگ متن عوض می‌شد.
        self.card.setStyleSheet(f"""
            QFrame#connect_card {{
                background-color: {COLORS['card_background']};
                border: 1.5px solid {qc(color, 170).name(QColor.NameFormat.HexArgb)};
                border-radius: 20px;
            }}
        """)
        QTimer.singleShot(650, self._fade_out)

    def _fade_out(self):
        self._bg_anim.stop()
        self._bg_anim.setDuration(320)
        self._bg_anim.setStartValue(self._bg_alpha)
        self._bg_anim.setEndValue(0)
        try:
            self._bg_anim.finished.disconnect()
        except TypeError:
            pass
        self._bg_anim.finished.connect(self.hide)
        self._bg_anim.start()

class AdminRequestDialog(QDialog):
    """دیالوگ زیبا و شفاف برای درخواست دسترسی مدیر سیستم، پیش از باز شدن UAC ویندوز."""
    GRANT, CONTINUE_LIMITED, EXIT = 1, 2, 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self.result_action = self.EXIT
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(470)
        self.setMinimumHeight(524)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        card = QFrame()
        card.setObjectName("admincard")
        card.setStyleSheet(f"""
            QFrame#admincard {{
                background-color: {COLORS['card_background']};
                border: 1px solid {COLORS['border_hover']};
                border-radius: 18px;
            }}
        """)
        add_shadow(card, blur=48, dy=8, color=QColor(0, 0, 0, 180))
        outer.addWidget(card)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(30, 32, 30, 26)
        lay.setSpacing(14)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        glow = AvatarBadge("shield", COLORS["primary_lime"], 68)
        add_shadow(glow, blur=30, dy=0, color=qc(COLORS["primary_lime"], 95))
        glow_row = QHBoxLayout()
        glow_row.addStretch()
        glow_row.addWidget(glow)
        glow_row.addStretch()
        lay.addLayout(glow_row)

        title = QLabel(tr("دسترسی مدیر سیستم لازم است"))
        title.setFont(pick_font(16, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {COLORS['primary_text']};")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(title)

        desc = rlabel(
            tr('برای تغییر واقعی DNS سیستم و اجرای دستورات شبکه، Routivyx به دسترسی مدیر (Administrator) نیاز دارد. با کلیک روی «اعطای دسترسی»، ویندوز یک پنجره‌ی تأیید (UAC) نشان می‌دهد.'),
            12, COLORS["secondary_text"], wrap=True)
        desc.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        lay.addWidget(desc)

        for icon, text in [("lock", tr('تغییر امن و مستقیم تنظیمات DNS ویندوز')),
                            ("bolt", tr('سوییچ خودکار و آنی بدون وقفه')),
                            ("shield", tr('بدون این دسترسی، اتصال DNS اعمال نمی‌شود'))]:
            row = QHBoxLayout()
            row.setSpacing(8)
            row.addWidget(Icon(icon, 14, COLORS["primary_lime"]))
            row.addWidget(rlabel(text, 11, COLORS["secondary_text"]))
            row.addStretch()
            lay.addLayout(row)

        lay.addStretch()

        self.always_admin_cb = QCheckBox(tr('همیشه با دسترسی مدیر سیستم اجرا شو (دیگر این پیام را نشان نده)'))
        self.always_admin_cb.setLayoutDirection(ui_direction())
        self.always_admin_cb.setStyleSheet(f"""
            QCheckBox {{ color: {COLORS['secondary_text']}; font-size: 10px; spacing: 8px; }}
            QCheckBox::indicator {{
                width: 16px; height: 16px; border-radius: 5px;
                border: 1px solid {COLORS['border_hover']}; background-color: {COLORS['inner_card_background']};
            }}
            QCheckBox::indicator:checked {{
                background-color: {COLORS['primary_lime']}; border: 1px solid {COLORS['primary_lime']};
            }}
        """)
        cb_row = QHBoxLayout()
        cb_row.addStretch()
        cb_row.addWidget(self.always_admin_cb)
        lay.addLayout(cb_row)

        grant_btn = PillButton(tr('اعطای دسترسی و ادامه'), COLORS["accent_soft"], COLORS["accent_border"],
                                COLORS["primary_lime"], qc(COLORS["primary_lime"], 45).name(QColor.NameFormat.HexArgb), h=42, icon="shield")
        grant_btn.clicked.connect(self._on_grant)
        lay.addWidget(grant_btn)

        limited_btn = PillButton(tr('ادامه بدون دسترسی ادمین (محدود)'), COLORS["hover_subtle"], COLORS["border"],
                                  COLORS["secondary_text"], COLORS["card_background_elevated"], h=36)
        limited_btn.clicked.connect(self._on_limited)
        lay.addWidget(limited_btn)

    def _on_grant(self):
        self.result_action = self.GRANT
        backend.save_settings(always_run_as_admin=self.always_admin_cb.isChecked())
        self.accept()

    def _on_limited(self):
        self.result_action = self.CONTINUE_LIMITED
        self.accept()

    def closeEvent(self, event):
        if self.result_action == self.EXIT:
            self.result_action = self.EXIT
        event.accept()
