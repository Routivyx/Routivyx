"""Resolver comparisons use real A replies, including failed samples."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from statistics import median
import struct
import dns_backend as backend
from netkit import dnsq

DOMAINS = ("example.com", "iana.org", "python.org")


def measure(keys=None, rounds=3, timeout=1.2, progress=None, should_stop=None, custom=False, extra=None, domains=DOMAINS):
    entries = {k:backend.DNS_CATALOG[k] for k in (keys or backend.DNS_CATALOG)
               if k in backend.DNS_CATALOG}
    if extra:
        entries.update(extra)
    if custom:
        for i,item in enumerate(backend.load_custom_dns()):
            entries[f"user-{i}"] = item

    def sample(key):
        item = entries[key]
        times = []
        for i in range(rounds):
            if should_stop and should_stop():
                break
            try:
                result = dnsq.query(domains[i % len(domains)], server=item["primary"], timeout=timeout)
                if result["rcode"] == 0 and any(a["type"] == "A" for a in result["answers"]):
                    times.append(result["elapsed_ms"])
            except (dnsq.DNSError, OSError, ValueError, IndexError, struct.error):
                continue
        return dict(key=key, name=item["name"], address=item["primary"], hits=len(times),
                    ms=max(1,round(median(times))) if times else None,
                    spread=round(max(times)-min(times),1) if len(times)>1 else None)

    rows = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for future in as_completed(pool.submit(sample,k) for k in entries):
            rows.append(future.result())
            if progress:
                progress((len(rows),len(entries)))
    return sorted(rows,key=lambda r:(-r["hits"],r["ms"] or float("inf")))


PROBES = {
    "gaming": ("store.steampowered.com", "www.xbox.com", "www.epicgames.com"),
    "download": ("download.microsoft.com", "www.mozilla.org", "www.nvidia.com"),
    "dev": ("github.com", "pypi.org", "registry.npmjs.org"),
    "browsing": ("www.wikipedia.org", "www.google.com", "www.bing.com"),
}


def rank(rows, current):
    """Cost in ms, including a quarter of the observed range and missed replies."""
    for row in rows:
        row["cost"] = (round(row["ms"] + (row["spread"] or 0) / 4 + 900 * (3-row["hits"]), 1)
                       if row["hits"] else None)
        row["current"] = row["address"] == current
    rows.sort(key=lambda r: (-r["hits"], r["cost"] or float("inf"), not r["current"]))
    winner = next((r for r in rows if r["hits"] == 3 and r["key"] != "_current"), None)
    active = next((r for r in rows if r["current"]), None)
    if not winner or not active or winner["current"]:
        return winner, False
    if active["hits"] < 3:
        return winner, True
    return winner, active["cost"] - winner["cost"] >= max(5, active["cost"] * .15)
