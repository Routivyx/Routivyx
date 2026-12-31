#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""کارت‌های دیگر داشبورد: پینگ بازی‌ها (GamePingCard) و انتخاب خودکار DNS (AutoModeCard)."""

from i18n import tr

from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout
)

from PyQt6.QtCore import (
    QTimer, Qt
)

from PyQt6.QtGui import (
    QColor, QFont
)

from theme import COLORS
from ui_utils import animate_number_text, ltr_label, pick_font, qc, rlabel
from widgets_basic import Icon, NeuralOrbWidget, ToggleSwitch
from workers import ScanWorker
from dns_data import GAME_HOSTS, GAME_REGIONS
from services import AUTO_ENGINE
from buttons import PillButton



class GamePingCard(QFrame):
    GAMES = [
        {"name": "Valorant", "server": GAME_REGIONS["Valorant"][0][1], "ping": None, "q": "…", "color": "success"},
        {"name": "PUBG", "server": GAME_REGIONS["PUBG"][0][1], "ping": None, "q": "…", "color": "warning"},
        {"name": "Call of Duty", "server": GAME_REGIONS["Call of Duty"][0][1], "ping": None, "q": "…", "color": "danger"},
        {"name": "Fortnite", "server": GAME_REGIONS["Fortnite"][0][1], "ping": None, "q": "…", "color": "cyan"},
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(7)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(Icon("gamepad", 16, COLORS["magenta"]))
        title = QLabel(tr("پینگ بازی‌ها"))
        title.setFont(pick_font(13, QFont.Weight.DemiBold))
        title.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 13.5px; font-weight: 700; background: transparent;")
        header.addWidget(title)
        header.addStretch()
        self.retest_btn = PillButton(tr('تست مجدد'), COLORS["hover_subtle"], COLORS["border"],
                                      COLORS["secondary_text"], COLORS["card_background_elevated"], w=96, h=28, icon="refresh")
        header.addWidget(self.retest_btn)
        outer.addLayout(header)

        rows = QVBoxLayout()
        rows.setSpacing(6)
        self.rows = []
        for i, g in enumerate(self.GAMES):
            row, pv, qv = self._row(g)
            rows.addLayout(row)
            self.rows.append((g, pv, qv))
            if i < len(self.GAMES) - 1:
                sep = QFrame()
                sep.setFixedHeight(1)
                sep.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
                rows.addWidget(sep)
        outer.addLayout(rows, 1)
        self.view_all_btn = PillButton(tr('مشاهده لیست کامل بازی‌ها'), COLORS["hover_subtle"], COLORS["border"],
                                        COLORS["primary_text"], COLORS["card_background_elevated"], h=34)
        outer.addWidget(self.view_all_btn)

        self.retest_btn.clicked.connect(self._retest)
        QTimer.singleShot(400, self._retest)

    def _row(self, g):
        row = QHBoxLayout()
        row.setContentsMargins(2, 2, 2, 2)
        row.setSpacing(8)
        g_color = COLORS.get(g["color"], COLORS["muted_text"])
        dot = QFrame()
        dot.setFixedSize(7, 7)
        dot.setStyleSheet(f"background-color: {g_color}; border-radius: 3px; border: none;")
        row.addWidget(dot, 0, Qt.AlignmentFlag.AlignVCenter)
        n = QLabel(g["name"])
        n.setMinimumHeight(20)
        n.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 11.5px; font-weight: 700; background: transparent;")
        row.addWidget(n, 0, Qt.AlignmentFlag.AlignVCenter)
        s = ltr_label(f"({g['server']})", 9.5, COLORS["muted_text"])
        s.setMinimumHeight(18)
        row.addWidget(s, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch()
        pv = ltr_label("— ms", 11, COLORS["secondary_text"], QFont.Weight.DemiBold)
        pv.setMinimumHeight(20)
        row.addWidget(pv, 0, Qt.AlignmentFlag.AlignVCenter)
        qv = QLabel(g["q"])
        qv.setMinimumHeight(20)
        qv.setMinimumWidth(42)
        qv.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qv.setStyleSheet(f"""
            color: {COLORS['muted_text']}; font-size: 10px; font-weight: 700;
            background-color: {COLORS['hover_subtle']};
            border-radius: 6px; padding: 1px 7px;
        """)
        row.addWidget(qv, 0, Qt.AlignmentFlag.AlignVCenter)
        return row, pv, qv

    def _retest(self):
        self.retest_btn.setEnabled(False)
        hosts = [(g["name"], GAME_HOSTS.get(g["name"], "1.1.1.1")) for g, _pv, _qv in self.rows]
        self.worker = ScanWorker(hosts)
        self.worker.finished_scan.connect(self._on_done)
        self.worker.start()

    def _on_done(self, results):
        for (g, pv, qv), val in zip(self.rows, results):
            if val is None:
                g["ping"] = None
                pv.setText("— ms")
                qv.setText(tr('بی‌پاسخ'))
                qv.setStyleSheet(f"color: {COLORS['danger']}; font-size: 10px;")
                continue
            g["ping"] = val
            q = tr('عالی') if val < 70 else (tr('متوسط') if val < 100 else tr('ضعیف'))
            color = COLORS["success"] if q == tr('عالی') else (COLORS["warning"] if q == tr('متوسط') else COLORS["danger"])
            qv.setText(q)
            qv.setStyleSheet(f"""
                color: {color}; font-size: 9.5px; font-weight: 700;
                background-color: {qc(color, 24).name(QColor.NameFormat.HexArgb)};
                border-radius: 4px; padding: 1px 6px; min-width: 30px;
            """)
            animate_number_text(pv, val, " ms")
        self.retest_btn.setEnabled(True)

class AutoModeCard(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(7)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(Icon("brain", 16, COLORS["primary_lime"]))
        title = rlabel(tr('انتخاب خودکار DNS'), 13, COLORS["primary_text"], QFont.Weight.DemiBold)
        title.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 13.5px; font-weight: 700; background: transparent;")
        header.addWidget(title)
        header.addStretch()
        self.toggle = ToggleSwitch(checked=AUTO_ENGINE.enabled)
        self.toggle.setAccessibleName(tr("انتخاب خودکار DNS"))
        header.addWidget(self.toggle)
        outer.addLayout(header)

        body = QHBoxLayout()
        body.setSpacing(14)
        self.orb = NeuralOrbWidget(56)
        body.addWidget(self.orb, 0, Qt.AlignmentFlag.AlignVCenter)

        info = QVBoxLayout()
        info.setSpacing(6)
        self.status_lbl = QLabel(
            tr('حالت هوشمند فعال است، در حال تحلیل...') if AUTO_ENGINE.enabled else tr('پایش خودکار غیرفعال است'))
        self.status_lbl.setWordWrap(True)
        self.status_lbl.setStyleSheet(f"color: {COLORS['secondary_text']}; font-size: 11px; background: transparent;")
        self.status_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        info.addWidget(self.status_lbl)

        pick_box = QFrame()
        pick_box.setStyleSheet(f"""
            QFrame {{
                background-color: {COLORS['inner_card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 10px;
            }}
        """)
        pb_lay = QVBoxLayout(pick_box)
        pb_lay.setContentsMargins(10, 7, 10, 7)
        pb_lay.setSpacing(2)
        best_lbl = QLabel(tr("بهترین انتخاب فعلی:"))
        best_lbl.setStyleSheet(f"color: {COLORS['muted_text']}; font-size: 10px; background: transparent; border: none;")
        pb_lay.addWidget(best_lbl)

        best_row = QHBoxLayout()
        best_row.setSpacing(8)
        self.best_dns = ltr_label(AUTO_ENGINE.best_name or "—", 13, COLORS["primary_lime"], QFont.Weight.Bold)
        self.best_dns.setStyleSheet(f"color: {COLORS['primary_lime']}; font-size: 13.5px; font-weight: 800; background: transparent; border: none;")
        best_row.addWidget(self.best_dns)
        best_row.addStretch()
        self.best_ping = ltr_label(f"{AUTO_ENGINE.best_ping} ms" if AUTO_ENGINE.best_ping else "— ms",
                                    11, COLORS["primary_text"], QFont.Weight.DemiBold)
        self.best_ping.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 11px; font-weight: 600; background: transparent; border: none;")
        self.improve_lbl = QLabel("")
        self.improve_lbl.setStyleSheet(f"color: {COLORS['success']}; font-size: 10px; font-weight: 700; background: transparent; border: none;")
        best_row.addWidget(self.improve_lbl)
        best_row.addWidget(self.best_ping)
        pb_lay.addLayout(best_row)
        info.addWidget(pick_box)

        body.addLayout(info, 1)
        outer.addLayout(body, 1)

        self.manual_btn = PillButton(tr('مدیریت کامل'), COLORS["hover_subtle"], COLORS["border"],
                                      COLORS["primary_text"], COLORS["accent_soft"], h=34, icon="gear")
        outer.addWidget(self.manual_btn)
        self.view_all_btn = self.manual_btn

        # این ویجت فقط UI است؛ کل منطق واقعی در موتور مشترک AUTO_ENGINE اجرا می‌شود
        # تا با بازکردن چند صفحه، پینگ/سوییچ خودکار چندبار تکراری اجرا نشود.
        self.toggle.toggled_signal.connect(AUTO_ENGINE.set_enabled)
        AUTO_ENGINE.status_changed.connect(self.status_lbl.setText)
        AUTO_ENGINE.result_changed.connect(self._on_result)
        AUTO_ENGINE.switch_attempted.connect(self.switching)
        AUTO_ENGINE.switch_done.connect(self.switched)
        AUTO_ENGINE.enabled_changed.connect(self.toggle.setChecked)

    def switching(self,name):
        self.status_lbl.setText(tr('در حال تغییر به {}…').format(name))

    def switched(self,ok,name,msg):
        self.status_lbl.setText(msg)

    def _on_result(self, name, ping, improve_pct):
        self.best_dns.setText(name)
        self.best_ping.setText(f"{ping} ms" if ping else "— ms")
        if improve_pct is not None and improve_pct != 0:
            self.improve_lbl.setText(f"↓ {improve_pct}%" if improve_pct > 0 else f"↑ {-improve_pct}%")
        else:
            self.improve_lbl.setText("")
