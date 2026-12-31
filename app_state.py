#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared application runtime state, global stylesheet, and live theme switching.

Split out from main.py so main_window.py and page_settings.py can import
apply_theme_live()/_APP_REF without creating a circular import with main.py.
"""

from i18n import tr

import dns_backend as backend

import theme
from theme import COLORS

# Populated by main() in main.py once the QApplication/MainWindow exist.
_APP_REF = {"app": None, "window": None, "font_css_chain": None}


def build_global_stylesheet(font_css_chain):
    """
    استایل‌شیت سراسری برنامه — به‌صورت یک تابع تا هنگام سوییچ زنده‌ی تم
    (تغییر در جای COLORS) تمام ویجت‌های پایه یک‌جا به‌روز شوند.
    """
    is_dark = theme.ACTIVE_THEME_NAME not in ("light", "jade")
    scroll_handle = "rgba(148,163,184,0.22)" if is_dark else "rgba(15,23,42,0.16)"
    scroll_handle_hover = "rgba(148,163,184,0.40)" if is_dark else "rgba(15,23,42,0.32)"
    return f"""
        QWidget {{
            font-family: {font_css_chain};
            color: {COLORS['primary_text']};
        }}
        QLabel {{
            background: transparent;
            border: none;
        }}

        /* -------- unified card surface system -------- */
        QFrame#card {{
            background-color: {COLORS['card_background']};
            border: 1px solid {COLORS['border']};
            border-radius: 16px;
        }}
        QFrame#card:hover {{
            border: 1px solid {COLORS['border_hover']};
        }}

        /* -------- slim modern scrollbars -------- */
        QScrollBar:vertical {{
            background: transparent;
            width: 6px;
            margin: 4px 1px;
        }}
        QScrollBar::handle:vertical {{
            background: {scroll_handle};
            border-radius: 3px;
            min-height: 36px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: {scroll_handle_hover};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}

        QScrollBar:horizontal {{
            background: transparent;
            height: 6px;
            margin: 1px 4px;
        }}
        QScrollBar::handle:horizontal {{
            background: {scroll_handle};
            border-radius: 3px;
            min-width: 36px;
        }}
        QScrollBar::handle:horizontal:hover {{
            background: {scroll_handle_hover};
        }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; }}
        QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}

        /* -------- menus, tooltips, message dialogs -------- */
        QMenu {{
            background-color: {COLORS['card_background_elevated']};
            color: {COLORS['primary_text']};
            border: 1px solid {COLORS['border_hover']};
            border-radius: 10px;
            padding: 5px;
        }}
        QMenu::item {{
            padding: 7px 14px;
            border-radius: 7px;
            font-size: 12px;
        }}
        QMenu::item:selected {{
            background-color: {COLORS['accent_soft']};
            color: {COLORS['primary_lime']};
        }}
        QMenu::separator {{
            height: 1px;
            background: {COLORS['border']};
            margin: 4px 8px;
        }}

        QToolTip {{
            background-color: {COLORS['card_background_elevated']};
            color: {COLORS['primary_text']};
            border: 1px solid {COLORS['border_hover']};
            border-radius: 7px;
            padding: 5px 9px;
            font-size: 11px;
        }}

        QMessageBox {{
            background-color: {COLORS['card_background']};
        }}
        QMessageBox QLabel {{
            color: {COLORS['primary_text']};
            font-size: 12px;
        }}
        QMessageBox QPushButton {{
            background-color: {COLORS['card_background_elevated']};
            color: {COLORS['primary_text']};
            border: 1px solid {COLORS['border_hover']};
            border-radius: 8px;
            padding: 6px 18px;
            font-size: 12px;
            font-weight: 600;
            min-width: 72px;
        }}
        QMessageBox QPushButton:hover {{
            background-color: {COLORS['accent_soft']};
            border-color: {COLORS['accent_border']};
            color: {COLORS['primary_lime']};
        }}
    """


def apply_theme_live(theme_name):
    """
    تم را واقعاً و بلافاصله (بدون بستن/بازکردن برنامه) عوض می‌کند: رنگ‌های
    COLORS در جا بازنویسی می‌شوند، استایل‌شیت سراسری دوباره اعمال می‌شود، و
    کل پنجره‌ی اصلی (که رنگ‌ها را در ساخت هر ویجت مستقیم داخل خودش دارد)
    یک‌بار سبک بازسازی می‌شود تا همه‌جا واقعاً به‌روز شود.
    """
    from workers import _running, DNSApplyWorker, DNSDisconnectWorker
    if any(isinstance(w,(DNSApplyWorker,DNSDisconnectWorker)) and w.isRunning() for w in _running):
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.information(_APP_REF["window"],tr('تغییر تم'),tr('تا پایان تغییر DNS صبر کنید.'))
        return
    theme.ACTIVE_THEME_NAME = theme_name if theme_name in theme.THEMES else "dark"
    new_theme = theme.THEMES[theme.ACTIVE_THEME_NAME]
    COLORS.clear()
    COLORS.update(new_theme)
    backend.save_settings(theme=theme.ACTIVE_THEME_NAME)

    app = _APP_REF["app"]
    if app is not None:
        app.setStyleSheet(build_global_stylesheet(_APP_REF["font_css_chain"]))

    win = _APP_REF["window"]
    if win is not None:
        win.rebuild_after_theme_change()
