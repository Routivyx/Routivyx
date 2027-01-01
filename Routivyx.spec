# -*- mode: python ; coding: utf-8 -*-
# Build standalone executable with PyInstaller:
#   pyinstaller --noconfirm Routivyx.spec
# Output: dist/Routivyx/Routivyx.exe

import os

block_cipher = None
ICON_FILE = "icon.ico" if os.path.exists("icon.ico") else None
VERSION_FILE = "file_version_info.txt" if os.path.exists("file_version_info.txt") else None

datas = [("LICENSE", ".")]
if ICON_FILE:
    datas.append((ICON_FILE, "."))
if os.path.isdir("fonts"):
    datas.append(("fonts", "fonts"))
if os.path.isdir("assets"):
    datas.append(("assets/icon_256.png", "assets"))

a = Analysis(
    ["src/main.py"],
    pathex=["src"],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "keyboard",
        "psutil",
        "requests",
        "ipaddress",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["matplotlib", "pyqtgraph", "PySide6", "tkinter"],
    noarchive=False,
    cipher=block_cipher,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Routivyx",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon=ICON_FILE,
    version=VERSION_FILE,
    uac_admin=False,  # UAC elevation is handled cleanly in main.py
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="Routivyx",
)
