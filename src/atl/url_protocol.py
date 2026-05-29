# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging
import os
import sys

from .single_instance import expected_url_scheme, is_frozen


log = logging.getLogger(__name__)


def quote_command_part(value: str) -> str:
    return '"' + value.replace('"', '\\"') + '"'


def build_protocol_command(executable: str | None = None, script: str | None = None, frozen: bool | None = None) -> str:
    if executable is None:
        executable = sys.executable
    if executable is None:
        executable = 'python'
    if frozen is None:
        frozen = is_frozen()
    parts = [quote_command_part(os.path.abspath(executable))]
    if not frozen:
        if script is None:
            script = sys.argv[0]
        parts.append(quote_command_part(os.path.abspath(script)))
    parts.append('"%1"')
    return ' '.join(parts)


def register_current_url_protocol(frozen: bool | None = None) -> bool:
    if os.name != 'nt':
        return False

    try:
        import winreg
    except ImportError:
        return False

    if frozen is None:
        frozen = is_frozen()
    scheme = expected_url_scheme(frozen)
    command = build_protocol_command(frozen=frozen)
    base_path = rf'Software\Classes\{scheme}'

    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base_path) as key:
            winreg.SetValueEx(key, '', 0, winreg.REG_SZ, f'URL:ATLogger Protocol ({scheme})')
            winreg.SetValueEx(key, 'URL Protocol', 0, winreg.REG_SZ, '')
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base_path + r'\DefaultIcon') as key:
            winreg.SetValueEx(key, '', 0, winreg.REG_SZ, os.path.abspath(sys.executable) + ',0')
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base_path + r'\shell\open\command') as key:
            winreg.SetValueEx(key, '', 0, winreg.REG_SZ, command)
    except OSError as exc:
        log.warning('URL-Protokoll %s konnte nicht registriert werden: %s', scheme, exc)
        return False

    log.info('URL-Protokoll %s registriert: %s', scheme, command)
    return True
