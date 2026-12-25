# -*- mode: python ; coding: utf-8 -*-
# Development-only frozen smoke build; not an installer or production release.
from pathlib import Path

root = Path(SPECPATH)
a = Analysis(
    [str(root / "local_assistant" / "__main__.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[(str(root / "LICENSE"), "licenses")],
    hiddenimports=[],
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
    name="LocalAssistant",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)
