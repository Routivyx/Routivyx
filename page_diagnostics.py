#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""عیب‌یابی پیشرفته: MTR، پایش کیفیت اتصال و سرعت‌سنج.

اینجا جایی است که «اینترنتم مشکل داره» به یک جواب مشخص تبدیل می‌شود: کدام هاپ
بسته را می‌اندازد، jitter چقدر است، و آیا سرعت واقعی با چیزی که خریده‌اید
می‌خواند یا نه.
"""

from i18n import tr, ui_direction

from PyQt6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget
from PyQt6.QtCore import Qt

from theme import COLORS
from ui_utils import StyledComboBox, right_hug, rlabel, style_combobox
import ui_kit as kit
from ui_kit import (
    DataTable, KeyValueGrid, PageHeader, ProgressStrip, SectionCard, SegmentedTabs,
    StatTile, StatusPill, ghost_button, input_field, primary_button, danger_button, toast,
)
from widgets_basic import PingGauge, SparklineWidget
from tasks import run_task

from netkit import diag as nk_diag


class DiagnosticsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(ui_direction())
        self._mtr_task = None
        self._monitor_task = None
        self._speed_task = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.header = PageHeader(
            tr('عیب‌یابی پیشرفته'), tr('مسیر بسته‌ها، کیفیت واقعی اتصال و سرعت‌سنج'),
            icon="activity", accent=COLORS["warning"])
        root.addWidget(self.header)

        self.tabs = SegmentedTabs([tr('تحلیل مسیر (MTR)'), tr('پایش کیفیت'), tr('سرعت‌سنج')],
                                   accent=COLORS["warning"])
        self.tabs.changed.connect(self._on_tab)
        root.addWidget(self.tabs)

        host = QWidget()
        host.setStyleSheet("background: transparent;")
        self.stack_layout = QVBoxLayout(host)
        self.stack_layout.setContentsMargins(0, 0, 0, 0)
        self.stack_layout.setSpacing(0)
        root.addWidget(host, 1)

        self.panels = [self._build_mtr_panel(), self._build_monitor_panel(), self._build_speed_panel()]
        for panel in self.panels:
            self.stack_layout.addWidget(panel)
            panel.hide()
        self.panels[0].show()

    def _on_tab(self, index):
        for i, panel in enumerate(self.panels):
            panel.setVisible(i == index)

    # ------------------------------------------------------- تب ۱: MTR
    def _build_mtr_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(
            tr('تحلیل مسیر تا مقصد'), "route", accent=COLORS["warning"],
            subtitle=tr('افت پاسخ در یک گره میانی به‌تنهایی نشانهٔ افت بسته در مقصد نیست.'))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.mtr_host = input_field("google.com", COLORS["warning"], height=38, ltr=True)
        self.mtr_host.returnPressed.connect(self._start_mtr)
        self.mtr_cycles = style_combobox(StyledComboBox(), COLORS["warning"], height=38)
        for label, value in ((tr('۵ دور'), 5), (tr('۱۰ دور'), 10), (tr('۲۰ دور'), 20), (tr('۵۰ دور'), 50)):
            self.mtr_cycles.addItem(label, value)
        self.mtr_cycles.setCurrentIndex(1)
        self.mtr_cycles.setFixedWidth(112)
        self.btn_mtr = primary_button(tr('شروع تحلیل'), COLORS["warning"], icon="play", width=138, height=38)
        self.btn_mtr_stop = danger_button(tr('توقف'), icon="stop", width=96, height=38)
        self.btn_mtr.clicked.connect(self._start_mtr)
        self.btn_mtr_stop.clicked.connect(self._stop_mtr)
        self.btn_mtr_stop.setEnabled(False)
        row.addWidget(self.mtr_host, 1)
        row.addWidget(self.mtr_cycles, 0)
        row.addWidget(self.btn_mtr_stop, 0)
        row.addWidget(self.btn_mtr, 0)
        card.body.addLayout(row)

        self.mtr_progress = ProgressStrip(COLORS["warning"])
        card.body.addWidget(self.mtr_progress)
        self.mtr_status = rlabel(tr('مقصد را بنویسید و «شروع تحلیل» را بزنید.'), 11, COLORS["muted_text"])
        card.body.addLayout(right_hug(self.mtr_status))

        self.mtr_table = DataTable([
            (tr('هاپ'), 70), (tr('آدرس IP'), 168), (tr('ارسال'), 84), (tr('افت بسته'), 110),
            (tr('آخرین'), 100), (tr('میانگین'), 100), (tr('بهترین'), 100), (tr('بدترین'), 100), (tr('پرش'), 0),
        ], accent=COLORS["warning"])
        self.mtr_table.setMinimumHeight(320)
        card.body.addWidget(self.mtr_table, 1)

        legend = rlabel(
            tr('راهنما: افت بسته روی هاپ‌های میانی معمولاً بی‌خطر است (روترها به پینگ اولویت نمی‌دهند)؛ چیزی که واقعاً مهم است، افت بسته‌ای است که از یک هاپ به بعد تا مقصد ادامه پیدا می‌کند.'),
            10, COLORS["muted_text"], wrap=True)
        card.body.addWidget(legend)
        layout.addWidget(card, 1)
        return kit.scroll_page(body)

    def _start_mtr(self):
        host = self.mtr_host.text().strip()
        if not host:
            toast(self, tr('مقصد را وارد کنید.'), "warn")
            return
        self.mtr_table.set_rows([], [])
        self.mtr_progress.start()
        self.mtr_status.setText(tr('در حال کشف مسیر… (چند ثانیه طول می‌کشد)'))
        self.btn_mtr.setEnabled(False)
        self.btn_mtr_stop.setEnabled(True)
        self._mtr_task = run_task(
            self, nk_diag.mtr, host, self.mtr_cycles.currentData(),
            on_progress=self._on_mtr_rows,
            on_done=self._on_mtr_done,
            on_error=lambda message: self._on_mtr_error(message))

    def _on_mtr_rows(self, rows):
        if not isinstance(rows, list):
            return
        self.mtr_status.setText(tr('{} هاپ در مسیر — در حال جمع‌آوری نمونه…').format(len(rows)))
        self._render_mtr(rows)

    def _render_mtr(self, rows):
        table_rows, colors = [], {}
        for index, row in enumerate(rows):
            table_rows.append([
                row["index"], row["ip"], row["sent"], tr('{}٪').format(row['loss']),
                _ms(row["last"]), _ms(row["avg"]), _ms(row["best"]),
                _ms(row["worst"]), _ms(row["jitter"]),
            ])
            colors[(index, 3)] = _loss_color(row["loss"])
            colors[(index, 5)] = _latency_color(row["avg"])
        self.mtr_table.set_rows(table_rows, list(rows), colors)

    def _on_mtr_done(self, rows):
        self.mtr_progress.stop()
        self.btn_mtr.setEnabled(True)
        self.btn_mtr_stop.setEnabled(False)
        if not rows:
            self.mtr_status.setText(tr('مسیری پیدا نشد — مقصد یا اتصال اینترنت را بررسی کنید.'))
            return
        self._render_mtr(rows)
        worst = max(rows, key=lambda r: r["loss"])
        if worst["loss"] >= 20 and worst is not rows[-1]:
            self.mtr_status.setText(
                tr('تحلیل تمام شد. بیشترین افت بسته روی هاپ {} ({}) با {}٪ دیده شد.').format(worst['index'], worst['ip'], worst['loss']))
        else:
            self.mtr_status.setText(
                tr('تحلیل تمام شد — {} هاپ، افت بسته‌ی مقصد {}٪.').format(len(rows), rows[-1]['loss']))

    def _on_mtr_error(self, message):
        self.mtr_progress.stop()
        self.btn_mtr.setEnabled(True)
        self.btn_mtr_stop.setEnabled(False)
        self.mtr_status.setText(message)

    def _stop_mtr(self):
        if self._mtr_task:
            self._mtr_task.cancel()
        self.mtr_progress.stop()
        self.btn_mtr.setEnabled(True)
        self.btn_mtr_stop.setEnabled(False)
        self.mtr_status.setText(tr('تحلیل متوقف شد.'))

    # ---------------------------------------------- تب ۲: پایش کیفیت
    def _build_monitor_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(
            tr('پایش زنده‌ی کیفیت اتصال'), "activity", accent=COLORS["primary_lime"],
            subtitle=tr('تاخیر، پرش (jitter) و افت بسته را در طول زمان اندازه می‌گیرد و یک نمره‌ی کیفیت می‌دهد'))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.monitor_host = input_field("1.1.1.1", COLORS["primary_lime"], height=38, ltr=True)
        self.monitor_count = style_combobox(StyledComboBox(), COLORS["primary_lime"], height=38)
        for label, value in ((tr('۲۰ بسته'), 20), (tr('۵۰ بسته'), 50), (tr('۱۰۰ بسته'), 100), (tr('۳۰۰ بسته'), 300)):
            self.monitor_count.addItem(label, value)
        self.monitor_count.setCurrentIndex(1)
        self.monitor_count.setFixedWidth(122)
        self.btn_monitor = primary_button(tr('شروع پایش'), COLORS["primary_lime"], icon="play",
                                           width=134, height=38)
        self.btn_monitor_stop = danger_button(tr('توقف'), icon="stop", width=96, height=38)
        self.btn_monitor.clicked.connect(self._start_monitor)
        self.btn_monitor_stop.clicked.connect(self._stop_monitor)
        self.btn_monitor_stop.setEnabled(False)
        row.addWidget(self.monitor_host, 1)
        row.addWidget(self.monitor_count, 0)
        row.addWidget(self.btn_monitor_stop, 0)
        row.addWidget(self.btn_monitor, 0)
        card.body.addLayout(row)
        self.monitor_progress = ProgressStrip(COLORS["primary_lime"])
        card.body.addWidget(self.monitor_progress)
        layout.addWidget(card)

        live_card = SectionCard(tr('نتیجه‌ی زنده'), "chart", accent=COLORS["cyan"])
        self.quality_pill = StatusPill(tr('آماده'), COLORS["muted_text"])
        live_card.add_action(self.quality_pill)

        gauge_row = QHBoxLayout()
        gauge_row.setSpacing(14)
        self.gauge = PingGauge(0, 200, 150)
        gauge_row.addWidget(self.gauge, 0, Qt.AlignmentFlag.AlignTop)

        stats = QVBoxLayout()
        stats.setSpacing(9)
        tiles = QHBoxLayout()
        tiles.setSpacing(9)
        self.tile_avg = StatTile(tr('میانگین تاخیر'), "—", COLORS["cyan"], "clock", suffix=" ms")
        self.tile_jitter = StatTile(tr('پرش (jitter)'), "—", COLORS["purple"], "activity", suffix=" ms")
        self.tile_loss = StatTile(tr('افت بسته'), "—", COLORS["danger"], "trend_up", suffix=tr('٪'))
        self.tile_mos = StatTile(tr('نمره‌ی کیفیت'), "—", COLORS["primary_lime"], "star")
        for tile in (self.tile_avg, self.tile_jitter, self.tile_loss, self.tile_mos):
            tiles.addWidget(tile, 1)
        stats.addLayout(tiles)

        self.spark = SparklineWidget(COLORS["cyan"], samples=60)
        self.spark.setFixedHeight(96)
        stats.addWidget(self.spark)
        stats.addStretch(1)
        gauge_row.addLayout(stats, 1)
        live_card.body.addLayout(gauge_row)

        self.monitor_detail = KeyValueGrid(columns=3)
        live_card.body.addWidget(self.monitor_detail)
        layout.addWidget(live_card)
        layout.addStretch(1)
        return kit.scroll_page(body)

    def _start_monitor(self):
        host = self.monitor_host.text().strip()
        if not host:
            toast(self, tr('مقصد پایش را وارد کنید.'), "warn")
            return
        self._samples = []
        self._monitor_total = self.monitor_count.currentData()
        self.monitor_progress.set_value(0.0)
        self.quality_pill.set_state(tr('در حال اندازه‌گیری…'), COLORS["muted_text"])
        self.btn_monitor.setEnabled(False)
        self.btn_monitor_stop.setEnabled(True)
        self._monitor_task = run_task(
            self, nk_diag.ping_series, host, self._monitor_total,
            on_progress=self._on_monitor_sample,
            on_done=self._on_monitor_done,
            on_error=lambda message: self._on_monitor_done(None))

    def _on_monitor_sample(self, payload):
        if not (isinstance(payload, tuple) and len(payload) == 2):
            return
        index, value = payload
        self.monitor_progress.set_value(index / max(1, self._monitor_total))
        if value is None:
            # بسته‌ی گم‌شده را با صفر روی نمودار نشان نمی‌دهیم چون میانگین را
            # به‌غلط پایین می‌آورد؛ فقط شمارش loss در آمار نهایی لحاظ می‌شود.
            self._samples.append(None)
            return
        self._samples.append(value)
        self.spark.push(value)
        self.gauge.set_value(min(value, 200))
        summary = nk_diag.summarize(self._samples)
        self._apply_summary(summary, live=True)

    def _on_monitor_done(self, summary):
        self.monitor_progress.stop()
        self.btn_monitor.setEnabled(True)
        self.btn_monitor_stop.setEnabled(False)
        if not summary:
            self.quality_pill.set_state(tr('ناموفق'), COLORS["danger"])
            return
        self._apply_summary(summary, live=False)

    def _apply_summary(self, summary, live):
        self.tile_avg.set_value(summary["avg"])
        self.tile_jitter.set_value(summary["jitter"])
        self.tile_loss.set_value(summary["loss"],
                                  _loss_color(summary["loss"]))
        label, color_key = nk_diag.quality_label(summary["mos"])
        self.tile_mos.set_value(summary["mos"], COLORS[color_key])
        self.quality_pill.set_state(
            (tr('در حال اندازه‌گیری — ') if live else "") + label, COLORS[color_key])
        self.monitor_detail.set_pairs([
            (tr('بسته‌های ارسالی'), summary["sent"]),
            (tr('بسته‌های دریافتی'), summary["received"]),
            (tr('کمترین تاخیر'), f"{summary['min']} ms"),
            (tr('بیشترین تاخیر'), f"{summary['max']} ms"),
            (tr('افت بسته'), tr('{}٪').format(summary['loss'])),
            (tr('نمره‌ی MOS'), tr('{} از ۵').format(summary['mos'])),
        ])

    def _stop_monitor(self):
        if self._monitor_task:
            self._monitor_task.cancel()
        self.monitor_progress.stop()
        self.btn_monitor.setEnabled(True)
        self.btn_monitor_stop.setEnabled(False)
        self.quality_pill.set_state(tr('متوقف شد'), COLORS["muted_text"])

    # ------------------------------------------------- تب ۳: سرعت‌سنج
    def _build_speed_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(
            tr('سرعت‌سنج اینترنت'), "download", accent=COLORS["magenta"],
            subtitle=tr('اندازه‌گیری واقعی از شبکه‌ی جهانی Cloudflare — تاخیر، دانلود و آپلود'))

        tiles = QHBoxLayout()
        tiles.setSpacing(9)
        self.tile_latency = StatTile(tr('تاخیر'), "—", COLORS["cyan"], "clock", suffix=" ms")
        self.tile_speed_jitter = StatTile(tr('پرش'), "—", COLORS["purple"], "activity", suffix=" ms")
        self.tile_download = StatTile(tr('دانلود'), "—", COLORS["primary_lime"], "download", suffix=" Mbps")
        self.tile_upload = StatTile(tr('آپلود'), "—", COLORS["magenta"], "upload", suffix=" Mbps")
        for tile in (self.tile_latency, self.tile_speed_jitter, self.tile_download, self.tile_upload):
            tiles.addWidget(tile, 1)
        card.body.addLayout(tiles)

        self.speed_progress = ProgressStrip(COLORS["magenta"])
        card.body.addWidget(self.speed_progress)
        self.speed_status = rlabel(tr('برای شروع، دکمه‌ی «سنجش سرعت» را بزنید.'), 11, COLORS["muted_text"])
        card.body.addLayout(right_hug(self.speed_status))

        self.speed_spark = SparklineWidget(COLORS["magenta"], samples=48)
        self.speed_spark.setFixedHeight(104)
        card.body.addWidget(self.speed_spark)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.btn_speed = primary_button(tr('سنجش سرعت'), COLORS["magenta"], icon="bolt",
                                         width=146, height=38)
        self.btn_speed_stop = ghost_button(tr('توقف'), icon="stop", width=96, height=38)
        self.btn_speed.clicked.connect(self._start_speed)
        self.btn_speed_stop.clicked.connect(self._stop_speed)
        self.btn_speed_stop.setEnabled(False)
        buttons.addStretch(1)
        buttons.addWidget(self.btn_speed_stop)
        buttons.addWidget(self.btn_speed)
        card.body.addLayout(buttons)
        layout.addWidget(card)

        note = SectionCard(tr('چطور بخوانمش؟'), "info", accent=COLORS["blue"])
        note.body.addWidget(rlabel(
            tr('سرعت روی «مگابیت بر ثانیه» گزارش می‌شود — همان واحدی که سرویس‌دهنده‌ها می‌فروشند. برای رسیدن به «مگابایت بر ثانیه» که در دانلودمنیجر می‌بینید، عدد را بر ۸ تقسیم کنید. تاخیر و پرش برای بازی و تماس تصویری مهم‌ترند تا خودِ سرعت: تاخیر زیر ۵۰ میلی‌ثانیه و پرش زیر ۱۰ میلی‌ثانیه یعنی اتصال روان.'),
            11, COLORS["muted_text"], wrap=True))
        layout.addWidget(note)
        layout.addStretch(1)
        return kit.scroll_page(body)

    def _start_speed(self):
        self.btn_speed.setEnabled(False)
        self.btn_speed_stop.setEnabled(True)
        self.speed_progress.start()
        self.speed_status.setText(tr('در حال اندازه‌گیری تاخیر…'))
        for tile in (self.tile_latency, self.tile_speed_jitter, self.tile_download, self.tile_upload):
            tile.set_value("—")
        self._speed_task = run_task(self, nk_diag.speedtest,
                                     on_progress=self._on_speed_stage,
                                     on_done=self._on_speed_done,
                                     on_error=lambda message: self._on_speed_error(message))

    def _on_speed_stage(self, payload):
        if not (isinstance(payload, tuple) and len(payload) == 2):
            return
        stage, value = payload
        if stage == "download":
            self.speed_status.setText(tr('در حال سنجش دانلود…'))
            if value:
                self.tile_download.set_value(value)
                self.speed_spark.push(value)
        elif stage == "upload":
            self.speed_status.setText(tr('در حال سنجش آپلود…'))
            if value:
                self.tile_upload.set_value(value)
        else:
            self.speed_status.setText(tr('در حال اندازه‌گیری تاخیر…'))

    def _on_speed_done(self, result):
        self.speed_progress.stop()
        self.btn_speed.setEnabled(True)
        self.btn_speed_stop.setEnabled(False)
        if not result:
            self.speed_status.setText(tr('سنجش ناموفق بود.'))
            return
        self.tile_latency.set_value(result["latency"])
        self.tile_speed_jitter.set_value(result["jitter"])
        self.tile_download.set_value(result["download"])
        self.tile_upload.set_value(result["upload"])
        self.speed_status.setText(
            tr('سنجش کامل شد — دانلود {} Mbps، آپلود {} Mbps، تاخیر {} ms.').format(result['download'], result['upload'], result['latency']))

    def _on_speed_error(self, message):
        self.speed_progress.stop()
        self.btn_speed.setEnabled(True)
        self.btn_speed_stop.setEnabled(False)
        self.speed_status.setText(message)

    def _stop_speed(self):
        if self._speed_task:
            self._speed_task.cancel()
        self.speed_progress.stop()
        self.btn_speed.setEnabled(True)
        self.btn_speed_stop.setEnabled(False)
        self.speed_status.setText(tr('سنجش متوقف شد.'))


def _ms(value):
    if value in (None, 0, 0.0):
        return "—" if value is None else "0 ms"
    return f"{value} ms"


def _loss_color(loss):
    if loss >= 20:
        return COLORS["danger"]
    if loss >= 5:
        return COLORS["warning"]
    return COLORS["success"]


def _latency_color(latency):
    if not latency:
        return COLORS["muted_text"]
    if latency >= 150:
        return COLORS["danger"]
    if latency >= 70:
        return COLORS["warning"]
    return COLORS["success"]
