#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""داده‌های ثابت/نیمه‌ثابت DNS و بازی‌ها (کاتالوگ فعلی، مناطق بازی‌ها، تاریخچه‌ی سوییچ DNS)."""

from i18n import tr

import time as _time

import dns_backend as backend



_SETTINGS = backend.load_settings()

DNS_DATA = backend.catalog_as_list(_SETTINGS.get("favorites", backend.DEFAULT_FAVORITES))

RIOT_REGIONS = [
    (tr('آمریکای شمالی'), "Los Angeles", "US", "na1.api.riotgames.com"),
    (tr('اروپای غربی'), "Amsterdam", "NL", "euw1.api.riotgames.com"),
    (tr('اروپای شمالی و شرقی'), "Frankfurt", "DE", "eun1.api.riotgames.com"),
    (tr('کره جنوبی'), "Seoul", "KR", "kr.api.riotgames.com"),
    (tr('برزیل'), "São Paulo", "BR", "br1.api.riotgames.com"),
    (tr('اقیانوسیه'), "Sydney", "AU", "oc1.api.riotgames.com"),
]

COMMON_REGIONS = [
    (tr('آمریکای شمالی'), "Washington", "US", "75.75.75.75"),      # Comcast (US)
    (tr('اروپای غربی'), "Frankfurt", "DE", "84.200.69.80"),        # DNS.WATCH (DE)
    (tr('اروپای شمالی'), "Stockholm", "SE", "194.9.94.94"),        # Bahnhof (SE)
    (tr('خاورمیانه (امارات)'), "Dubai", "AE", "185.25.183.179"),      # تأیید شده توسط کاربر (پینگ واقعی پایین)
    (tr('خاورمیانه (ترکیه)'), "Istanbul", "TR", "195.175.39.39"),  # TTNET (TR)
    (tr('آسیای شرقی'), "Seoul", "KR", "168.126.63.1"),             # KT (KR)
    (tr('اقیانوسیه'), "Sydney", "AU", "139.130.4.4"),              # Telstra (AU)
]

GAME_REGIONS = {
    "Valorant": RIOT_REGIONS,
    "League of Legends": RIOT_REGIONS,
    "CS2": COMMON_REGIONS,
    "Dota 2": COMMON_REGIONS,
    "PUBG": COMMON_REGIONS,
    "Call of Duty": COMMON_REGIONS,
    "Fortnite": COMMON_REGIONS,
    "Apex Legends": COMMON_REGIONS,
    "Overwatch 2": COMMON_REGIONS,
    "Rainbow Six": COMMON_REGIONS,
}

GAME_HOSTS = {game: regions[0][3] for game, regions in GAME_REGIONS.items()}

def refresh_dns_data():
    """لیست DNS_DATA را دوباره از تنظیمات فعلی (منتخب‌ها) می‌سازد."""
    global DNS_DATA
    settings = backend.load_settings()
    DNS_DATA[:] = backend.catalog_as_list(settings.get("favorites", backend.DEFAULT_FAVORITES))
    return DNS_DATA

AUTO_SWITCH_HISTORY = []  # لیست واقعی سوییچ‌های خودکار DNS: {"time","dns","reason","color"}

def record_auto_switch(dns_name, reason, color):
    AUTO_SWITCH_HISTORY.insert(0, {
        "time": _time.strftime("%H:%M"), "dns": dns_name, "reason": reason, "color": color,
    })
    del AUTO_SWITCH_HISTORY[8:]
