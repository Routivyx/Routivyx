#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""سیستم طراحی مشترک صفحه‌های «دستیار شبکه».

هدف این فایل یک چیز است: هر صفحه‌ی جدید باید از همین اجزا ساخته شود تا کل
برنامه یک زبان بصری واحد داشته باشد — همان فاصله‌ها، همان گردیِ گوشه‌ها، همان
رفتار hover. هر جا یک ویجت تازه لازم شد، جایش اینجاست نه داخل صفحه.

اجزای اصلی:
    SectionCard      کارت استاندارد با سربرگ، آیکون و جای دکمه
    SegmentedTabs    نوار تب افقی (جایگزین QTabWidget که با تم ما جور نبود)
    DataTable        جدول داده با فیلتر، مرتب‌سازی، کپی و خروجی CSV
    OutputConsole    کنسول خروجی تک‌فاصله با رنگ‌بندی و نوار ابزار
    StatTile         کاشی نمایش یک عدد کلیدی
    KeyValueGrid     فهرست «برچسب: مقدار»
    EmptyState       حالت خالی با راهنمای اقدام بعدی
    Toast            پیام شناور غیرمزاحم
    Spinner          نشانگر بارگذاری
"""

import csv
import time

from PyQt6.QtWidgets import (
    QAbstractItemView, QCheckBox, QDialog, QFileDialog, QFrame,
    QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMenu,
    QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)
from PyQt6.QtCore import (
    QEasingCurve, QPropertyAnimation, QRectF, Qt, QTimer, pyqtSignal,
)
from PyQt6.QtGui import (
    QColor, QCursor, QFont, QGuiApplication, QPainter, QPen,
)

import ui_utils
from theme import COLORS, tr
from ui_utils import add_shadow, qc, right_hug, rlabel
from widgets_basic import AvatarBadge, Icon
from buttons import IconButton, PillButton

#: زنجیره‌ی فونت تک‌فاصله برای IP، پورت و خروجی دستور.
#: «Tahoma» عمداً ته زنجیره است: فونت‌های تک‌فاصله گلیف فارسی/عربی ندارند و
#: بدون این پشتیبان، متن فارسیِ داخل کنسول با حروفِ جدا و بی‌اتصال رندر می‌شود.
MONO_FAMILIES = ["JetBrains Mono", "Cascadia Mono", "Consolas", "Courier New", "Tahoma"]
MONO_FAMILY = ", ".join(f"'{f}'" for f in MONO_FAMILIES) + ", monospace"


def mono_font(size=11):
    """QFont تک‌فاصله با زنجیره‌ی پشتیبانِ واقعی.

    مهم: `font-family` در استایل‌شیت Qt فقط *اولین* خانواده‌ی موجود را
    برمی‌دارد و زنجیره‌ی پشتیبان ندارد؛ یعنی چون Consolas نصب است، متن فارسی
    هم به Consolas می‌رفت و چون گلیف عربی ندارد، شکسته دیده می‌شد.
    `QFont.setFamilies` برعکس، یک زنجیره‌ی واقعیِ حرف‌به‌حرف می‌سازد.
    """
    font = QFont()
    font.setFamilies(MONO_FAMILIES)
    font.setPointSizeF(size)
    return font


# ---------------------------------------------------------------------------
# ورودی‌ها
# ---------------------------------------------------------------------------

def input_field(placeholder="", accent=None, height=36, ltr=False, text=""):
    """QLineEdit با استایل یکسان برنامه."""
    accent = accent or COLORS["primary_lime"]
    field = QLineEdit()
    field.setPlaceholderText(tr(placeholder))
    field.setFixedHeight(height)
    field.setText(text)
    if ltr:
        field.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        field.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        field.setFont(mono_font(9.5))
    field.setStyleSheet(f"""
        QLineEdit {{
            background-color: {COLORS['input_background']};
            border: 1px solid {COLORS['border']};
            border-radius: 10px;
            padding: 0 12px;
            color: {COLORS['primary_text']};
            font-size: 12px;
        }}
        QLineEdit:hover {{ border: 1px solid {COLORS['border_hover']}; }}
        QLineEdit:focus {{ border: 1.5px solid {accent}; }}
        QLineEdit:disabled {{ color: {COLORS['muted_text']}; }}
    """)
    return field


def text_area(placeholder="", height=120, mono=True):
    box = QPlainTextEdit()
    box.setPlaceholderText(tr(placeholder))
    box.setMinimumHeight(height)
    box.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    opt = box.document().defaultTextOption()
    opt.setAlignment(Qt.AlignmentFlag.AlignLeft)
    box.document().setDefaultTextOption(opt)
    if mono:
        box.setFont(mono_font(9.5))
    box.setStyleSheet(f"""
        QPlainTextEdit {{
            background-color: {COLORS['input_background']};
            border: 1px solid {COLORS['border']};
            border-radius: 10px;
            padding: 8px 10px;
            color: {COLORS['primary_text']};
            font-size: 12px;
        }}
        QPlainTextEdit:focus {{ border: 1.5px solid {COLORS['primary_lime']}; }}
    """)
    return box


def checkbox(text, checked=False, accent=None):
    accent = accent or COLORS["primary_lime"]
    box = QCheckBox(tr(text))
    box.setChecked(checked)
    box.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
    box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    box.setStyleSheet(f"""
        QCheckBox {{ color: {COLORS['secondary_text']}; font-size: 12px; spacing: 8px; }}
        QCheckBox::indicator {{
            width: 16px; height: 16px; border-radius: 5px;
            border: 1px solid {COLORS['border_hover']};
            background-color: {COLORS['input_background']};
        }}
        QCheckBox::indicator:checked {{
            background-color: {accent};
            border: 1px solid {accent};
        }}
        QCheckBox::indicator:hover {{ border: 1px solid {accent}; }}
    """)
    return box


def primary_button(text, accent=None, icon=None, width=None, height=36):
    """دکمه‌ی اصلی هر کارت — پررنگ و پرکنتراست."""
    accent = accent or COLORS["primary_lime"]
    return PillButton(text, qc(accent, 42).name(QColor.NameFormat.HexArgb),
                      qc(accent, 150).name(QColor.NameFormat.HexArgb),
                      accent, qc(accent, 70).name(QColor.NameFormat.HexArgb),
                      w=width, h=height, icon=icon)


def ghost_button(text, icon=None, width=None, height=34):
    """دکمه‌ی ثانویه — کم‌رنگ، برای اقدام‌های فرعی."""
    return PillButton(text, "transparent", COLORS["border"], COLORS["secondary_text"],
                      qc(QColor(COLORS["primary_text"]), 16).name(QColor.NameFormat.HexArgb),
                      w=width, h=height, icon=icon)


def danger_button(text, icon=None, width=None, height=34):
    accent = COLORS["danger"]
    return PillButton(text, qc(accent, 30).name(QColor.NameFormat.HexArgb),
                      qc(accent, 130).name(QColor.NameFormat.HexArgb),
                      accent, qc(accent, 60).name(QColor.NameFormat.HexArgb),
                      w=width, h=height, icon=icon)


def divider(vertical=False):
    line = QFrame()
    if vertical:
        line.setFixedWidth(1)
    else:
        line.setFixedHeight(1)
    line.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
    return line


def mono_label(text, size=12, color=None, selectable=True):
    label = QLabel(text)
    label.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    label.setFont(mono_font(size * 0.78))
    label.setStyleSheet(f"color: {color or COLORS['primary_text']};")
    if selectable:
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


# ---------------------------------------------------------------------------
# کارت بخش
# ---------------------------------------------------------------------------

class SectionCard(QFrame):
    """کارت استاندارد: نوار تاکید بالا، سربرگ با آیکون، و بدنه‌ی آزاد.

    استفاده:
        card = SectionCard("تنظیم IP", "wifi", accent=COLORS["cyan"],
                           subtitle="IP ثابت یا خودکار")
        card.body.addWidget(...)
        card.add_action(button)
    """

    def __init__(self, title, icon="server", subtitle="", accent=None,
                 collapsible=False, parent=None):
        super().__init__(parent)
        self.accent = accent or COLORS["primary_lime"]
        self.setObjectName("sectionCard")
        self.setStyleSheet(f"""
            QFrame#sectionCard {{
                background-color: {COLORS['card_background']};
                border: 1px solid {COLORS['border']};
                border-top: 2px solid {self.accent};
                border-radius: 14px;
            }}
            QFrame#sectionCard:hover {{
                border: 1px solid {COLORS['border_hover']};
                border-top: 2px solid {self.accent};
            }}
        """)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 13, 16, 15)
        outer.setSpacing(11)

        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(AvatarBadge(icon, self.accent, 34), 0, Qt.AlignmentFlag.AlignVCenter)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addLayout(right_hug(rlabel(title, 13, COLORS["primary_text"], QFont.Weight.Bold)))
        if subtitle:
            self.subtitle_label = rlabel(subtitle, 10, COLORS["muted_text"])
            titles.addLayout(right_hug(self.subtitle_label))
        else:
            self.subtitle_label = None
        head.addLayout(titles, 1)

        self.actions = QHBoxLayout()
        self.actions.setSpacing(7)
        head.addLayout(self.actions, 0)
        outer.addLayout(head)

        self._sep = divider()
        outer.addWidget(self._sep)

        self.body_widget = QWidget()
        self.body_widget.setStyleSheet("background: transparent;")
        self.body = QVBoxLayout(self.body_widget)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(9)
        outer.addWidget(self.body_widget, 1)

        self._collapsed = False
        if collapsible:
            self._toggle = IconButton("chevron_left", 26, COLORS["muted_text"], border=False)
            self._toggle.clicked.connect(self.toggle)
            self.actions.addWidget(self._toggle)

    def add_action(self, widget):
        self.actions.addWidget(widget)
        return widget

    def set_subtitle(self, text):
        if self.subtitle_label is not None:
            self.subtitle_label.setText(tr(text))

    def toggle(self):
        self._collapsed = not self._collapsed
        self.body_widget.setVisible(not self._collapsed)
        self._sep.setVisible(not self._collapsed)


# ---------------------------------------------------------------------------
# تب‌ها
# ---------------------------------------------------------------------------

class SegmentedTabs(QWidget):
    """نوار تب افقی به سبک قرص (pill).

    چرا QTabWidget نه: استایل‌دهی کاملِ QTabBar در Qt به‌شدت محدود است (شکل
    گوشه‌ها، فاصله‌ها و رنگ حالت انتخاب به‌سختی کنترل می‌شوند) و نتیجه با بقیه‌ی
    برنامه هم‌خانواده به نظر نمی‌رسید.
    """

    changed = pyqtSignal(int)

    def __init__(self, labels, accent=None, parent=None):
        super().__init__(parent)
        self.accent = accent or COLORS["primary_lime"]
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setFixedHeight(42)
        self.setStyleSheet(f"""
            QWidget {{ background-color: {COLORS['inner_card_background']}; border-radius: 11px; }}
        """)
        row = QHBoxLayout(self)
        row.setContentsMargins(4, 4, 4, 4)
        row.setSpacing(3)

        self.buttons = []
        for index, label in enumerate(labels):
            button = QPushButton(tr(label))
            button.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
            button.setCheckable(True)
            button.setFixedHeight(34)
            button.clicked.connect(lambda _=False, i=index: self.set_current(i))
            row.addWidget(button)
            self.buttons.append(button)
        row.addStretch(1)

        for i,button in enumerate(self.buttons):
            button.setToolTip(f"Alt+{i+1}  •  {button.text()}")
            button.setShortcut(f"Alt+{i+1}")
        self._current = -1
        if self.buttons:
            self.set_current(0)

    def set_current(self, index):
        if index == self._current and index >= 0:
            self.buttons[index].setChecked(True)
            return
        if not (0 <= index < len(self.buttons)):
            return
        self._current = index
        for i, button in enumerate(self.buttons):
            active = i == index
            button.setChecked(active)
            if active:
                button.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {qc(self.accent, 40).name(QColor.NameFormat.HexArgb)};
                        border: 1px solid {qc(self.accent, 130).name(QColor.NameFormat.HexArgb)};
                        border-radius: 9px; color: {self.accent};
                        font-size: 12px; font-weight: 700; padding: 0 16px;
                    }}
                """)
            else:
                button.setStyleSheet(f"""
                    QPushButton {{
                        background: transparent; border: 1px solid transparent;
                        border-radius: 9px; color: {COLORS['secondary_text']};
                        font-size: 12px; padding: 0 16px;
                    }}
                    QPushButton:hover {{ color: {COLORS['primary_text']};
                        background-color: {qc(QColor(COLORS['primary_text']), 12).name(QColor.NameFormat.HexArgb)}; }}
                """)
        self.changed.emit(index)

    def current(self):
        return self._current


# ---------------------------------------------------------------------------
# جدول داده
# ---------------------------------------------------------------------------

class SortItem(QTableWidgetItem):
    def __lt__(self,other):
        try:
            return float(self.text().strip("\u202a\u202c")) < float(other.text().strip("\u202a\u202c"))
        except ValueError:
            return super().__lt__(other)


class DataTable(QTableWidget):
    """جدول داده‌ی آماده: فیلتر متنی، مرتب‌سازی، کپی و خروجی CSV.

    `columns` فهرستی از `(عنوان، عرض)` است؛ عرض `0` یعنی ستون کشسان.
    داده‌ی هر ردیف علاوه بر متن، می‌تواند شیء پایتون هم همراه داشته باشد
    (`set_rows(rows, payloads=...)`) تا کلیک روی ردیف به داده‌ی اصلی برسد.
    """

    row_activated = pyqtSignal(object)

    def __init__(self, columns, accent=None, row_height=34, parent=None):
        super().__init__(parent)
        self.accent = accent or COLORS["primary_lime"]
        self._columns = columns
        self._payloads = []
        self._all_rows = []
        self._all_payloads = []

        self.setColumnCount(len(columns))
        self.setHorizontalHeaderLabels([tr(c[0]) for c in columns])
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(row_height)
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSortingEnabled(True)
        self.setWordWrap(False)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)
        self.cellDoubleClicked.connect(self._on_double_click)

        header = self.horizontalHeader()
        header.setHighlightSections(False)
        header.setFixedHeight(38)
        header.setMinimumSectionSize(96)
        header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        for index, (_, width) in enumerate(columns):
            if width:
                self.setColumnWidth(index, width)
                header.setSectionResizeMode(index, QHeaderView.ResizeMode.Interactive)
            else:
                header.setSectionResizeMode(index, QHeaderView.ResizeMode.Stretch)

        self._apply_style()

    def _apply_style(self):
        alt = qc(QColor(COLORS["primary_text"]), 8).name(QColor.NameFormat.HexArgb)
        self.setStyleSheet(f"""
            QTableWidget {{
                background-color: transparent;
                border: 1px solid {COLORS['border']};
                border-radius: 11px;
                gridline-color: transparent;
                color: {COLORS['primary_text']};
                font-size: 12px;
                outline: none;
            }}
            QHeaderView {{background: transparent;}}
            QTableWidget::item {{ padding: 4px 9px; border: none; }}
            QTableWidget::item:selected {{
                background-color: {qc(self.accent, 40).name(QColor.NameFormat.HexArgb)};
                color: {COLORS['primary_text']};
            }}
            QTableWidget {{ alternate-background-color: {alt}; }}
            QHeaderView::section {{
                background-color: {COLORS['inner_card_background']};
                color: {COLORS['muted_text']};
                border: none;
                border-bottom: 1px solid {COLORS['border']};
                padding: 6px 9px;
                font-size: 11px;
                font-weight: 700;
            }}
            QHeaderView::section:first {{ border-top-right-radius: 10px; }}
            QHeaderView::section:last {{ border-top-left-radius: 10px; }}
        """)

    # -- داده --------------------------------------------------------------

    def set_rows(self, rows, payloads=None, colors=None):
        """کل محتوای جدول را جایگزین می‌کند.

        `colors` می‌تواند `{(row, col): رنگ}` یا `{row: رنگ}` باشد تا مثلاً
        ردیف‌های «قطع» قرمز و «متصل» سبز دیده شوند.
        """
        self._all_rows = [list(r) for r in rows]
        self._all_payloads = list(payloads or [None] * len(rows))
        self._colors = colors or {}
        self._render(self._all_rows, self._all_payloads, self._colors)

    def _render(self, rows, payloads, colors=None):
        colors = colors or {}
        # A refresh can replace the record at a selected index.
        self.setCurrentCell(-1, -1)
        self.clearSelection()
        self.setSortingEnabled(False)
        self.setRowCount(len(rows))
        self._payloads = payloads
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                item = SortItem()
                item.setData(Qt.ItemDataRole.UserRole, r)
                item.setToolTip(str(value or ""))
                text = "" if value is None else str(value)
                # ستون‌های حاوی داده‌ی لاتین (IP، پورت، MAC، «229 Mbps») باید
                # چپ‌چین و تک‌فاصله باشند. صرفِ چپ‌چین‌کردن کافی نیست: در یک
                # ویجت RTL، رشته‌ای مثل «229 Mbps» با ترتیب معکوس («Mbps 229»)
                # نمایش داده می‌شود. علامت‌های جهت‌دهیِ یونیکد این را از ریشه
                # حل می‌کنند و متن دقیقاً همان‌طور که هست دیده می‌شود.
                if _looks_latin(text):
                    item.setText(ltr(text))
                    item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                    item.setFont(mono_font(8.6))
                else:
                    item.setText(text)
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                color = colors.get((r, c)) or colors.get(r)
                if color:
                    item.setForeground(QColor(color))
                self.setItem(r, c, item)
        self.setSortingEnabled(True)

    def filter(self, text):
        """ردیف‌ها را بر اساس متن جست‌وجو محدود می‌کند (روی همه‌ی ستون‌ها)."""
        text = (text or "").strip().lower()
        if not text:
            self._render(self._all_rows, self._all_payloads, getattr(self,"_colors",{}))
            return
        tokens = text.split()
        rows, payloads, colors = [], [], {}
        for idx,(row,payload) in enumerate(zip(self._all_rows, self._all_payloads)):
            haystack = " ".join(str(v) for v in row).lower()
            if all(token in haystack for token in tokens):
                for c in range(len(row)):
                    color = self._colors.get((idx,c)) or self._colors.get(idx)
                    if color:
                        colors[len(rows),c] = color
                rows.append(row)
                payloads.append(payload)
        self._render(rows, payloads, colors)

    def selected_payload(self):
        row = self.currentRow()
        if 0 <= row < len(self._payloads):
            item = self.item(row, 0)
            if item is not None and item.isSelected():
                return self._payloads[item.data(Qt.ItemDataRole.UserRole)]
        return None

    def row_count(self):
        return len(self._all_rows)

    # -- تعامل -------------------------------------------------------------

    def _on_double_click(self, row, _column):
        if 0 <= row < len(self._payloads):
            self.row_activated.emit(self._payloads[self.item(row, 0).data(Qt.ItemDataRole.UserRole)])

    def _context_menu(self, position):
        menu = QMenu(self)
        menu.setStyleSheet(_menu_style())
        copy_cell = menu.addAction("کپی این خانه")
        copy_row = menu.addAction("کپی کل ردیف")
        menu.addSeparator()
        export = menu.addAction("خروجی CSV…")
        action = menu.exec(self.viewport().mapToGlobal(position))
        if action == copy_cell:
            item = self.itemAt(position)
            if item:
                QGuiApplication.clipboard().setText(item.text())
        elif action == copy_row:
            row = self.rowAt(position.y())
            if row >= 0:
                values = [self.item(row, c).text() if self.item(row, c) else "" for c in range(self.columnCount())]
                QGuiApplication.clipboard().setText("\t".join(values))
        elif action == export:
            self.export_csv()

    def keyPressEvent(self, event):
        # Ctrl+C کل ردیف انتخاب‌شده را کپی می‌کند، نه فقط خانه‌ی زیر مکان‌نما —
        # چیزی که هنگام کپی یک اتصال یا یک قانون فایروال واقعاً لازم است.
        if event.key() == Qt.Key.Key_C and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            row = self.currentRow()
            if row >= 0:
                values = [self.item(row, c).text() if self.item(row, c) else "" for c in range(self.columnCount())]
                QGuiApplication.clipboard().setText("\t".join(values))
                return
        super().keyPressEvent(event)

    @staticmethod
    def _csv_value(item):
        value = item.text().strip("\u202a\u202c") if item else ""
        if value.lstrip().startswith(("=", "+", "-", "@")):
            try:
                float(value)
            except ValueError:
                return "'" + value
        return value

    def export_csv(self, suggested="network-data.csv"):
        if not self.rowCount():
            toast(self, "ردیفی برای ذخیره وجود ندارد.", "info")
            return False
        path, _ = QFileDialog.getSaveFileName(self, tr("ذخیره‌ی خروجی"), suggested, "CSV (*.csv)")
        if not path:
            return False
        try:
            # utf-8-sig تا اکسل فارسی فایل را درست باز کند (بدون BOM حروف
            # فارسی در اکسل به‌صورت علامت سوال دیده می‌شوند).
            with open(path, "w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow([c[0] for c in self._columns])
                for r in range(self.rowCount()):
                    if not self.isRowHidden(r):
                        writer.writerow([self._csv_value(self.item(r, c)) for c in range(self.columnCount())])
            toast(self, "فایل CSV ذخیره شد.")
            return True
        except OSError:
            toast(self, "فایل ذخیره نشد. مسیر و دسترسی نوشتن را بررسی کنید.", "error")
            return False


def ltr(text):
    """متن لاتین را در یک «جاسازی چپ‌به‌راست» می‌پیچد.

    بدون این، رشته‌هایی مثل `229 Mbps` یا `1.1.1.1, 8.8.8.8` داخل ویجت‌های
    راست‌به‌چپ با ترتیب معکوس دیده می‌شوند — چون الگوریتم دوجهته‌ی یونیکد
    جهتِ پاراگراف را RTL می‌گیرد و اجزای خنثی (فاصله، کاما) را به آن می‌چسباند.
    """
    text = str(text)
    if not text:
        return text
    return f"‪{text}‬"


def _looks_latin(text):
    """آیا این مقدار داده‌ی لاتین/عددی است (IP، MAC، پورت، وضعیت)؟"""
    if not text:
        return False
    stripped = text.strip()
    if not stripped:
        return False
    return all(ord(ch) < 0x0590 for ch in stripped)


def _menu_style():
    return f"""
        QMenu {{
            background-color: {COLORS['card_background_elevated']};
            border: 1px solid {COLORS['border_hover']};
            border-radius: 10px; padding: 5px;
            color: {COLORS['primary_text']}; font-size: 12px;
        }}
        QMenu::item {{ padding: 6px 22px; border-radius: 7px; }}
        QMenu::item:selected {{
            background-color: {qc(QColor(COLORS['primary_lime']), 40).name(QColor.NameFormat.HexArgb)};
        }}
        QMenu::separator {{ height: 1px; background: {COLORS['border']}; margin: 4px 8px; }}
    """


# ---------------------------------------------------------------------------
# کنسول خروجی
# ---------------------------------------------------------------------------

class OutputConsole(QWidget):
    """کنسول خروجی دستور: تک‌فاصله، رنگ‌بندی سبک، و نوار ابزار کپی/پاک/ذخیره."""

    KIND_COLORS = {
        "info": "secondary_text",
        "ok": "success",
        "warn": "warning",
        "error": "danger",
        "cmd": "cyan",
        "dim": "muted_text",
    }

    def __init__(self, placeholder="خروجی اینجا نمایش داده می‌شود…", height=180,
                 toolbar=True, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)

        if toolbar:
            bar = QHBoxLayout()
            bar.setSpacing(6)
            self.status = rlabel("", 10, COLORS["muted_text"])
            bar.addWidget(self.status, 1)
            for name, tip, slot in (
                ("copy", "کپی خروجی", self.copy_all),
                ("trash", "پاک‌کردن", self.clear),
            ):
                button = IconButton(name, 26, COLORS["muted_text"], border=False)
                button.setToolTip(tr(tip))
                button.clicked.connect(slot)
                bar.addWidget(button)
            outer.addLayout(bar)
        else:
            self.status = None

        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setPlaceholderText(tr(placeholder))
        self.view.setMinimumHeight(height)
        self.view.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.view.setFont(mono_font(9.5))
        self.view.setStyleSheet(f"""
            QPlainTextEdit {{
                background-color: {COLORS['inner_card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 10px;
                padding: 9px 11px;
                color: {COLORS['secondary_text']};
                selection-background-color: {qc(QColor(COLORS['primary_lime']), 70).name(QColor.NameFormat.HexArgb)};
            }}
        """)
        outer.addWidget(self.view, 1)

    def append_line(self, text, kind="info"):
        color = COLORS.get(self.KIND_COLORS.get(kind, "secondary_text"), COLORS["secondary_text"])
        safe = (text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self.view.appendHtml(f'<span style="color:{color};">{safe}</span>')
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())

    def append_block(self, text, kind="info"):
        for line in (text or "").split("\n"):
            self.append_line(line, kind)

    def set_text(self, text):
        self.view.setPlainText(text or "")

    def clear(self):
        self.view.clear()
        self.set_status("")

    def copy_all(self):
        QGuiApplication.clipboard().setText(self.view.toPlainText())
        self.set_status("در کلیپ‌بورد کپی شد.")

    def set_status(self, text, kind="dim"):
        if self.status is not None:
            self.status.setText(tr(text))
            color = COLORS.get(self.KIND_COLORS.get(kind, "muted_text"), COLORS["muted_text"])
            self.status.setStyleSheet(f"color: {color}; font-size: 10px;")

    def is_empty(self):
        return not self.view.toPlainText().strip()


# ---------------------------------------------------------------------------
# نمایش داده
# ---------------------------------------------------------------------------

class StatTile(QFrame):
    """کاشی یک عدد کلیدی: مقدار بزرگ + برچسب + آیکون اختیاری."""

    def __init__(self, label, value="—", accent=None, icon=None, suffix="", parent=None):
        super().__init__(parent)
        accent = accent or COLORS["primary_lime"]
        self._accent = accent
        self.setObjectName("statTile")
        self.setStyleSheet(f"""
            QFrame#statTile {{
                background-color: {COLORS['inner_card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 11px;
            }}
        """)
        self.setMinimumWidth(112)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 9, 12, 9)
        row.setSpacing(9)

        if icon:
            row.addWidget(AvatarBadge(icon, accent, 30), 0, Qt.AlignmentFlag.AlignVCenter)

        column = QVBoxLayout()
        column.setSpacing(1)
        self.value_label = QLabel(str(value))
        self.value_label.setTextFormat(Qt.TextFormat.PlainText)
        self.value_label.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.value_label.setStyleSheet(f"color: {accent}; font-size: 17px; font-weight: 700;")
        column.addWidget(self.value_label)
        self.label_widget = rlabel(label, 10, COLORS["muted_text"])
        column.addLayout(right_hug(self.label_widget))
        row.addLayout(column, 1)
        self._suffix = suffix

    def set_value(self, value, accent=None):
        text = "—" if value in (None, "") else f"{value}{self._suffix}"
        self.value_label.setText(str(text))
        if accent:
            self._accent = accent
            self.value_label.setStyleSheet(f"color: {accent}; font-size: 17px; font-weight: 700;")

    def set_label(self, text):
        self.label_widget.setText(tr(text))


class KeyValueGrid(QWidget):
    """فهرست «برچسب: مقدار» با ترازبندی درست در چیدمان راست‌به‌چپ."""

    def __init__(self, pairs=None, columns=1, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(18)
        self._grid.setVerticalSpacing(7)
        self._columns = max(1, columns)
        self._rows = {}
        if pairs:
            self.set_pairs(pairs)

    def set_pairs(self, pairs):
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._rows.clear()
        for index, (key, value) in enumerate(pairs):
            row, column = divmod(index, self._columns)
            cell = QWidget()
            cell.setStyleSheet("background: transparent;")
            line = QHBoxLayout(cell)
            line.setContentsMargins(0, 0, 0, 0)
            line.setSpacing(8)
            line.addWidget(rlabel(key, 11, COLORS["muted_text"]), 0)
            value_label = (mono_label(str(value), 11, COLORS["primary_text"])
                           if _looks_latin(str(value))
                           else rlabel(str(value), 11, COLORS["primary_text"]))
            line.addStretch(1)
            line.addWidget(value_label, 0)
            self._rows[key] = value_label
            # بدون سقف عرض، در یک کارت پهن هر سلول نصف صفحه می‌شود و برچسب و
            # مقدار با یک شکاف بزرگ و زشت از هم جدا می‌افتند.
            cell.setMaximumWidth(430)
            self._grid.addWidget(cell, row, column)
        self._grid.setColumnStretch(self._columns, 1)

    def set_value(self, key, value):
        label = self._rows.get(key)
        if label is not None:
            label.setText(str(value))


class StatusPill(QLabel):
    """نشان وضعیت رنگی — «متصل»، «قطع»، «در حال بررسی»."""

    def __init__(self, text="", color=None, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.set_state(text, color or COLORS["muted_text"])

    def set_state(self, text, color=None):
        color = color or COLORS["muted_text"]
        self.setText(tr(text))
        self.setStyleSheet(f"""
            color: {color};
            background-color: {qc(QColor(color), 26).name(QColor.NameFormat.HexArgb)};
            border: 1px solid {qc(QColor(color), 110).name(QColor.NameFormat.HexArgb)};
            border-radius: 8px; padding: 2px 10px;
            font-size: 10.5px; font-weight: 700;
        """)


class EmptyState(QWidget):
    """حالت خالی: به‌جای یک باکس سفیدِ بی‌معنی، بگو چه خبر است و بعد چه کند."""

    def __init__(self, title, description="", icon="search", action=None, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        column = QVBoxLayout(self)
        column.setContentsMargins(20, 26, 20, 26)
        column.setSpacing(8)
        column.setAlignment(Qt.AlignmentFlag.AlignCenter)

        badge = AvatarBadge(icon, COLORS["muted_text"], 46)
        column.addWidget(badge, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addSpacing(10)

        title_label = rlabel(title, 13, COLORS["secondary_text"], QFont.Weight.Bold)
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        column.addWidget(title_label)

        if description:
            desc = rlabel(description, 11, COLORS["muted_text"], wrap=True)
            desc.setMinimumWidth(430)
            desc.setMaximumWidth(560)
            column.addWidget(desc, 0, Qt.AlignmentFlag.AlignHCenter)

        if action is not None:
            column.addSpacing(4)
            column.addWidget(action, 0, Qt.AlignmentFlag.AlignHCenter)


class Spinner(QWidget):
    """نشانگر بارگذاری چرخان — سبک‌تر و تمیزتر از QProgressBar نامعین."""

    def __init__(self, size=18, color=None, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._angle = 0
        self._color = QColor(color or COLORS["primary_lime"])
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.hide()

    def start(self):
        self.show()
        if not self._timer.isActive():
            self._timer.start(28)

    def stop(self):
        self._timer.stop()
        self.hide()

    def _tick(self):
        self._angle = (self._angle + 12) % 360
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(self._color, 2.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        rect = QRectF(2, 2, self.width() - 4, self.height() - 4)
        painter.drawArc(rect, -self._angle * 16, 100 * 16)


class ProgressStrip(QWidget):
    """نوار پیشرفت باریک و بی‌سروصدا (بالای کارت‌ها هنگام بارگذاری)."""

    def __init__(self, accent=None, parent=None):
        super().__init__(parent)
        self.setFixedHeight(3)
        self._accent = QColor(accent or COLORS["primary_lime"])
        self._value = 0.0
        self._indeterminate = False
        self._offset = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.hide()

    def start(self):
        self._indeterminate = True
        self.show()
        self._timer.start(16)

    def set_value(self, fraction):
        self._indeterminate = False
        self._timer.stop()
        self._value = max(0.0, min(1.0, fraction))
        self.show()
        self.update()

    def stop(self):
        self._timer.stop()
        self.hide()

    def _tick(self):
        self._offset = (self._offset + 0.012) % 1.0
        self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(qc(QColor(COLORS["border"]).name(), 60))
        painter.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 1.5, 1.5)
        painter.setBrush(self._accent)
        if self._indeterminate:
            width = self.width() * 0.28
            x = (self.width() + width) * self._offset - width
            painter.drawRoundedRect(QRectF(x, 0, width, self.height()), 1.5, 1.5)
        else:
            painter.drawRoundedRect(QRectF(0, 0, self.width() * self._value, self.height()), 1.5, 1.5)


# ---------------------------------------------------------------------------
# پیام شناور (Toast)
# ---------------------------------------------------------------------------

class Toast(QFrame):
    """پیام کوتاه شناور در پایین پنجره — بازخورد بدون قطع‌کردن کار کاربر."""

    _active = []

    def __init__(self, parent, text, kind="ok", duration=3200):
        super().__init__(parent)
        color = {"ok": COLORS["success"], "error": COLORS["danger"],
                 "warn": COLORS["warning"], "info": COLORS["cyan"]}.get(kind, COLORS["cyan"])
        icon_name = {"ok": "shield", "error": "info", "warn": "info", "info": "info"}.get(kind, "info")

        self.setObjectName("toast")
        self.setStyleSheet(f"""
            QFrame#toast {{
                background-color: {COLORS['card_background_elevated']};
                border: 1px solid {qc(QColor(color), 130).name(QColor.NameFormat.HexArgb)};
                border-right: 3px solid {color};
                border-radius: 11px;
            }}
        """)
        row = QHBoxLayout(self)
        row.setContentsMargins(13, 9, 13, 9)
        row.setSpacing(9)
        row.addWidget(Icon(icon_name, 15, color), 0, Qt.AlignmentFlag.AlignVCenter)
        label = rlabel(text, 12, COLORS["primary_text"], wrap=True)
        label.setMaximumWidth(430)
        row.addWidget(label, 1)

        add_shadow(self, blur=26, dy=6, color=QColor(0, 0, 0, 120))
        self.adjustSize()
        self._reposition()
        self.show()
        self.raise_()

        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(180)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.start()

        Toast._active.append(self)
        QTimer.singleShot(duration, self._dismiss)

    def _reposition(self):
        parent = self.parentWidget()
        if not parent:
            return
        index = len(Toast._active)
        x = (parent.width() - self.width()) // 2
        y = parent.height() - self.height() - 26 - index * (self.height() + 8)
        self.move(max(12, x), max(12, y))

    def _dismiss(self):
        if self not in Toast._active:
            return
        Toast._active.remove(self)
        fade = QPropertyAnimation(self, b"windowOpacity", self)
        fade.setDuration(180)
        fade.setStartValue(1.0)
        fade.setEndValue(0.0)
        fade.finished.connect(self.deleteLater)
        fade.start()
        self._fade_out = fade


def toast(widget, text, kind="ok", duration=3200):
    """پیام شناور روی پنجره‌ی اصلی نشان می‌دهد.

    عمداً به پنجره‌ی سطح‌بالا وصل می‌شود نه به ویجت صداکننده: اگر ویجت داخل یک
    ناحیه‌ی اسکرول باشد، پیام همراه اسکرول جابه‌جا می‌شد یا بیرون کادر می‌افتاد.
    """
    window = widget.window() if widget else None
    if window is None:
        return None
    return Toast(window, text, kind, duration)


def confirm(parent, title, message, danger=False, confirm_text="تایید", cancel_text="انصراف"):
    """دیالوگ تایید هم‌سبک با برنامه. خروجی: `True` اگر کاربر تایید کرد."""
    dialog = QDialog(parent)
    dialog.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Dialog)
    dialog.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    dialog.setModal(True)
    dialog.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

    shell = QVBoxLayout(dialog)
    shell.setContentsMargins(0, 0, 0, 0)
    card = QFrame()
    card.setObjectName("confirmCard")
    accent = COLORS["danger"] if danger else COLORS["primary_lime"]
    card.setStyleSheet(f"""
        QFrame#confirmCard {{
            background-color: {COLORS['card_background']};
            border: 1px solid {COLORS['border_hover']};
            border-top: 2px solid {accent};
            border-radius: 14px;
        }}
    """)
    add_shadow(card, blur=40, dy=10, color=QColor(0, 0, 0, 160))
    shell.addWidget(card)

    column = QVBoxLayout(card)
    column.setContentsMargins(20, 18, 20, 18)
    column.setSpacing(11)

    head = QHBoxLayout()
    head.setSpacing(10)
    head.addWidget(AvatarBadge("info" if not danger else "trash", accent, 34), 0)
    head.addLayout(right_hug(rlabel(title, 14, COLORS["primary_text"], QFont.Weight.Bold)), 1)
    column.addLayout(head)

    body = rlabel(message, 12, COLORS["secondary_text"], wrap=True)
    body.setMinimumWidth(360)
    body.setMaximumWidth(430)
    column.addWidget(body)

    buttons = QHBoxLayout()
    buttons.setSpacing(8)
    cancel = ghost_button(cancel_text, width=100)
    accept = (danger_button if danger else primary_button)(confirm_text, width=130)
    buttons.addStretch(1)
    buttons.addWidget(cancel)
    buttons.addWidget(accept)
    column.addLayout(buttons)

    cancel.clicked.connect(dialog.reject)
    accept.clicked.connect(dialog.accept)
    return dialog.exec() == QDialog.DialogCode.Accepted


# ---------------------------------------------------------------------------
# سربرگ صفحه و چیدمان
# ---------------------------------------------------------------------------

class PageHeader(QWidget):
    """سربرگ یکسان همه‌ی صفحه‌ها: عنوان، زیرعنوان و جای دکمه‌های سراسری."""

    def __init__(self, title, subtitle="", icon=None, accent=None, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        row = QHBoxLayout(self)
        row.setContentsMargins(2, 0, 2, 2)
        row.setSpacing(11)

        if icon:
            row.addWidget(AvatarBadge(icon, accent or COLORS["primary_lime"], 38), 0,
                          Qt.AlignmentFlag.AlignVCenter)

        column = QVBoxLayout()
        column.setSpacing(2)
        title_label = rlabel(title, 18, COLORS["primary_text"], QFont.Weight.Bold)
        title_label.setFont(ui_utils.pick_font(18, QFont.Weight.Bold))
        column.addLayout(right_hug(title_label))
        if subtitle:
            column.addLayout(right_hug(rlabel(subtitle, 11, COLORS["secondary_text"])))
        row.addLayout(column, 1)

        self.actions = QHBoxLayout()
        self.actions.setSpacing(7)
        row.addLayout(self.actions, 0)

    def add_action(self, widget):
        self.actions.addWidget(widget)
        return widget


class SearchBox(QWidget):
    """فیلد جست‌وجو با آیکون و دکمه‌ی پاک‌کردن."""

    changed = pyqtSignal(str)
    submitted = pyqtSignal(str)

    def __init__(self, placeholder="جست‌وجو…", accent=None, width=None, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self.field = input_field(placeholder, accent, height=36)
        if width:
            self.field.setFixedWidth(width)
        self.field.textChanged.connect(self.changed.emit)
        self.field.returnPressed.connect(lambda: self.submitted.emit(self.field.text()))
        # دکمه‌ی پاک‌کردنِ داخلِ خودِ فیلد — تمیزتر از یک دکمه‌ی جدا کنارش.
        self.field.setClearButtonEnabled(True)
        row.addWidget(self.field, 1)

    def text(self):
        return self.field.text()

    def set_text(self, value):
        self.field.setText(value)

    def setFocus(self):  # noqa: N802 — هم‌نام با API خود Qt
        self.field.setFocus()


def form_row(label, widget, label_width=118, hint=""):
    """یک ردیف فرم: برچسب راست‌چین با عرض ثابت + ورودی کشسان."""
    container = QWidget()
    container.setStyleSheet("background: transparent;")
    column = QVBoxLayout(container)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(3)

    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(9)
    label_widget = rlabel(label, 11, COLORS["secondary_text"])
    label_widget.setFixedWidth(label_width)
    row.addWidget(label_widget, 0)
    # ورودی‌ها کل عرض باقی‌مانده را می‌گیرند، ولی یک مقدارِ فقط-خواندنی (مثل
    # «MAC فعلی») نباید کشیده شود وگرنه متنش تا لبه‌ی مخالفِ کارت پرت می‌شود.
    if isinstance(widget, QLabel):
        row.addWidget(widget, 0)
        row.addStretch(1)
    else:
        row.addWidget(widget, 1)
    column.addLayout(row)

    if hint:
        hint_row = QHBoxLayout()
        hint_row.setContentsMargins(label_width + 9, 0, 0, 0)
        hint_row.addLayout(right_hug(rlabel(hint, 10, COLORS["muted_text"])))
        column.addLayout(hint_row)
    return container


def button_row(*widgets, align="left"):
    """ردیف دکمه‌ها با فاصله‌ی یکسان."""
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(8)
    if align == "left":
        row.addStretch(1)
    for widget in widgets:
        row.addWidget(widget)
    if align == "right":
        row.addStretch(1)
    return row


def scroll_page(content_widget):
    """محتوای یک صفحه را داخل ناحیه‌ی اسکرول نرم و شفاف می‌گذارد."""
    return ui_utils.make_scroll_area(content_widget, vertical_only=False)


def page_body(spacing=11, margins=(10, 0, 4, 6)):
    """ویجت ریشه‌ی محتوای هر صفحه با فاصله‌گذاری استاندارد."""
    widget = QWidget()
    widget.setStyleSheet("background: transparent;")
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return widget, layout


def human_bytes(size):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(size) < 1024 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} TB"


def human_time(timestamp):
    if not timestamp:
        return "—"
    return time.strftime("%H:%M:%S", time.localtime(timestamp))
