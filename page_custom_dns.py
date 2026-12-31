#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صفحه‌ی «DNS دستی» (افزودن/مدیریت DNS سفارشی کاربر)."""

from i18n import tr, ui_direction, leading_edge

import ipaddress

from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QSizePolicy, QVBoxLayout, QWidget
)

from PyQt6.QtCore import (
    Qt
)

from PyQt6.QtGui import (
    QColor, QFont
)

import dns_backend as backend

from theme import COLORS
from ui_utils import add_shadow, card_frame, inner_card_frame, ltr_label, qc, right_hug, rlabel, style_combobox, StyledComboBox
from widgets_basic import AvatarBadge, Icon, ResponsiveRow
from signals import GLOBAL_SIGNALS
from workers import DNSApplyWorker, PingWorker
from services import DNS_SERVICE
from buttons import IconButton, PillButton
from dashboard_page import SimplePageHeader
from ui_kit import toast



def _is_valid_ipv4(text):
    try:
        ipaddress.IPv4Address(str(text).strip())
        return True
    except ValueError:
        return False

class CustomDNSPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(14)
        outer.addLayout(SimplePageHeader(tr('افزودن DNS دستی'), tr('یک سرور DNS سفارشی اضافه کنید یا موارد قبلی را مدیریت کنید')))

        # ---- right (first-added): the add-DNS form ----
        card = card_frame()
        card.setMinimumWidth(320)
        card.setMaximumWidth(600)
        card.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)
        add_shadow(card)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 18, 20, 20)
        lay.setSpacing(12)

        form_title = QHBoxLayout()
        form_title.setSpacing(6)
        form_title.addWidget(Icon("plus", 14, COLORS["primary_lime"]))
        form_title.addWidget(rlabel(tr('افزودن DNS سفارشی'), 13, COLORS["primary_text"], QFont.Weight.DemiBold))
        form_title.addStretch()
        lay.addLayout(form_title)

        sep0 = QFrame()
        sep0.setFixedHeight(1)
        sep0.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
        lay.addWidget(sep0)
        lay.addSpacing(2)

        def field(label_text, placeholder, ltr=False):
            block = QVBoxLayout()
            block.setSpacing(6)
            block.addLayout(right_hug(rlabel(label_text, 11, COLORS["secondary_text"])))
            e = QLineEdit()
            e.setPlaceholderText(placeholder)
            e.setFixedHeight(38)
            e.setAccessibleName(label_text)
            if ltr:
                e.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            else:
                e.setLayoutDirection(ui_direction())
                e.setAlignment(leading_edge())
            e.setStyleSheet(f"""
                QLineEdit {{ background-color: {COLORS['input_background']}; border: 1px solid {COLORS['border']};
                    border-radius: 9px; padding: 0 12px; color: {COLORS['primary_text']}; font-size: 12px; }}
                QLineEdit:focus {{ border: 1px solid {COLORS['cyan']}; }}
            """)
            block.addWidget(e)
            lay.addLayout(block)
            return e

        self.name_edit = field(tr('نام سرور'), tr('مثلاً DNS شخصی من'))
        self.dns1_edit = field(tr('آدرس IP اول (Primary)'), "8.8.8.8", ltr=True)
        self.dns2_edit = field(tr('آدرس IP دوم (Secondary)'), "8.8.4.4", ltr=True)

        self.name_edit.setMaxLength(64)
        proto_block = QVBoxLayout()
        proto_block.setSpacing(6)
        proto_block.addLayout(right_hug(rlabel(tr('پروتکل'), 11, COLORS["secondary_text"])))
        proto_combo = StyledComboBox()
        proto_combo.addItems(["Plain / UDP"])
        proto_combo.setLayoutDirection(ui_direction())
        style_combobox(proto_combo, COLORS["cyan"])
        proto_block.addWidget(proto_combo)
        lay.addLayout(proto_block)
        self.proto_combo = proto_combo

        self.save_btn = PillButton(tr('ذخیره و اتصال'), COLORS["primary_lime"], COLORS["primary_lime"],
                                    COLORS["accent_text_on"], COLORS["lime_dark"], h=40)
        self.save_btn.clicked.connect(self._save_and_connect)
        lay.addWidget(self.save_btn)

        from ui_kit import ghost_button
        store = ghost_button(tr('فقط ذخیره'), height=36)
        self.store_btn = store
        store.clicked.connect(lambda: self._save_and_connect(connect=False))
        lay.addWidget(store)

        # ---- left: saved custom DNS list + tips ----
        left_col = QVBoxLayout()
        left_col.setSpacing(14)

        saved_card = card_frame()
        add_shadow(saved_card)
        s_lay = QVBoxLayout(saved_card)
        s_lay.setContentsMargins(16, 14, 16, 14)
        s_lay.setSpacing(12)
        s_title = QHBoxLayout()
        s_title.setSpacing(6)
        s_title.addWidget(Icon("history", 14, COLORS["secondary_text"]))
        s_title.addWidget(rlabel(tr('سرورهای سفارشی ذخیره‌شده'), 13, COLORS["primary_text"], QFont.Weight.DemiBold))
        s_title.addStretch()
        s_lay.addLayout(s_title)

        self.s_lay = s_lay
        self.empty_lbl = QLabel(tr("هنوز DNS سفارشی‌ای ذخیره نکرده‌اید."))
        self.empty_lbl.setStyleSheet(f"color: {COLORS['muted_text']}; font-size: 11px;")
        self.empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._active = DNS_SERVICE.initial_item
        self._render_saved()
        GLOBAL_SIGNALS.dns_connected.connect(self._sync)
        GLOBAL_SIGNALS.connection_state_changed.connect(self._sync)
        left_col.addWidget(saved_card, 0, Qt.AlignmentFlag.AlignTop)

        tips_card = inner_card_frame()
        t_lay = QVBoxLayout(tips_card)
        t_lay.setContentsMargins(16, 14, 16, 14)
        t_lay.setSpacing(10)
        t_title = QHBoxLayout()
        t_title.setSpacing(6)
        t_title.addWidget(Icon("info", 14, COLORS["cyan"]))
        t_title.addWidget(rlabel(tr('راهنمای سریع'), 12, COLORS["primary_text"], QFont.Weight.DemiBold))
        t_title.addStretch()
        t_lay.addLayout(t_title)
        for tip in [
            tr('آی‌پی‌ها را دقیق و بدون فاصله وارد کنید.'),
            tr('این صفحه فقط DNS معمولی IPv4 را تنظیم می‌کند.'),
            tr('با ذخیرهٔ تنها، تنظیمات شبکه تغییر نمی‌کند.'),
        ]:
            tip_row = QHBoxLayout()
            tip_row.setSpacing(6)
            tip_row.addWidget(Icon("dot", 8, COLORS["cyan"]), 0, Qt.AlignmentFlag.AlignTop)
            tip_lbl = rlabel(tip, 11, COLORS["secondary_text"], wrap=True)
            tip_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            tip_row.addWidget(tip_lbl, 1)
            t_lay.addLayout(tip_row)
        left_col.addWidget(tips_card, 0, Qt.AlignmentFlag.AlignTop)
        left_col.addStretch()

        left_w = QWidget()
        left_w.setLayout(left_col)
        columns_row = ResponsiveRow([(card, 1), (left_w, 1)], breakpoint_width=705, spacing=16)
        # AlignTop عمدی: بدون آن، چون این ردیف با stretch=1 کل ارتفاع باقی‌مانده
        # را اشغال می‌کند، QHBoxLayout داخلیِ ResponsiveRow کارتِ با ارتفاعِ ثابت
        # (Fixed/Maximum) را عمودی وسط‌چین می‌کرد و یک فاصله‌ی خالیِ نامتقارن
        # بالای کارت «افزودن DNS سفارشی» می‌ماند. حالا کل ردیف از همان بالای
        # صفحه (زیر هدر) شروع می‌شود.
        outer.addWidget(columns_row, 0, Qt.AlignmentFlag.AlignTop)
        outer.addStretch(1)

    # ---- منطق واقعی: ذخیره + اعمال DNS سفارشی با netsh ----
    def _render_saved(self):
        while self.s_lay.count() > 1:  # ردیف عنوان (index 0) را نگه دار
            item = self.s_lay.takeAt(1)
            w = item.widget()
            lay_item = item.layout()
            if w is self.empty_lbl:
                w.hide()
                continue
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

        self._connections = []
        try:
            saved = backend.load_custom_dns(strict=True)
            self.empty_lbl.setText(tr("هنوز DNS سفارشی‌ای ذخیره نکرده‌اید."))
        except (ValueError, OSError):
            saved = []
            self.empty_lbl.setText(tr('خواندن custom_dns.json ممکن نیست. فایل را بررسی کنید.'))
        if not saved:
            self.s_lay.addWidget(self.empty_lbl)
            self.empty_lbl.show()
            return
        for item in saved:
            self.s_lay.addWidget(self._build_saved_card(item))

    def _matches(self, item):
        def addresses(d):
            return (d.get("primary"), d.get("secondary") or d.get("primary"))
        return bool(self._active and addresses(self._active) == addresses(item))

    def _sync(self, active):
        self._active = active
        for item, button in self._connections:
            connected = self._matches(item)
            button.setEnabled(not connected)
            button.setText(tr("متصل ✓") if connected else tr('اتصال'))

    def _build_saved_card(self, item):
        card = inner_card_frame()
        card.setObjectName("saved_dns_card")
        card.setStyleSheet(f"""
            QFrame#saved_dns_card {{
                background-color: {COLORS['inner_card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
            }}
            QFrame#saved_dns_card:hover {{ border: 1px solid {COLORS['border_hover']}; }}
        """)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(9)

        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(AvatarBadge(item.get("icon", "server"), item.get("color", COLORS["purple"]), 36),
                      0, Qt.AlignmentFlag.AlignVCenter)
        ncol = QVBoxLayout()
        ncol.setSpacing(2)
        name_row = QHBoxLayout()
        name_row.setSpacing(6)
        name_row.addWidget(rlabel(item["name"], 13, COLORS["primary_text"], QFont.Weight.DemiBold))
        cat = QLabel(item.get("category", tr('سفارشی')))
        cat.setStyleSheet(f"""
            color: {item.get('color', COLORS['purple'])};
            background-color: {qc(item.get('color', COLORS['purple']), 22).name(QColor.NameFormat.HexArgb)};
            border-radius: 6px; padding: 1px 7px; font-size: 10px;
        """)
        name_row.addWidget(cat)
        name_row.addStretch()
        ncol.addLayout(name_row)
        ncol.addLayout(right_hug(ltr_label(item.get("protocol", ""), 10, COLORS["muted_text"])))
        top.addLayout(ncol)
        top.addStretch()

        del_btn = IconButton("trash", 28, COLORS["secondary_text"],
                             hover_bg=qc(COLORS["danger"], 28).name(QColor.NameFormat.HexArgb))
        del_btn.setToolTip(tr('حذف'))
        del_btn.clicked.connect(lambda _=False, it=item: self._delete_saved(it))
        top.addWidget(del_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addLayout(top)

        ip_row = QHBoxLayout()
        ip_row.setSpacing(14)
        for label, ip in [("DNS 1", item["primary"]), ("DNS 2", item.get("secondary", item["primary"]))]:
            box = QVBoxLayout()
            box.setSpacing(1)
            box.addLayout(right_hug(rlabel(label, 10, COLORS["muted_text"])))
            box.addWidget(ltr_label(ip, 11, COLORS["primary_text"], family="Consolas"))
            ip_row.addLayout(box)
        ip_row.addStretch()
        lay.addLayout(ip_row)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        ping_lbl = ltr_label("...", 11, COLORS["secondary_text"], family="Consolas")
        bottom.addWidget(ping_lbl)
        bottom.addStretch()
        is_active = self._matches(item)
        connect_btn = PillButton(
            tr('متصل ✓') if is_active else tr('اتصال'),
            COLORS["accent_soft"] if is_active else COLORS["hover_subtle"],
            COLORS["accent_border"] if is_active else COLORS["border"],
            COLORS["primary_lime"] if is_active else COLORS["primary_text"],
            COLORS["accent_soft"] if is_active else COLORS["card_background_elevated"], w=100, h=30)
        connect_btn.setEnabled(not is_active)
        connect_btn.clicked.connect(lambda _=False, it=item, b=connect_btn: self._connect_saved(it, b))
        self._connections.append((item, connect_btn))
        bottom.addWidget(connect_btn)
        lay.addLayout(bottom)

        from PyQt6 import sip
        ping_worker = PingWorker(item["primary"])
        ping_worker.finished_ping.connect(
            lambda ms, lbl=ping_lbl: not sip.isdeleted(lbl) and lbl.setText(f"{ms} ms" if ms is not None else tr('بی‌پاسخ')))
        ping_worker.finished_ping.connect(
            lambda ms, lbl=ping_lbl: not sip.isdeleted(lbl) and lbl.setStyleSheet(
                f"color: {(COLORS['success'] if ms and ms < 80 else COLORS['warning'] if ms else COLORS['danger'])}; "
                f"font-size: 11px; font-family: Consolas;"))
        ping_worker.start()

        return card

    def _delete_saved(self, item):
        confirm = QMessageBox.question(
            self, tr('حذف DNS سفارشی'), tr('«{}» حذف شود؟').format(item['name']),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if confirm == QMessageBox.StandardButton.Yes:
            if backend.remove_custom_dns(item["name"], item["primary"]) is None:
                QMessageBox.warning(self, tr('خطا'), tr('سرور حذف نشد. دسترسی به فایل را بررسی کنید.'))
                return
            self._render_saved()

    def _save_and_connect(self, checked=False, connect=True):
        name = self.name_edit.text().strip() or tr('DNS سفارشی')
        ip1 = self.dns1_edit.text().strip()
        ip2 = self.dns2_edit.text().strip()
        if not _is_valid_ipv4(ip1):
            QMessageBox.warning(self, tr('آی‌پی نامعتبر'), tr('لطفاً DNS اول را به‌صورت یک آدرس IPv4 صحیح وارد کنید (مثلاً 8.8.8.8).'))
            return
        if ip2 and not _is_valid_ipv4(ip2):
            QMessageBox.warning(self, tr('آی‌پی نامعتبر'), tr('لطفاً DNS دوم را به‌صورت صحیح وارد کنید یا خالی بگذارید.'))
            return
        if backend.add_custom_dns(name, ip1, ip2, self.proto_combo.currentText()) is None:
            QMessageBox.warning(self, tr('خطا'), tr('سرور ذخیره نشد. فایل custom_dns.json و دسترسی نوشتن را بررسی کنید.'))
            return
        self._render_saved()
        item = {"name": name, "primary": ip1, "secondary": ip2 or ip1,
                "category": tr('سفارشی'), "icon": "server", "color": COLORS["purple"],
                "protocol": self.proto_combo.currentText(), "location": tr('تعریف‌شده توسط کاربر'), "loc_code": None}
        if connect:
            self._connect_saved(item, self.save_btn)
        else:
            toast(self, tr('سرور ذخیره شد. DNS سیستم تغییر نکرد.'))

    def _connect_saved(self, item, btn):
        btn.setEnabled(False)
        self._apply_worker = DNSApplyWorker(item)
        self._apply_worker.finished_apply.connect(lambda ok, err, d: self._on_saved_connected(ok, err, d, btn))
        self._apply_worker.start()

    def _on_saved_connected(self, ok, err, item, btn):
        from PyQt6 import sip
        if not sip.isdeleted(btn):
            btn.setEnabled(True)
        if ok:
            DNS_SERVICE.set_connected(item["name"])
            GLOBAL_SIGNALS.dns_connected.emit(item)
            self._render_saved()
            QMessageBox.information(self, tr('متصل شد'), tr('DNS «{}» با موفقیت اعمال شد.').format(item['name']))
        else:
            QMessageBox.warning(self, tr('خطا در اتصال DNS'),
                                 err or tr('اعمال DNS ناموفق بود. برنامه را با دسترسی ادمین اجرا کنید.'))
