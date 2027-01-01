#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""صفحه‌ی «پینگ بازی‌ها»: PingBar، GameServerGroupCard، GamePingPage."""

from i18n import tr

from PyQt6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget
)

from PyQt6.QtCore import (
    QRectF, QTimer, Qt, pyqtSignal
)

from PyQt6.QtGui import (
    QColor, QFont, QPainter, QPainterPath
)

from theme import COLORS
from ui_utils import animate_number_text, left_hug, ltr_label, make_scroll_area, right_hug, rlabel
from widgets_basic import AvatarBadge, CountryBadge, FlowLayout
from workers import ScanWorker
from dns_data import COMMON_REGIONS, GAME_REGIONS
from buttons import IconButton, PillButton
from dashboard_page import SimplePageHeader
from page_dns_catalog import StatChip



class PingBar(QWidget):
    """نوار کوچک کیفیت پینگ — هرچه پینگ بیشتر (بدتر)، نوار پرتر و قرمزتر می‌شود."""

    def __init__(self, color=None, parent=None):
        super().__init__(parent)
        self.ratio = 0.0     # 0..1 → هرچه پینگ بیشتر، این عدد بزرگ‌تر
        self.fill_color = QColor(COLORS["muted_text"])
        self.setFixedHeight(5)
        self.setMinimumWidth(60)

    @staticmethod
    def _color_for_ms(ms):
        """طیف رنگ پیوسته: سبز (کم) → زرد (متوسط) → قرمز (زیاد)."""
        good, mid, bad = QColor(COLORS["success"]), QColor(COLORS["warning"]), QColor(COLORS["danger"])

        def lerp(c1, c2, t):
            return QColor(
                int(c1.red() + (c2.red() - c1.red()) * t),
                int(c1.green() + (c2.green() - c1.green()) * t),
                int(c1.blue() + (c2.blue() - c1.blue()) * t),
            )
        if ms <= 70:
            return good
        if ms <= 130:
            return lerp(good, mid, (ms - 70) / 60)
        if ms <= 220:
            return lerp(mid, bad, (ms - 130) / 90)
        return bad

    def set_ping(self, ms):
        if ms is None:
            self.ratio = 1.0
            self.fill_color = QColor(COLORS["danger"])
        else:
            self.ratio = max(0.04, min(1.0, ms / 220))
            self.fill_color = self._color_for_ms(ms)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect()
        bg = QPainterPath()
        bg.addRoundedRect(QRectF(r), 2.5, 2.5)
        p.fillPath(bg, QColor(255, 255, 255, 18))
        if self.ratio > 0:
            fw = max(4, int(r.width() * self.ratio))
            fg = QPainterPath()
            fg.addRoundedRect(QRectF(0, 0, fw, r.height()), 2.5, 2.5)
            p.fillPath(fg, self.fill_color)
        p.end()

class GameServerGroupCard(QFrame):
    """
    یک کارت کامل برای هر بازی: نام، آیکون و شبکه‌ای از چند «سرور/منطقه»ی واقعی
    با نام، شهر، پرچم و پینگ زنده‌ی هرکدام — نه فقط یک عدد تنها.
    """

    measured = pyqtSignal()

    def __init__(self, name, icon, color, category, regions, parent=None):
        super().__init__(parent)
        self.name = name
        self.regions = regions  # list of (region_name, city, cc, host)
        self.setObjectName("card")
        self.setMinimumWidth(370)
        self.setMaximumWidth(560)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(13, 12, 13, 12)
        outer.setSpacing(9)

        head = QHBoxLayout()
        head.setSpacing(8)
        head.addWidget(AvatarBadge(icon, color, 30), 0, Qt.AlignmentFlag.AlignVCenter)
        tcol = QVBoxLayout()
        tcol.setSpacing(0)
        tcol.addLayout(right_hug(rlabel(name, 13, COLORS["primary_text"], QFont.Weight.Bold)))
        tcol.addLayout(right_hug(rlabel(category, 10, color)))
        head.addLayout(tcol)
        head.addStretch()

        self.refresh_btn = IconButton("refresh", 26, COLORS["secondary_text"])
        head.addWidget(self.refresh_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addLayout(head)

        self.best_badge = QLabel(tr("در صف سنجش..."))
        self.best_badge.setStyleSheet(f"""
            color: {COLORS['secondary_text']}; background-color: {COLORS['hover_subtle']};
            border: 1px solid {COLORS['border']}; border-radius: 7px; padding: 3px 9px; font-size: 10px;
        """)
        outer.addLayout(right_hug(self.best_badge))

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        self.rows = []
        cols = 2
        for i, (rname, city, cc, host) in enumerate(self.regions):
            cell = QHBoxLayout()
            cell.setSpacing(5)
            cell.addWidget(CountryBadge(cc, color, 20), 0, Qt.AlignmentFlag.AlignVCenter)

            ncol = QVBoxLayout()
            ncol.setSpacing(0)
            ncol.addLayout(right_hug(rlabel(rname, 11, COLORS["primary_text"], QFont.Weight.DemiBold)))
            ncol.addLayout(right_hug(ltr_label(city, 9, COLORS["muted_text"])))
            ncol_w = QWidget()
            ncol_w.setLayout(ncol)
            ncol_w.setFixedWidth(122)
            cell.addWidget(ncol_w, 0, Qt.AlignmentFlag.AlignVCenter)

            pcol = QVBoxLayout()
            pcol.setSpacing(2)
            pv = ltr_label("...", 11, COLORS["primary_text"], QFont.Weight.DemiBold)
            bar = PingBar(color)
            pcol.addLayout(left_hug(pv))
            pcol.addWidget(bar)
            pcol_w = QWidget()
            pcol_w.setLayout(pcol)
            pcol_w.setFixedWidth(66)
            cell.addWidget(pcol_w, 1, Qt.AlignmentFlag.AlignVCenter)

            grid.addLayout(cell, i // cols, i % cols)
            self.rows.append((host, pv, bar))

        outer.addLayout(grid)
        self.refresh_btn.clicked.connect(lambda: self.retest())
        self._best_ms = None
        self._on_done_callback = None

    def retest(self, on_done=None):
        if not self.refresh_btn.isEnabled():
            if on_done is not None:
                self._on_done_callback = on_done
            return
        self._on_done_callback = on_done
        self.refresh_btn.setEnabled(False)
        self.best_badge.setText(tr('در حال سنجش...'))
        hosts = [(i, host) for i, (host, _pv, _bar) in enumerate(self.rows)]
        self._worker = ScanWorker(hosts)
        self._worker.finished_scan.connect(self._on_done)
        self._worker.start()

    def _on_done(self, results):
        best_val, best_region = None, None
        for (host, pv, bar), val, region in zip(self.rows, results, self.regions):
            bar.set_ping(val)
            if val is None:
                pv.setText("— ms")
                pv.setStyleSheet(f"color: {COLORS['danger']}; font-size: 11px; font-weight: 600;")
            else:
                q_color = COLORS["success"] if val < 70 else (COLORS["warning"] if val < 120 else COLORS["danger"])
                pv.setStyleSheet(f"color: {q_color}; font-size: 11px; font-weight: 600;")
                animate_number_text(pv, val, " ms")
                if best_val is None or val < best_val:
                    best_val, best_region = val, region[0]
        if best_val is not None:
            self.best_badge.setText(tr('بهترین: {} ({} ms)').format(best_region, best_val))
            self.best_badge.setStyleSheet(f"""
                color: {COLORS['primary_lime']}; background-color: {COLORS['accent_soft']};
                border: 1px solid {COLORS['accent_border']}; border-radius: 7px; padding: 3px 9px; font-size: 10px;
            """)
        else:
            self.best_badge.setText(tr('همه‌ی مناطق بی‌پاسخ'))
        self._best_ms = best_val
        self.measured.emit()
        self.refresh_btn.setEnabled(True)
        if self._on_done_callback:
            cb, self._on_done_callback = self._on_done_callback, None
            cb()

    def best_ping(self):
        return self._best_ms

GAME_META = [
    ("Valorant", "target", COLORS["danger"], tr('شوتر تاکتیکی (Riot)')),
    ("League of Legends", "shield", COLORS["cyan"], tr('موبا (Riot)')),
    ("CS2", "target", COLORS["warning"], tr('شوتر تاکتیکی (Valve)')),
    ("Dota 2", "shield", COLORS["purple"], tr('موبا (Valve)')),
    ("Fortnite", "gamepad", COLORS["magenta"], tr('بتل‌رویال (Epic)')),
    ("Apex Legends", "gamepad", COLORS["success"], tr('بتل‌رویال (EA)')),
    ("PUBG", "gamepad", COLORS["blue"], tr('بتل‌رویال')),
    ("Call of Duty", "target", COLORS["danger"], tr('شوتر (Activision)')),
    ("Overwatch 2", "shield", COLORS["cyan"], tr('شوتر تیمی (Blizzard)')),
    ("Rainbow Six", "shield", COLORS["warning"], tr('شوتر تاکتیکی (Ubisoft)')),
]

class GamePingPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(14)
        outer.addLayout(SimplePageHeader(
            tr('پینگ بازی‌ها'),
            tr('تأخیر مقصدهای منطقه‌ای تقریبی است و ممکن است با پینگ داخل بازی فرق کند.')))

        stats_row = QHBoxLayout()
        stats_row.setSpacing(12)
        stats_row.addWidget(StatChip("gamepad", str(len(GAME_META)), tr('بازی پایش‌شده'), COLORS["magenta"]))
        self.avg_chip = StatChip("bolt", "...", tr('میانگین بهترین پینگ'), COLORS["cyan"])
        stats_row.addWidget(self.avg_chip)
        self.best_chip = StatChip("target", "...", tr('بهترین وضعیت'), COLORS["primary_lime"])
        stats_row.addWidget(self.best_chip)
        stats_row.addStretch()
        retest_all = PillButton(tr('تست مجدد همه'), COLORS["hover_subtle"], COLORS["border"],
                                 COLORS["primary_text"], COLORS["card_background_elevated"], w=146, h=36, icon="refresh")
        stats_row.addWidget(retest_all)
        outer.addLayout(stats_row)

        note = rlabel(
            tr('برای بازی‌هایی که IP سرور اختصاصی‌شان به‌خاطر امنیت (Anti-DDoS/Relay) عمومی نیست، پینگ به نزدیک‌ترین گره‌ی ثابت شبکه در همان منطقه سنجیده می‌شود.'),
            10, COLORS["muted_text"], wrap=True)
        note.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        outer.addWidget(note)

        content = QWidget()
        flow = FlowLayout(content, margin=2, hspacing=14, vspacing=14)
        self.cards = []
        for idx, (name, icon, color, category) in enumerate(GAME_META):
            regions = GAME_REGIONS.get(name, COMMON_REGIONS)
            card = GameServerGroupCard(name, icon, color, category, regions)
            flow.addWidget(card)
            self.cards.append(card)
            card.measured.connect(self._update_summary)
        outer.addWidget(make_scroll_area(content), 1)

        self.retest_btn = retest_all
        self.retest_btn.clicked.connect(self._retest_all)
        QTimer.singleShot(400, self._retest_all)

    def _retest_all(self):
        if not self.retest_btn.isEnabled():
            return
        self.retest_btn.setEnabled(False)
        self._queue = list(self.cards)
        self._retest_next()

    def _retest_next(self):
        if not self._queue:
            self.retest_btn.setEnabled(True)
            self._update_summary()
            return
        card = self._queue.pop(0)
        card.retest(on_done=self._retest_next)

    def _update_summary(self):
        bests = [(c.name, c.best_ping()) for c in self.cards]
        valid = [(n, v) for n, v in bests if v is not None]
        if valid:
            avg = round(sum(v for _, v in valid) / len(valid))
            best_name, best_val = min(valid, key=lambda x: x[1])
            self.avg_chip.set_value(f"{avg} ms")
            self.best_chip.set_value(f"{best_name} ({best_val} ms)")
        else:
            self.avg_chip.set_value(tr('بی‌پاسخ'))
            self.best_chip.set_value("—")
