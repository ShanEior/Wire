# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

block_cipher = None
project_root = Path.cwd()
frontend_dist = project_root / 'frontend' / 'dist'
icon_path = project_root / 'frontend' / 'src' / 'assets' / 'gesilogo.ico'
w7compat_dll = project_root / 'backend' / 'api-ms-win-core-path-l1-1-0.dll'

added_files = []
if frontend_dist.exists():
    added_files.append((str(frontend_dist), 'frontend/dist'))

added_binaries = []
if w7compat_dll.exists():
    added_binaries.append((str(w7compat_dll), '.'))

a = Analysis(
    ['backend/desktop.py'],
    pathex=[str(project_root / 'backend')],
    binaries=added_binaries,
    datas=added_files,
    hiddenimports=['webview.platforms.edgechromium', 'webview.platforms.winforms'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='dianlan',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon=str(icon_path),
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='dianlan',
)

