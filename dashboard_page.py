#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صفحه‌ی داشبورد که کارت‌های بالا را کنار هم می‌چیند."""

from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QWidget
)

from PyQt6.QtCore import (
    Qt, pyqtSignal
)

from PyQt6.QtGui import (
    QFont
)

from theme import COLORS
from ui_utils import SmoothScrollArea, pick_font, right_hug, rlabel
from widgets_basic import ResponsiveRow
from cards_connection import CurrentConnectionCard, NetworkHealthCard
from cards_dns_dashboard import FavoriteDNSSection, QuickShortcutCard
from cards_misc_dashboard import AutoModeCard, GamePingCard



class DashboardPage(SmoothScrollArea):
    navigate_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.viewport().setObjectName("homeViewport")
        self.viewport().setStyleSheet("#homeViewport { background: transparent; }")
        self.viewport().setAutoFillBackground(False)

        content = QWidget()
        content.setAutoFillBackground(False)
        outer = QVBoxLayout(content)
        outer.setContentsMargins(4, 2, 8, 2)
        outer.setSpacing(12)

        from traffic import TrafficStrip
        outer.addWidget(TrafficStrip(self.navigate_requested))
        self.current_card = CurrentConnectionCard()
        self.health_card = NetworkHealthCard()
        self.current_card.setMinimumHeight(248)
        self.health_card.setMinimumHeight(248)
        self.current_card.setMinimumWidth(480)
        self.health_card.setMinimumWidth(280)
        row1 = ResponsiveRow([(self.current_card, 68), (self.health_card, 32)],
                              breakpoint_width=760, spacing=10)
        outer.addWidget(row1)

        self.fav_section = FavoriteDNSSection()
        self.fav_section.manage_requested.connect(lambda: self.navigate_requested.emit("dns_list"))
        self.fav_section.setFixedHeight(196)
        self.fav_section.dns_selected.connect(self.current_card.load_dns)
        outer.addWidget(self.fav_section)

        shortcut_card = QuickShortcutCard()
        game_card = GamePingCard()
        auto_card = AutoModeCard()
        for c in (shortcut_card, game_card, auto_card):
            c.setMinimumWidth(220)
            c.setMinimumHeight(196)
        row3 = ResponsiveRow([(shortcut_card, 1), (game_card, 1), (auto_card, 1)],
                              breakpoint_width=760, spacing=10)
        outer.addWidget(row3)

        game_card.view_all_btn.clicked.connect(lambda: self.navigate_requested.emit("game_ping"))
        if hasattr(auto_card, "view_all_btn"):
            auto_card.view_all_btn.clicked.connect(lambda: self.navigate_requested.emit("auto_mode"))

        outer.addStretch()
        self.setWidget(content)
        content.setAutoFillBackground(False)

class SimplePageHeader(QVBoxLayout):
    def __init__(self, title, subtitle=""):
        super().__init__()
        self.setSpacing(4)
        t = rlabel(title, 19, COLORS["primary_text"], QFont.Weight.Bold)
        t.setFont(pick_font(19, QFont.Weight.Bold))
        self.addLayout(right_hug(t))
        if subtitle:
            self.addLayout(right_hug(rlabel(subtitle, 12, COLORS["secondary_text"])))

def page_container():
    """Root widget for every secondary page: explicit dark background + real padding."""
    page = QWidget()
    page.setObjectName("pageRoot")
    page.setStyleSheet("#pageRoot { background-color: transparent; }")
    return page