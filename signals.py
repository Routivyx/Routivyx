#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""پل‌های سیگنال سراسری Qt بین بخش‌های مختلف برنامه (GlobalSignals) و بریج هات‌کی."""

from PyQt6.QtCore import (
    QObject, pyqtSignal
)



class HotkeyBridge(QObject):
    """پل ایمن بین ترد کتابخانه‌ی keyboard و ترد اصلی Qt (سیگنال/اسلات)."""
    trigger = pyqtSignal(str)

class GlobalSignals(QObject):
    """پل سراسری بین ویجت‌های غیرهم‌خانواده (مثلاً انتخاب کارت شبکه در TopBar
    و بروزرسانی کارت اتصال فعلی در Dashboard)."""
    adapter_changed = pyqtSignal(str)
    dns_connected = pyqtSignal(dict)
    connecting_started = pyqtSignal(str)
    connecting_finished = pyqtSignal(bool, str)
    favorites_changed = pyqtSignal()
    shortcuts_changed = pyqtSignal()
    # وضعیت واقعیِ اتصال از پایشگرِ دوره‌ای (هر ۲۰ ثانیه): payload یک dict آیتم
    # DNS است اگر متصل باشیم، یا None اگر هیچ DNSِ دستی روی سیستم ست نباشد.
    connection_state_changed = pyqtSignal(object)

GLOBAL_SIGNALS = GlobalSignals()
