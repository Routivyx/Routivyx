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

CATEGORIES = {
    "basics": "پایه و وضعیت",
    "ip": "آدرس‌دهی و DHCP",
    "dns": "DNS",
    "diag": "عیب‌یابی و مسیر",
    "ports": "پورت و اتصالات",
    "wifi": "بی‌سیم",
    "firewall": "فایروال و امنیت",
    "route": "مسیریابی",
    "tcp": "تنظیمات پشته‌ی TCP",
    "share": "اشتراک و SMB",
    "repair": "تعمیر و بازنشانی",
}

CATEGORY_ORDER = ["basics", "ip", "dns", "diag", "ports", "route", "wifi",
                  "firewall", "tcp", "share", "repair"]


def _host(default="google.com", label="میزبان یا IP"):
    return {"key": "host", "label": label, "type": "host", "default": default,
            "placeholder": "example.com یا 8.8.8.8", "required": True}


def _adapter():
    return {"key": "adapter", "label": "کارت شبکه", "type": "adapter", "default": "", "required": True}


COMMANDS = [
    # ---------------------------------------------------------------- پایه
    {
        "id": "ipconfig_all", "title": "پیکربندی کامل شبکه", "category": "basics",
        "desc": "همه‌ی کارت‌های شبکه با IP، gateway، DNS، MAC و وضعیت DHCP.",
        "shell": "cmd", "template": "ipconfig /all", "fields": [], "timeout": 20,
    },
    {
        "id": "getmac", "title": "آدرس‌های MAC", "category": "basics",
        "desc": "MAC همه‌ی کارت‌ها همراه نام اتصال.",
        "shell": "cmd", "template": "getmac /v /fo list", "fields": [], "timeout": 20,
    },
    {
        "id": "net_adapters_ps", "title": "فهرست کارت‌ها (PowerShell)", "category": "basics",
        "desc": "جدول مرتب کارت‌های شبکه با سرعت لینک و وضعیت.",
        "shell": "ps", "fields": [], "timeout": 25,
        "template": "Get-NetAdapter | Format-Table Name,InterfaceDescription,Status,LinkSpeed,MacAddress -AutoSize",
    },
    {
        "id": "net_ipconfig_ps", "title": "پیکربندی IP (PowerShell)", "category": "basics",
        "desc": "نمای خلاصه و خوانا از IP، gateway و DNS هر کارت.",
        "shell": "ps", "fields": [], "timeout": 25,
        "template": "Get-NetIPConfiguration | Format-List InterfaceAlias,IPv4Address,IPv4DefaultGateway,DNSServer",
    },
    {
        "id": "hostname", "title": "نام دستگاه", "category": "basics",
        "desc": "نام میزبانِ همین کامپیوتر در شبکه.",
        "shell": "cmd", "template": "hostname", "fields": [], "timeout": 10,
    },
    {
        "id": "systeminfo_net", "title": "اطلاعات سیستم و دامنه", "category": "basics",
        "desc": "نام دامنه/ورک‌گروپ و کارت‌های شبکه از دید ویندوز.",
        "shell": "ps", "timeout": 45, "fields": [],
        "template": "Get-CimInstance Win32_ComputerSystem | Format-List Name,Domain,Workgroup,PartOfDomain",
    },

    # ------------------------------------------------------------------ IP
    {
        "id": "set_dhcp", "title": "گرفتن IP خودکار (DHCP)", "category": "ip",
        "desc": "کارت شبکه را روی دریافت خودکار IP از مودم تنظیم می‌کند.",
        "shell": "cmd", "admin": True, "timeout": 30,
        "template": 'netsh interface ip set address name="{adapter}" source=dhcp',
        "fields": [_adapter()],
    },
    {
        "id": "set_static", "title": "تنظیم IP ثابت", "category": "ip",
        "desc": "IP، subnet mask و gateway را دستی روی کارت می‌نشاند.",
        "shell": "cmd", "admin": True, "timeout": 30,
        "template": 'netsh interface ip set address name="{adapter}" static {ip} {mask} {gateway} 1',
        "fields": [
            _adapter(),
            {"key": "ip", "label": "آدرس IP", "type": "text", "default": "192.168.1.50", "required": True},
            {"key": "mask", "label": "Subnet mask", "type": "text", "default": "255.255.255.0", "required": True},
            {"key": "gateway", "label": "Gateway", "type": "text", "default": "192.168.1.1"},
        ],
    },
    {
        "id": "release_renew", "title": "آزادسازی و دریافت مجدد IP", "category": "ip",
        "desc": "IP فعلی را پس می‌دهد و بلافاصله IP تازه می‌گیرد.",
        "shell": "cmd", "admin": True, "timeout": 60,
        "template": "ipconfig /release && ipconfig /renew", "fields": [],
    },
    {
        "id": "set_mtu", "title": "تغییر MTU", "category": "ip",
        "desc": "بیشینه‌ی اندازه‌ی بسته. مقدار نامناسب باعث کندی و قطعی می‌شود.",
        "shell": "cmd", "admin": True, "timeout": 25,
        "template": 'netsh interface ipv4 set subinterface "{adapter}" mtu={mtu} store=persistent',
        "fields": [
            _adapter(),
            {"key": "mtu", "label": "MTU", "type": "number", "default": "1500",
             "hint": "معمول: ۱۵۰۰ · ADSL/PPPoE: ۱۴۹۲"},
        ],
    },
    {
        "id": "show_interfaces", "title": "فهرست اینترفیس‌ها با شماره", "category": "ip",
        "desc": "شماره‌ی اینترفیس (idx) که در دستورهای مسیریابی لازم می‌شود.",
        "shell": "cmd", "template": "netsh interface ipv4 show interfaces", "fields": [], "timeout": 20,
    },
    {
        "id": "adapter_toggle", "title": "فعال/غیرفعال‌کردن کارت شبکه", "category": "ip",
        "desc": "معادل Enable/Disable در پنجره‌ی Network Connections.",
        "shell": "cmd", "admin": True, "timeout": 30,
        "template": 'netsh interface set interface name="{adapter}" admin={state}',
        "fields": [
            _adapter(),
            {"key": "state", "label": "وضعیت", "type": "select", "default": "enabled",
             "options": [("فعال", "enabled"), ("غیرفعال", "disabled")]},
        ],
    },

    # ----------------------------------------------------------------- DNS
    {
        "id": "flushdns", "title": "پاک‌کردن کش DNS", "category": "dns",
        "desc": "همه‌ی رکوردهای DNS کش‌شده را دور می‌ریزد.",
        "shell": "cmd", "template": "ipconfig /flushdns", "fields": [], "timeout": 20,
    },
    {
        "id": "displaydns", "title": "نمایش کش DNS", "category": "dns",
        "desc": "چه دامنه‌هایی همین حالا در کش ویندوز نشسته‌اند.",
        "shell": "cmd", "template": "ipconfig /displaydns", "fields": [], "timeout": 25,
    },
    {
        "id": "nslookup", "title": "جست‌وجوی DNS", "category": "dns",
        "desc": "یک دامنه را از سرور DNS دلخواه می‌پرسد.",
        "shell": "cmd", "timeout": 25,
        "template": "nslookup -type={rtype} {host} {server}",
        "fields": [
            _host(),
            {"key": "rtype", "label": "نوع رکورد", "type": "select", "default": "A",
             "options": [("A", "A"), ("AAAA", "AAAA"), ("MX", "MX"), ("NS", "NS"),
                         ("TXT", "TXT"), ("CNAME", "CNAME"), ("SOA", "SOA"), ("همه", "ANY")]},
            {"key": "server", "label": "سرور DNS (اختیاری)", "type": "text", "default": "",
             "placeholder": "1.1.1.1"},
        ],
    },
    {
        "id": "resolve_dns_ps", "title": "Resolve-DnsName", "category": "dns",
        "desc": "نسخه‌ی PowerShell جست‌وجوی DNS — خروجی ساخت‌یافته با TTL.",
        "shell": "ps", "timeout": 25,
        "template": "Resolve-DnsName -Name {host} -Type {rtype} | Format-Table -AutoSize",
        "fields": [
            _host(),
            {"key": "rtype", "label": "نوع رکورد", "type": "select", "default": "A",
             "options": [("A", "A"), ("AAAA", "AAAA"), ("MX", "MX"), ("NS", "NS"),
                         ("TXT", "TXT"), ("CNAME", "CNAME"), ("SRV", "SRV"), ("همه", "ALL")]},
        ],
    },
    {
        "id": "set_dns", "title": "تنظیم DNS کارت شبکه", "category": "dns",
        "desc": "سرور DNS اصلی را روی کارت انتخابی می‌نشاند.",
        "shell": "cmd", "admin": True, "timeout": 30,
        "template": 'netsh interface ip set dns name="{adapter}" static {server} primary',
        "fields": [_adapter(),
                   {"key": "server", "label": "سرور DNS", "type": "text", "default": "1.1.1.1", "required": True}],
    },
    {
        "id": "show_dns", "title": "نمایش DNSهای فعلی", "category": "dns",
        "desc": "چه سرورهای DNSی روی هر کارت تنظیم شده‌اند.",
        "shell": "ps", "timeout": 25, "fields": [],
        "template": "Get-DnsClientServerAddress | Format-Table InterfaceAlias,AddressFamily,ServerAddresses -AutoSize",
    },

    # ------------------------------------------------------------- عیب‌یابی
    {
        "id": "ping", "title": "پینگ", "category": "diag",
        "desc": "دسترس‌پذیری و تاخیر تا یک مقصد.",
        "shell": "cmd", "timeout": 60,
        "template": "ping -n {count} -l {size} {host}",
        "fields": [
            _host(),
            {"key": "count", "label": "تعداد بسته", "type": "number", "default": "4"},
            {"key": "size", "label": "اندازه‌ی بسته (بایت)", "type": "number", "default": "32"},
        ],
    },
    {
        "id": "ping_continuous", "title": "پینگ پیوسته", "category": "diag",
        "desc": "پینگ بی‌وقفه تا وقتی متوقفش کنید — برای دیدن قطعی‌های لحظه‌ای.",
        "shell": "cmd", "timeout": 300, "stream": True,
        "template": "ping -t {host}", "fields": [_host()],
    },
    {
        "id": "tracert", "title": "ردیابی مسیر", "category": "diag",
        "desc": "هر هاپ (روتر) بین شما و مقصد را با تاخیرش نشان می‌دهد.",
        "shell": "cmd", "timeout": 120, "stream": True,
        "template": "tracert -d -h {hops} {host}",
        "fields": [_host(), {"key": "hops", "label": "بیشینه‌ی هاپ", "type": "number", "default": "20"}],
    },
    {
        "id": "pathping", "title": "PathPing (تحلیل افت بسته)", "category": "diag",
        "desc": "ترکیب tracert و ping: درصد گم‌شدن بسته را برای هر هاپ حساب می‌کند. کند اما دقیق.",
        "shell": "cmd", "timeout": 300, "stream": True,
        "template": "pathping -n -q {queries} {host}",
        "fields": [_host(), {"key": "queries", "label": "پرس‌وجو در هر هاپ", "type": "number", "default": "50"}],
    },
    {
        "id": "test_netconnection", "title": "Test-NetConnection", "category": "diag",
        "desc": "بررسی جامع: ping، مسیر، و باز بودن یک پورت مشخص.",
        "shell": "ps", "timeout": 60,
        "template": "Test-NetConnection -ComputerName {host} -Port {port} -InformationLevel Detailed",
        "fields": [_host(), {"key": "port", "label": "پورت", "type": "port", "default": "443"}],
    },
    {
        "id": "speed_route", "title": "مسیر تا مقصد (PowerShell)", "category": "diag",
        "desc": "هاپ‌ها به‌صورت لیست تمیز، بدون خروجی شلوغ tracert.",
        "shell": "ps", "timeout": 120,
        "template": "Test-NetConnection -ComputerName {host} -TraceRoute | Select-Object -ExpandProperty TraceRoute",
        "fields": [_host()],
    },

    # ------------------------------------------------------------- پورت‌ها
    {
        "id": "netstat_ano", "title": "همه‌ی اتصالات با PID", "category": "ports",
        "desc": "هر سوکت باز با شماره‌ی فرایند صاحبش.",
        "shell": "cmd", "template": "netstat -ano", "fields": [], "timeout": 40,
    },
    {
        "id": "netstat_listen", "title": "پورت‌های در حال گوش‌دادن", "category": "ports",
        "desc": "فقط سرویس‌هایی که روی سیستم شما listen کرده‌اند.",
        "shell": "ps", "timeout": 40, "fields": [],
        "template": "Get-NetTCPConnection -State Listen | Sort-Object LocalPort | "
                    "Select-Object LocalAddress,LocalPort,OwningProcess,"
                    "@{n='Process';e={(Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).ProcessName}} | "
                    "Format-Table -AutoSize",
    },
    {
        "id": "who_port", "title": "چه چیزی این پورت را گرفته؟", "category": "ports",
        "desc": "فرایندی که پورت موردنظر را اشغال کرده پیدا می‌کند.",
        "shell": "ps", "timeout": 30,
        "template": "Get-NetTCPConnection -LocalPort {port} -ErrorAction SilentlyContinue | "
                    "Select-Object LocalAddress,LocalPort,State,OwningProcess,"
                    "@{n='Process';e={(Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).ProcessName}} | "
                    "Format-Table -AutoSize",
        "fields": [{"key": "port", "label": "پورت", "type": "port", "default": "3000", "required": True}],
    },
    {
        "id": "kill_pid", "title": "بستن فرایند با PID", "category": "ports",
        "desc": "فرایندی که پورت را نگه داشته می‌بندد.",
        "shell": "cmd", "admin": True, "timeout": 20,
        "template": "taskkill /PID {pid} /F",
        "fields": [{"key": "pid", "label": "PID", "type": "number", "default": "", "required": True}],
    },
    {
        "id": "portproxy_list", "title": "فهرست فورواردهای پورت", "category": "ports",
        "desc": "قوانین portproxy فعلی (کاربرد رایج: رساندن سرویس WSL به LAN).",
        "shell": "cmd", "template": "netsh interface portproxy show all", "fields": [], "timeout": 20,
    },
    {
        "id": "portproxy_add", "title": "افزودن فوروارد پورت", "category": "ports",
        "desc": "ترافیک یک پورت محلی را به آدرس و پورت دیگری هدایت می‌کند.",
        "shell": "cmd", "admin": True, "timeout": 25,
        "template": "netsh interface portproxy add v4tov4 listenport={lport} listenaddress=0.0.0.0 "
                    "connectport={cport} connectaddress={caddr}",
        "fields": [
            {"key": "lport", "label": "پورت شنونده", "type": "port", "default": "8080", "required": True},
            {"key": "caddr", "label": "آدرس مقصد", "type": "text", "default": "127.0.0.1", "required": True},
            {"key": "cport", "label": "پورت مقصد", "type": "port", "default": "3000", "required": True},
        ],
    },

    # ---------------------------------------------------------- مسیریابی
    {
        "id": "route_print", "title": "جدول مسیریابی", "category": "route",
        "desc": "همه‌ی مسیرهای فعال سیستم.",
        "shell": "cmd", "template": "route print", "fields": [], "timeout": 25,
    },
    {
        "id": "route_add", "title": "افزودن مسیر ثابت", "category": "route",
        "desc": "ترافیک یک زیرشبکه را از gateway مشخصی رد می‌کند.",
        "shell": "cmd", "admin": True, "timeout": 25,
        "template": "route -p add {dest} mask {mask} {gateway} metric {metric}",
        "fields": [
            {"key": "dest", "label": "شبکه‌ی مقصد", "type": "text", "default": "10.0.0.0", "required": True},
            {"key": "mask", "label": "ماسک", "type": "text", "default": "255.0.0.0", "required": True},
            {"key": "gateway", "label": "Gateway", "type": "text", "default": "192.168.1.1", "required": True},
            {"key": "metric", "label": "Metric", "type": "number", "default": "1"},
        ],
    },
    {
        "id": "route_delete", "title": "حذف مسیر", "category": "route",
        "desc": "یک مسیر ثابت را برمی‌دارد.",
        "shell": "cmd", "admin": True, "timeout": 25,
        "template": "route delete {dest}",
        "fields": [{"key": "dest", "label": "شبکه‌ی مقصد", "type": "text", "default": "", "required": True}],
    },
    {
        "id": "arp_a", "title": "جدول ARP", "category": "route",
        "desc": "نگاشت IP به MAC برای دستگاه‌های شبکه‌ی محلی.",
        "shell": "cmd", "template": "arp -a", "fields": [], "timeout": 20,
    },
    {
        "id": "arp_flush", "title": "پاک‌کردن جدول ARP", "category": "route",
        "desc": "نگاشت‌های کهنه را حذف می‌کند — رفع تداخل IP در LAN.",
        "shell": "cmd", "admin": True, "template": "arp -d *", "fields": [], "timeout": 20,
    },

    # ------------------------------------------------------------- بی‌سیم
    {
        "id": "wlan_interfaces", "title": "وضعیت اتصال Wi-Fi", "category": "wifi",
        "desc": "شبکه‌ی متصل، قدرت سیگنال، کانال و نرخ انتقال.",
        "shell": "cmd", "template": "netsh wlan show interfaces", "fields": [], "timeout": 20,
    },
    {
        "id": "wlan_profiles", "title": "شبکه‌های Wi-Fi ذخیره‌شده", "category": "wifi",
        "desc": "فهرست پروفایل‌های بی‌سیم ذخیره‌شده روی این دستگاه.",
        "shell": "cmd", "template": "netsh wlan show profiles", "fields": [], "timeout": 20,
    },
    {
        "id": "wlan_key", "title": "نمایش رمز یک شبکه", "category": "wifi",
        "desc": "رمز ذخیره‌شده‌ی یک شبکه‌ی Wi-Fi را آشکار می‌کند.",
        "shell": "cmd", "admin": True, "timeout": 20,
        "template": 'netsh wlan show profile name="{profile}" key=clear',
        "fields": [{"key": "profile", "label": "نام شبکه (SSID)", "type": "text", "default": "", "required": True}],
    },
    {
        "id": "wlan_networks", "title": "شبکه‌های اطراف", "category": "wifi",
        "desc": "همه‌ی شبکه‌های قابل‌مشاهده با BSSID، کانال و سیگنال.",
        "shell": "cmd", "template": "netsh wlan show networks mode=bssid", "fields": [], "timeout": 30,
    },
    {
        "id": "wlan_report", "title": "گزارش کامل بی‌سیم", "category": "wifi",
        "desc": "گزارش HTML مفصل از تاریخچه‌ی اتصال‌ها و خطاها می‌سازد.",
        "shell": "cmd", "admin": True, "template": "netsh wlan show wlanreport", "fields": [], "timeout": 90,
    },

    # ----------------------------------------------------------- فایروال
    {
        "id": "fw_status", "title": "وضعیت فایروال", "category": "firewall",
        "desc": "روشن/خاموش بودن فایروال در هر سه پروفایل.",
        "shell": "ps", "timeout": 25, "fields": [],
        "template": "Get-NetFirewallProfile | Format-Table Name,Enabled,DefaultInboundAction,DefaultOutboundAction -AutoSize",
    },
    {
        "id": "fw_allow_port", "title": "بازکردن یک پورت در فایروال", "category": "firewall",
        "desc": "قانون ورودی می‌سازد تا سرویس شما از شبکه در دسترس باشد.",
        "shell": "ps", "admin": True, "timeout": 30,
        "template": 'New-NetFirewallRule -DisplayName "{name}" -Direction Inbound -Action Allow '
                    "-Protocol {proto} -LocalPort {port}",
        "fields": [
            {"key": "name", "label": "نام قانون", "type": "text", "default": "Dev Server", "required": True},
            {"key": "port", "label": "پورت", "type": "port", "default": "3000", "required": True},
            {"key": "proto", "label": "پروتکل", "type": "select", "default": "TCP",
             "options": [("TCP", "TCP"), ("UDP", "UDP")]},
        ],
    },
    {
        "id": "fw_rules_enabled", "title": "قوانین فعال ورودی", "category": "firewall",
        "desc": "همه‌ی قوانین فعالِ جهت ورودی.",
        "shell": "ps", "timeout": 60, "fields": [],
        "template": "Get-NetFirewallRule -Direction Inbound -Enabled True | "
                    "Select-Object DisplayName,Action,Profile | Format-Table -AutoSize",
    },
    {
        "id": "fw_toggle", "title": "روشن/خاموش‌کردن فایروال", "category": "firewall",
        "desc": "همه‌ی پروفایل‌ها را یک‌جا تغییر می‌دهد. با احتیاط.",
        "shell": "ps", "admin": True, "timeout": 30,
        "template": "Set-NetFirewallProfile -Profile Domain,Public,Private -Enabled {state}",
        "fields": [{"key": "state", "label": "وضعیت", "type": "select", "default": "True",
                    "options": [("روشن", "True"), ("خاموش", "False")]}],
    },

    # ---------------------------------------------------------- پشته‌ی TCP
    {
        "id": "tcp_global", "title": "تنظیمات سراسری TCP", "category": "tcp",
        "desc": "autotuning، الگوریتم ازدحام، RSS، ECN و بقیه‌ی پارامترها.",
        "shell": "cmd", "template": "netsh interface tcp show global", "fields": [], "timeout": 25,
    },
    {
        "id": "tcp_autotune", "title": "تنظیم autotuning پنجره‌ی TCP", "category": "tcp",
        "desc": "روی خطوط پرسرعت و پرتاخیر، مقدار normal بهترین نتیجه را می‌دهد.",
        "shell": "cmd", "admin": True, "timeout": 25,
        "template": "netsh interface tcp set global autotuninglevel={level}",
        "fields": [{"key": "level", "label": "سطح", "type": "select", "default": "normal",
                    "options": [("normal (پیش‌فرض)", "normal"), ("disabled", "disabled"),
                                ("restricted", "restricted"), ("highlyrestricted", "highlyrestricted"),
                                ("experimental", "experimental")]}],
    },
    {
        "id": "tcp_settings_ps", "title": "پروفایل‌های TCP", "category": "tcp",
        "desc": "پروفایل‌های TCP ویندوز و الگوریتم ازدحام هرکدام.",
        "shell": "ps", "timeout": 25, "fields": [],
        "template": "Get-NetTCPSetting | Format-Table SettingName,CongestionProvider,AutoTuningLevelLocal -AutoSize",
    },
    {
        "id": "netstat_s", "title": "آمار پروتکل‌ها", "category": "tcp",
        "desc": "شمارش بسته‌ها، خطاها و اتصالات به تفکیک پروتکل.",
        "shell": "cmd", "template": "netstat -s", "fields": [], "timeout": 30,
    },

    # ---------------------------------------------------------- اشتراک/SMB
    {
        "id": "net_share", "title": "پوشه‌های به‌اشتراک‌گذاشته", "category": "share",
        "desc": "چه چیزی از این دستگاه روی شبکه به اشتراک گذاشته شده.",
        "shell": "cmd", "template": "net share", "fields": [], "timeout": 20,
    },
    {
        "id": "net_use", "title": "درایوهای شبکه‌ی متصل", "category": "share",
        "desc": "اتصال‌های SMB فعال این نشست.",
        "shell": "cmd", "template": "net use", "fields": [], "timeout": 20,
    },
    {
        "id": "smb_connections", "title": "نشست‌های SMB فعال", "category": "share",
        "desc": "چه کسی همین حالا به اشتراک‌های شما وصل است.",
        "shell": "ps", "admin": True, "timeout": 25, "fields": [],
        "template": "Get-SmbSession | Format-Table ClientComputerName,ClientUserName,NumOpens -AutoSize",
    },
    {
        "id": "nbtstat", "title": "نام‌های NetBIOS یک میزبان", "category": "share",
        "desc": "جدول نام NetBIOS دستگاه مقابل.",
        "shell": "cmd", "timeout": 25,
        "template": "nbtstat -A {host}",
        "fields": [_host("192.168.1.1", "IP دستگاه")],
    },

    # ------------------------------------------------------------- تعمیر
    {
        "id": "winsock_reset", "title": "بازنشانی Winsock", "category": "repair",
        "desc": "لایه‌ی سوکت ویندوز را به حالت اولیه برمی‌گرداند. نیازمند ری‌استارت.",
        "shell": "cmd", "admin": True, "template": "netsh winsock reset", "fields": [], "timeout": 40,
    },
    {
        "id": "ip_reset", "title": "بازنشانی پشته‌ی TCP/IP", "category": "repair",
        "desc": "کل پیکربندی IP را پیش‌فرض می‌کند. نیازمند ری‌استارت.",
        "shell": "cmd", "admin": True, "template": "netsh int ip reset", "fields": [], "timeout": 40,
    },
    {
        "id": "netbios_reload", "title": "بازنشانی کش NetBIOS", "category": "repair",
        "desc": "کش نام‌های شبکه‌ی محلی را نو می‌کند.",
        "shell": "cmd", "admin": True, "template": "nbtstat -R", "fields": [], "timeout": 25,
    },
    {
        "id": "restart_adapter", "title": "ری‌استارت کارت شبکه", "category": "repair",
        "desc": "سریع‌ترین راه رفع اتصالِ گیرکرده، بدون ری‌استارت ویندوز.",
        "shell": "ps", "admin": True, "timeout": 60,
        "template": 'Restart-NetAdapter -Name "{adapter}" -Confirm:$false',
        "fields": [_adapter()],
    },
    {
        "id": "dns_service_restart", "title": "ری‌استارت سرویس DNS Client", "category": "repair",
        "desc": "وقتی کش DNS خراب می‌شود و flush جواب نمی‌دهد.",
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
            return "", f"فیلد «{field['label']}» الزامی است."
        values[key] = value
    try:
        line = command["template"].format(**values)
    except KeyError as exc:
        return "", f"مقدار {exc} داده نشده است."
    return " ".join(line.split()), ""
