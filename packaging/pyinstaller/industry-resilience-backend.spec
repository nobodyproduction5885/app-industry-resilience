# -*- mode: python ; coding: utf-8 -*-
import json
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

repository = Path(SPECPATH).parents[1]
source = repository / "src"

extension_manifest = json.loads((repository / "extensions" / "manifest.json").read_text())
# Manifest-loaded namespace modules are not discovered by recursive package scanning.
hiddenimports = sorted(set(collect_submodules("src")) | set(extension_manifest["modules"]))
datas = [
    (str(repository / "data"), "data"),
    (str(repository / "extensions" / "manifest.json"), "extensions"),
    (str(repository / "frontend" / "dist"), "frontend/dist"),
]

analysis = Analysis(
    [str(repository / "packaging" / "pyinstaller" / "industry_resilience_backend.py")],
    pathex=[str(repository)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "mypy", "black", "ruff", "pip"],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(analysis.pure)

executable = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="industry-resilience-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(repository / "src-tauri" / "icons" / "icon.ico"),
)

collection = COLLECT(
    executable,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="industry-resilience-backend",
)
