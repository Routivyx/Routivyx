#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صفحه‌ی «لیست DNS ها» + StatChip/FilterChip و گروه فیلتر."""

from i18n import tr

from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget
)

from PyQt6.QtCore import (
    QTimer, Qt
)

from PyQt6.QtGui import (
    QColor, QCursor, QFont
)

import dns_backend as backend

from theme import COLORS
from ui_utils import rlabel, animate_number_text, card_frame, ltr_label, make_scroll_area, qc
from widgets_basic import AvatarBadge, FlowLayout, Icon
from signals import GLOBAL_SIGNALS
from workers import DNSApplyWorker, ScanWorker
from dns_data import DNS_DATA, refresh_dns_data
from services import DNS_SERVICE
from buttons import PillButton
from dashboard_page import SimplePageHeader



class StatChip(QFrame):
    """Small metric pill used in page header strips (e.g. '7 سرور فعال')."""

    def __init__(self, icon_name, value, label, color, parent=None):
        super().__init__(parent)
        self.setObjectName("innercard")
        self.setStyleSheet(f"""
            QFrame#innercard {{
                background-color: {COLORS['inner_card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
            }}
        """)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(10)
        badge = QLabel()
        badge.setFixedSize(34, 34)
        badge.setStyleSheet(f"""
            background-color: {qc(color, 28).name(QColor.NameFormat.HexArgb)};
            border-radius: 10px;
        """)
        b_lay = QHBoxLayout(badge)
        b_lay.setContentsMargins(0, 0, 0, 0)
        b_lay.addWidget(Icon(icon_name, 16, color), 0, Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(badge)
        col = QVBoxLayout()
        col.setSpacing(1)
        v = QLabel(value)
        v.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 15px; font-weight: 700;")
        l = QLabel(label)
        l.setStyleSheet(f"color: {COLORS['secondary_text']}; font-size: 10px;")
        col.addWidget(v)
        col.addWidget(l)
        lay.addLayout(col)
        self.value_label = v  # برای بروزرسانی زنده‌ی مقدار (مثلاً بعد از سنجش پینگ واقعی)

    def set_value(self, text):
        self.value_label.setText(text)

class FilterChip(QPushButton):
    """چیپ فیلتر تک‌انتخابی. ظاهر کاملاً با pseudo-state (:checked / :!checked)
    کنترل می‌شود — نه با یک مقدار ثابت که در زمان ساخت بِیک شود — تا وقتی چیپ
    غیرفعال می‌شود واقعاً هم بی‌رنگ (خاکستری) شود، نه اینکه سبز بماند."""

    def __init__(self, text, active=False, parent=None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFixedHeight(32)
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(127,127,127,0.06);
                border: 1px solid {COLORS['border']};
                border-radius: 16px; padding: 0 18px;
                color: {COLORS['secondary_text']};
                font-size: 11px; font-weight: 600;
            }}
            QPushButton:hover {{
                border: 1px solid {COLORS['border_hover']};
                color: {COLORS['primary_text']};
            }}
            QPushButton:checked {{
                background-color: {qc(COLORS['primary_lime'], 30).name(QColor.NameFormat.HexArgb)};
                border: 1px solid {qc(COLORS['primary_lime'], 160).name(QColor.NameFormat.HexArgb)};
                color: {COLORS['primary_lime']};
            }}
        """)
        self.setChecked(active)

def make_filter_group(chips, on_change=None):
    """چند FilterChip را به یک گروه تک‌انتخابی (رادیویی) تبدیل می‌کند: با کلیک
    روی هرکدام، بقیه واقعاً خاموش می‌شوند و on_change(index) صدا زده می‌شود."""
    from PyQt6.QtWidgets import QButtonGroup
    group = QButtonGroup(chips[0] if chips else None)
    group.setExclusive(True)
    for i, chip in enumerate(chips):
        group.addButton(chip, i)
    if on_change:
        group.idClicked.connect(on_change)
    return group

class DNSCatalogPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(14)
        outer.addLayout(SimplePageHeader(tr('لیست سرورهای DNS'), tr('با ستاره، سرورها را به منتخب‌های داشبورد اضافه یا از آن حذف کنید.')))

        # فهرست کامل و واقعی کاتالوگ (نه فقط منتخب‌ها) — منبع این صفحه
        self.full_catalog = backend.catalog_as_list()
        fav_names = {d["name"] for d in DNS_DATA}
        security_count = sum(1 for d in self.full_catalog if d["category"] in (tr('امنیت'), tr('دورزدن')))

        # ---- stats strip ----
        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)
        stats_row.addWidget(StatChip("server", str(len(self.full_catalog)), tr('سرور موجود'), COLORS["cyan"]))
        self.favorite_count = StatChip("star", str(len(fav_names)), tr('در منتخب‌ها'), COLORS["warning"])
        stats_row.addWidget(self.favorite_count)
        self.fastest_chip = StatChip("bolt", tr('در حال سنجش...'), tr('سریع‌ترین پینگ'), COLORS["primary_lime"])
        stats_row.addWidget(self.fastest_chip)
        stats_row.addWidget(StatChip("shield", str(security_count), tr('دسته امنیتی/دورزدن'), COLORS["purple"]))
        stats_row.addStretch()

        self.ping_all_btn = PillButton(
            tr('پینگ گرفتن از همه سرورها'), COLORS["hover_subtle"], COLORS["border"],
            COLORS["primary_text"], COLORS["card_background_elevated"], w=206, h=38, icon="bolt")
        self.ping_all_btn.clicked.connect(self._ping_all_servers)

        outer.addLayout(stats_row)
        QTimer.singleShot(300, self._ping_all_servers)

        # ---- search + category filter chips ----
        tools_row = QHBoxLayout()
        tools_row.setSpacing(10)
        search_box = QFrame()
        search_box.setFixedHeight(38)
        search_box.setObjectName("searchbox")
        search_box.setStyleSheet(f"""
            QFrame#searchbox {{ background-color: {COLORS['input_background']};
                border: 1px solid {COLORS['border']}; border-radius: 9px; }}
        """)
        sb_lay = QHBoxLayout(search_box)
        sb_lay.setContentsMargins(12, 0, 12, 0)
        sb_lay.setSpacing(8)
        search_input = QLineEdit()
        search_input.setPlaceholderText(tr('جستجوی نام یا آی‌پی DNS...'))
        search_input.setStyleSheet(f"QLineEdit {{ background: transparent; border: none; color: {COLORS['primary_text']}; font-size: 12px; }}")
        sb_lay.addWidget(Icon("search", 15, COLORS["muted_text"]))
        sb_lay.addWidget(search_input, 1)
        tools_row.addWidget(search_box, 1)
        tools_row.addWidget(self.ping_all_btn)
        outer.addLayout(tools_row)
        self._search_input = search_input
        search_input.textChanged.connect(lambda _=None: self._apply_filter())

        chips_row = QHBoxLayout()
        chips_row.setSpacing(8)
        self._categories = [tr('همه')] + sorted(set(d["category"] for d in self.full_catalog))
        self._cat_chips = []
        for i, cat in enumerate(self._categories):
            chip = FilterChip(cat, active=(i == 0))
            self._cat_chips.append(chip)
            chips_row.addWidget(chip)
        chips_row.addStretch()
        outer.addLayout(chips_row)
        self._cat_group = make_filter_group(self._cat_chips, on_change=lambda _=None: self._apply_filter())
        self._active_category = tr('همه')

        content = QWidget()
        self._flow_content = content
        flow = FlowLayout(content, margin=2, hspacing=20, vspacing=20)
        self._card_buttons = []
        self._card_pings = []
        self._catalog_cards = []
        self.stars = {}
        for dns in self.full_catalog:
            card = card_frame()
            card.setFixedWidth(320)
            lay = QVBoxLayout(card)
            lay.setContentsMargins(16, 14, 16, 14)
            lay.setSpacing(8)
            top = QHBoxLayout()
            top.setSpacing(10)
            top.addWidget(AvatarBadge(dns["icon"], dns["color"], 40))
            col = QVBoxLayout()
            col.setSpacing(2)
            n = QLabel(dns["name"])
            n.setStyleSheet(f"color:{COLORS['primary_text']}; font-size:14px; font-weight:600;")
            c = QLabel(dns["category"])
            c.setStyleSheet(f"color:{dns['color']}; font-size:11px;")
            col.addWidget(n)
            col.addWidget(c)
            top.addLayout(col)
            top.addStretch()
            star = QPushButton()
            star.setFixedSize(36, 36)
            star.setCheckable(True)
            icon_layout = QHBoxLayout(star)
            icon_layout.setContentsMargins(0, 0, 0, 0)
            star.symbol = Icon("star", 18)
            star.symbol.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            icon_layout.addWidget(star.symbol, 0, Qt.AlignmentFlag.AlignCenter)
            star.setChecked(dns["name"] in fav_names)
            star.setCursor(Qt.CursorShape.PointingHandCursor)
            star.setStyleSheet(f"""
                QPushButton {{color:{COLORS['secondary_text']};background:transparent;
                    border:1px solid {COLORS['border']};border-radius:10px;font-size:21px;}}
                QPushButton:checked {{color:{COLORS['warning']};background:{COLORS['hover_subtle']};}}
                QPushButton:hover, QPushButton:focus {{border-color:{COLORS['primary_lime']};}}
            """)
            self.stars[dns["key"]] = star
            self._label_star(star, dns)
            star.clicked.connect(lambda checked, d=dns: self._favorite(d, checked))
            top.addWidget(star)
            lay.addLayout(top)
            sep = QFrame()
            sep.setFixedHeight(1)
            sep.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
            lay.addWidget(sep)
            ip1 = ltr_label(dns["primary"], 12, COLORS["secondary_text"], family="Consolas")
            ip2 = ltr_label(dns["secondary"], 12, COLORS["secondary_text"], family="Consolas")
            lay.addWidget(ip1)
            lay.addWidget(ip2)
            meta_row = QHBoxLayout()
            meta_row.setSpacing(6)
            meta_row.addWidget(Icon("pin", 11, COLORS["muted_text"]))
            meta_lbl = QLabel(dns["location"])
            meta_lbl.setStyleSheet(f"color: {COLORS['muted_text']}; font-size: 10px;")
            meta_row.addWidget(meta_lbl)
            meta_row.addStretch()
            proto_lbl = ltr_label(dns["protocol"], 10, COLORS["muted_text"])
            meta_row.addWidget(proto_lbl)
            lay.addLayout(meta_row)

            ping_row = QHBoxLayout()
            ping_row.setSpacing(7)
            ping_dot = QFrame()
            ping_dot.setFixedSize(8, 8)
            ping_dot.setStyleSheet(f"background-color: {COLORS['muted_text']}; border-radius: 4px; border: none;")
            ping_row.addWidget(ping_dot, 0, Qt.AlignmentFlag.AlignVCenter)
            ping_val = ltr_label("—", 11, COLORS["secondary_text"], QFont.Weight.DemiBold, family="Consolas")
            ping_row.addWidget(ping_val)
            ping_row.addStretch()
            lay.addLayout(ping_row)
            self._card_pings.append((dns, ping_dot, ping_val))
            is_active = dns["name"] == DNS_SERVICE.connected_name
            btn = PillButton(
                tr('متصل ✓') if is_active else tr('اتصال'),
                COLORS["accent_soft"] if is_active else COLORS["hover_subtle"],
                COLORS["accent_border"] if is_active else COLORS["border"],
                COLORS["primary_lime"] if is_active else COLORS["primary_text"],
                COLORS["accent_soft"] if is_active else COLORS["card_background_elevated"], h=34)
            btn.setEnabled(not is_active)
            btn.clicked.connect(lambda _=False, d=dns, b=btn: self._connect_to(d, b))
            lay.addWidget(btn)
            flow.addWidget(card)
            self._card_buttons.append((dns, btn))
            self._catalog_cards.append((dns, card))

        self.empty = rlabel(tr('سروری پیدا نشد. فیلتر یا عبارت جست‌وجو را تغییر دهید.'),12,COLORS["secondary_text"])
        outer.addWidget(self.empty)
        self.empty.hide()
        outer.addWidget(make_scroll_area(content), 1)

        GLOBAL_SIGNALS.dns_connected.connect(self.sync)
        GLOBAL_SIGNALS.connection_state_changed.connect(self.sync)

    @staticmethod
    def _label_star(star, dns):
        star.symbol.filled = star.isChecked()
        star.symbol.set_color(COLORS["warning" if star.isChecked() else "secondary_text"])
        action = tr('حذف از منتخب‌ها') if star.isChecked() else tr('افزودن به منتخب‌ها')
        star.setToolTip(action)
        star.setAccessibleName(f"{action} • {dns['name']}")

    def _favorite(self, dns, checked):
        key = dns["key"]
        star = self.stars[key]
        keys = [d["key"] for d in DNS_DATA if d["key"] != key]
        if checked:
            keys.insert(0, key)
        if backend.save_settings(favorites=keys) is None:
            star.setChecked(not checked)
            QMessageBox.warning(self, tr('خطا'), tr('ذخیرهٔ منتخب‌ها ممکن نیست. فایل تنظیمات را بررسی کنید.'))
            return
        refresh_dns_data()
        self._label_star(star, dns)
        self.favorite_count.set_value(str(len(DNS_DATA)))
        GLOBAL_SIGNALS.favorites_changed.emit()

    def sync(self,item):
        name = item.get("name") if item else None
        for dns,btn in self._card_buttons:
            active = dns["name"]==name
            btn.setEnabled(not active)
            btn.setText(tr("متصل ✓") if active else tr('اتصال'))

    def _apply_filter(self):
        """فیلتر واقعی کارت‌ها بر اساس دسته‌ی انتخاب‌شده + متن جست‌وجو."""
        checked = self._cat_group.checkedId()
        cat = self._categories[checked] if 0 <= checked < len(self._categories) else tr('همه')
        query = self._search_input.text().strip().lower()
        for dns, card in self._catalog_cards:
            cat_ok = (cat == tr('همه')) or (dns["category"] == cat)
            text_ok = (not query) or (query in dns["name"].lower()
                                      or query in dns["primary"].lower()
                                      or query in dns.get("secondary", "").lower())
            card.setVisible(cat_ok and text_ok)
        self.empty.setVisible(all(c.isHidden() for _,c in self._catalog_cards))
        lay = self._flow_content.layout()
        lay.invalidate()
        lay.activate()
        self._flow_content.updateGeometry()

    def _connect_to(self, dns, btn):
        btn.setEnabled(False)
        btn.setText(tr("در حال اتصال..."))
        self._apply_worker = DNSApplyWorker(dns)
        self._apply_worker.finished_apply.connect(lambda ok, err, d: self._on_connected(ok, err, d, btn))
        self._apply_worker.start()

    def _on_connected(self, ok, err, dns, btn):
        if not ok:
            btn.setEnabled(True)
            btn.setText(tr("اتصال"))
            QMessageBox.warning(self, tr('خطا در اتصال DNS'),
                                 err or tr('اعمال DNS ناموفق بود. برنامه را با دسترسی ادمین اجرا کنید.'))
            return
        DNS_SERVICE.set_connected(dns["name"])
        GLOBAL_SIGNALS.dns_connected.emit(dns)

    def _ping_all_servers(self):
        if not self.ping_all_btn.isEnabled():
            return
        self.ping_all_btn.setEnabled(False)
        if hasattr(self.ping_all_btn, "_label"):
            self.ping_all_btn._label.setText(tr("در حال پینگ‌گیری..."))
        for _dns, dot, val in self._card_pings:
            val.setText("...")
            dot.setStyleSheet(f"background-color: {COLORS['muted_text']}; border-radius: 4px; border: none;")
        hosts = [(i, dns["primary"]) for i, (dns, _d, _v) in enumerate(self._card_pings)]
        self._ping_all_worker = ScanWorker(hosts)
        self._ping_all_worker.finished_scan.connect(self._on_ping_all_done)
        self._ping_all_worker.start()

    def _on_ping_all_done(self, results):
        best_val = None
        for (dns, dot, val), ms in zip(self._card_pings, results):
            if ms is None:
                val.setText(tr('بی‌پاسخ'))
                val.setStyleSheet(f"color: {COLORS['danger']}; font-size: 11px; font-weight: 600;")
                dot.setStyleSheet(f"background-color: {COLORS['danger']}; border-radius: 4px; border: none;")
                continue
            q_color = COLORS["success"] if ms < 60 else (COLORS["warning"] if ms < 120 else COLORS["danger"])
            val.setStyleSheet(f"color: {q_color}; font-size: 11px; font-weight: 600;")
            dot.setStyleSheet(f"background-color: {q_color}; border-radius: 4px; border: none;")
            animate_number_text(val, ms, " ms")
            if best_val is None or ms < best_val:
                best_val = ms
        self.fastest_chip.set_value(f"{best_val} ms" if best_val is not None else tr('بی‌پاسخ'))
        self.ping_all_btn.setEnabled(True)
        if hasattr(self.ping_all_btn, "_label"):
            self.ping_all_btn._label.setText(tr("پینگ گرفتن از همه سرورها"))
