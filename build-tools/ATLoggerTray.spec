# -*- mode: python ; coding: utf-8 -*-
"""Standalone-Spec zum schnellen Kompilieren von ATLoggerTray.

Erzeugt nur die Tray-EXE samt Abhängigkeiten.  Die resultierende
``dist/ATLoggerTray/ATLoggerTray.exe`` kann direkt in ein bestehendes
ATLogger-Installationsverzeichnis kopiert werden.

Aufruf (aus der Projektwurzel):
    pyinstaller build-tools/ATLoggerTray.spec
"""
import os
import sys
from pathlib import Path
from PyInstaller.utils.hooks import copy_metadata, collect_submodules

# Diese Spec liegt in build-tools/. Damit alle relativen Pfade (src/, changelog.json, ...)
# unabhängig vom Aufruf-Ort auf die Projektwurzel zeigen, wird das Arbeitsverzeichnis
# auf das übergeordnete Verzeichnis der Spec gesetzt.
os.chdir(Path(SPECPATH).parent)

sys.path.insert(0, str(Path('src').resolve()))

from atl import __app__

_common_datas = [
    *copy_metadata('odfdo'),
    ('src\\atl\\images', 'atl\\images'),
    ('src\\atl\\root.json', 'atl'),
    ('src\\atl\\root-beta.json', 'atl'),
    ('src\\atl\\fonts\\*.ttf', 'atl\\fonts'),
    ('changelog.json', '.'),
]
_common_hiddenimports = [
    'atl.tray_app',
    'atl.update_check',
    'tufup.client',
]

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

pyz_tray = PYZ(a_tray.pure)

exe_tray = EXE(
    pyz_tray,
    a_tray.scripts,
    [],
    exclude_binaries=True,
    name=f'{__app__}Tray',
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
    exe_tray,
    a_tray.binaries,
    a_tray.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name=f'{__app__}Tray',
)
