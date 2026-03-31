# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path


ROOT = Path(SPECPATH).resolve().parents[1]
hiddenimports = [
    "src.agent.core.scanner",
    "src.agent.intelligence.inventory",
    "src.agent.intelligence.policy",
    "src.agent.executor.planner",
    "src.agent.executor.runner",
    "src.agent.executor.verifier",
]

a = Analysis(
    [str(ROOT / "run_agent.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[],
    hiddenimports=hiddenimports,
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
    name="isra-agent",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
)
