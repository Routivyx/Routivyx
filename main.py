#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Routivyx — entry point (QApplication setup, fonts, icon, admin check, main window)."""

import os
import sys

_check = "--self-test" in sys.argv
if _check:
    import tempfile
    _sandbox = tempfile.TemporaryDirectory()
    os.environ["APPDATA"] = _sandbox.name
    os.environ["QT_QPA_PLATFORM"] = "offscreen"

import dns_backend as _backend_early

# مقیاس رابط باید *قبل* از ساخته‌شدن QApplication تنظیم شود؛ Qt این متغیر را
# فقط یک‌بار هنگام راه‌اندازی می‌خواند. این تنها راهِ واقعیِ «زوم اوت» است:
# هم فونت‌ها هم اندازه‌های ثابتِ پیکسلی با هم کوچک می‌شوند، نه فقط متن.
try:
    _scale = float(_backend_early.load_settings().get("ui_scale", 1.0) or 1.0)
    if 0.5 <= _scale <= 2.0 and abs(_scale - 1.0) > 0.001:
        os.environ["QT_SCALE_FACTOR"] = f"{_scale:.2f}"
except Exception:
    pass

from PyQt6.QtWidgets import (
    QApplication
)

from PyQt6.QtCore import (
    Qt
)

from PyQt6.QtGui import (
    QFont, QIcon
)

import dns_backend as backend

import ui_utils
from ui_utils import load_app_fonts
from app_state import _APP_REF, build_global_stylesheet
from shell import AdminRequestDialog
from main_window import MainWindow


def main():
    # ۰) هر استثنای مدیریت‌نشده در کل برنامه از همین لحظه در error.log ثبت می‌شود
    backend.install_global_exception_logging()

    # ۱) جلوگیری از اجرای هم‌زمان چند نمونه از برنامه


    # پاکسازی خودکار داده‌های آماری قدیمی‌تر از یک هفته (تب «آمار اتصال»)
    try:
        backend.purge_old_ping_samples(days=backend.load_settings().get("retention_days",7))
    except Exception as e:
        backend.log_and_report_error(e, context="startup_purge")

    if backend.IS_WINDOWS:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Routivyx.NetworkStudio")
    app = QApplication(sys.argv)
    app.setApplicationName("Routivyx")
    app.setApplicationDisplayName("Routivyx — Network Studio")
    app.setQuitOnLastWindowClosed(False)  # با بستن پنجره، برنامه در Tray باقی می‌ماند
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

    _icon_path = backend.resource_path("icon.ico")
    if os.path.exists(_icon_path):
        app.setWindowIcon(QIcon(_icon_path))

    font_css_chain = load_app_fonts()
    app.setFont(QFont(ui_utils.FONT_FAMILY, 10))
    _APP_REF["app"] = app
    _APP_REF["font_css_chain"] = font_css_chain

    app.setStyleSheet(build_global_stylesheet(font_css_chain))

    if _check:
        from smoke import check_ui
        return check_ui(app)

    # ۲) دسترسی ادمین لازم برای netsh
    if backend.IS_WINDOWS and not backend.is_admin():
        if backend.load_settings().get("always_run_as_admin", False):
            # کاربر قبلاً انتخاب کرده که همیشه با دسترسی ادمین اجرا شود؛ بدون
            # نمایش دوباره‌ی دیالوگ، مستقیم درخواست ارتقا (UAC) داده می‌شود.
            if backend.relaunch_as_admin():
                sys.exit(0)
        else:
            dlg = AdminRequestDialog()
            dlg.exec()
            if dlg.result_action == AdminRequestDialog.GRANT:
                if backend.relaunch_as_admin():
                    sys.exit(0)
                # اگر ارتقا ممکن نشد (مثلاً کاربر UAC را رد کرد)، بدون دسترسی ادامه می‌دهیم
            elif dlg.result_action == AdminRequestDialog.EXIT:
                sys.exit(0)
            # در حالت CONTINUE_LIMITED هم به همین شکل بدون دسترسی ادمین ادامه می‌دهیم

    if backend.is_program_running():
        sys.exit(0)
    window = MainWindow()
    _APP_REF["window"] = window
    window.show()
    code = app.exec()
    from workers import _running
    from tasks import _ALIVE
    for task in list(_ALIVE):
        task.cancel()
    for worker in list(_running) + list(_ALIVE):
        worker.wait()
    sys.exit(code)


if __name__ == "__main__":
    if _check:
        import traceback
        try:
            main()
        except Exception:
            if sys.stderr is not None:
                traceback.print_exc()
            else:
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False,
                        prefix="Routivyx-self-test-", suffix=".log") as report:
                    traceback.print_exc(file=report)
            sys.exit(1)
    else:
        main()
