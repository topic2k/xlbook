# -*- mode: python ; coding: utf-8 -*-
import os
import sys
from pathlib import Path
from PyInstaller.utils.hooks import copy_metadata, collect_submodules

# Diese Spec liegt in build-tools/. Damit alle relativen Pfade (src/, changelog.json,
# docs/, ...) unabhängig vom Aufruf-Ort auf die Projektwurzel zeigen, wird das
# Arbeitsverzeichnis auf das übergeordnete Verzeichnis der Spec gesetzt.
_PROJECT_ROOT = Path(SPECPATH).parent
os.chdir(_PROJECT_ROOT)

sys.path.insert(0, str(Path('src').resolve()))

# PyInstaller (6.x) löst relative Pfade im Analysis(...) – sowohl Skripte als auch
# datas/icon – relativ zum Spec-Verzeichnis (build-tools/) auf, nicht relativ zum
# via os.chdir gesetzten Arbeitsverzeichnis. Deshalb werden alle projektinternen
# Quellpfade hier absolut aus der Projektwurzel gebildet.
def _p(rel):
    return str(_PROJECT_ROOT / Path(rel))


_MAIN_SCRIPT = _p('src/ATLogger.py')
_TRAY_SCRIPT = _p('src/ATLoggerTray.py')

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
    devices_dir = _PROJECT_ROOT / 'src' / 'atl' / 'devices'
    for report in sorted(devices_dir.glob('*/event_coverage_report.txt')):
        target_dir = Path('atl') / 'devices' / report.parent.name
        reports.append((str(report), str(target_dir)))
    return reports

def _collect_pkg_metadata():
    """Kopiert die dist-info-Metadaten der im Info-Dialog angezeigten Pakete.

    Ohne diese Metadaten kann ``importlib.metadata`` in der gefrorenen
    Anwendung keine Paketversionen ermitteln, sodass im ``AboutDialog`` unter
    "Laufzeitumgebung" die Versionen fehlen würden.
    """
    metas = []
    for dist in [
        'odfdo', 'wxPython', 'serialx', 'pyserial', 'xlrd', 'xlwt',
        'openpyxl', 'pillow', 'lxml', 'tufup', 'tuf', 'cryptography',
        'requests', 'xlbook',
    ]:
        try:
            metas += copy_metadata(dist)
        except Exception:
            # Nicht installierte/optionale Pakete überspringen.
            pass
    return metas


_common_datas = [
    *_collect_pkg_metadata(),
    (_p('src/atl/images'), 'atl\\images'),
    (_p('src/atl/root.json'), 'atl'),
    (_p('src/atl/root-beta.json'), 'atl'),
    *collect_event_coverage_reports(),
    (_p('src/atl/fonts/*.ttf'), 'atl\\fonts'),
    (_p('changelog.json'), '.'),
    (_p('docs/Benutzerhandbuch.html'), 'docs'),
]
_common_hiddenimports = [
    *collect_submodules('atl.devices'),
    'atl.background_service',
    'atl.tray_app',
    'atl.update_check',
    'tufup.client',
]

a = Analysis(
    [_MAIN_SCRIPT],
    pathex=[_p('src')],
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
    [_TRAY_SCRIPT],
    pathex=[_p('src')],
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
MERGE((a, __app__, __app__), (a_tray, f'{__app__}Tray', f'{__app__}Tray'))

pyz = PYZ(a.pure)
pyz_tray = PYZ(a_tray.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=__app__,
    icon=_p('src/atl/images/Newsfire.ico'),
    version=_make_version_info(__app__, 'ATLogger – Alarmprotokoll-Viewer', f'{__app__}.exe'),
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
    name=f'{__app__}Tray',
    icon=_p('src/atl/images/Newsfire.ico'),
    version=_make_version_info(f'{__app__}Tray', 'ATLogger Tray – Update-Dienst', f'{__app__}Tray.exe'),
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
    name=__app__,
)
