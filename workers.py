#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""همه‌ی QThread workerهای پس‌زمینه (پینگ، تریس‌روت، DNS lookup، اعمال/قطع DNS و...)."""

from i18n import tr

from PyQt6.QtCore import (
    QThread, pyqtSignal
)

import dns_backend as backend

from signals import GLOBAL_SIGNALS



_running = set()


class Worker(QThread):
    def start(self, priority=QThread.Priority.InheritPriority):
        _running.add(self)
        self.finished.connect(self.release)
        super().start(priority)

    def release(self):
        _running.discard(self)


class PingWorker(Worker):
    """پینگ واقعی (ICMP) به یک IP/دامنه‌ی مشخص، روی ترد پس‌زمینه."""
    finished_ping = pyqtSignal(object)  # int (ms) یا None اگر بی‌پاسخ بود

    def __init__(self, host="1.1.1.1", parent=None):
        super().__init__(parent)
        self.host = host

    def run(self):
        ms = backend.ping_once(self.host, timeout_ms=1200)
        self.finished_ping.emit(ms)

class ScanWorker(Worker):
    """پینگ واقعی و موازی به مجموعه‌ای از هاست‌ها (بازی‌ها/DNSها)."""
    finished_scan = pyqtSignal(list)

    def __init__(self, hosts=None, parent=None):
        super().__init__(parent)
        # hosts: لیستی از (key, host)
        self.hosts = hosts or []

    def run(self):
        results = backend.ping_many(self.hosts, timeout_ms=1200)
        # همان ترتیب ورودی را حفظ می‌کند تا UI بتواند مستقیم map کند
        ordered = [results.get(key) for key, _ in self.hosts]
        self.finished_scan.emit(ordered)

class TraceRouteWorker(Worker):
    """اجرای واقعی tracert روی ترد پس‌زمینه (چون چند ثانیه طول می‌کشد)."""
    finished_trace = pyqtSignal(str)

    def __init__(self, host, parent=None):
        super().__init__(parent)
        self.host = host

    def run(self):
        text = backend.traceroute(self.host)
        self.finished_trace.emit(text)

class DNSLookupWorker(Worker):
    finished_lookup = pyqtSignal(list)

    def __init__(self, hostname, parent=None):
        super().__init__(parent)
        self.hostname = hostname

    def run(self):
        self.finished_lookup.emit(backend.dns_lookup(self.hostname))

class ReverseLookupWorker(Worker):
    finished_lookup = pyqtSignal(object)

    def __init__(self, ip, parent=None):
        super().__init__(parent)
        self.ip = ip

    def run(self):
        self.finished_lookup.emit(backend.reverse_dns_lookup(self.ip))

class FlushDNSWorker(Worker):
    finished_flush = pyqtSignal(bool, str)

    def run(self):
        ok, out = backend.flush_dns()
        self.finished_flush.emit(ok, out)

class PublicIPWorker(Worker):
    finished_ip = pyqtSignal(object)

    def run(self):
        self.finished_ip.emit(backend.get_public_ip())

class IPInfoWorker(Worker):
    finished_info = pyqtSignal(object)

    def __init__(self, target, parent=None):
        super().__init__(parent)
        self.target = target

    def run(self):
        self.finished_info.emit(backend.get_ip_info(self.target))

class CurrentDNSWorker(Worker):
    """آی‌پی‌های DNS فعلاً تنظیم‌شده روی آداپتور فعال را می‌خواند (ipconfig کند است)."""
    finished_dns = pyqtSignal(list)

    def run(self):
        self.finished_dns.emit(backend.get_current_dns_ips())

class SystemDNSStateWorker(Worker):
    """وضعیت واقعیِ DNS ست‌شده روی سیستم را می‌خواند (netsh کند/مسدودکننده است،
    پس روی ترد پس‌زمینه). خروجی: dict از backend.get_active_dns_info()."""
    finished_state = pyqtSignal(object)

    def __init__(self, adapter=None, parent=None):
        super().__init__(parent)
        self.adapter = adapter
        self.snapshot = None

    def run(self):
        try:
            info = backend.get_active_dns_info(self.adapter)
        except Exception as e:
            backend.log_and_report_error(e, context="SystemDNSStateWorker")
            info = {"connected": False, "mode": "none", "ips": [], "key": None, "item": None}
        self.finished_state.emit(info)

class DNSBenchmarkWorker(Worker):
    """سرعت resolve دامنه توسط DNS فعلی سیستم را می‌سنجد."""
    finished_bench = pyqtSignal(object, int, int)

    def __init__(self, hostname="google.com", parent=None):
        super().__init__(parent)
        self.hostname = hostname

    def run(self):
        avg, ok, total = backend.benchmark_dns_resolve(self.hostname)
        self.finished_bench.emit(avg, ok, total)

class DNSChangeWorker(Worker):
    """Keep a queued action bound to the adapter selected at click time."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.target_adapter = backend.get_active_adapter_override()

    def target_is_active(self):
        return bool(self.target_adapter and
                    self.target_adapter == backend.get_active_adapter_override() and
                    any(a["name"] == self.target_adapter for a in backend.list_active_adapters()))


class DNSApplyWorker(DNSChangeWorker):
    """اعمال واقعی یک DNS روی آداپتور فعال با netsh، بدون فریز شدن UI."""
    finished_apply = pyqtSignal(bool, str, dict)  # موفق؟, پیام خطا, دیکشنری dns

    def __init__(self, dns_item, parent=None):
        super().__init__(parent)
        self.dns_item = dns_item

    def run(self):
        GLOBAL_SIGNALS.connecting_started.emit(self.dns_item.get("name", "DNS"))
        try:
            if not self.target_is_active():
                self.finished_apply.emit(False, tr('کارت شبکه تغییر کرده یا فعال نیست. دوباره انتخاب کنید.'), self.dns_item)
                GLOBAL_SIGNALS.connecting_finished.emit(False, self.dns_item.get("name", "DNS"))
                return
            ok, err = backend.set_dns(self.dns_item.get("primary"), self.dns_item.get("secondary"), adapter=self.target_adapter)
        except Exception as exc:
            backend.log_and_report_error(exc, context="apply_dns")
            ok, err = False, tr('تغییر DNS کامل نشد. وضعیت کارت شبکه را بررسی کنید.')
        GLOBAL_SIGNALS.connecting_finished.emit(ok, self.dns_item.get("name", "DNS"))
        self.finished_apply.emit(ok, err, self.dns_item)

class DNSDisconnectWorker(DNSChangeWorker):
    """بازگرداندن DNS به حالت خودکار (DHCP)، روی ترد پس‌زمینه."""
    finished_disconnect = pyqtSignal(bool)

    def run(self):
        try:
            ok = self.target_is_active() and backend.reset_dns(adapter=self.target_adapter)
        except Exception as exc:
            backend.log_and_report_error(exc, context="reset_dns")
            ok = False
        self.finished_disconnect.emit(ok)

class ResolverAnalysisWorker(Worker):
    finished_analysis = pyqtSignal(object)
    progress = pyqtSignal(object)

    def __init__(self, keys, category, generation, preview):
        super().__init__()
        self.adapter = backend.get_active_adapter_override()
        self.generation = generation
        self.category = category
        self.keys = keys
        self.preview = preview

    def run(self):
        from resolver_lab import measure, rank, DOMAINS, PROBES
        try:
            target = backend.get_default_adapter()
            mode, ips = backend.get_dns_mode_and_ips(target)
            current = ips[0] if ips else None
            extra = {}
            if current and not any(backend.DNS_CATALOG[k]["primary"] == current for k in self.keys):
                extra["_current"] = dict(name=tr('DNS فعلی'), primary=current)
            rows = measure(self.keys, timeout=.9, progress=self.progress.emit,
                           extra=extra, domains=PROBES.get(self.category, DOMAINS),
                           should_stop=self.isInterruptionRequested)
            best, switch = rank(rows, current)
            if switch and not self.preview:
                switch = (mode != "none" and target == backend.get_default_adapter()
                          and (mode, ips) == backend.get_dns_mode_and_ips(target))
            self.finished_analysis.emit((rows, best, switch, target, current))
        except Exception as exc:
            backend.log_and_report_error(exc, context="smart_dns")
            self.finished_analysis.emit(([], None, False, None, None))
