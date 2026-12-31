#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""کاتالوگ اعلانیِ دستورهای شبکه — موتور صفحه‌ی «مرکز فرمان».

هدف: هر دستور ترمینالی که یک شبکه‌کار روزانه تایپ می‌کند، اینجا به یک فرم
گرافیکی تبدیل شود؛ کاربر به‌جای حفظ‌کردن سوییچ‌ها، فیلدها را پر می‌کند و
دستور نهایی را هم *می‌بیند* (تا یاد بگیرد) و هم اجرا می‌کند.

ساختار هر دستور:
    id, title, desc, category, shell ("cmd" | "ps"), admin, timeout,
    template  — قالب با جاگذاری `{key}`
    fields    — [{key, label, type, default, options, placeholder, required, hint}]
انواع فیلد: text · number · select · switch · adapter · host · port · path
"""

from i18n import tr

CATEGORIES = {
    "basics": tr('پایه و وضعیت'),
    "ip": tr('آدرس‌دهی و DHCP'),
    "dns": "DNS",
    "diag": tr('عیب‌یابی و مسیر'),
    "ports": tr('پورت و اتصالات'),
    "wifi": tr('بی‌سیم'),
    "firewall": tr('فایروال و امنیت'),
    "route": tr('مسیریابی'),
    "tcp": tr('تنظیمات پشته‌ی TCP'),
    "share": tr('اشتراک و SMB'),
    "repair": tr('تعمیر و بازنشانی'),
}

CATEGORY_ORDER = ["basics", "ip", "dns", "diag", "ports", "route", "wifi",
                  "firewall", "tcp", "share", "repair"]


def _host(default="google.com", label=tr('میزبان یا IP')):
    return {"key": "host", "label": label, "type": "host", "default": default,
            "placeholder": tr('example.com یا 8.8.8.8'), "required": True}


def _adapter():
    return {"key": "adapter", "label": tr('کارت شبکه'), "type": "adapter", "default": "", "required": True}


COMMANDS = [
    # ---------------------------------------------------------------- پایه
    {
        "id": "ipconfig_all", "title": tr('پیکربندی کامل شبکه'), "category": "basics",
        "desc": tr('همه‌ی کارت‌های شبکه با IP، gateway، DNS، MAC و وضعیت DHCP.'),
        "shell": "cmd", "template": "ipconfig /all", "fields": [], "timeout": 20,
    },
    {
        "id": "getmac", "title": tr('آدرس‌های MAC'), "category": "basics",
        "desc": tr('MAC همه‌ی کارت‌ها همراه نام اتصال.'),
        "shell": "cmd", "template": "getmac /v /fo list", "fields": [], "timeout": 20,
    },
    {
        "id": "net_adapters_ps", "title": tr('فهرست کارت‌ها (PowerShell)'), "category": "basics",
        "desc": tr('جدول مرتب کارت‌های شبکه با سرعت لینک و وضعیت.'),
        "shell": "ps", "fields": [], "timeout": 25,
        "template": "Get-NetAdapter | Format-Table Name,InterfaceDescription,Status,LinkSpeed,MacAddress -AutoSize",
    },
    {
        "id": "net_ipconfig_ps", "title": tr('پیکربندی IP (PowerShell)'), "category": "basics",
        "desc": tr('نمای خلاصه و خوانا از IP، gateway و DNS هر کارت.'),
        "shell": "ps", "fields": [], "timeout": 25,
        "template": "Get-NetIPConfiguration | Format-List InterfaceAlias,IPv4Address,IPv4DefaultGateway,DNSServer",
    },
    {
        "id": "hostname", "title": tr('نام دستگاه'), "category": "basics",
        "desc": tr('نام میزبانِ همین کامپیوتر در شبکه.'),
        "shell": "cmd", "template": "hostname", "fields": [], "timeout": 10,
    },
    {
        "id": "systeminfo_net", "title": tr('اطلاعات سیستم و دامنه'), "category": "basics",
        "desc": tr('نام دامنه/ورک‌گروپ و کارت‌های شبکه از دید ویندوز.'),
        "shell": "ps", "timeout": 45, "fields": [],
        "template": "Get-CimInstance Win32_ComputerSystem | Format-List Name,Domain,Workgroup,PartOfDomain",
    },

    # ------------------------------------------------------------------ IP
    {
        "id": "set_dhcp", "title": tr('گرفتن IP خودکار (DHCP)'), "category": "ip",
        "desc": tr('کارت شبکه را روی دریافت خودکار IP از مودم تنظیم می‌کند.'),
        "shell": "cmd", "admin": True, "timeout": 30,
        "template": 'netsh interface ip set address name="{adapter}" source=dhcp',
        "fields": [_adapter()],
    },
    {
        "id": "set_static", "title": tr('تنظیم IP ثابت'), "category": "ip",
        "desc": tr('IP، subnet mask و gateway را دستی روی کارت می‌نشاند.'),
        "shell": "cmd", "admin": True, "timeout": 30,
        "template": 'netsh interface ip set address name="{adapter}" static {ip} {mask} {gateway} 1',
        "fields": [
            _adapter(),
            {"key": "ip", "label": tr('آدرس IP'), "type": "text", "default": "192.168.1.50", "required": True},
            {"key": "mask", "label": "Subnet mask", "type": "text", "default": "255.255.255.0", "required": True},
            {"key": "gateway", "label": "Gateway", "type": "text", "default": "192.168.1.1"},
        ],
    },
    {
        "id": "release_renew", "title": tr('آزادسازی و دریافت مجدد IP'), "category": "ip",
        "desc": tr('IP فعلی را پس می‌دهد و بلافاصله IP تازه می‌گیرد.'),
        "shell": "cmd", "admin": True, "timeout": 60,
        "template": "ipconfig /release && ipconfig /renew", "fields": [],
    },
    {
        "id": "set_mtu", "title": tr('تغییر MTU'), "category": "ip",
        "desc": tr('بیشینه‌ی اندازه‌ی بسته. مقدار نامناسب باعث کندی و قطعی می‌شود.'),
        "shell": "cmd", "admin": True, "timeout": 25,
        "template": 'netsh interface ipv4 set subinterface "{adapter}" mtu={mtu} store=persistent',
        "fields": [
            _adapter(),
            {"key": "mtu", "label": "MTU", "type": "number", "default": "1500",
             "hint": tr('معمول: ۱۵۰۰ · ADSL/PPPoE: ۱۴۹۲')},
        ],
    },
    {
        "id": "show_interfaces", "title": tr('فهرست اینترفیس‌ها با شماره'), "category": "ip",
        "desc": tr('شماره‌ی اینترفیس (idx) که در دستورهای مسیریابی لازم می‌شود.'),
        "shell": "cmd", "template": "netsh interface ipv4 show interfaces", "fields": [], "timeout": 20,
    },
    {
        "id": "adapter_toggle", "title": tr('فعال/غیرفعال‌کردن کارت شبکه'), "category": "ip",
        "desc": tr('معادل Enable/Disable در پنجره‌ی Network Connections.'),
        "shell": "cmd", "admin": True, "timeout": 30,
        "template": 'netsh interface set interface name="{adapter}" admin={state}',
        "fields": [
            _adapter(),
            {"key": "state", "label": tr('وضعیت'), "type": "select", "default": "enabled",
             "options": [(tr('فعال'), "enabled"), (tr('غیرفعال'), "disabled")]},
        ],
    },

    # ----------------------------------------------------------------- DNS
    {
        "id": "flushdns", "title": tr('پاک‌کردن کش DNS'), "category": "dns",
        "desc": tr('همه‌ی رکوردهای DNS کش‌شده را دور می‌ریزد.'),
        "shell": "cmd", "template": "ipconfig /flushdns", "fields": [], "timeout": 20,
    },
    {
        "id": "displaydns", "title": tr('نمایش کش DNS'), "category": "dns",
        "desc": tr('چه دامنه‌هایی همین حالا در کش ویندوز نشسته‌اند.'),
        "shell": "cmd", "template": "ipconfig /displaydns", "fields": [], "timeout": 25,
    },
    {
        "id": "nslookup", "title": tr('جست‌وجوی DNS'), "category": "dns",
        "desc": tr('یک دامنه را از سرور DNS دلخواه می‌پرسد.'),
        "shell": "cmd", "timeout": 25,
        "template": "nslookup -type={rtype} {host} {server}",
        "fields": [
            _host(),
            {"key": "rtype", "label": tr('نوع رکورد'), "type": "select", "default": "A",
             "options": [("A", "A"), ("AAAA", "AAAA"), ("MX", "MX"), ("NS", "NS"),
                         ("TXT", "TXT"), ("CNAME", "CNAME"), ("SOA", "SOA"), (tr('همه'), "ANY")]},
            {"key": "server", "label": tr('سرور DNS (اختیاری)'), "type": "text", "default": "",
             "placeholder": "1.1.1.1"},
        ],
    },
    {
        "id": "resolve_dns_ps", "title": "Resolve-DnsName", "category": "dns",
        "desc": tr('نسخه‌ی PowerShell جست‌وجوی DNS — خروجی ساخت‌یافته با TTL.'),
        "shell": "ps", "timeout": 25,
        "template": "Resolve-DnsName -Name {host} -Type {rtype} | Format-Table -AutoSize",
        "fields": [
            _host(),
            {"key": "rtype", "label": tr('نوع رکورد'), "type": "select", "default": "A",
             "options": [("A", "A"), ("AAAA", "AAAA"), ("MX", "MX"), ("NS", "NS"),
                         ("TXT", "TXT"), ("CNAME", "CNAME"), ("SRV", "SRV"), (tr('همه'), "ALL")]},
        ],
    },
    {
        "id": "set_dns", "title": tr('تنظیم DNS کارت شبکه'), "category": "dns",
        "desc": tr('سرور DNS اصلی را روی کارت انتخابی می‌نشاند.'),
        "shell": "cmd", "admin": True, "timeout": 30,
        "template": 'netsh interface ip set dns name="{adapter}" static {server} primary',
        "fields": [_adapter(),
                   {"key": "server", "label": tr('سرور DNS'), "type": "text", "default": "1.1.1.1", "required": True}],
    },
    {
        "id": "show_dns", "title": tr('نمایش DNSهای فعلی'), "category": "dns",
        "desc": tr('چه سرورهای DNSی روی هر کارت تنظیم شده‌اند.'),
        "shell": "ps", "timeout": 25, "fields": [],
        "template": "Get-DnsClientServerAddress | Format-Table InterfaceAlias,AddressFamily,ServerAddresses -AutoSize",
    },

    # ------------------------------------------------------------- عیب‌یابی
    {
        "id": "ping", "title": tr('پینگ'), "category": "diag",
        "desc": tr('دسترس‌پذیری و تاخیر تا یک مقصد.'),
        "shell": "cmd", "timeout": 60,
        "template": "ping -n {count} -l {size} {host}",
        "fields": [
            _host(),
            {"key": "count", "label": tr('تعداد بسته'), "type": "number", "default": "4"},
            {"key": "size", "label": tr('اندازه‌ی بسته (بایت)'), "type": "number", "default": "32"},
        ],
    },
    {
        "id": "ping_continuous", "title": tr('پینگ پیوسته'), "category": "diag",
        "desc": tr('پینگ بی‌وقفه تا وقتی متوقفش کنید — برای دیدن قطعی‌های لحظه‌ای.'),
        "shell": "cmd", "timeout": 300, "stream": True,
        "template": "ping -t {host}", "fields": [_host()],
    },
    {
        "id": "tracert", "title": tr('ردیابی مسیر'), "category": "diag",
        "desc": tr('هر هاپ (روتر) بین شما و مقصد را با تاخیرش نشان می‌دهد.'),
        "shell": "cmd", "timeout": 120, "stream": True,
        "template": "tracert -d -h {hops} {host}",
        "fields": [_host(), {"key": "hops", "label": tr('بیشینه‌ی هاپ'), "type": "number", "default": "20"}],
    },
    {
        "id": "pathping", "title": tr('PathPing (تحلیل افت بسته)'), "category": "diag",
        "desc": tr('ترکیب tracert و ping: درصد گم‌شدن بسته را برای هر هاپ حساب می‌کند. کند اما دقیق.'),
        "shell": "cmd", "timeout": 300, "stream": True,
        "template": "pathping -n -q {queries} {host}",
        "fields": [_host(), {"key": "queries", "label": tr('پرس‌وجو در هر هاپ'), "type": "number", "default": "50"}],
    },
    {
        "id": "test_netconnection", "title": "Test-NetConnection", "category": "diag",
        "desc": tr('بررسی جامع: ping، مسیر، و باز بودن یک پورت مشخص.'),
        "shell": "ps", "timeout": 60,
        "template": "Test-NetConnection -ComputerName {host} -Port {port} -InformationLevel Detailed",
        "fields": [_host(), {"key": "port", "label": tr('پورت'), "type": "port", "default": "443"}],
    },
    {
        "id": "speed_route", "title": tr('مسیر تا مقصد (PowerShell)'), "category": "diag",
        "desc": tr('هاپ‌ها به‌صورت لیست تمیز، بدون خروجی شلوغ tracert.'),
        "shell": "ps", "timeout": 120,
        "template": "Test-NetConnection -ComputerName {host} -TraceRoute | Select-Object -ExpandProperty TraceRoute",
        "fields": [_host()],
    },

    # ------------------------------------------------------------- پورت‌ها
    {
        "id": "netstat_ano", "title": tr('همه‌ی اتصالات با PID'), "category": "ports",
        "desc": tr('هر سوکت باز با شماره‌ی فرایند صاحبش.'),
        "shell": "cmd", "template": "netstat -ano", "fields": [], "timeout": 40,
    },
    {
        "id": "netstat_listen", "title": tr('پورت‌های در حال گوش‌دادن'), "category": "ports",
        "desc": tr('فقط سرویس‌هایی که روی سیستم شما listen کرده‌اند.'),
        "shell": "ps", "timeout": 40, "fields": [],
        "template": "Get-NetTCPConnection -State Listen | Sort-Object LocalPort | "
                    "Select-Object LocalAddress,LocalPort,OwningProcess,"
                    "@{n='Process';e={(Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).ProcessName}} | "
                    "Format-Table -AutoSize",
    },
    {
        "id": "who_port", "title": tr('چه چیزی این پورت را گرفته؟'), "category": "ports",
        "desc": tr('فرایندی که پورت موردنظر را اشغال کرده پیدا می‌کند.'),
        "shell": "ps", "timeout": 30,
        "template": "Get-NetTCPConnection -LocalPort {port} -ErrorAction SilentlyContinue | "
                    "Select-Object LocalAddress,LocalPort,State,OwningProcess,"
                    "@{n='Process';e={(Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).ProcessName}} | "
                    "Format-Table -AutoSize",
        "fields": [{"key": "port", "label": tr('پورت'), "type": "port", "default": "3000", "required": True}],
    },
    {
        "id": "kill_pid", "title": tr('بستن فرایند با PID'), "category": "ports",
        "desc": tr('فرایندی که پورت را نگه داشته می‌بندد.'),
        "shell": "cmd", "admin": True, "timeout": 20,
        "template": "taskkill /PID {pid} /F",
        "fields": [{"key": "pid", "label": "PID", "type": "number", "default": "", "required": True}],
    },
    {
        "id": "portproxy_list", "title": tr('فهرست فورواردهای پورت'), "category": "ports",
        "desc": tr('قوانین portproxy فعلی (کاربرد رایج: رساندن سرویس WSL به LAN).'),
        "shell": "cmd", "template": "netsh interface portproxy show all", "fields": [], "timeout": 20,
    },
    {
        "id": "portproxy_add", "title": tr('افزودن فوروارد پورت'), "category": "ports",
        "desc": tr('ترافیک یک پورت محلی را به آدرس و پورت دیگری هدایت می‌کند.'),
        "shell": "cmd", "admin": True, "timeout": 25,
        "template": "netsh interface portproxy add v4tov4 listenport={lport} listenaddress=0.0.0.0 "
                    "connectport={cport} connectaddress={caddr}",
        "fields": [
            {"key": "lport", "label": tr('پورت شنونده'), "type": "port", "default": "8080", "required": True},
            {"key": "caddr", "label": tr('آدرس مقصد'), "type": "text", "default": "127.0.0.1", "required": True},
            {"key": "cport", "label": tr('پورت مقصد'), "type": "port", "default": "3000", "required": True},
        ],
    },

    # ---------------------------------------------------------- مسیریابی
    {
        "id": "route_print", "title": tr('جدول مسیریابی'), "category": "route",
        "desc": tr('همه‌ی مسیرهای فعال سیستم.'),
        "shell": "cmd", "template": "route print", "fields": [], "timeout": 25,
    },
    {
        "id": "route_add", "title": tr('افزودن مسیر ثابت'), "category": "route",
        "desc": tr('ترافیک یک زیرشبکه را از gateway مشخصی رد می‌کند.'),
        "shell": "cmd", "admin": True, "timeout": 25,
        "template": "route -p add {dest} mask {mask} {gateway} metric {metric}",
        "fields": [
            {"key": "dest", "label": tr('شبکه‌ی مقصد'), "type": "text", "default": "10.0.0.0", "required": True},
            {"key": "mask", "label": tr('ماسک'), "type": "text", "default": "255.0.0.0", "required": True},
            {"key": "gateway", "label": "Gateway", "type": "text", "default": "192.168.1.1", "required": True},
            {"key": "metric", "label": "Metric", "type": "number", "default": "1"},
        ],
    },
    {
        "id": "route_delete", "title": tr('حذف مسیر'), "category": "route",
        "desc": tr('یک مسیر ثابت را برمی‌دارد.'),
        "shell": "cmd", "admin": True, "timeout": 25,
        "template": "route delete {dest}",
        "fields": [{"key": "dest", "label": tr('شبکه‌ی مقصد'), "type": "text", "default": "", "required": True}],
    },
    {
        "id": "arp_a", "title": tr('جدول ARP'), "category": "route",
        "desc": tr('نگاشت IP به MAC برای دستگاه‌های شبکه‌ی محلی.'),
        "shell": "cmd", "template": "arp -a", "fields": [], "timeout": 20,
    },
    {
        "id": "arp_flush", "title": tr('پاک‌کردن جدول ARP'), "category": "route",
        "desc": tr('نگاشت‌های کهنه را حذف می‌کند — رفع تداخل IP در LAN.'),
        "shell": "cmd", "admin": True, "template": "arp -d *", "fields": [], "timeout": 20,
    },

    # ------------------------------------------------------------- بی‌سیم
    {
        "id": "wlan_interfaces", "title": tr('وضعیت اتصال Wi-Fi'), "category": "wifi",
        "desc": tr('شبکه‌ی متصل، قدرت سیگنال، کانال و نرخ انتقال.'),
        "shell": "cmd", "template": "netsh wlan show interfaces", "fields": [], "timeout": 20,
    },
    {
        "id": "wlan_profiles", "title": tr('شبکه‌های Wi-Fi ذخیره‌شده'), "category": "wifi",
        "desc": tr('فهرست پروفایل‌های بی‌سیم ذخیره‌شده روی این دستگاه.'),
        "shell": "cmd", "template": "netsh wlan show profiles", "fields": [], "timeout": 20,
    },
    {
        "id": "wlan_key", "title": tr('نمایش رمز یک شبکه'), "category": "wifi",
        "desc": tr('رمز ذخیره‌شده‌ی یک شبکه‌ی Wi-Fi را آشکار می‌کند.'),
        "shell": "cmd", "admin": True, "timeout": 20,
        "template": 'netsh wlan show profile name="{profile}" key=clear',
        "fields": [{"key": "profile", "label": tr('نام شبکه (SSID)'), "type": "text", "default": "", "required": True}],
    },
    {
        "id": "wlan_networks", "title": tr('شبکه‌های اطراف'), "category": "wifi",
        "desc": tr('همه‌ی شبکه‌های قابل‌مشاهده با BSSID، کانال و سیگنال.'),
        "shell": "cmd", "template": "netsh wlan show networks mode=bssid", "fields": [], "timeout": 30,
    },
    {
        "id": "wlan_report", "title": tr('گزارش کامل بی‌سیم'), "category": "wifi",
        "desc": tr('گزارش HTML مفصل از تاریخچه‌ی اتصال‌ها و خطاها می‌سازد.'),
        "shell": "cmd", "admin": True, "template": "netsh wlan show wlanreport", "fields": [], "timeout": 90,
    },

    # ----------------------------------------------------------- فایروال
    {
        "id": "fw_status", "title": tr('وضعیت فایروال'), "category": "firewall",
        "desc": tr('روشن/خاموش بودن فایروال در هر سه پروفایل.'),
        "shell": "ps", "timeout": 25, "fields": [],
        "template": "Get-NetFirewallProfile | Format-Table Name,Enabled,DefaultInboundAction,DefaultOutboundAction -AutoSize",
    },
    {
        "id": "fw_allow_port", "title": tr('بازکردن یک پورت در فایروال'), "category": "firewall",
        "desc": tr('قانون ورودی می‌سازد تا سرویس شما از شبکه در دسترس باشد.'),
        "shell": "ps", "admin": True, "timeout": 30,
        "template": 'New-NetFirewallRule -DisplayName "{name}" -Direction Inbound -Action Allow '
                    "-Protocol {proto} -LocalPort {port}",
        "fields": [
            {"key": "name", "label": tr('نام قانون'), "type": "text", "default": "Dev Server", "required": True},
            {"key": "port", "label": tr('پورت'), "type": "port", "default": "3000", "required": True},
            {"key": "proto", "label": tr('پروتکل'), "type": "select", "default": "TCP",
             "options": [("TCP", "TCP"), ("UDP", "UDP")]},
        ],
    },
    {
        "id": "fw_rules_enabled", "title": tr('قوانین فعال ورودی'), "category": "firewall",
        "desc": tr('همه‌ی قوانین فعالِ جهت ورودی.'),
        "shell": "ps", "timeout": 60, "fields": [],
        "template": "Get-NetFirewallRule -Direction Inbound -Enabled True | "
                    "Select-Object DisplayName,Action,Profile | Format-Table -AutoSize",
    },
    {
        "id": "fw_toggle", "title": tr('روشن/خاموش‌کردن فایروال'), "category": "firewall",
        "desc": tr('همه‌ی پروفایل‌ها را یک‌جا تغییر می‌دهد. با احتیاط.'),
        "shell": "ps", "admin": True, "timeout": 30,
        "template": "Set-NetFirewallProfile -Profile Domain,Public,Private -Enabled {state}",
        "fields": [{"key": "state", "label": tr('وضعیت'), "type": "select", "default": "True",
                    "options": [(tr('روشن'), "True"), (tr('خاموش'), "False")]}],
    },

    # ---------------------------------------------------------- پشته‌ی TCP
    {
        "id": "tcp_global", "title": tr('تنظیمات سراسری TCP'), "category": "tcp",
        "desc": tr('autotuning، الگوریتم ازدحام، RSS، ECN و بقیه‌ی پارامترها.'),
        "shell": "cmd", "template": "netsh interface tcp show global", "fields": [], "timeout": 25,
    },
    {
        "id": "tcp_autotune", "title": tr('تنظیم autotuning پنجره‌ی TCP'), "category": "tcp",
        "desc": tr('روی خطوط پرسرعت و پرتاخیر، مقدار normal بهترین نتیجه را می‌دهد.'),
        "shell": "cmd", "admin": True, "timeout": 25,
        "template": "netsh interface tcp set global autotuninglevel={level}",
        "fields": [{"key": "level", "label": tr('سطح'), "type": "select", "default": "normal",
                    "options": [(tr('normal (پیش‌فرض)'), "normal"), ("disabled", "disabled"),
                                ("restricted", "restricted"), ("highlyrestricted", "highlyrestricted"),
                                ("experimental", "experimental")]}],
    },
    {
        "id": "tcp_settings_ps", "title": tr('پروفایل‌های TCP'), "category": "tcp",
        "desc": tr('پروفایل‌های TCP ویندوز و الگوریتم ازدحام هرکدام.'),
        "shell": "ps", "timeout": 25, "fields": [],
        "template": "Get-NetTCPSetting | Format-Table SettingName,CongestionProvider,AutoTuningLevelLocal -AutoSize",
    },
    {
        "id": "netstat_s", "title": tr('آمار پروتکل‌ها'), "category": "tcp",
        "desc": tr('شمارش بسته‌ها، خطاها و اتصالات به تفکیک پروتکل.'),
        "shell": "cmd", "template": "netstat -s", "fields": [], "timeout": 30,
    },

    # ---------------------------------------------------------- اشتراک/SMB
    {
        "id": "net_share", "title": tr('پوشه‌های به‌اشتراک‌گذاشته'), "category": "share",
        "desc": tr('چه چیزی از این دستگاه روی شبکه به اشتراک گذاشته شده.'),
        "shell": "cmd", "template": "net share", "fields": [], "timeout": 20,
    },
    {
        "id": "net_use", "title": tr('درایوهای شبکه‌ی متصل'), "category": "share",
        "desc": tr('اتصال‌های SMB فعال این نشست.'),
        "shell": "cmd", "template": "net use", "fields": [], "timeout": 20,
    },
    {
        "id": "smb_connections", "title": tr('نشست‌های SMB فعال'), "category": "share",
        "desc": tr('چه کسی همین حالا به اشتراک‌های شما وصل است.'),
        "shell": "ps", "admin": True, "timeout": 25, "fields": [],
        "template": "Get-SmbSession | Format-Table ClientComputerName,ClientUserName,NumOpens -AutoSize",
    },
    {
        "id": "nbtstat", "title": tr('نام‌های NetBIOS یک میزبان'), "category": "share",
        "desc": tr('جدول نام NetBIOS دستگاه مقابل.'),
        "shell": "cmd", "timeout": 25,
        "template": "nbtstat -A {host}",
        "fields": [_host("192.168.1.1", tr('IP دستگاه'))],
    },

    # ------------------------------------------------------------- تعمیر
    {
        "id": "winsock_reset", "title": tr('بازنشانی Winsock'), "category": "repair",
        "desc": tr('لایه‌ی سوکت ویندوز را به حالت اولیه برمی‌گرداند. نیازمند ری‌استارت.'),
        "shell": "cmd", "admin": True, "template": "netsh winsock reset", "fields": [], "timeout": 40,
    },
    {
        "id": "ip_reset", "title": tr('بازنشانی پشته‌ی TCP/IP'), "category": "repair",
        "desc": tr('کل پیکربندی IP را پیش‌فرض می‌کند. نیازمند ری‌استارت.'),
        "shell": "cmd", "admin": True, "template": "netsh int ip reset", "fields": [], "timeout": 40,
    },
    {
        "id": "netbios_reload", "title": tr('بازنشانی کش NetBIOS'), "category": "repair",
        "desc": tr('کش نام‌های شبکه‌ی محلی را نو می‌کند.'),
        "shell": "cmd", "admin": True, "template": "nbtstat -R", "fields": [], "timeout": 25,
    },
    {
        "id": "restart_adapter", "title": tr('ری‌استارت کارت شبکه'), "category": "repair",
        "desc": tr('سریع‌ترین راه رفع اتصالِ گیرکرده، بدون ری‌استارت ویندوز.'),
        "shell": "ps", "admin": True, "timeout": 60,
        "template": 'Restart-NetAdapter -Name "{adapter}" -Confirm:$false',
        "fields": [_adapter()],
    },
    {
        "id": "dns_service_restart", "title": tr('ری‌استارت سرویس DNS Client'), "category": "repair",
        "desc": tr('وقتی کش DNS خراب می‌شود و flush جواب نمی‌دهد.'),
        "shell": "ps", "admin": True, "timeout": 40, "fields": [],
        "template": "Restart-Service -Name Dnscache -Force",
    },
]

# پیش‌فرض‌های اختیاری را یک‌بار پر می‌کنیم تا مصرف‌کننده لازم نباشد هربار get() بزند.
for _cmd in COMMANDS:
    _cmd.setdefault("admin", False)
    _cmd.setdefault("timeout", 30)
    _cmd.setdefault("stream", False)
    _cmd.setdefault("fields", [])


def by_id(command_id):
    return next((c for c in COMMANDS if c["id"] == command_id), None)


def by_category(category):
    return [c for c in COMMANDS if c["category"] == category]


def search(query):
    """جست‌وجوی ساده روی عنوان، توضیح و خودِ قالب دستور."""
    query = (query or "").strip().lower()
    if not query:
        return list(COMMANDS)
    matches = []
    for command in COMMANDS:
        haystack = " ".join([
            command["title"], command["desc"], command["template"],
            CATEGORIES.get(command["category"], ""),
        ]).lower()
        if all(token in haystack for token in query.split()):
            matches.append(command)
    return matches


def build(command, values):
    """قالب دستور را با مقادیر فرم پر می‌کند.

    خروجی: `(command_line, error)`. فیلدهای خالیِ اختیاری از رشته‌ی نهایی
    حذف می‌شوند تا دستور معیوبی مثل `nslookup -type=A site.com ` ساخته نشود.
    """
    values = dict(values or {})
    for field in command["fields"]:
        key = field["key"]
        value = str(values.get(key, "") or "").strip()
        if not value and field.get("required"):
            return "", tr('فیلد «{}» الزامی است.').format(field['label'])
        values[key] = value
    try:
        line = command["template"].format(**values)
    except KeyError as exc:
        return "", tr('مقدار {} داده نشده است.').format(exc)
    return " ".join(line.split()), ""
