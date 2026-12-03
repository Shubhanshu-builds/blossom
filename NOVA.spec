# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for building standalone Windows NOVA.exe with bundled libmpv DLLs."""

from pathlib import Path

project_root = Path(SPECPATH)
vendor_mpv = project_root / "vendor" / "mpv"
dll_binaries = []
if vendor_mpv.exists():
    for dll in vendor_mpv.rglob("*.dll"):
        dll_binaries.append((str(dll), "."))

a = Analysis(
    ["main.py"],
    pathex=[str(project_root)],
    binaries=dll_binaries,
    datas=[],
    hiddenimports=[
        "mpv",
        "PySide6.QtSvg",
        "PySide6.QtOpenGL",
        "PySide6.QtOpenGLWidgets",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="NOVA",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
)
