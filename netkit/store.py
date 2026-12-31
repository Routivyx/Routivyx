#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ذخیره‌سازی JSON مشترکِ netkit (پروفایل‌ها، علاقه‌مندی‌ها، تاریخچه‌ها).

عمداً به `dns_backend` وابسته نیست تا netkit مستقل بماند، ولی دقیقاً همان
پوشه‌ی AppData را استفاده می‌کند تا داده‌های برنامه یک‌جا جمع باشند.
"""

import json
import os
import tempfile

APP_DIR_NAME = "Routivyx"



def data_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, APP_DIR_NAME)
    try:
        os.makedirs(path, exist_ok=True)
    except Exception:
        path = os.path.abspath(".")
    return path


def path_for(filename):
    return os.path.join(data_dir(), filename)


def load_json(filename, default=None):
    if default is None:
        default = []
    try:
        with open(path_for(filename), "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if data is not None else default
    except (FileNotFoundError, ValueError, OSError):
        return default


def save_json(filename, data):
    """نوشتن اتمیک: اول در فایل موقت، بعد جایگزینی.

    اگر برنامه وسط نوشتن بسته شود، فایل اصلی هنوز سالم است — بدون این کار یک
    قطع برق می‌توانست همه‌ی پروفایل‌های شبکه‌ی کاربر را نابود کند.
    """
    target = path_for(filename)
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(target), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, target)
        return True
    except Exception:
        try:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        return False
