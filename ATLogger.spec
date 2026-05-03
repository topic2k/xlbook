# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path
from PyInstaller.utils.hooks import copy_metadata, collect_submodules

sys.path.insert(0, str(Path('src').resolve()))

a = Analysis(
    ['src\\ATLogger.py'],
    pathex=['src'],
    binaries=[],
    datas=[
        *copy_metadata('odfdo'),
        ('src\\atl\\images', 'atl\\images'),
        ('src\\atl\\root.json', 'atl'),
        ('src\\atl\\root-beta.json', 'atl'),
        ('src\\atl\\devices\\Notifier_NF3000\\event_coverage_report.txt', 'atl\\devices\\Notifier_NF3000'),
        ('src\\atl\\fonts\\*.ttf', 'atl\\fonts'),
        ('changelog.json', '.'),
        ('docs\\Benutzerhandbuch.html', 'docs'),
    ],
    hiddenimports=[
        *collect_submodules('atl.devices'),
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ATLogger',
    icon='src\\atl\\images\\Newsfire.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='ATLogger',
)
