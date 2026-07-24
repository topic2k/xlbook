# -*- mode: python ; coding: utf-8 -*-
import os
import sys
from pathlib import Path
from PyInstaller.utils.hooks import copy_metadata, collect_submodules

# Diese Spec liegt in build-tools/. Damit alle relativen Pfade (src/, changelog.json,
# docs/, ...) unabhängig vom Aufruf-Ort auf die Projektwurzel zeigen, wird das
# Arbeitsverzeichnis auf das übergeordnete Verzeichnis der Spec gesetzt.
os.chdir(Path(SPECPATH).parent)

sys.path.insert(0, str(Path('src').resolve()))

from atl import __app__, __version__, __vendor_full__, __copyright__


def _make_version_info(product_name, file_description, original_filename):
    """Erzeugt ein VSVersionInfo-Objekt für die Windows-EXE-Eigenschaften."""
    from PyInstaller.utils.win32.versioninfo import (
        VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable, StringStruct,
        VarFileInfo, VarStruct,
    )
    parts = [int(x) for x in __version__.split('.')]
    while len(parts) < 4:
        parts.append(0)
    v = tuple(parts[:4])
    return VSVersionInfo(
        ffi=FixedFileInfo(
            filevers=v,
            prodvers=v,
            mask=0x3F,
            flags=0x0,
            OS=0x40004,
            fileType=0x1,
            subtype=0x0,
        ),
        kids=[
            StringFileInfo([
                StringTable('040704b0', [
                    StringStruct('CompanyName', __vendor_full__),
                    StringStruct('FileDescription', file_description),
                    StringStruct('FileVersion', __version__),
                    StringStruct('InternalName', product_name),
                    StringStruct('LegalCopyright', __copyright__),
                    StringStruct('OriginalFilename', original_filename),
                    StringStruct('ProductName', product_name),
                    StringStruct('ProductVersion', __version__),
                ]),
            ]),
            VarFileInfo([VarStruct('Translation', [0x0407, 1200])]),
        ],
    )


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
    version=_make_version_info('ATLogger', 'ATLogger – Alarmprotokoll-Viewer', 'ATLogger.exe'),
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
    version=_make_version_info('ATLoggerTray', 'ATLogger Tray – Update-Dienst', 'ATLoggerTray.exe'),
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
