#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""netkit — لایه‌ی بک‌اند «دستیار شبکه».

این پکیج هیچ وابستگی‌ای به Qt ندارد: فقط منطق خالص شبکه/سیستم. هر ماژول یک
حوزه‌ی مشخص را پوشش می‌دهد و همه‌ی توابع سنگین باید از ترد پس‌زمینه صدا زده
شوند (به `tasks.Task` در لایه‌ی UI نگاه کنید).

    runner      اجرای امن دستور، PowerShell + JSON، اجرای با دسترسی ادمین
    adapters    کارت‌های شبکه، IP/DHCP، MTU، MAC، IPv6، release/renew
    profiles    پروفایل‌های ذخیره‌شده‌ی پیکربندی شبکه (خانه/محل کار/...)
    wifi        شبکه‌های Wi-Fi، پروفایل‌ها و رمزهای ذخیره‌شده
    routing     جدول مسیریابی و جدول ARP
    security    فایروال، فایل hosts، پراکسی سیستم
    ports       اتصالات زنده، بررسی/اسکن پورت، port-proxy، دستگاه‌های شبکه
    dnsq        ریزولور DNS خالص پایتون (A/AAAA/MX/TXT/NS/...) + DoH
    diag        MTR، پایش کیفیت، سرعت‌سنج، بازرسی TLS، تستر HTTP
    tweaks      بهینه‌سازی‌های رجیستری/TCP و ابزار تعمیر شبکه
    commands    کاتالوگ اعلانی دستورهای شبکه برای «مرکز فرمان»
"""

__all__ = [
    "runner", "adapters", "profiles", "wifi", "routing",
    "security", "ports", "dnsq", "diag", "tweaks", "commands",
]
