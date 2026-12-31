#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""اجرای هر کار سنگین در ترد پس‌زمینه، با یک الگوی واحد.

قبلاً برای هر عملیات یک کلاس `QThread` جدا نوشته می‌شد (`workers.py`). با ده‌ها
ابزار تازه این الگو به ده‌ها کلاس تکراری می‌رسید، پس اینجا یک `Task` عمومی
داریم که هر تابعی را می‌گیرد و نتیجه‌اش را با سیگنال برمی‌گرداند.

    run_task(self, netkit.adapters.list_adapters, on_done=self._fill_table)

نکته‌ی حیاتی: به تردِ ساخته‌شده باید ارجاع نگه داشت. اگر فقط یک متغیر محلی
باشد، garbage collector وسط اجرا آن را جمع می‌کند و برنامه با
«QThread: Destroyed while thread is still running» کرش می‌کند — برای همین
هر تسک در `_ALIVE` نگه داشته و بعد از پایان از آن حذف می‌شود.
"""

from i18n import tr

import traceback

from PyQt6.QtCore import QObject, QThread, pyqtSignal

_ALIVE = set()


class Task(QThread):
    """یک تابع دلخواه را در ترد پس‌زمینه اجرا می‌کند.

    سیگنال‌ها:
        done(object)      نتیجه‌ی موفق
        failed(str)       پیام خطای خوانا
        progress(object)  به‌روزرسانی میانی (تابع می‌تواند `progress` را صدا بزند)
    """

    done = pyqtSignal(object)
    failed = pyqtSignal(str)
    progress = pyqtSignal(object)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = kwargs
        self._cancelled = False

    def cancel(self):
        """درخواست توقف. تابع باید خودش `should_stop()` را چک کند."""
        self._cancelled = True

    def is_cancelled(self):
        return self._cancelled

    def run(self):
        try:
            # اگر تابع پارامتر `progress` یا `should_stop` بپذیرد، خودکار
            # وصلشان می‌کنیم — این‌طور توابع بک‌اند هیچ وابستگی‌ای به Qt ندارند.
            kwargs = dict(self._kwargs)
            if kwargs.pop("_wire_progress", True):
                import inspect
                try:
                    params = inspect.signature(self._fn).parameters
                except (TypeError, ValueError):
                    params = {}
                for name in ("progress", "on_progress", "on_sample", "on_update",
                             "on_result", "on_hop", "on_stage", "on_step", "on_line"):
                    if name in params and name not in kwargs:
                        kwargs[name] = self._emit_progress
                if "should_stop" in params and "should_stop" not in kwargs:
                    kwargs["should_stop"] = self.is_cancelled
            result = self._fn(*self._args, **kwargs)
        except Exception as exc:  # noqa: BLE001 — خطای هر ابزار باید به UI برسد، نه به کرش
            self.failed.emit(_friendly_error(exc))
            _log(exc)
            return
        if not self._cancelled:
            self.done.emit(result)

    def _emit_progress(self, *args):
        """چند امضای مختلف callback را به یک سیگنال واحد تبدیل می‌کند."""
        if len(args) == 1:
            self.progress.emit(args[0])
        else:
            self.progress.emit(args)


def run_task(owner, fn, *args, on_done=None, on_error=None, on_progress=None, **kwargs):
    """یک تابع را در پس‌زمینه اجرا و به کال‌بک‌ها وصل می‌کند.

    `owner` فقط برای نگه‌داشتن ارجاع در طول عمر ویجت است؛ اگر ویجت بسته شود
    تسک هم لغو می‌شود تا سیگنالی به یک ویجت نابودشده نرسد.
    """
    task = Task(fn, *args, **kwargs)
    _ALIVE.add(task)

    def deliver(callback):
        # A queued signal can arrive after Cancel or after the owner closes.
        def invoke(value):
            if not task.is_cancelled():
                callback(value)
        return invoke

    if on_done:
        task.done.connect(deliver(on_done))
    if on_error:
        task.failed.connect(deliver(on_error))
    if on_progress:
        task.progress.connect(deliver(on_progress))

    task.finished.connect(lambda: _ALIVE.discard(task))
    if isinstance(owner, QObject):
        owner.destroyed.connect(task.cancel)
        tasks = getattr(owner, "_running_tasks", None)
        if tasks is None:
            tasks = []
            try:
                owner._running_tasks = tasks
            except Exception:
                tasks = None
        if tasks is not None:
            tasks.append(task)
            task.finished.connect(lambda: tasks.remove(task) if task in tasks else None)

    task.start()
    return task


def cancel_all(owner):
    """همه‌ی تسک‌های در حال اجرای یک ویجت را لغو می‌کند (هنگام ترک صفحه)."""
    for task in list(getattr(owner, "_running_tasks", []) or []):
        task.cancel()


def _friendly_error(exc):
    """پیام خطای پایتون را به چیزی تبدیل می‌کند که کاربر بفهمد."""
    name = type(exc).__name__
    text = str(exc).strip()
    mapping = {
        "PermissionError": tr('دسترسی کافی نیست — برنامه را با دسترسی ادمین اجرا کنید.'),
        "FileNotFoundError": tr('فایل یا دستور موردنیاز پیدا نشد.'),
        "TimeoutError": tr('عملیات بیش از حد طول کشید.'),
        "ConnectionError": tr('ارتباط شبکه برقرار نشد.'),
        "OSError": text or tr('خطای سیستمی در دسترسی به شبکه.'),
    }
    if name in mapping:
        return mapping[name]
    return text or name


def _log(exc):
    try:
        import dns_backend as backend
        backend.log_and_report_error(exc, context="netkit_task")
    except Exception:
        traceback.print_exc()
