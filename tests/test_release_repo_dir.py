# -*- coding: utf-8 -*-
"""Regressionstests: Repo-Ordnername wird aus .tufup-repo-config gelesen.

Zuvor war 'tufup-repo' fest verdrahtet, wodurch die Repo-Verwaltung (TUF) in
release_gui leer blieb, weil das reale Repo z. B. 'update-repo' heisst.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'build-tools'))

from release import get_repo_dir_name, list_repo_versions


def _write_config(repo_root: Path, repo_dir: str) -> None:
    (repo_root / '.tufup-repo-config').write_text(
        json.dumps({'app_name': 'ATLogger', 'repo_dir': repo_dir}),
        encoding='utf-8',
    )


def test_get_repo_dir_name_reads_config(tmp_path):
    _write_config(tmp_path, 'update-repo')
    assert get_repo_dir_name(tmp_path) == 'update-repo'


def test_get_repo_dir_name_defaults_without_config(tmp_path):
    assert get_repo_dir_name(tmp_path) == 'tufup-repo'


def test_list_repo_versions_uses_configured_dir(tmp_path):
    _write_config(tmp_path, 'update-repo')
    targets = tmp_path / 'update-repo' / 'targets'
    targets.mkdir(parents=True)
    (targets / 'ATLogger-4.0.1.tar.gz').write_text('x', encoding='utf-8')
    (targets / 'ATLogger-4.0.1.patch').write_text('x', encoding='utf-8')
    (targets / 'ATLogger-4.0.2.tar.gz').write_text('x', encoding='utf-8')

    versions = list_repo_versions(tmp_path, 'ATLogger')
    assert versions == ['4.0.1', '4.0.2']
