"""Local DNS ranking and automatic switching controls."""

from i18n import tr
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget, QProgressBar
from PyQt6.QtGui import QFont
from ui_utils import ltr_label, right_hug, rlabel
from ui_kit import PageHeader, SectionCard, DataTable, primary_button, ghost_button
from widgets_basic import Icon, ToggleSwitch
from theme import COLORS
from dns_data import AUTO_SWITCH_HISTORY
from services import AUTO_CATEGORIES, AUTO_ENGINE
from page_dns_catalog import FilterChip, make_filter_group
from resolver_lab import PROBES, DOMAINS


class AutoModePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setSpacing(12)
        head = PageHeader(tr('انتخاب هوشمند DNS'), tr('سنجش مستقیم از مسیر فعلی ویندوز • بدون سرویس واسط'), "brain")
        test = head.add_action(primary_button(tr('فقط سنجش'), icon="activity", width=148))
        test.clicked.connect(lambda: AUTO_ENGINE.run_analysis(preview=True))
        outer.addWidget(head)
        cat_card = SectionCard(tr('تغییر خودکار DNS کارت انتخابی'), "bolt")
        toggle = ToggleSwitch(checked=AUTO_ENGINE.enabled)
        toggle.toggled_signal.connect(AUTO_ENGINE.set_enabled)
        AUTO_ENGINE.enabled_changed.connect(toggle.setChecked)
        cat_card.add_action(toggle)
        cat_lay = cat_card.body
        chips_row = QHBoxLayout()
        chips_row.setSpacing(8)
        self._category_chips = {}
        for key, meta in AUTO_CATEGORIES.items():
            chip = FilterChip(meta["label"], active=(key == AUTO_ENGINE.category))
            chip.clicked.connect(lambda _=False, k=key: AUTO_ENGINE.set_category(k))
            chips_row.addWidget(chip)
            self._category_chips[key] = chip
        # گروه تک‌انتخابی: انتخاب یک دسته واقعاً بقیه را خاموش می‌کند
        self._cat_group = make_filter_group(list(self._category_chips.values()))
        chips_row.addStretch()
        cat_lay.addLayout(chips_row)
        self.domains = ltr_label("", 11, COLORS["muted_text"])
        cat_lay.addWidget(self.domains)
        self._sync_category_chips(AUTO_ENGINE.category)
        AUTO_ENGINE.category_changed.connect(self._sync_category_chips)
        cat_lay.addWidget(rlabel(tr('سه پاسخ موفق و دو برد پیاپی لازم است. اگر DNS فعلی هر سه پاسخ را بدهد، هزینه باید حداقل ۱۵٪ و ۵ میلی‌ثانیه کمتر باشد.'), 12, COLORS["secondary_text"], wrap=True))
        self.bar = QProgressBar()
        self.bar.setFixedHeight(5)
        self.bar.setTextVisible(False)
        self.bar.setStyleSheet(f"QProgressBar {{background:{COLORS['track_bg']};border:none}} QProgressBar::chunk {{background:{COLORS['cyan']}}}")
        cat_lay.addWidget(self.bar)
        self.note = rlabel(AUTO_ENGINE.last_status, 13, COLORS["primary_lime"], wrap=True)
        cat_lay.addWidget(self.note)
        AUTO_ENGINE.status_changed.connect(self.note.setText)
        AUTO_ENGINE.progress.connect(self.progress)
        outer.addWidget(cat_card)
        results = SectionCard(tr('رتبه‌بندی آخرین سنجش'), "server", accent=COLORS["cyan"])
        export = results.add_action(ghost_button(tr('خروجی CSV'), width=124))
        self.table = DataTable([(tr('رتبه'),60),(tr('سرور'),0),("IPv4",142),(tr('موفق'),68),(tr('میانه'),80),(tr('نوسان'),80),(tr('هزینه'),86)],row_height=36)
        self.table.setMinimumHeight(194)
        export.clicked.connect(lambda:self.table.export_csv("Routivyx-smart.csv"))
        results.body.addWidget(self.table)
        results.body.addWidget(rlabel(tr('زمان‌ها به میلی‌ثانیه‌اند. هزینه برابر میانه به‌علاوه یک‌چهارم فاصله سریع‌ترین و کندترین پاسخ و ۹۰۰ برای هر پاسخ از دست رفته است. کمتر بهتر است.'),11,COLORS["muted_text"],wrap=True))
        outer.addWidget(results)
        AUTO_ENGINE.ranking.connect(self.render)
        self.render(AUTO_ENGINE.rows)
        history = SectionCard(tr('تاریخچه تغییرات خودکار'), "history")
        self.history_rows_container = QVBoxLayout()
        history.body.addLayout(self.history_rows_container)
        self._render_history()
        AUTO_ENGINE.switch_done.connect(self._render_history)
        outer.addWidget(history)
        outer.addStretch()

    def progress(self, counts):
        self.bar.setRange(0, counts[1])
        self.bar.setValue(counts[0])

    def render(self, rows):
        self.bar.setValue(self.bar.maximum() if rows else 0)
        self.table.set_rows([[i, r["name"] + (tr(' • فعلی') if r["current"] else ""),
                              r["address"], f"{r['hits']}/3",
                              *(r[k] if r[k] is not None else "—" for k in ("ms","spread","cost"))]
                             for i,r in enumerate(rows,1)])

    def _sync_category_chips(self, active_key):
        self.domains.setText("   •   ".join(PROBES.get(active_key, DOMAINS)))
        for key, chip in self._category_chips.items():
            chip.setChecked(key == active_key)
            chip.setStyleSheet(chip.styleSheet())  # force restyle via :checked pseudo-state

    def _render_history(self):
        # پاک‌کردن ردیف‌های قبلی
        while self.history_rows_container.count():
            item = self.history_rows_container.takeAt(0)
            w = item.widget()
            lay_item = item.layout()
            if w:
                w.setParent(None)
                w.deleteLater()
            elif lay_item is not None:
                while lay_item.count():
                    sub = lay_item.takeAt(0)
                    sw = sub.widget()
                    if sw:
                        sw.setParent(None)
                        sw.deleteLater()

        if not AUTO_SWITCH_HISTORY:
            empty = rlabel(tr('هنوز هیچ سوییچ خودکاری رخ نداده است.'), 11, COLORS["muted_text"])
            self.history_rows_container.addLayout(right_hug(empty))
            return

        for i, h in enumerate(AUTO_SWITCH_HISTORY):
            row = QHBoxLayout()
            row.setSpacing(10)
            row.addWidget(Icon("dot", 9, h["color"]))
            row.addWidget(ltr_label(h["time"], 11, COLORS["muted_text"], family="Consolas"))
            row.addWidget(ltr_label(h["dns"], 11, COLORS["primary_text"], QFont.Weight.DemiBold))
            row.addStretch()
            row.addWidget(rlabel(h["reason"], 10, h["color"]))
            self.history_rows_container.addLayout(row)
            if i < len(AUTO_SWITCH_HISTORY) - 1:
                sep = QFrame()
                sep.setFixedHeight(1)
                sep.setStyleSheet(f"background-color: {COLORS['border']}; border: none;")
                self.history_rows_container.addWidget(sep)
