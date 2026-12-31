"""Select the UI language once, before loading page definitions."""
import json
import os
from pathlib import Path
import sys


def select_language(args, settings_path):
    for arg in args:
        if arg in ("--lang=en", "--lang=fa"):
            return arg[-2:]
    try:
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        if isinstance(settings, dict) and settings.get("language") in ("fa", "en"):
            return settings["language"]
    except (ValueError, OSError):
        pass
    return "fa"


_root = Path(os.environ.get("APPDATA") or Path.home()) / "Routivyx"
ACTIVE_LANG = select_language(sys.argv[1:], _root / "settings.json")
ENGLISH = ACTIVE_LANG == "en"
TEXT_DIR = "ltr" if ENGLISH else "rtl"
TEXT_ALIGN = "left" if ENGLISH else "right"
if ENGLISH:
    from english import MESSAGES


def tr(source):
    """Translate only app literals. Substitute user values after translation."""
    if not ENGLISH:
        return source
    key = source.strip()
    translated = MESSAGES.get(key)
    if translated is None:
        return source
    return source.replace(key, translated, 1)


def ui_direction():
    from PyQt6.QtCore import Qt
    return Qt.LayoutDirection.LeftToRight if ENGLISH else Qt.LayoutDirection.RightToLeft


def leading_edge():
    from PyQt6.QtCore import Qt
    return Qt.AlignmentFlag.AlignLeft if ENGLISH else Qt.AlignmentFlag.AlignRight
