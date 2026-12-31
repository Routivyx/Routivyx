#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""عیب‌یابی: پینگ، MTR، پایش کیفیت، سرعت‌سنج، بازرسی TLS و تستر HTTP."""

from i18n import tr

import http.client
import json
import re
import socket
import ssl
import statistics
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from .runner import IS_WINDOWS, run, stream

#: زمانِ پاسخ در خروجی ping به شکل «time=12ms» یا «زمان=12ms» می‌آید؛ خودِ
#: برچسب ترجمه می‌شود ولی `=`/`<` و `ms` ثابت می‌مانند، پس فقط به آن‌ها تکیه می‌کنیم.
_PING_TIME_RE = re.compile(r"[=<]\s*(\d+(?:[.,]\d+)?)\s*ms", re.IGNORECASE)
_IP_RE = re.compile(r"\b(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})\b")


# ---------------------------------------------------------------------------
# پینگ
# ---------------------------------------------------------------------------

def ping_once(host, timeout_ms=1000, size=32):
    """یک بسته‌ی ICMP می‌فرستد. خروجی: میلی‌ثانیه، یا `None` اگر پاسخی نیامد."""
    if IS_WINDOWS:
        cmd = f"ping -n 1 -w {int(timeout_ms)} -l {int(size)} {host}"
    else:
        cmd = f"ping -c 1 -W {max(1, int(timeout_ms / 1000))} -s {int(size)} {host}"
    code, out = run(cmd, timeout=(timeout_ms / 1000) + 4)
    if code != 0:
        return None
    # ویندوز برای «Destination host unreachable» هم کد ۰ برمی‌گرداند ولی خط
    # زمان ندارد — پس صرفِ کد خروج کافی نیست و باید واقعاً زمان را پیدا کنیم.
    match = _PING_TIME_RE.search(out)
    if not match:
        return None
    try:
        return float(match.group(1).replace(",", "."))
    except ValueError:
        return None


def tcp_ping(host, port=443, timeout=2.0):
    """تاخیر لایه‌ی TCP — وقتی مقصد ICMP را بلاک می‌کند (اکثر CDNها) کار می‌دهد."""
    start = time.perf_counter()
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return round((time.perf_counter() - start) * 1000, 1)
    except OSError:
        return None


def ping_series(host, count=10, timeout_ms=1000, interval=0.2, on_sample=None, should_stop=None):
    """چند پینگ پشت‌سرهم + آمار کامل کیفیت.

    خروجی: sent, received, loss, min, avg, max, jitter, mos, samples.
    """
    samples = []
    for index in range(count):
        if should_stop and should_stop():
            break
        value = ping_once(host, timeout_ms)
        samples.append(value)
        if on_sample:
            on_sample(index + 1, value)
        if interval and index < count - 1:
            time.sleep(interval)
    return summarize(samples)


def summarize(samples):
    """آمار کیفیت از روی نمونه‌های پینگ (None = بسته‌ی گم‌شده)."""
    got = [s for s in samples if s is not None]
    sent = len(samples)
    received = len(got)
    loss = round((sent - received) / sent * 100, 1) if sent else 0.0
    jitter = 0.0
    if len(got) > 1:
        # jitter را به‌صورت میانگین قدرمطلقِ اختلاف نمونه‌های متوالی حساب
        # می‌کنیم (همان تعریف RFC 3550)، نه انحراف معیار — چون آنچه بازی و
        # تماس صوتی را خراب می‌کند، پرش لحظه‌ای است نه پراکندگی کلی.
        deltas = [abs(got[i] - got[i - 1]) for i in range(1, len(got))]
        jitter = round(statistics.fmean(deltas), 1)
    return {
        "sent": sent, "received": received, "loss": loss,
        "min": round(min(got), 1) if got else 0.0,
        "avg": round(statistics.fmean(got), 1) if got else 0.0,
        "max": round(max(got), 1) if got else 0.0,
        "jitter": jitter,
        "mos": mos_score(statistics.fmean(got) if got else 0, jitter, loss),
        "samples": samples,
    }


def mos_score(latency, jitter, loss):
    """نمره‌ی کیفیت مکالمه (MOS) بین ۱ تا ۵ — مدل ساده‌شده‌ی E-Model ITU G.107.

    برای کاربر خیلی گویاتر از سه عدد جداست: «۴.۲ از ۵» یعنی تماس تصویری و
    بازی آنلاین روان است؛ زیر ۳ یعنی قطعاً لگ حس می‌شود.
    """
    if not latency:
        return 0.0
    effective_latency = latency + jitter * 2 + 10
    if effective_latency < 160:
        r_value = 93.2 - (effective_latency / 40)
    else:
        r_value = 93.2 - (effective_latency - 120) / 10
    r_value -= loss * 2.5
    r_value = max(0.0, min(100.0, r_value))
    mos = 1 + 0.035 * r_value + r_value * (r_value - 60) * (100 - r_value) * 7e-6
    return round(max(1.0, min(5.0, mos)), 2)


def quality_label(mos):
    if mos >= 4.3:
        return tr('عالی'), "success"
    if mos >= 4.0:
        return tr('خوب'), "primary_lime"
    if mos >= 3.6:
        return tr('قابل‌قبول'), "warning"
    if mos > 0:
        return tr('ضعیف'), "danger"
    return "—", "muted_text"


def ping_many(hosts, timeout_ms=1200, workers=8):
    """چند مقصد را هم‌زمان پینگ می‌کند: `{host: ms|None}`."""
    results = {}
    with ThreadPoolExecutor(max_workers=max(1, min(workers, 32))) as pool:
        for host, value in zip(hosts, pool.map(lambda h: ping_once(h, timeout_ms), hosts)):
            results[host] = value
    return results


# ---------------------------------------------------------------------------
# MTR — ردیابی مسیر + پایش هر هاپ
# ---------------------------------------------------------------------------

def trace_hops(host, max_hops=20, timeout_ms=1200, on_hop=None, should_stop=None):
    """هاپ‌های مسیر تا مقصد را پیدا می‌کند (به‌صورت جریانی).

    هر هاپ: `{"index": n, "ip": "1.2.3.4"|"", "raw": "خط خام"}`.
    """
    hops = []
    cmd = (f"tracert -d -h {int(max_hops)} -w {int(timeout_ms)} {host}" if IS_WINDOWS
           else f"traceroute -n -m {int(max_hops)} {host}")

    def handle(line):
        if should_stop and should_stop():
            return
        match = re.match(r"^\s*(\d{1,2})\s+(.*)$", line)
        if not match:
            return
        index = int(match.group(1))
        rest = match.group(2)
        ips = _IP_RE.findall(rest)
        hop = {"index": index, "ip": ips[-1] if ips else "", "raw": line.strip()}
        hops.append(hop)
        if on_hop:
            on_hop(hop)

    stream(cmd, handle, timeout=max_hops * 4 + 20)
    return hops


def mtr(host, cycles=10, max_hops=20, on_update=None, should_stop=None, interval=0.4):
    """MTR واقعی: اول مسیر را کشف، بعد هر هاپ را چندبار پینگ و آمار می‌گیرد.

    `on_update(rows)` بعد از هر دور صدا زده می‌شود تا جدول زنده به‌روز شود —
    این همان چیزی است که «کدام هاپ باعث لگ است» را نشان می‌دهد.
    """
    hops = [h for h in trace_hops(host, max_hops, should_stop=should_stop) if h["ip"]]
    if not hops:
        return []

    stats = {h["ip"]: {"index": h["index"], "ip": h["ip"], "samples": []} for h in hops}
    order = [h["ip"] for h in hops]

    for _ in range(cycles):
        if should_stop and should_stop():
            break
        results = ping_many(order, timeout_ms=1000, workers=min(len(order), 16))
        for ip in order:
            stats[ip]["samples"].append(results.get(ip))
        if on_update:
            on_update(_mtr_rows(stats, order))
        if interval:
            time.sleep(interval)
    return _mtr_rows(stats, order)


def _mtr_rows(stats, order):
    rows = []
    for ip in order:
        entry = stats[ip]
        summary = summarize(entry["samples"])
        rows.append({
            "index": entry["index"], "ip": ip,
            "sent": summary["sent"], "loss": summary["loss"],
            "last": entry["samples"][-1] if entry["samples"] else None,
            "avg": summary["avg"], "best": summary["min"], "worst": summary["max"],
            "jitter": summary["jitter"], "samples": list(entry["samples"]),
        })
    return rows


# ---------------------------------------------------------------------------
# سرعت‌سنج
# ---------------------------------------------------------------------------

_SPEED_DOWN = "https://speed.cloudflare.com/__down?bytes={bytes}"
_SPEED_UP = "https://speed.cloudflare.com/__up"


def measure_latency(samples=6, timeout=5.0):
    """تاخیر و jitter تا نزدیک‌ترین لبه‌ی CDN (نه ICMP — مسیر واقعی HTTP)."""
    values = []
    for _ in range(samples):
        start = time.perf_counter()
        try:
            _http_get(_SPEED_DOWN.format(bytes=0), timeout=timeout, read=False)
            values.append((time.perf_counter() - start) * 1000)
        except Exception:
            continue
    if not values:
        return {"latency": 0.0, "jitter": 0.0}
    deltas = [abs(values[i] - values[i - 1]) for i in range(1, len(values))]
    return {"latency": round(min(values), 1),
            "jitter": round(statistics.fmean(deltas), 1) if deltas else 0.0}


def measure_download(seconds=8, chunk_bytes=25_000_000, on_progress=None, should_stop=None):
    """سرعت دانلود (Mbps). تا `seconds` ثانیه می‌خواند و بایت‌ها را می‌شمارد."""
    url = _SPEED_DOWN.format(bytes=chunk_bytes)
    start = time.perf_counter()
    total = 0
    try:
        parsed = urllib.parse.urlparse(url)
        conn = http.client.HTTPSConnection(parsed.netloc, timeout=15,
                                           context=ssl.create_default_context())
        conn.request("GET", parsed.path + "?" + parsed.query,
                     headers={"User-Agent": "Routivyx"})
        resp = conn.getresponse()
        while True:
            if should_stop and should_stop():
                break
            chunk = resp.read(65536)
            if not chunk:
                break
            total += len(chunk)
            elapsed = time.perf_counter() - start
            if on_progress and elapsed > 0.25:
                on_progress(round(total * 8 / elapsed / 1_000_000, 2), elapsed)
            if elapsed >= seconds:
                break
        conn.close()
    except Exception:
        pass
    elapsed = max(time.perf_counter() - start, 0.001)
    return round(total * 8 / elapsed / 1_000_000, 2)


def measure_upload(seconds=6, on_progress=None, should_stop=None):
    """سرعت آپلود (Mbps) با فرستادن بلوک‌های تصادفی به نقطه‌ی آپلود Cloudflare."""
    payload = b"0" * 1_000_000
    parsed = urllib.parse.urlparse(_SPEED_UP)
    start = time.perf_counter()
    total = 0
    try:
        conn = http.client.HTTPSConnection(parsed.netloc, timeout=20,
                                           context=ssl.create_default_context())
        while True:
            if should_stop and should_stop():
                break
            conn.request("POST", parsed.path, body=payload,
                         headers={"Content-Type": "application/octet-stream",
                                  "User-Agent": "Routivyx"})
            conn.getresponse().read()
            total += len(payload)
            elapsed = time.perf_counter() - start
            if on_progress:
                on_progress(round(total * 8 / elapsed / 1_000_000, 2), elapsed)
            if elapsed >= seconds:
                break
        conn.close()
    except Exception:
        pass
    elapsed = max(time.perf_counter() - start, 0.001)
    return round(total * 8 / elapsed / 1_000_000, 2)


def speedtest(on_stage=None, should_stop=None):
    """سنجش کامل: تاخیر → دانلود → آپلود."""
    if on_stage:
        on_stage("latency", 0)
    latency = measure_latency()
    if on_stage:
        on_stage("download", 0)
    down = measure_download(on_progress=lambda mbps, _: on_stage and on_stage("download", mbps),
                            should_stop=should_stop)
    if on_stage:
        on_stage("upload", 0)
    up = measure_upload(on_progress=lambda mbps, _: on_stage and on_stage("upload", mbps),
                        should_stop=should_stop)
    return {"latency": latency["latency"], "jitter": latency["jitter"],
            "download": down, "upload": up, "at": time.time()}


def _http_get(url, timeout=8.0, read=True):
    parsed = urllib.parse.urlparse(url)
    conn_cls = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
    kwargs = {"timeout": timeout}
    if parsed.scheme == "https":
        kwargs["context"] = ssl.create_default_context()
    conn = conn_cls(parsed.netloc, **kwargs)
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query
    conn.request("GET", path, headers={"User-Agent": "Routivyx"})
    resp = conn.getresponse()
    body = resp.read() if read else b""
    conn.close()
    return resp.status, body


# ---------------------------------------------------------------------------
# بازرسی گواهی TLS
# ---------------------------------------------------------------------------

def inspect_tls(host, port=443, timeout=8.0):
    """زنجیره‌ی TLS یک میزبان: صادرکننده، انقضا، SANها، نسخه و رمزنگاری.

    برای برنامه‌نویس‌ها: «چرا مرورگر می‌گوید گواهی نامعتبر است؟» و «چند روز تا
    انقضا مانده؟» را بدون باز کردن مرورگر جواب می‌دهد.
    """
    host = (host or "").strip().replace("https://", "").replace("http://", "").split("/")[0]
    if not host:
        return {"error": tr('نام میزبان خالی است.')}
    if ":" in host and host.count(":") == 1:
        host, _, maybe_port = host.partition(":")
        if maybe_port.isdigit():
            port = int(maybe_port)

    context = ssl.create_default_context()
    result = {"host": host, "port": port}
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            with context.wrap_socket(sock, server_hostname=host) as tls:
                cert = tls.getpeercert()
                result["protocol"] = tls.version() or ""
                cipher = tls.cipher() or ("", "", 0)
                result["cipher"] = cipher[0]
                result["cipher_bits"] = cipher[2]
                result["verified"] = True
    except ssl.SSLCertVerificationError as exc:
        result.update({"verified": False, "error": tr('گواهی معتبر نیست: {}').format(exc.verify_message or exc)})
        cert = _fetch_cert_unverified(host, port, timeout)
        if not cert:
            return result
    except socket.timeout:
        return {"host": host, "port": port, "error": tr('اتصال timeout شد.')}
    except OSError as exc:
        return {"host": host, "port": port, "error": tr('اتصال برقرار نشد: {}').format(exc)}

    if not cert:
        result.setdefault("error", tr('گواهی خوانده نشد.'))
        return result

    subject = _flatten_name(cert.get("subject", ()))
    issuer = _flatten_name(cert.get("issuer", ()))
    not_after = cert.get("notAfter", "")
    expires = _parse_cert_date(not_after)
    result.update({
        "subject": subject.get("commonName", ""),
        "organization": subject.get("organizationName", ""),
        "issuer": issuer.get("commonName", "") or issuer.get("organizationName", ""),
        "issuer_org": issuer.get("organizationName", ""),
        "valid_from": cert.get("notBefore", ""),
        "valid_to": not_after,
        "days_left": (expires - datetime.now(timezone.utc)).days if expires else None,
        "sans": [value for kind, value in cert.get("subjectAltName", ()) if kind == "DNS"],
        "serial": cert.get("serialNumber", ""),
    })
    return result


def _fetch_cert_unverified(host, port, timeout):
    """گواهی را حتی وقتی اعتبارسنجی شکست می‌خورد می‌خواند — کاربر باید ببیند
    مشکل چیست (منقضی؟ نام اشتباه؟ خودامضا؟)، نه فقط پیام «نامعتبر»."""
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            with context.wrap_socket(sock, server_hostname=host) as tls:
                der = tls.getpeercert(binary_form=True)
        return ssl._ssl._test_decode_cert(_write_temp_pem(der)) if der else None
    except Exception:
        return None


def _write_temp_pem(der):
    import tempfile
    pem = ssl.DER_cert_to_PEM_cert(der)
    fd, path = tempfile.mkstemp(suffix=".pem")
    with __import__("os").fdopen(fd, "w") as fh:
        fh.write(pem)
    return path


def _flatten_name(name_tuple):
    flat = {}
    for rdn in name_tuple or ():
        for key, value in rdn:
            flat[key] = value
    return flat


def _parse_cert_date(value):
    for fmt in ("%b %d %H:%M:%S %Y %Z", "%b %d %H:%M:%S %Y"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            continue
    return None


# ---------------------------------------------------------------------------
# تستر HTTP با تفکیک زمان‌ها
# ---------------------------------------------------------------------------

def http_probe(url, method="GET", headers=None, body=None, timeout=15.0, follow=True, max_redirects=5):
    """درخواست HTTP با اندازه‌گیری جداگانه‌ی هر مرحله.

    برخلاف یک `requests.get` ساده، اینجا DNS، اتصال TCP، دست‌دادن TLS و
    TTFB جدا اندازه گرفته می‌شوند — یعنی وقتی سایتی کند است، معلوم می‌شود
    گردنِ DNS است یا سرور.
    """
    headers = dict(headers or {})
    headers.setdefault("User-Agent", "Routivyx/1.0")
    parsed = urllib.parse.urlparse(url if "://" in url else "https://" + url)
    if parsed.scheme not in ("http", "https"):
        return {"error": tr('فقط http و https پشتیبانی می‌شوند.')}

    host = parsed.hostname or ""
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query

    timings = {}
    started = time.perf_counter()
    try:
        mark = time.perf_counter()
        addr_info = socket.getaddrinfo(host, port, socket.AF_UNSPEC, socket.SOCK_STREAM)
        timings["dns"] = round((time.perf_counter() - mark) * 1000, 1)
        resolved = addr_info[0][4][0]

        mark = time.perf_counter()
        sock = socket.create_connection((host, port), timeout=timeout)
        timings["connect"] = round((time.perf_counter() - mark) * 1000, 1)

        tls_info = {}
        if parsed.scheme == "https":
            mark = time.perf_counter()
            context = ssl.create_default_context()
            sock = context.wrap_socket(sock, server_hostname=host)
            timings["tls"] = round((time.perf_counter() - mark) * 1000, 1)
            tls_info = {"protocol": sock.version(), "cipher": (sock.cipher() or ("",))[0]}

        conn = (http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection)(
            host, port, timeout=timeout)
        conn.sock = sock

        payload = body.encode("utf-8") if isinstance(body, str) else body
        if payload:
            headers.setdefault("Content-Length", str(len(payload)))
        mark = time.perf_counter()
        conn.request(method.upper(), path, body=payload, headers=headers)
        response = conn.getresponse()
        timings["ttfb"] = round((time.perf_counter() - mark) * 1000, 1)

        raw = response.read()
        timings["total"] = round((time.perf_counter() - started) * 1000, 1)
        response_headers = {k: v for k, v in response.getheaders()}
        status, reason = response.status, response.reason
        conn.close()
    except socket.gaierror:
        return {"error": tr('نام «{}» resolve نشد.').format(host), "timings": timings}
    except ssl.SSLError as exc:
        return {"error": tr('خطای TLS: {}').format(exc), "timings": timings}
    except socket.timeout:
        return {"error": tr('درخواست timeout شد.'), "timings": timings}
    except OSError as exc:
        return {"error": tr('اتصال ناموفق: {}').format(exc), "timings": timings}

    if follow and status in (301, 302, 303, 307, 308) and max_redirects > 0:
        location = response_headers.get("Location") or response_headers.get("location")
        if location:
            next_url = urllib.parse.urljoin(url, location)
            nested = http_probe(next_url, "GET" if status == 303 else method, headers,
                                body, timeout, follow, max_redirects - 1)
            nested.setdefault("redirects", []).insert(0, {"from": url, "to": next_url, "status": status})
            return nested

    text = raw.decode("utf-8", "replace")
    return {
        "url": url, "status": status, "reason": reason, "resolved_ip": resolved,
        "headers": response_headers, "body": text, "size": len(raw),
        "timings": timings, "tls": tls_info, "redirects": [],
        "content_type": response_headers.get("Content-Type", ""),
        "pretty": _pretty_body(text, response_headers.get("Content-Type", "")),
    }


def _pretty_body(text, content_type):
    """اگر پاسخ JSON است مرتبش کن — دیدن JSON فشرده در یک خط بی‌فایده است."""
    if "json" in (content_type or "").lower() or text.strip()[:1] in ("{", "["):
        try:
            return json.dumps(json.loads(text), ensure_ascii=False, indent=2)
        except ValueError:
            return text
    return text


def format_bytes(size):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(size) < 1024 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.1f} TB"
