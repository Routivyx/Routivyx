#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""بهینه‌ساز شبکه و جادوگر تعمیر.

فلسفه‌ی این صفحه: هیچ تغییری پشت پرده اعمال نمی‌شود. هر بهینه‌سازی می‌گوید
دقیقاً چه می‌کند، چه ریسکی دارد و برای برگشتش یک کلیک کافی است.
"""

from i18n import tr, ui_direction

from PyQt6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout, QWidget
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from theme import COLORS
from ui_utils import right_hug, rlabel
import ui_kit as kit
from ui_kit import (
    OutputConsole, PageHeader, ProgressStrip, SectionCard, SegmentedTabs, StatTile,
    StatusPill, confirm, ghost_button, primary_button, danger_button, toast,
)
from widgets_basic import Icon, ToggleSwitch
from tasks import run_task

from netkit import runner as nk_runner
from netkit import tweaks as nk_tweaks


RISK_STYLE = {
    nk_tweaks.RISK_SAFE: (tr('کم‌ریسک'), "success"),
    nk_tweaks.RISK_MEDIUM: (tr('نیازمند دقت'), "warning"),
}


class TweakRow(QFrame):
    """یک بهینه‌سازی: عنوان، توضیح، اثر، ریسک و کلید روشن/خاموش."""

    def __init__(self, tweak, on_toggle, parent=None):
        super().__init__(parent)
        self._tweak = tweak
        self._on_toggle = on_toggle
        self.setLayoutDirection(ui_direction())
        self.setObjectName("tweakRow")
        self.setStyleSheet(f"""
            QFrame#tweakRow {{
                background: {COLORS['inner_card_background']};
                border: 1px solid {COLORS['border']};
                border-radius: 12px;
            }}
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(13, 11, 13, 11)
        layout.setSpacing(12)

        self.switch = ToggleSwitch(False)
        self.switch.setAccessibleName(tweak["title"])
        self.switch.toggled_signal.connect(self._emit)
        layout.addWidget(self.switch, 0, Qt.AlignmentFlag.AlignTop)

        risk_label, risk_key = RISK_STYLE.get(tweak["risk"], ("—", "muted_text"))
        self.risk_pill = StatusPill(risk_label, COLORS[risk_key])
        layout.addWidget(self.risk_pill, 0, Qt.AlignmentFlag.AlignTop)

        text = QVBoxLayout()
        text.setSpacing(3)
        title_row = QHBoxLayout()
        title_row.setSpacing(7)
        title_row.addWidget(Icon("bolt", 15, COLORS[risk_key]))
        title_row.addWidget(rlabel(tweak["title"], 13, COLORS["primary_text"],
                                    weight=QFont.Weight.DemiBold))
        title_row.addStretch(1)
        text.addLayout(title_row)
        text.addWidget(rlabel(tweak["desc"], 11, COLORS["muted_text"], wrap=True))

        meta = rlabel(tr('نتیجه: {}').format(tweak['impact'])
                      + (tr('  ·  نیاز به ری‌استارت {}').format(tweak['restart'])
                         if tweak["restart"] != "—" else ""),
                      10, COLORS["secondary_text"], wrap=True)
        text.addWidget(meta)
        layout.addLayout(text, 1)

    def set_state(self, enabled):
        if self.switch.isChecked() != enabled:
            # setChecked فقط انیمیشن را اجرا می‌کند و سیگنالی نمی‌فرستد
            # (toggled_signal تنها از mousePressEvent می‌آید)، پس حلقه‌ی
            # بازخوردی وجود ندارد.
            self.switch.setChecked(enabled)

    def _emit(self, checked):
        self._on_toggle(self._tweak, checked)


class OptimizerPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(ui_direction())
        self._rows = {}
        self._busy = False

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        self.header = PageHeader(
            tr('بهینه‌سازی و تعمیر'), tr('تنظیم‌های واقعی ویندوز برای تاخیر کمتر — همه با امکان برگشت'),
            icon="rocket", accent=COLORS["primary_lime"])
        refresh = self.header.add_action(ghost_button(tr('خواندن وضعیت'), icon="refresh", width=132))
        refresh.clicked.connect(self.reload)
        root.addWidget(self.header)

        self.tabs = SegmentedTabs([tr('بهینه‌سازی'), tr('تعمیر شبکه')], accent=COLORS["primary_lime"])
        self.tabs.changed.connect(self._on_tab)
        root.addWidget(self.tabs)

        host = QWidget()
        host.setStyleSheet("background: transparent;")
        self.stack_layout = QVBoxLayout(host)
        self.stack_layout.setContentsMargins(0, 0, 0, 0)
        self.stack_layout.setSpacing(0)
        root.addWidget(host, 1)

        self.panels = [self._build_tweaks_panel(), self._build_repair_panel()]
        for panel in self.panels:
            self.stack_layout.addWidget(panel)
            panel.hide()
        self.panels[0].show()

        self.reload()

    def _on_tab(self, index):
        for i, panel in enumerate(self.panels):
            panel.setVisible(i == index)

    # -------------------------------------------------- تب ۱: بهینه‌سازی
    def _build_tweaks_panel(self):
        body, layout = kit.page_body()

        tiles = QHBoxLayout()
        tiles.setSpacing(9)
        self.tile_active = StatTile(tr('بهینه‌سازی‌های فعال'), "—", COLORS["primary_lime"], "bolt")
        self.tile_total = StatTile(tr('کل موارد'), str(len(nk_tweaks.TWEAKS)), COLORS["cyan"], "list")
        self.tile_admin = StatTile(tr('دسترسی ادمین'), "—", COLORS["warning"], "shield")
        for tile in (self.tile_active, self.tile_total, self.tile_admin):
            tiles.addWidget(tile, 1)
        layout.addLayout(tiles)

        preset = SectionCard(
            tr('پیش‌تنظیم گیمینگ'), "gamepad", accent=COLORS["magenta"],
            subtitle=tr('پنج تغییرِ کم‌ریسکِ مؤثر بر تاخیر را یکجا روشن می‌کند: Nagle، محدودیت throttling، اولویت بازی‌ها، پهنای باند QoS و CTCP'))
        self.preset_progress = ProgressStrip(COLORS["magenta"])
        preset.body.addWidget(self.preset_progress)
        self.preset_status = rlabel("", 11, COLORS["muted_text"], wrap=True)
        self.preset_status.hide()
        preset.body.addLayout(right_hug(self.preset_status))

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.btn_preset = primary_button(tr('اعمال پیش‌تنظیم گیمینگ'), COLORS["magenta"],
                                          icon="rocket", width=206, height=38)
        self.btn_revert = danger_button(tr('بازگرداندن همه به پیش‌فرض'), icon="refresh",
                                         width=216, height=38)
        self.btn_preset.clicked.connect(self._apply_preset)
        self.btn_revert.clicked.connect(self._revert_all)
        buttons.addStretch(1)
        buttons.addWidget(self.btn_revert)
        buttons.addWidget(self.btn_preset)
        preset.body.addLayout(buttons)
        layout.addWidget(preset)

        for category, label in nk_tweaks.CATEGORY_LABELS.items():
            items = [t for t in nk_tweaks.TWEAKS if t["category"] == category]
            if not items:
                continue
            card = SectionCard(label, _CATEGORY_ICON.get(category, "gear"),
                               accent=_CATEGORY_COLOR.get(category, COLORS["primary_lime"]))
            for tweak in items:
                row = TweakRow(tweak, self._toggle_tweak)
                self._rows[tweak["id"]] = row
                card.body.addWidget(row)
            layout.addWidget(card)

        layout.addStretch(1)
        return kit.scroll_page(body)

    def reload(self):
        run_task(self, nk_tweaks.read_states, on_done=self._on_states,
                 on_error=lambda _message: None)
        run_task(self, nk_runner.is_admin, on_done=self._on_admin,
                 on_error=lambda _message: None)

    def _on_states(self, states):
        active = 0
        for tweak_id, row in self._rows.items():
            enabled = bool((states or {}).get(tweak_id))
            row.set_state(enabled)
            active += 1 if enabled else 0
        self.tile_active.set_value(active)

    def _on_admin(self, is_admin):
        self.tile_admin.set_value(tr('دارد') if is_admin else tr('ندارد'),
                                   COLORS["success"] if is_admin else COLORS["danger"])
        if not is_admin:
            self.header.setToolTip(
                tr('برنامه بدون دسترسی ادمین اجرا شده — تغییرهای رجیستری ذخیره نمی‌شوند.'))

    def _toggle_tweak(self, tweak, enable):
        if enable and tweak["risk"] == nk_tweaks.RISK_MEDIUM:
            if not confirm(self, tweak["title"],
                           tr('{}\n\nاین تغییر «نیازمند دقت» علامت خورده: روی همه‌ی سیستم‌ها نتیجه‌ی یکسان نمی‌دهد. اگر بعد از اعمال اوضاع بدتر شد، همین کلید را خاموش کنید یا «بازگرداندن همه» را بزنید.\n\nاعمال شود؟').format(tweak['desc']),
                           confirm_text=tr('اعمال کن')):
                self._rows[tweak["id"]].set_state(not enable)
                return
        run_task(self, nk_tweaks.apply_tweak, tweak["id"], enable,
                 on_done=self._on_tweak_result,
                 on_error=lambda message: self._on_tweak_result((False, message)))

    def _on_tweak_result(self, result):
        ok, message = result if isinstance(result, tuple) else (False, str(result))
        toast(self, message, "ok" if ok else "error", duration=4200)
        self.reload()

    def _apply_preset(self):
        if not confirm(self, tr('پیش‌تنظیم گیمینگ'),
                       tr('پنج بهینه‌سازیِ کم‌ریسک روشن می‌شوند. همه‌شان با «بازگرداندن همه به پیش‌فرض» قابل برگشت‌اند. ادامه؟'), confirm_text=tr('اعمال کن')):
            return
        self._set_busy(True)
        self.preset_progress.start()
        self.preset_status.show()
        run_task(self, nk_tweaks.apply_gaming_preset,
                 on_progress=lambda title: self.preset_status.setText(tr('در حال اعمال: {}').format(title)),
                 on_done=self._on_batch_done,
                 on_error=lambda message: self._on_batch_done(None, message))

    def _revert_all(self):
        if not confirm(self, tr('بازگرداندن همه'),
                       tr('همه‌ی بهینه‌سازی‌ها به مقدار پیش‌فرض ویندوز برمی‌گردند. ادامه؟'),
                       danger=True, confirm_text=tr('برگردان')):
            return
        self._set_busy(True)
        self.preset_progress.start()
        self.preset_status.show()
        run_task(self, nk_tweaks.revert_all,
                 on_progress=lambda title: self.preset_status.setText(tr('در حال برگرداندن: {}').format(title)),
                 on_done=self._on_batch_done,
                 on_error=lambda message: self._on_batch_done(None, message))

    def _on_batch_done(self, results, error=None):
        self.preset_progress.stop()
        self._set_busy(False)
        if error or results is None:
            self.preset_status.setText(error or tr('عملیات ناموفق بود.'))
            return
        done = sum(1 for _title, ok, _msg in results if ok)
        self.preset_status.setText(
            tr('{} از {} مورد با موفقیت اعمال شد. برای اثر کامل، ویندوز را ری‌استارت کنید.').format(done, len(results)))
        toast(self, tr('{} از {} مورد اعمال شد.').format(done, len(results)),
              "ok" if done else "warn")
        self.reload()

    def _set_busy(self, busy):
        self._busy = busy
        self.btn_preset.setEnabled(not busy)
        self.btn_revert.setEnabled(not busy)

    # ------------------------------------------------- تب ۲: تعمیر شبکه
    def _build_repair_panel(self):
        body, layout = kit.page_body()

        card = SectionCard(
            tr('جادوگر تعمیر شبکه'), "tools", accent=COLORS["warning"],
            subtitle=tr('همان کارهایی که پشتیبانی ISP تلفنی می‌گوید انجام بده — اینجا با یک کلیک و با توضیح اینکه هرکدام دقیقاً چه می‌کنند'))

        self.repair_checks = {}
        for step in nk_tweaks.REPAIR_STEPS:
            row = QHBoxLayout()
            row.setSpacing(9)
            check = kit.checkbox("", not step["reboot"], COLORS["warning"])
            self.repair_checks[step["id"]] = check
            text = QVBoxLayout()
            text.setSpacing(2)
            title = step["title"] + (tr('  ·  نیاز به ری‌استارت') if step["reboot"] else "")
            text.addWidget(rlabel(title, 12, COLORS["primary_text"], weight=QFont.Weight.DemiBold))
            text.addWidget(rlabel(step["desc"], 10, COLORS["muted_text"], wrap=True))
            row.addStretch(0)
            row.addWidget(check, 0, Qt.AlignmentFlag.AlignTop)
            row.addLayout(text, 1)
            container = QWidget()
            container.setLayout(row)
            card.body.addWidget(container)

        select_row = QHBoxLayout()
        select_row.setSpacing(8)
        btn_all = ghost_button(tr('انتخاب همه'), width=112)
        btn_none = ghost_button(tr('لغو انتخاب'), width=112)
        btn_all.clicked.connect(lambda: self._set_all_repairs(True))
        btn_none.clicked.connect(lambda: self._set_all_repairs(False))
        self.btn_repair = primary_button(tr('اجرای مراحل انتخاب‌شده'), COLORS["warning"],
                                          icon="play", width=196, height=38)
        self.btn_repair.clicked.connect(self._run_repair)
        select_row.addWidget(btn_all)
        select_row.addWidget(btn_none)
        select_row.addStretch(1)
        select_row.addWidget(self.btn_repair)
        card.body.addLayout(select_row)

        self.repair_progress = ProgressStrip(COLORS["warning"])
        card.body.addWidget(self.repair_progress)

        self.repair_console = OutputConsole(tr('خروجی مراحل تعمیر اینجا نمایش داده می‌شود…'),
                                             height=210)
        card.body.addWidget(self.repair_console)
        layout.addWidget(card, 1)

        warn = SectionCard(tr('قبل از اجرا بخوانید'), "shield", accent=COLORS["danger"])
        warn.body.addWidget(rlabel(
            tr('«بازنشانی Winsock» و «بازنشانی پشته‌ی TCP/IP» عمیق‌ترین کارهای این لیست‌اند: تنظیم‌های دستیِ شبکه (از جمله پیکربندی‌های VPN و پراکسی) پاک می‌شوند و تا ری‌استارت‌نکردن ویندوز، اتصال ممکن است ناپایدار بماند. برای همین به‌صورت پیش‌فرض تیک نخورده‌اند — فقط وقتی بزنید که مراحل سبک‌تر جواب نداده باشند. همه‌ی مراحل به دسترسی ادمین نیاز دارند.'),
            11, COLORS["muted_text"], wrap=True))
        layout.addWidget(warn)
        return kit.scroll_page(body)

    def _set_all_repairs(self, checked):
        for check in self.repair_checks.values():
            check.setChecked(checked)

    def _run_repair(self):
        selected = [sid for sid, check in self.repair_checks.items() if check.isChecked()]
        if not selected:
            toast(self, tr('حداقل یک مرحله را انتخاب کنید.'), "warn")
            return
        heavy = [s for s in nk_tweaks.REPAIR_STEPS if s["id"] in selected and s["reboot"]]
        message = tr('مراحل انتخاب‌شده اجرا شوند؟')
        if heavy:
            names = tr('، ').join(s["title"] for s in heavy)
            message = (tr('از بین انتخاب‌های شما، «{}» تنظیم‌های شبکه را به حالت اولیه برمی‌گرداند و تا ری‌استارت ویندوز اتصال ممکن است قطع یا ناپایدار شود.\n\nادامه می‌دهید؟').format(names))
        if not confirm(self, tr('اجرای تعمیر'), message,
                       danger=bool(heavy), confirm_text=tr('اجرا کن')):
            return

        self.repair_console.clear()
        self.repair_progress.start()
        self.btn_repair.setEnabled(False)
        run_task(self, nk_tweaks.run_repair, selected,
                 on_progress=lambda title: self.repair_console.append_line(title, "cmd"),
                 on_done=self._on_repair_done,
                 on_error=lambda message: self._on_repair_done(None, message))

    def _on_repair_done(self, payload, error=None):
        self.repair_progress.stop()
        self.btn_repair.setEnabled(True)
        if error or not payload:
            self.repair_console.append_line(error or tr('اجرا ناموفق بود.'), "error")
            return
        results, needs_reboot = payload
        for title, ok, out in results:
            self.repair_console.append_line(
                f"{title} — {tr('موفق') if ok else tr('ناموفق')}", "ok" if ok else "error")
            if out:
                self.repair_console.append_block(out, "dim")
        if needs_reboot:
            self.repair_console.append_line(
                tr('برای کامل‌شدن تعمیر، ویندوز را ری‌استارت کنید.'), "warn")
        toast(self, tr('مراحل تعمیر اجرا شد.'), "ok")


_CATEGORY_ICON = {"gaming": "gamepad", "bandwidth": "trend_up", "advanced": "gear"}
_CATEGORY_COLOR = {
    "gaming": COLORS["magenta"],
    "bandwidth": COLORS["cyan"],
    "advanced": COLORS["purple"],
}
