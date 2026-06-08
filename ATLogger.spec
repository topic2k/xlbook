# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path
from PyInstaller.utils.hooks import copy_metadata, collect_submodules

sys.path.insert(0, str(Path('src').resolve()))


def collect_event_coverage_reports():
    reports = []
    devices_dir = Path('src') / 'atl' / 'devices'
    for report in sorted(devices_dir.glob('*/event_coverage_report.txt')):
        target_dir = Path('atl') / 'devices' / report.parent.name
        reports.append((str(report), str(target_dir)))
    return reports

a = Analysis(
    ['src\\ATLogger.py'],
    pathex=['src'],
    binaries=[],
    datas=[
        *copy_metadata('odfdo'),
        ('src\\atl\\images', 'atl\\images'),
        ('src\\atl\\root.json', 'atl'),
        ('src\\atl\\root-beta.json', 'atl'),
        *collect_event_coverage_reports(),
        ('src\\atl\\fonts\\*.ttf', 'atl\\fonts'),
        ('changelog.json', '.'),
        ('docs\\Benutzerhandbuch.html', 'docs'),
    ],
    hiddenimports=[
        *collect_submodules('atl.devices'),
        'atl.background_service',
        'atl.update_check',
        'tufup.client',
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
