![Routivyx](docs/banner.jpg)

[English](README.md) · [فارسی](README.fa.md) · [Website](https://routivyx.github.io/) · [Report an issue](https://github.com/Routivyx/Routivyx/issues)

# Routivyx · Your Windows network toolkit

Compare game regions, track packet loss and let Smart DNS choose a resolver based on your connection.

<p align="center">
<a href="https://github.com/Routivyx/Routivyx/actions/workflows/windows.yml"><img src="https://github.com/Routivyx/Routivyx/actions/workflows/windows.yml/badge.svg" alt="Windows tests and build"></a>
<img src="https://img.shields.io/badge/Python-3.14-2979bc" alt="Python 3.14">
<img src="https://img.shields.io/badge/license-GPLv3-14756c" alt="GPLv3">
</p>

[Download Windows x64 preview](https://github.com/Routivyx/Routivyx/releases/download/v3.1.0-preview/Routivyx-3.1.0-preview-win64.zip) · [Release notes and SHA-256](https://github.com/Routivyx/Routivyx/releases/tag/v3.1.0-preview)

Extract the entire ZIP and run `Routivyx.exe` beside `_internal`. This portable build is unsigned.

> **3.1.0 preview for Windows.** Start in limited mode. Choose English (LTR) or Persian (RTL) at first launch. Elevated writes and recovery across reboots still need field testing.

## Which region should I try first?

Press Ctrl+K and search for “game”. Retest all 10 games or refresh one card. Find the region with the lowest measured latency for Valorant, League of Legends, CS2, Dota 2, Fortnite, Apex Legends, PUBG, Call of Duty, Overwatch 2 and Rainbow Six.

![Game ping with sample regional results](docs/game-en.png)

*Sample readings. Riot games use regional API hosts. Other titles share public targets. Check the actual match latency in your game.*

## Inside the toolbox

- **Connection quality** — Watch ping history, jitter and packet loss. Trace individual hops with MTR and test download and upload speed.
- **Smart DNS** — Measure first or enable automatic switching. A candidate needs three replies and two consecutive wins. With a fully responsive current resolver, its score must improve by at least 15% and 5 ms.
- **Wi-Fi and adapters** — Compare signal strength, review saved networks and keep adapter profiles for static IP, DHCP, DNS and MTU settings.
- **Routes and devices** — Follow Windows routes, inspect ARP neighbors and see which connections and ports are open on your PC.
- **Firewall and recovery** — Review firewall rules, system proxy and hosts entries. Check the repair wizard before changing network settings.
- **Developer tools** — Send HTTP requests, inspect TLS certificates, query DNS records or open the built-in terminal.

![Routivyx DNS Lab with illustrative responses on an Ethernet adapter](docs/lab-en.png)
*Sample data. Resolver order will vary by network and time.*

## Switch languages

Open **Settings** with **Ctrl+,**. Select **English** or **فارسی** under the theme choices, quit from the system tray and reopen. For one session, start with `Routivyx.exe --lang=en` or `--lang=fa`. Windows command output and user-defined names retain their original language.

[Explore the English screenshots](https://routivyx.github.io/#tour)

## Try a comparison

1. Run from source below. Choose limited access and check the adapter in the top bar.
2. Press **Ctrl+K**, type `benchmark` and press Enter. Choose **Start comparison**. This test leaves Windows DNS unchanged.
3. Look at successful replies first. A resolver answering three times in 25 ms can be more useful than one answering once in 8 ms. Filter results and export visible rows to CSV.

The lab asks each primary IPv4 resolver for A records of `example.com`, `iana.org` and `python.org`. Ties on response count use median latency. Spread is the slowest successful reply minus the fastest. The second server is excluded. Dashboard ping uses ICMP. Neither test establishes answer integrity, privacy or game latency.

## Choose how much to change

| Goal | Where to go | What happens |
| --- | --- | --- |
| Keep a shortlist | DNS servers | Star entries for the dashboard or save custom addresses locally. |
| Switch manually | Catalog or custom DNS | With admin access, write IPv4 DNS on the selected adapter and check the result. |
| Undo a switch | Settings · Restore previous DNS | Restore one previous configuration per adapter. Disconnect instead requests DHCP. |
| Evaluate automatic selection | Auto DNS · Test only | Preview scores. Automatic switching is opt-in. |
| Diagnose a problem | Toolbox | Inspect Wi-Fi, routes, adapter status, traffic, DNS and ping history. |

Automatic selection requires three replies and two consecutive wins. When the current resolver answers all probes, the score must improve by at least 15% and 5 ms. The score includes a quarter of the response spread. Disable auto mode before a lasting manual change.

**Recovery limits.** Check the adapter after VPN changes. Keep your own copy of the original settings. The DNS backup excludes terminal commands, adapter tools and repairs. These can interrupt connectivity. If a rollback fails, verify IPv4 DNS in Windows before retrying. A DoH probe does not enable encrypted system DNS.

## Run and build

Use PowerShell on Windows with Python 3.14. From a fresh checkout run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:PYTHONPATH = "$PWD\src"
python -m unittest discover -s tests -v
python src/main.py --self-test --lang=en
python src/main.py --self-test --lang=fa
pythonw src/Routivyx.pyw
```

Run `.\build.bat` in the same environment to test, package and smoke-test the EXE. Keep `dist\Routivyx\_internal` beside `Routivyx.exe`. Packaged self-test failures go to `%TEMP%\Routivyx-self-test-*.log`.

**Keyboard.** F1 opens help, Ctrl+Home returns to the dashboard, Ctrl+Tab cycles pages and Ctrl+, opens settings. Use Exit in the sidebar or tray to quit fully.

## Data and network use

Settings, custom entries, one-step backups, profiles and history live under `%APPDATA%\Routivyx`. The connection monitor pings public hosts. Benchmarks contact the tested resolvers. Public IP lookups and online tools contact external services. Review exports before sharing. Traffic totals may count VPN traffic twice.

## Contribute

Start with `src/resolver_lab.py` for ranking, `src/dns_backend.py` for DNS changes, `src/netkit/` for network tools and `src/nav_registry.py` for navigation. Include a regression test with fixes. Offline tests simulate DNS writes. The offscreen self-test uses temporary data and may read local adapter status.

In [issues](https://github.com/Routivyx/Routivyx/issues), include Windows version, permission mode, steps and expected behavior. Remove IPs, SSIDs and credentials. Test privileged operations only on a disposable Windows machine.

© 2026 Nima Ebrahimi · [GPL-3.0-only](LICENSE) · [Vazirmatn font license](fonts/OFL.txt)

<table><tr><td><a href="https://github.com/nima-globals"><img src="https://avatars.githubusercontent.com/u/86292313?v=4" width="66" alt="Nima Ebrahimi"></a></td><td><b>Created by Nima Ebrahimi · نیما ابراهیمی</b><br><a href="https://github.com/nima-globals">@nima-globals</a> · <a href="https://nimaebrahimi.ir/">Portfolio</a> · <a href="https://nimaglobals.ir/">Nima Globals</a></td></tr></table>
