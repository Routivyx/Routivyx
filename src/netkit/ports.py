#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""پورت‌ها و اتصالات: اتصالات زنده، «چه چیزی پورت من را گرفته؟»، اسکن،
port-proxy و کشف دستگاه‌های شبکه.

این ماژول عمدتاً برای برنامه‌نویس‌هاست: پرتکرارترین دردسر روزانه، پیام
`EADDRINUSE: port 3000 already in use` است و اینجا با دو کلیک حل می‌شود.
"""

from i18n import tr

import ipaddress
import re
import socket
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

from .runner import IS_WINDOWS, run
from . import routing

#: پورت‌های پرکاربرد با برچسب — هم برای اسکنر، هم برای «این پورت چیست؟»
WELL_KNOWN = {
    20: "FTP-Data", 21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS",
    67: "DHCP", 68: "DHCP", 69: "TFTP", 80: "HTTP", 110: "POP3", 123: "NTP",
    135: "RPC", 137: "NetBIOS", 139: "NetBIOS", 143: "IMAP", 161: "SNMP",
    389: "LDAP", 443: "HTTPS", 445: "SMB", 465: "SMTPS", 514: "Syslog",
    587: "SMTP", 993: "IMAPS", 995: "POP3S", 1080: "SOCKS", 1194: "OpenVPN",
    1433: "MSSQL", 1521: "Oracle", 1723: "PPTP", 2049: "NFS", 2375: "Docker",
    2376: "Docker TLS", 3000: "Node/Dev", 3306: "MySQL", 3389: "RDP",
    4200: "Angular", 5000: "Flask/Dev", 5173: "Vite", 5432: "PostgreSQL",
    5672: "RabbitMQ", 5900: "VNC", 6379: "Redis", 8000: "HTTP-Alt",
    8080: "HTTP-Proxy", 8443: "HTTPS-Alt", 8888: "Jupyter", 9000: "PHP-FPM",
    9090: "Prometheus", 9200: "Elasticsearch", 11211: "Memcached",
    25565: "Minecraft", 27015: "Source Engine", 27017: "MongoDB",
}

#: مجموعه‌های آماده برای اسکنر — کاربر نباید مجبور باشد پورت‌ها را حفظ باشد.
SCAN_PRESETS = {
    tr('پرکاربرد'): [21, 22, 23, 25, 53, 80, 110, 143, 443, 445, 587, 993, 995, 3389, 8080],
    tr('توسعه (Dev)'): [3000, 3001, 4200, 5000, 5173, 5432, 3306, 6379, 8000, 8080, 8888, 9000, 27017],
    tr('بازی'): [25565, 27015, 27016, 7777, 7778, 3074, 3478, 3479, 3480, 6672],
    tr('مدیریت شبکه'): [22, 23, 80, 161, 443, 445, 3389, 5900, 8291, 8728],
}

_PROTO_NAMES = {
    (socket.AF_INET, socket.SOCK_STREAM): "TCP",
    (socket.AF_INET6, socket.SOCK_STREAM): "TCP6",
    (socket.AF_INET, socket.SOCK_DGRAM): "UDP",
    (socket.AF_INET6, socket.SOCK_DGRAM): "UDP6",
}


# ---------------------------------------------------------------------------
# اتصالات زنده
# ---------------------------------------------------------------------------

def list_connections(kind="inet", listening_only=False):
    """همه‌ی سوکت‌های باز با نام فرایند صاحبشان.

    هر آیتم: proto, local, lport, remote, rport, status, pid, process, service.
    """
    try:
        import psutil
    except ImportError:
        return []
    try:
        conns = psutil.net_connections(kind=kind)
    except (PermissionError, psutil.AccessDenied):
        # بدون دسترسی ادمین ویندوز فقط سوکت‌های همین کاربر را می‌دهد.
        try:
            conns = psutil.net_connections(kind="inet4")
        except Exception:
            return []
    except Exception:
        return []

    names = _process_name_map()
    rows = []
    for c in conns:
        if listening_only and c.status != psutil.CONN_LISTEN:
            continue
        laddr = c.laddr.ip if c.laddr else ""
        lport = c.laddr.port if c.laddr else 0
        raddr = c.raddr.ip if c.raddr else ""
        rport = c.raddr.port if c.raddr else 0
        rows.append({
            "proto": _PROTO_NAMES.get((c.family, c.type), "?"),
            "local": laddr, "lport": lport,
            "remote": raddr, "rport": rport,
            "status": c.status or "—",
            "pid": c.pid or 0,
            "process": names.get(c.pid, "—" if c.pid else "System"),
            "service": WELL_KNOWN.get(lport) or WELL_KNOWN.get(rport) or "",
        })
    rows.sort(key=lambda r: (r["status"] != "LISTEN", r["lport"]))
    return rows


def _process_name_map():
    """یک‌بار همه‌ی نام فرایندها را می‌گیرد.

    فراخوانی `Process(pid).name()` به‌ازای هر اتصال، روی سیستمی با ۵۰۰ سوکت
    باز، صدها بار به هسته می‌رود و صفحه را قفل می‌کند؛ این نگاشت یک‌باره همان
    را به یک پیمایش تبدیل می‌کند.
    """
    try:
        import psutil
    except ImportError:
        return {}
    mapping = {}
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            mapping[proc.info["pid"]] = proc.info["name"] or "—"
        except Exception:
            continue
    return mapping


def process_details(pid):
    try:
        import psutil
        proc = psutil.Process(pid)
        with proc.oneshot():
            return {
                "pid": pid, "name": proc.name(), "exe": proc.exe() or "",
                "cmdline": " ".join(proc.cmdline()), "user": proc.username(),
                "started": proc.create_time(), "cpu": proc.cpu_percent(),
                "memory": proc.memory_info().rss,
            }
    except Exception as exc:  # noqa: BLE001
        return {"pid": pid, "error": str(exc)}


def kill_process(pid, force=True):
    """فرایندی که پورت را گرفته می‌بندد."""
    try:
        import psutil
        proc = psutil.Process(int(pid))
        name = proc.name()
        proc.kill() if force else proc.terminate()
        proc.wait(timeout=5)
        return True, tr('فرایند «{}» (PID {}) بسته شد.').format(name, pid)
    except Exception as exc:  # noqa: BLE001
        # روی ویندوز بعضی فرایندها فقط با taskkill و دسترسی بالا بسته می‌شوند.
        code, out = run(f"taskkill /PID {int(pid)} /F /T", timeout=15)
        if code == 0:
            return True, tr('فرایند PID {} بسته شد.').format(pid)
        return False, tr('بستن فرایند ناموفق بود: {}').format(exc)


def who_uses_port(port, proto="TCP"):
    """چه فرایندهایی روی این پورت گوش می‌دهند یا اتصال دارند."""
    port = int(port)
    matches = []
    for row in list_connections():
        if row["lport"] == port and row["proto"].startswith(proto.upper()[:3]):
            matches.append(row)
    return matches


def is_port_free(port):
    """آیا می‌شود همین حالا روی این پورت listen کرد؟"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
        try:
            sock.bind(("0.0.0.0", int(port)))
            return True
        except OSError:
            return False


# ---------------------------------------------------------------------------
# بررسی و اسکن پورت
# ---------------------------------------------------------------------------

def check_remote_port(host, port, timeout=1.5):
    """یک اتصال TCP واقعی می‌زند. خروجی: `(open, latency_ms, error)`."""
    start = time.perf_counter()
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True, round((time.perf_counter() - start) * 1000, 1), ""
    except socket.timeout:
        return False, 0.0, "timeout"
    except OSError as exc:
        return False, 0.0, getattr(exc, "strerror", None) or str(exc)


def grab_banner(host, port, timeout=2.0):
    """بنر سرویس را می‌خواند (SSH/SMTP/FTP خودشان بنر می‌فرستند)."""
    try:
        with socket.create_connection((host, int(port)), timeout=timeout) as sock:
            sock.settimeout(timeout)
            data = sock.recv(256)
            return data.decode("utf-8", "replace").strip()
    except Exception:
        return ""


def scan_ports(host, ports, timeout=0.8, workers=100, on_result=None, should_stop=None):
    """چند پورت را موازی اسکن می‌کند.

    `on_result(port, is_open, latency)` بعد از هر پورت صدا زده می‌شود تا UI
    بتواند نتایج را زنده نشان دهد به‌جای اینکه تا آخر کار خالی بماند.
    """
    open_ports = []

    def probe(port):
        if should_stop and should_stop():
            return None
        is_open, latency, _ = check_remote_port(host, port, timeout)
        if on_result:
            on_result(port, is_open, latency)
        return (port, latency) if is_open else None

    with ThreadPoolExecutor(max_workers=max(1, min(workers, 250))) as pool:
        for result in pool.map(probe, ports):
            if result:
                open_ports.append({"port": result[0], "latency": result[1],
                                   "service": WELL_KNOWN.get(result[0], "")})
    open_ports.sort(key=lambda p: p["port"])
    return open_ports


def parse_port_spec(spec):
    """رشته‌ی «۸۰,۴۴۳,۸۰۰۰-۸۱۰۰» را به لیست پورت تبدیل می‌کند."""
    ports = set()
    for chunk in re.split(r"[,\s]+", (spec or "").strip()):
        if not chunk:
            continue
        if "-" in chunk:
            lo, _, hi = chunk.partition("-")
            try:
                lo, hi = int(lo), int(hi)
            except ValueError:
                continue
            if lo > hi:
                lo, hi = hi, lo
            ports.update(range(max(1, lo), min(65535, hi) + 1))
        else:
            try:
                value = int(chunk)
            except ValueError:
                continue
            if 1 <= value <= 65535:
                ports.add(value)
    return sorted(ports)


# ---------------------------------------------------------------------------
# Port proxy (netsh interface portproxy)
# ---------------------------------------------------------------------------

def list_portproxy():
    """قوانین فوروارد پورت. کاربرد کلاسیک: رساندن سرویسِ داخل WSL به شبکه‌ی LAN."""
    if not IS_WINDOWS:
        return []
    code, out = run("netsh interface portproxy show all", timeout=15)
    if code != 0:
        return []
    rules = []
    pattern = re.compile(r"^\s*(\S+)\s+(\d+)\s+(\S+)\s+(\d+)\s*$")
    for line in out.split("\n"):
        m = pattern.match(line)
        if m and m.group(2).isdigit():
            rules.append({
                "listen_address": m.group(1), "listen_port": int(m.group(2)),
                "connect_address": m.group(3), "connect_port": int(m.group(4)),
            })
    return rules


def add_portproxy(listen_port, connect_address, connect_port, listen_address="0.0.0.0"):
    cmd = (f"netsh interface portproxy add v4tov4 listenport={int(listen_port)} "
           f"listenaddress={listen_address} connectport={int(connect_port)} "
           f"connectaddress={connect_address}")
    code, out = run(cmd, timeout=20)
    if code == 0:
        return True, tr('فوروارد {} → {}:{} اضافه شد.').format(listen_port, connect_address, connect_port)
    return False, out.strip() or tr('افزودن فوروارد ناموفق بود (دسترسی ادمین لازم است).')


def delete_portproxy(listen_port, listen_address="0.0.0.0"):
    code, out = run(f"netsh interface portproxy delete v4tov4 "
                    f"listenport={int(listen_port)} listenaddress={listen_address}", timeout=20)
    return code == 0, out.strip() or tr('قانون فوروارد حذف شد.')


# ---------------------------------------------------------------------------
# کشف دستگاه‌های شبکه
# ---------------------------------------------------------------------------

def local_subnet():
    """زیرشبکه‌ی کارت فعال، مثلاً `192.168.1.0/24`."""
    from . import adapters
    for adapter in adapters.list_adapters(include_down=False):
        if adapter["ipv4"] and adapter["gateway"]:
            try:
                return str(ipaddress.IPv4Network(f"{adapter['ipv4']}/{adapter['prefix'] or 24}", strict=False))
            except Exception:
                continue
    return ""


def discover_devices(subnet=None, timeout=0.35, workers=120, on_progress=None, should_stop=None):
    """دستگاه‌های زنده‌ی شبکه‌ی محلی را پیدا می‌کند.

    روش: یک sweep پینگ سریع برای پرکردن جدول ARP، بعد خواندن همان جدول (که
    MAC و سازنده را هم می‌دهد) و آخر تلاش برای resolve معکوس نام. اسکن‌های
    بزرگ‌تر از /24 عمداً مسدود شده‌اند — یک /16 یعنی ۶۵ هزار پروب.
    """
    subnet = subnet or local_subnet()
    if not subnet:
        return []
    try:
        network = ipaddress.IPv4Network(subnet, strict=False)
    except Exception:
        return []
    if network.num_addresses > 1024:
        return []

    hosts = list(network.hosts())
    total = len(hosts)
    done = {"n": 0}

    def probe(ip):
        if should_stop and should_stop():
            return
        _ping_quick(str(ip), timeout)
        done["n"] += 1
        if on_progress:
            on_progress(done["n"], total)

    with ThreadPoolExecutor(max_workers=max(1, min(workers, 250))) as pool:
        list(pool.map(probe, hosts))

    arp = {e["ip"]: e for e in routing.list_arp()}
    devices = []
    for ip in hosts:
        entry = arp.get(str(ip))
        if not entry or entry["mac"] in ("", "FF:FF:FF:FF:FF:FF"):
            continue
        if str(entry.get("state", "")).lower() in ("unreachable", "incomplete"):
            continue
        devices.append({
            "ip": str(ip), "mac": entry["mac"],
            "vendor": entry.get("vendor") or "",
            "hostname": _reverse_name(str(ip)),
            "state": entry.get("state", ""),
        })
    return devices


def _ping_quick(ip, timeout):
    try:
        ip_str = str(ipaddress.ip_address(str(ip).strip()))
    except ValueError:
        return
    if IS_WINDOWS:
        cmd = ["ping", "-n", "1", "-w", str(max(100, int(timeout * 1000))), ip_str]
    else:
        cmd = ["ping", "-c", "1", "-W", str(max(1, int(timeout))), ip_str]
    try:
        subprocess.run(cmd, shell=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=timeout + 1.5,
                       creationflags=(subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0))
    except Exception:
        pass


def _reverse_name(ip):
    try:
        socket.setdefaulttimeout(0.6)
        return socket.gethostbyaddr(ip)[0]
    except Exception:
        return ""
    finally:
        socket.setdefaulttimeout(None)
