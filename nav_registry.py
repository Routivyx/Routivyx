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

GROUPS = [
    ("main", "خانه و ابزارهای اصلی", "grid"),
    ("network", "شبکه و اتصال", "server"),
    ("diagnose", "عیب‌یابی و سرعت", "activity"),
    ("security", "امنیت و کنترل", "shield"),
    ("dev", "توسعه و ترمینال", "terminal"),
    ("system", "سیستم", "gear"),
]

GROUP_LABELS = {group_id: label for group_id, label, _icon in GROUPS}

TAG_LABELS = {
    "gamer": "گیمر",
    "dev": "برنامه‌نویس",
    "netadmin": "شبکه‌کار",
}

PAGES = [
    {
        "id": "dashboard", "title": "داشبورد", "icon": "grid", "color": "primary_lime",
        "group": "main", "tags": ["gamer", "dev", "netadmin"],
        "desc": "وضعیت لحظه‌ای اتصال، DNS فعال و دسترسی سریع",
        "keywords": ["خانه", "home", "dashboard", "status", "وضعیت"],
    },
    {
        "id": "dns_list", "title": "\u200fلیست سرورهای DNS", "icon": "layers", "color": "cyan",
        "group": "main", "tags": ["gamer", "netadmin"],
        "desc": "کاتالوگ سرورهای DNS با تست سرعت و اتصال یک‌کلیکی",
        "keywords": ["dns", "دی ان اس", "shecan", "cloudflare", "google", "electro", "radar"],
    },
    {
        "id": "lab", "title": "آزمایشگاه DNS", "icon": "activity", "color": "primary_lime",
        "group": "main", "tags": ["gamer", "dev", "netadmin"],
        "desc": "رتبه‌بندی بر اساس پاسخ واقعی، پایداری و تأخیر",
        "keywords": ["dns","lab","benchmark","تست","مقایسه"],
    },
    {
        "id": "custom_dns", "title": "افزودن DNS دستی", "icon": "plus", "color": "purple",
        "group": "main", "tags": ["netadmin"],
        "desc": "ثبت و ذخیره‌ی DNS دلخواه خودتان",
        "keywords": ["dns", "custom", "دستی", "سفارشی"],
    },
    {
        "id": "auto_mode", "title": "انتخاب هوشمند DNS", "icon": "brain", "color": "magenta",
        "group": "main", "tags": ["gamer"],
        "desc": "انتخاب خودکار بهترین DNS بر اساس سنجش واقعی",
        "keywords": ["هوشمند", "auto", "خودکار", "بهترین"],
    },
    {
        "id": "toolbox", "title": "جعبه‌ابزار", "icon": "tools", "color": "warning",
        "group": "main", "tags": ["gamer", "dev", "netadmin"],
        "desc": "همه‌ی ابزارهای برنامه در یک نگاه، با جست‌وجو",
        "keywords": ["toolbox", "ابزار", "همه", "all", "tools", "جعبه"],
    },

    {
        "id": "net_adapters", "title": "کارت‌های شبکه", "icon": "server", "color": "cyan",
        "group": "network", "tags": ["netadmin", "dev"],
        "desc": "IP ثابت یا DHCP، DNS، MTU، MAC و پروفایل‌های آماده",
        "keywords": ["ip", "adapter", "کارت شبکه", "dhcp", "static", "mtu", "mac",
                     "ipconfig", "netsh", "gateway", "subnet"],
    },
    {
        "id": "wifi", "title": "وای‌فای", "icon": "wifi", "color": "primary_lime",
        "group": "network", "tags": ["netadmin"],
        "desc": "شبکه‌های اطراف، قدرت سیگنال و مدیریت پروفایل‌های ذخیره‌شده",
        "keywords": ["wifi", "وایفای", "وای فای", "wlan", "ssid", "signal"],
    },
    {
        "id": "routing", "title": "مسیریابی و ARP", "icon": "route", "color": "purple",
        "group": "network", "tags": ["netadmin"],
        "desc": "جدول مسیرها، افزودن مسیر ثابت و همسایه‌های ARP",
        "keywords": ["route", "مسیر", "arp", "gateway", "metric", "routing", "table"],
    },
    {
        "id": "ports", "title": "پورت‌ها و دستگاه‌ها", "icon": "plug", "color": "blue",
        "group": "network", "tags": ["dev", "netadmin", "gamer"],
        "desc": "اتصالات باز، اسکن پورت، پورت‌فورواردِ محلی و کشف دستگاه‌ها",
        "keywords": ["port", "پورت", "netstat", "listen", "scan", "اسکن", "portproxy",
                     "device", "دستگاه", "lan", "connection"],
    },

    {
        "id": "diagnostics", "title": "عیب‌یابی پیشرفته", "icon": "activity", "color": "warning",
        "group": "diagnose", "tags": ["gamer", "netadmin"],
        "desc": "MTR، پایش کیفیت اتصال (jitter و MOS) و سرعت‌سنج",
        "keywords": ["mtr", "traceroute", "tracert", "ping", "jitter", "loss", "پرش",
                     "افت بسته", "speedtest", "سرعت", "کیفیت", "mos"],
    },
    {
        "id": "game_ping", "title": "پینگ بازی‌ها", "icon": "gamepad", "color": "magenta",
        "group": "diagnose", "tags": ["gamer"],
        "desc": "پینگ سرورهای بازی‌های محبوب و انتخاب بهترین رجیون",
        "keywords": ["game", "بازی", "ping", "پینگ", "valorant", "cs2", "pubg", "region"],
    },
    {
        "id": "connection_stats", "title": "آمار اتصال", "icon": "chart", "color": "cyan",
        "group": "diagnose", "tags": ["gamer", "netadmin"],
        "desc": "نمودار پینگ، پایداری و تاریخچه‌ی اتصال",
        "keywords": ["stats", "آمار", "chart", "نمودار", "history", "تاریخچه"],
    },
    {
        "id": "net_tools", "title": "ابزارهای شبکه", "icon": "search", "color": "primary_lime",
        "group": "diagnose", "tags": ["dev", "netadmin"],
        "desc": "ping، whois، نشت DNS و بررسی IP عمومی",
        "keywords": ["ping", "whois", "leak", "نشت", "ip", "public ip", "dns leak"],
    },

    {
        "id": "security", "title": "فایروال و امنیت", "icon": "firewall", "color": "danger",
        "group": "security", "tags": ["netadmin", "dev"],
        "desc": "قوانین فایروال، فایل hosts و پراکسی سیستم",
        "keywords": ["firewall", "فایروال", "hosts", "proxy", "پراکسی", "block", "مسدود",
                     "rule", "قانون"],
    },
    {
        "id": "optimizer", "title": "بهینه‌سازی و تعمیر", "icon": "rocket", "color": "primary_lime",
        "group": "security", "tags": ["gamer", "netadmin"],
        "desc": "تنظیم‌های کاهش تاخیر برای بازی و جادوگر تعمیر شبکه",
        "keywords": ["optimize", "بهینه", "nagle", "tweak", "gaming", "latency", "تاخیر",
                     "repair", "تعمیر", "winsock", "flushdns", "reset"],
    },

    {
        "id": "devtools", "title": "ابزار توسعه", "icon": "radar", "color": "blue",
        "group": "dev", "tags": ["dev"],
        "desc": "تستر HTTP، بازرس گواهی TLS و پرس‌وجوی رکوردهای DNS",
        "keywords": ["http", "api", "curl", "rest", "tls", "ssl", "certificate", "گواهی",
                     "dns record", "dig", "nslookup", "mx", "txt", "header"],
    },
    {
        "id": "terminal", "title": "دستورها و ترمینال", "icon": "terminal", "color": "warning",
        "group": "dev", "tags": ["dev", "netadmin"],
        "desc": "کتابخانه‌ی دستورهای شبکه به‌شکل فرم گرافیکی، به‌همراه ترمینال زنده",
        "keywords": ["terminal", "ترمینال", "cmd", "powershell", "command", "دستور",
                     "netsh", "ipconfig", "shell", "console"],
    },

    {
        "id": "help", "title": "راهنما", "icon": "info", "color": "cyan",
        "group": "system", "tags": ["gamer", "dev", "netadmin"],
        "desc": "شروع کار، رفع اشکال و میان‌برها",
        "keywords": ["help", "راهنما", "پشتیبانی", "F1"],
    },
    {
        "id": "about", "title": "درباره", "icon": "info", "color": "cyan",
        "group": "system", "tags": ["gamer", "dev", "netadmin"],
        "desc": "سازنده، نسخه و پیوندهای پروژه",
        "keywords": ["about", "github", "سازنده", "درباره"],
    },
    {
        "id": "settings", "title": "تنظیمات", "icon": "gear", "color": "secondary_text",
        "group": "system", "tags": ["gamer", "dev", "netadmin"],
        "desc": "تم، زبان، میان‌برها و رفتار برنامه",
        "keywords": ["settings", "تنظیمات", "theme", "تم", "shortcut", "میانبر", "زبان"],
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
