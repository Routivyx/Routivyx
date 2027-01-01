#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""فایروال ویندوز، فایل hosts و پراکسی سیستم."""

from i18n import tr

import os
import re
import shutil

from .runner import IS_WINDOWS, ps_json, run, run_ps

# ---------------------------------------------------------------------------
# فایروال
# ---------------------------------------------------------------------------

PROFILES = ("Domain", "Private", "Public")


def firewall_state():
    """وضعیت روشن/خاموش بودن سه پروفایل فایروال."""
    rows = ps_json("Get-NetFirewallProfile | Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction")
    state = {}
    for row in rows:
        name = str(row.get("Name") or "")
        state[name] = {
            "enabled": str(row.get("Enabled")).lower() in ("1", "true"),
            "inbound": str(row.get("DefaultInboundAction") or ""),
            "outbound": str(row.get("DefaultOutboundAction") or ""),
        }
    return state


def set_firewall_profile(profile, enabled):
    """یک پروفایل فایروال را روشن/خاموش می‌کند."""
    value = "True" if enabled else "False"
    code, out = run_ps(f"Set-NetFirewallProfile -Profile {profile} -Enabled {value}", timeout=25)
    if code == 0:
        return True, tr('فایروال {} {} شد.').format(profile, tr('روشن') if enabled else tr('خاموش'))
    return False, out.strip() or tr('تغییر وضعیت فایروال ناموفق بود (دسترسی ادمین لازم است).')


def list_rules(direction=None, enabled_only=False, limit=600):
    """قوانین فایروال. هر آیتم: display, name, direction, action, enabled, profile, group.

    عمداً فیلترهای پورت/برنامه را اینجا نمی‌گیریم: پیوستِ آن‌ها به هر قانون،
    زمان اجرا را از چند ثانیه به چند ده ثانیه می‌برد. جزئیات هر قانون فقط
    وقتی کاربر رویش کلیک کرد با `rule_details()` گرفته می‌شود.
    """
    if not IS_WINDOWS:
        return []
    filters = []
    if direction in ("Inbound", "Outbound"):
        filters.append(f"-Direction {direction}")
    if enabled_only:
        filters.append("-Enabled True")
    flag = " ".join(filters)
    rows = ps_json(
        f"Get-NetFirewallRule {flag} | Select-Object -First {int(limit)} "
        "DisplayName,Name,Direction,Action,Enabled,Profile,DisplayGroup",
        timeout=60,
    )
    rules = []
    for row in rows:
        rules.append({
            "display": row.get("DisplayName") or row.get("Name") or "",
            "name": row.get("Name") or "",
            "direction": _enum_name(row.get("Direction"), {1: "Inbound", 2: "Outbound"}),
            "action": _enum_name(row.get("Action"), {2: "Allow", 4: "Block"}),
            "enabled": str(row.get("Enabled")).lower() in ("1", "true"),
            "profile": _profile_name(row.get("Profile")),
            "group": row.get("DisplayGroup") or "",
        })
    rules.sort(key=lambda r: (not r["enabled"], r["display"].lower()))
    return rules


def _enum_name(value, mapping):
    """enum های PowerShell گاهی عدد و گاهی رشته سریالایز می‌شوند."""
    if isinstance(value, int):
        return mapping.get(value, str(value))
    return str(value or "")


def _profile_name(value):
    if isinstance(value, str):
        return value
    if not isinstance(value, int):
        return "Any"
    if value == 0:
        return "Any"
    names = [n for bit, n in ((1, "Domain"), (2, "Private"), (4, "Public")) if value & bit]
    return ", ".join(names) or "Any"


def rule_details(name):
    """پورت‌ها، پروتکل و مسیر برنامه‌ی یک قانون مشخص."""
    ports = ps_json(
        f'Get-NetFirewallRule -Name "{name}" | Get-NetFirewallPortFilter | '
        "Select-Object Protocol,LocalPort,RemotePort", timeout=25)
    apps = ps_json(
        f'Get-NetFirewallRule -Name "{name}" | Get-NetFirewallApplicationFilter | '
        "Select-Object Program", timeout=25)
    addrs = ps_json(
        f'Get-NetFirewallRule -Name "{name}" | Get-NetFirewallAddressFilter | '
        "Select-Object LocalAddress,RemoteAddress", timeout=25)
    port = ports[0] if ports else {}
    return {
        "protocol": str(port.get("Protocol") or "Any"),
        "local_port": _join(port.get("LocalPort")),
        "remote_port": _join(port.get("RemotePort")),
        "program": (apps[0].get("Program") if apps else "") or "Any",
        "local_address": _join(addrs[0].get("LocalAddress")) if addrs else "Any",
        "remote_address": _join(addrs[0].get("RemoteAddress")) if addrs else "Any",
    }


def _join(value):
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return str(value or "Any")


def set_rule_enabled(name, enabled):
    verb = "Enable" if enabled else "Disable"
    code, out = run_ps(f'{verb}-NetFirewallRule -Name "{name}"', timeout=25)
    if code == 0:
        return True, tr('قانون ') + (tr('فعال') if enabled else tr('غیرفعال')) + tr(' شد.')
    return False, out.strip() or tr('تغییر قانون ناموفق بود (دسترسی ادمین لازم است).')


def delete_rule(name):
    code, out = run_ps(f'Remove-NetFirewallRule -Name "{name}" -Confirm:$false', timeout=25)
    return code == 0, out.strip() or tr('قانون حذف شد.')


def add_rule(display_name, direction="Inbound", action="Allow", protocol="TCP",
             local_port="", program="", profile="Any"):
    """قانون تازه می‌سازد — میان‌بر رایج: «پورت ۳۰۰۰ برنامه‌ام را باز کن»."""
    if not display_name.strip():
        return False, tr('نام قانون خالی است.')
    parts = [
        f'New-NetFirewallRule -DisplayName "{display_name}"',
        f"-Direction {direction}", f"-Action {action}", f"-Profile {profile}",
    ]
    if program:
        parts.append(f'-Program "{program}"')
    elif protocol in ("TCP", "UDP"):
        parts.append(f"-Protocol {protocol}")
        if local_port:
            parts.append(f"-LocalPort {local_port}")
    code, out = run_ps(" ".join(parts), timeout=30)
    if code == 0:
        return True, tr('قانون ساخته شد.')
    return False, out.strip() or tr('ساخت قانون ناموفق بود (دسترسی ادمین لازم است).')


def reset_firewall():
    code, out = run("netsh advfirewall reset", timeout=30)
    return code == 0, out.strip() or tr('فایروال به تنظیمات پیش‌فرض برگشت.')


# ---------------------------------------------------------------------------
# فایل hosts
# ---------------------------------------------------------------------------

def hosts_path():
    root = os.environ.get("SystemRoot", r"C:\Windows") if IS_WINDOWS else "/"
    if IS_WINDOWS:
        return os.path.join(root, "System32", "drivers", "etc", "hosts")
    return "/etc/hosts"


_HOSTS_LINE = re.compile(r"^(?P<off>#\s*)?(?P<ip>[0-9a-fA-F:.]+)\s+(?P<names>[^#]+?)(?:\s*#\s*(?P<comment>.*))?$")


def read_hosts():
    """فایل hosts را به ورودی‌های ساخت‌یافته تبدیل می‌کند.

    ورودی‌های «غیرفعال» (کامنت‌شده با `#`) هم خوانده می‌شوند تا کاربر بتواند
    بدون پاک‌کردن، یک قانون را موقتاً خاموش/روشن کند — همان الگویی که همه
    دستی با گذاشتن `#` انجام می‌دهند.
    """
    try:
        with open(hosts_path(), "r", encoding="utf-8", errors="replace") as fh:
            raw = fh.read()
    except OSError:
        return [], ""
    entries = []
    for number, line in enumerate(raw.split("\n")):
        stripped = line.strip()
        if not stripped:
            continue
        m = _HOSTS_LINE.match(stripped)
        if not m:
            continue
        ip = m.group("ip")
        if not re.match(r"^(\d{1,3}\.){3}\d{1,3}$|^[0-9a-fA-F:]+:[0-9a-fA-F:]*$", ip):
            continue
        names = m.group("names").split()
        if not names:
            continue
        entries.append({
            "line": number,
            "enabled": m.group("off") is None,
            "ip": ip,
            "hosts": names,
            "comment": (m.group("comment") or "").strip(),
        })
    return entries, raw


def write_hosts(entries, preserve_header=True):
    """ورودی‌ها را دوباره می‌نویسد. پیش از هر نوشتن، نسخه‌ی پشتیبان می‌گیرد."""
    backup_hosts()
    header = []
    if preserve_header:
        _, raw = read_hosts()
        for line in raw.split("\n"):
            stripped = line.strip()
            if stripped.startswith("#") and not _HOSTS_LINE.match(stripped):
                header.append(line.rstrip())
            elif stripped:
                break
    lines = header + [""] if header else []
    lines.append("# --- مدیریت‌شده توسط Routivyx ---")
    for entry in entries:
        prefix = "" if entry.get("enabled", True) else "# "
        names = " ".join(entry.get("hosts") or [])
        comment = f"  # {entry['comment']}" if entry.get("comment") else ""
        lines.append(f"{prefix}{entry['ip']}\t{names}{comment}")
    body = "\n".join(lines) + "\n"
    try:
        with open(hosts_path(), "w", encoding="utf-8") as fh:
            fh.write(body)
        flush_dns_cache()
        return True, tr('فایل hosts ذخیره شد.')
    except PermissionError:
        return False, tr('اجازه‌ی نوشتن نیست — برنامه را با دسترسی ادمین اجرا کنید.')
    except OSError as exc:
        return False, tr('نوشتن ناموفق بود: {}').format(exc)


def backup_hosts():
    src = hosts_path()
    dst = os.path.join(os.path.dirname(src), "hosts.aidns.bak")
    try:
        if os.path.exists(src):
            shutil.copy2(src, dst)
            return True, dst
    except OSError:
        pass
    return False, ""


def restore_hosts():
    src = os.path.join(os.path.dirname(hosts_path()), "hosts.aidns.bak")
    if not os.path.exists(src):
        return False, tr('نسخه‌ی پشتیبانی وجود ندارد.')
    try:
        shutil.copy2(src, hosts_path())
        flush_dns_cache()
        return True, tr('فایل hosts از نسخه‌ی پشتیبان بازگردانی شد.')
    except OSError as exc:
        return False, tr('بازگردانی ناموفق بود: {}').format(exc)


def flush_dns_cache():
    code, out = run("ipconfig /flushdns", timeout=15)
    return code == 0, out.strip()


# ---------------------------------------------------------------------------
# پراکسی سیستم
# ---------------------------------------------------------------------------

_PROXY_KEY = r"HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings"


def get_proxy():
    """پراکسی فعلی سیستم (WinINET): enabled, server, bypass, pac."""
    rows = ps_json(
        f'Get-ItemProperty -Path "{_PROXY_KEY}" | '
        "Select-Object ProxyEnable,ProxyServer,ProxyOverride,AutoConfigURL")
    if not rows:
        return {"enabled": False, "server": "", "bypass": "", "pac": ""}
    row = rows[0]
    return {
        "enabled": str(row.get("ProxyEnable") or "0") in ("1", "True", "true"),
        "server": row.get("ProxyServer") or "",
        "bypass": row.get("ProxyOverride") or "",
        "pac": row.get("AutoConfigURL") or "",
    }


def set_proxy(server, bypass="<local>"):
    """پراکسی دستی را روشن می‌کند. `server` مثل `127.0.0.1:8080`."""
    if not re.match(r"^[^\s:]+:\d{1,5}$", server.strip()):
        return False, tr('قالب درست: host:port — مثلاً 127.0.0.1:8080')
    script = (
        f'Set-ItemProperty -Path "{_PROXY_KEY}" -Name ProxyServer -Value "{server.strip()}"; '
        f'Set-ItemProperty -Path "{_PROXY_KEY}" -Name ProxyOverride -Value "{bypass}"; '
        f'Set-ItemProperty -Path "{_PROXY_KEY}" -Name ProxyEnable -Value 1'
    )
    code, out = run_ps(script, timeout=20)
    _refresh_wininet()
    return (code == 0), (out.strip() or tr('پراکسی سیستم فعال شد.'))


def disable_proxy():
    script = (
        f'Set-ItemProperty -Path "{_PROXY_KEY}" -Name ProxyEnable -Value 0; '
        f'Remove-ItemProperty -Path "{_PROXY_KEY}" -Name AutoConfigURL -ErrorAction SilentlyContinue'
    )
    code, out = run_ps(script, timeout=20)
    _refresh_wininet()
    return (code == 0), (out.strip() or tr('پراکسی سیستم غیرفعال شد.'))


def set_pac(url):
    if not url.lower().startswith(("http://", "https://", "file://")):
        return False, tr('آدرس PAC باید با http:// یا https:// شروع شود.')
    code, out = run_ps(
        f'Set-ItemProperty -Path "{_PROXY_KEY}" -Name AutoConfigURL -Value "{url}"', timeout=20)
    _refresh_wininet()
    return (code == 0), (out.strip() or tr('اسکریپت PAC تنظیم شد.'))


def _refresh_wininet():
    """به ویندوز می‌گوید تنظیمات پراکسی عوض شده — بدون این، برنامه‌های باز
    (مرورگر، ابزارهای CLI) تا ری‌استارت، تنظیمات قدیمی را می‌بینند."""
    if not IS_WINDOWS:
        return
    try:
        import ctypes
        internet_option_settings_changed, internet_option_refresh = 39, 37
        wininet = ctypes.windll.Wininet
        wininet.InternetSetOptionW(0, internet_option_settings_changed, 0, 0)
        wininet.InternetSetOptionW(0, internet_option_refresh, 0, 0)
    except Exception:
        pass
