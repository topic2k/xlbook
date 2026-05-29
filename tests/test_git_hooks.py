# -*- coding: utf-8 -*-
import importlib.util
import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
HOOK_PATH = PROJECT_ROOT / '.githooks' / 'pre-commit'
HOOK_HELPER_PATH = PROJECT_ROOT / '.githooks' / 'pre_commit_tests.py'


def load_hook_helper():
    spec = importlib.util.spec_from_file_location('pre_commit_tests', HOOK_HELPER_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_pre_commit_hook_delegates_to_test_helper():
    hook_text = HOOK_PATH.read_text(encoding='utf-8')

    assert hook_text.startswith('#!/bin/sh')
    assert 'python_cmd="${PYTHON:-python}"' in hook_text
    assert 'exec "$python_cmd" .githooks/pre_commit_tests.py' in hook_text


def test_pre_commit_helper_runs_pytest_tests_with_src_pythonpath(monkeypatch):
    helper = load_hook_helper()
    calls = []

    class Result:
        returncode = 0

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return Result()

    monkeypatch.setenv('PYTHONPATH', 'already-there')
    monkeypatch.setattr(helper.subprocess, 'run', fake_run)
    monkeypatch.setattr(helper.sys, 'executable', 'python-from-test')

    assert helper.main() == 0

    assert calls == [
        (
            ['python-from-test', '-m', 'pytest', 'tests'],
            {
                'cwd': PROJECT_ROOT,
                'env': helper._env_with_src_pythonpath(),
            },
        )
    ]
    assert calls[0][1]['env']['PYTHONPATH'] == str(PROJECT_ROOT / 'src') + os.pathsep + 'already-there'


def test_pre_commit_helper_aborts_commit_when_tests_fail(monkeypatch):
    helper = load_hook_helper()

    class Result:
        returncode = 1

    monkeypatch.delenv('PYTHONPATH', raising=False)
    monkeypatch.setattr(helper.subprocess, 'run', lambda *args, **kwargs: Result())

    assert helper.main() == 1