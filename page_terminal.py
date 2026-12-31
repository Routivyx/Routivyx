#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صفحه‌ی «مرکز فرمان» و ترمینال داخلی.

ایده‌ی اصلی: هر دستور شبکه‌ای که یک شبکه‌کار در ترمینال تایپ می‌کند، اینجا یک
فرم گرافیکی است. کاربر به‌جای حفظ‌کردن سوییچ‌ها فیلدها را پر می‌کند، دستور نهایی
را *می‌بیند* (تا یاد بگیرد) و با یک کلیک اجرا می‌کند. برای کارهای خارج از این
کاتالوگ هم یک ترمینال کامل با خروجی زنده در تب دوم هست.
"""

from i18n import tr, ui_direction

import os

from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QListWidget, QListWidgetItem, QVBoxLayout, QWidget,
)
from PyQt6.QtCore import QProcess, Qt
from PyQt6.QtGui import QColor, QFont, QGuiApplication

from theme import COLORS
from ui_utils import StyledComboBox, qc, right_hug, rlabel, style_combobox
import ui_kit as kit
from ui_kit import (
    OutputConsole, PageHeader, SearchBox, SectionCard, SegmentedTabs, StatusPill,
    confirm, form_row, ghost_button, input_field, primary_button, danger_button, toast,
)
from tasks import run_task

from netkit import adapters as nk_adapters
from netkit import commands as nk_commands
from netkit import runner as nk_runner


class TerminalPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(ui_direction())
        self._adapter_names = []
        self._current_command = None
        self._field_widgets = {}
        self._running_task = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.header = PageHeader(
            tr('مرکز فرمان'), tr('همه‌ی دستورهای شبکه‌ی ویندوز، به‌صورت فرم گرافیکی — بدون حفظ‌کردن سوییچ‌ها'),
            icon="terminal", accent=COLORS["cyan"])
        self.admin_pill = StatusPill("", COLORS["muted_text"])
        self.header.add_action(self.admin_pill)
        root.addWidget(self.header)

        self.tabs = SegmentedTabs([tr('کتابخانه‌ی دستورها'), tr('ترمینال')], accent=COLORS["cyan"])
        self.tabs.changed.connect(self._on_tab)
        root.addWidget(self.tabs)

        host = QWidget()
        host.setStyleSheet("background: transparent;")
        self.stack_layout = QVBoxLayout(host)
        self.stack_layout.setContentsMargins(0, 0, 0, 0)
        self.stack_layout.setSpacing(0)
        root.addWidget(host, 1)

        self.panels = [self._build_library_panel(), self._build_terminal_panel()]
        for panel in self.panels:
            self.stack_layout.addWidget(panel)
            panel.hide()
        self.panels[0].show()

        run_task(self, nk_runner.is_admin, on_done=self._on_admin_state)
        run_task(self, nk_adapters.adapter_names, on_done=self._on_adapter_names)

    def _on_tab(self, index):
        for i, panel in enumerate(self.panels):
            panel.setVisible(i == index)

    def _on_admin_state(self, is_admin):
        if is_admin:
            self.admin_pill.set_state(tr('اجرا با دسترسی ادمین'), COLORS["success"])
        else:
            self.admin_pill.set_state(tr('بدون دسترسی ادمین'), COLORS["warning"])
        self._is_admin = bool(is_admin)

    def _on_adapter_names(self, names):
        self._adapter_names = names or []
        # اگر همان لحظه یک دستورِ دارای فیلد «کارت شبکه» باز باشد، دوباره
        # ساخته می‌شود تا فهرست کارت‌ها خالی نماند.
        if self._current_command and any(f["type"] == "adapter" for f in self._current_command["fields"]):
            self._select_command(self._current_command)

    # -------------------------------------------- تب ۱: کتابخانه‌ی دستورها
    def _build_library_panel(self):
        panel = QWidget()
        panel.setStyleSheet("background: transparent;")
        row = QHBoxLayout(panel)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)

        # ستون راست: جست‌وجو، دسته‌ها و فهرست دستورها
        left_card = SectionCard(tr('دستورهای موجود'), "list", accent=COLORS["cyan"],
                                subtitle=tr('{} دستور آماده در {} دسته').format(len(nk_commands.COMMANDS), len(nk_commands.CATEGORIES)))
        left_card.setFixedWidth(340)
        self.command_search = SearchBox(tr('جست‌وجو در دستورها…'), COLORS["cyan"])
        self.command_search.changed.connect(self._filter_commands)
        left_card.body.addWidget(self.command_search)

        self.category_combo = style_combobox(StyledComboBox(), COLORS["cyan"], height=34)
        self.category_combo.addItem(tr('همه‌ی دسته‌ها'), "")
        for key in nk_commands.CATEGORY_ORDER:
            self.category_combo.addItem(nk_commands.CATEGORIES[key], key)
        self.category_combo.currentIndexChanged.connect(lambda _index: self._filter_commands())
        left_card.body.addWidget(self.category_combo)

        self.command_list = QListWidget()
        self.command_list.setLayoutDirection(ui_direction())
        self.command_list.setStyleSheet(f"""
            QListWidget {{
                background-color: {COLORS['inner_card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 10px;
                padding: 5px;
                outline: none;
                color: {COLORS['primary_text']};
                font-size: 12px;
            }}
            QListWidget::item {{ padding: 7px 10px; border-radius: 8px; }}
            QListWidget::item:hover {{
                background-color: {qc(QColor(COLORS['primary_text']), 14).name(QColor.NameFormat.HexArgb)};
            }}
            QListWidget::item:selected {{
                background-color: {qc(QColor(COLORS['cyan']), 44).name(QColor.NameFormat.HexArgb)};
                color: {COLORS['primary_text']};
            }}
        """)
        self.command_list.currentRowChanged.connect(self._on_list_row)
        left_card.body.addWidget(self.command_list, 1)
        row.addWidget(left_card)

        # ستون چپ: فرم دستور انتخاب‌شده + پیش‌نمایش + خروجی
        right = QWidget()
        right.setStyleSheet("background: transparent;")
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(10)

        self.form_card = SectionCard(tr('یک دستور را انتخاب کنید'), "manage", accent=COLORS["primary_lime"],
                                     subtitle=tr('از فهرست کنار، دستور موردنظر را انتخاب کنید'))
        self.admin_badge = StatusPill("", COLORS["muted_text"])
        self.admin_badge.hide()
        self.form_card.add_action(self.admin_badge)

        self.fields_host = QWidget()
        self.fields_host.setStyleSheet("background: transparent;")
        self.fields_layout = QVBoxLayout(self.fields_host)
        self.fields_layout.setContentsMargins(0, 0, 0, 0)
        self.fields_layout.setSpacing(7)
        self.form_card.body.addWidget(self.fields_host)

        self.preview = kit.mono_label("—", 12, COLORS["cyan"])
        self.preview.setWordWrap(True)
        preview_box = QFrame()
        preview_box.setObjectName("previewBox")
        preview_box.setStyleSheet(f"""
            QFrame#previewBox {{
                background-color: {COLORS['inner_card_background']};
                border: 1px dashed {qc(QColor(COLORS['cyan']), 110).name(QColor.NameFormat.HexArgb)};
                border-radius: 10px;
            }}
        """)
        preview_layout = QHBoxLayout(preview_box)
        preview_layout.setContentsMargins(11, 8, 11, 8)
        preview_layout.setSpacing(8)
        copy_button = kit.IconButton("copy", 26, COLORS["muted_text"], border=False)
        copy_button.setToolTip(tr('کپی دستور'))
        copy_button.clicked.connect(self._copy_command)
        preview_layout.addWidget(copy_button, 0)
        preview_layout.addWidget(self.preview, 1)
        self.form_card.body.addWidget(preview_box)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.btn_run = primary_button(tr('اجرای دستور'), COLORS["primary_lime"], icon="play",
                                      width=142, height=38)
        self.btn_run.clicked.connect(self._run_command)
        self.btn_run.setEnabled(False)
        self.btn_send_terminal = ghost_button(tr('فرستادن به ترمینال'), icon="terminal", width=168)
        self.btn_send_terminal.clicked.connect(self._send_to_terminal)
        self.btn_send_terminal.setEnabled(False)
        buttons.addStretch(1)
        buttons.addWidget(self.btn_send_terminal)
        buttons.addWidget(self.btn_run)
        self.form_card.body.addLayout(buttons)
        right_layout.addWidget(self.form_card)

        output_card = SectionCard(tr('خروجی'), "file", accent=COLORS["blue"])
        self.output = OutputConsole(tr('خروجی دستور اینجا نمایش داده می‌شود…'), height=130)
        output_card.body.addWidget(self.output, 1)
        right_layout.addWidget(output_card, 1)
        row.addWidget(right, 1)

        self._filter_commands()
        # اولین دستور از ابتدا انتخاب می‌شود تا کاربر با یک فرم خالی و بی‌معنی
        # روبه‌رو نشود و بلافاصله ببیند این صفحه چه کاری می‌کند.
        if self.command_list.count():
            self.command_list.setCurrentRow(0)
        return panel

    def open_command(self, command_id):
        """از بیرون (جعبه‌ابزار / پالت دستور): پریدن مستقیم روی یک دستور."""
        command = next((c for c in nk_commands.COMMANDS if c["id"] == command_id), None)
        if not command:
            return
        self.tabs.set_current(0)
        self._on_tab(0)
        self.command_search.set_text("")
        self.category_combo.setCurrentIndex(0)
        self._filter_commands()
        if command in self._visible_commands:
            self.command_list.setCurrentRow(self._visible_commands.index(command))
        self._select_command(command)

    def _filter_commands(self, _text=None):
        query = self.command_search.text()
        category = self.category_combo.currentData() or ""
        matches = nk_commands.search(query)
        if category:
            matches = [c for c in matches if c["category"] == category]
        self._visible_commands = matches

        self.command_list.blockSignals(True)
        self.command_list.clear()
        for command in matches:
            item = QListWidgetItem(command["title"])
            item.setToolTip(command["desc"])
            if command["admin"]:
                item.setText(f"{command['title']}  ⬤")
                item.setForeground(QColor(COLORS["warning"]))
            self.command_list.addItem(item)
        self.command_list.blockSignals(False)
        self.form_card.set_subtitle(tr('{} دستور مطابق جست‌وجو').format(len(matches)))

    def _on_list_row(self, row):
        if 0 <= row < len(self._visible_commands):
            self._select_command(self._visible_commands[row])

    def _select_command(self, command):
        self._current_command = command
        self.form_card.set_subtitle(command["desc"])
        # عنوان کارت را نمی‌شود مستقیم عوض کرد، پس زیرعنوان توضیح را می‌گیرد و
        # عنوان دستور را به‌صورت یک برچسب پررنگ بالای فیلدها می‌گذاریم.
        while self.fields_layout.count():
            item = self.fields_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._field_widgets = {}

        title = rlabel(command["title"], 13, COLORS["primary_text"], QFont.Weight.Bold)
        self.fields_layout.addLayout(right_hug(title))
        category_label = rlabel(nk_commands.CATEGORIES.get(command["category"], ""), 10,
                                COLORS["muted_text"])
        self.fields_layout.addLayout(right_hug(category_label))

        if command["admin"]:
            self.admin_badge.set_state(tr('نیازمند دسترسی ادمین'), COLORS["warning"])
            self.admin_badge.show()
        else:
            self.admin_badge.hide()

        for field in command["fields"]:
            widget = self._build_field(field)
            self._field_widgets[field["key"]] = widget
            self.fields_layout.addWidget(
                form_row(field["label"], widget, hint=field.get("hint", "")))

        self.btn_run.setEnabled(True)
        self.btn_send_terminal.setEnabled(True)
        self._update_preview()

    def _build_field(self, field):
        kind = field.get("type", "text")
        if kind == "select":
            combo = style_combobox(StyledComboBox(), COLORS["primary_lime"], height=34)
            for label, value in field.get("options", []):
                combo.addItem(label, value)
            index = combo.findData(field.get("default"))
            if index >= 0:
                combo.setCurrentIndex(index)
            combo.currentIndexChanged.connect(lambda _index: self._update_preview())
            return combo
        if kind == "adapter":
            combo = style_combobox(StyledComboBox(), COLORS["primary_lime"], height=34)
            combo.addItems(self._adapter_names)
            combo.currentIndexChanged.connect(lambda _index: self._update_preview())
            return combo
        ltr = kind in ("host", "port", "number", "path", "text")
        widget = input_field(field.get("placeholder", ""), COLORS["primary_lime"],
                             height=34, ltr=ltr, text=str(field.get("default", "")))
        widget.textChanged.connect(lambda _text: self._update_preview())
        return widget

    def _collect_values(self):
        values = {}
        for key, widget in self._field_widgets.items():
            if isinstance(widget, StyledComboBox):
                values[key] = widget.currentData() if widget.currentData() is not None else widget.currentText()
            else:
                values[key] = widget.text()
        return values

    def _build_current(self):
        if not self._current_command:
            return "", tr('دستوری انتخاب نشده است.')
        return nk_commands.build(self._current_command, self._collect_values())

    def _update_preview(self):
        line, error = self._build_current()
        if error:
            self.preview.setText(f"⚠ {error}")
            self.preview.setStyleSheet(f"color: {COLORS['warning']};")
            return
        shell = "PS>" if self._current_command["shell"] == "ps" else ">"
        self.preview.setText(f"{shell} {line}")
        self.preview.setStyleSheet(f"color: {COLORS['cyan']};")

    def _copy_command(self):
        line, error = self._build_current()
        if error:
            toast(self, error, "warn")
            return
        QGuiApplication.clipboard().setText(line)
        toast(self, tr('دستور در کلیپ‌بورد کپی شد.'), "ok")

    def _send_to_terminal(self):
        line, error = self._build_current()
        if error:
            toast(self, error, "warn")
            return
        self.tabs.set_current(1)
        self.terminal_input.setText(line)
        self.terminal_input.setFocus()

    def _run_command(self):
        command = self._current_command
        line, error = self._build_current()
        if error:
            toast(self, error, "warn")
            return
        if command["admin"] and not getattr(self, "_is_admin", False):
            if not confirm(self, tr('نیاز به دسترسی ادمین'),
                           tr('این دستور برای کار کردن به دسترسی مدیر سیستم نیاز دارد و احتمالاً با خطای «Access denied» برمی‌گردد. باز هم اجرا شود؟')):
                return

        self.output.clear()
        self.output.append_line(f"$ {line}", "cmd")
        self.output.set_status(tr('در حال اجرا…'))
        self.btn_run.setEnabled(False)

        runner_fn = nk_runner.run_ps if command["shell"] == "ps" else nk_runner.run
        self._running_task = run_task(
            self, runner_fn, line, timeout=command["timeout"],
            on_done=self._on_command_output,
            on_error=lambda message: self._on_command_output((-1, message)))

    def _on_command_output(self, result):
        self.btn_run.setEnabled(True)
        code, out = result if isinstance(result, tuple) else (-1, str(result))
        text = (out or "").strip()
        if text:
            self.output.append_block(text, "info" if code == 0 else "warn")
        if code == 0:
            self.output.set_status(tr('اجرا با موفقیت تمام شد.'), "ok")
        else:
            self.output.append_line(tr('— کد خروج: {}').format(code), "error")
            self.output.set_status(tr('دستور با خطا تمام شد.'), "error")

    # ------------------------------------------------------ تب ۲: ترمینال
    def _build_terminal_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(tr('ترمینال داخلی'), "terminal", accent=COLORS["primary_lime"],
                           subtitle=tr('هر دستوری که در CMD یا PowerShell می‌زنید، اینجا با خروجی زنده'))

        self.shell_combo = style_combobox(StyledComboBox(), COLORS["primary_lime"], height=34)
        self.shell_combo.addItem("PowerShell", "ps")
        self.shell_combo.addItem("Command Prompt", "cmd")
        self.shell_combo.setFixedWidth(170)
        card.actions.addWidget(self.shell_combo)
        clear_button = ghost_button(tr('پاک‌کردن'), icon="trash", width=104)
        clear_button.clicked.connect(lambda: self.terminal_output.clear())
        card.add_action(clear_button)

        self.cwd_label = kit.mono_label(os.path.expanduser("~"), 11, COLORS["muted_text"])
        card.body.addLayout(right_hug(self.cwd_label))

        self.terminal_output = OutputConsole(
            tr('دستور را در کادر پایین بنویسید و Enter بزنید…'), height=200, toolbar=False)
        card.body.addWidget(self.terminal_output, 1)

        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self.terminal_input = input_field("ipconfig /all", COLORS["primary_lime"],
                                          height=38, ltr=True)
        self.terminal_input.returnPressed.connect(self._run_terminal)
        self.terminal_input.installEventFilter(self)
        run_button = primary_button(tr('اجرا'), COLORS["primary_lime"], icon="play", width=104, height=38)
        run_button.clicked.connect(self._run_terminal)
        self.btn_terminal_stop = danger_button(tr('توقف'), icon="stop", width=96, height=38)
        self.btn_terminal_stop.clicked.connect(self._stop_terminal)
        self.btn_terminal_stop.setEnabled(False)
        input_row.addWidget(self.terminal_input, 1)
        input_row.addWidget(self.btn_terminal_stop, 0)
        input_row.addWidget(run_button, 0)
        card.body.addLayout(input_row)

        hint = rlabel(tr('راهنما: با ↑ و ↓ در تاریخچه‌ی دستورها جابه‌جا شوید · cd برای تغییر پوشه پشتیبانی می‌شود · clear برای پاک‌کردن صفحه'),
                      10, COLORS["muted_text"])
        card.body.addLayout(right_hug(hint))
        layout.addWidget(card, 1)

        self._history = []
        self._history_index = 0
        self._cwd = os.path.expanduser("~")
        self._process = None
        return kit.scroll_page(body)

    def eventFilter(self, obj, event):
        """پیمایش تاریخچه با کلیدهای بالا/پایین — رفتار استاندارد هر ترمینالی."""
        from PyQt6.QtCore import QEvent

        if obj is getattr(self, "terminal_input", None) and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Up:
                self._navigate_history(-1)
                return True
            if event.key() == Qt.Key.Key_Down:
                self._navigate_history(1)
                return True
        return super().eventFilter(obj, event)

    def _navigate_history(self, step):
        if not self._history:
            return
        self._history_index = max(0, min(len(self._history), self._history_index + step))
        if self._history_index >= len(self._history):
            self.terminal_input.setText("")
        else:
            self.terminal_input.setText(self._history[self._history_index])

    def _run_terminal(self):
        line = self.terminal_input.text().strip()
        if not line:
            return
        self._history.append(line)
        self._history_index = len(self._history)
        self.terminal_input.clear()

        if line in ("clear", "cls"):
            self.terminal_output.clear()
            return

        # `cd` باید حالت‌دار باشد: چون هر دستور در یک فرایند جدا اجرا می‌شود،
        # تغییر پوشه باید در خود برنامه نگه داشته شود وگرنه بی‌اثر است.
        if line.startswith("cd ") or line == "cd":
            self._change_directory(line[3:].strip())
            return

        self.terminal_output.append_line(f"{self._cwd}> {line}", "cmd")
        self.btn_terminal_stop.setEnabled(True)

        shell = self.shell_combo.currentData()
        if shell == "ps":
            exe = nk_runner.powershell_exe()
            program, arguments = exe, ["-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                                       "Bypass", "-Command", line]
        else:
            program, arguments = os.environ.get("COMSPEC", "cmd.exe"), ["/c", line]

        self._process = QProcess(self)
        self._process.setWorkingDirectory(self._cwd)
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._process.readyReadStandardOutput.connect(self._read_process_output)
        self._process.finished.connect(self._on_process_finished)
        self._process.errorOccurred.connect(self._on_process_error)
        self._process.start(program, arguments)

    def _change_directory(self, target):
        target = target or os.path.expanduser("~")
        path = target if os.path.isabs(target) else os.path.join(self._cwd, target)
        path = os.path.normpath(path)
        if os.path.isdir(path):
            self._cwd = path
            self.cwd_label.setText(path)
            self.terminal_output.append_line(f"{self._cwd}>", "dim")
        else:
            self.terminal_output.append_line(tr('مسیر پیدا نشد: {}').format(path), "error")

    def _read_process_output(self):
        if not self._process:
            return
        raw = bytes(self._process.readAllStandardOutput())
        text = nk_runner._decode(raw)
        for line in text.replace("\r\n", "\n").split("\n"):
            if line.strip():
                self.terminal_output.append_line(line, "info")

    def _on_process_finished(self, exit_code, _status):
        self.btn_terminal_stop.setEnabled(False)
        kind = "dim" if exit_code == 0 else "error"
        self.terminal_output.append_line(tr('— پایان (کد {})').format(exit_code), kind)
        self._process = None

    def _on_process_error(self, _error):
        self.btn_terminal_stop.setEnabled(False)
        self.terminal_output.append_line(tr('اجرای دستور ممکن نشد — نام دستور را بررسی کنید.'), "error")

    def _stop_terminal(self):
        if self._process:
            self._process.kill()
            self.terminal_output.append_line(tr('— دستور متوقف شد.'), "warn")
            self.btn_terminal_stop.setEnabled(False)
