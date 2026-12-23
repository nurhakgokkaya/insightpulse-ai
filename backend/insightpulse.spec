# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for building standalone InsightPulseAI.exe (single-file)."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND_DIST = ROOT / "frontend" / "dist"

if not FRONTEND_DIST.is_dir():
    raise RuntimeError(
        f"Frontend build not found at {FRONTEND_DIST}. Run 'npm run build' in frontend/ first."
    )

datas = [
    (str(FRONTEND_DIST), "frontend_dist"),
    *collect_data_files("certifi"),
    *collect_data_files("google.genai"),
]

hiddenimports = [
    *collect_submodules("uvicorn"),
    *collect_submodules("sqlalchemy.dialects.sqlite"),
    *collect_submodules("google.genai"),
    "openpyxl",
    "multipart",
    "python_multipart",
    "anyio._backends._asyncio",
    "pydantic",
    "pydantic_settings",
    "pydantic_core",
    "starlette",
    "fastapi",
    "httpx",
    "httpcore",
    "h11",
    "websockets",
    "email.mime.text",
]

a = Analysis(
    [str(BACKEND / "desktop_launcher.py")],
    pathex=[str(BACKEND)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "psycopg", "psycopg_binary"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="InsightPulseAI",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=True,
)
