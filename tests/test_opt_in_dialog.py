# -*- coding: utf-8 -*-

from atl.gui.dlg_config import apply_opt_in_selection


class DummyConfig:
    sentry_error_reports_enabled = False
    sentry_unknown_component_reports_enabled = False


def test_apply_opt_in_selection_stores_user_choices():
    config = DummyConfig()

    apply_opt_in_selection(config, True, True)

    assert config.sentry_error_reports_enabled is True
    assert config.sentry_unknown_component_reports_enabled is True


def test_apply_opt_in_selection_disables_unknown_components_in_frozen_mode():
    config = DummyConfig()

    apply_opt_in_selection(config, True, True, is_frozen=True)

    assert config.sentry_error_reports_enabled is True
    assert config.sentry_unknown_component_reports_enabled is False


def test_apply_opt_in_selection_cancel_path_keeps_opt_in_disabled():
    config = DummyConfig()
    config.sentry_error_reports_enabled = True
    config.sentry_unknown_component_reports_enabled = True

    apply_opt_in_selection(config, False, False)

    assert config.sentry_error_reports_enabled is False
    assert config.sentry_unknown_component_reports_enabled is False