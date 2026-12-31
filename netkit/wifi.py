#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""مدیریت Wi-Fi: شبکه‌های اطراف، پروفایل‌های ذخیره‌شده.

نکته‌ی مهم درباره‌ی زبان: خروجی متنی `netsh wlan` روی ویندوز فارسی ترجمه
می‌شود و parser مبتنی بر برچسب («نام»، «امضا» و…) آنجا می‌شکند. برای همین
لیست پروفایل‌ها را از راه **XML خروجی‌گرفته‌شده** می‌خوانیم که کاملاً
زبان‌مستقل است، و فقط برای اسکن شبکه‌های اطراف — که خروجی XML ندارد — به
تجزیه‌ی متنیِ محتاطانه (تکیه بر SSID/BSSID/٪ که ترجمه نمی‌شوند) برمی‌گردیم.
"""

from i18n import tr

import glob
import os
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET

from .runner import IS_WINDOWS, ps_json, run

_WLAN_NS = "{http://www.microsoft.com/networking/WLAN/profile/v1}"


def is_available():
    """آیا اصلاً کارت Wi-Fi روی این دستگاه هست؟"""
    if not IS_WINDOWS:
        return False
    return bool(current_connection().get("interface"))


# ---------------------------------------------------------------------------
# پروفایل‌های ذخیره‌شده
# ---------------------------------------------------------------------------

def list_profiles():
    """همه‌ی شبکه‌های ذخیره‌شده با نوع رمزنگاری.

    هر آیتم: name, auth, encryption, mode (auto/manual).
    """
    if not IS_WINDOWS:
        return []
    folder = tempfile.mkdtemp(prefix="routivyx_wlan_")
    try:
        run(f'netsh wlan export profile folder="{folder}"', timeout=30)
        profiles = []
        for xml_path in glob.glob(os.path.join(folder, "*.xml")):
            parsed = _parse_profile_xml(xml_path)
            if parsed:
                profiles.append(parsed)
        profiles.sort(key=lambda p: p["name"].lower())
        return profiles
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _parse_profile_xml(path):
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError):
        return None

    def text(tag, parent=None):
        node = (parent if parent is not None else root).find(f".//{_WLAN_NS}{tag}")
        return node.text.strip() if node is not None and node.text else ""

    name = text("name")
    if not name:
        return None
    return {
        "name": name,
        "auth": text("authentication") or "—",
        "encryption": text("encryption") or "—",
        "mode": text("connectionMode") or "auto",
    }


def delete_profile(name):
    code, out = run(f'netsh wlan delete profile name="{name}"', timeout=15)
    return code == 0, out.strip() or tr('پروفایل حذف شد.')


def export_profile(name, folder):
    """پروفایل را به‌صورت XML ذخیره می‌کند (برای انتقال به دستگاه دیگر)."""
    code, out = run(f'netsh wlan export profile name="{name}" folder="{folder}" key=clear', timeout=20)
    return code == 0, out.strip()


def import_profile(xml_path):
    code, out = run(f'netsh wlan add profile filename="{xml_path}" user=all', timeout=20)
    return code == 0, out.strip()


def connect(name, interface=None):
    cmd = f'netsh wlan connect name="{name}"'
    if interface:
        cmd += f' interface="{interface}"'
    code, out = run(cmd, timeout=25)
    return code == 0, out.strip() or tr('درخواست اتصال ارسال شد.')


def disconnect(interface=None):
    cmd = ["netsh", "wlan", "disconnect"]
    if interface:
        cmd.append(f"interface={interface}")
    code, out = run(cmd, timeout=20, shell=False)
    return code == 0, out.strip() or tr('اتصال Wi-Fi قطع شد.')


# ---------------------------------------------------------------------------
# وضعیت فعلی و اسکن
# ---------------------------------------------------------------------------

_SSID_RE = re.compile(r"^\s*SSID(?:\s+(\d+))?\s*[:：]\s*(.*)$", re.IGNORECASE)
_BSSID_RE = re.compile(r"^\s*(?:AP )?BSSID\s*\d*\s*[:：]\s*([0-9a-fA-F:\-]{11,17})", re.IGNORECASE)
_PERCENT_RE = re.compile(r"(\d{1,3})\s*%")
_CHANNEL_RE = re.compile(r"^\s*(?:channel|کانال)\s*[:：]\s*(\d+)", re.IGNORECASE)
_AUTH_TOKENS = ("WPA3", "WPA2", "WPA", "WEP", "Open", "802.1X", "OWE")


def current_connection():
    """اطلاعات اتصال Wi-Fi فعال: ssid, bssid, signal, channel, radio, band."""
    if not IS_WINDOWS:
        return {}
    code, out = run("netsh wlan show interfaces", timeout=10)
    rows = ps_json("""
    Get-NetAdapter | Where-Object { $_.NdisPhysicalMedium -in 1,9 -or $_.PhysicalMediaType -match '802.11' } |
    Sort-Object @{Expression={$_.Status -eq 'Up'};Descending=$true} | ForEach-Object {
      $p = Get-NetConnectionProfile -InterfaceIndex $_.ifIndex -ErrorAction SilentlyContinue
      [pscustomobject]@{interface=$_.Name; device=$_.InterfaceDescription; status=[string]$_.Status;
        category=[string]$p.NetworkCategory; ipv4=[string]$p.IPv4Connectivity;
        address=(Get-NetIPAddress -InterfaceIndex $_.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue).IPAddress -join ', '}
    }
    """)
    info = parse_interface(out)
    adapter = next((r for r in rows if r["interface"] == info.get("interface")), {})
    if not info.get("interface") and rows:
        adapter = rows[0]
    info.update(adapter)
    low = out.lower()
    if "privacy-location" in low or "location permission" in low:
        info["error"] = "location"
    elif "wlansvc" in low:
        info["error"] = "service"
    elif "no wireless interface" in low:
        info["error"] = "missing"
    elif code or not info.get("interface"):
        info["error"] = "unknown"
    return info


def parse_interface(out):
    blocks = re.split(r"(?im)(?=^[ \t]*(?:Name|نام)\s*:)", out)
    out = next((b for b in blocks if re.search(r"(?im)^\s*SSID\s*:\s*\S", b)), blocks[-1])
    info = {}
    for line in out.split("\n"):
        m = _SSID_RE.match(line)
        # 'BSSID :' هم با الگوی SSID مطابقت می‌کند، پس BSSID را اول چک کن.
        mb = _BSSID_RE.match(line)
        if mb:
            info["bssid"] = mb.group(1).upper().replace("-", ":")
            continue
        if m and not info.get("ssid") and m.group(2).strip():
            info["ssid"] = m.group(2).strip()
            continue
        mp = _PERCENT_RE.search(line)
        if mp and not m and "signal" not in info:
            info["signal"] = int(mp.group(1))
        mc = _CHANNEL_RE.match(line)
        if mc:
            info["channel"] = int(mc.group(1))
        field, _, value = line.partition(":")
        key = {"name":"interface", tr('نام'):"interface", "band":"band", tr('باند'):"band",
               "authentication":"auth", "radio type":"radio", "state":"state",
               "receive rate (mbps)":"rx", "transmit rate (mbps)":"tx"}.get(field.strip().lower())
        if key:
            info[key] = value.strip()
    return info


def _band_for_channel(channel):
    if not channel:
        return ""
    if channel <= 14:
        return "2.4 GHz"
    if channel <= 177:
        return "5 GHz"
    return "6 GHz"


def scan_networks():
    """شبکه‌های Wi-Fi قابل‌مشاهده در اطراف.

    هر آیتم: ssid, signal, auth, encryption, channel, band, bssid, saved.
    """
    if not IS_WINDOWS:
        return []
    run("netsh wlan show networks mode=bssid", timeout=5)  # وادار کردن به اسکن تازه
    code, out = run("netsh wlan show networks mode=bssid", timeout=20)
    if code != 0 or not out:
        return []

    saved = {p["name"] for p in list_profiles()}
    networks, current = [], None
    for line in out.split("\n"):
        m = _SSID_RE.match(line)
        if m and m.group(1) is not None and not _BSSID_RE.match(line):
            if current:
                networks.append(current)
            ssid = m.group(2).strip()
            current = {"ssid": ssid or tr('(مخفی)'), "signal": 0, "auth": "", "encryption": "",
                       "channel": 0, "band": "", "bssid": "", "saved": ssid in saved}
            continue
        if current is None:
            continue
        mb = _BSSID_RE.match(line)
        if mb:
            if current["bssid"]:
                networks.append(current)
                current = dict(current, signal=0, channel=0, band="")
            current["bssid"] = mb.group(1).upper().replace("-", ":")
            continue
        mp = _PERCENT_RE.search(line)
        if mp:
            current["signal"] = max(current["signal"], int(mp.group(1)))
        mc = _CHANNEL_RE.match(line)
        if mc and not current["channel"]:
            current["channel"] = int(mc.group(1))
            if not current["band"]:
                current["band"] = _band_for_channel(current["channel"]) + " ?"
        if line.strip().lower().startswith(("band ", "band:", tr('باند'))):
            current["band"] = line.partition(":")[2].strip()
        if not current["auth"] and ":" in line:
            for token in _AUTH_TOKENS:
                if token.lower() in line.lower():
                    current["auth"] = token
                    break
    if current:
        networks.append(current)

    networks.sort(key=lambda n: -n["signal"])
    return networks


def signal_quality(percent):
    """درصد سیگنال را به برچسب فارسیِ خوانا تبدیل می‌کند."""
    if percent >= 80:
        return tr('عالی')
    if percent >= 60:
        return tr('خوب')
    if percent >= 40:
        return tr('متوسط')
    if percent > 0:
        return tr('ضعیف')
    return "—"


def radio_set(enabled, interface=None):
    """رادیوی Wi-Fi را روشن/خاموش می‌کند."""
    state = "enabled" if enabled else "disabled"
    name = interface or "Wi-Fi"
    code, out = run(f'netsh interface set interface name="{name}" admin={state}', timeout=20)
    return code == 0, out.strip()
