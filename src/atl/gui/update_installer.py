# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from urllib.parse import urlsplit, urlunsplit

from tufup.utils.platform_specific import install_update

WINDOWS_UPDATE_BATCH_TEMPLATE = """@echo off
{log_lines}
set "ATL_APP_PID={app_pid}"
echo Waiting for app process %ATL_APP_PID% to exit...
if not "%ATL_APP_PID%"=="0" (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Wait-Process -Id %ATL_APP_PID% -Timeout 120 -ErrorAction SilentlyContinue" > nul 2>&1
)
echo Waiting for executable lock to be released...
set "ATL_LOCK_WAIT=0"
:wait_for_exe_unlock
powershell -NoProfile -ExecutionPolicy Bypass -Command "try {{ $stream = [System.IO.File]::Open('{app_exe_ps}', [System.IO.FileMode]::Open, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None); $stream.Close(); exit 0 }} catch {{ exit 1 }}" > nul 2>&1
if not errorlevel 1 goto copy_update_files
set /a ATL_LOCK_WAIT+=1
if %ATL_LOCK_WAIT% GEQ 120 (
    echo WARNING: executable is still locked after 120 seconds.
    goto copy_update_files
)
timeout /t 1 /nobreak > nul
goto wait_for_exe_unlock
:copy_update_files
echo Moving app files...
robocopy "{src_dir}" "{dst_dir}" {robocopy_options}
set "ATL_ROBOCOPY_EXIT=%ERRORLEVEL%"
if %ATL_ROBOCOPY_EXIT% GEQ 8 (
    echo ERROR: robocopy failed with exit code %ATL_ROBOCOPY_EXIT%.
    goto end_update
)
echo Updating registry entries to version {new_version}...
reg add "{reg_key}" /v "DisplayName" /d "{app_name} Version {new_version}" /f > nul 2>&1
reg add "{reg_key}" /v "DisplayVersion" /d "{new_version}" /f > nul 2>&1
reg add "{reg_key}" /v "VersionMajor" /t REG_DWORD /d {v_major} /f > nul 2>&1
reg add "{reg_key}" /v "VersionMinor" /t REG_DWORD /d {v_minor} /f > nul 2>&1
echo Done.
echo Restarting app...
start "" "{app_exe}"
:end_update
{delete_self}
"""


def build_changelog_url(update_base_url):
    parsed_url = urlsplit(str(update_base_url).strip())
    if parsed_url.scheme and parsed_url.netloc:
        return urlunsplit((parsed_url.scheme, parsed_url.netloc, '/v4-tuf7/changelog.json', '', ''))
    return 'v4-tuf7/changelog.json'


def _powershell_single_quoted(value):
    return str(value).replace("'", "''")


def build_windows_update_install_kwargs(app_exe, app_pid, app_name, new_version, reg_key):
    v_parts = str(new_version).split('.')
    v_major = v_parts[0] if len(v_parts) > 0 else "0"
    v_minor = v_parts[1] if len(v_parts) > 1 else "0"

    return {
        'batch_template': WINDOWS_UPDATE_BATCH_TEMPLATE,
        'batch_template_extra_kwargs': {
            'app_exe': app_exe,
            'app_exe_ps': _powershell_single_quoted(app_exe),
            'app_pid': int(app_pid) if app_pid else 0,
            'app_name': app_name,
            'new_version': new_version,
            'reg_key': reg_key,
            'v_major': v_major,
            'v_minor': v_minor,
        },
        'robocopy_options_override': ['/e', '/move', '/v', '/r:10', '/w:2'],
        'log_file_name': 'tufup-update.log',
    }


def build_update_install_callback(before_install, install=install_update):
    def update_install_callback(src_dir, dst_dir, **kwargs):
        before_install()
        return install(src_dir=src_dir, dst_dir=dst_dir, **kwargs)

    return update_install_callback