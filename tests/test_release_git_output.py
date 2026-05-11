# -*- coding: utf-8 -*-
from pathlib import Path
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

import release


def test_git_release_actions_use_streaming_run(monkeypatch):
    calls = []

    def fail_direct_subprocess_run(*args, **kwargs):
        pytest.fail('Git-Release-Aktionen sollen release.run() für Log-Streaming verwenden.')

    def fake_run(cmd, *args, **kwargs):
        calls.append(cmd)

    monkeypatch.setattr(release.subprocess, 'run', fail_direct_subprocess_run)
    monkeypatch.setattr(release, 'run', fake_run)

    assert release.git_commit('4.0.97', [Path('src/atl/__init__.py'), Path('changelog.json')]) is True
    release.create_git_tag('4.0.97')
    release.push_git_commit()
    release.push_git_tags()

    assert calls == [
        [sys.executable, '-m', 'pytest', 'tests'],
        ['git', 'add', 'src\\atl\\__init__.py', 'changelog.json'],
        ['git', 'commit', '-m', 'Release 4.0.97'],
        ['git', 'tag', '-a', 'v4.0.97', '-m', 'Release 4.0.97'],
        ['git', 'push', 'origin'],
        ['git', 'push', 'origin', '--tags'],
    ]


def test_git_commit_returns_false_when_streaming_run_fails(monkeypatch):
    calls = []

    def fake_run(cmd, *args, **kwargs):
        calls.append(cmd)
        if cmd[:2] == ['git', 'commit']:
            raise SystemExit(1)

    monkeypatch.setattr(release, 'run', fake_run)

    assert release.git_commit('4.0.97', [Path('src/atl/__init__.py')]) is False
    assert calls == [
        [sys.executable, '-m', 'pytest', 'tests'],
        ['git', 'add', 'src\\atl\\__init__.py'],
        ['git', 'commit', '-m', 'Release 4.0.97'],
    ]


def test_git_commit_aborts_when_tests_fail(monkeypatch):
    calls = []

    def fake_run(cmd, *args, **kwargs):
        calls.append(cmd)
        if cmd[:3] == [sys.executable, '-m', 'pytest']:
            raise SystemExit(1)

    monkeypatch.setattr(release, 'run', fake_run)

    assert release.git_commit('4.0.97', [Path('src/atl/__init__.py')]) is False
    assert calls == [
        [sys.executable, '-m', 'pytest', 'tests'],
    ]