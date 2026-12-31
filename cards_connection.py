#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""کارت‌های داشبورد: اتصال فعلی (CurrentConnectionCard) و سلامت شبکه (NetworkHealthCard)."""

from i18n import tr, leading_edge

import time as _time

from PyQt6.QtWidgets import (
    QApplication, QFrame, QHBoxLayout, QLabel,
    QMessageBox, QPushButton, QVBoxLayout, QWidget
)

from PyQt6.QtCore import (
    QEasingCurve, QPropertyAnimation, QTimer, Qt, pyqtProperty
)

from PyQt6.QtGui import (
    QColor, QCursor, QFont, QPainter
)

import dns_backend as backend

import ui_utils
from theme import COLORS
from ui_utils import animate_number_text, ltr_label, pick_font, qc, rlabel
from widgets_basic import AvatarBadge, CountryBadge, FlagIcon, Icon, PingGauge, SparklineWidget
from signals import GLOBAL_SIGNALS
from workers import DNSApplyWorker, DNSDisconnectWorker, PingWorker, ScanWorker
from dns_data import DNS_DATA
from services import DNS_SERVICE
from buttons import IconButton, PillButton



class PulseDot(QWidget):
    """نقطه‌ی وضعیت کوچک با تپش نرم (fade in/out) به‌جای «●» ثابت قدیمی —
    حس زنده و به‌روز به وضعیت «متصل» می‌دهد. سبک است: فقط شفافیتِ یک دایره‌ی
    ۷ پیکسلی تغییر می‌کند، هیچ ربطی به گیج/چارتِ پرفریم ندارد."""

    def __init__(self, color, size=7, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._color = QColor(color)
        self._opacity = 1.0
        self._anim = QPropertyAnimation(self, b"dotOpacity", self)
        self._anim.setDuration(1300)
        self._anim.setStartValue(1.0)
        self._anim.setKeyValueAt(0.5, 0.32)
        self._anim.setEndValue(1.0)
        self._anim.setLoopCount(-1)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutSine)

    def set_color(self, color):
        self._color = QColor(color)
        self.update()

    def start(self):
        self._anim.start()

    def stop(self):
        self._anim.stop()
        self._opacity = 1.0
        self.update()

    def _get_opacity(self):
        return self._opacity

    def _set_opacity(self, value):
        self._opacity = value
        self.update()

    dotOpacity = pyqtProperty(float, _get_opacity, _set_opacity)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QColor(self._color)
        c.setAlphaF(self._opacity)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(c)
        painter.drawEllipse(self.rect())


class DNSChip(QPushButton):
    """پیل کلیک‌شدنی برای یک آی‌پی DNS: کلیک = کپی با بازخورد لحظه‌ای."""

    def __init__(self, label, value, parent=None):
        super().__init__(parent)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFixedHeight(44)
        self._label_text = label
        self._value = value
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self._base_style = f"""
            QPushButton {{
                background-color: {COLORS['card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 11px;
                text-align: left;
            }}
            QPushButton:hover {{
                background-color: {COLORS['card_background_elevated']};
                border: 1px solid {COLORS['accent_border']};
            }}
        """
        self.setStyleSheet(self._base_style)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 4, 10, 4)
        lay.setSpacing(9)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(0)
        self._tag = QLabel(label)
        self._tag.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self._tag.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._tag.setStyleSheet(
            f"color: {COLORS['muted_text']}; font-size: 9.5px; font-weight: 700; "
            f"letter-spacing: 0.4px; background: transparent; border: none;")
        self._val_lbl = ltr_label(value, 12, COLORS["primary_text"],
                                   QFont.Weight.DemiBold, family="'JetBrains Mono', Consolas")
        self._val_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._val_lbl.setStyleSheet(
            f"color: {COLORS['primary_text']}; font-size: 12.5px; font-weight: 700; "
            f"background: transparent; border: none;")
        text_col.addWidget(self._tag)
        text_col.addWidget(self._val_lbl)
        lay.addLayout(text_col, 1)
        lay.setAlignment(text_col, Qt.AlignmentFlag.AlignVCenter)

        icon_badge = QFrame()
        icon_badge.setFixedSize(26, 26)
        icon_badge.setStyleSheet(f"""
            QFrame {{
                background-color: {COLORS['accent_soft']};
                border-radius: 8px;
                border: none;
            }}
        """)
        ib_lay = QVBoxLayout(icon_badge)
        ib_lay.setContentsMargins(0, 0, 0, 0)
        self._icon = Icon("copy", 12, COLORS["primary_lime"])
        ib_lay.addWidget(self._icon, 0, Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(icon_badge, 0, Qt.AlignmentFlag.AlignVCenter)

        self.clicked.connect(self._copy)

    def set_value(self, value):
        self._value = value
        self._val_lbl.setText(value)

    def _copy(self):
        if not self._value or self._value == "—":
            return
        QApplication.clipboard().setText(self._value)
        self._tag.setText(tr('کپی شد ✓'))
        self._tag.setStyleSheet(
            f"color: {COLORS['success']}; font-size: 9.5px; font-weight: 700; background: transparent; border: none;")
        self._icon.name = "shield"
        self._icon.set_color(COLORS["success"])
        QTimer.singleShot(1100, self._reset_icon)

    def _reset_icon(self):
        self._tag.setText(self._label_text)
        self._tag.setStyleSheet(
            f"color: {COLORS['muted_text']}; font-size: 9.5px; font-weight: 700; "
            f"letter-spacing: 0.4px; background: transparent; border: none;")
        self._icon.name = "copy"
        self._icon.set_color(COLORS["primary_lime"])

class StatBlock(QVBoxLayout):
    """آمار با بج آیکون دایره‌ای رنگی + مقدار واضح + برچسب خوانا."""

    def __init__(self, icon_name, caption, accent=None):
        super().__init__()
        self.setSpacing(3)
        self.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        accent = accent or COLORS["muted_text"]

        row = QHBoxLayout()
        row.setSpacing(8)
        row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        badge = QFrame()
        badge.setFixedSize(28, 28)
        badge.setStyleSheet(f"""
            QFrame {{
                background-color: {qc(accent, 22).name(QColor.NameFormat.HexArgb)};
                border: 1px solid {qc(accent, 65).name(QColor.NameFormat.HexArgb)};
                border-radius: 9px;
            }}
        """)
        b_lay = QVBoxLayout(badge)
        b_lay.setContentsMargins(0, 0, 0, 0)
        b_lay.addWidget(Icon(icon_name, 14, accent), 0, Qt.AlignmentFlag.AlignCenter)
        row.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setSpacing(0)
        cap = QLabel(caption)
        cap.setStyleSheet(f"color: {COLORS['muted_text']}; font-size: 10.5px; font-weight: 500; background: transparent;")
        self.value_lbl = ltr_label("—", 12, COLORS["primary_text"], QFont.Weight.Bold)
        self.value_lbl.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 12.5px; font-weight: 700; background: transparent;")
        text_col.addWidget(cap)
        text_col.addWidget(self.value_lbl)
        row.addLayout(text_col)
        self.addLayout(row)

    def set_text(self, text):
        self.value_lbl.setText(text)

class CurrentConnectionCard(QFrame):
    """کارت اتصال فعلی — طراحی مینیمال و جمع‌وجور: یک هویت واضح بالا، گیجِ پینگ
    به‌عنوان کانون توجه در وسط، دو چیپ آی‌پی قابل‌کپی، و یک ردیف آمار سبک پایین.
    به‌جای چند باکس تودرتو، فقط از فاصله‌گذاری و خط‌های جداکننده‌ی ظریف استفاده
    شده تا در عین فشرده‌بودن، شلوغ به‌نظر نرسد."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        # بدون drop-shadow: این کارت گیج و اعداد پینگ متحرک دارد و سایه باعث
        # می‌شد کل کارت هر فریم دوباره رَستر شود (لگ شدید هنگام اسکرول/حرکت).
        connected_key = backend.key_for_name(DNS_SERVICE.connected_name) if DNS_SERVICE.connected_name else None
        if DNS_SERVICE.initial_item and DNS_SERVICE.initial_item["name"] == DNS_SERVICE.connected_name:
            self.dns = DNS_SERVICE.initial_item
        elif connected_key and connected_key in backend.DNS_CATALOG:
            item = dict(backend.DNS_CATALOG[connected_key])
            item["key"] = connected_key
            self.dns = item
        else:
            self.dns = (DNS_DATA or backend.catalog_as_list())[0]
        # کلیدِ تاریخچه‌ی چارت بر اساس همان DNS است (نه یک کلیدِ ثابتِ مشترک)، تا
        # با سوییچ بین DNSها، چارتِ همان DNS بارگذاری شود و داده‌ها قاطی/صاف نشوند.
        self._current_key = self._history_key_for(self.dns)
        self._build()

    @staticmethod
    def _history_key_for(item):
        return item.get("key") or item.get("name") or "connected"

    # ------------------------------------------------------------------ build
    def _divider(self):
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
        return line

    def _fade_divider(self):
        """خط جداکننده‌ی محو‌شونده از دو طرف — ظریف‌تر و مدرن‌تر از خط تخت قبلی."""
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"""
            border: none;
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 transparent, stop:0.5 {COLORS['border']}, stop:1 transparent);
        """)
        return line

    def _category_style(self, color):
        return (f"color: {color}; font-size: 10px; font-weight: 700; background-color: "
                f"{qc(color, 24).name(QColor.NameFormat.HexArgb)}; border-radius: 8px; padding: 3px 9px;")

    def _paint_accent(self, color):
        """خط باریک هویت‌رنگ زیر هدر — با تغییر DNS رنگش هم عوض می‌شود."""
        self.accent_line.setStyleSheet(f"""
            border: none; border-radius: 1px;
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 transparent, stop:0.5 {color}, stop:1 transparent);
        """)

    def _paint_avatar_ring(self, color):
        """حلقه‌ی گرد تمیز دور آواتار، هم‌رنگ سرویس DNS فعال."""
        self._avatar_wrap.setStyleSheet(f"""
            QFrame {{
                border-radius: 22px;
                background-color: {qc(color, 26).name(QColor.NameFormat.HexArgb)};
                border: 1.5px solid {qc(color, 110).name(QColor.NameFormat.HexArgb)};
            }}
        """)

    def _paint_gauge_glow(self, color):
        """پس‌زمینه‌ی گرادیان شعاعی نرم پشت گیج پینگ."""
        self._gauge_wrap.setStyleSheet(f"""
            QFrame {{
                border-radius: 58px;
                background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
                    stop:0 {qc(color, 34).name(QColor.NameFormat.HexArgb)},
                    stop:0.7 {qc(color, 10).name(QColor.NameFormat.HexArgb)},
                    stop:1 transparent);
                border: none;
            }}
        """)

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 11)
        outer.setSpacing(8)

        # ============================================================ HEADER
        header = QHBoxLayout()
        header.setSpacing(12)

        self._avatar_wrap = QFrame()
        self._avatar_wrap.setFixedSize(44, 44)
        aw_lay = QVBoxLayout(self._avatar_wrap)
        aw_lay.setContentsMargins(0, 0, 0, 0)
        self.avatar = AvatarBadge(self.dns["icon"], self.dns["color"], 36)
        aw_lay.addWidget(self.avatar, 0, Qt.AlignmentFlag.AlignCenter)
        header.addWidget(self._avatar_wrap, 0, Qt.AlignmentFlag.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setSpacing(4)

        name_row = QHBoxLayout()
        name_row.setSpacing(9)
        self.name_lbl = QLabel(self.dns["name"])
        self.name_lbl.setFont(pick_font(15, QFont.Weight.Bold))
        self.name_lbl.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 15.5px; font-weight: 800; background: transparent;")
        name_row.addWidget(self.name_lbl)

        self.status_pill = QFrame()
        self.status_pill.setObjectName("statuspill")
        self.status_pill.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        sp_lay = QHBoxLayout(self.status_pill)
        sp_lay.setContentsMargins(10, 0, 10, 0)
        sp_lay.setSpacing(6)
        self._status_dot = PulseDot(COLORS["success"], 7)
        self._status_text = QLabel()
        self._status_text.setStyleSheet("background: transparent; border: none; font-size: 10.5px; font-weight: 700;")
        sp_lay.addWidget(self._status_dot, 0, Qt.AlignmentFlag.AlignVCenter)
        sp_lay.addWidget(self._status_text, 0, Qt.AlignmentFlag.AlignVCenter)
        self.status_pill.setFixedHeight(24)
        name_row.addWidget(self.status_pill, 0, Qt.AlignmentFlag.AlignVCenter)
        name_row.addStretch()
        text_col.addLayout(name_row)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(7)
        self.cat_lbl = QLabel(self.dns["category"])
        self.cat_lbl.setStyleSheet(self._category_style(self.dns["color"]))
        self._dot1 = self._meta_dot()
        self.protocol_val = QLabel(self.dns["protocol"])
        self.protocol_val.setStyleSheet(f"color: {COLORS['secondary_text']}; font-size: 11px; background: transparent;")
        self._dot2 = self._meta_dot()
        self.location_flag = FlagIcon(self.dns["loc_code"], 16, 11)
        self.location_val = QLabel(self.dns["location"])
        self.location_val.setStyleSheet(f"color: {COLORS['secondary_text']}; font-size: 11px; background: transparent;")
        for w in (self.cat_lbl, self._dot1, self.protocol_val, self._dot2, self.location_flag, self.location_val):
            meta_row.addWidget(w, 0, Qt.AlignmentFlag.AlignVCenter)
        meta_row.addStretch()
        text_col.addLayout(meta_row)

        header.addLayout(text_col, 1)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.refresh_icon_btn = IconButton("refresh", 36, COLORS["secondary_text"], hover_bg=COLORS["hover_subtle"])
        self.refresh_icon_btn.setToolTip(tr('تست مجدد پینگ'))
        self.action_btn = PillButton(
            tr('قطع اتصال'), qc(COLORS["danger"], 28).name(QColor.NameFormat.HexArgb),
            qc(COLORS["danger"], 95).name(QColor.NameFormat.HexArgb),
            COLORS["danger"], qc(COLORS["danger"], 46).name(QColor.NameFormat.HexArgb),
            w=108, h=36, icon="power")
        actions.addWidget(self.refresh_icon_btn)
        actions.addWidget(self.action_btn)
        header.addLayout(actions)

        outer.addLayout(header)

        self.accent_line = QFrame()
        self.accent_line.setFixedHeight(2)
        outer.addWidget(self.accent_line)

        # ============================================================== HERO
        hero_panel = QFrame()
        hero_panel.setObjectName("heroPanel")
        hero_panel.setStyleSheet(f"""
            QFrame#heroPanel {{
                background-color: {COLORS['inner_card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 14px;
            }}
        """)
        hero_inner = QHBoxLayout(hero_panel)
        hero_inner.setContentsMargins(14, 10, 14, 10)
        hero_inner.setSpacing(16)

        self._gauge_wrap = QFrame()
        self._gauge_wrap.setFixedSize(116, 116)
        gw_lay = QVBoxLayout(self._gauge_wrap)
        gw_lay.setContentsMargins(0, 0, 0, 0)
        self.gauge = PingGauge(0, size=110)
        gw_lay.addWidget(self.gauge, 0, Qt.AlignmentFlag.AlignCenter)
        hero_inner.addWidget(self._gauge_wrap, 0, Qt.AlignmentFlag.AlignVCenter)

        hero_right = QVBoxLayout()
        hero_right.setSpacing(10)

        chips_row = QHBoxLayout()
        chips_row.setSpacing(10)
        self.dns1_chip = DNSChip("PRIMARY DNS", self.dns["primary"])
        self.dns2_chip = DNSChip("SECONDARY DNS", self.dns.get("secondary", self.dns["primary"]))
        chips_row.addWidget(self.dns1_chip, 1)
        chips_row.addWidget(self.dns2_chip, 1)
        hero_right.addLayout(chips_row)

        trend_box = QVBoxLayout()
        trend_box.setSpacing(4)
        trend_head = QHBoxLayout()
        trend_head.setSpacing(6)
        trend_head.addWidget(Icon("chart", 13, COLORS["muted_text"]))
        trend_lbl = QLabel(tr("روند پینگ"))
        trend_lbl.setStyleSheet(f"color: {COLORS['secondary_text']}; font-size: 11px; font-weight: 600; background: transparent;")
        trend_head.addWidget(trend_lbl)
        live_badge = QLabel(tr("زنده"))
        live_badge.setStyleSheet(f"""
            color: {COLORS['primary_lime']}; font-size: 9.5px; font-weight: 700;
            background-color: {COLORS['accent_soft']};
            border-radius: 6px; padding: 1px 8px;
        """)
        trend_head.addWidget(live_badge)
        trend_head.addStretch()
        self.stat_last = QLabel(tr("آماده سنجش"))
        self.stat_last.setStyleSheet(f"color: {COLORS['muted_text']}; font-size: 10.5px; background: transparent;")
        trend_head.addWidget(self.stat_last)
        trend_box.addLayout(trend_head)

        self.sparkline = SparklineWidget(COLORS["primary_lime"])
        self.sparkline.setFixedHeight(34)
        self._load_sparkline_history()
        trend_box.addWidget(self.sparkline)
        hero_right.addLayout(trend_box)

        hero_inner.addLayout(hero_right, 1)
        hero_inner.setAlignment(hero_right, Qt.AlignmentFlag.AlignVCenter)
        outer.addWidget(hero_panel, 1)

        # ============================================================= STATS
        stats_row = QHBoxLayout()
        stats_row.setContentsMargins(4, 2, 4, 0)
        stats_row.setSpacing(0)
        self.stat_duration = StatBlock("clock", tr('مدت اتصال'), COLORS["cyan"])
        self.stat_traffic = StatBlock("chart", tr('حجم ترافیک'), COLORS["primary_lime"])
        self.stat_traffic.value_lbl.setFont(pick_font(10, QFont.Weight.Bold))
        self.stat_traffic.value_lbl.setStyleSheet(
            f"color: {COLORS['primary_text']}; font-family: 'Segoe UI', 'Tahoma', Consolas; "
            f"font-size: 11.5px; font-weight: 700; background: transparent;")
        self.stat_stability = StatBlock("shield", tr('پایداری'), COLORS["success"])
        stat_blocks = (self.stat_duration, self.stat_traffic, self.stat_stability)
        for i, blk in enumerate(stat_blocks):
            stats_row.addLayout(blk, 1)
            if i < len(stat_blocks) - 1:
                sep = QFrame()
                sep.setFixedWidth(1)
                sep.setFixedHeight(28)
                sep.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
                stats_row.addWidget(sep, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addLayout(stats_row)

        self._paint_accent(self.dns["color"])
        self._paint_avatar_ring(self.dns["color"])
        self._paint_gauge_glow(self.dns["color"])

        # ------------------------------------------------------------ wiring
        self._started_at = _time.monotonic()
        self._io_baseline = backend.get_adapter_io_counters()
        self._ping_success = 0
        self._ping_total = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick_duration)
        self._timer.start(1000)

        # پینگ خودکار پس‌زمینه هر ۱۰ ثانیه تا «پایداری اتصال» یک عدد واقعی و
        # نه یک مقدار ثابت ساختگی باشد (بدون نیاز به کلیک دستی کاربر).
        self._auto_ping_timer = QTimer(self)
        self._auto_ping_timer.timeout.connect(self._background_ping)
        self._auto_ping_timer.start(10000)

        self.refresh_icon_btn.clicked.connect(self.refresh_ping)
        self.action_btn.clicked.connect(self.toggle_connection)

        # وضعیتِ اولیه‌ی صادقانه: اگر واقعاً به DNSی وصل نیستیم، به‌جای نمایشِ
        # گمراه‌کننده‌ی یک DNS از کاتالوگ، حالتِ «DNS متصل نیست» نشان داده می‌شود.
        if DNS_SERVICE.state == "connected":
            self._sync_status_ui(True)
            QTimer.singleShot(200, self.refresh_ping)
        else:
            self._apply_disconnected_state()

        GLOBAL_SIGNALS.adapter_changed.connect(self._on_adapter_changed)
        GLOBAL_SIGNALS.dns_connected.connect(self._on_external_dns_connected)
        # پایشگرِ دوره‌ای: تغییر/حذفِ DNS از هر مسیری (بیرون از برنامه هم) اینجا
        # منعکس می‌شود — payload یا آیتم DNS است یا None (قطع).
        GLOBAL_SIGNALS.connection_state_changed.connect(self._on_monitor_state)

    def _meta_dot(self):
        d = QLabel("·")
        d.setStyleSheet(f"color: {COLORS['muted_text']}; font-size: 12px; background: transparent;")
        return d

    def _load_sparkline_history(self):
        """چارت را با تاریخچه‌ی واقعیِ همین DNS (از دیسک) پر می‌کند؛ اگر تاریخچه‌ای
        نبود، خط صاف خنثی می‌ماند تا با اولین پینگ واقعی پر شود."""
        persisted = backend.load_ping_history(self._current_key)
        if persisted:
            self.sparkline.set_data(([0.0] * 30 + persisted)[-30:])
        else:
            self.sparkline.set_data([0.0] * 30)

    # ------------------------------------------------------------- state UI
    def _sync_status_ui(self, connected):
        """رنگ/متن پیل وضعیت و دکمه‌ی اصلی را با وضعیت واقعی اتصال هماهنگ می‌کند."""
        color = COLORS["success"] if connected else COLORS["danger"]
        self._status_text.setText(tr("متصل") if connected else tr("قطع"))
        self._status_text.setStyleSheet(
            f"color: {color}; background: transparent; border: none; font-size: 10px; font-weight: 700;")
        self._status_dot.set_color(color)
        if connected:
            self._status_dot.start()
        else:
            self._status_dot.stop()
        self.status_pill.setStyleSheet(f"""
            QFrame#statuspill {{
                background-color: {qc(color, 22).name(QColor.NameFormat.HexArgb)};
                border: 1px solid {qc(color, 90).name(QColor.NameFormat.HexArgb)};
                border-radius: 11px;
            }}
        """)
        if connected:
            danger = COLORS["danger"]
            self.action_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {qc(danger, 26).name(QColor.NameFormat.HexArgb)};
                    border: 1px solid {qc(danger, 95).name(QColor.NameFormat.HexArgb)};
                    border-radius: 10px; font-family: '{ui_utils.FONT_FAMILY}'; font-size: 12px; font-weight: 700;
                }}
                QPushButton:hover {{ background-color: {qc(danger, 44).name(QColor.NameFormat.HexArgb)}; }}
                QPushButton:disabled {{ color: {COLORS['muted_text']}; }}
            """)
            if hasattr(self.action_btn, "_label"):
                self.action_btn._label.setText(tr("قطع اتصال"))
                self.action_btn._label.setStyleSheet(f"color: {danger}; font-size: 12px; font-weight: 700; background: transparent; border: none;")
            if hasattr(self.action_btn, "_icon_widget"):
                self.action_btn._icon_widget.set_color(danger)
        else:
            lime = COLORS["primary_lime"]
            on_fg = COLORS["accent_text_on"]
            self.action_btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {lime};
                    border: 1px solid {lime};
                    border-radius: 10px; font-family: '{ui_utils.FONT_FAMILY}'; font-size: 12px; font-weight: 700;
                }}
                QPushButton:hover {{ background-color: {COLORS['lime_dark']}; border-color: {COLORS['lime_dark']}; }}
                QPushButton:disabled {{ background-color: {COLORS['hover_subtle']}; border-color: {COLORS['border']}; color: {COLORS['muted_text']}; }}
            """)
            if hasattr(self.action_btn, "_label"):
                self.action_btn._label.setText(tr("اتصال"))
                self.action_btn._label.setStyleSheet(f"color: {on_fg}; font-size: 12px; font-weight: 700; background: transparent; border: none;")
            if hasattr(self.action_btn, "_icon_widget"):
                self.action_btn._icon_widget.set_color(on_fg)

    def _apply_disconnected_state(self):
        """وضعیت شفاف «اتصال DNS برقرار نیست» با ظاهر تمیز."""
        self.name_lbl.setText(tr("DNS پیش‌فرض سیستم"))
        self.cat_lbl.setText(tr("آماده اتصال"))
        self.cat_lbl.setStyleSheet(self._category_style(COLORS["secondary_text"]))
        self.protocol_val.setText(tr("یک سرور از لیست منتخب انتخاب کنید"))
        self._dot2.hide()
        self.location_flag.hide()
        self.location_val.hide()
        self.dns1_chip.set_value("—")
        self.dns2_chip.set_value("—")
        self._sync_status_ui(False)
        self.action_btn._label.setText(tr('انتخاب DNS'))
        self._status_text.setText(tr('سیستم'))

        self.gauge.set_value(0)
        self.sparkline.set_data([0.0] * len(self.sparkline.data))
        self.stat_last.setText(tr('آماده سنجش'))
        self.stat_stability.set_text("—")
        self._current_key = None
        self.stat_duration.set_text("—")

        muted = COLORS["muted_text"]
        self._paint_accent(muted)
        self._paint_avatar_ring(muted)
        self._paint_gauge_glow(muted)
        self.setStyleSheet("")

    def _apply_dns_item(self, dns_item, connected):
        """نمایش کارت را با یک آیتم DNS واقعی (و وضعیت اتصال واقعی) بروزرسانی می‌کند."""
        self.setStyleSheet("")
        self._dot2.show()
        self.location_flag.show()
        self.location_val.show()

        # فقط وقتی هویتِ DNS واقعاً عوض شده، چارت را به تاریخچه‌ی DNS جدید سوییچ کن
        # (نه هر بار که وضعیت پول می‌شود) — این جلوی «ریست/صاف‌شدنِ» چارت هنگام
        # به‌روزرسانی‌های دوره‌ای را می‌گیرد.
        new_key = self._history_key_for(dns_item)
        if new_key != self._current_key:
            self._current_key = new_key
            self._load_sparkline_history()
            self.gauge.set_value(0)
            self._ping_success = 0
            self._ping_total = 0

        self._paint_accent(dns_item["color"])
        self._paint_avatar_ring(dns_item["color"])
        self._paint_gauge_glow(dns_item["color"])
        self.dns = dns_item
        self.avatar.icon_name = dns_item["icon"]
        self.avatar.color = QColor(dns_item["color"])
        self.avatar.update()
        self.name_lbl.setText(dns_item["name"])
        self.cat_lbl.setText(dns_item["category"])
        self.cat_lbl.setStyleSheet(self._category_style(dns_item["color"]))
        self.dns1_chip.set_value(dns_item["primary"])
        self.dns2_chip.set_value(dns_item.get("secondary", dns_item["primary"]))
        self.protocol_val.setText(dns_item["protocol"])
        self.location_val.setText(dns_item["location"])
        self.location_flag.code = (dns_item.get("loc_code") or "").upper()
        self.location_flag.update()
        self._sync_status_ui(connected)

    def _on_external_dns_connected(self, dns_item):
        self._apply_dns_item(dict(dns_item), True)
        self._started_at = _time.monotonic()
        self.refresh_ping()

    def _on_monitor_state(self, item):
        """از پایشگرِ دوره‌ای (هر ۲۰ ثانیه): تغییر/حذفِ واقعیِ DNS سیستم.
        item یک آیتم DNS است (متصل) یا None (هیچ DNSِ فعالی ست نیست)."""
        if item:
            if not self._current_key or item.get("primary") != self.dns.get("primary"):
                self._started_at = _time.monotonic()
            self._apply_dns_item(dict(item), True)
            self.refresh_ping()
        else:
            self._apply_disconnected_state()

    def _on_adapter_changed(self, adapter_name):
        """با انتخاب یک کارت‌شبکه‌ی دیگر از بالای برنامه: DNS/پینگ همان آداپتور واقعی نشان داده شود."""
        from services import CONNECTION_MONITOR
        self._io_baseline = backend.get_adapter_io_counters(adapter_name)
        self._started_at = _time.monotonic()
        self._ping_success = self._ping_total = 0
        DNS_SERVICE.state = "checking"
        DNS_SERVICE.connected_name = None
        GLOBAL_SIGNALS.connection_state_changed.emit(None)
        self.name_lbl.setText(tr('در حال بررسی DNS…'))
        CONNECTION_MONITOR.check()

    # --------------------------------------------------------------- timers
    @staticmethod
    def _fmt_bytes(num_bytes):
        if num_bytes < 1024 * 1024:
            return f"{num_bytes / 1024:.0f} KB"
        return f"{num_bytes / (1024 * 1024):.1f} MB"

    def _tick_duration(self):
        sent, recv = backend.get_adapter_io_counters()
        base_sent, base_recv = self._io_baseline
        up_delta = max(0, sent - base_sent)
        down_delta = max(0, recv - base_recv)
        self.stat_traffic.set_text(f"↑ {self._fmt_bytes(up_delta)}  ↓ {self._fmt_bytes(down_delta)}")

        if DNS_SERVICE.state != "connected":
            return
        self._duration_secs = int(_time.monotonic() - self._started_at)
        h = self._duration_secs // 3600
        m = (self._duration_secs % 3600) // 60
        s = self._duration_secs % 60
        self.stat_duration.set_text(f"{h:02d}:{m:02d}:{s:02d}")

    def _background_ping(self):
        """پینگ خودکار پس‌زمینه (هر ۱۰ ثانیه) — گیج، چارت، برچسب «آخرین تست پینگ»
        و پایداری اتصال را واقعاً و به‌طور کامل بروزرسانی می‌کند، نه فقط درصد پایداری."""
        if DNS_SERVICE.state != "connected":
            return
        self._bg_worker = PingWorker(self.dns.get("primary", "1.1.1.1"))
        self._bg_worker.finished_ping.connect(self._on_ping_done)
        self._bg_worker.start()

    def _record_stability(self, value):
        self._ping_total += 1
        if value is not None:
            self._ping_success += 1
        pct = int(round((self._ping_success / self._ping_total) * 100)) if self._ping_total else 100
        self.stat_stability.set_text(f"{pct}%")

        settings = backend.load_settings()
        threshold_bad = value is None or value > 150
        if threshold_bad and settings.get("quality_warning", True) and settings.get("notifications", True):
            now = _time.time()
            if now - getattr(self, "_last_quality_warn", 0) > 120:  # حداکثر هر ۲ دقیقه یک بار
                self._last_quality_warn = now
                backend.notify(tr('افت کیفیت DNS'),
                                tr('پینگ {} بالا رفته یا بی‌پاسخ است.').format(self.dns.get('name', tr('DNS فعلی'))))

    def refresh_ping(self):
        self.refresh_icon_btn.setEnabled(False)
        self.worker = PingWorker(self.dns.get("primary", "1.1.1.1"))
        self.worker.finished_ping.connect(self._on_ping_done)
        self.worker.start()

    def _on_ping_done(self, value):
        if not self._current_key or getattr(self.sender(),"host",None) != self.dns.get("primary"):
            self.refresh_icon_btn.setEnabled(True)
            return
        self._record_stability(value)
        backend.record_ping_sample(self.dns.get("key"), self.dns.get("name", ""), value)
        value = value if value is not None else 0
        self.gauge.set_value(value)
        self.sparkline.push(min(value, 200) / 100)
        backend.save_ping_history(self._current_key, self.sparkline.data)
        self.refresh_icon_btn.setEnabled(True)
        self.stat_last.setText(tr("همین الان"))

    def toggle_connection(self):
        if DNS_SERVICE.state != "connected" and self._current_key is None:
            self.window()._navigate("dns_list")
            return
        if DNS_SERVICE.state == "connected":
            self.action_btn.setEnabled(False)
            self._disc_worker = DNSDisconnectWorker()
            self._disc_worker.finished_disconnect.connect(self._on_disconnected)
            self._disc_worker.start()
        else:
            self.action_btn.setEnabled(False)
            self._apply_worker = DNSApplyWorker(self.dns)
            self._apply_worker.finished_apply.connect(self._on_reconnected)
            self._apply_worker.start()

    def _on_disconnected(self, ok):
        self.action_btn.setEnabled(True)
        if ok:
            DNS_SERVICE.disconnect()
            GLOBAL_SIGNALS.connection_state_changed.emit(None)
        else:
            QMessageBox.warning(self, tr('خطا'), tr('قطع اتصال DNS ناموفق بود.'))

    def _on_reconnected(self, ok, err, dns):
        self.action_btn.setEnabled(True)
        if ok:
            DNS_SERVICE.set_connected(dns["name"])
            # بازسازی کامل نمایش کارت (نام/دسته/آی‌پی/پروتکل/موقعیت) — قبلاً فقط
            # نقطه‌ی وضعیت سبز می‌شد و اطلاعات DNS تازه نمایش داده نمی‌شد.
            GLOBAL_SIGNALS.dns_connected.emit(dns)
            self._io_baseline = backend.get_adapter_io_counters()
        else:
            QMessageBox.warning(self, tr('خطا در اتصال DNS'),
                                 err or tr('اعمال DNS ناموفق بود. برنامه را با دسترسی ادمین اجرا کنید.'))

    def load_dns(self, dns):
        """از بیرون (مثلاً با کلیک روی یک DNS منتخب) صدا زده می‌شود؛ فقط هویت
        نمایش‌داده‌شده را عوض می‌کند — پیل وضعیت اتصال دست‌نخورده باقی می‌ماند،
        دقیقاً مثل رفتار نسخه‌ی قبلی."""
        self.dns = dns
        self._dot2.show()
        self.location_flag.show()
        self.location_val.show()
        self.avatar.icon_name = dns["icon"]
        self.avatar.color = QColor(dns["color"])
        self.avatar.update()
        self.name_lbl.setText(dns["name"])
        self.cat_lbl.setText(dns["category"])
        self.cat_lbl.setStyleSheet(self._category_style(dns["color"]))
        self.dns1_chip.set_value(dns["primary"])
        self.dns2_chip.set_value(dns["secondary"])
        self.protocol_val.setText(dns["protocol"])
        self.location_val.setText(dns["location"])
        self.location_flag.code = (dns.get("loc_code") or "").upper()
        self.location_flag.update()
        self._paint_accent(dns["color"])
        self._paint_avatar_ring(dns["color"])
        self._paint_gauge_glow(dns["color"])

class NetworkHealthCard(QFrame):
    # هر مقصد یک هدف واقعی و شناخته‌شده است تا پینگ واقعی به آن، تخمینی صادقانه
    # از تأخیر شبکه به آن منطقه بدهد. برای ترکیه و آمریکا از دامنه‌ی رسمی
    # استفاده شده (نه یک IP خام حدسی) چون این دامنه‌ها همیشه توسط CDN/زیرساخت
    # واقعی آن کشور پاسخ‌گو هستند و به‌مراتب پایدارتر از یک IP ثابت‌اند.
    DESTS = [
        {"country": tr('ایران'), "city": "Tehran", "code": "IR", "color": COLORS["success"], "host": "178.22.122.100"},
        {"country": tr('ترکیه'), "city": "Ankara", "code": "TR", "color": COLORS["warning"], "host": "turktelekom.com.tr"},
        {"country": tr('آلمان'), "city": "Frankfurt", "code": "DE", "color": COLORS["danger"], "host": "84.200.69.80"},
        {"country": tr('آمریکا'), "city": "Washington", "code": "US", "color": COLORS["cyan"], "host": "usa.gov"},
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 10)
        outer.setSpacing(6)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        title_row.addWidget(Icon("wifi", 17, COLORS["cyan"]))
        title = QLabel(tr("سلامت شبکه"))
        title.setFont(pick_font(14, QFont.Weight.DemiBold))
        title.setStyleSheet(f"color: {COLORS['primary_text']}; font-size: 14px; font-weight: 700; background: transparent;")
        title_row.addWidget(title)
        title_row.addStretch()
        badge_live = QLabel(tr("۴ منطقه"))
        badge_live.setStyleSheet(
            f"color: {COLORS['muted_text']}; font-size: 10px; font-weight: 600; "
            f"background-color: {COLORS['hover_subtle']}; border-radius: 6px; padding: 2px 8px;")
        title_row.addWidget(badge_live)
        outer.addLayout(title_row)

        rows_col = QVBoxLayout()
        rows_col.setSpacing(6)
        self._rows = []

        for row_i, d in enumerate(self.DESTS):
            row = QHBoxLayout()
            row.setSpacing(10)

            badge = CountryBadge(d["code"], d["color"], 32)
            row.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)

            col = QVBoxLayout()
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(1)
            c = rlabel(d["country"], 12, COLORS["primary_text"], QFont.Weight.Bold)
            city = ltr_label(d["city"], 9.5, COLORS["muted_text"])
            city.setAlignment(leading_edge() | Qt.AlignmentFlag.AlignVCenter)
            col.addWidget(c)
            col.addWidget(city)
            col_w = QWidget()
            col_w.setStyleSheet("background: transparent;")
            col_w.setLayout(col)
            col_w.setFixedSize(72, 38)
            row.addWidget(col_w, 0, Qt.AlignmentFlag.AlignVCenter)

            spark = SparklineWidget(d["color"])
            spark.setFixedHeight(22)
            row.addWidget(spark, 1, Qt.AlignmentFlag.AlignVCenter)

            pcol = QVBoxLayout()
            pcol.setContentsMargins(0, 0, 0, 0)
            pcol.setSpacing(3)
            pcol.setAlignment(Qt.AlignmentFlag.AlignCenter)
            pv = ltr_label("— ms", 11.5, COLORS["primary_text"], QFont.Weight.DemiBold)
            pv.setAlignment(Qt.AlignmentFlag.AlignCenter)
            qv = QLabel(tr("در حال سنجش"))
            qv.setAlignment(Qt.AlignmentFlag.AlignCenter)
            qv.setStyleSheet(f"""
                color: {COLORS['secondary_text']}; font-size: 9.5px; font-weight: 700;
                background: {COLORS['hover_subtle']}; border-radius: 5px; padding: 1px 6px;
            """)
            pcol.addWidget(pv, 0, Qt.AlignmentFlag.AlignCenter)
            pcol.addWidget(qv, 0, Qt.AlignmentFlag.AlignCenter)
            pcol_w = QWidget()
            pcol_w.setStyleSheet("background: transparent;")
            pcol_w.setLayout(pcol)
            pcol_w.setFixedSize(76, 40)
            row.addWidget(pcol_w, 0, Qt.AlignmentFlag.AlignVCenter)

            rows_col.addLayout(row)
            self._rows.append((d, spark, pv, qv))

            if row_i < len(self.DESTS) - 1:
                line = QFrame()
                line.setFixedHeight(1)
                line.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
                rows_col.addWidget(line)

        outer.addLayout(rows_col, 1)

        self._measure_timer = QTimer(self)
        self._measure_timer.timeout.connect(self._measure_all)
        self._measure_timer.start(30000)
        QTimer.singleShot(250, self._measure_all)

    def _measure_all(self):
        hosts = [(i, d["host"]) for i, (d, _, _, _) in enumerate(self._rows)]
        self._worker = ScanWorker(hosts)
        self._worker.finished_scan.connect(self._on_measured)
        self._worker.start()

    def _on_measured(self, results):
        for (d, spark, pv, qv), val in zip(self._rows, results):
            if val is None:
                pv.setText("— ms")
                qv.setText(tr('بی‌پاسخ'))
                qv.setStyleSheet(f"color: {COLORS['danger']}; font-size: 10px;")
                continue
            q = tr('عالی') if val < 40 else (tr('متوسط') if val < 90 else tr('ضعیف'))
            color = COLORS["success"] if q == tr('عالی') else (COLORS["warning"] if q == tr('متوسط') else COLORS["danger"])
            qv.setText(q)
            qv.setStyleSheet(f"""
                color: {color}; font-size: 10px; font-weight: 700;
                background-color: {qc(color, 26).name(QColor.NameFormat.HexArgb)};
                border: 1px solid {qc(color, 70).name(QColor.NameFormat.HexArgb)};
                border-radius: 4px; padding: 1px 6px;
            """)
            animate_number_text(pv, val, " ms")
            spark.push(min(val, 200) / 100)