#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اجرای امن دستورهای سیستمی + پل PowerShell/JSON.

چرا PowerShell و JSON؟ چون خروجی متنی `netsh` / `ipconfig` روی ویندوزهای
غیرانگلیسی (مثلاً فارسی) ترجمه می‌شود و هر parser مبتنی بر regex آنجا از هم
می‌پاشد. سیم‌دلت‌های `Get-Net*` خروجی شیء می‌دهند که با `ConvertTo-Json` به
ساختار زبان‌مستقل تبدیل می‌شود. هرجا سیم‌دلت معادلی نبود (مثلاً `netsh wlan`)
به تجزیه‌ی متنیِ محتاطانه برمی‌گردیم.
"""

from i18n import tr

import json
import locale
import os
import platform
import shutil
import subprocess
import sys

IS_WINDOWS = platform.system() == "Windows"

#: مهلت پیش‌فرض هر دستور (ثانیه). دستورهای طولانی مقدار خودشان را می‌دهند.
DEFAULT_TIMEOUT = 15

_PS_EXE = None


def _startupinfo():
    """پنجره‌ی کنسول را هنگام اجرای زیرفرایند پنهان می‌کند."""
    if not IS_WINDOWS:
        return None
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = subprocess.SW_HIDE
    return si


def _creationflags():
    return subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0


def _decode(raw):
    """بایت‌های خروجی را با چند حدسِ پشت‌سرهم به متن تبدیل می‌کند.

    ترتیب مهم است: UTF-8 اول (خروجی PowerShell که با UTF8 تنظیمش می‌کنیم)،
    بعد کدپیج فعال سیستم، بعد cp1252 به‌عنوان آخرین تور نجات با errors=replace
    تا هیچ‌وقت به‌خاطر یک بایت خراب استثنا نخوریم.
    """
    if raw is None:
        return ""
    if isinstance(raw, str):
        return raw
    for enc in ("utf-8", locale.getpreferredencoding(False) or "cp1252", "cp1252"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", errors="replace")


def powershell_exe():
    """مسیر PowerShell را پیدا و کش می‌کند (اول pwsh 7، بعد powershell 5.1)."""
    global _PS_EXE
    if _PS_EXE is not None:
        return _PS_EXE
    if not IS_WINDOWS:
        _PS_EXE = ""
        return _PS_EXE
    for candidate in ("powershell.exe", "pwsh.exe"):
        found = shutil.which(candidate)
        if found:
            _PS_EXE = found
            return _PS_EXE
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    fallback = os.path.join(system_root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    _PS_EXE = fallback if os.path.exists(fallback) else ""
    return _PS_EXE


def run(command, timeout=DEFAULT_TIMEOUT, shell=True, cwd=None):
    """یک دستور را اجرا و `(returncode, output)` برمی‌گرداند.

    stderr عمداً با stdout ادغام می‌شود چون بسیاری از ابزارهای شبکه‌ی ویندوز
    پیام خطا را فقط روی stderr می‌نویسند و کاربر باید آن را ببیند.
    """
    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            shell=shell,
            timeout=timeout,
            cwd=cwd,
            startupinfo=_startupinfo(),
            creationflags=_creationflags(),
        )
        return result.returncode, _decode(result.stdout).replace("\r\n", "\n")
    except subprocess.TimeoutExpired:
        return -2, tr('⏱ مهلت اجرا ({}s) تمام شد.').format(timeout)
    except Exception as exc:  # noqa: BLE001 — عمداً همه‌گیر: هیچ دستوری نباید UI را بیندازد
        return -1, f"{type(exc).__name__}: {exc}"


def run_ps(script, timeout=DEFAULT_TIMEOUT):
    """یک اسکریپت PowerShell را با پروفایل خاموش اجرا می‌کند."""
    exe = powershell_exe()
    if not exe:
        return -1, tr('PowerShell در دسترس نیست.')
    # $OutputEncoding + کدپیج کنسول را روی UTF-8 می‌بندیم تا _decode همیشه
    # مسیر اول (utf-8) را بگیرد و کاراکترهای فارسی/یونیکد سالم برسند.
    prelude = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; $ProgressPreference='SilentlyContinue'; "
    return run(
        [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", prelude + script],
        timeout=timeout,
        shell=False,
    )


def ps_json(script, timeout=DEFAULT_TIMEOUT, default=None):
    """اسکریپت PowerShell را اجرا و خروجی JSON آن را به شیء پایتون تبدیل می‌کند.

    همیشه `list` برمی‌گرداند (حتی وقتی PowerShell برای یک آیتم تکی یک شیء
    غیرآرایه می‌دهد) تا صداکننده لازم نباشد هر بار حالت تکی را جدا مدیریت کند.
    """
    if default is None:
        default = []
    wrapped = f"$ErrorActionPreference='SilentlyContinue'; @({script}) | ConvertTo-Json -Depth 5 -Compress"
    code, out = run_ps(wrapped, timeout=timeout)
    out = (out or "").strip()
    if code != 0 or not out:
        return default
    # PowerShell گاهی پیش از JSON چند خط هشدار چاپ می‌کند؛ از اولین '[' یا '{' ببُر.
    start = min([i for i in (out.find("["), out.find("{")) if i >= 0], default=-1)
    if start < 0:
        return default
    try:
        data = json.loads(out[start:])
    except (ValueError, TypeError):
        return default
    if data is None:
        return default
    return data if isinstance(data, list) else [data]


def ps_object(script, timeout=DEFAULT_TIMEOUT):
    """مثل `ps_json` ولی برای اسکریپتی که یک *شیء* برمی‌گرداند، نه آرایه.

    وجود این تابع کاملاً به‌خاطر سرعت است: هر فراخوانی PowerShell حدود یک
    ثانیه فقط صرف بالاآمدن خودِ پروسه می‌کند، پس چند پرس‌وجو را در یک اسکریپت
    جمع می‌کنیم و نتیجه را به‌صورت یک شیء با چند کلید می‌گیریم.
    """
    # اسکریپت باید strip شود: در PowerShell یک خط نمی‌تواند با `|` شروع شود،
    # پس اگر اسکریپت با newline تمام شود، پایپِ الحاقی کل دستور را می‌شکند.
    wrapped = f"$ErrorActionPreference='SilentlyContinue'; {script.strip()} | ConvertTo-Json -Depth 5 -Compress"
    code, out = run_ps(wrapped, timeout=timeout)
    out = (out or "").strip()
    if code != 0 or not out:
        return {}
    start = out.find("{")
    if start < 0:
        return {}
    try:
        data = json.loads(out[start:])
    except (ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def as_rows(value):
    """یک کلید از خروجی `ps_object` را همیشه به لیستِ dict تبدیل می‌کند.

    PowerShell برای صفر آیتم `null`، برای یک آیتم یک شیء، و برای چند آیتم
    آرایه می‌دهد — بدون این نرمال‌سازی هر صداکننده باید سه حالت را بررسی کند.
    """
    if value is None:
        return []
    if isinstance(value, list):
        return [v for v in value if isinstance(v, dict)]
    return [value] if isinstance(value, dict) else []


def run_elevated(command, params=""):
    """دستور را با درخواست ارتقای دسترسی (UAC) اجرا می‌کند.

    خروجی قابل‌خواندن نیست (فرایند جدا بالا می‌آید)، پس فقط bool موفقیتِ
    *شروع* را برمی‌گرداند — نه نتیجه‌ی خود دستور.
    """
    if not IS_WINDOWS:
        return False
    try:
        import ctypes
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", command, params, None, 0)
        return int(rc) > 32
    except Exception:
        return False


def is_admin():
    """آیا فرایند فعلی دسترسی Administrator دارد؟"""
    if not IS_WINDOWS:
        try:
            return os.geteuid() == 0
        except AttributeError:
            return False
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def which(name):
    return shutil.which(name) or ""


def popen(command, shell=True, cwd=None):
    """فرایند زنده با stdout ادغام‌شده — برای خروجی جریانی (ترمینال، pathping)."""
    return subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        shell=shell,
        cwd=cwd,
        startupinfo=_startupinfo(),
        creationflags=_creationflags(),
    )


def stream(command, on_line, timeout=120, shell=True):
    """دستور را اجرا و هر خط خروجی را بلافاصله به `on_line` می‌دهد.

    برای ابزارهایی مثل `tracert` که چند ده ثانیه طول می‌کشند ولی خروجی را
    تدریجی می‌دهند — کاربر نباید تا آخر کار پشت یک صفحه‌ی خالی منتظر بماند.
    برمی‌گرداند: کد خروج فرایند.
    """
    import time

    started = time.time()
    try:
        proc = popen(command, shell=shell)
    except Exception as exc:  # noqa: BLE001
        on_line(f"{type(exc).__name__}: {exc}")
        return -1
    try:
        for raw in iter(proc.stdout.readline, b""):
            on_line(_decode(raw).rstrip("\r\n"))
            if time.time() - started > timeout:
                proc.kill()
                on_line(tr('⏱ مهلت اجرا ({}s) تمام شد.').format(timeout))
                break
    finally:
        try:
            proc.stdout.close()
        except Exception:
            pass
        try:
            proc.wait(timeout=3)
        except Exception:
            proc.kill()
    return proc.returncode if proc.returncode is not None else -1


def relaunch_self_as_admin():
    """کل برنامه را دوباره با دسترسی ادمین بالا می‌آورد."""
    if not IS_WINDOWS:
        return False
    try:
        script = os.path.abspath(sys.argv[0])
        params = " ".join(f'"{a}"' for a in sys.argv[1:])
        if getattr(sys, "frozen", False):
            return run_elevated(sys.executable, params)
        from dns_backend import gui_executable
        return run_elevated(gui_executable(), f'"{script}" {params}')
    except Exception:
        return False
