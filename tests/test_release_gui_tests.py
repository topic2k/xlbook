# -*- coding: utf-8 -*-
import importlib
import sys
import types
from pathlib import Path

import pytest


def _import_release_gui(monkeypatch):
    project_root = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(project_root))
    wx_stub = types.SimpleNamespace(Frame=object)
    monkeypatch.setitem(sys.modules, 'wx', wx_stub)
    sys.modules.pop('release_gui', None)
    return importlib.import_module('release_gui')


def test_run_release_tests_runs_pytest_before_release(monkeypatch):
    release_gui = _import_release_gui(monkeypatch)
    calls = []

    def fake_run(cmd, cwd=None, input_str=None, extra_env=None):
        calls.append((cmd, cwd, input_str, extra_env))

    monkeypatch.setattr(release_gui, 'run', fake_run)
    monkeypatch.setattr(release_gui.sys, 'executable', 'python-test')
    monkeypatch.delenv('PYTHONPATH', raising=False)

    release_gui.run_release_tests()

    assert len(calls) == 1
    cmd, cwd, input_str, extra_env = calls[0]
    assert cmd == ['python-test', '-m', 'pytest']
    assert cwd == release_gui.Path(release_gui.__file__).resolve().parent
    assert input_str is None
    assert extra_env == {'PYTHONPATH': str(cwd / 'src')}


def test_run_release_tests_preserves_existing_pythonpath(monkeypatch):
    release_gui = _import_release_gui(monkeypatch)
    monkeypatch.setenv('PYTHONPATH', 'already-there')

    env = release_gui._pytest_env(release_gui.Path('C:/project'))

    assert env['PYTHONPATH'] == f"C:\\project\\src{release_gui.os.pathsep}already-there"


def test_run_release_tests_aborts_on_failed_pytest(monkeypatch):
    release_gui = _import_release_gui(monkeypatch)

    def fake_run(cmd, cwd=None, input_str=None, extra_env=None):
        raise SystemExit(1)

    monkeypatch.setattr(release_gui, 'run', fake_run)

    with pytest.raises(release_gui.ReleaseTestError) as exc_info:
        release_gui.run_release_tests()

    assert getattr(exc_info.value, 'code') == 1
    assert 'Release wurde abgebrochen' in str(exc_info.value)


def test_run_release_calls_tests_before_release(monkeypatch):
    release_gui = _import_release_gui(monkeypatch)
    calls = []

    class Button:
        def Enable(self):
            calls.append('enable')

    class Gui:
        start_btn = Button()

        def UpdateNextVersion(self):
            calls.append('update')

    monkeypatch.setattr(release_gui, 'run_release_tests', lambda: calls.append('tests'))
    monkeypatch.setattr(release_gui, 'perform_release', lambda *args: calls.append('release'))
    monkeypatch.setattr(release_gui.wx, 'CallAfter', lambda func, *args, **kwargs: func(*args, **kwargs), raising=False)
    monkeypatch.setattr(release_gui.wx, 'MessageBox', lambda *args, **kwargs: calls.append(('message', args[:2])), raising=False)
    monkeypatch.setattr(release_gui.wx, 'OK', 1, raising=False)
    monkeypatch.setattr(release_gui.wx, 'ICON_INFORMATION', 2, raising=False)

    release_gui.ReleaseGui.RunRelease(Gui(), 'release-arg')

    assert calls[:2] == ['tests', 'release']
    assert ('message', ('Release erfolgreich abgeschlossen!', 'Erfolg')) in calls


def test_run_release_does_not_release_when_tests_fail(monkeypatch):
    release_gui = _import_release_gui(monkeypatch)
    calls = []

    class Button:
        def Enable(self):
            calls.append('enable')

    class Gui:
        start_btn = Button()

        def UpdateNextVersion(self):
            calls.append('update')

    def fail_tests():
        calls.append('tests')
        raise release_gui.ReleaseTestError(1)

    monkeypatch.setattr(release_gui, 'run_release_tests', fail_tests)
    monkeypatch.setattr(release_gui, 'perform_release', lambda *args: calls.append('release'))
    monkeypatch.setattr(release_gui.wx, 'CallAfter', lambda func, *args, **kwargs: func(*args, **kwargs), raising=False)
    monkeypatch.setattr(release_gui.wx, 'MessageBox', lambda *args, **kwargs: calls.append(('message', args[:2])), raising=False)
    monkeypatch.setattr(release_gui.wx, 'OK', 1, raising=False)
    monkeypatch.setattr(release_gui.wx, 'ICON_ERROR', 4, raising=False)

    release_gui.ReleaseGui.RunRelease(Gui(), 'release-arg')

    assert 'release' not in calls
    assert ('message', ('Tests fehlgeschlagen (Exit-Code 1). Release wurde abgebrochen.', 'Tests fehlgeschlagen')) in calls