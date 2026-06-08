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

_common_datas = [
    *copy_metadata('odfdo'),
    ('src\\atl\\images', 'atl\\images'),
    ('src\\atl\\root.json', 'atl'),
    ('src\\atl\\root-beta.json', 'atl'),
    *collect_event_coverage_reports(),
    ('src\\atl\\fonts\\*.ttf', 'atl\\fonts'),
    ('changelog.json', '.'),
    ('docs\\Benutzerhandbuch.html', 'docs'),
]
_common_hiddenimports = [
    *collect_submodules('atl.devices'),
    'atl.background_service',
    'atl.tray_app',
    'atl.update_check',
    'tufup.client',
]

a = Analysis(
    ['src\\ATLogger.py'],
    pathex=['src'],
    binaries=[],
    datas=_common_datas,
    hiddenimports=_common_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

# Eigenständige Tray-Anwendung (Update-Dienst) als zweite EXE im selben
# Verteilungsverzeichnis. Sie wird vom Setup optional in den Autostart gelegt.
a_tray = Analysis(
    ['src\\ATLoggerTray.py'],
    pathex=['src'],
    binaries=[],
    datas=_common_datas,
    hiddenimports=_common_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

# Gemeinsame Abhängigkeiten deduplizieren: alle Binaries/Datas werden der
# Haupt-EXE (ATLogger) zugeordnet, die Tray-EXE referenziert sie.
MERGE((a, 'ATLogger', 'ATLogger'), (a_tray, 'ATLoggerTray', 'ATLoggerTray'))

pyz = PYZ(a.pure)
pyz_tray = PYZ(a_tray.pure)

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
exe_tray = EXE(
    pyz_tray,
    a_tray.scripts,
    [],
    exclude_binaries=True,
    name='ATLoggerTray',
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
    exe_tray,
    a_tray.binaries,
    a_tray.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='ATLogger',
)
