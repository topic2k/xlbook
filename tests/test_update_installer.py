# -*- coding: utf-8 -*-

from atl.gui.update_installer import build_changelog_url, build_update_install_callback, build_windows_update_install_kwargs


def test_changelog_url_uses_v4_directory_for_stable_and_beta_repositories():
    assert build_changelog_url('https://atlogger.de/upd-repo') == 'https://atlogger.de/v4-tuf7/changelog.json'
    assert build_changelog_url('https://atlogger.de/upd-repo-beta/') == 'https://atlogger.de/v4-tuf7/changelog.json'


def test_changelog_url_preserves_configured_server():
    assert build_changelog_url('https://updates.example.test/custom/repo') == 'https://updates.example.test/v4-tuf7/changelog.json'


def test_windows_update_batch_waits_for_process_and_file_unlock():
    kwargs = build_windows_update_install_kwargs(
        app_exe=r"C:\Program Files\ATLogger 4\ATLogger.exe",
        app_pid=1234,
        app_name="ATLogger",
        new_version="4.1.2",
        reg_key=r"HKEY_LOCAL_MACHINE\Software\ATLogger",
    )

    template = kwargs['batch_template']
    extra = kwargs['batch_template_extra_kwargs']

    assert 'Wait-Process -Id %ATL_APP_PID% -Timeout 120' in template
    assert ':wait_for_exe_unlock' in template
    assert "[System.IO.File]::Open('{app_exe_ps}'" in template
    assert 'robocopy "{src_dir}" "{dst_dir}" {robocopy_options}' in template
    rendered = template.format(
        log_lines='',
        src_dir=r'C:\Temp\tufup\ATLogger',
        dst_dir=r'C:\Program Files\ATLogger 4',
        robocopy_options=' '.join(kwargs['robocopy_options_override']),
        delete_self='del "%~f0"',
        **extra,
    )
    assert 'ATLogger.exe' in rendered
    assert r'robocopy "C:\Temp\tufup\ATLogger" "C:\Program Files\ATLogger 4" /e /move /v /r:10 /w:2' in rendered
    assert extra['app_pid'] == 1234
    assert extra['v_major'] == '4'
    assert extra['v_minor'] == '1'


def test_windows_update_kwargs_limit_robocopy_retries_and_escape_powershell_path():
    kwargs = build_windows_update_install_kwargs(
        app_exe=r"C:\Apps\ATLogger's Test\ATLogger.exe",
        app_pid=None,
        app_name="ATLogger",
        new_version="4",
        reg_key=r"HKEY_LOCAL_MACHINE\Software\ATLogger",
    )

    extra = kwargs['batch_template_extra_kwargs']

    assert kwargs['robocopy_options_override'] == ['/e', '/move', '/v', '/r:10', '/w:2']
    assert kwargs['log_file_name'] == 'tufup-update.log'
    assert extra['app_pid'] == 0
    assert extra['app_exe_ps'] == r"C:\Apps\ATLogger''s Test\ATLogger.exe"
    assert extra['v_major'] == '4'
    assert extra['v_minor'] == '0'


def test_update_install_callback_runs_shutdown_before_install():
    calls = []

    def before_install():
        calls.append(('before_install',))

    def install(src_dir, dst_dir, **kwargs):
        calls.append(('install', src_dir, dst_dir, kwargs))
        return 'installed'

    callback = build_update_install_callback(before_install, install=install)

    result = callback('src', 'dst', as_admin=True)

    assert result == 'installed'
    assert calls == [
        ('before_install',),
        ('install', 'src', 'dst', {'as_admin': True}),
    ]