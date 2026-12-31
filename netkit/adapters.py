#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""کارت‌های شبکه: اطلاعات کامل، IP ثابت/DHCP، MTU، MAC، IPv6، release/renew."""

from i18n import tr

import ipaddress
import random
import re
import socket

from .runner import IS_WINDOWS, as_rows, ps_json, ps_object, run, run_ps

#: همه‌ی پرس‌وجوهای لازم برای ساختن نمای کامل کارت‌های شبکه، در یک اسکریپت.
_ADAPTER_BUNDLE_SCRIPT = """
[ordered]@{
  nics   = @(Get-NetAdapter | Select-Object Name,InterfaceDescription,InterfaceIndex,Status,MacAddress,LinkSpeed,MediaType,Virtual)
  ipv4   = @(Get-NetIPAddress -AddressFamily IPv4 | Select-Object InterfaceIndex,IPAddress,PrefixLength,PrefixOrigin)
  ipv6   = @(Get-NetIPAddress -AddressFamily IPv6 | Select-Object InterfaceIndex,IPAddress,PrefixLength)
  routes = @(Get-NetRoute -DestinationPrefix '0.0.0.0/0' | Select-Object InterfaceIndex,NextHop,RouteMetric)
  dns    = @(Get-DnsClientServerAddress -AddressFamily IPv4 | Select-Object InterfaceIndex,ServerAddresses)
  iface  = @(Get-NetIPInterface -AddressFamily IPv4 | Select-Object InterfaceIndex,NlMtu,Dhcp,InterfaceMetric)
}
"""

#: شناسه‌ی کامپوننت درایور IPv6 در ویندوز (برای بستن/بازکردن IPv6 روی یک کارت).
IPV6_COMPONENT_ID = "ms_tcpip6"

_MAC_REGISTRY_ROOT = r"HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}"


# ---------------------------------------------------------------------------
# خواندن اطلاعات
# ---------------------------------------------------------------------------

def _index_by(rows, key):
    """چند ردیف را بر اساس یک کلید (معمولاً InterfaceIndex) گروه‌بندی می‌کند."""
    out = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        k = row.get(key)
        if k is None:
            continue
        out.setdefault(k, []).append(row)
    return out


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return [v for v in value if v not in (None, "")]
    return [value]


def _prefix_to_mask(prefix_len):
    try:
        net = ipaddress.IPv4Network(f"0.0.0.0/{int(prefix_len)}", strict=False)
        return str(net.netmask)
    except Exception:
        return ""


def mask_to_prefix(mask):
    try:
        return ipaddress.IPv4Network(f"0.0.0.0/{mask}", strict=False).prefixlen
    except Exception:
        return 24


def _classify(name, description, media_type, virtual):
    """دسته‌ی خوانا برای کارت شبکه — تعیین‌کننده‌ی آیکون و رنگ در UI."""
    blob = f"{name} {description}".lower()
    if any(w in blob for w in ("wi-fi", "wifi", "wlan", "wireless", "802.11")):
        return "wifi"
    if any(w in blob for w in ("bluetooth", "pan")):
        return "bluetooth"
    if any(w in blob for w in ("vpn", "tap-", "tun", "wireguard", "openvpn", "wintun", "tailscale", "zerotier")):
        return "vpn"
    if any(w in blob for w in ("vethernet", "hyper-v", "vmware", "virtualbox", "wsl", "loopback", "docker")):
        return "virtual"
    if virtual:
        return "virtual"
    if "ethernet" in blob or "gbe" in blob or "realtek" in blob or "intel" in blob:
        return "ethernet"
    return "other"


def list_adapters(include_down=True):
    """همه‌ی کارت‌های شبکه با پیکربندی کاملشان.

    هر آیتم: name, index, description, status, mac, speed, kind, mtu, dhcp,
    ipv4, mask, prefix, gateway, dns, ipv6, metric, up.
    """
    if not IS_WINDOWS:
        return _list_adapters_psutil()

    # هر پنج پرس‌وجو در یک اجرای PowerShell — پنج اجرای جدا حدود ۶ ثانیه طول
    # می‌کشید (تقریباً همه‌اش هزینه‌ی بالاآمدن خود پروسه)، این نسخه حدود ۱.۵ ثانیه.
    bundle = ps_object(_ADAPTER_BUNDLE_SCRIPT, timeout=40)
    nics = as_rows(bundle.get("nics"))
    if not nics:
        return _list_adapters_psutil()

    ipv4 = _index_by(as_rows(bundle.get("ipv4")), "InterfaceIndex")
    ipv6 = _index_by(as_rows(bundle.get("ipv6")), "InterfaceIndex")
    routes = _index_by(as_rows(bundle.get("routes")), "InterfaceIndex")
    dns_rows = _index_by(as_rows(bundle.get("dns")), "InterfaceIndex")
    iface_rows = _index_by(as_rows(bundle.get("iface")), "InterfaceIndex")

    adapters = []
    for nic in nics:
        idx = nic.get("InterfaceIndex")
        v4 = ipv4.get(idx, [])
        primary = v4[0] if v4 else {}
        iface = (iface_rows.get(idx) or [{}])[0]
        route = (routes.get(idx) or [{}])[0]
        dns_row = (dns_rows.get(idx) or [{}])[0]
        status = str(nic.get("Status") or "")
        prefix = primary.get("PrefixLength")

        # `Dhcp` در PowerShell یک enum است که در JSON گاهی 1/2 و گاهی
        # 'Enabled'/'Disabled' سریالایز می‌شود — هر دو حالت را می‌پذیریم.
        dhcp_raw = iface.get("Dhcp")
        dhcp = str(dhcp_raw).lower() in ("1", "enabled", "true")

        adapters.append({
            "name": nic.get("Name") or "",
            "index": idx,
            "description": nic.get("InterfaceDescription") or "",
            "status": status,
            "up": status.lower() == "up",
            "mac": (nic.get("MacAddress") or "").replace("-", ":"),
            "speed": nic.get("LinkSpeed") or "",
            "kind": _classify(nic.get("Name") or "", nic.get("InterfaceDescription") or "",
                              nic.get("MediaType") or "", bool(nic.get("Virtual"))),
            "mtu": iface.get("NlMtu") or 0,
            "metric": iface.get("InterfaceMetric") or 0,
            "dhcp": dhcp,
            "ipv4": primary.get("IPAddress") or "",
            "prefix": prefix or 0,
            "mask": _prefix_to_mask(prefix) if prefix else "",
            "gateway": route.get("NextHop") or "",
            "dns": _as_list(dns_row.get("ServerAddresses")),
            "ipv6": [r.get("IPAddress") for r in ipv6.get(idx, []) if r.get("IPAddress")],
        })

    if not include_down:
        adapters = [a for a in adapters if a["up"]]
    adapters.sort(key=lambda a: (not a["up"], not a["ipv4"], a["name"].lower()))
    return adapters


def _list_adapters_psutil():
    """مسیر جایگزین وقتی PowerShell/ویندوز در دسترس نیست — اطلاعات پایه."""
    try:
        import psutil
    except ImportError:
        return []
    out = []
    addrs = psutil.net_if_addrs()
    stats = psutil.net_if_stats()
    for name, entries in addrs.items():
        st = stats.get(name)
        ip4 = next((e for e in entries if e.family == socket.AF_INET), None)
        mac = next((e.address for e in entries if getattr(e, "family", None) == getattr(psutil, "AF_LINK", -1)), "")
        out.append({
            "name": name, "index": None, "description": name,
            "status": "Up" if (st and st.isup) else "Down", "up": bool(st and st.isup),
            "mac": (mac or "").replace("-", ":"),
            "speed": f"{st.speed} Mbps" if st and st.speed else "",
            "kind": _classify(name, name, "", False),
            "mtu": st.mtu if st else 0, "metric": 0, "dhcp": False,
            "ipv4": ip4.address if ip4 else "", "prefix": 0,
            "mask": ip4.netmask if ip4 else "", "gateway": "", "dns": [],
            "ipv6": [e.address for e in entries if e.family == socket.AF_INET6],
        })
    return out


def get_adapter(name):
    for a in list_adapters():
        if a["name"] == name:
            return a
    return None


def adapter_names(only_up=True):
    return [a["name"] for a in list_adapters(include_down=not only_up)]


def io_counters(name=None):
    """بایت/بسته‌های ارسالی و دریافتی — پایه‌ی نمودار پهنای باند زنده."""
    try:
        import psutil
        counters = psutil.net_io_counters(pernic=True)
    except Exception:
        return {}
    if name:
        c = counters.get(name)
        if not c:
            return {}
        return {"sent": c.bytes_sent, "recv": c.bytes_recv,
                "packets_sent": c.packets_sent, "packets_recv": c.packets_recv,
                "errin": c.errin, "errout": c.errout, "dropin": c.dropin, "dropout": c.dropout}
    return {n: {"sent": c.bytes_sent, "recv": c.bytes_recv} for n, c in counters.items()}


# ---------------------------------------------------------------------------
# اعتبارسنجی ورودی‌ها (پیش از هر تغییر واقعی روی سیستم)
# ---------------------------------------------------------------------------

def validate_ipv4(value):
    try:
        ipaddress.IPv4Address(value.strip())
        return True
    except Exception:
        return False


def validate_mask(value):
    try:
        ipaddress.IPv4Network(f"0.0.0.0/{value.strip()}", strict=False)
        return True
    except Exception:
        return False


def validate_static_config(ip, mask, gateway):
    """پیکربندی IP ثابت را پیش از اعمال بررسی می‌کند.

    برمی‌گرداند: `(ok, message)`. جدا از UI نگه داشته شده تا هم دیالوگ و هم
    اعمالِ پروفایل از یک منطق واحد استفاده کنند.
    """
    if not validate_ipv4(ip):
        return False, tr('آدرس IP معتبر نیست.')
    if not validate_mask(mask):
        return False, tr('Subnet mask معتبر نیست.')
    if gateway:
        if not validate_ipv4(gateway):
            return False, tr('آدرس Gateway معتبر نیست.')
        try:
            net = ipaddress.IPv4Network(f"{ip}/{mask}", strict=False)
            if ipaddress.IPv4Address(gateway) not in net:
                return False, tr('Gateway در همان زیرشبکه‌ی IP نیست.')
        except Exception:
            return False, tr('ترکیب IP و mask معتبر نیست.')
    return True, ""


# ---------------------------------------------------------------------------
# تغییر پیکربندی
# ---------------------------------------------------------------------------

def set_static_ip(name, ip, mask, gateway="", metric=None):
    """IP ثابت را روی کارت شبکه می‌نشاند. خروجی: `(ok, message)`."""
    ok, msg = validate_static_config(ip, mask, gateway)
    if not ok:
        return False, msg
    cmd = f'netsh interface ip set address name="{name}" static {ip} {mask}'
    if gateway:
        cmd += f" {gateway}"
        cmd += f" {int(metric)}" if metric else " 1"
    code, out = run(cmd, timeout=20)
    if code == 0:
        return True, tr('IP ثابت اعمال شد.')
    return False, out.strip() or tr('اعمال IP ثابت ناموفق بود (به دسترسی ادمین نیاز دارد).')


def set_dhcp(name, also_dns=True):
    """کارت را به گرفتن خودکار IP (و اختیاری DNS) از DHCP برمی‌گرداند."""
    code, out = run(f'netsh interface ip set address name="{name}" source=dhcp', timeout=20)
    if code != 0:
        return False, out.strip() or tr('بازگرداندن به DHCP ناموفق بود.')
    if also_dns:
        run(f'netsh interface ip set dns name="{name}" source=dhcp', timeout=20)
    return True, tr('کارت شبکه روی DHCP تنظیم شد.')


def set_dns_servers(name, servers):
    """لیست سرورهای DNS را روی کارت می‌نشاند (خالی = DHCP)."""
    servers = [s for s in servers if validate_ipv4(s)]
    if not servers:
        code, out = run(f'netsh interface ip set dns name="{name}" source=dhcp', timeout=20)
        return code == 0, out.strip() or tr('DNS روی خودکار تنظیم شد.')
    code, out = run(f'netsh interface ip set dns name="{name}" static {servers[0]} primary', timeout=20)
    if code != 0:
        return False, out.strip() or tr('تنظیم DNS ناموفق بود.')
    for i, srv in enumerate(servers[1:], start=2):
        run(f'netsh interface ip add dns name="{name}" {srv} index={i}', timeout=15)
    return True, tr('سرورهای DNS اعمال شدند.')


def set_enabled(name, enabled):
    """کارت شبکه را فعال/غیرفعال می‌کند (معادل Disable در Network Connections)."""
    state = "enabled" if enabled else "disabled"
    code, out = run(f'netsh interface set interface name="{name}" admin={state}', timeout=20)
    if code == 0:
        return True, (tr('کارت شبکه فعال شد.') if enabled else tr('کارت شبکه غیرفعال شد.'))
    return False, out.strip() or tr('تغییر وضعیت کارت ناموفق بود (دسترسی ادمین لازم است).')


def restart_adapter(name):
    """کارت را خاموش و دوباره روشن می‌کند — سریع‌ترین راه رفعِ اتصال گیرکرده."""
    code, out = run_ps(f'Restart-NetAdapter -Name "{name}" -Confirm:$false', timeout=45)
    if code == 0:
        return True, tr('کارت شبکه ری‌استارت شد.')
    ok, _ = set_enabled(name, False)
    if ok:
        set_enabled(name, True)
        return True, tr('کارت شبکه ری‌استارت شد.')
    return False, out.strip() or tr('ری‌استارت کارت ناموفق بود.')


def set_mtu(name, mtu):
    """MTU کارت را تغییر می‌دهد (۵۷۶ تا ۹۰۰۰)."""
    try:
        mtu = int(mtu)
    except (TypeError, ValueError):
        return False, tr('مقدار MTU عددی نیست.')
    if not 576 <= mtu <= 9000:
        return False, tr('MTU باید بین ۵۷۶ و ۹۰۰۰ باشد.')
    code, out = run(
        f'netsh interface ipv4 set subinterface "{name}" mtu={mtu} store=persistent', timeout=20)
    if code == 0:
        return True, tr('MTU روی {} تنظیم شد.').format(mtu)
    return False, out.strip() or tr('تغییر MTU ناموفق بود.')


def discover_optimal_mtu(host="8.8.8.8", progress=None):
    """بزرگ‌ترین MTU بدون قطعه‌قطعه‌شدن را با جست‌وجوی دودویی پیدا می‌کند.

    منطق: `ping -f -l N` بسته‌ی بدون‌تکه با payload برابر N می‌فرستد. بزرگ‌ترین
    N که پاسخ می‌گیرد + ۲۸ بایت سرآیند IP/ICMP = MTU مسیر.
    """
    low, high, best = 1200, 1500, 0
    while low <= high:
        mid = (low + high) // 2
        payload = mid - 28
        if progress:
            progress(mid)
        code, out = run(f"ping -f -l {payload} -n 1 -w 1500 {host}", timeout=8)
        blocked = ("needs to be fragmented" in out.lower()
                   or "fragmented" in out.lower()
                   or "قطعه" in out)
        if code == 0 and not blocked:
            best = mid
            low = mid + 1
        else:
            high = mid - 1
    return best or 1500


def set_ipv6_enabled(name, enabled):
    """پشته‌ی IPv6 را روی یک کارت خاص فعال/غیرفعال می‌کند."""
    verb = "Enable" if enabled else "Disable"
    code, out = run_ps(
        f'{verb}-NetAdapterBinding -Name "{name}" -ComponentID {IPV6_COMPONENT_ID} -Confirm:$false', timeout=30)
    if code == 0:
        return True, (tr('IPv6 فعال شد.') if enabled else tr('IPv6 غیرفعال شد.'))
    return False, out.strip() or tr('تغییر وضعیت IPv6 ناموفق بود.')


def is_ipv6_enabled(name):
    rows = ps_json(
        f'Get-NetAdapterBinding -Name "{name}" -ComponentID {IPV6_COMPONENT_ID} | Select-Object Enabled')
    if not rows:
        return True
    return bool(rows[0].get("Enabled"))


def release_ip(adapter=None):
    target = f' "{adapter}"' if adapter else ""
    code, out = run(f"ipconfig /release{target}", timeout=30)
    return code == 0, out.strip()


def renew_ip(adapter=None):
    target = f' "{adapter}"' if adapter else ""
    code, out = run(f"ipconfig /renew{target}", timeout=60)
    return code == 0, out.strip()


# ---------------------------------------------------------------------------
# MAC
# ---------------------------------------------------------------------------

def random_mac(locally_administered=True):
    """یک MAC تصادفی معتبر می‌سازد.

    بیت دوم بایت اول را ۱ و بیت اول را ۰ می‌کنیم: یعنی «locally administered»
    و «unicast» — این همان چیزی است که ویندوز از یک MAC دستی قبول می‌کند.
    """
    first = random.randint(0, 255)
    if locally_administered:
        first = (first | 0b00000010) & 0b11111110
    octets = [first] + [random.randint(0, 255) for _ in range(5)]
    return ":".join(f"{o:02X}" for o in octets)


def normalize_mac(mac):
    digits = re.sub(r"[^0-9A-Fa-f]", "", mac or "")
    if len(digits) != 12:
        return ""
    return digits.upper()


def set_mac(name, mac):
    """MAC کارت شبکه را از راه رجیستری عوض می‌کند و کارت را ری‌استارت می‌کند."""
    clean = normalize_mac(mac)
    if not clean:
        return False, tr('قالب MAC معتبر نیست (۱۲ رقم هگز).')
    if int(clean[1], 16) % 2 == 1:
        return False, tr('این MAC چندپخشی (multicast) است و ویندوز قبولش نمی‌کند.')
    key = _find_adapter_registry_key(name)
    if not key:
        return False, tr('کلید رجیستری این کارت پیدا نشد.')
    code, out = run_ps(
        f'Set-ItemProperty -Path "{key}" -Name NetworkAddress -Value "{clean}" -Type String -Force', timeout=20)
    if code != 0:
        return False, out.strip() or tr('نوشتن در رجیستری ناموفق بود (دسترسی ادمین لازم است).')
    ok, msg = restart_adapter(name)
    return ok, (tr('MAC تغییر کرد و کارت ری‌استارت شد.') if ok else tr('MAC نوشته شد ولی {}').format(msg))


def reset_mac(name):
    """MAC کارخانه‌ای را برمی‌گرداند (مقدار دستی را از رجیستری حذف می‌کند)."""
    key = _find_adapter_registry_key(name)
    if not key:
        return False, tr('کلید رجیستری این کارت پیدا نشد.')
    run_ps(f'Remove-ItemProperty -Path "{key}" -Name NetworkAddress -ErrorAction SilentlyContinue', timeout=20)
    ok, msg = restart_adapter(name)
    return ok, (tr('MAC به مقدار کارخانه برگشت.') if ok else msg)


def _find_adapter_registry_key(name):
    """کلید رجیستری کلاس درایور مربوط به یک کارت شبکه را پیدا می‌کند.

    ویندوز کارت‌ها را زیر شاخه‌های عددی 0000..00NN نگه می‌دارد و تنها راه
    تطبیق، برابری `NetCfgInstanceId` با GUID همان کارت است.
    """
    rows = ps_json(f'Get-NetAdapter -Name "{name}" | Select-Object InterfaceGuid')
    if not rows:
        return ""
    guid = rows[0].get("InterfaceGuid") or ""
    if not guid:
        return ""
    found = ps_json(
        f'Get-ChildItem "{_MAC_REGISTRY_ROOT}" | Where-Object {{ '
        f'(Get-ItemProperty $_.PSPath -Name NetCfgInstanceId -ErrorAction SilentlyContinue).NetCfgInstanceId '
        f'-eq "{guid}" }} | Select-Object -First 1 -Property PSPath'
    )
    if not found:
        return ""
    ps_path = found[0].get("PSPath") or ""
    # PSPath به شکل 'Microsoft.PowerShell.Core\Registry::HKEY_LOCAL_MACHINE\...' است.
    return ps_path.split("::", 1)[-1] if "::" in ps_path else ps_path


def get_public_ip(timeout=6):
    """IP عمومی فعلی — چند ارائه‌دهنده پشت سر هم تا یکی جواب دهد."""
    import urllib.request
    for url in ("https://api.ipify.org", "https://ifconfig.me/ip", "https://icanhazip.com"):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as resp:
                ip = resp.read().decode("utf-8", "replace").strip()
                if validate_ipv4(ip) or ":" in ip:
                    return ip
        except Exception:
            continue
    return ""


__all__ = [
    "list_adapters", "get_adapter", "adapter_names", "io_counters",
    "validate_ipv4", "validate_mask", "validate_static_config", "mask_to_prefix",
    "set_static_ip", "set_dhcp", "set_dns_servers", "set_enabled", "restart_adapter",
    "set_mtu", "discover_optimal_mtu", "set_ipv6_enabled", "is_ipv6_enabled",
    "release_ip", "renew_ip", "random_mac", "normalize_mac", "set_mac", "reset_mac",
    "get_public_ip",
]
