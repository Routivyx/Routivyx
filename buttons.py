#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""دکمه‌های سفارشی: PillButton و IconButton."""

from PyQt6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton
)

from PyQt6.QtCore import (
    Qt
)

from PyQt6.QtGui import (
    QCursor
)

import ui_utils
from theme import COLORS, tr
from widgets_basic import Icon



class PillButton(QPushButton):
    def __init__(self, text, bg, border, color, hover_bg=None, w=None, h=34, icon=None, parent=None):
        super().__init__(parent)
        text = tr(text)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        if w:
            self.setFixedWidth(w)
        self.setFixedHeight(h)
        hover_bg = hover_bg or COLORS["hover_subtle"]
        radius = min(10, max(7, h // 3))
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {bg};
                border: 1px solid {border};
                border-radius: {radius}px;
                color: {color};
                font-family: '{ui_utils.FONT_FAMILY}';
                font-size: 12px;
                font-weight: 600;
                padding: 0 13px;
            }}
            QPushButton:hover {{
                background-color: {hover_bg};
                border: 1px solid {COLORS['border_hover']};
            }}
            QPushButton:pressed {{
                background-color: {bg};
            }}
            QPushButton:disabled {{
                color: {COLORS['muted_text']};
                border: 1px solid {COLORS['border']};
            }}
        """)
        if icon:
            lay = QHBoxLayout(self)
            lay.setContentsMargins(10, 0, 10, 0)
            lay.setSpacing(6)
            ic = Icon(icon, 13, color)
            self._icon_widget = ic
            lbl = QLabel(text)
            lbl.setStyleSheet(f"color: {color}; font-size: 12px; font-weight: 600; background: transparent; border: none;")
            self._label = lbl
            if not w:
                self.setMinimumWidth(lbl.sizeHint().width()+52)
            self.setAccessibleName(text)
            lay.addStretch()
            lay.addWidget(lbl)
            lay.addWidget(ic)
            lay.addStretch()
        else:
            self.setText(text)

    def setText(self, text):
        if hasattr(self, "_label"):
            self._label.setText(text)
            self.setAccessibleName(text)
        else:
            super().setText(text)


class IconButton(QPushButton):
    def setToolTip(self, text):
        super().setToolTip(text)
        self.setAccessibleName(text)

    def __init__(self, icon_name, size=30, color=None, hover_bg=None, border=True, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._border = f"1px solid {COLORS['border']}" if border else "none"
        self._hover_bg = hover_bg or COLORS["hover_subtle"]
        self._base_color = color or COLORS["secondary_text"]
        self._radius = min(10, max(7, size // 3))
        self._apply_enabled_style(True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.icon = Icon(icon_name, max(12, int(size * 0.48)), self._base_color)
        lay.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignCenter)

    def _apply_enabled_style(self, enabled):
        hover_bg = self._hover_bg if enabled else "transparent"
        b_hover = COLORS["border_hover"] if enabled else COLORS["border"]
        self.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: {self._border};
                border-radius: {self._radius}px;
            }}
            QPushButton:hover {{
                border: 1px solid {b_hover};
                background-color: {hover_bg};
            }}
            QPushButton:disabled {{
                border: 1px solid {COLORS['border']};
                background: transparent;
            }}
        """)
    def setEnabled(self, enabled):
        super().setEnabled(enabled)
        self._apply_enabled_style(enabled)
        if hasattr(self, "icon"):
            self.icon.set_color(self._base_color if enabled else COLORS["muted_text"])
            self.icon.setWindowOpacity(1.0 if enabled else 0.4)
