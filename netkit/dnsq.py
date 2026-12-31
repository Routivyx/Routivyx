#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ریزولور DNS خالصِ پایتون + DNS-over-HTTPS.

چرا دستی نوشته شده و از `nslookup` استفاده نمی‌کنیم؟ چون خروجی nslookup روی
ویندوزِ غیرانگلیسی ترجمه می‌شود، TTL نمی‌دهد، و رکوردهایی مثل SRV/CAA را ناقص
نشان می‌دهد. ساختن پرس‌وجوی خام DNS حدود ۲۰۰ خط است و در عوض داده‌ی دقیق،
زبان‌مستقل و با TTL می‌دهد — و امکان می‌دهد پرس‌وجو را عمداً به یک ریزولورِ
انتخابی بفرستیم (لازمه‌ی مقایسه‌ی DNSها و تست نشتی).
"""

from i18n import tr

import json
import random
import socket
import struct
import time
import urllib.parse
import urllib.request

#: نوع رکوردهای پشتیبانی‌شده و کد عددی‌شان در پروتکل DNS.
RECORD_TYPES = {
    "A": 1, "NS": 2, "CNAME": 5, "SOA": 6, "PTR": 12, "MX": 15,
    "TXT": 16, "AAAA": 28, "SRV": 33, "CAA": 257, "ANY": 255,
}
_TYPE_NAMES = {v: k for k, v in RECORD_TYPES.items()}

RCODES = {
    0: "NOERROR", 1: "FORMERR", 2: "SERVFAIL", 3: "NXDOMAIN",
    4: "NOTIMP", 5: "REFUSED",
}

#: ریزولورهای عمومی که در UI به‌عنوان «سرور پرس‌وجو» پیشنهاد می‌شوند.
PUBLIC_RESOLVERS = [
    (tr('سیستم (پیش‌فرض)'), ""),
    ("Cloudflare", "1.1.1.1"),
    ("Google", "8.8.8.8"),
    ("Quad9", "9.9.9.9"),
    ("OpenDNS", "208.67.222.222"),
    ("AdGuard", "94.140.14.14"),
    ("Shecan", "178.22.122.100"),
    ("Electro", "78.157.42.100"),
]

DOH_PROVIDERS = {
    "Cloudflare": "https://cloudflare-dns.com/dns-query",
    "Google": "https://dns.google/resolve",
    "Quad9": "https://dns.quad9.net:5053/dns-query",
}


class DNSError(Exception):
    pass


# ---------------------------------------------------------------------------
# ساخت و تجزیه‌ی بسته
# ---------------------------------------------------------------------------

def _encode_name(name):
    parts = [p for p in name.strip(".").split(".") if p]
    out = b""
    for part in parts:
        encoded = part.encode("idna") if any(ord(c) > 127 for c in part) else part.encode("ascii")
        if len(encoded) > 63:
            raise DNSError(tr('هر بخش از نام دامنه حداکثر ۶۳ کاراکتر است.'))
        out += bytes([len(encoded)]) + encoded
    return out + b"\x00"


def _decode_name(data, offset):
    """نام را با پشتیبانی از فشرده‌سازی اشاره‌گر (pointer compression) می‌خواند.

    برمی‌گرداند `(name, next_offset)`؛ `next_offset` همیشه موقعیتِ بعد از
    نامِ *درجا* است، نه بعد از مقصدِ اشاره‌گر.
    """
    labels, jumped, original = [], False, offset
    guard = 0
    while True:
        guard += 1
        if guard > 128 or offset >= len(data):
            raise DNSError(tr('بسته‌ی DNS خراب است.'))
        length = data[offset]
        if length & 0xC0 == 0xC0:
            pointer = struct.unpack("!H", data[offset:offset + 2])[0] & 0x3FFF
            if not jumped:
                original = offset + 2
                jumped = True
            offset = pointer
            continue
        offset += 1
        if length == 0:
            break
        labels.append(data[offset:offset + length].decode("utf-8", "replace"))
        offset += length
    return ".".join(labels), (original if jumped else offset)


def _build_query(name, rtype, want_recursion=True):
    tid = random.randint(0, 0xFFFF)
    flags = 0x0100 if want_recursion else 0x0000
    header = struct.pack("!HHHHHH", tid, flags, 1, 0, 0, 0)
    question = _encode_name(name) + struct.pack("!HH", rtype, 1)
    return tid, header + question


def _parse_rdata(rtype, data, offset, length):
    """محتوای یک رکورد را بر اساس نوعش به رشته‌ی خوانا تبدیل می‌کند."""
    end = offset + length
    if rtype == 1 and length == 4:
        return socket.inet_ntop(socket.AF_INET, data[offset:end])
    if rtype == 28 and length == 16:
        return socket.inet_ntop(socket.AF_INET6, data[offset:end])
    if rtype in (2, 5, 12):
        return _decode_name(data, offset)[0]
    if rtype == 15:
        priority = struct.unpack("!H", data[offset:offset + 2])[0]
        return f"{priority} {_decode_name(data, offset + 2)[0]}"
    if rtype == 16:
        chunks, pos = [], offset
        while pos < end:
            size = data[pos]
            chunks.append(data[pos + 1:pos + 1 + size].decode("utf-8", "replace"))
            pos += 1 + size
        return "".join(chunks)
    if rtype == 6:
        primary, pos = _decode_name(data, offset)
        mailbox, pos = _decode_name(data, pos)
        serial, refresh, retry, expire, minimum = struct.unpack("!IIIII", data[pos:pos + 20])
        return f"{primary} {mailbox} serial={serial} refresh={refresh} retry={retry} expire={expire} min={minimum}"
    if rtype == 33:
        priority, weight, port = struct.unpack("!HHH", data[offset:offset + 6])
        return f"{priority} {weight} {port} {_decode_name(data, offset + 6)[0]}"
    if rtype == 257:
        flags = data[offset]
        tag_len = data[offset + 1]
        tag = data[offset + 2:offset + 2 + tag_len].decode("ascii", "replace")
        value = data[offset + 2 + tag_len:end].decode("utf-8", "replace")
        return f"{flags} {tag} \"{value}\""
    return data[offset:end].hex()


def _parse_response(data):
    if len(data) < 12:
        raise DNSError(tr('پاسخ DNS ناقص است.'))
    _, flags, qd, an, ns, ar = struct.unpack("!HHHHHH", data[:12])
    rcode = flags & 0x0F
    offset = 12
    for _ in range(qd):
        _, offset = _decode_name(data, offset)
        offset += 4

    def read_section(count):
        nonlocal offset
        records = []
        for _ in range(count):
            name, offset = _decode_name(data, offset)
            rtype, rclass, ttl, rdlength = struct.unpack("!HHIH", data[offset:offset + 10])
            offset += 10
            try:
                value = _parse_rdata(rtype, data, offset, rdlength)
            except Exception:
                value = data[offset:offset + rdlength].hex()
            offset += rdlength
            records.append({"name": name, "type": _TYPE_NAMES.get(rtype, str(rtype)),
                            "ttl": ttl, "value": value, "class": rclass})
        return records

    answers = read_section(an)
    authority = read_section(ns)
    additional = read_section(ar)
    return {
        "rcode": rcode,
        "status": RCODES.get(rcode, f"RCODE {rcode}"),
        "authoritative": bool(flags & 0x0400),
        "truncated": bool(flags & 0x0200),
        "recursion_available": bool(flags & 0x0080),
        "answers": answers,
        "authority": authority,
        "additional": additional,
    }


# ---------------------------------------------------------------------------
# API عمومی
# ---------------------------------------------------------------------------

def system_resolver():
    """اولین DNS تنظیم‌شده روی کارت شبکه‌ی فعال."""
    try:
        from . import adapters
        for adapter in adapters.list_adapters(include_down=False):
            if adapter["dns"]:
                return adapter["dns"][0]
    except Exception:
        pass
    return "1.1.1.1"


def query(name, rtype="A", server="", timeout=3.0, use_tcp=False):
    """یک پرس‌وجوی DNS می‌فرستد و پاسخ ساخت‌یافته برمی‌گرداند.

    خروجی شامل `elapsed_ms` است تا بشود ریزولورها را از نظر سرعت مقایسه کرد.
    اگر پاسخ UDP کوتاه‌شده (truncated) باشد خودکار روی TCP دوباره می‌پرسد —
    وگرنه رکوردهای TXT بلند (SPF/DKIM) همیشه ناقص برمی‌گشتند.
    """
    name = (name or "").strip()
    if not name:
        raise DNSError(tr('نام دامنه خالی است.'))
    rtype_code = RECORD_TYPES.get(rtype.upper())
    if rtype_code is None:
        raise DNSError(tr('نوع رکورد «{}» پشتیبانی نمی‌شود.').format(rtype))
    server = (server or "").strip() or system_resolver()

    _, packet = _build_query(name, rtype_code)
    started = time.perf_counter()

    if use_tcp:
        result = _query_tcp(packet, server, timeout)
    else:
        try:
            result = _query_udp(packet, server, timeout)
        except DNSError:
            result = _query_tcp(packet, server, timeout)
        if result.get("truncated"):
            result = _query_tcp(packet, server, timeout)

    result["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 1)
    result["server"] = server
    result["query"] = name
    result["type"] = rtype.upper()
    return result


def _query_udp(packet, server, timeout):
    family = socket.AF_INET6 if ":" in server else socket.AF_INET
    with socket.socket(family, socket.SOCK_DGRAM) as sock:
        sock.settimeout(timeout)
        try:
            sock.connect((server, 53))
            sock.send(packet)
            data = sock.recv(4096)
        except socket.timeout:
            raise DNSError(tr('سرور {} پاسخ نداد (timeout).').format(server))
        except OSError as exc:
            raise DNSError(tr('ارتباط با {} برقرار نشد: {}').format(server, exc))
    if len(data) < 12 or packet[:2] != data[:2] or not data[2] & 128:
        raise DNSError(tr('پاسخ نامعتبر'))
    return _parse_response(data)


def _query_tcp(packet, server, timeout):
    try:
        with socket.create_connection((server, 53), timeout=timeout) as sock:
            sock.settimeout(timeout)
            sock.sendall(struct.pack("!H", len(packet)) + packet)
            header = _recv_exact(sock, 2)
            size = struct.unpack("!H", header)[0]
            data = _recv_exact(sock, size)
    except socket.timeout:
        raise DNSError(tr('سرور {} پاسخ نداد (timeout).').format(server))
    except OSError as exc:
        raise DNSError(tr('ارتباط TCP با {} برقرار نشد: {}').format(server, exc))
    if len(data) < 12 or packet[:2] != data[:2] or not data[2] & 128:
        raise DNSError(tr('پاسخ نامعتبر'))
    return _parse_response(data)


def _recv_exact(sock, size):
    chunks, remaining = [], size
    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            raise DNSError(tr('اتصال پیش از دریافت کامل پاسخ بسته شد.'))
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def query_all(name, server="", types=("A", "AAAA", "CNAME", "MX", "NS", "TXT", "SOA"), timeout=3.0):
    """چند نوع رکورد را پشت‌سرهم می‌پرسد — نمای «همه‌چیزِ این دامنه»."""
    results = []
    for rtype in types:
        try:
            results.append(query(name, rtype, server, timeout))
        except DNSError as exc:
            results.append({"type": rtype, "status": "ERROR", "answers": [],
                            "error": str(exc), "elapsed_ms": 0, "server": server, "query": name})
    return results


def reverse(ip, server="", timeout=3.0):
    """PTR: از IP به نام."""
    try:
        parts = ip.strip().split(".")
        if len(parts) != 4:
            raise ValueError
        arpa = ".".join(reversed(parts)) + ".in-addr.arpa"
    except Exception:
        raise DNSError(tr('فقط IPv4 برای جست‌وجوی معکوس پشتیبانی می‌شود.'))
    return query(arpa, "PTR", server, timeout)


def doh_query(name, rtype="A", provider="Cloudflare", timeout=6.0):
    """پرس‌وجو از راه DNS-over-HTTPS (رمزنگاری‌شده، مقاوم در برابر شنود ISP)."""
    base = DOH_PROVIDERS.get(provider, DOH_PROVIDERS["Cloudflare"])
    url = f"{base}?{urllib.parse.urlencode({'name': name, 'type': rtype.upper()})}"
    request = urllib.request.Request(url, headers={"Accept": "application/dns-json",
                                                   "User-Agent": "Routivyx"})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8", "replace"))
    except Exception as exc:  # noqa: BLE001
        raise DNSError(tr('پرس‌وجوی DoH ناموفق بود: {}').format(exc))
    answers = [{
        "name": a.get("name", ""), "type": _TYPE_NAMES.get(a.get("type"), str(a.get("type"))),
        "ttl": a.get("TTL", 0), "value": a.get("data", ""),
    } for a in payload.get("Answer", [])]
    return {
        "status": RCODES.get(payload.get("Status", 0), str(payload.get("Status"))),
        "rcode": payload.get("Status", 0), "answers": answers,
        "authority": [], "additional": [],
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
        "server": f"DoH · {provider}", "query": name, "type": rtype.upper(),
    }


def compare_resolvers(name, resolvers=None, rtype="A", timeout=2.5):
    """یک دامنه را از چند ریزولور می‌پرسد تا تفاوت پاسخ و سرعت دیده شود.

    این دقیقاً همان چیزی است که تشخیص می‌دهد یک دامنه توسط ISP دستکاری
    (DNS poisoning) شده یا نه: اگر Cloudflare یک IP بدهد و DNS مودم چیز
    دیگری، جوابِ ISP جعلی است.
    """
    resolvers = resolvers or [ip for _, ip in PUBLIC_RESOLVERS if ip]
    rows = []
    for server in resolvers:
        try:
            result = query(name, rtype, server, timeout)
            rows.append({
                "server": server, "status": result["status"],
                "ms": result["elapsed_ms"],
                "values": [a["value"] for a in result["answers"] if a["type"] == rtype.upper()],
                "error": "",
            })
        except DNSError as exc:
            rows.append({"server": server, "status": "ERROR", "ms": 0, "values": [], "error": str(exc)})
    return rows
