#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""فهرست مرکزی صفحه‌ها و ابزارها.

سایدبار، صفحه‌ی «جعبه‌ابزار» و پالت دستور (Ctrl+K) هر سه از همین یک فهرست
می‌خوانند. اگر صفحه‌ی تازه‌ای اضافه شود، فقط اینجا ثبت می‌شود و خودبه‌خود در
هر سه جا ظاهر می‌شود — بدون سه‌جا نگه‌داری کردنِ یک لیست.

هر ورودی:
    id       شناسه‌ی صفحه (همان کلید `MainWindow.page_classes`)
    title    نام کوتاه برای سایدبار
    desc     یک‌خطی برای جعبه‌ابزار و پالت
    icon     نام آیکون
    color    کلید رنگ در `theme.COLORS`
    group    شناسه‌ی گروه در `GROUPS`
    keywords کلیدواژه‌های جست‌وجو (فارسی + انگلیسی، چون کاربر شبکه معمولاً
             اسم انگلیسی ابزار را می‌داند: ping، MTR، firewall، …)
    tags     برچسب مخاطب: gamer / dev / netadmin — برای فیلتر جعبه‌ابزار
"""

from i18n import tr

GROUPS = [
    ("main", tr('خانه و ابزارهای اصلی'), "grid"),
    ("network", tr('شبکه و اتصال'), "server"),
    ("diagnose", tr('عیب‌یابی و سرعت'), "activity"),
    ("security", tr('امنیت و کنترل'), "shield"),
    ("dev", tr('توسعه و ترمینال'), "terminal"),
    ("system", tr('سیستم'), "gear"),
]

GROUP_LABELS = {group_id: label for group_id, label, _icon in GROUPS}

TAG_LABELS = {
    "gamer": tr('گیمر'),
    "dev": tr('برنامه‌نویس'),
    "netadmin": tr('شبکه‌کار'),
}

PAGES = [
    {
        "id": "dashboard", "title": tr('داشبورد'), "icon": "grid", "color": "primary_lime",
        "group": "main", "tags": ["gamer", "dev", "netadmin"],
        "desc": tr('وضعیت لحظه‌ای اتصال، DNS فعال و دسترسی سریع'),
        "keywords": [tr('خانه'), "home", "dashboard", "status", tr('وضعیت')],
    },
    {
        "id": "dns_list", "title": tr('\u200fلیست سرورهای DNS'), "icon": "layers", "color": "cyan",
        "group": "main", "tags": ["gamer", "netadmin"],
        "desc": tr('کاتالوگ سرورهای DNS با تست سرعت و اتصال یک‌کلیکی'),
        "keywords": ["dns", tr('دی ان اس'), "shecan", "cloudflare", "google", "electro", "radar"],
    },
    {
        "id": "lab", "title": tr('آزمایشگاه DNS'), "icon": "activity", "color": "primary_lime",
        "group": "main", "tags": ["gamer", "dev", "netadmin"],
        "desc": tr('رتبه‌بندی بر اساس پاسخ واقعی، پایداری و تأخیر'),
        "keywords": ["dns","lab","benchmark",tr('تست'),tr('مقایسه')],
    },
    {
        "id": "custom_dns", "title": tr('افزودن DNS دستی'), "icon": "plus", "color": "purple",
        "group": "main", "tags": ["netadmin"],
        "desc": tr('ثبت و ذخیره‌ی DNS دلخواه خودتان'),
        "keywords": ["dns", "custom", tr('دستی'), tr('سفارشی')],
    },
    {
        "id": "auto_mode", "title": tr('انتخاب هوشمند DNS'), "icon": "brain", "color": "magenta",
        "group": "main", "tags": ["gamer"],
        "desc": tr('انتخاب خودکار بهترین DNS بر اساس سنجش واقعی'),
        "keywords": [tr('هوشمند'), "auto", tr('خودکار'), tr('بهترین')],
    },
    {
        "id": "toolbox", "title": tr('جعبه‌ابزار'), "icon": "tools", "color": "warning",
        "group": "main", "tags": ["gamer", "dev", "netadmin"],
        "desc": tr('همه‌ی ابزارهای برنامه در یک نگاه، با جست‌وجو'),
        "keywords": ["toolbox", tr('ابزار'), tr('همه'), "all", "tools", tr('جعبه')],
    },

    {
        "id": "net_adapters", "title": tr('کارت‌های شبکه'), "icon": "server", "color": "cyan",
        "group": "network", "tags": ["netadmin", "dev"],
        "desc": tr('IP ثابت یا DHCP، DNS، MTU، MAC و پروفایل‌های آماده'),
        "keywords": ["ip", "adapter", tr('کارت شبکه'), "dhcp", "static", "mtu", "mac",
                     "ipconfig", "netsh", "gateway", "subnet"],
    },
    {
        "id": "wifi", "title": tr('وای‌فای'), "icon": "wifi", "color": "primary_lime",
        "group": "network", "tags": ["netadmin"],
        "desc": tr('شبکه‌های اطراف، قدرت سیگنال و مدیریت پروفایل‌های ذخیره‌شده'),
        "keywords": ["wifi", tr('وایفای'), tr('وای فای'), "wlan", "ssid", "signal"],
    },
    {
        "id": "routing", "title": tr('مسیریابی و ARP'), "icon": "route", "color": "purple",
        "group": "network", "tags": ["netadmin"],
        "desc": tr('جدول مسیرها، افزودن مسیر ثابت و همسایه‌های ARP'),
        "keywords": ["route", tr('مسیر'), "arp", "gateway", "metric", "routing", "table"],
    },
    {
        "id": "ports", "title": tr('پورت‌ها و دستگاه‌ها'), "icon": "plug", "color": "blue",
        "group": "network", "tags": ["dev", "netadmin", "gamer"],
        "desc": tr('اتصالات باز، اسکن پورت، پورت‌فورواردِ محلی و کشف دستگاه‌ها'),
        "keywords": ["port", tr('پورت'), "netstat", "listen", "scan", tr('اسکن'), "portproxy",
                     "device", tr('دستگاه'), "lan", "connection"],
    },

    {
        "id": "diagnostics", "title": tr('عیب‌یابی پیشرفته'), "icon": "activity", "color": "warning",
        "group": "diagnose", "tags": ["gamer", "netadmin"],
        "desc": tr('MTR، پایش کیفیت اتصال (jitter و MOS) و سرعت‌سنج'),
        "keywords": ["mtr", "traceroute", "tracert", "ping", "jitter", "loss", tr('پرش'),
                     tr('افت بسته'), "speedtest", tr('سرعت'), tr('کیفیت'), "mos"],
    },
    {
        "id": "game_ping", "title": tr('پینگ بازی‌ها'), "icon": "gamepad", "color": "magenta",
        "group": "diagnose", "tags": ["gamer"],
        "desc": tr('پینگ سرورهای بازی‌های محبوب و انتخاب بهترین رجیون'),
        "keywords": ["game", tr('بازی'), "ping", tr('پینگ'), "valorant", "cs2", "pubg", "region"],
    },
    {
        "id": "connection_stats", "title": tr('آمار اتصال'), "icon": "chart", "color": "cyan",
        "group": "diagnose", "tags": ["gamer", "netadmin"],
        "desc": tr('نمودار پینگ، پایداری و تاریخچه‌ی اتصال'),
        "keywords": ["stats", tr('آمار'), "chart", tr('نمودار'), "history", tr('تاریخچه')],
    },
    {
        "id": "net_tools", "title": tr('ابزارهای شبکه'), "icon": "search", "color": "primary_lime",
        "group": "diagnose", "tags": ["dev", "netadmin"],
        "desc": tr('ping، whois، نشت DNS و بررسی IP عمومی'),
        "keywords": ["ping", "whois", "leak", tr('نشت'), "ip", "public ip", "dns leak"],
    },

    {
        "id": "security", "title": tr('فایروال و امنیت'), "icon": "firewall", "color": "danger",
        "group": "security", "tags": ["netadmin", "dev"],
        "desc": tr('قوانین فایروال، فایل hosts و پراکسی سیستم'),
        "keywords": ["firewall", tr('فایروال'), "hosts", "proxy", tr('پراکسی'), "block", tr('مسدود'),
                     "rule", tr('قانون')],
    },
    {
        "id": "optimizer", "title": tr('بهینه‌سازی و تعمیر'), "icon": "rocket", "color": "primary_lime",
        "group": "security", "tags": ["gamer", "netadmin"],
        "desc": tr('تنظیم‌های کاهش تاخیر برای بازی و جادوگر تعمیر شبکه'),
        "keywords": ["optimize", tr('بهینه'), "nagle", "tweak", "gaming", "latency", tr('تاخیر'),
                     "repair", tr('تعمیر'), "winsock", "flushdns", "reset"],
    },

    {
        "id": "devtools", "title": tr('ابزار توسعه'), "icon": "radar", "color": "blue",
        "group": "dev", "tags": ["dev"],
        "desc": tr('تستر HTTP، بازرس گواهی TLS و پرس‌وجوی رکوردهای DNS'),
        "keywords": ["http", "api", "curl", "rest", "tls", "ssl", "certificate", tr('گواهی'),
                     "dns record", "dig", "nslookup", "mx", "txt", "header"],
    },
    {
        "id": "terminal", "title": tr('دستورها و ترمینال'), "icon": "terminal", "color": "warning",
        "group": "dev", "tags": ["dev", "netadmin"],
        "desc": tr('کتابخانه‌ی دستورهای شبکه به‌شکل فرم گرافیکی، به‌همراه ترمینال زنده'),
        "keywords": ["terminal", tr('ترمینال'), "cmd", "powershell", "command", tr('دستور'),
                     "netsh", "ipconfig", "shell", "console"],
    },

    {
        "id": "help", "title": tr('راهنما'), "icon": "info", "color": "cyan",
        "group": "system", "tags": ["gamer", "dev", "netadmin"],
        "desc": tr('شروع کار، رفع اشکال و میان‌برها'),
        "keywords": ["help", tr('راهنما'), tr('پشتیبانی'), "F1"],
    },
    {
        "id": "about", "title": tr('درباره'), "icon": "info", "color": "cyan",
        "group": "system", "tags": ["gamer", "dev", "netadmin"],
        "desc": tr('سازنده، نسخه و پیوندهای پروژه'),
        "keywords": ["about", "github", tr('سازنده'), tr('درباره')],
    },
    {
        "id": "settings", "title": tr('تنظیمات'), "icon": "gear", "color": "secondary_text",
        "group": "system", "tags": ["gamer", "dev", "netadmin"],
        "desc": tr('تم، زبان، میان‌برها و رفتار برنامه'),
        "keywords": ["settings", tr('تنظیمات'), "theme", tr('تم'), "shortcut", tr('میانبر'), tr('زبان')],
    },
]

PAGE_BY_ID = {page["id"]: page for page in PAGES}


def pages_in_group(group_id):
    return [page for page in PAGES if page["group"] == group_id]


def search(query, tag=None):
    """جست‌وجوی ساده روی عنوان، توضیح و کلیدواژه‌ها.

    امتیازدهی می‌کند تا تطابقِ عنوان بالاتر از تطابقِ کلیدواژه بنشیند — کاربری
    که «dns» می‌زند باید اول «لیست DNS ها» را ببیند، نه صفحه‌ای که در توضیحش
    یک‌بار کلمه‌ی dns آمده.
    """
    items = [p for p in PAGES if not tag or tag in p["tags"]]
    text = (query or "").strip().lower()
    if not text:
        return items

    scored = []
    for page in items:
        score = 0
        title = page["title"].lower()
        if text == title:
            score += 100
        elif text in title:
            score += 60
        for word in page["keywords"]:
            word = word.lower()
            if word == text:
                score += 40
            elif text in word or word in text:
                score += 18
        if text in page["desc"].lower():
            score += 10
        if score:
            scored.append((score, page))
    scored.sort(key=lambda pair: -pair[0])
    return [page for _score, page in scored]
