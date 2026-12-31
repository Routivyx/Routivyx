#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""پالت دستور (Ctrl+K): رفتن به هر صفحه یا هر دستور، فقط با تایپ‌کردن.

برای کاربر حرفه‌ای، سریع‌ترین راه رسیدن به یک ابزار «کلیک روی سایدبار» نیست؛
تایپ دو سه حرف و Enter است. این پالت روی همه‌ی صفحه‌ها می‌آید و هم صفحه‌ها را
می‌گردد و هم کتابخانه‌ی ۵۷ دستوره‌ی ترمینال را.
"""

from i18n import tr, ui_direction

from PyQt6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QCursor, QFont

from theme import COLORS
from ui_utils import add_shadow, ltr_label, rlabel
from ui_kit import mono_font
from widgets_basic import Icon

import nav_registry as nav
from netkit import commands as nk_commands


MAX_RESULTS = 9


class _PaletteRow(QFrame):
    chosen = pyqtSignal(str)

    def __init__(self, key, title, subtitle, icon, color, badge="", parent=None):
        super().__init__(parent)
        self._key = key
        self.setLayoutDirection(ui_direction())
        self.setObjectName("paletteRow")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFixedHeight(50)
        self._color = color
        self._selected = False
        self._apply_style()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(10)
        layout.addWidget(Icon(icon, 17, color), 0, Qt.AlignmentFlag.AlignVCenter)

        text = QVBoxLayout()
        text.setSpacing(1)
        text.addWidget(rlabel(title, 12, COLORS["primary_text"], weight=QFont.Weight.DemiBold))
        text.addWidget(rlabel(subtitle, 10, COLORS["muted_text"]))
        # نکته: اگر این ستون کشیده شود، Qt برای ویجت RTL مقدار AlignRight را
        # آینه‌ای می‌کند و متن به لبه‌ی چپ می‌چسبد. پس ستون را هم‌اندازه‌ی متن
        # نگه می‌داریم و فضای خالی را با یک stretch جدا پر می‌کنیم.
        layout.addLayout(text, 0)
        layout.addStretch(1)

        if badge:
            chip = ltr_label(badge, 10, COLORS["secondary_text"])
            chip.setFont(mono_font(9))
            layout.addWidget(chip, 0, Qt.AlignmentFlag.AlignVCenter)

    def set_selected(self, selected):
        self._selected = selected
        self._apply_style()

    def _apply_style(self):
        if self._selected:
            self.setStyleSheet(f"""
                QFrame#paletteRow {{
                    background: {COLORS['inner_card_background']};
                    border: 1px solid {self._color};
                    border-radius: 10px;
                }}
            """)
        else:
            self.setStyleSheet("""
                QFrame#paletteRow { background: transparent;
                                    border: 1px solid transparent; border-radius: 10px; }
            """)

    def mousePressEvent(self, _event):
        self.chosen.emit(self._key)


class CommandPalette(QDialog):
    """پالت جست‌وجوی سراسری.

    خروجی سیگنال `activated`:
        "<page_id>"              رفتن به یک صفحه
        "terminal:<command_id>"  بازکردن صفحه‌ی ترمینال روی یک دستور مشخص
    """

    activated = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        self.setLayoutDirection(ui_direction())
        self.setFixedWidth(620)
        self._rows = []
        self._index = 0

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)

        self.card = QFrame()
        self.card.setObjectName("paletteCard")
        self.card.setStyleSheet(f"""
            QFrame#paletteCard {{
                background: {COLORS['card_background']};
                border: 1px solid {COLORS['border_hover']};
                border-radius: 16px;
            }}
        """)
        add_shadow(self.card, blur=44, dy=10)
        outer.addWidget(self.card)

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(14, 14, 14, 12)
        layout.setSpacing(9)

        search_row = QHBoxLayout()
        search_row.setSpacing(9)
        search_row.addWidget(Icon("search", 17, COLORS["primary_lime"]), 0,
                             Qt.AlignmentFlag.AlignVCenter)
        self.input = QLineEdit()
        self.input.setPlaceholderText(tr('یک ابزار یا دستور را جست‌وجو کنید…  (Esc برای بستن)'))
        self.input.setStyleSheet(f"""
            QLineEdit {{
                background: transparent; border: none;
                color: {COLORS['primary_text']}; font-size: 15px; padding: 4px 0;
            }}
        """)
        self.input.textChanged.connect(self._refresh)
        self.input.returnPressed.connect(self._activate_current)
        search_row.addWidget(self.input, 1)
        layout.addLayout(search_row)

        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {COLORS['border']};")
        layout.addWidget(line)

        self.results = QWidget()
        self.results.setStyleSheet("background: transparent;")
        self.results_layout = QVBoxLayout(self.results)
        self.results_layout.setContentsMargins(0, 0, 0, 0)
        self.results_layout.setSpacing(2)
        layout.addWidget(self.results)

        self.hint = rlabel(tr('↑↓ برای انتخاب · Enter برای اجرا · Esc برای بستن'),
                            10, COLORS["muted_text"])
        layout.addWidget(self.hint)

        self._refresh()

    # ------------------------------------------------------------------
    def open_palette(self):
        self.input.clear()
        self._refresh()
        parent = self.parentWidget()
        if parent:
            geometry = parent.frameGeometry()
            self.move(geometry.center().x() - self.width() // 2,
                      geometry.top() + max(0, (geometry.height() - self.height()) // 2))
        self.show()
        self.input.setFocus()

    def _refresh(self, *_args):
        query = self.input.text().strip()
        while self.results_layout.count():
            row = self.results_layout.takeAt(0).widget()
            row.setParent(None)
            row.deleteLater()
        self._rows = []

        entries = []
        for page in nav.search(query)[:MAX_RESULTS]:
            entries.append((page["id"], page["title"], page["desc"],
                            page["icon"], COLORS[page["color"]], ""))
        remaining = MAX_RESULTS - len(entries)
        if remaining > 0:
            found = nk_commands.search(query) if query else []
            for command in found[:remaining]:
                entries.append((f"terminal:{command['id']}", command["title"],
                                command["desc"], "terminal", COLORS["cyan"],
                                command["shell"].upper()))

        for key, title, subtitle, icon, color, badge in entries:
            row = _PaletteRow(key, title, _clip(subtitle), icon, color, badge)
            row.chosen.connect(self._choose)
            self.results_layout.addWidget(row)
            self._rows.append(row)

        if not entries:
            empty = rlabel(tr('چیزی پیدا نشد.'), 12, COLORS["muted_text"])
            empty.setFixedHeight(46)
            self.results_layout.addWidget(empty)
            self._rows = []

        self._index = 0
        self._sync_selection()
        self.adjustSize()

    def _sync_selection(self):
        for position, row in enumerate(self._rows):
            row.set_selected(position == self._index)

    def _activate_current(self):
        if self._rows:
            self._choose(self._rows[self._index]._key)

    def _choose(self, key):
        self.hide()
        self.activated.emit(key)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.hide()
            return
        if key in (Qt.Key.Key_Down, Qt.Key.Key_Up) and self._rows:
            step = 1 if key == Qt.Key.Key_Down else -1
            self._index = (self._index + step) % len(self._rows)
            self._sync_selection()
            return
        super().keyPressEvent(event)


def _clip(text, limit=78):
    text = (text or "").strip()
    return text if len(text) <= limit else text[:limit - 1] + "…"
