# -*- coding: utf-8 -*-
"""Smoke-Test: Tray-App-Intervall ist unabhängig von ATLogger.exe-Einstellungen."""
import pytest
from datetime import datetime, timezone, timedelta


class FakeConfig:
    update_check = True
    update_interval = 'Stündlich'
    last_update_check = ''
    tray_update_check = True
    tray_update_interval = 'Täglich'
    tray_last_update_check = ''
    update_beta = False
    ignored_versions = []
    _saved = False

    def save(self):
        self._saved = True


@pytest.fixture
def config():
    return FakeConfig()


def test_tray_get_check_interval_independent(config):
    """tray_get_check_interval liest tray_update_interval, nicht update_interval."""
    from atl.update_check import tray_get_check_interval, get_check_interval
    assert get_check_interval(config) == 'Stündlich'
    assert tray_get_check_interval(config) == 'Täglich'


def test_tray_set_check_interval_does_not_affect_main(config):
    """tray_set_check_interval schreibt nur tray_update_interval."""
    from atl.update_check import tray_set_check_interval
    tray_set_check_interval(config, 'Wöchentlich')
    assert config.tray_update_interval == 'Wöchentlich'
    assert config.update_interval == 'Stündlich'  # unverändert


def test_tray_is_auto_check_enabled_independent(config):
    """tray_is_auto_check_enabled liest tray_update_check, nicht update_check."""
    from atl.update_check import tray_is_auto_check_enabled, is_auto_check_enabled
    config.update_check = False
    config.tray_update_check = True
    assert not is_auto_check_enabled(config)
    assert tray_is_auto_check_enabled(config)


def test_tray_set_auto_check_does_not_affect_main(config):
    """tray_set_auto_check schreibt nur tray_update_check."""
    from atl.update_check import tray_set_auto_check
    config.update_check = True
    tray_set_auto_check(config, False)
    assert config.tray_update_check is False
    assert config.update_check is True  # unverändert


def test_tray_mark_update_checked_writes_tray_key(config):
    """tray_mark_update_checked schreibt tray_last_update_check, nicht last_update_check."""
    from atl.update_check import tray_mark_update_checked
    now = datetime(2026, 7, 1, 12, 0, 0, tzinfo=timezone.utc)
    tray_mark_update_checked(config, now=now)
    assert config.tray_last_update_check == now.isoformat()
    assert config.last_update_check == ''  # unverändert


def test_tray_is_update_check_due_uses_tray_keys(config):
    """tray_is_update_check_due nutzt tray_last_update_check und tray_update_interval."""
    from atl.update_check import tray_is_update_check_due
    now = datetime(2026, 7, 1, 12, 0, 0, tzinfo=timezone.utc)

    # Noch nie geprüft -> fällig
    assert tray_is_update_check_due(config, now=now)

    # Gerade geprüft -> nicht fällig (Täglich = 86400s)
    config.tray_last_update_check = now.isoformat()
    assert not tray_is_update_check_due(config, now=now)

    # Einen Tag später -> fällig
    later = now + timedelta(days=1, seconds=1)
    assert tray_is_update_check_due(config, now=later)


def test_tray_is_update_check_due_respects_tray_auto_check(config):
    """tray_is_update_check_due gibt False zurück wenn tray_update_check=False."""
    from atl.update_check import tray_is_update_check_due
    config.tray_update_check = False
    assert not tray_is_update_check_due(config)
