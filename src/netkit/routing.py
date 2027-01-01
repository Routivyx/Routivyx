#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""جدول مسیریابی و جدول ARP (همسایه‌های لایه‌ی ۲)."""

from i18n import tr

import ipaddress
import re

from .runner import IS_WINDOWS, ps_json, run, run_ps


# ---------------------------------------------------------------------------
# جدول مسیریابی
# ---------------------------------------------------------------------------

def list_routes(family="IPv4"):
    """مسیرهای فعال. هر آیتم: destination, prefix, gateway, metric, interface, index, persistent, protocol."""
    if not IS_WINDOWS:
        return []
    rows = ps_json(
        f"Get-NetRoute -AddressFamily {family} | Select-Object DestinationPrefix,NextHop,RouteMetric,"
        "InterfaceIndex,InterfaceAlias,Protocol,Store",
        timeout=20,
    )
    routes = []
    for row in rows:
        prefix = row.get("DestinationPrefix") or ""
        dest, _, plen = prefix.partition("/")
        routes.append({
            "prefix": prefix,
            "destination": dest,
            "prefix_len": int(plen) if plen.isdigit() else 0,
            "mask": _prefix_to_mask(plen) if family == "IPv4" else "",
            "gateway": row.get("NextHop") or "",
            "metric": row.get("RouteMetric") or 0,
            "index": row.get("InterfaceIndex"),
            "interface": row.get("InterfaceAlias") or "",
            "protocol": str(row.get("Protocol") or ""),
            "persistent": str(row.get("Store") or "").lower() in ("1", "persistentstore"),
        })
    routes.sort(key=lambda r: (r["prefix_len"], r["metric"]))
    return routes


def _prefix_to_mask(plen):
    try:
        return str(ipaddress.IPv4Network(f"0.0.0.0/{int(plen)}", strict=False).netmask)
    except Exception:
        return ""


def default_gateways():
    return [r for r in list_routes() if r["prefix"] in ("0.0.0.0/0", "::/0")]


def add_route(destination, mask, gateway, metric=1, persistent=True, interface_index=None):
    """یک مسیر ثابت اضافه می‌کند. خروجی: `(ok, message)`.

    مثال کاربردی: فرستادن فقط ترافیک یک زیرشبکه از مسیر VPN، بدون اینکه کل
    اینترنت از VPN رد شود.
    """
    try:
        ipaddress.IPv4Address(destination)
        ipaddress.IPv4Network(f"{destination}/{mask}", strict=False)
        if gateway:
            ipaddress.IPv4Address(gateway)
    except Exception:
        return False, tr('مقصد، ماسک یا gateway معتبر نیست.')
    cmd = "route "
    if persistent:
        cmd += "-p "
    cmd += f"add {destination} mask {mask} {gateway} metric {int(metric)}"
    if interface_index:
        cmd += f" if {int(interface_index)}"
    code, out = run(cmd, timeout=20)
    if code == 0 and "failed" not in out.lower():
        return True, tr('مسیر اضافه شد.')
    return False, out.strip() or tr('افزودن مسیر ناموفق بود (دسترسی ادمین لازم است).')


def delete_route(destination, mask=None, gateway=None):
    cmd = f"route delete {destination}"
    if mask:
        cmd += f" mask {mask}"
    if gateway:
        cmd += f" {gateway}"
    code, out = run(cmd, timeout=20)
    if code == 0 and "failed" not in out.lower():
        return True, tr('مسیر حذف شد.')
    return False, out.strip() or tr('حذف مسیر ناموفق بود.')


def route_print():
    code, out = run("route print", timeout=20)
    return out if code == 0 else out


# ---------------------------------------------------------------------------
# ARP / همسایه‌ها
# ---------------------------------------------------------------------------

def list_arp():
    """جدول ARP. هر آیتم: ip, mac, state, interface, index."""
    if not IS_WINDOWS:
        return []
    rows = ps_json(
        "Get-NetNeighbor -AddressFamily IPv4 | Select-Object IPAddress,LinkLayerAddress,State,"
        "InterfaceIndex,InterfaceAlias",
        timeout=20,
    )
    if rows:
        entries = []
        for row in rows:
            mac = (row.get("LinkLayerAddress") or "").replace("-", ":").upper()
            entries.append({
                "ip": row.get("IPAddress") or "",
                "mac": mac,
                "state": str(row.get("State") or ""),
                "interface": row.get("InterfaceAlias") or "",
                "index": row.get("InterfaceIndex"),
                "vendor": vendor_for_mac(mac),
            })
        entries.sort(key=_ip_sort_key)
        return entries
    return _list_arp_text()


def _list_arp_text():
    """مسیر جایگزین: تجزیه‌ی `arp -a` وقتی سیم‌دلت در دسترس نیست."""
    code, out = run("arp -a", timeout=15)
    if code != 0:
        return []
    entries = []
    pattern = re.compile(r"^\s*(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F\-]{11,17})\s+(\S+)")
    for line in out.split("\n"):
        m = pattern.match(line)
        if m:
            mac = m.group(2).replace("-", ":").upper()
            entries.append({"ip": m.group(1), "mac": mac, "state": m.group(3),
                            "interface": "", "index": None, "vendor": vendor_for_mac(mac)})
    entries.sort(key=_ip_sort_key)
    return entries


def _ip_sort_key(entry):
    try:
        return (0, int(ipaddress.IPv4Address(entry["ip"])))
    except Exception:
        return (1, 0)


def flush_arp():
    code, out = run("arp -d *", timeout=20)
    if code != 0:
        code, out = run_ps("Remove-NetNeighbor -AddressFamily IPv4 -Confirm:$false", timeout=20)
    return code == 0, out.strip() or tr('جدول ARP پاک شد.')


def delete_arp(ip):
    code, out = run(f"arp -d {ip}", timeout=15)
    return code == 0, out.strip() or tr('ورودی ARP حذف شد.')


def add_static_arp(ip, mac, interface_index):
    mac_dash = mac.replace(":", "-").upper()
    code, out = run(f"netsh interface ipv4 add neighbors {interface_index} {ip} {mac_dash}", timeout=15)
    return code == 0, out.strip() or tr('ورودی ثابت ARP اضافه شد.')


# ---------------------------------------------------------------------------
# سازنده‌ی کارت شبکه از روی MAC (OUI)
# ---------------------------------------------------------------------------

#: چند OUI پرتکرار خانگی. هدف «شناسایی سریع دستگاه» در صفحه‌ی کشف شبکه است،
#: نه یک پایگاه‌داده‌ی کامل IEEE — آن چند مگابایت است و ارزش حجمش را ندارد.
_OUI = {
    "00:1A:11": "Google", "3C:5A:B4": "Google", "F4:F5:D8": "Google",
    "00:17:88": "Philips Hue", "B0:BE:76": "TP-Link", "50:C7:BF": "TP-Link",
    "AC:84:C6": "TP-Link", "E8:DE:27": "TP-Link", "14:CC:20": "TP-Link",
    "00:1D:0F": "TP-Link", "60:32:B1": "TP-Link",
    "DC:A6:32": "Raspberry Pi", "B8:27:EB": "Raspberry Pi", "E4:5F:01": "Raspberry Pi",
    "00:50:56": "VMware", "00:0C:29": "VMware", "00:05:69": "VMware",
    "08:00:27": "VirtualBox", "52:54:00": "QEMU/KVM",
    "00:15:5D": "Hyper-V", "00:16:3E": "Xen",
    "F0:18:98": "Apple", "A4:83:E7": "Apple", "AC:BC:32": "Apple", "3C:15:C2": "Apple",
    "D0:81:7A": "Apple", "78:4F:43": "Apple",
    "18:F0:E4": "Samsung", "5C:0A:5B": "Samsung", "C8:14:79": "Samsung",
    "00:E0:4C": "Realtek", "52:54:AB": "Realtek",
    "8C:DC:D4": "HP", "00:1B:78": "HP", "3C:D9:2B": "HP",
    "00:1E:68": "Huawei", "48:DB:50": "Huawei", "70:72:3C": "Huawei",
    "20:34:FB": "Xiaomi", "64:B4:73": "Xiaomi", "78:11:DC": "Xiaomi",
    "00:1C:B3": "Apple", "D8:3A:DD": "Raspberry Pi",
    "00:0D:3A": "Microsoft Azure", "7C:1E:52": "Microsoft",
    "00:24:D7": "Intel", "94:E6:F7": "Intel", "A0:A8:CD": "Intel", "8C:55:4A": "Intel",
}


def vendor_for_mac(mac):
    if not mac or len(mac) < 8:
        return ""
    return _OUI.get(mac[:8].upper(), "")
