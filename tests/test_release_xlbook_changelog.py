# -*- coding: utf-8 -*-
"""Tests für die xlbook-spezifische Changelog-Logik in release.py."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / 'build-tools'))

import release  # noqa: E402


def test_split_xlbook_commits_separates_submodule_markers():
    commits = [
        'feat(build-tools): irgendwas',
        'xlbook aktualisiert auf 1161cf6',
        'fix(gui): irgendwas',
        'xlbook aktualisiert auf 837df17',
    ]
    main, markers = release.split_xlbook_commits(commits)
    assert main == ['feat(build-tools): irgendwas', 'fix(gui): irgendwas']
    assert markers == ['xlbook aktualisiert auf 1161cf6', 'xlbook aktualisiert auf 837df17']


def test_split_xlbook_commits_keeps_normal_xlbook_mentions():
    # Normale ATLogger-Commits, die xlbook nur erwähnen, bleiben erhalten.
    commits = [
        'feat(build-tools): Verbesserte Aktualisierung von xlbook mit Konsistenzprüfungen',
        'Dateizugriff oder Verarbeitung in `xlbook` aktualisiert.',
    ]
    main, markers = release.split_xlbook_commits(commits)
    assert main == commits
    assert markers == []


def test_get_xlbook_commit_messages_skips_when_unchanged(monkeypatch):
    def fail(*a, **k):
        pytest.fail('subprocess.run darf bei unverändertem Zeiger nicht aufgerufen werden')

    monkeypatch.setattr(release.subprocess, 'run', fail)
    assert release.get_xlbook_commit_messages('abc', 'abc') == []
    assert release.get_xlbook_commit_messages(None, 'abc') == []
    assert release.get_xlbook_commit_messages('abc', None) == []


def test_get_xlbook_changes_reads_submodule_log(monkeypatch):
    calls = []

    def fake_run(cmd, *args, **kwargs):
        calls.append(cmd)
        if cmd[:2] == ['git', 'rev-parse']:
            ref = cmd[2]
            ptr = 'OLDPTR' if 'v4.0.152' in ref else 'NEWPTR'
            return subprocess.CompletedProcess(cmd, 0, stdout=ptr + '\n', stderr='')
        # git -C libs/xlbook log ...
        out = 'Erste xlbook-Änderung\nZweite xlbook-Änderung\n'
        return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr='')

    monkeypatch.setattr(release.subprocess, 'run', fake_run)
    changes = release.get_xlbook_changes('v4.0.152', 'v4.0.153')
    assert changes == ['Erste xlbook-Änderung', 'Zweite xlbook-Änderung']
    # Der Submodul-Log muss den ..-Bereich der beiden Zeiger verwenden.
    log_cmd = calls[-1]
    assert log_cmd[:3] == ['git', '-C', release.XLBOOK_SUBMODULE_PATH]
    assert 'OLDPTR..NEWPTR' in log_cmd


def test_update_changelog_json_filters_markers_and_adds_section(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    commits = [
        'feat: neues Feature',
        'xlbook aktualisiert auf 1161cf6',
        'fix: kleiner Fehler',
    ]
    xlbook_changes = ['xlbook Fix A', 'xlbook Feature B']

    release.update_changelog_json('4.0.200', commits, dry_run=False, xlbook_changes=xlbook_changes)

    data = json.loads((tmp_path / 'changelog.json').read_text(encoding='utf-8'))
    assert data['4.0.200'] == [
        'feat: neues Feature',
        'fix: kleiner Fehler',
        release.XLBOOK_SECTION_HEADER,
        'xlbook Fix A',
        'xlbook Feature B',
    ]
    # Kein automatischer Submodul-Marker in der ATLogger-Liste.
    assert not any(release.XLBOOK_MARKER_RE.match(e) for e in data['4.0.200'])


def test_update_changelog_json_without_xlbook_changes_has_no_section(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    release.update_changelog_json('4.0.201', ['feat: nur ATLogger'], dry_run=False, xlbook_changes=[])
    data = json.loads((tmp_path / 'changelog.json').read_text(encoding='utf-8'))
    assert data['4.0.201'] == ['feat: nur ATLogger']
    assert release.XLBOOK_SECTION_HEADER not in data['4.0.201']
