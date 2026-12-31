#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""جعبه‌ابزار: نقشه‌ی کامل برنامه در یک صفحه.

با ۲۰ صفحه و ده‌ها ابزار، سایدبار به‌تنهایی کافی نیست. اینجا همه‌چیز با
جست‌وجو و فیلترِ «برای گیمر / برنامه‌نویس / شبکه‌کار» پیدا می‌شود، به‌علاوه‌ی
دستورهای آماده‌ی کتابخانه‌ی ترمینال.
"""

from i18n import tr, ui_direction

from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QCursor, QFont

from theme import COLORS
from ui_utils import rlabel
import ui_kit as kit
from ui_kit import EmptyState, PageHeader, SearchBox, SectionCard, SegmentedTabs, StatusPill
from widgets_basic import Icon
import nav_registry as nav
from netkit import commands as nk_commands


CARD_COLUMNS = 3


class ToolCard(QFrame):
    """کارت یک ابزار — کل کارت کلیک‌پذیر است، نه فقط یک دکمه‌ی کوچک."""

    clicked = pyqtSignal(str)

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page_id = page["id"]
        self.setLayoutDirection(ui_direction())
        accent = COLORS[page["color"]]
        self.setObjectName("toolCard")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setMinimumHeight(142)
        self.setStyleSheet(f"""
            QFrame#toolCard {{
                background: {COLORS['card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 14px;
            }}
            QFrame#toolCard:hover {{
                background: {COLORS['card_background_elevated']};
                border: 1px solid {accent};
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(Icon(page["icon"], 18, accent))
        top.addWidget(rlabel(page["title"], 13, COLORS["primary_text"],
                             weight=QFont.Weight.DemiBold))
        top.addStretch(1)
        layout.addLayout(top)

        layout.addWidget(rlabel(page["desc"], 11, COLORS["muted_text"], wrap=True))
        layout.addStretch(1)

        tags = QHBoxLayout()
        tags.setSpacing(5)
        for tag in page["tags"]:
            tags.addWidget(StatusPill(nav.TAG_LABELS[tag], accent))
        tags.addStretch(1)
        layout.addLayout(tags)

    def mousePressEvent(self, _event):
        self.clicked.emit(self._page_id)


class ToolboxPage(QWidget):
    navigate_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(ui_direction())
        self._tag = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.header = PageHeader(
            tr('جعبه‌ابزار'), tr('هر کاری که با شبکه می‌شود کرد — یکجا و قابل جست‌وجو'),
            icon="tools", accent=COLORS["warning"])
        self.search = SearchBox(tr('نام ابزار یا کاری که می‌خواهید بکنید…'), COLORS["warning"], width=300)
        self.search.changed.connect(self._refresh)
        self.header.add_action(self.search)
        root.addWidget(self.header)

        self.tabs = SegmentedTabs([tr('همه'), tr('گیمر'), tr('برنامه‌نویس'), tr('شبکه‌کار')], accent=COLORS["warning"])
        self.tabs.changed.connect(self._on_tag)
        root.addWidget(self.tabs)

        body, layout = kit.page_body()
        self._layout = layout

        self.grid_card = SectionCard(tr('ابزارهای برنامه'), "grid", accent=COLORS["warning"])
        self.grid_host = QWidget()
        self.grid_host.setStyleSheet("background: transparent;")
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(10)
        self.grid_card.body.addWidget(self.grid_host)

        self.empty = EmptyState(tr('چیزی پیدا نشد'),
                                 tr('با کلمه‌ی دیگری جست‌وجو کنید — مثلاً «پورت»، «MTR» یا «firewall».'),
                                 icon="search")
        self.empty.hide()
        self.grid_card.body.addWidget(self.empty)
        layout.addWidget(self.grid_card)

        self.cmd_card = SectionCard(
            tr('دستورهای آماده'), "terminal", accent=COLORS["cyan"],
            subtitle=tr('از کتابخانه‌ی دستورها — با کلیک، صفحه‌ی ترمینال با همان دستور باز می‌شود'))
        self.cmd_host = QWidget()
        self.cmd_host.setStyleSheet("background: transparent;")
        self.cmd_grid = QGridLayout(self.cmd_host)
        self.cmd_grid.setContentsMargins(0, 0, 0, 0)
        self.cmd_grid.setSpacing(8)
        self.cmd_card.body.addWidget(self.cmd_host)
        layout.addWidget(self.cmd_card)

        layout.addStretch(1)
        root.addWidget(kit.scroll_page(body), 1)

        self._refresh()

    def _on_tag(self, index):
        self._tag = [None, "gamer", "dev", "netadmin"][index]
        self._refresh()

    def _refresh(self, *_args):
        query = self.search.text()
        pages = [p for p in nav.search(query, self._tag) if p["id"] != "toolbox"]
        _clear_grid(self.grid)
        for position, page in enumerate(pages):
            card = ToolCard(page)
            card.clicked.connect(self.navigate_requested.emit)
            self.grid.addWidget(card, position // CARD_COLUMNS, position % CARD_COLUMNS)
        for column in range(CARD_COLUMNS):
            self.grid.setColumnStretch(column, 1)
        self.grid_host.setVisible(bool(pages))
        self.empty.setVisible(not pages)
        self.grid_card.set_subtitle(tr('{} ابزار').format(len(pages)) + (tr(' برای «{}»').format(query) if query else ""))

        matches = nk_commands.search(query)[:12] if query else nk_commands.COMMANDS[:12]
        _clear_grid(self.cmd_grid)
        for position, command in enumerate(matches):
            chip = _CommandChip(command)
            chip.clicked.connect(self._open_command)
            self.cmd_grid.addWidget(chip, position // 4, position % 4)
        for column in range(4):
            self.cmd_grid.setColumnStretch(column, 1)
        self.cmd_card.setVisible(bool(matches))

    def _open_command(self, command_id):
        self.navigate_requested.emit(f"terminal:{command_id}")


class _CommandChip(QFrame):
    clicked = pyqtSignal(str)

    def __init__(self, command, parent=None):
        super().__init__(parent)
        self._command_id = command["id"]
        self.setLayoutDirection(ui_direction())
        self.setObjectName("cmdChip")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setToolTip(command["desc"])
        self.setStyleSheet(f"""
            QFrame#cmdChip {{
                background: {COLORS['inner_card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 10px;
            }}
            QFrame#cmdChip:hover {{ border: 1px solid {COLORS['cyan']}; }}
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(11, 8, 11, 8)
        layout.setSpacing(7)
        layout.addWidget(Icon("terminal", 14, COLORS["cyan"]))
        layout.addWidget(rlabel(command["title"], 11, COLORS["primary_text"]))
        layout.addStretch(1)

    def mousePressEvent(self, _event):
        self.clicked.emit(self._command_id)


def _clear_grid(grid):
    while grid.count():
        item = grid.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
