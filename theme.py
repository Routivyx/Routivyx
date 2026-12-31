#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""رنگ‌های تم (تاریک/روشن)، دیکشنری ترجمه‌ی fa->en و تابع tr()."""

import dns_backend as backend



DARK_COLORS = {
    "background": "#070B14",
    "main_background": "#080D17",
    "card_background": "#0F1726",
    "card_background_elevated": "#151F33",
    "inner_card_background": "#0B1220",
    "input_background": "#0B1220",
    "sidebar_background": "#0A101C",
    "primary_text": "#F1F5F9",
    "secondary_text": "#94A3B8",
    "muted_text": "#64748B",
    "border": "rgba(148,163,184,0.13)",
    "border_hover": "rgba(148,163,184,0.28)",
    "primary_lime": "#B8F236",
    "lime_dark": "#8CC419",
    "accent_soft": "rgba(184,242,54,0.12)",
    "accent_border": "rgba(184,242,54,0.34)",
    "accent_text_on": "#0A1204",
    "hover_subtle": "rgba(255,255,255,0.055)",
    "track_bg": "rgba(255,255,255,0.09)",
    "cyan": "#38BDF8",
    "magenta": "#F472B6",
    "purple": "#A78BFA",
    "blue": "#60A5FA",
    "warning": "#FBBF24",
    "danger": "#FB7185",
    "success": "#4ADE80",
    "white": "#FFFFFF",
    "off": "#253046",
    "thumb": "#F8FAFC",
}

LIGHT_COLORS = {
    # پالت روشنِ لایه‌بندی‌شده و چشم‌نواز: پس‌زمینه‌ی Slate نرم، کارت‌های
    # سفیدِ متمایز با کنتراست تمیز، و رنگ‌های تاکید عمیق و خوانا.
    "background": "#EFF3F8",
    "main_background": "#F4F7FB",
    "card_background": "#FFFFFF",
    "card_background_elevated": "#F8FAFC",
    "inner_card_background": "#F1F5F9",
    "input_background": "#F8FAFC",
    "sidebar_background": "#FFFFFF",
    "primary_text": "#0F172A",
    "secondary_text": "#475569",
    "muted_text": "#64748B",
    "border": "rgba(15,23,42,0.09)",
    "border_hover": "rgba(15,23,42,0.22)",
    "primary_lime": "#16A34A",
    "lime_dark": "#15803D",
    "accent_soft": "rgba(22,163,74,0.10)",
    "accent_border": "rgba(22,163,74,0.32)",
    "accent_text_on": "#FFFFFF",
    "hover_subtle": "rgba(15,23,42,0.045)",
    "track_bg": "rgba(15,23,42,0.10)",
    "cyan": "#0284C7",
    "magenta": "#DB2777",
    "purple": "#7C3AED",
    "blue": "#2563EB",
    "warning": "#D97706",
    "danger": "#E11D48",
    "success": "#16A34A",
    "white": "#FFFFFF",
    "off": "#CBD5E1",
    "thumb": "#FFFFFF",
}


def palette(base, accent, hover, canvas, sidebar, panel, raised, inset, **details):
    rgb = ",".join(str(int(accent[i:i+2], 16)) for i in (1,3,5))
    return dict(base, primary_lime=accent, lime_dark=hover, background=canvas,
                main_background=canvas, sidebar_background=sidebar,
                card_background=panel, card_background_elevated=raised,
                input_background=inset, inner_card_background=inset,
                accent_soft=f"rgba({rgb},0.11)", accent_border=f"rgba({rgb},0.34)",
                **details)


THEMES = {
    "dark": palette(DARK_COLORS, "#41E4D2", "#29C6C0", "#090F1B", "#0C1423",
                    "#111D2E", "#1B2C42", "#0C1726", muted_text="#889EB8",
                    secondary_text="#A9BBD1", accent_text_on="#051B22"),
    "iris": palette(DARK_COLORS, "#C3ACFF", "#AB92FB", "#110E20", "#17132A",
                    "#201B36", "#31294D", "#19142B", muted_text="#A29BBF",
                    secondary_text="#C7C0DB", accent_text_on="#1E113D"),
    "ember": palette(DARK_COLORS, "#FFB57F", "#F69B60", "#161315", "#1D191B",
                     "#272123", "#392E2C", "#1E191A", muted_text="#B29E96",
                     secondary_text="#D3BFBA", accent_text_on="#281406"),
    "light": palette(LIGHT_COLORS, "#006AA4", "#005084", "#EBF1F8", "#F7FAFF",
                     "#FFFFFF", "#EFF6FF", "#F3F7FD", muted_text="#52667C"),
    "jade": palette(LIGHT_COLORS, "#02715F", "#075949", "#E6F2EE", "#F4FCF9",
                    "#FFFFFF", "#ECF9F5", "#F0F7F4", muted_text="#536B66"),
    "lime": DARK_COLORS,
}

def _resolve_active_theme_name():
    try:
        theme = backend.load_settings().get("theme", "dark")
    except Exception:
        theme = "dark"
    return theme if theme in THEMES else "dark"

ACTIVE_THEME_NAME = _resolve_active_theme_name()

COLORS = dict(THEMES[ACTIVE_THEME_NAME])

def _resolve_active_language():
    try:
        return backend.load_settings().get("language", "fa")
    except Exception:
        return "fa"

ACTIVE_LANG = _resolve_active_language()

TRANSLATIONS = {
    # sidebar
    "داشبورد": "Dashboard", "لیست DNS ها": "DNS List", "DNS دستی": "Custom DNS",
    "پینگ بازی‌ها": "Game Ping", "انتخاب خودکار DNS": "Auto DNS",
    "ابزارهای شبکه": "Network Tools",
    "تنظیمات": "Settings",
    # page headers
    "همه‌ی سرورهای DNS موجود را مشاهده و مدیریت کنید": "View and manage all available DNS servers",
    "یک سرور DNS سفارشی اضافه کنید یا موارد قبلی را مدیریت کنید": "Add a custom DNS server or manage existing ones",
    "انتخاب خودکار بهترین DNS با سنجش زمان پاسخ": "Automatically pick the best DNS",
    "ترجیحات برنامه را مدیریت کنید": "Manage app preferences",
    "ابزارهای شبکه و DNS": "Network & DNS Tools",
    "مجموعه‌ای از ابزارهای واقعی برای عیب‌یابی شبکه و DNS": "A set of real tools for network and DNS troubleshooting",
    # common buttons / actions
    "اتصال": "Connect", "اتصال مجدد": "Reconnect", "قطع اتصال": "Disconnect",
    "متصل ✓": "Connected ✓", "متصل": "Connected", "قطع": "Disconnected",
    "بروزرسانی": "Refresh", "در حال بررسی...": "Checking...", "در حال اتصال...": "Connecting...",
    "ذخیره": "Save", "انصراف": "Cancel", "حذف": "Delete", "مدیریت": "Manage",
    "مدیریت کامل": "Full Management", "مشاهده کامل": "View All",
    "مشاهده لیست کامل بازی‌ها": "View Full Game List",
    "تست مجدد همه": "Retest All", "پینگ گرفتن از همه سرورها": "Ping All Servers",
    "ذخیره و اتصال": "Save & Connect", "ذخیره و فعال‌سازی": "Save & Activate",
    "تنظیم شورتکات‌ها": "Configure Shortcuts",
    "بازنشانی به پیش‌فرض": "Reset to Default", "اعطای دسترسی و ادامه": "Grant Access & Continue",
    "ادامه بدون دسترسی ادمین (محدود)": "Continue Without Admin (Limited)",
    "شروع ردیابی": "Start Trace", "جست‌وجو": "Search", "بررسی": "Check", "پینگ بگیر": "Ping",
    # dashboard / cards
    "سلامت شبکه": "Network Health", "اتصال فعلی": "Current Connection",
    "DNS های منتخب من": "My Selected DNS Servers", "میانبرهای سریع": "Quick Shortcuts",
    "سرور منتخب": "selected server", "مدت زمان اتصال": "Connection Duration",
    "حجم ترافیک": "Data Usage", "آخرین تست پینگ": "Last Ping Test", "پایداری اتصال": "Connection Stability",
    "همین الان": "Just now", "روند پینگ": "Ping Trend", "عالی": "Excellent",
    "متوسط": "Fair", "ضعیف": "Poor", "بی‌پاسخ": "No response",
    "هیچ DNSی متصل نیست": "No DNS Connected",
    "اتصال اینترنت: متصل": "Internet: Connected", "اتصال اینترنت: قطع": "Internet: Disconnected",
    # settings
    "ظاهر و زبان برنامه": "App Appearance & Language", "تم رنگی:": "Color Theme:", "زبان:": "Language:",
    "تاریک": "Dark", "روشن": "Light", "فارسی": "Persian",
    "عمومی": "General", "شبکه و DNS": "Network & DNS", "اعلان‌ها": "Notifications", "پیشرفته": "Advanced",
    "اجرای خودکار با ویندوز": "Launch with Windows", "اجرا در پس‌زمینه (Tray)": "Run in Background (Tray)",
    "همیشه با دسترسی مدیر سیستم اجرا شو": "Always run as Administrator",
    "بروزرسانی خودکار DNS": "Auto-update DNS", "سوییچ خودکار هنگام قطعی": "Auto-switch on Outage",
    "اولویت IPv6": "Prefer IPv6", "اعلان‌های سیستم": "System Notifications",
    "هشدار افت کیفیت DNS": "DNS Quality Warning", "اعلان بروزرسانی برنامه": "App Update Notification",
    "ارسال گزارش خطا (Anonymous)": "Send Error Reports (Anonymous)", "حالت توسعه‌دهنده": "Developer Mode",
    # misc widely-used
    "در حال سنجش": "Measuring", "در حال سنجش...": "Measuring...", "بهترین: ": "Best: ",
    "دسته‌ی کاربرد": "Use-case Category", "همه": "All", "گیمینگ": "Gaming",
    "دانلود": "Download", "وب‌گردی": "Browsing", "برنامه‌نویسی": "Development",
    "خروجی": "Output", "در حال بررسی اتصال...": "Checking connection...",
    "در صف سنجش...": "Queued for measurement...",
    "دسترسی مدیر سیستم لازم است": "Administrator Access Required",
    "افزودن به منتخب‌ها": "Add to Favorites", "بازنشانی برنامه": "Reset App",
    "هنوز DNS سفارشی‌ای ذخیره نکرده‌اید.": "You haven't saved any custom DNS yet.",
    "مناسب برای بازی‌های آنلاین و کاهش پینگ": "Great for online gaming and lower ping",
    "زبان و ظاهر": "Language & Appearance",
    "در حال پینگ‌گیری...": "Pinging...",
}

def tr(text):
    """اگر زبان فعال انگلیسی باشد، ترجمه‌ی موجود را برمی‌گرداند؛ در غیر این
    صورت (یا اگر ترجمه‌ای برای این متن نباشد)، متن اصلی بدون تغییر برمی‌گردد."""
    if ACTIVE_LANG != "en":
        return text
    return TRANSLATIONS.get(text, text)
