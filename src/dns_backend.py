# -*- coding: utf-8 -*-
"""
dns_backend.py
================
هسته‌ی واقعی و کاملاً بازسازی‌شده‌ی «دی‌ان‌اس چنجر» — جدا از رابط کاربری.

این ماژول جایگزینِ منطق‌های ساختگی (mock) داخل main-newui.py می‌شود و تمام
عملیات واقعی زیر را روی ویندوز انجام می‌دهد:

    - تشخیص آداپتور شبکه‌ی فعال (وای‌فای / اترنت)
    - تغییر واقعی DNS با netsh (به‌صورت غیرمسدودکننده روی ترد پس‌زمینه)
    - بازگرداندن DNS به حالت خودکار (DHCP)
    - تشخیص DNS فعلاً فعال روی سیستم
    - پینگ واقعی (ICMP) به هر IP/دامنه با استخراج سریع‌ترین روش ممکن
    - ذخیره/بارگذاری تنظیمات کاربر (JSON) به‌صورت اتمیک و ایمن
    - افزودن/حذف برنامه از Startup ویندوز (رجیستری)
    - بررسی اجرای با دسترسی ادمین + درخواست ارتقا (UAC)
    - جلوگیری از اجرای چندنمونه‌ای برنامه (Single Instance)
    - ثبت خطا در فایل لاگ محلی
    - کمک‌تابع نوتیفیکیشن ویندوزی

طراحی به‌گونه‌ای است که تمام عملیات کند/مسدودکننده (netsh، ping، درخواست‌های
شبکه) در تردهای جداگانه اجرا می‌شوند تا رابط کاربری PyQt هرگز فریز نشود؛
هر تابعی که ممکن است طول بکشد به‌صورت واضح مستندسازی شده که باید از یک
QThread/Thread فراخوانی شود.
"""

from i18n import tr

import os
import re
import sys
import json
import time
import socket
import ctypes
import ipaddress
import logging
import platform
import shlex
import sqlite3
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

IS_WINDOWS = platform.system() == "Windows"

APP_NAME = "Routivyx"
APP_DIR_NAME = "Routivyx"


# ---------------------------------------------------------------------------
# مسیرها
# ---------------------------------------------------------------------------

def resource_path(relative_path):
    """مسیر صحیح فایل چه در حالت توسعه و چه در حالت بسته‌بندی‌شده با PyInstaller."""
    try:
        base_path = getattr(sys, "_MEIPASS")  # noqa
    except Exception:
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def app_data_dir():
    """پوشه‌ی داده‌ی برنامه در AppData برای این نسخه."""
    if IS_WINDOWS:
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        base = os.path.expanduser("~")
    path = os.path.join(base, APP_DIR_NAME)
    try:
        os.makedirs(path, exist_ok=True)
    except Exception:
        path = os.path.abspath(".")
    return path


SETTINGS_PATH = os.path.join(app_data_dir(), "settings.json")
CUSTOM_DNS_PATH = os.path.join(app_data_dir(), "custom_dns.json")
LOG_PATH = os.path.join(app_data_dir(), "error.log")
STATS_DB_PATH = os.path.join(app_data_dir(), "connection_stats.db")

logging.basicConfig(
    filename=LOG_PATH,
    level=logging.ERROR,
    format="%(asctime)s | %(levelname)s | %(message)s",
)


def log_and_report_error(exc, context=""):
    """خطا را در فایل لاگ محلی (error.log) ثبت می‌کند (بدون کرش کردن برنامه)."""
    try:
        prefix = f"[{context}] " if context else ""
        logging.error("%sException: %s", prefix, repr(exc))
    except Exception:
        pass


def install_global_exception_logging():
    """هر استثنای مدیریت‌نشده در کل برنامه (نه فقط خطاهایی که خودمان try/except
    کرده‌ایم) را در error.log ثبت می‌کند تا برنامه به‌جای کرش خاموش/بی‌اثر،
    ردی قابل‌بررسی از هر خطای پیش‌بینی‌نشده به‌جا بگذارد. باید یک‌بار و در
    همان ابتدای main() صدا زده شود.
    """
    def _hook(exc_type, exc_value, exc_tb):
        try:
            log_and_report_error(exc_value, context="uncaught")
        except Exception:
            pass
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = _hook


# ---------------------------------------------------------------------------
# subprocess بدون پنجره‌ی سیاه کنسول روی ویندوز
# ---------------------------------------------------------------------------
def _startupinfo():
    if not IS_WINDOWS:
        return None
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    return si


def run_cmd(command, timeout=6):
    """اجرای ایمن دستور بدون شل (shell=False) و بازگرداندن (کد بازگشتی، خروجی ادغام‌شده)."""
    try:
        args = list(command) if isinstance(command, (list, tuple)) else shlex.split(command, posix=not IS_WINDOWS)
        result = subprocess.run(
            args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            shell=False, text=True, errors="replace", timeout=timeout, startupinfo=_startupinfo(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        out = (result.stdout or "") + (result.stderr or "")
        return result.returncode, out
    except Exception as e:
        log_and_report_error(e)
        return -1, ""


PING_HISTORY_PATH = os.path.join(app_data_dir(), "ping_history.json")


def save_ping_history(key, samples):
    """تاریخچه‌ی واقعی پینگ (برای چارت‌ها) را ذخیره می‌کند تا در اجرای بعدی برنامه از دست نرود."""
    if not load_settings().get("record_stats",True):
        return
    try:
        data = {}
        if os.path.exists(PING_HISTORY_PATH):
            try:
                with open(PING_HISTORY_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f) or {}
            except Exception:
                data = {}
        data[key] = samples[-30:]
        tmp_path = PING_HISTORY_PATH + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp_path, PING_HISTORY_PATH)
    except Exception as e:
        log_and_report_error(e)


def load_ping_history(key):
    try:
        if os.path.exists(PING_HISTORY_PATH):
            with open(PING_HISTORY_PATH, "r", encoding="utf-8") as f:
                data = json.load(f) or {}
            samples = data.get(key)
            if isinstance(samples, list) and all(isinstance(v, (int, float)) and 0 <= v <= 2 for v in samples):
                return samples[-30:]
    except Exception as e:
        log_and_report_error(e)
    return None


# ---------------------------------------------------------------------------
# آمار اتصال (تب «آمار اتصال») — تاریخچه‌ی زمان‌دارِ واقعیِ پینگ‌ها در یک
# پایگاه‌داده‌ی SQLite سبک، تا هم بین اجراهای برنامه از دست نرود و هم بشود
# یک هفته‌ی اخیر را با جزئیات (نمودار بزرگ) نمایش داد. داده‌های قدیمی‌تر از
# ۷ روز خودکار پاک‌سازی می‌شوند (purge_old_ping_samples) تا فایل بی‌نهایت
# بزرگ نشود.
# ---------------------------------------------------------------------------
_stats_db_lock = threading.Lock()


def _stats_db_connect():
    conn = sqlite3.connect(STATS_DB_PATH, timeout=5)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS ping_samples (
            ts REAL NOT NULL,
            dns_key TEXT,
            dns_name TEXT NOT NULL,
            ms REAL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_ping_samples_ts ON ping_samples (ts)")
    return conn


def record_ping_sample(dns_key, dns_name, ms):
    """یک نمونه‌ی واقعی پینگ را با زمان دقیق ثبت می‌کند (ms=None یعنی بی‌پاسخ).
    باید فقط از یک ترد پس‌زمینه (نه ترد UI) صدا زده شود تا هرگز رابط کاربری را قفل نکند."""
    if not dns_name or not load_settings().get("record_stats",True):
        return
    try:
        with _stats_db_lock:
            conn = _stats_db_connect()
            with conn:
                conn.execute(
                    "INSERT INTO ping_samples (ts, dns_key, dns_name, ms) VALUES (?, ?, ?, ?)",
                    (time.time(), dns_key, dns_name, float(ms) if ms is not None else None),
                )
            conn.close()
    except Exception as e:
        log_and_report_error(e, context="record_ping_sample")


def purge_old_ping_samples(days=7):
    """نمونه‌های قدیمی‌تر از N روز را برای همیشه حذف می‌کند — باید در استارتاپ برنامه صدا زده شود."""
    try:
        cutoff = time.time() - days * 86400
        with _stats_db_lock:
            conn = _stats_db_connect()
            with conn:
                removed = conn.execute("DELETE FROM ping_samples WHERE ts < ?", (cutoff,)).rowcount
            # VACUUM باید خارج از تراکنش اجرا شود؛ SQLite داخل یک تراکنش باز
            # اجازه‌ی VACUUM نمی‌دهد و این خطا را می‌داد (که باعث می‌شد کل
            # تراکنشِ DELETE هم rollback شود و عملاً هیچ داده‌ای پاک نشود).
            if removed:
                conn.execute("VACUUM")
            conn.close()
    except Exception as e:
        log_and_report_error(e, context="purge_old_ping_samples")


def clear_all_ping_samples():
    """پاکسازی کامل و دستی تاریخچه‌ی آماری (دکمه‌ی «پاکسازی تاریخچه» در تب آمار)."""
    try:
        with _stats_db_lock:
            conn = _stats_db_connect()
            with conn:
                conn.execute("DELETE FROM ping_samples")
            conn.execute("VACUUM")
            conn.close()
    except Exception as e:
        log_and_report_error(e, context="clear_all_ping_samples")


def get_ping_samples(days=7, dns_key=None):
    """لیستی از (ts, dns_key, dns_name, ms) برای N روز اخیر (اختیاری: فقط یک DNS خاص)."""
    try:
        cutoff = time.time() - days * 86400
        with _stats_db_lock:
            conn = _stats_db_connect()
            if dns_key:
                rows = conn.execute(
                    "SELECT ts, dns_key, dns_name, ms FROM ping_samples WHERE ts >= ? AND dns_key = ? ORDER BY ts",
                    (cutoff, dns_key)).fetchall()
            else:
                rows = conn.execute(
                    "SELECT ts, dns_key, dns_name, ms FROM ping_samples WHERE ts >= ? ORDER BY ts",
                    (cutoff,)).fetchall()
            conn.close()
        return rows
    except Exception as e:
        log_and_report_error(e, context="get_ping_samples")
        return []


def get_stats_summary(days=7):
    """آمار خلاصه به ازای هر DNS: {name: {"avg","min","max","count","key"}} برای N روز اخیر."""
    rows = get_ping_samples(days)
    agg = {}
    for ts, dns_key, dns_name, ms in rows:
        if ms is None:
            continue
        d = agg.setdefault(dns_name, {"sum": 0.0, "count": 0, "min": ms, "max": ms, "key": dns_key})
        d["sum"] += ms
        d["count"] += 1
        d["min"] = min(d["min"], ms)
        d["max"] = max(d["max"], ms)
    out = {}
    for name, d in agg.items():
        out[name] = {
            "avg": round(d["sum"] / d["count"], 1) if d["count"] else 0,
            "min": round(d["min"], 1), "max": round(d["max"], 1),
            "count": d["count"], "key": d["key"],
        }
    return out


_io_adapter_cache = (None, 0.0)


def get_adapter_io_counters(adapter=None):
    """(bytes_sent, bytes_recv) واقعی آداپتور فعال را برمی‌گرداند (برای محاسبه‌ی حجم ترافیک)."""
    try:
        import psutil
        adapter = adapter or get_active_adapter_override()
        if not adapter:
            now = time.monotonic()
            global _io_adapter_cache
            cached, stamp = _io_adapter_cache
            if not cached or now - stamp > 30:
                cached = get_default_adapter()
                _io_adapter_cache = cached, now
            adapter = cached
        counters = psutil.net_io_counters(pernic=True)
        if adapter and adapter in counters:
            c = counters[adapter]
            return c.bytes_sent, c.bytes_recv
        total = psutil.net_io_counters()
        return total.bytes_sent, total.bytes_recv
    except Exception as e:
        log_and_report_error(e)
        return 0, 0


# ---------------------------------------------------------------------------
# دسترسی ادمین (لازم برای netsh) + تک‌نمونه بودن برنامه
# ---------------------------------------------------------------------------
def is_admin():
    if not IS_WINDOWS:
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def gui_executable():
    if getattr(sys, "frozen", False) or not IS_WINDOWS:
        return sys.executable
    return os.path.join(os.path.dirname(sys.executable), "pythonw.exe")


def relaunch_as_admin():
    """برنامه را با دسترسی ادمین دوباره اجرا می‌کند (درخواست UAC)."""
    if not IS_WINDOWS:
        return False
    try:
        params = " ".join(f'"{a}"' for a in (sys.argv[1:] if getattr(sys,"frozen",False) else sys.argv))
        result = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", gui_executable(), params, None, 1
        )
        return result > 32
    except Exception as e:
        log_and_report_error(e)
        return False


def ensure_admin():
    """
    اگر برنامه با دسترسی ادمین اجرا نشده، تلاش می‌کند دوباره با UAC اجرا شود
    و نمونه‌ی فعلی (بدون دسترسی) را می‌بندد. باید همان ابتدای main() صدا زده شود.
    خروجی True یعنی «ادامه بده»، False یعنی «همین الان خارج شو».
    """
    if not IS_WINDOWS:
        return True
    if is_admin():
        return True
    if relaunch_as_admin():
        return False
    # اگر ارتقا ممکن نشد، بدون دسترسی ادمین ادامه می‌دهیم (فقط تغییر DNS کار نخواهد کرد)
    return True


_SINGLE_INSTANCE_MUTEX = None


def is_program_running(mutex_name="Global\\Routivyx_SingleInstance"):
    """با ساخت یک Mutex ویندوزی، از اجرای دوباره‌ی برنامه جلوگیری می‌کند."""
    global _SINGLE_INSTANCE_MUTEX
    if not IS_WINDOWS:
        return False
    try:
        kernel32 = ctypes.windll.kernel32
        _SINGLE_INSTANCE_MUTEX = kernel32.CreateMutexW(None, False, mutex_name)
        last_error = ctypes.GetLastError()
        ERROR_ALREADY_EXISTS = 183
        return last_error == ERROR_ALREADY_EXISTS
    except Exception as e:
        log_and_report_error(e)
        return False


# ---------------------------------------------------------------------------
# کاتالوگ DNS — منبع واحد و واقعی برای کل برنامه
# هر آیتم دقیقاً همان کلیدهایی را دارد که کارت‌های DNS در UI جدید انتظار دارند:
# name, primary, secondary, category, color, icon, protocol, location, loc_code
# ---------------------------------------------------------------------------
DNS_CATALOG = {
    "elecba":     {"name": tr('الکترو'),         "primary": "78.157.42.100",  "secondary": "78.157.42.101",
                   "category": tr('گیمینگ'),  "icon": "bolt", "color": "#56CCF2",
                   "protocol": "Plain / UDP", "location": tr('تهران، ایران'), "loc_code": "IR"},
    "shecba":     {"name": tr('شکن'),            "primary": "178.22.122.100", "secondary": "185.51.200.2",
                   "category": tr('دورزدن'),  "icon": "shield", "color": "#6FCF97",
                   "protocol": "Plain / UDP", "location": tr('تهران، ایران'), "loc_code": "IR"},
    "beguzar":    {"name": tr('بگذر'),           "primary": "185.55.226.26",  "secondary": "185.55.225.25",
                   "category": tr('دورزدن'),  "icon": "shield", "color": "#BB6BD9",
                   "protocol": "Plain / UDP", "location": tr('تهران، ایران'), "loc_code": "IR"},
    "quad9":      {"name": "Quad9",          "primary": "9.9.9.9",        "secondary": "149.112.112.112",
                   "category": tr('امنیت'),   "icon": "lock", "color": "#EB5757",
                   "protocol": "Plain / UDP", "location": "Global (Anycast)", "loc_code": None},
    "verisign":   {"name": "Verisign",       "primary": "64.6.64.6",      "secondary": "64.6.65.6",
                   "category": tr('دانلود'),  "icon": "trend_up", "color": "#2D9CDB",
                   "protocol": "Plain / UDP", "location": "Global (Anycast)", "loc_code": None},
    "ultradns2":  {"name": "UltraDNS (Neustar)", "primary": "156.154.70.2",   "secondary": "156.154.71.2",
                   "category": tr('دانلود'),  "icon": "trend_up", "color": "#2F80ED",
                   "protocol": "Plain / UDP", "location": "Global (Anycast)", "loc_code": None},
    "ntt":        {"name": "NTT",            "primary": "129.250.35.250", "secondary": "129.250.35.251",
                   "category": tr('دانلود'),  "icon": "trend_up", "color": "#219653",
                   "protocol": "Plain / UDP", "location": "Global (Anycast)", "loc_code": None},
    "adguard":    {"name": "AdGuard DNS",    "primary": "94.140.14.14",   "secondary": "94.140.15.15",
                   "category": tr('امنیت'),   "icon": "shield", "color": "#68BC71",
                   "protocol": "Plain / UDP", "location": "Global (Anycast)", "loc_code": None},
    "cleanbrowsing": {"name": "CleanBrowsing", "primary": "185.228.168.9", "secondary": "185.228.169.9",
                   "category": tr('امنیت'),   "icon": "lock", "color": "#F2994A",
                   "protocol": "Plain / UDP", "location": "Global (Anycast)", "loc_code": None},
    "comodo":     {"name": "Comodo Secure DNS", "primary": "8.26.56.26",  "secondary": "8.20.247.20",
                   "category": tr('امنیت'),   "icon": "shield", "color": "#EB5757",
                   "protocol": "Plain / UDP", "location": "Global (Anycast)", "loc_code": None},
    "open":       {"name": "OpenDNS",        "primary": "208.67.222.222", "secondary": "208.67.220.220",
                   "category": tr('وب'),      "icon": "globe", "color": "#F2C94C",
                   "protocol": "Plain / UDP", "location": "San Francisco, US", "loc_code": "US"},
    "xbox":       {"name": tr('DNS ایکس‌باکس'),  "primary": "37.220.84.124",  "secondary": "37.220.84.124",
                   "category": tr('کنسول'),   "icon": "gamepad", "color": "#27AE60",
                   "protocol": "Plain / UDP", "location": tr('تهران، ایران'), "loc_code": "IR"},
    "hamrahaval": {"name": tr('همراه اول'),      "primary": "208.67.220.200", "secondary": "208.67.222.222",
                   "category": tr('موبایل'),  "icon": "signal", "color": "#F2994A",
                   "protocol": "Plain / UDP", "location": tr('تهران، ایران'), "loc_code": "IR"},
    "irancell":   {"name": tr('ایرانسل'),        "primary": "74.82.42.42",    "secondary": "74.82.42.42",
                   "category": tr('موبایل'),  "icon": "signal", "color": "#EB5757",
                   "protocol": "Plain / UDP", "location": tr('تهران، ایران'), "loc_code": "IR"},
    "rightel":    {"name": tr('رایتل'),          "primary": "91.239.100.100", "secondary": "89.223.43.71",
                   "category": tr('موبایل'),  "icon": "signal", "color": "#9B51E0",
                   "protocol": "Plain / UDP", "location": tr('تهران، ایران'), "loc_code": "IR"},
    "cloudflare": {"name": tr('کلادفلر'),        "primary": "1.1.1.1",        "secondary": "1.0.0.1",
                   "category": tr('وب'),      "icon": "cloud", "color": "#F2994A",
                   "protocol": "Plain / UDP", "location": "Global (Anycast)", "loc_code": None},
    "google":     {"name": tr('گوگل'),           "primary": "8.8.8.8",        "secondary": "8.8.4.4",
                   "category": tr('وب'),      "icon": "globe", "color": "#4285F4",
                   "protocol": "Plain / UDP", "location": "Mountain View, US", "loc_code": "US"},
    "controld":   {"name": "ControlD",       "primary": "76.76.2.0",      "secondary": "76.76.10.0",
                   "category": tr('دورزدن'),  "icon": "shield", "color": "#00C2A8",
                   "protocol": "Plain / UDP", "location": "Global (Anycast)", "loc_code": None},
    "yandex":     {"name": tr('یاندکس'),         "primary": "77.88.8.8",      "secondary": "77.88.8.1",
                   "category": tr('وب'),      "icon": "globe", "color": "#FF4433",
                   "protocol": "Plain / UDP", "location": "Moscow, RU", "loc_code": None},
}

DEFAULT_FAVORITES = ["shecba", "controld", "xbox", "elecba", "cloudflare", "google", "quad9", "open"]
_NAME_TO_KEY = {v["name"]: k for k, v in DNS_CATALOG.items()}


def key_for_name(name):
    return _NAME_TO_KEY.get(name)


def catalog_as_list(keys=None):
    """کاتالوگ را در قالب لیستی از دیکشنری‌ها می‌دهد (دقیقاً شکل DNS_DATA در UI)."""
    if keys is None:
        keys = DNS_CATALOG.keys()
    out = []
    for k in keys:
        info = DNS_CATALOG.get(k)
        if info:
            item = dict(info)
            item["key"] = k
            out.append(item)
    return out


# ---------------------------------------------------------------------------
# تنظیمات کاربر (ذخیره‌ی اتمیک برای جلوگیری از خرابی فایل)
# ---------------------------------------------------------------------------
DEFAULT_SETTINGS = {
    "auto_launch": False,
    "system_tray": True,
    "notifications": True,
    "auto_mode": False,
    "auto_category": "all",
    "always_run_as_admin": False,
    "theme": "dark",
    "language": "fa",
    # ضریب بزرگ‌نمایی کل رابط؛ هنگام راه‌اندازی در main.py خوانده می‌شود.
    "ui_scale": 1.0,
    "favorites": list(DEFAULT_FAVORITES),
    "shortcut_1": "shecba",
    "shortcut_2": "elecba",
    "shortcut_3": "controld",
    "last_connected": None,
}

_settings_lock = threading.Lock()


def load_settings():
    with _settings_lock:
        try:
            if os.path.exists(SETTINGS_PATH):
                with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    raise ValueError("Settings must be an object")
                merged: dict = dict(DEFAULT_SETTINGS)
                merged.update(data)
                for key, default in DEFAULT_SETTINGS.items():
                    if default is not None and not isinstance(merged[key], type(default)):
                        merged[key] = default
                for key in ("record_stats", "hotkeys", "quality_warning", "lookup_public"):
                    if not isinstance(merged.get(key), bool):
                        merged.pop(key, None)
                merged["favorites"] = list(dict.fromkeys(
                    k for k in merged["favorites"] if isinstance(k, str) and k in DNS_CATALOG
                ))
                if merged.get("auto_seconds") not in (30, 60, 300):
                    merged["auto_seconds"] = 60
                if merged.get("retention_days") not in (7, 14, 30):
                    merged["retention_days"] = 7
                return merged
        except Exception as e:
            log_and_report_error(e)
        return dict(DEFAULT_SETTINGS)


def save_settings(**kwargs):
    with _settings_lock:
        try:
            current = dict(DEFAULT_SETTINGS)
            if os.path.exists(SETTINGS_PATH):
                try:
                    with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                        saved = json.load(f)
                        if not isinstance(saved, dict):
                            raise ValueError("Settings must be an object")
                        current.update(saved)
                except (ValueError, TypeError, OSError) as exc:
                    log_and_report_error(exc, context="settings_read")
                    return None
            for k, v in kwargs.items():
                current[k] = v
            tmp_path = SETTINGS_PATH + ".tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(current, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, SETTINGS_PATH)
            return current
        except Exception as e:
            log_and_report_error(e)
            return None


def reset_settings():
    try:
        if os.path.exists(SETTINGS_PATH):
            os.remove(SETTINGS_PATH)

    except Exception as e:
        log_and_report_error(e)
    return dict(DEFAULT_SETTINGS)


def load_custom_dns(*, strict=False):
    try:
        with open(CUSTOM_DNS_PATH, encoding="utf-8") as f:
            entries = json.load(f)
        if not isinstance(entries, list):
            raise ValueError("Invalid DNS list")
        for item in entries:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                raise ValueError("Invalid DNS entry")
            for key, default in (("category", tr('سفارشی')), ("icon", "server"), ("color", "#9A6BFF"),
                                 ("protocol", "Plain / UDP"), ("location", tr('تعریف‌شده توسط کاربر'))):
                if not isinstance(item.get(key), str):
                    item[key] = default
            # Localize built-in metadata from older saves without translating user names.
            if item["category"] in ("سفارشی", "Custom"):
                item["category"] = tr("سفارشی")
            if item["location"] in ("تعریف‌شده توسط کاربر", "User defined"):
                item["location"] = tr("تعریف‌شده توسط کاربر")
            for field in ("primary", "secondary"):
                value = item.get(field)
                if field == "secondary" and not value:
                    continue
                if not isinstance(value, str):
                    raise ValueError("Invalid DNS address")
                ipaddress.IPv4Address(value)
        return entries
    except FileNotFoundError:
        return []
    except (ValueError, OSError) as exc:
        log_and_report_error(exc, context="custom_dns")
        if strict:
            raise
        return []


def save_custom_dns(entries):
    try:
        tmp_path = CUSTOM_DNS_PATH + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(entries, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, CUSTOM_DNS_PATH)
        return True
    except Exception as e:
        log_and_report_error(e)
        return False


def remove_custom_dns(name, primary):
    try:
        entries = load_custom_dns(strict=True)
    except (ValueError, OSError):
        return None
    entries = [e for e in entries if not (e.get("name") == name and e.get("primary") == primary)]
    return entries if save_custom_dns(entries) else None


def add_custom_dns(name, primary, secondary, protocol="Plain / UDP"):
    try:
        entries = load_custom_dns(strict=True)
    except (ValueError, OSError):
        return None
    entries = [e for e in entries if (e.get("name"),e.get("primary")) != (name,primary)]
    entries.insert(0, {
        "name": name, "primary": primary, "secondary": secondary or primary,
        "category": tr('سفارشی'), "icon": "server", "color": "#9A6BFF",
        "protocol": protocol, "location": tr('تعریف‌شده توسط کاربر'), "loc_code": None,
    })
    return entries if save_custom_dns(entries) else None


# ---------------------------------------------------------------------------
# شروع خودکار با ویندوز (رجیستری)
# ---------------------------------------------------------------------------
def add_to_startup():
    if not IS_WINDOWS:
        return False
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0, winreg.KEY_SET_VALUE,
        )
        exe = f'"{gui_executable()}"'
        if not getattr(sys, "frozen", False):
            exe += f' "{os.path.abspath(sys.argv[0])}"'
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, exe)
        winreg.CloseKey(key)
        return True
    except Exception as e:
        log_and_report_error(e)
        return False


def remove_from_startup():
    if not IS_WINDOWS:
        return False
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0, winreg.KEY_SET_VALUE,
        )
        try:
            winreg.DeleteValue(key, APP_NAME)
        except FileNotFoundError:
            pass
        winreg.CloseKey(key)
        return True
    except Exception as e:
        log_and_report_error(e)
        return False


# ---------------------------------------------------------------------------
# تشخیص آداپتور شبکه‌ی فعال
# ---------------------------------------------------------------------------
def get_system_proxy():
    """
    وضعیت پروکسی سیستمی ویندوز را از رجیستری می‌خواند.
    خروجی: dict {"enabled": bool, "server": "ip:port" یا None, "host": str, "port": str}
    اگر پروکسی فعال نباشد، enabled=False برمی‌گردد. هیچ‌وقت کرش نمی‌کند.
    """
    result = {"enabled": False, "server": None, "host": None, "port": None}
    if not IS_WINDOWS:
        return result
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
            0, winreg.KEY_READ,
        )
        try:
            enable, _ = winreg.QueryValueEx(key, "ProxyEnable")
        except FileNotFoundError:
            enable = 0
        server = ""
        try:
            server, _ = winreg.QueryValueEx(key, "ProxyServer")
        except FileNotFoundError:
            server = ""
        winreg.CloseKey(key)
        if enable and server:
            # server ممکن است به‌شکل "ip:port" یا "http=ip:port;https=ip:port" باشد
            raw = str(server).strip()
            if "=" in raw:
                parts = dict(
                    p.split("=", 1) for p in raw.split(";") if "=" in p
                )
                raw = parts.get("http") or parts.get("https") or next(iter(parts.values()), raw)
            host, _, port = raw.partition(":")
            result.update({"enabled": True, "server": raw, "host": host or raw, "port": port or ""})
    except Exception as e:
        log_and_report_error(e)
    return result


def get_wifi_ssid():
    if not IS_WINDOWS:
        return None
    code, out = run_cmd(["netsh", "wlan", "show", "interfaces"])
    if code != 0:
        return None
    m = re.search(r"^\s*SSID\s*:\s*(.+)$", out, re.MULTILINE)
    return m.group(1).strip() if m else None


def get_active_adapters():
    """نام تمام آداپتورهای شبکه‌ی فعال (up) به‌جز loopback."""
    try:
        import psutil
        stats = psutil.net_if_stats()
        return [name for name, s in stats.items() if s.isup and "loopback" not in name.lower()]
    except Exception as e:
        log_and_report_error(e)
        return []


_ADAPTER_OVERRIDE = {"name": None}  # اگر کاربر از UI یک آداپتور را دستی انتخاب کند


def set_active_adapter_override(name):
    """کاربر یک آداپتور شبکه‌ی خاص را از UI انتخاب کرده؛ همه‌ی عملیات بعدی روی همان اجرا شود."""
    _ADAPTER_OVERRIDE["name"] = name or None


def get_active_adapter_override():
    return _ADAPTER_OVERRIDE["name"]


def list_active_adapters():
    """فقط آداپتورهای شبکه‌ی واقعاً فعال (up) و دارای IPv4 را برمی‌گرداند."""
    result = []
    try:
        import psutil
        addrs = psutil.net_if_addrs()
        stats = psutil.net_if_stats()
        for name, address_list in addrs.items():
            if "loopback" in name.lower():
                continue
            st = stats.get(name)
            if not st or not st.isup:
                continue
            has_ipv4 = any(a.family == socket.AF_INET and a.address != "127.0.0.1" for a in address_list)
            if has_ipv4:
                is_wifi = "wi-fi" in name.lower() or "wlan" in name.lower() or "wireless" in name.lower()
                result.append({"name": name, "is_wifi": is_wifi})
    except Exception as e:
        log_and_report_error(e)
    return result


def _get_gateway_adapter_name():
    """
    نام آداپتوری که واقعاً Default Gateway فعال دارد را برمی‌گرداند — یعنی
    همان آداپتوری که ویندوز واقعاً ترافیک اینترنت را از آن مسیر می‌دهد.
    این روش بسیار قابل‌اعتمادتر از حدس‌زدن (اولویت وای‌فای/اولین آداپتور) است.
    """
    if not IS_WINDOWS:
        return None
    code, out = run_cmd(["ipconfig", "/all"], timeout=5)
    if code != 0 or not out:
        return None
    text = out.replace("\r\n", "\n")
    blocks = re.split(r"\n(?=\S.*:\n)", text)
    for block in blocks:
        lines = block.strip().split("\n")
        if not lines:
            continue
        header = lines[0].strip().rstrip(":")
        if "adapter" not in header.lower():
            continue
        gw_match = re.search(r"Default Gateway[ .]*:[ \t]*(?:\n[ \t]+)?([a-fA-F0-9:.%]+)", block)
        if gw_match and gw_match.group(1).strip():
            name_match = re.search(r"adapter\s+(.+)$", header, re.IGNORECASE)
            if name_match:
                return name_match.group(1).strip()
    return None


def get_default_adapter():
    """آداپتور پیش‌فرض برای اعمال DNS: اگر کاربر دستی انتخاب کرده همان، وگرنه
    آداپتوری که واقعاً Default Gateway فعال دارد (یعنی واقعاً در حال استفاده
    است)، وگرنه به‌عنوان آخرین راه‌حل: وای‌فای در اولویت، سپس اولین آداپتور فعال."""
    if _ADAPTER_OVERRIDE["name"]:
        return _ADAPTER_OVERRIDE["name"]
    try:
        import psutil
        adapters = psutil.net_if_addrs()
        stats = psutil.net_if_stats()
        known_names = {name for name, s in stats.items() if s.isup}

        gw_adapter = _get_gateway_adapter_name()
        if gw_adapter:
            if gw_adapter in known_names:
                return gw_adapter
            # تطبیق تقریبی (بعضی وقت‌ها نام نمایشی ipconfig با نام psutil کمی فرق دارد)
            for name in known_names:
                if gw_adapter.lower() in name.lower() or name.lower() in gw_adapter.lower():
                    return name

        wifi_adapter, default_adapter = None, None
        for adapter, addresses in adapters.items():
            if not stats.get(adapter) or not stats[adapter].isup:
                continue
            for addr in addresses:
                if addr.family == socket.AF_INET and addr.address != "127.0.0.1":
                    if "wi-fi" in adapter.lower() or "wlan" in adapter.lower():
                        wifi_adapter = adapter
                    else:
                        default_adapter = default_adapter or adapter
        return wifi_adapter or default_adapter
    except Exception as e:
        log_and_report_error(e)
        return None


# ---------------------------------------------------------------------------
# تغییر واقعی DNS با netsh — باید از ترد پس‌زمینه صدا زده شود
# ---------------------------------------------------------------------------
from netkit import store

_dns_lock = threading.RLock()
_BACKUP = "previous-dns.json"


def previous_dns(adapter):
    entries = _read_backups()
    return entries.get(adapter) if entries is not None else None


def _read_backups():
    try:
        with open(store.path_for(_BACKUP), encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return None
        for servers in data.values():
            if not isinstance(servers, list):
                return None
            for ip in servers:
                if not isinstance(ip, str):
                    return None
                ipaddress.IPv4Address(ip)
        return data
    except FileNotFoundError:
        return {}
    except (ValueError, OSError) as exc:
        log_and_report_error(exc, context="dns_backup")
        return None


def _write_servers(adapter, servers):
    # Empty list means DHCP. Windows validates reachability separately.
    prefix = ["netsh", "interface", "ipv4"]
    if not servers:
        code, msg = run_cmd(prefix + ["set", "dnsservers", adapter, "dhcp"])
        return code == 0, msg
    code, msg = run_cmd(prefix + ["set", "dnsservers", adapter, "static",
                                   servers[0], "primary", "validate=no"])
    if code:
        return False, msg
    for i, ip in enumerate(servers[1:], 2):
        code, msg = run_cmd(prefix + ["add", "dnsservers", adapter, ip, f"index={i}", "validate=no"])
        if code:
            return False, msg
    return True, ""


def _write_and_verify(adapter, servers):
    ok, error = _write_servers(adapter, servers)
    if not ok:
        return False, error
    mode, observed = get_dns_mode_and_ips(adapter)
    if (not servers and mode == "dhcp") or (servers and mode == "static" and observed == servers):
        return True, ""
    return False, tr('تنظیمات DNS پس از تغییر تأیید نشد.')


def _replace_servers(adapter, servers):
    try:
        servers = list(dict.fromkeys(str(ipaddress.IPv4Address(str(s).strip())) for s in servers))
    except (ValueError, TypeError):
        return False, tr('نشانی IPv4 نامعتبر است.')
    if not adapter or not IS_WINDOWS:
        return False, tr('کارت شبکه فعال نیست.')
    if not is_admin():
        return False, tr('برای تغییر DNS برنامه را با دسترسی مدیر باز کنید.')
    with _dns_lock:
        mode, ips = get_dns_mode_and_ips(adapter)
        if mode not in ("dhcp","static") or (mode=="static" and not ips):
            return False, tr('وضعیت فعلی DNS قابل خواندن نیست. تغییری انجام نشد.')
        old = [] if mode=="dhcp" else ips
        if old == servers:
            return True, ""
        entries = _read_backups()
        if not isinstance(entries,dict):
            return False, tr('فایل پشتیبان خوانده نشد.')
        prior = entries.copy()
        entries[adapter] = old
        if not store.save_json(_BACKUP, entries):
            return False, tr('ثبت پشتیبان ممکن نیست. تغییری انجام نشد.')
        ok, error = _write_and_verify(adapter, servers)
        if not ok:
            restored,_ = _write_and_verify(adapter, old)
            if restored and not store.save_json(_BACKUP, prior):
                return False, tr('DNS بازگردانده شد اما ثبت پشتیبان قبلی ناموفق بود.')
            status = tr('وضعیت قبلی بازگردانده شد.') if restored else tr('بازیابی ناموفق بود. DNS را بررسی کنید.')
            return False, status + " " + error
        return True, ""


def set_dns(primary_ip, secondary_ip=None, adapter=None):
    servers = [primary_ip] + ([secondary_ip] if secondary_ip else [])
    return _replace_servers(adapter or get_default_adapter(),servers)


def reset_dns(adapter=None):
    return _replace_servers(adapter or get_default_adapter(),[])[0]


def restore_dns(adapter,expected):
    with _dns_lock:
        if previous_dns(adapter) != expected or not isinstance(expected,list):
            return False, tr('پشتیبان تغییر کرده یا در دسترس نیست.')
        return _replace_servers(adapter,expected)


def get_current_dns_ips(adapter=None):
    """آی‌پی‌های DNS فعلاً تنظیم‌شده روی آداپتور را برمی‌گرداند."""
    if not IS_WINDOWS:
        return []
    adapter = adapter or get_default_adapter()
    code, out = run_cmd(["ipconfig", "/all"], timeout=4)
    if code != 0:
        return []
    text = out.replace("\r\n", "\n")
    blocks = re.split(r"\n(?=\S.*:\n)", text)
    target_block = ""
    if adapter:
        for block in blocks:
            header = block.strip().split("\n")[0].strip().rstrip(":")
            if header.casefold().endswith(" " + adapter.casefold()):
                target_block = block
                break
    dns_ips, capturing = [], False
    for line in target_block.split("\n"):
        if "DNS Servers" in line:
            ip = line[line.find(":") + 2:].strip()
            if ip:
                dns_ips.append(ip)
            capturing = True
            continue
        if capturing:
            stripped = line.strip()
            if re.fullmatch(r"[\d.]+", stripped):
                dns_ips.append(stripped)
                continue
            capturing = False
    return dns_ips


def detect_active_dns_key(adapter=None):
    """کلید کاتالوگ متناظر با DNS فعلاً فعال روی سیستم را برمی‌گرداند (یا None).
    هم primary و هم secondary را تطبیق می‌دهد."""
    ips = get_current_dns_ips(adapter)
    for ip in ips:
        for key, info in DNS_CATALOG.items():
            if ip in (info.get("primary"), info.get("secondary")):
                return key
    return None


def _is_private_or_gateway_ip(ip):
    """آی‌پی‌های خصوصی/محلی (روتر/DHCP) که به‌معنای «DNS خودکار» هستند، نه یک DNS
    دستیِ واقعیِ ست‌شده توسط کاربر."""
    if not ip:
        return True
    try:
        parts = [int(p) for p in ip.split(".")]
    except Exception:
        return False
    if len(parts) != 4:
        return False
    a, b = parts[0], parts[1]
    if a == 10 or a == 127:
        return True
    if a == 192 and b == 168:
        return True
    if a == 172 and 16 <= b <= 31:
        return True
    if a == 169 and b == 254:  # link-local (APIPA)
        return True
    if a == 0:
        return True
    return False


def get_dns_mode_and_ips(adapter=None):
    """
    وضعیت واقعیِ DNS آداپتور را با netsh می‌خواند و تشخیص می‌دهد که DNS به‌صورت
    «دستی/ثابت» (توسط برنامه یا کاربر ست شده) است یا «خودکار/DHCP» (یعنی عملاً
    هیچ DNSِ ست‌شده‌ای نداریم).

    خروجی: (mode, ips) که mode یکی از "static" | "dhcp" | "none" است.

    نکته‌ی مهم درباره‌ی محلی‌سازی (Localization): متنِ خروجی netsh روی ویندوزهای
    فارسی/غیرانگلیسی ترجمه می‌شود، ولی سرنام «DHCP» تقریباً همیشه لاتین باقی
    می‌ماند؛ پس تشخیص حالتِ DHCP بر اساس وجودِ همین کلمه پایدار و قابل‌اعتماد است.
    """
    if not IS_WINDOWS:
        return "none", []
    adapter = adapter or get_default_adapter()
    if not adapter:
        return "none", []
    code, out = run_cmd(["netsh", "interface", "ipv4", "show", "dnsservers", adapter], timeout=5)
    if code != 0 or not out:
        # fallback: از ipconfig استفاده کن (نمی‌توان static/dhcp را قطعی فهمید)
        ips = get_current_dns_ips(adapter)
        ips = [ip for ip in ips if not _is_private_or_gateway_ip(ip)]
        return "none", ips
    text = out.replace("\r\n", "\n")
    body = "\n".join(text.strip().splitlines()[1:])
    ips = re.findall(r"(\d{1,3}(?:\.\d{1,3}){3})", body)
    try:
        for ip in ips:
            ipaddress.IPv4Address(ip)
    except ValueError:
        return "none", []
    is_dhcp = re.search(r"DHCP", body, re.IGNORECASE) is not None
    if is_dhcp:
        return "dhcp", ips
    if ips:
        return "static", ips
    return "none", []


def get_active_dns_info(adapter=None):
    """
    منبعِ واحد و قابل‌اعتمادِ «DNS فعلاً فعال روی سیستم». به‌جای حدس‌زدن از روی
    آخرین اتصالِ ذخیره‌شده، مستقیماً وضعیت واقعی آداپتور را می‌خواند.

    خروجی: dict شامل:
        connected: bool  — آیا یک DNS دستیِ واقعی روی سیستم ست شده؟
        mode: "static"|"dhcp"|"none"
        ips: [str, ...]  — آی‌پی‌های DNS فعلی
        key: str|None    — کلید کاتالوگ (اگر شناخته‌شده باشد)
        item: dict|None  — آیتم کامل DNS برای نمایش در UI (کاتالوگ/سفارشی/نامشخص)
    """
    adapter = adapter or get_default_adapter()
    mode, ips = get_dns_mode_and_ips(adapter)

    # A statically configured local resolver is also valid.
    public_ips = ips

    if mode != "static" or not public_ips:
        return {"connected": False, "mode": mode, "ips": ips, "key": None, "item": None}

    # ۱) تطبیق با کاتالوگ داخلی
    for ip in public_ips[:1]:
        for key, info in DNS_CATALOG.items():
            if ip in (info.get("primary"), info.get("secondary")):
                item = dict(info)
                item.update(key=key, primary=ips[0], secondary=ips[1] if len(ips)>1 else "")
                return {"connected": True, "mode": "static", "ips": public_ips, "key": key, "item": item}

    # ۲) تطبیق با DNSهای سفارشیِ کاربر
    try:
        for entry in load_custom_dns():
            if public_ips[0] in (entry.get("primary"), entry.get("secondary")):
                item = dict(entry)
                item.update(key=entry.get("name"),primary=ips[0],secondary=ips[1] if len(ips)>1 else "")
                return {"connected": True, "mode": "static", "ips": public_ips,
                        "key": item["key"], "item": item}
    except Exception as e:
        log_and_report_error(e, context="get_active_dns_info/custom")

    # ۳) یک DNS دستیِ ناشناخته (کاربر بیرون از برنامه ست کرده) — واقعی است پس
    #    «متصل» محسوب می‌شود، ولی هویتش نامشخص است.
    item = {
        "name": tr('DNS نامشخص'), "primary": public_ips[0],
        "secondary": public_ips[1] if len(public_ips) > 1 else "",
        "category": tr('سفارشی'), "icon": "server", "color": "#9A6BFF",
        "protocol": "Plain / UDP", "location": tr('ست‌شده روی سیستم'), "loc_code": None,
        "key": None,
    }
    return {"connected": True, "mode": "static", "ips": public_ips, "key": None, "item": item}


# ---------------------------------------------------------------------------
# پینگ واقعی
# ---------------------------------------------------------------------------
def _ping_attempt(host, timeout_ms):
    """یک تلاش خام برای پینگ (بدون retry) — برای استفاده‌ی داخلی."""
    try:
        if IS_WINDOWS:
            args = ["ping", "-n", "1", "-w", str(timeout_ms), host]
        else:
            args = ["ping", "-c", "1", "-W", str(max(1, timeout_ms // 1000)), host]
        # بدون shell=True: مستقیم ping.exe اجرا می‌شود، نه cmd.exe→ping.exe. این
        # نصفِ تعداد پردازه‌ها را حذف می‌کند و هنگام پینگ موازیِ چند سرور (منتخب‌ها،
        # کشورها) از تایم‌اوت‌های کاذب/بی‌پاسخِ اشتباه جلوگیری می‌کند.
        try:
            result = subprocess.run(
                args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, timeout=(timeout_ms / 1000) + 2, startupinfo=_startupinfo(), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            code, out = result.returncode, result.stdout or ""
        except Exception:
            code, out = -1, ""
        if code == 0:
            m = re.search(r"time[=<]\s*(\d+)\s*ms", out, re.IGNORECASE)
            if m:
                return int(m.group(1))
            if re.search(r"time[=<]\s*1\s*ms", out, re.IGNORECASE):
                return 1
    except Exception as e:
        log_and_report_error(e)

    try:
        from ping3 import ping as _ping3
        result = _ping3(host, unit="ms", timeout=timeout_ms / 1000)
        if result is False or result is None:
            return None
        return max(1, int(result))
    except Exception:
        pass
    return None


def ping_once(host, timeout_ms=1000, retries=1):
    """
    یک پینگ ICMP واقعی به host می‌زند و میلی‌ثانیه (int) یا None برمی‌گرداند.
    روش اصلی همان دستور بومی ping سیستم‌عامل است؛ در صورت شکست، ping3 (اگر
    نصب باشد) به‌عنوان روش دوم امتحان می‌شود. اگر باز هم پاسخی نیامد، به‌خاطر
    شکست‌های گذرا/لحظه‌ای شبکه (نه لزوماً واقعاً بی‌پاسخ بودن سرور)، یک بار
    دیگر هم تلاش می‌شود تا false-negative کاهش پیدا کند.
    """
    result = _ping_attempt(host, timeout_ms)
    if result is not None:
        return result
    for _ in range(retries):
        result = _ping_attempt(host, timeout_ms)
        if result is not None:
            return result
    return None


def ping_many(hosts, timeout_ms=1200, max_workers=5):
    """
    پینگ موازی به لیستی از هاست‌ها/آی‌پی‌ها.
    ورودی: لیست از (key, host) — خروجی: دیکشنری key -> ms (یا None).
    عمداً max_workers پایین نگه داشته شده (به‌جای مثلاً ۱۲) چون spawn هم‌زمانِ
    تعداد زیاد پردازه‌ی ping.exe روی برخی سیستم‌ها (خصوصاً با آنتی‌ویروس‌های
    فعال) باعث تایم‌اوت‌های کاذب و false-negative می‌شد.
    """
    results = {}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(ping_once, host, timeout_ms): key for key, host in hosts}
        for fut in as_completed(futures):
            key = futures[fut]
            try:
                results[key] = fut.result()
            except Exception:
                results[key] = None
    return results


def ping_catalog(keys=None, timeout_ms=1200):
    """پینگ همزمان به تمام (یا برخی از) DNSهای کاتالوگ."""
    keys = keys or list(DNS_CATALOG.keys())
    hosts = [(k, DNS_CATALOG[k]["primary"]) for k in keys if k in DNS_CATALOG]
    return ping_many(hosts, timeout_ms=timeout_ms)


def is_connected_to_internet():
    return ping_once("1.1.1.1", timeout_ms=1500) is not None or \
           ping_once("8.8.8.8", timeout_ms=1500) is not None


def best_resolver(keys=None, timeout_ms=800):
    """اولویت با تعداد پاسخ معتبر و سپس میانهٔ زمان پاسخ است."""
    from resolver_lab import measure
    results = {row["key"]:row["ms"] for row in measure(keys, 3, timeout_ms/1000)
               if row["hits"] >= 2}
    reachable = {k: v for k, v in results.items() if v is not None}
    if not reachable:
        return None, None
    best_key = next(iter(reachable))
    return best_key, reachable[best_key]


def traceroute(host, max_hops=12, timeout=25):
    """اجرای واقعی و ایمن tracert بدون shell=True."""
    target = str(host or "").strip()
    if not re.match(r"^[A-Za-z0-9.\-:]+$", target):
        return tr('آدرس یا دامنه‌ی نامعتبر است.')
    if IS_WINDOWS:
        cmd = ["tracert", "-h", str(int(max_hops)), "-w", "800", target]
    else:
        cmd = ["traceroute", "-m", str(int(max_hops)), "-w", "1", target]
    _, out = run_cmd(cmd, timeout=timeout)
    return out.strip() if out else ""


# ---------------------------------------------------------------------------
def dns_lookup(hostname):
    """Resolve واقعی یک دامنه به همه‌ی IPهای آن (از طریق DNS سیستم)."""
    try:
        infos = socket.getaddrinfo(hostname, None)
        ips = []
        for info in infos:
            ip = info[4][0]
            if ip not in ips:
                ips.append(ip)
        return ips
    except Exception as e:
        log_and_report_error(e)
        return []


def benchmark_dns_resolve(hostname="google.com", rounds=4):
    """سرعت واقعی resolve یک دامنه توسط DNS فعلی سیستم را می‌سنجد (میانگین ms).
    خروجی: (avg_ms یا None, تعداد موفق, تعداد کل). باید از ترد پس‌زمینه صدا زده شود."""
    times = []
    for _ in range(max(1, rounds)):
        try:
            # کش‌نشدن: از یک زیر‌دامنه‌ی تصادفی برای هر بار جلوگیری از کش نمی‌کنیم
            # (بعضی resolverها آن را رد می‌کنند)، پس همان دامنه را می‌سنجیم؛
            # اولین resolve معمولاً کندتر و بقیه از کش‌اند — میانگین منصفانه است.
            t0 = time.perf_counter()
            socket.getaddrinfo(hostname, None)
            times.append((time.perf_counter() - t0) * 1000.0)
        except Exception:
            pass
    if not times:
        return None, 0, rounds
    return round(sum(times) / len(times), 1), len(times), rounds


def reverse_dns_lookup(ip):
    """گرفتن نام میزبان از روی IP (Reverse DNS)."""
    try:
        host, _aliases, _ips = socket.gethostbyaddr(ip)
        return host
    except Exception as e:
        log_and_report_error(e)
        return None


def flush_dns():
    """پاک‌سازی واقعی کش DNS ویندوز."""
    if not IS_WINDOWS:
        return False, tr('این قابلیت فقط روی ویندوز پشتیبانی می‌شود.')
    code, out = run_cmd(["ipconfig", "/flushdns"])
    return code == 0, out


def get_local_ip():
    """IP محلی واقعی این دستگاه در شبکه‌ی داخلی."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(1)
        try:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
        finally:
            s.close()
        return ip
    except Exception as e:
        log_and_report_error(e)
        return None


def get_public_ip():
    """IP عمومی واقعی این دستگاه (از طریق اینترنت). باید از ترد پس‌زمینه صدا زده شود."""
    try:
        import requests
        r = requests.get("https://api.ipify.org?format=json", timeout=6)
        r.raise_for_status()
        return r.json().get("ip")
    except Exception as exc:
        log_and_report_error(exc)
        return None


def get_ip_info(ip_or_host):
    """اطلاعات جغرافیایی/ISP واقعی یک IP یا دامنه (برای ابزار IP Lookup)."""
    try:
        import requests
        target = ip_or_host.strip()
        r = requests.get(f"https://ip-api.com/json/{target}", timeout=8)
        return r.json()
    except Exception as e:
        log_and_report_error(e)
        return None


def whois_lookup_hint():
    """این تابع صرفاً یادداشت است: whois کامل نیاز به کتابخانه‌ی جداگانه دارد."""
    return None


def open_url(url):
    try:
        import webbrowser
        webbrowser.open(url)
        return True
    except Exception as e:
        log_and_report_error(e)
        return False


# ---------------------------------------------------------------------------
def notify(title, message, icon_path=None):
    from PyQt6.QtWidgets import QApplication
    tray = getattr(QApplication.instance(), "routivyx_tray", None)
    if not tray or not load_settings().get("notifications", True):
        return False
    tray.showMessage(title, message, tray.icon(), 5000)
    return True


# ---------------------------------------------------------------------------
# شورتکات‌های سراسری (Shift+Alt+1/2/3) — با کتابخانه‌ی keyboard
# ---------------------------------------------------------------------------
_hotkey_handles = []


def bind_hotkeys(mapping):
    """
    mapping: دیکشنری {"shift+alt+1": callable, ...}
    قبل از هر بار صدا زدن، شورتکات‌های قبلی پاک می‌شوند.
    باید از ترد اصلی یا یک ترد پس‌زمینه‌ی طولانی‌عمر صدا زده شود.
    """
    clear_hotkeys()
    try:
        import keyboard
        for combo, callback in mapping.items():
            if combo and callback:
                handle = keyboard.add_hotkey(combo, callback)
                _hotkey_handles.append(handle)
        return True
    except Exception as e:
        log_and_report_error(e)
        return False


def clear_hotkeys():
    try:
        import keyboard
        for h in _hotkey_handles:
            try:
                keyboard.remove_hotkey(h)
            except Exception:
                pass
    except Exception:
        pass
    _hotkey_handles.clear()


# ---------------------------------------------------------------------------
CURRENT_VERSION = "3.1.0"
