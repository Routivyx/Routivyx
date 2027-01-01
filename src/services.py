#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""لایه‌ی سرویس: DNSService (وضعیت اتصال) و AutoEngine (موتور انتخاب خودکار DNS)."""

from i18n import tr

from PyQt6.QtCore import (
    QObject, QTimer, pyqtSignal
)

import dns_backend as backend

from theme import COLORS
from signals import GLOBAL_SIGNALS
from workers import ResolverAnalysisWorker, DNSApplyWorker, SystemDNSStateWorker
from dns_data import record_auto_switch



class DNSService:
    """لایه‌ی واقعی سرویس DNS؛ حالت را نگه می‌دارد و عملیات واقعی netsh را
    (از طریق DNSApplyWorker/DNSDisconnectWorker در سطح ویجت‌ها) هماهنگ می‌کند."""

    def __init__(self):
        # منبعِ حقیقتِ وضعیت اتصال «وضعیت واقعیِ سیستم» است، نه آخرین اتصالِ
        # ذخیره‌شده. اگر روی سیستم هیچ DNSِ دستی ست نباشد (DHCP/خودکار)، حتی اگر
        # قبلاً به چیزی وصل بوده‌ایم، وضعیت «قطع» است — نه نمایشِ گمراه‌کننده‌ی
        # آخرین DNS.
        self.connected_name = None
        self.initial_item = None
        self.state = "disconnected"
        try:
            info = backend.get_active_dns_info()
            if info.get("connected") and info.get("item"):
                self.initial_item = info["item"]
                self.connected_name = info["item"]["name"]
                self.state = "connected"
        except Exception:
            pass

    def connect(self, name):
        self.state = "connecting"
        self.connected_name = name

    def disconnect(self):
        self.connected_name = None
        self.state = "disconnected"
        backend.save_settings(last_connected=None)

    def set_connected(self, name):
        self.state = "connected"
        self.connected_name = name
        backend.save_settings(last_connected=name)

DNS_SERVICE = DNSService()


def _track_active(item):
    DNS_SERVICE.initial_item = item


GLOBAL_SIGNALS.dns_connected.connect(_track_active)
GLOBAL_SIGNALS.connection_state_changed.connect(_track_active)

AUTO_CATEGORIES = {
    "all":     {"label": tr('همه'), "icon": "sparkle", "keys": None},
    "gaming":  {"label": tr('گیمینگ'), "icon": "gamepad",
                "keys": ["xbox", "elecba", "shecba", "beguzar"]},
    "download": {"label": tr('دانلود'), "icon": "trend_up",
                 "keys": ["verisign", "ultradns2", "ntt", "cloudflare", "google"]},
    "browsing": {"label": tr('وب‌گردی'), "icon": "globe",
                 "keys": ["cloudflare", "google", "quad9", "yandex", "open"]},
    "dev":     {"label": tr('برنامه‌نویسی'), "icon": "layers",
                "keys": ["google", "cloudflare", "quad9", "controld"]},
}

class AutoEngine(QObject):
    """
    موتور واقعی «انتخاب خودکار DNS» — دقیقاً یک نمونه در کل برنامه (Singleton).
    هم کارت جمع‌وجور داشبورد و هم صفحه‌ی کامل «انتخاب خودکار DNS» فقط به این یک
    موتور مشترک وصل می‌شوند تا پینگ/سوییچ خودکار دوبار (تکراری و ناکارآمد) اجرا نشود.
    """
    ranking = pyqtSignal(object)
    progress = pyqtSignal(object)
    status_changed = pyqtSignal(str)
    result_changed = pyqtSignal(str, object, object)  # name, ping(int|None), improve_pct(int|None)
    switch_attempted = pyqtSignal(str)                # وقتی تلاش برای سوییچ شروع می‌شود
    switch_done = pyqtSignal(bool, str, str)          # ok, dns_name, message
    enabled_changed = pyqtSignal(bool)
    category_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        settings = backend.load_settings()
        self.enabled = settings.get("auto_mode", False)
        self.category = settings.get("auto_category", "all")
        if self.category not in AUTO_CATEGORIES:
            self.category = "all"
        self.candidate = None
        self.best_name = "—"
        self.best_ping = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.run_analysis)
        self._analysis_worker = None
        self._apply_worker = None
        self.generation = 0
        GLOBAL_SIGNALS.adapter_changed.connect(self._invalidate)
        self.rows = []
        self.last_status = tr('برای مقایسه بدون تغییر DNS، فقط سنجش را بزنید.')
        self.status_changed.connect(self._remember)

    def _remember(self, text):
        self.last_status = text

    def _invalidate(self, *_):
        self.generation += 1
        if self._analysis_worker:
            self._analysis_worker.requestInterruption()
        self.rows = []
        self.ranking.emit([])
        self.status_changed.emit(tr('انتخاب تغییر کرد. سنجش تازه لازم است.'))
        self.candidate = None
        self.best_name, self.best_ping = "—", None
        self.result_changed.emit("—", None, None)

    def _interval_ms(self):
        return int(backend.load_settings().get("auto_seconds", 60)) * 1000

    def set_enabled(self, enabled):
        if enabled == self.enabled:
            return
        if backend.save_settings(auto_mode=enabled) is None:
            self.status_changed.emit(tr('ذخیرهٔ تنظیمات ممکن نیست. فایل settings.json را بررسی کنید.'))
            if enabled:
                self.enabled_changed.emit(False)
                return
        self._invalidate()
        self.enabled = enabled
        self.enabled_changed.emit(enabled)
        if enabled:
            self._start()
        else:
            self.timer.stop()
            self.status_changed.emit(tr('انتخاب خودکار DNS غیرفعال است'))

    def set_category(self, category):
        if category not in AUTO_CATEGORIES or category == self.category:
            return
        self._invalidate()
        self.category = category
        backend.save_settings(auto_category=category)
        self.candidate = None
        self.category_changed.emit(category)
        if self.enabled:
            self.run_analysis()

    def _start(self):
        self.timer.start(self._interval_ms())
        QTimer.singleShot(300, self.run_analysis)

    def run_analysis(self, preview=False):
        if not self.enabled and not preview:
            return
        if any(w and w.isRunning() for w in (self._analysis_worker, self._apply_worker)):
            return
        requested = AUTO_CATEGORIES[self.category]["keys"] or backend.DNS_CATALOG
        keys = [k for k in requested if k in backend.DNS_CATALOG]
        if not keys:
            self.status_changed.emit(tr('در این دسته سروری پیدا نشد'))
            return
        self.status_changed.emit(tr('در حال سنجش مستقیم سرورها…'))
        worker = ResolverAnalysisWorker(keys, self.category, self.generation, preview)
        self._analysis_worker = worker
        worker.progress.connect(self._progress)
        worker.finished_analysis.connect(self._on_result)
        worker.start()

    def _progress(self, counts):
        if self.sender().generation == self.generation:
            self.progress.emit(counts)

    def _on_result(self, result):
        worker = self.sender()
        if (worker is not self._analysis_worker or worker.generation != self.generation
                or worker.adapter != backend.get_active_adapter_override()):
            return
        self.rows, best, switch, target, current = result
        self.ranking.emit(self.rows)
        self.best_name = best["name"] if best else "—"
        self.best_ping = best["ms"] if best else None
        self.result_changed.emit(self.best_name, self.best_ping, None)
        if not best:
            self.candidate = None
            self.status_changed.emit(tr('هیچ سروری سه پاسخ معتبر نداد. DNS تغییر نکرد.'))
            return
        name = best["name"]
        if worker.preview:
            self.status_changed.emit(tr('بهترین گزینهٔ دسته • {}   |   سنجش بدون تغییر DNS').format(name))
            return
        if not self.enabled or not switch or not target:
            self.candidate = None
            self.status_changed.emit(tr('DNS فعلی حفظ شد. برتری کافی یا مبنای معتبر برای تغییر نداریم.'))
            return
        identity = (target, current, best["key"])
        previous, self.candidate = self.candidate, identity
        if previous != identity:
            self.status_changed.emit(tr('{} • یک برد از دو سنجش لازم').format(name))
            return
        self.candidate = None
        self.switch_attempted.emit(name)
        self._apply_worker = DNSApplyWorker(dict(backend.DNS_CATALOG[best["key"]]))
        self._apply_worker.target_adapter = target
        self._apply_worker.finished_apply.connect(self._on_switched)
        self._apply_worker.start()

    def _on_switched(self, ok, err, dns):
        self.status_changed.emit(tr('اتصال به {} انجام شد').format(dns['name']) if ok else (err or tr('تغییر DNS ناموفق بود')))
        if ok:
            DNS_SERVICE.set_connected(dns["name"])
            GLOBAL_SIGNALS.dns_connected.emit(dns)
            reason = tr('دو برد متوالی در سنجش DNS')
            record_auto_switch(dns["name"], reason, COLORS["primary_lime"])
            self.switch_done.emit(True, dns["name"], tr('به‌صورت خودکار به {} وصل شد').format(dns['name']))
        else:
            self.switch_done.emit(False, dns.get("name", ""), tr('سوییچ خودکار ناموفق بود؛ دسترسی ادمین را بررسی کنید'))

AUTO_ENGINE = AutoEngine()


class ConnectionMonitor(QObject):
    """
    پایشگرِ دوره‌ایِ وضعیت واقعیِ DNS سیستم. هر ۲۰ ثانیه (و یک‌بار در استارتاپ)
    وضعیت واقعیِ آداپتور را می‌خواند و اگر DNS فعال عوض/حذف شده باشد (چه توسط
    خودِ برنامه، چه از بیرون، چه با قطع اینترنت/تعویض کارت‌شبکه)، وضعیتِ سراسری
    را به‌روز می‌کند و سیگنال connection_state_changed را می‌فرستد تا کل UI
    (کارت اتصال، منتخب‌ها) هماهنگ شود.

    این تنها منبعِ حقیقتِ «آیا الان به DNSی وصلیم و کدام» در برنامه است.
    """

    def __init__(self):
        super().__init__()
        self._worker = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)

    def start(self, interval_ms=20000):
        self.timer.start(interval_ms)
        QTimer.singleShot(600, self.check)

    def check(self):
        # اگر بررسیِ قبلی هنوز تمام نشده، دوباره اجرا نکن (از انباشتِ ترد جلوگیری)
        if (self._worker is not None and self._worker.isRunning()
                and self._worker.adapter == backend.get_active_adapter_override()):
            return
        self._worker = SystemDNSStateWorker(backend.get_active_adapter_override())
        self._worker.snapshot = (DNS_SERVICE.state, DNS_SERVICE.initial_item)
        self._worker.finished_state.connect(self._on_state)
        self._worker.start()

    def _on_state(self, info):
        # وسطِ یک اتصال/قطعِ دستیِ در حال انجام، دخالت نکن تا وضعیت نپَرَد.
        worker = self.sender()
        if worker and (worker is not self._worker or worker.adapter != backend.get_active_adapter_override()
                       or worker.snapshot != (DNS_SERVICE.state, DNS_SERVICE.initial_item)):
            return
        if DNS_SERVICE.state == "connecting":
            return

        connected = bool(info.get("connected"))
        item = info.get("item")
        prev_state = DNS_SERVICE.state
        prev_name = DNS_SERVICE.connected_name

        changed = DNS_SERVICE.initial_item != item
        DNS_SERVICE.initial_item = item
        if connected and item:
            DNS_SERVICE.state = "connected"
            DNS_SERVICE.connected_name = item["name"]
            if prev_name != item["name"] and item.get("key") in backend.DNS_CATALOG:
                backend.save_settings(last_connected=item["name"])
            if changed or prev_state != "connected" or prev_name != item["name"]:
                GLOBAL_SIGNALS.connection_state_changed.emit(dict(item))
        else:
            DNS_SERVICE.state = "disconnected"
            DNS_SERVICE.connected_name = None
            if prev_state != "disconnected":
                backend.save_settings(last_connected=None)
                GLOBAL_SIGNALS.connection_state_changed.emit(None)

CONNECTION_MONITOR = ConnectionMonitor()
