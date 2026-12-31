#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""کارت‌های مرتبط با DNS در داشبورد: DNSCard، AddDNSCard، منتخب‌ها، ویرایش شورتکات، QuickShortcutCard."""

from i18n import tr, ui_direction

from PyQt6.QtWidgets import (
    QSizePolicy, QDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget
)

from PyQt6.QtCore import (
    QTimer, Qt, pyqtSignal
)

from PyQt6.QtGui import (
    QColor, QCursor, QFont
)

import dns_backend as backend

from theme import COLORS
import ui_utils
from ui_utils import add_shadow, animate_number_text, ltr_label, pick_font, qc, right_hug, rlabel, style_combobox, StyledComboBox
from widgets_basic import AvatarBadge, Icon, SparklineWidget
from signals import GLOBAL_SIGNALS
from workers import DNSApplyWorker, PingWorker
from dns_data import DNS_DATA
from services import DNS_SERVICE
from buttons import IconButton, PillButton



class DNSCard(QFrame):
    connected = pyqtSignal(dict)

    def __init__(self, dns, active=False, parent=None):
        super().__init__(parent)
        self.dns = dns
        self.active = active
        self.setFixedSize(166, 134)
        self._apply_style()
        self._build()

    def _apply_style(self):
        obj = "dnscard_active" if self.active else "dnscard"
        self.setObjectName(obj)
        if self.active:
            self.setStyleSheet(f"""
                QFrame#dnscard_active {{
                    background-color: {COLORS['accent_soft']};
                    border: 1.5px solid {COLORS['accent_border']};
                    border-radius: 14px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QFrame#dnscard {{
                    background-color: {COLORS['inner_card_background']};
                    border: 1px solid {COLORS['border']};
                    border-radius: 14px;
                }}
                QFrame#dnscard:hover {{
                    background-color: {COLORS['card_background_elevated']};
                    border: 1px solid {COLORS['border_hover']};
                }}
            """)

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 7, 10, 7)
        lay.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(8)
        avatar = AvatarBadge(self.dns["icon"], self.dns["color"], 28)
        top.addWidget(avatar, 0, Qt.AlignmentFlag.AlignVCenter)
        name_col = QVBoxLayout()
        name_col.setSpacing(0)
        name = QLabel(self.dns["name"])
        name.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 11.5px; font-weight: 700; background: transparent;")
        cat = QLabel(self.dns["category"])
        cat.setStyleSheet(f"color: {self.dns['color']}; font-size: 10px; font-weight: 600; background: transparent;")
        name_col.addWidget(name)
        name_col.addWidget(cat)
        top.addLayout(name_col, 1)
        self.star = Icon("star", 13, COLORS["warning"] if self.active else COLORS["muted_text"], filled=self.active)
        top.addWidget(self.star, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(top)

        prow = QHBoxLayout()
        self.pv = ltr_label("— ms", 12, COLORS["primary_text"], QFont.Weight.Bold)
        prow.addWidget(self.pv)
        prow.addStretch()
        self.qv = QLabel(tr("در حال سنجش"))
        self.qv.setStyleSheet(
            f"color: {COLORS['secondary_text']}; font-size: 9.5px; font-weight: 600; "
            f"background-color: {COLORS['hover_subtle']}; border-radius: 5px; padding: 1px 6px;")
        prow.addWidget(self.qv)
        lay.addLayout(prow)

        spark = SparklineWidget(self.dns["color"])
        spark.setFixedHeight(18)
        lay.addWidget(spark)
        self.spark = spark

        self._history_key = self.dns.get("key") or self.dns.get("name", "")
        _persisted = backend.load_ping_history(self._history_key)
        if _persisted:
            self.spark.set_data(([0.0] * 30 + _persisted)[-30:])

        QTimer.singleShot(60 + hash(self.dns.get("name", "")) % 350, self.refresh_ping)

        self.btn = PillButton(
            tr('متصل ✓') if self.active else tr('اتصال'),
            COLORS["accent_soft"] if self.active else COLORS["card_background"],
            COLORS["accent_border"] if self.active else COLORS["border"],
            COLORS["primary_lime"] if self.active else COLORS["primary_text"],
            COLORS["accent_soft"] if self.active else COLORS["hover_subtle"],
            h=28)
        self.btn.clicked.connect(self._on_btn_clicked)
        lay.addWidget(self.btn)

    def _on_btn_clicked(self):
        # وقتی این DNS همین الان متصل است، کلیک روی «متصل ✓» نباید دوباره
        # همان درخواستِ اتصال (و netsh) را از نو اجرا کند — هم بی‌فایده است
        # و هم دقیقاً همان کاری بود که باعث خطای گاه‌به‌گاه netsh می‌شد.
        if self.active:
            return
        self.connected.emit(self.dns)

    def refresh_ping(self):
        self.qv.setText(tr('در حال سنجش'))
        self.qv.setStyleSheet(f"color: {COLORS['secondary_text']}; font-size: 10px;")
        self._ping_worker = PingWorker(self.dns.get("primary", "1.1.1.1"))
        self._ping_worker.finished_ping.connect(self._on_ping_result)
        self._ping_worker.start()

    def _on_ping_result(self, value):
        if value is None:
            self.pv.setText("— ms")
            self.qv.setText(tr('بی‌پاسخ'))
            self.qv.setStyleSheet(f"color: {COLORS['danger']}; font-size: 10px;")
            return
        quality = tr('عالی') if value < 30 else (tr('متوسط') if value < 80 else tr('ضعیف'))
        color = COLORS["primary_lime"] if quality == tr('عالی') else (
            COLORS["warning"] if quality == tr('متوسط') else COLORS["danger"])
        self.qv.setText(quality)
        self.qv.setStyleSheet(f"color: {color}; font-size: 10px;")
        animate_number_text(self.pv, value, " ms")
        self.spark.push(min(value, 200) / 100)
        backend.save_ping_history(self._history_key, self.spark.data)
        backend.record_ping_sample(self.dns.get("key"), self.dns.get("name", ""), value)

    def set_active(self, active):
        if active == self.active:
            return
        self.active = active
        self._apply_style()
        if hasattr(self, "star"):
            self.star.filled = active
            self.star.set_color(COLORS["warning"] if active else COLORS["muted_text"])
        self.btn.setText(tr('متصل ✓') if active else tr('اتصال'))
        self.btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS['accent_soft'] if active else COLORS['card_background']};
                border: 1px solid {COLORS['accent_border'] if active else COLORS['border']};
                border-radius: 9px;
                color: {COLORS['primary_lime'] if active else COLORS['primary_text']};
                font-family: '{ui_utils.FONT_FAMILY}'; font-size: 12px; font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: {COLORS['accent_soft'] if active else COLORS['hover_subtle']};
                border: 1px solid {COLORS['border_hover']};
            }}
        """)

class AddDNSCard(QFrame):
    clicked_signal = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(166, 134)
        self.setObjectName("addcard")
        self.setStyleSheet(f"""
            QFrame#addcard {{
                background: transparent;
                border: 1.5px dashed {COLORS['border_hover']};
                border-radius: 14px;
            }}
            QFrame#addcard:hover {{
                border: 1.5px dashed {COLORS['primary_lime']};
                background-color: {COLORS['accent_soft']};
            }}
        """)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setSpacing(8)
        plus_wrap = QFrame()
        plus_wrap.setFixedSize(36, 36)
        plus_wrap.setStyleSheet(f"background-color: {COLORS['hover_subtle']}; border-radius: 18px; border: none;")
        pw_lay = QVBoxLayout(plus_wrap)
        pw_lay.setContentsMargins(0, 0, 0, 0)
        pw_lay.addWidget(Icon("plus", 18, COLORS["secondary_text"]), 0, Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(plus_wrap, 0, Qt.AlignmentFlag.AlignCenter)
        txt = QLabel(tr("افزودن به منتخب‌ها"))
        txt.setStyleSheet(f"color: {COLORS['secondary_text']}; font-size: 11px; font-weight: 600; background: transparent;")
        txt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        txt.setWordWrap(True)
        txt.setFixedWidth(130)
        lay.addWidget(txt, 0, Qt.AlignmentFlag.AlignCenter)

    def mousePressEvent(self, e):
        self.clicked_signal.emit()

class FavoriteDNSSection(QFrame):
    dns_selected = pyqtSignal(dict)

    VISIBLE = 2
    manage_requested = pyqtSignal()
    CARD_W = 166
    CARD_SPACING = 12
    ADD_SLOT = "__add__"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 8, 14, 8)
        outer.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(Icon("star", 16, COLORS["warning"], filled=True))
        title = QLabel(tr("سرورهای منتخب DNS"))
        title.setFont(pick_font(14, QFont.Weight.DemiBold))
        title.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 14px; font-weight: 700; background: transparent;")
        header.addWidget(title)
        header.addStretch()
        self.count_lbl = QLabel()
        self.count_lbl.setStyleSheet(
            f"color: {COLORS['secondary_text']}; font-size: 10.5px; font-weight: 600; "
            f"background-color: {COLORS['hover_subtle']}; border-radius: 6px; padding: 2px 9px;")
        header.addWidget(self.count_lbl)
        self.refresh_all_btn = IconButton("refresh", size=30, color=COLORS["secondary_text"],
                                           hover_bg=COLORS["hover_subtle"])
        self.refresh_all_btn.setToolTip(tr('بروزرسانی پینگ همه'))
        self.refresh_all_btn.clicked.connect(self._refresh_all_pings)
        header.addWidget(self.refresh_all_btn)
        manage = PillButton(tr('مدیریت'), COLORS["hover_subtle"], COLORS["border"],
                             COLORS["secondary_text"], COLORS["card_background_elevated"], w=92, h=30, icon="manage")
        manage.clicked.connect(self.manage_requested)
        header.addWidget(manage)
        outer.addLayout(header)

        carousel_row = QHBoxLayout()
        carousel_row.setSpacing(10)

        self.btn_right = IconButton("chevron_right", size=32, color=COLORS["secondary_text"],
                                     hover_bg=COLORS["accent_soft"])
        self.btn_left = IconButton("chevron_left", size=32, color=COLORS["secondary_text"],
                                    hover_bg=COLORS["accent_soft"])
        self.btn_right.setToolTip(tr('موارد قبلی'))
        self.btn_left.setToolTip(tr('موارد بعدی'))

        self.viewport = QWidget()
        self.viewport.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.viewport.setFixedHeight(138)
        self.viewport_row = QHBoxLayout(self.viewport)
        self.viewport_row.setContentsMargins(0, 2, 0, 2)
        self.viewport_row.setSpacing(12)

        carousel_row.addWidget(self.btn_right, 0, Qt.AlignmentFlag.AlignVCenter)
        carousel_row.addWidget(self.viewport, 1)
        carousel_row.addWidget(self.btn_left, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addLayout(carousel_row, 1)

        # all favorite DNS entries + one trailing "add" tile, browsed 1-at-a-time
        self.slots = list(DNS_DATA) + [self.ADD_SLOT]
        self.start_index = 0

        self.btn_right.clicked.connect(self._go_prev)
        self.btn_left.clicked.connect(self._go_next)

        GLOBAL_SIGNALS.favorites_changed.connect(self.reload_favorites)
        self._render()
        QTimer.singleShot(0, self._recalc_visible)

        # هماهنگیِ هایلایتِ کارتِ «فعال» با وضعیت واقعیِ اتصال — از هر مسیری
        # (منتخب‌ها، کاتالوگ، شورتکات، DNS، پایشگرِ دوره‌ای). به‌جای بازساختِ
        # کاملِ کارت‌ها (که چارت‌ها را ریست/صاف می‌کرد)، فقط استایلِ فعال/غیرفعال
        # به‌روزرسانی می‌شود.
        GLOBAL_SIGNALS.dns_connected.connect(self._update_active_states)
        GLOBAL_SIGNALS.connection_state_changed.connect(self._update_active_states)

        # پینگ خودکار پس‌زمینه هر ۲۰ ثانیه، فقط برای کارت‌هایی که هم‌اکنون به
        # کاربر نمایش داده می‌شوند (نه کل لیست) — با کمی افست نسبت به تایمر
        # DNS متصل (۱۰ ثانیه) تا فشار شبکه هم‌زمان نشود.
        self._auto_refresh_timer = QTimer(self)
        self._auto_refresh_timer.timeout.connect(self._refresh_all_pings)
        self._auto_refresh_timer.start(20000)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QTimer.singleShot(0, self._recalc_visible)

    def _recalc_visible(self):
        """تعداد کارت‌های قابل‌نمایش را واقعاً بر اساس عرض فعلی پنجره حساب می‌کند
        (فول‌اسکرین = کارت بیشتر، پنجره‌ی کوچک = کارت کمتر)."""
        avail = self.viewport.width()
        if avail <= 0:
            return
        unit = self.CARD_W + self.CARD_SPACING
        count = max(2, min(len(self.slots), avail // unit))
        if count != self.VISIBLE:
            self.VISIBLE = count
            self.start_index = min(self.start_index, self._max_start())
            self._render()

    def reload_favorites(self):
        self.slots = list(DNS_DATA) + [self.ADD_SLOT]
        self.start_index = min(self.start_index, self._max_start())
        self._render()

    def _max_start(self):
        return max(0, len(self.slots) - self.VISIBLE)

    def _go_prev(self):
        if self.start_index > 0:
            self.start_index -= 1
            self._render()

    def _go_next(self):
        if self.start_index < self._max_start():
            self.start_index += 1
            self._render()

    def _render(self):
        while self.viewport_row.count():
            item = self.viewport_row.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

        self.viewport_row.addStretch()
        visible = self.slots[self.start_index:self.start_index + self.VISIBLE]
        self._cards = []
        for slot in visible:
            if slot == self.ADD_SLOT:
                tile = AddDNSCard()
                tile.clicked_signal.connect(self.manage_requested)
            else:
                active = slot["name"] == DNS_SERVICE.connected_name
                tile = DNSCard(slot, active=active)
                tile.connected.connect(self._on_select)
                self._cards.append(tile)
            self.viewport_row.addWidget(tile)
        self.viewport_row.addStretch()

        self.btn_right.setEnabled(self.start_index > 0)
        self.btn_left.setEnabled(self.start_index < self._max_start())
        total_dns = len(self.slots) - 1
        self.count_lbl.setText(tr('{} سرور منتخب').format(total_dns))

    def _update_active_states(self, *args):
        """فقط هایلایتِ فعال/غیرفعالِ کارت‌های موجود را با DNS متصلِ فعلی هماهنگ
        می‌کند — بدون بازساختِ کارت‌ها، تا چارت‌های پینگ ریست/صاف نشوند."""
        active_name = DNS_SERVICE.connected_name if DNS_SERVICE.state == "connected" else None
        for card in getattr(self, "_cards", []):
            card.set_active(card.dns["name"] == active_name)

    def _refresh_all_pings(self):
        for i, card in enumerate(self._cards):
            QTimer.singleShot(i * 120, card.refresh_ping)  # کمی پخش‌شده تا فشار شبکه یک‌جا نباشد

    def _on_select(self, dns):
        # اتصال واقعی: ابتدا netsh را روی یک ترد پس‌زمینه اجرا می‌کنیم تا UI فریز نشود
        DNS_SERVICE.state = "connecting"
        self._apply_worker = DNSApplyWorker(dns)
        self._apply_worker.finished_apply.connect(self._on_apply_finished)
        self._apply_worker.start()

    def _on_apply_finished(self, ok, err, dns):
        if ok:
            DNS_SERVICE.set_connected(dns["name"])
            GLOBAL_SIGNALS.dns_connected.emit(dns)
        else:
            DNS_SERVICE.state = "connected" if DNS_SERVICE.connected_name else "disconnected"
            QMessageBox.warning(self, tr('خطا در اتصال DNS'),
                                 err or tr('اعمال DNS ناموفق بود. برنامه را با دسترسی ادمین اجرا کنید.'))
        self._update_active_states()
        if ok:
            self.dns_selected.emit(dns)

class ShortcutEditDialog(QDialog):
    """دیالوگ زیبا برای تعیین اینکه هر شورتکات سراسری (Shift+Alt+1/2/3) به کدام DNS وصل شود."""
    COMBOS = ["Shift + Alt + 1", "Shift + Alt + 2", "Shift + Alt + 3"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(380, 360)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        card = QFrame()
        card.setObjectName("shortcut_dialog")
        card.setStyleSheet(f"""
            QFrame#shortcut_dialog {{
                background-color: {COLORS['card_background']};
                border: 1px solid {COLORS['border_hover']};
                border-radius: 16px;
            }}
        """)
        # بلورِ کوچک‌تر = رسمِ سبک‌تر هنگام اسکرولِ داشبورد (هزینه‌ی بلور با
        # مربعِ شعاع بالا می‌رود) و تفاوت دیداری‌اش عملاً نامحسوس است.
        add_shadow(card, blur=20, dy=6, color=QColor(0, 0, 0, 170))
        outer.addWidget(card)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(22, 20, 22, 20)
        lay.setSpacing(14)

        title = rlabel(tr('تنظیم شورتکات‌های سراسری'), 14, COLORS["primary_text"], QFont.Weight.Bold)
        lay.addLayout(right_hug(title))
        desc = rlabel(tr('هر شورتکات را در هر جای ویندوز فشار دهید تا فوراً به همان DNS وصل شوید.'),
                      10, COLORS["muted_text"], wrap=True)
        lay.addWidget(desc)

        settings = backend.load_settings()
        catalog_items = backend.catalog_as_list()
        self.combos = []
        for i, combo_label in enumerate(self.COMBOS, start=1):
            row = QVBoxLayout()
            row.setSpacing(4)
            row.addLayout(right_hug(ltr_label(combo_label, 10, COLORS["cyan"], QFont.Weight.DemiBold, family="Consolas")))
            box = StyledComboBox()
            box.setLayoutDirection(ui_direction())
            style_combobox(box, COLORS["cyan"], height=36)
            box.addItem(tr('(غیرفعال)'), None)
            current_key = settings.get(f"shortcut_{i}")
            select_idx = 0
            for j, item in enumerate(catalog_items, start=1):
                box.addItem(item["name"], item["key"])
                if item["key"] == current_key:
                    select_idx = j
            box.setCurrentIndex(select_idx)
            row.addWidget(box)
            lay.addLayout(row)
            self.combos.append(box)

        lay.addStretch()
        save_btn = PillButton(tr('ذخیره و فعال‌سازی'), COLORS["primary_lime"], COLORS["primary_lime"],
                               COLORS["accent_text_on"], COLORS["lime_dark"], h=38)
        save_btn.clicked.connect(self._save)
        lay.addWidget(save_btn)
        cancel_btn = PillButton(tr('انصراف'), COLORS["hover_subtle"], COLORS["border"],
                                 COLORS["secondary_text"], COLORS["card_background_elevated"], h=34)
        cancel_btn.clicked.connect(self.reject)
        lay.addWidget(cancel_btn)

    def _save(self):
        values = {}
        for i, box in enumerate(self.combos, start=1):
            values[f"shortcut_{i}"] = box.currentData()
        backend.save_settings(**values)
        backend.clear_hotkeys()
        GLOBAL_SIGNALS.shortcuts_changed.emit()
        self.accept()

class QuickShortcutCard(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(8)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_row.addWidget(Icon("bolt", 16, COLORS["cyan"]))
        title = QLabel(tr("میانبرهای سریع"))
        title.setFont(pick_font(13, QFont.Weight.DemiBold))
        title.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 13.5px; font-weight: 700; background: transparent;")
        title_row.addWidget(title)
        title_row.addStretch()
        outer.addLayout(title_row)

        self.rows_lay = QVBoxLayout()
        self.rows_lay.setSpacing(8)
        outer.addLayout(self.rows_lay, 1)
        self.edit_btn = PillButton(tr('تنظیم شورتکات‌ها'), COLORS["hover_subtle"], COLORS["border"],
                                    COLORS["primary_text"], COLORS["card_background_elevated"], h=34, icon="key")
        self.edit_btn.clicked.connect(self._open_editor)
        outer.addWidget(self.edit_btn)

        self._render()
        GLOBAL_SIGNALS.shortcuts_changed.connect(self._render)

    def _render(self):
        while self.rows_lay.count():
            item = self.rows_lay.takeAt(0)
            w = item.widget()
            lay_item = item.layout()
            if w:
                w.setParent(None)
                w.deleteLater()
            elif lay_item is not None:
                while lay_item.count():
                    sub = lay_item.takeAt(0)
                    sw = sub.widget()
                    if sw:
                        sw.setParent(None)
                        sw.deleteLater()

        settings = backend.load_settings()
        combos = ["Shift + Alt + 1", "Shift + Alt + 2", "Shift + Alt + 3"]
        active_rows = []
        for i, combo_label in enumerate(combos, start=1):
            key = settings.get(f"shortcut_{i}")
            info = backend.DNS_CATALOG.get(key)
            active_rows.append((i, combo_label, info))

        any_active = any(info for _i, _c, info in active_rows)
        if not any_active:
            empty_box = QFrame()
            empty_box.setStyleSheet(f"""
                QFrame {{
                    background-color: {COLORS['inner_card_background']};
                    border: 1px dashed {COLORS['border']};
                    border-radius: 12px;
                }}
            """)
            eb_lay = QVBoxLayout(empty_box)
            eb_lay.setContentsMargins(14, 14, 14, 14)
            eb_lay.setSpacing(8)
            eb_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

            ic_wrap = QFrame()
            ic_wrap.setFixedSize(38, 38)
            ic_wrap.setStyleSheet(f"background-color: {qc(COLORS['cyan'], 22).name(QColor.NameFormat.HexArgb)}; border-radius: 11px; border: none;")
            iw_lay = QVBoxLayout(ic_wrap)
            iw_lay.setContentsMargins(0, 0, 0, 0)
            iw_lay.addWidget(Icon("key", 18, COLORS["cyan"]), 0, Qt.AlignmentFlag.AlignCenter)
            eb_lay.addWidget(ic_wrap, 0, Qt.AlignmentFlag.AlignCenter)

            empty = QLabel(tr("هنوز کلید میانبری تعریف نشده"))
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 11.5px; font-weight: 600; background: transparent; border: none;")
            eb_lay.addWidget(empty)

            hint = QLabel(tr("با Shift+Alt+1..3 در کل ویندوز DNS را عوض کنید"))
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hint.setWordWrap(True)
            hint.setStyleSheet(f"color: {COLORS['muted_text']}; font-size: 10.5px; background: transparent; border: none;")
            eb_lay.addWidget(hint)
            self.rows_lay.addWidget(empty_box, 1)
            return

        shown = [r for r in active_rows if r[2]]
        for idx, (i, combo_label, info) in enumerate(shown):
            self.rows_lay.addLayout(self._row(i, combo_label, info))
            if idx < len(shown) - 1:
                sep = QFrame()
                sep.setFixedHeight(1)
                sep.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
                self.rows_lay.addWidget(sep)

    def _row(self, i, combo_label, info):
        row = QHBoxLayout()
        row.setSpacing(8)
        # In RTL: DNS name and icon sit at the right edge
        row.addWidget(Icon(info["icon"], 14, info["color"]))
        name = QLabel(info["name"])
        name.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 11.5px; font-weight: 600;")
        row.addWidget(name)
        row.addStretch()
        # Key combo and number badge sit at the left edge
        key = ltr_label(combo_label, 10, COLORS["secondary_text"], family="Consolas")
        key.setStyleSheet(f"""
            color: {COLORS['secondary_text']}; font-size: 10px; font-weight: 600;
            background-color: {COLORS['hover_subtle']};
            border: 1px solid {COLORS['border']};
            border-radius: 6px; padding: 2px 7px;
        """)
        row.addWidget(key)
        badge = QLabel(str(i))
        badge.setFixedSize(18, 18)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(f"""
            background-color: {qc(info['color'], 28).name(QColor.NameFormat.HexArgb)};
            color: {info['color']}; border-radius: 5px; font-size: 10px; font-weight: 700;
        """)
        row.addWidget(badge)
        return row

    def _open_editor(self):
        dlg = ShortcutEditDialog(self)
        dlg.exec()
