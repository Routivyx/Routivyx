
from i18n import tr, leading_edge
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import QFrame, QLabel, QHBoxLayout, QVBoxLayout
from PyQt6.QtGui import QFont
from ui_utils import rlabel
from ui_kit import primary_button
from theme import COLORS
import psutil
import time


class TrafficStrip(QFrame):
    """Aggregate local network throughput, not an internet speed test."""
    def __init__(self,navigate):
        super().__init__()
        self.setObjectName("traffic")
        self.setStyleSheet(f"""
          QFrame#traffic {{border:1px solid {COLORS['accent_border']};border-radius:16px;
          background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {COLORS['card_background']}, stop:1 {COLORS['accent_soft']});}}
        """)
        row = QHBoxLayout(self)
        row.setContentsMargins(20,10,20,10)
        row.setSpacing(24)
        col = QVBoxLayout()
        col.setSpacing(1)
        col.addWidget(rlabel(tr('ترافیک زنده'),15,COLORS["primary_text"],QFont.Weight.Bold))
        col.addWidget(rlabel(tr('مجموع کارت‌های شبکه'),11,COLORS["secondary_text"]))
        row.addLayout(col)
        self.values=[]
        for title,color in ((tr('↓   دریافت'),"primary_lime"),(tr('↑   ارسال'),"cyan")):
            group = QVBoxLayout()
            group.setSpacing(0)
            group.addWidget(rlabel(title,11,COLORS["secondary_text"]))
            label = QLabel("—")
            label.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            label.setAlignment(leading_edge())
            label.setStyleSheet(f"font: bold 16px Consolas;color:{COLORS[color]}")
            label.setMinimumWidth(120)
            group.addWidget(label)
            self.values.append(label)
            row.addLayout(group)
        row.addStretch()
        action = primary_button(tr('مقایسهٔ DNS'),icon="bolt",width=148,height=38)
        action.clicked.connect(lambda:navigate.emit("lab"))
        row.addWidget(action)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.last=None

    def showEvent(self,event):
        super().showEvent(event)
        self.last=None
        self.tick()
        self.timer.start(1500)

    def hideEvent(self,event):
        self.timer.stop()
        super().hideEvent(event)

    def tick(self):
        data=psutil.net_io_counters()
        if not data:
            return
        now=time.monotonic()
        if self.last:
            then,previous=self.last
            for label,field in zip(self.values,("bytes_recv","bytes_sent")):
                speed=max(0,getattr(data,field)-getattr(previous,field))/max(.01,now-then)/1024
                label.setText(f"{speed:.1f} KiB/s" if speed<1024 else f"{speed/1024:.2f} MiB/s")
        self.last=now,data
