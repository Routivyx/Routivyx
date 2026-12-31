#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""بهینه‌سازی شبکه (مخصوص گیمرها) و ابزارهای تعمیر شبکه.

هر بهینه‌سازی سه‌تایی است: خواندن وضعیت فعلی، اعمال، و بازگرداندن. هیچ تغییری
بدون امکان برگشت اضافه نشده — کاربر باید بتواند هر لحظه همه‌چیز را به حالت
پیش‌فرض ویندوز برگرداند.
"""

from i18n import tr

import time

from .runner import IS_WINDOWS, ps_json, run, run_ps

# ریسک هر تغییر — در UI با رنگ نشان داده می‌شود.
RISK_SAFE = "safe"
RISK_MEDIUM = "medium"

_MM_PROFILE = r"HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"
_GAMES_TASK = _MM_PROFILE + r"\Tasks\Games"
_TCPIP_PARAMS = r"HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters"
_PSCHED = r"HKLM:\SOFTWARE\Policies\Microsoft\Windows\Psched"
_INTERFACES = r"HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"


# ---------------------------------------------------------------------------
# کمکی‌های رجیستری
# ---------------------------------------------------------------------------

def _reg_get(path, name):
    rows = ps_json(
        f'Get-ItemProperty -Path "{path}" -Name "{name}" -ErrorAction SilentlyContinue | '
        f'Select-Object "{name}"', timeout=12)
    if not rows:
        return None
    return rows[0].get(name)


def _reg_set(path, name, value, kind="DWord"):
    script = (
        f'if (-not (Test-Path "{path}")) {{ New-Item -Path "{path}" -Force | Out-Null }}; '
        f'New-ItemProperty -Path "{path}" -Name "{name}" -Value {value} -PropertyType {kind} -Force | Out-Null'
    )
    code, out = run_ps(script, timeout=20)
    return code == 0, out.strip()


def _reg_del(path, name):
    code, out = run_ps(
        f'Remove-ItemProperty -Path "{path}" -Name "{name}" -ErrorAction SilentlyContinue', timeout=20)
    return code == 0, out.strip()


def _tcp_global():
    """پارامترهای سراسری TCP از `netsh int tcp show global`.

    برچسب‌ها ترجمه می‌شوند ولی مقادیر (disabled/normal/enabled) انگلیسی
    می‌مانند، پس روی مقدارِ سمت راست `:` تکیه می‌کنیم نه روی نام پارامتر.
    """
    code, out = run("netsh interface tcp show global", timeout=15)
    if code != 0:
        return {}
    values = {}
    for line in out.split("\n"):
        if ":" not in line:
            continue
        _, _, value = line.partition(":")
        value = value.strip().lower()
        if value in ("disabled", "enabled", "normal", "highlyrestricted", "restricted",
                     "experimental", "default", "ctcp", "cubic", "newreno"):
            values.setdefault(value, 0)
            values[value] += 1
    return values


def _netsh_value(command, keyword):
    """مقدار یک پارامتر مشخص را از خروجی netsh می‌خواند (تطبیق روی کلیدواژه‌ی انگلیسی)."""
    code, out = run(command, timeout=15)
    if code != 0:
        return ""
    for line in out.split("\n"):
        if keyword.lower() in line.lower() and ":" in line:
            return line.partition(":")[2].strip()
    return ""


# ---------------------------------------------------------------------------
# تعریف بهینه‌سازی‌ها
# ---------------------------------------------------------------------------

def _nagle_state():
    """Nagle روی هر اینترفیس جدا تنظیم می‌شود؛ «فعال» یعنی روی همه اعمال شده."""
    rows = ps_json(
        f'Get-ChildItem "{_INTERFACES}" | ForEach-Object {{ '
        'Get-ItemProperty $_.PSPath | Select-Object TcpAckFrequency,TCPNoDelay }', timeout=20)
    if not rows:
        return False
    applied = [r for r in rows if r.get("TcpAckFrequency") == 1 and r.get("TCPNoDelay") == 1]
    return len(applied) > 0


def _nagle_apply(enable):
    value_ack, value_delay = (1, 1) if enable else (None, None)
    if enable:
        script = (
            f'Get-ChildItem "{_INTERFACES}" | ForEach-Object {{ '
            f'New-ItemProperty -Path $_.PSPath -Name TcpAckFrequency -Value {value_ack} '
            '-PropertyType DWord -Force | Out-Null; '
            f'New-ItemProperty -Path $_.PSPath -Name TCPNoDelay -Value {value_delay} '
            '-PropertyType DWord -Force | Out-Null }'
        )
    else:
        script = (
            f'Get-ChildItem "{_INTERFACES}" | ForEach-Object {{ '
            'Remove-ItemProperty -Path $_.PSPath -Name TcpAckFrequency -ErrorAction SilentlyContinue; '
            'Remove-ItemProperty -Path $_.PSPath -Name TCPNoDelay -ErrorAction SilentlyContinue }'
        )
    code, out = run_ps(script, timeout=30)
    return code == 0, out.strip()


def _throttling_state():
    value = _reg_get(_MM_PROFILE, "NetworkThrottlingIndex")
    return value in (0xFFFFFFFF, 4294967295, -1)


def _throttling_apply(enable):
    if enable:
        return _reg_set(_MM_PROFILE, "NetworkThrottlingIndex", "0xFFFFFFFF")
    return _reg_set(_MM_PROFILE, "NetworkThrottlingIndex", "10")


def _responsiveness_state():
    return _reg_get(_MM_PROFILE, "SystemResponsiveness") == 0


def _responsiveness_apply(enable):
    return _reg_set(_MM_PROFILE, "SystemResponsiveness", "0" if enable else "20")


def _games_priority_state():
    return _reg_get(_GAMES_TASK, "GPU Priority") == 8 and _reg_get(_GAMES_TASK, "Priority") == 6


def _games_priority_apply(enable):
    if enable:
        ok1, _ = _reg_set(_GAMES_TASK, "GPU Priority", "8")
        ok2, _ = _reg_set(_GAMES_TASK, "Priority", "6")
        ok3, msg = _reg_set(_GAMES_TASK, "Scheduling Category", '"High"', kind="String")
        return (ok1 and ok2 and ok3), msg
    ok1, _ = _reg_set(_GAMES_TASK, "GPU Priority", "2")
    ok2, msg = _reg_set(_GAMES_TASK, "Priority", "2")
    return (ok1 and ok2), msg


def _qos_state():
    return _reg_get(_PSCHED, "NonBestEffortLimit") == 0


def _qos_apply(enable):
    if enable:
        return _reg_set(_PSCHED, "NonBestEffortLimit", "0")
    return _reg_del(_PSCHED, "NonBestEffortLimit")


def _autotuning_state():
    value = _netsh_value("netsh interface tcp show global", "autotuninglevel").lower()
    return value == "normal"


def _autotuning_apply(enable):
    level = "normal" if enable else "disabled"
    code, out = run(f"netsh interface tcp set global autotuninglevel={level}", timeout=20)
    return code == 0, out.strip()


def _ecn_state():
    return _netsh_value("netsh interface tcp show global", "ecn").lower() == "enabled"


def _ecn_apply(enable):
    code, out = run(f"netsh interface tcp set global ecncapability={'enabled' if enable else 'disabled'}",
                    timeout=20)
    return code == 0, out.strip()


def _rss_state():
    return _netsh_value("netsh interface tcp show global", "receive-side scaling").lower() == "enabled"


def _rss_apply(enable):
    code, out = run(f"netsh interface tcp set global rss={'enabled' if enable else 'disabled'}", timeout=20)
    return code == 0, out.strip()


def _congestion_state():
    rows = ps_json("Get-NetTCPSetting -SettingName Internet | Select-Object CongestionProvider", timeout=20)
    if not rows:
        return False
    return str(rows[0].get("CongestionProvider") or "").upper() in ("CTCP", "CUBIC")


def _congestion_apply(enable):
    provider = "CTCP" if enable else "Default"
    code, out = run_ps(
        f"Set-NetTCPSetting -SettingName Internet -CongestionProvider {provider}", timeout=25)
    if code != 0:
        code, out = run(f"netsh interface tcp set supplemental Internet congestionprovider="
                        f"{'ctcp' if enable else 'default'}", timeout=20)
    return code == 0, out.strip()


def _ipv6_global_state():
    """آیا IPv6 به‌صورت سراسری غیرفعال شده؟ (بعضی بازی‌ها با IPv6 مسیر بدتری می‌گیرند)"""
    value = _reg_get(_TCPIP_PARAMS + r"6", "DisabledComponents")
    return value in (0xFF, 255)


def _ipv6_global_apply(enable):
    if enable:
        return _reg_set(_TCPIP_PARAMS + "6", "DisabledComponents", "0xFF")
    return _reg_set(_TCPIP_PARAMS + "6", "DisabledComponents", "0")


TWEAKS = [
    {
        "id": "nagle",
        "title": tr('خاموش‌کردن الگوریتم Nagle'),
        "desc": tr('ویندوز بسته‌های کوچک را جمع می‌کند تا یک‌جا بفرستد؛ همین «جمع‌کردن» در بازی‌های آنلاین چند ده میلی‌ثانیه تاخیر اضافه می‌کند.'),
        "impact": tr('کاهش تاخیر ورودی در بازی‌های رقابتی'),
        "category": "gaming", "risk": RISK_SAFE, "restart": tr('کارت شبکه'),
        "state": _nagle_state, "apply": _nagle_apply,
    },
    {
        "id": "throttling",
        "title": tr('برداشتن محدودیت Network Throttling'),
        "desc": tr('ویندوز به‌طور پیش‌فرض ترافیک شبکه‌ی برنامه‌های غیرچندرسانه‌ای را به ۱۰ بسته در میلی‌ثانیه محدود می‌کند. این محدودیت را برمی‌دارد.'),
        "impact": tr('پهنای باند آزادتر برای بازی و دانلود هم‌زمان'),
        "category": "gaming", "risk": RISK_SAFE, "restart": tr('ویندوز'),
        "state": _throttling_state, "apply": _throttling_apply,
    },
    {
        "id": "responsiveness",
        "title": tr('پاسخ‌گویی سیستم برای بازی'),
        "desc": tr('سهم رزروشده‌ی CPU برای کارهای پس‌زمینه را صفر می‌کند تا بازی و ترافیکش اولویت کامل بگیرند.'),
        "impact": tr('کاهش پرش فریم و تاخیر لحظه‌ای'),
        "category": "gaming", "risk": RISK_MEDIUM, "restart": tr('ویندوز'),
        "state": _responsiveness_state, "apply": _responsiveness_apply,
    },
    {
        "id": "games_priority",
        "title": tr('اولویت بالای زمان‌بندی بازی‌ها'),
        "desc": tr('به زمان‌بند ویندوز می‌گوید فرایندهای دسته‌ی Games اولویت GPU و CPU بالاتری بگیرند.'),
        "impact": tr('روان‌تر شدن بازی هنگام بار سنگین سیستم'),
        "category": "gaming", "risk": RISK_SAFE, "restart": tr('ویندوز'),
        "state": _games_priority_state, "apply": _games_priority_apply,
    },
    {
        "id": "qos",
        "title": tr('آزادکردن پهنای باند رزروشده‌ی QoS'),
        "desc": tr('ویندوز تا ۲۰٪ پهنای باند را برای QoS کنار می‌گذارد. این مقدار را صفر می‌کند.'),
        "impact": tr('پهنای باند بیشتر برای دانلود و استریم'),
        "category": "bandwidth", "risk": RISK_SAFE, "restart": tr('ویندوز'),
        "state": _qos_state, "apply": _qos_apply,
    },
    {
        "id": "autotuning",
        "title": tr('تنظیم خودکار پنجره‌ی TCP'),
        "desc": tr('اندازه‌ی پنجره‌ی دریافت TCP را پویا می‌کند — روی خطوط پرسرعت و پرتاخیر (فیبر، ماهواره) تفاوت زیادی می‌سازد.'),
        "impact": tr('سرعت دانلود بالاتر روی خطوط پرسرعت'),
        "category": "bandwidth", "risk": RISK_SAFE, "restart": "—",
        "state": _autotuning_state, "apply": _autotuning_apply,
    },
    {
        "id": "congestion",
        "title": tr('الگوریتم کنترل ازدحام CTCP'),
        "desc": tr('CTCP سریع‌تر از الگوریتم پیش‌فرض به پهنای باند کامل می‌رسد.'),
        "impact": tr('رسیدن سریع‌تر به حداکثر سرعت در دانلودها'),
        "category": "bandwidth", "risk": RISK_SAFE, "restart": "—",
        "state": _congestion_state, "apply": _congestion_apply,
    },
    {
        "id": "rss",
        "title": "Receive Side Scaling (RSS)",
        "desc": tr('پردازش بسته‌های دریافتی را بین چند هسته‌ی CPU پخش می‌کند.'),
        "impact": tr('کاهش گلوگاه CPU روی اتصالات گیگابیتی'),
        "category": "bandwidth", "risk": RISK_SAFE, "restart": "—",
        "state": _rss_state, "apply": _rss_apply,
    },
    {
        "id": "ecn",
        "title": tr('اعلان صریح ازدحام (ECN)'),
        "desc": tr('به‌جای دورانداختن بسته هنگام شلوغی، مسیر شلوغی را علامت می‌زند. روی بعضی ISPها کمک می‌کند و روی بعضی مشکل‌ساز است.'),
        "impact": tr('کاهش گم‌شدن بسته در شبکه‌های شلوغ'),
        "category": "advanced", "risk": RISK_MEDIUM, "restart": "—",
        "state": _ecn_state, "apply": _ecn_apply,
    },
    {
        "id": "ipv6_off",
        "title": tr('غیرفعال‌کردن سراسری IPv6'),
        "desc": tr('اگر ISP شما IPv6 ناقص می‌دهد، ویندوز اول IPv6 را امتحان می‌کند و بعد از timeout به IPv4 برمی‌گردد — همین یعنی تاخیر اول هر اتصال.'),
        "impact": tr('رفع کندی اولیه‌ی اتصال روی شبکه‌های با IPv6 معیوب'),
        "category": "advanced", "risk": RISK_MEDIUM, "restart": tr('ویندوز'),
        "state": _ipv6_global_state, "apply": _ipv6_global_apply,
    },
]

CATEGORY_LABELS = {
    "gaming": tr('گیمینگ و تاخیر'),
    "bandwidth": tr('پهنای باند و سرعت'),
    "advanced": tr('پیشرفته'),
}


def tweak_by_id(tweak_id):
    return next((t for t in TWEAKS if t["id"] == tweak_id), None)


def read_states():
    """وضعیت فعلی همه‌ی بهینه‌سازی‌ها: `{id: bool}`."""
    states = {}
    for tweak in TWEAKS:
        try:
            states[tweak["id"]] = bool(tweak["state"]())
        except Exception:
            states[tweak["id"]] = False
    return states


def apply_tweak(tweak_id, enable):
    tweak = tweak_by_id(tweak_id)
    if not tweak:
        return False, tr('این بهینه‌سازی شناخته نشد.')
    if not IS_WINDOWS:
        return False, tr('این بهینه‌سازی فقط روی ویندوز کار می‌کند.')
    try:
        ok, msg = tweak["apply"](enable)
    except Exception as exc:  # noqa: BLE001
        return False, tr('اعمال ناموفق بود: {}').format(exc)
    if ok:
        verb = tr('اعمال شد') if enable else tr('به حالت پیش‌فرض برگشت')
        note = tr(' — برای اثر کامل، {} را ری‌استارت کنید.').format(tweak['restart']) if tweak["restart"] != "—" else ""
        return True, f"«{tweak['title']}» {verb}.{note}"
    return False, msg or tr('اعمال ناموفق بود (دسترسی ادمین لازم است).')


def revert_all(on_progress=None):
    """همه‌ی بهینه‌سازی‌ها را به پیش‌فرض ویندوز برمی‌گرداند."""
    results = []
    for tweak in TWEAKS:
        if on_progress:
            on_progress(tweak["title"])
        ok, msg = apply_tweak(tweak["id"], False)
        results.append((tweak["title"], ok, msg))
    return results


def apply_gaming_preset(on_progress=None):
    """پیش‌تنظیم «گیمینگ»: فقط تغییرات کم‌ریسکِ مرتبط با تاخیر."""
    preset = ["nagle", "throttling", "games_priority", "qos", "congestion"]
    results = []
    for tweak_id in preset:
        tweak = tweak_by_id(tweak_id)
        if on_progress and tweak:
            on_progress(tweak["title"])
        ok, msg = apply_tweak(tweak_id, True)
        results.append((tweak["title"] if tweak else tweak_id, ok, msg))
    return results


# ---------------------------------------------------------------------------
# ابزار تعمیر شبکه
# ---------------------------------------------------------------------------

REPAIR_STEPS = [
    {"id": "flushdns", "title": tr('پاک‌کردن کش DNS'), "cmd": "ipconfig /flushdns",
     "desc": tr('رکوردهای قدیمی/خرابِ کش‌شده را دور می‌ریزد.'), "reboot": False},
    {"id": "registerdns", "title": tr('ثبت مجدد DNS'), "cmd": "ipconfig /registerdns",
     "desc": tr('نام دستگاه را دوباره در DNS ثبت می‌کند.'), "reboot": False},
    {"id": "release", "title": tr('آزادکردن IP فعلی'), "cmd": "ipconfig /release",
     "desc": tr('IP گرفته‌شده از DHCP را پس می‌دهد.'), "reboot": False},
    {"id": "renew", "title": tr('گرفتن IP تازه'), "cmd": "ipconfig /renew",
     "desc": tr('IP تازه از مودم/DHCP می‌گیرد.'), "reboot": False},
    {"id": "arp", "title": tr('پاک‌کردن جدول ARP'), "cmd": "arp -d *",
     "desc": tr('نگاشت‌های IP↔MAC کهنه را حذف می‌کند.'), "reboot": False},
    {"id": "netbios", "title": tr('بازنشانی کش NetBIOS'), "cmd": "nbtstat -R",
     "desc": tr('کش نام‌های شبکه‌ی محلی را نو می‌کند.'), "reboot": False},
    {"id": "winsock", "title": tr('بازنشانی Winsock'), "cmd": "netsh winsock reset",
     "desc": tr('لایه‌ی سوکت ویندوز را به حالت اولیه برمی‌گرداند — رفع خرابی‌های ناشی از VPN و آنتی‌ویروس‌های حذف‌شده.'), "reboot": True},
    {"id": "ipreset", "title": tr('بازنشانی پشته‌ی TCP/IP'), "cmd": "netsh int ip reset",
     "desc": tr('کل پیکربندی IP را به پیش‌فرض برمی‌گرداند.'), "reboot": True},
    {"id": "ipv6reset", "title": tr('بازنشانی پشته‌ی IPv6'), "cmd": "netsh int ipv6 reset",
     "desc": tr('معادل بالا برای IPv6.'), "reboot": True},
    {"id": "firewallreset", "title": tr('بازنشانی فایروال'), "cmd": "netsh advfirewall reset",
     "desc": tr('قوانین دستی فایروال پاک و پیش‌فرض‌ها برمی‌گردند.'), "reboot": False},
]


def run_repair(step_ids=None, on_step=None):
    """مراحل تعمیر انتخاب‌شده را یکی‌یکی اجرا می‌کند.

    خروجی: لیستی از `(title, ok, output)` و اینکه آیا ری‌استارت لازم است.
    """
    selected = [s for s in REPAIR_STEPS if not step_ids or s["id"] in step_ids]
    results, needs_reboot = [], False
    for step in selected:
        if on_step:
            on_step(step["title"])
        code, out = run(step["cmd"], timeout=60)
        ok = code == 0
        if ok and step["reboot"]:
            needs_reboot = True
        results.append((step["title"], ok, (out or "").strip()))
        time.sleep(0.15)
    return results, needs_reboot
