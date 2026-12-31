#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""پروفایل‌های شبکه — یک پیکربندی کامل (IP/Gateway/DNS/MTU) با یک کلیک.

کاربردِ واقعی: کسی که لپ‌تاپش را بین خانه (DHCP)، شرکت (IP ثابت + DNS داخلی)
و آزمایشگاه (شبکه‌ی جدا) می‌برد، به‌جای هر بار باز کردن Network Adapters و
تایپ دستی، پروفایل مربوطه را انتخاب می‌کند.
"""

from i18n import tr

import time

from . import adapters
from .store import load_json, save_json

PROFILES_FILE = "net_profiles.json"


def list_profiles():
    profiles = load_json(PROFILES_FILE, [])
    return profiles if isinstance(profiles, list) else []


def get_profile(name):
    return next((p for p in list_profiles() if p.get("name") == name), None)


def capture_current(adapter_name, profile_name):
    """پیکربندی فعلی یک کارت شبکه را به‌عنوان پروفایل آماده می‌کند (ذخیره نمی‌کند)."""
    info = adapters.get_adapter(adapter_name)
    if not info:
        return None
    return {
        "name": profile_name,
        "adapter": adapter_name,
        "mode": "dhcp" if info["dhcp"] else "static",
        "ip": info["ipv4"],
        "mask": info["mask"],
        "gateway": info["gateway"],
        "dns": list(info["dns"]),
        "mtu": info["mtu"] or 0,
        "created": time.time(),
    }


def save_profile(profile):
    """پروفایل را ذخیره یا (اگر هم‌نام بود) جایگزین می‌کند."""
    name = (profile.get("name") or "").strip()
    if not name:
        return False, tr('نام پروفایل خالی است.')
    if profile.get("mode") == "static":
        ok, msg = adapters.validate_static_config(
            profile.get("ip", ""), profile.get("mask", ""), profile.get("gateway", ""))
        if not ok:
            return False, msg
    profiles = [p for p in list_profiles() if p.get("name") != name]
    profile["name"] = name
    profile.setdefault("created", time.time())
    profiles.append(profile)
    profiles.sort(key=lambda p: p.get("name", "").lower())
    return (True, tr('پروفایل ذخیره شد.')) if save_json(PROFILES_FILE, profiles) else (False, tr('ذخیره‌سازی ناموفق بود.'))


def delete_profile(name):
    profiles = [p for p in list_profiles() if p.get("name") != name]
    return save_json(PROFILES_FILE, profiles)


def apply_profile(profile, adapter_name=None, progress=None):
    """پروفایل را روی کارت شبکه اعمال می‌کند. خروجی: `(ok, message)`.

    ترتیب عمداً این‌طور است: اول IP (که ممکن است اتصال را لحظه‌ای قطع کند)،
    بعد DNS، آخر MTU — چون MTU مستقل از بقیه است و شکستش نباید بقیه را
    بی‌اثر کند.
    """
    target = adapter_name or profile.get("adapter")
    if not target:
        return False, tr('کارت شبکه‌ی مقصد مشخص نیست.')

    steps = []
    if profile.get("mode") == "dhcp":
        if progress:
            progress(tr('تنظیم روی DHCP…'))
        ok, msg = adapters.set_dhcp(target, also_dns=not profile.get("dns"))
        steps.append(("IP", ok, msg))
    else:
        if progress:
            progress(tr('اعمال IP ثابت…'))
        ok, msg = adapters.set_static_ip(
            target, profile.get("ip", ""), profile.get("mask", ""), profile.get("gateway", ""))
        steps.append(("IP", ok, msg))
        if not ok:
            return False, msg

    dns_list = profile.get("dns") or []
    if dns_list:
        if progress:
            progress(tr('اعمال سرورهای DNS…'))
        ok, msg = adapters.set_dns_servers(target, dns_list)
        steps.append(("DNS", ok, msg))

    mtu = profile.get("mtu") or 0
    if mtu:
        if progress:
            progress(tr('اعمال MTU…'))
        ok, msg = adapters.set_mtu(target, mtu)
        steps.append(("MTU", ok, msg))

    failed = [name for name, ok, _ in steps if not ok]
    if failed:
        return False, tr('این بخش‌ها اعمال نشدند: ') + tr('، ').join(failed)
    return True, tr('پروفایل «{}» روی «{}» اعمال شد.').format(profile.get('name'), target)


def builtin_templates():
    """قالب‌های آماده که کاربر می‌تواند به‌عنوان نقطه‌ی شروع بردارد."""
    return [
        {"name": tr('خانه (خودکار)'), "mode": "dhcp", "dns": [], "mtu": 0,
         "hint": tr('همه‌چیز از مودم گرفته می‌شود — حالت پیش‌فرض اکثر شبکه‌های خانگی.')},
        {"name": tr('گیمینگ (Cloudflare)'), "mode": "dhcp", "dns": ["1.1.1.1", "1.0.0.1"], "mtu": 1500,
         "hint": tr('IP خودکار ولی DNS سریع و MTU کامل — کمترین تاخیر برای بازی.')},
        {"name": tr('شبکه‌ی شرکت (IP ثابت)'), "mode": "static", "ip": "192.168.1.50",
         "mask": "255.255.255.0", "gateway": "192.168.1.1", "dns": ["192.168.1.1"], "mtu": 0,
         "hint": tr('نمونه‌ی IP ثابت — مقادیر را با شبکه‌ی خودتان جایگزین کنید.')},
    ]
