# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Human Mouse.

Windows and Linux get one self-contained executable. macOS gets a .app
bundle. Run PyInstaller on the target OS; it cannot cross-compile.
"""

import re
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
ASSETS = ROOT / "human_mouse" / "assets"
VERSION_FILE = ROOT / "packaging" / "version_info.txt"

VERSION = re.search(
    r'__version__\s*=\s*"([^"]+)"',
    (ROOT / "human_mouse" / "__init__.py").read_text(encoding="utf-8"),
).group(1)

APP_NAME = "Human Mouse"
EXE_NAME = "HumanMouse"
IS_WINDOWS = sys.platform == "win32"
IS_MACOS = sys.platform == "darwin"

if IS_MACOS:
    ICON = ASSETS / "icon.icns"
elif IS_WINDOWS:
    ICON = ASSETS / "icon.ico"
else:
    ICON = ASSETS / "icon.png"

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    # The SVG chevron and the PNG window icon are loaded at run time.
    # QtSvg is imported here so the qsvg image plugin has its library.
    datas=[(str(ASSETS), "human_mouse/assets")],
    hiddenimports=["PySide6.QtSvg"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

if IS_MACOS:
    exe = EXE(
        pyz,
        a.scripts,
        [],
        exclude_binaries=True,
        name=APP_NAME,
        debug=False,
        bootloader_ignore_signals=False,
        strip=False,
        upx=False,
        console=False,
        disable_windowed_traceback=False,
        argv_emulation=False,
        target_arch=None,
        codesign_identity=None,
        entitlements_file=None,
        icon=str(ICON),
    )
    coll = COLLECT(
        exe,
        a.binaries,
        a.datas,
        strip=False,
        upx=False,
        upx_exclude=[],
        name=APP_NAME,
    )
    app = BUNDLE(
        coll,
        name=f"{APP_NAME}.app",
        icon=str(ICON),
        bundle_identifier="com.humanmouse.app",
        version=VERSION,
        info_plist={
            "CFBundleDisplayName": APP_NAME,
            "CFBundleName": APP_NAME,
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHighResolutionCapable": True,
            "NSPrincipalClass": "NSApplication",
            "LSApplicationCategoryType": "public.app-category.utilities",
            "LSMinimumSystemVersion": "14.0",
        },
    )
else:
    exe_options = {
        "name": EXE_NAME,
        "debug": False,
        "bootloader_ignore_signals": False,
        "strip": False,
        "upx": False,
        "upx_exclude": [],
        "runtime_tmpdir": None,
        "console": False,
        "disable_windowed_traceback": False,
        "argv_emulation": False,
        "target_arch": None,
        "codesign_identity": None,
        "entitlements_file": None,
        "icon": str(ICON),
    }
    if IS_WINDOWS:
        exe_options["version"] = str(VERSION_FILE)
    exe = EXE(
        pyz,
        a.scripts,
        a.binaries,
        a.datas,
        [],
        **exe_options,
    )
