#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صفحه‌ی تنظیمات برنامه."""

import os

from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QMessageBox, QVBoxLayout, QWidget
)

from PyQt6.QtCore import (
    Qt
)

from PyQt6.QtGui import (
    QFont
)

import dns_backend as backend

from theme import COLORS
from ui_utils import add_shadow, card_frame, rlabel
from widgets_basic import Icon, ResponsiveRow, ToggleSwitch
from dns_data import refresh_dns_data
from services import AUTO_ENGINE
from page_dns_catalog import FilterChip
from app_state import apply_theme_live



class SettingsSection(QFrame):
    def __init__(self, icon_name, title, options, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        add_shadow(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(Icon(icon_name, 16, COLORS["primary_lime"]))
        t = rlabel(title, 13, COLORS["primary_text"], QFont.Weight.DemiBold)
        head.addWidget(t)
        head.addStretch()
        lay.addLayout(head)
        lay.addSpacing(4)

        self.toggles = {}
        for i, opt in enumerate(options):
            label, checked = opt[0], opt[1]
            callback = opt[2] if len(opt) > 2 else None
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            lbl = rlabel(label, 12, COLORS["secondary_text"])
            lbl.setMinimumHeight(30)
            row.addWidget(lbl, 1)
            row.addStretch()
            tog = ToggleSwitch(checked=checked)
            tog.setAccessibleName(lbl.text())
            if callback:
                tog.toggled_signal.connect(callback)
            self.toggles[label] = tog  # کلید همیشه فارسی می‌ماند (برای lookupهای داخلی کد)
            row.addWidget(tog, 0, Qt.AlignmentFlag.AlignVCenter)
            lay.addLayout(row)
            if i < len(options) - 1:
                sep = QFrame()
                sep.setFixedHeight(1)
                sep.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
                lay.addWidget(sep)

from PyQt6.QtWidgets import QPushButton, QGridLayout
from ui_utils import make_scroll_area
from ui_kit import ghost_button, PageHeader
import theme


class SettingsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        prefs = backend.load_settings()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4,4,4,4)
        layout.addWidget(PageHeader("تنظیمات", "تغییرها روی همین دستگاه ذخیره می‌شوند.", "gear"))
        body = QWidget()
        layout.addWidget(make_scroll_area(body))
        column = QVBoxLayout(body)
        column.setSpacing(14)
        panel = card_frame()
        grid = QGridLayout(panel)
        grid.setContentsMargins(18,16,18,18)
        grid.setSpacing(10)
        grid.addWidget(rlabel("رنگ و ظاهر",14,COLORS["primary_text"],QFont.Weight.Bold),0,0,1,3)
        for i,(key,name) in enumerate(zip(theme.THEMES,["اقیانوس","زنبق","کهربا","برف","یشم","لیمو"])):
            colors = theme.THEMES[key]
            current = key == theme.ACTIVE_THEME_NAME
            button = QPushButton(("✓   " if current else "●   ")+name)
            button.setFixedHeight(56)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            edge = colors["primary_lime"] if current else COLORS["border_hover"]
            button.setStyleSheet(f"""
                QPushButton {{color:{colors['primary_lime']};font-size:14px;font-weight:700;
                border:2px solid {edge};border-radius:12px;
                background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {colors['background']},stop:1 {colors['card_background_elevated']});}}
                QPushButton:hover {{border-color:{colors['primary_lime']};}}
            """)
            if not current:
                button.clicked.connect(lambda _, k=key: apply_theme_live(k))
            grid.addWidget(button,1+i//3,i%3)
        column.addWidget(panel)

        options = card_frame()
        rows = QVBoxLayout(options)
        rows.setContentsMargins(18,14,18,14)
        rows.setSpacing(12)
        def choose(title,key,values,default):
            row = QHBoxLayout()
            row.addWidget(rlabel(title,12,COLORS["secondary_text"]))
            row.addStretch()
            chips = []
            def save(value):
                if backend.save_settings(**{key:value}) is None:
                    for chip, v in chips:
                        chip.setChecked(v == prefs.get(key, default))
                    QMessageBox.warning(self, "خطا", "تنظیمات ذخیره نشد. فایل settings.json را بررسی کنید.")
                    return
                prefs[key] = value
                for chip,v in chips:
                    chip.setChecked(v == value)
                if key == "auto_seconds":
                    AUTO_ENGINE.timer.setInterval(value*1000)
            for label,v in values:
                chip = FilterChip(label,prefs.get(key,default)==v)
                chips.append((chip,v))
                chip.clicked.connect(lambda _,value=v:save(value))
                row.addWidget(chip)
            rows.addLayout(row)
        choose("مقیاس پس از اجرای مجدد","ui_scale",[(str(n)+"%",n/100) for n in (80,90,100,110,125)],1)
        choose("زبان پس از اجرای مجدد","language",[("فارسی","fa"),("English (beta)","en")],"fa")
        choose("فاصلهٔ سنجش خودکار","auto_seconds",[("۳۰ ثانیه",30),("۱ دقیقه",60),("۵ دقیقه",300)],60)
        choose("نگهداری آمار اتصال","retention_days",[(f"{n} روز",n) for n in (7,14,30)],7)
        column.addWidget(options)
        def toggle(title,key,default):
            def save(checked):
                if backend.save_settings(**{key:checked}) is None:
                    section = general if title in general.toggles else network
                    section.toggles[title].setChecked(not checked)
                    QMessageBox.warning(self, "خطا", "تنظیمات ذخیره نشد. فایل settings.json را بررسی کنید.")
            return title, prefs.get(key, default), save
        def startup(on):
            if (backend.add_to_startup if on else backend.remove_from_startup)():
                backend.save_settings(auto_launch=on)
            else:
                general.toggles["اجرا با ویندوز"].setChecked(not on)
                QMessageBox.warning(self,"خطا","تنظیم اجرای خودکار ذخیره نشد.")
        general = SettingsSection("gear","رفتار برنامه",[
            ("اجرا با ویندوز",prefs.get("auto_launch",False),startup),
            toggle("ادامه در پس‌زمینه پس از بستن","system_tray",True),
            toggle("درخواست دسترسی مدیر هنگام اجرا","always_run_as_admin",False),
            toggle("میان‌برهای سراسری پس از اجرای مجدد","hotkeys",True)])
        network = SettingsSection("server","شبکه و اعلان‌ها",[
            ("انتخاب خودکار DNS",AUTO_ENGINE.enabled,AUTO_ENGINE.set_enabled),
            toggle("اعلان‌های سیستم","notifications",True),
            toggle("هشدار افت کیفیت","quality_warning",True),
            toggle("دریافت IP عمومی در تب کارت شبکه","lookup_public",False),
            toggle("ذخیرهٔ تاریخچهٔ پینگ","record_stats",True)])
        AUTO_ENGINE.enabled_changed.connect(network.toggles["انتخاب خودکار DNS"].setChecked)
        column.addWidget(ResponsiveRow([(general,1),(network,1)],breakpoint_width=710,spacing=12))
        actions = QHBoxLayout()
        folder = ghost_button("پوشهٔ داده‌ها")
        folder.clicked.connect(lambda:os.startfile(backend.app_data_dir()))
        actions.addWidget(folder)
        self.undo = ghost_button("بازیابی DNS قبلی",icon="history")
        self.undo.clicked.connect(self.restore)
        actions.addWidget(self.undo)
        reset = ghost_button("بازنشانی تنظیمات")
        reset.clicked.connect(self.reset)
        actions.addWidget(reset)
        actions.addStretch()
        column.addLayout(actions)
        from page_support import links_card
        column.addWidget(links_card())
        column.addStretch()

    def restore(self):
        from tasks import run_task
        adapter = backend.get_default_adapter()
        previous = backend.previous_dns(adapter)
        if not isinstance(previous,list):
            QMessageBox.information(self,"بازیابی","هنوز نسخهٔ پشتیبان برای این کارت ثبت نشده است.")
            return
        target = "  •  ".join(previous) or "DHCP"
        if QMessageBox.question(self,"بازیابی",f"{adapter}\n{target}\nانتخاب خودکار خاموش و این تنظیم اعمال شود؟") != QMessageBox.StandardButton.Yes:
            return
        AUTO_ENGINE.set_enabled(False)
        self.undo.setEnabled(False)
        run_task(self,backend.restore_dns,adapter,previous,on_done=self.restored,
                 on_error=lambda msg:self.restored((False,msg)))

    def restored(self,result):
        from services import CONNECTION_MONITOR
        self.undo.setEnabled(True)
        CONNECTION_MONITOR.check()
        ok,msg=result
        QMessageBox.information(self,"بازیابی","DNS بازیابی شد." if ok else msg)

    def reset(self):
        if QMessageBox.question(self,"بازنشانی","تنظیمات پیش‌فرض شوند؟ سرورهای سفارشی و آمار حفظ می‌شوند.") == QMessageBox.StandardButton.Yes:
            AUTO_ENGINE.set_enabled(False)
            AUTO_ENGINE.set_category("all")
            backend.remove_from_startup()
            backend.reset_settings()
            refresh_dns_data()
            apply_theme_live("dark")
