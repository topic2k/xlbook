# -*- coding: utf-8 -*-
"""Regressionstests fuer Komponenten-Tree-Navigation."""

import sqlite3

from atl.components import init_sample_database
from atl.components.db import ComponentsDB, FIELD_SCHEMA, MAINTENANCE_REQUIREMENTS, component_preset_values
from atl.components.maintenance_sync import MaintenanceSyncClient, MaintenanceSyncStore
from atl.gui import componentspage as componentspage_module
from atl.gui.componentspage import (
    ComponentsPage,
    MaintenanceAdminPage,
    MaintenancePage,
    _MaintenanceAutoRulesDialog,
    _detect_import_device,
    _format_linienbelegung,
    _label_for,
    _maintenance_device_column_choices,
    _maintenance_device_column_key,
    _maintenance_device_event_choices,
    _parse_linienbelegung,
)


def test_maintenance_session_caches_clears_and_finishes_required_fields(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        ring_id = db.add_component('ring', 'Ring 1', parent_id=bmz_id)
        melder_id = db.add_component('melder', 'Melder 1', parent_id=ring_id)
        db.set_prop(melder_id, 'zuletzt_geprueft', '2026-01-10')

        session_id = db.start_maintenance_session('wartung', [bmz_id])

        assert db.get_prop_value(melder_id, 'zuletzt_geprueft') == ''
        assert db.get_maintenance_field_state(
            session_id, melder_id, 'zuletzt_geprueft',
        ) == ('2026-01-10', '', False)
        assert not db.can_finish_maintenance_session(session_id)

        db.set_prop(melder_id, 'zuletzt_geprueft', '2026-05-12')
        db.set_maintenance_field_state(
            session_id, melder_id, 'zuletzt_geprueft', '2026-05-12', True,
        )
        db.finish_maintenance_session(session_id)

        assert db.get_prop_value(melder_id, 'zuletzt_geprueft') == '2026-05-12'
        assert db.list_field_history(melder_id, 'zuletzt_geprueft')[0][1] == '2026-01-10'
    finally:
        db.close()


def test_maintenance_auto_rules_apply_to_new_log_entry(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        ring_id = db.add_component('ring', 'Ring 1', parent_id=bmz_id)
        melder_id = db.add_component('melder', 'Melder 1', parent_id=ring_id)
        db.set_prop(melder_id, 'gruppennummer', '12')
        db.set_prop(melder_id, 'meldernummer', '3')
        db.set_prop(melder_id, 'zuletzt_geprueft', '2026-01-10')
        db.set_maintenance_rule('melder', 'zuletzt_geprueft', 'wartung', 'required')
        db.set_maintenance_auto_rules(
            'melder',
            'zuletzt_geprueft',
            'wartung',
            [{'device': 'Esser_IQ8', 'event_pattern': 'TEST ALARM', 'action': 'copy_event_value', 'source_column': 'datum'}],
        )
        session_id = db.start_maintenance_session('wartung', [bmz_id])

        page = MaintenancePage.__new__(MaintenancePage)
        page._db = db
        page._maintenance_session_id = session_id
        page._maintenance_mode = 'wartung'
        page._maintenance_status = 'running'

        changed = page.apply_maintenance_auto_rules_for_entries({
            'datum': '2026-05-14',
            'event': 'TEST ALARM',
            'mg': '012',
            'em': '003',
            'device': 'Esser_IQ8',
        })

        assert changed == 1
        assert db.get_prop_value(melder_id, 'zuletzt_geprueft') == '2026-05-14'
        assert db.get_maintenance_field_state(
            session_id, melder_id, 'zuletzt_geprueft',
        ) == ('2026-01-10', '2026-05-14', True)
    finally:
        db.close()


def test_maintenance_auto_rule_set_today_accepts_wildcard_event_and_checks_field(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        ring_id = db.add_component('ring', 'Ring 1', parent_id=bmz_id)
        melder_id = db.add_component('melder', 'Melder 1', parent_id=ring_id)
        db.set_prop(melder_id, 'gruppennummer', '12')
        db.set_prop(melder_id, 'meldernummer', '3')
        db.set_prop(melder_id, 'zuletzt_geprueft', '2026-01-10')
        db.set_maintenance_rule('melder', 'zuletzt_geprueft', 'wartung', 'required')
        db.set_maintenance_auto_rules(
            'melder',
            'zuletzt_geprueft',
            'wartung',
            [{'device': '*', 'event_pattern': '*', 'action': 'set_today', 'source_column': ''}],
        )
        session_id = db.start_maintenance_session('wartung', [bmz_id])

        page = MaintenancePage.__new__(MaintenancePage)
        page._db = db
        page._maintenance_session_id = session_id
        page._maintenance_mode = 'wartung'
        page._maintenance_status = 'running'

        changed = page.apply_maintenance_auto_rules_for_entries({
            'Ereignis': 'FEUER',
            'Gruppe': '12',
            'Melder': '3',
        })

        assert changed == 1
        _previous, current, checked = db.get_maintenance_field_state(
            session_id, melder_id, 'zuletzt_geprueft',
        )
        assert current
        assert checked is True
    finally:
        db.close()


def test_maintenance_auto_rule_matches_translated_device_event(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        ring_id = db.add_component('ring', 'Ring 1', parent_id=bmz_id)
        melder_id = db.add_component('melder', 'Melder 1', parent_id=ring_id)
        db.set_prop(melder_id, 'gruppennummer', '12')
        db.set_prop(melder_id, 'meldernummer', '3')
        db.set_prop(melder_id, 'zuletzt_geprueft', '2026-01-10')
        db.set_maintenance_rule('melder', 'zuletzt_geprueft', 'inspektion', 'required')
        db.set_maintenance_auto_rules(
            'melder',
            'zuletzt_geprueft',
            'inspektion',
            [{
                'device': 'Notifier_NF3000',
                'event_pattern': 'FEUER',
                'action': 'copy_event_value',
                'source_column': 'datum',
            }],
        )
        session_id = db.start_maintenance_session('inspektion', [bmz_id])

        page = MaintenancePage.__new__(MaintenancePage)
        page._db = db
        page._maintenance_session_id = session_id
        page._maintenance_mode = 'inspektion'
        page._maintenance_status = 'running'

        changed = page.apply_maintenance_auto_rules_for_entries({
            'device': 'Notifier_NF3000',
            'datum': '2026-05-14',
            'Ereignis': '* FEUERALARM *',
            'Gruppe': '12',
            'Melder': '3',
        })

        assert changed == 1
        assert db.get_prop_value(melder_id, 'zuletzt_geprueft') == '2026-05-14'
        assert db.get_maintenance_field_state(
            session_id, melder_id, 'zuletzt_geprueft',
        ) == ('2026-01-10', '2026-05-14', True)
    finally:
        db.close()


def test_maintenance_auto_rule_uses_current_device_for_log_entry_without_device(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        ring_id = db.add_component('ring', 'Ring 1', parent_id=bmz_id)
        melder_id = db.add_component('melder', 'Melder 1', parent_id=ring_id)
        db.set_prop(melder_id, 'gruppennummer', '12')
        db.set_prop(melder_id, 'meldernummer', '3')
        db.set_prop(melder_id, 'zuletzt_geprueft', '2026-01-10')
        db.set_maintenance_rule('melder', 'zuletzt_geprueft', 'inspektion', 'required')
        db.set_maintenance_auto_rules(
            'melder',
            'zuletzt_geprueft',
            'inspektion',
            [{
                'device': 'Notifier_NF3000',
                'event_pattern': 'FEUER',
                'action': 'copy_event_value',
                'source_column': 'datum',
            }],
        )
        session_id = db.start_maintenance_session('inspektion', [bmz_id])

        page = MaintenancePage.__new__(MaintenancePage)
        page._db = db
        page._maintenance_session_id = session_id
        page._maintenance_mode = 'inspektion'
        page._maintenance_status = 'running'
        page._maintenance_current_device = 'atl.devices.Notifier_NF3000'

        changed = page.apply_maintenance_auto_rules_for_entries({
            'datum': '2026-02-17',
            'event': '* FEUERALARM *',
            'mg': '00012',
            'em': '00003',
        })

        assert changed == 1
        assert db.get_prop_value(melder_id, 'zuletzt_geprueft') == '2026-02-17'
        assert db.get_maintenance_field_state(
            session_id, melder_id, 'zuletzt_geprueft',
        ) == ('2026-01-10', '2026-02-17', True)
    finally:
        db.close()


def test_maintenance_optional_checked_component_is_complete(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        ring_id = db.add_component('ring', 'Ring 1', parent_id=bmz_id)
        melder_id = db.add_component('melder', 'Melder 1', parent_id=ring_id)
        db.set_prop(melder_id, 'zuletzt_geprueft', '2026-01-10')
        db.set_maintenance_rule('melder', 'zuletzt_geprueft', 'wartung', 'optional')
        session_id = db.start_maintenance_session('wartung', [bmz_id])

        page = MaintenancePage.__new__(MaintenancePage)
        page._db = db
        page._maintenance_session_id = session_id
        page._maintenance_mode = 'wartung'

        assert page._maintenance_component_status(melder_id) == 'optional_only'

        db.set_maintenance_field_state(
            session_id, melder_id, 'zuletzt_geprueft', '2026-05-14', True,
        )

        assert page._maintenance_component_status(melder_id) == 'complete'
    finally:
        db.close()


def test_maintenance_checklist_payload_contains_components_and_short_history(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        ring_id = db.add_component('ring', 'Ring 1', parent_id=bmz_id)
        melder_id = db.add_component('melder', 'Melder 1', parent_id=ring_id)
        db.set_prop(melder_id, 'zuletzt_geprueft', '2026-01-10')
        for day in range(1, 7):
            db.add_field_history(melder_id, 'zuletzt_geprueft', f'2025-01-0{day}', 'import')

        session_id = db.start_maintenance_session('wartung', [bmz_id])
        db.set_prop(melder_id, 'zuletzt_geprueft', '2026-05-12')
        db.set_maintenance_field_state(
            session_id, melder_id, 'zuletzt_geprueft', '2026-05-12', True,
        )
        db.finish_maintenance_session(session_id)

        payload = db.build_maintenance_checklist_payload(session_id)

        assert payload['schema_version'] == 1
        assert payload['session']['status'] == 'finished'
        assert payload['session']['bmz_ids'] == [bmz_id]
        assert any(comp['id'] == melder_id for comp in payload['components'])
        entry = next(
            item for item in payload['checklist']
            if item['component_id'] == melder_id and item['key'] == 'zuletzt_geprueft'
        )
        assert entry['requirement'] == 'required'
        assert entry['previous_value'] == '2026-01-10'
        assert entry['current_value'] == '2026-05-12'
        assert entry['checked'] is True
        assert len(entry['history']) == 4
    finally:
        db.close()


def test_maintenance_sync_store_persists_queue_and_drops_empty_table(tmp_path):
    queue_path = str(tmp_path / 'queue.db')
    store = MaintenanceSyncStore(queue_path)
    try:
        assert store.pending_count() == 0
        queue_id = store.enqueue({'session': {'id': 1}, 'checklist': [{'key': 'x'}]})
        assert store.pending_count() == 1
    finally:
        store.close()

    reopened = MaintenanceSyncStore(queue_path)
    try:
        pending = reopened.list_pending()
        assert len(pending) == 1
        assert pending[0][0] == queue_id
        assert pending[0][2]['session']['id'] == 1
        reopened.mark_sent(queue_id)
        assert reopened.pending_count() == 0
        assert not reopened._table_exists()
    finally:
        reopened.close()


def test_maintenance_sync_client_is_placeholder_until_server_exists():
    client = MaintenanceSyncClient(online=False)
    try:
        client.login('techniker', 'secret')
    except ConnectionError:
        pass
    else:
        raise AssertionError('offline placeholder client must reject login')

    online = MaintenanceSyncClient(online=True)
    assert online.login('', 'secret') is False
    assert online.login('techniker', 'secret') is True
    assert online.upload_checklist({'session': {'id': 1}}) is True


def test_maintenance_hidden_rule_preserves_field_without_state(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        ring_id = db.add_component('ring', 'Ring 1', parent_id=bmz_id)
        melder_id = db.add_component('melder', 'Melder 1', parent_id=ring_id)
        db.set_prop(melder_id, 'zuletzt_geprueft', '2026-01-10')
        db.set_prop(melder_id, 'meldertext', 'Flur 1')
        db.set_maintenance_rule('melder', 'zuletzt_geprueft', 'wartung', 'hidden')
        db.set_maintenance_rule('melder', 'meldertext', 'wartung', 'hidden')

        session_id = db.start_maintenance_session('wartung', [bmz_id])

        assert db.get_prop_value(melder_id, 'zuletzt_geprueft') == '2026-01-10'
        assert db.get_prop_value(melder_id, 'meldertext') == 'Flur 1'
        assert db.get_maintenance_field_state(session_id, melder_id, 'zuletzt_geprueft') is None
        assert db.get_maintenance_field_state(session_id, melder_id, 'meldertext') is None
        assert db.maintenance_component_progress(session_id, melder_id, 'wartung') == (0, 0, False)
        assert db.can_finish_maintenance_session(session_id)
    finally:
        db.close()


def test_maintenance_page_filters_hidden_fields():
    page = MaintenancePage.__new__(MaintenancePage)
    page._maintenance_session_id = 1
    page._maintenance_mode = 'wartung'
    page._db = _MaintenanceRuleDB({('melder', 'meldertext', 'wartung'): ('hidden', None, None)})
    props = [
        ('zuletzt_geprueft', 'date', '2026-01-10', None, 0),
        ('meldertext', 'text', 'Flur 1', None, 1),
    ]

    assert page._visible_maintenance_props(1, 'melder', props) == [props[0]]


def test_maintenance_admin_offers_hidden_requirement():
    assert 'hidden' in MAINTENANCE_REQUIREMENTS


def test_maintenance_auto_rules_support_multiple_devices(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        db.set_maintenance_rule('bmz', 'standort', 'wartung', 'optional')
        db.set_maintenance_auto_rules(
            'bmz',
            'standort',
            'wartung',
            [
                {
                    'device': 'Esser_IQ8',
                    'event_pattern': 'Feuer Melder {gruppe}-{melder}',
                    'action': 'set_today',
                    'enabled': True,
                },
                {
                    'device': 'Notifier_NF3000',
                    'event_pattern': 'ALARM Zone {gruppe} Point {melder}',
                    'action': 'copy_event_value',
                    'source_column': 'ereignis',
                    'enabled': False,
                },
            ],
        )

        rules = db.list_maintenance_auto_rules('bmz', 'standort', 'wartung')

        assert [(row[1], row[2], row[3], row[4], row[5], row[6]) for row in rules] == [
            ('Esser_IQ8', 'Feuer Melder {gruppe}-{melder}', 'set_today', '', True, 0),
            (
                'Notifier_NF3000',
                'ALARM Zone {gruppe} Point {melder}',
                'copy_event_value',
                'ereignis',
                False,
                1,
            ),
        ]

        db.set_maintenance_auto_rules(
            'bmz',
            'standort',
            'wartung',
            [('Telenot_Complex', 'Einbruch MG {gruppe} EM {melder}', 'check', True)],
        )

        assert [row[1:6] for row in db.list_maintenance_auto_rules('bmz', 'standort', 'wartung')] == [
            ('Telenot_Complex', 'Einbruch MG {gruppe} EM {melder}', 'check', '', True),
        ]
    finally:
        db.close()


def test_maintenance_auto_rules_mirror_legacy_single_rule(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        db.set_maintenance_rule(
            'bmz',
            'modell',
            'inspektion',
            'required',
            'Esser_IQ8',
            'Revision BMZ',
        )

        rules = db.list_maintenance_auto_rules('bmz', 'modell', 'inspektion')

        assert [(row[1], row[2], row[3], row[4], row[5]) for row in rules] == [
            ('Esser_IQ8', 'Revision BMZ', 'set_today', '', True),
        ]
    finally:
        db.close()


def test_maintenance_auto_rules_copy_event_value_requires_device_and_source(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        db.set_maintenance_auto_rules(
            'bmz',
            'standort',
            'wartung',
            [
                {
                    'device': '*',
                    'event_pattern': 'Feuer',
                    'action': 'copy_event_value',
                    'source_column': 'ereignis',
                },
                {
                    'device': 'Esser_IQ8',
                    'event_pattern': 'Stoerung',
                    'action': 'copy_event_value',
                },
                {
                    'device': 'Esser_IQ8',
                    'event_pattern': 'Alarm',
                    'action': 'copy_event_value',
                    'source_column': 'ereignis',
                },
            ],
        )

        rules = db.list_maintenance_auto_rules('bmz', 'standort', 'wartung')

        assert [(row[1], row[2], row[3], row[4]) for row in rules] == [
            ('*', 'Feuer', 'set_today', ''),
            ('Esser_IQ8', 'Stoerung', 'set_today', ''),
            ('Esser_IQ8', 'Alarm', 'copy_event_value', 'ereignis'),
        ]
    finally:
        db.close()


def test_maintenance_admin_auto_rule_summary(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        page = MaintenanceAdminPage.__new__(MaintenanceAdminPage)
        page._db = db

        assert page._auto_rule_summary('bmz', 'standort', 'wartung') == 'keine'

        db.set_maintenance_auto_rules(
            'bmz',
            'standort',
            'wartung',
            [('Esser_IQ8', 'Feuer', 'set_today', True)],
        )
        assert page._auto_rule_summary('bmz', 'standort', 'wartung') == '1 Regel: Esser_IQ8'

        db.set_maintenance_auto_rules(
            'bmz',
            'standort',
            'wartung',
            [
                ('Esser_IQ8', 'Feuer', 'set_today', True),
                ('Notifier_NF3000', 'Alarm', 'set_today', True),
                ('Telenot_Complex', 'Einbruch', 'check', False),
            ],
        )
        assert page._auto_rule_summary('bmz', 'standort', 'wartung') == '2 aktiv / 3 Regeln'
    finally:
        db.close()


def test_maintenance_admin_locks_ui_during_active_session():
    page = MaintenanceAdminPage.__new__(MaintenanceAdminPage)
    page._db = _MaintenanceAdminLockDB((1, 'wartung', 'running', [10]))
    page._maintenance_admin_locked = False
    page._kind_choice = _AdminControl()
    page._btn_auto_rules = _AdminControl()
    page._grid = _AdminGrid([['melder', 'wartung', 'required', 'keine', 'Zuletzt geprüft']])
    page._lock_notice = _AdminControl()

    assert page._refresh_admin_lock_state()
    assert page._maintenance_admin_locked is True
    assert page._kind_choice.enabled is False
    assert page._btn_auto_rules.enabled is False
    assert page._grid.enabled is False
    assert page._lock_notice.visible is True
    assert 'gesperrt' in page._lock_notice.label


def test_maintenance_admin_ignores_grid_change_during_active_session():
    page = MaintenanceAdminPage.__new__(MaintenanceAdminPage)
    db = _MaintenanceAdminLockDB((1, 'wartung', 'running', [10]))
    page._db = db
    page._kind_keys = ['melder']
    page._kind_choice = _AdminChoice(0)
    page._btn_auto_rules = _AdminControl()
    page._grid = _AdminGrid([['zuletzt_geprueft', 'wartung', 'optional', 'keine', 'Zuletzt geprüft']])
    page._lock_notice = _AdminControl()

    page._on_grid_changed(_GridChangedEvent(0))

    assert db.set_rule_calls == []


def test_maintenance_admin_handles_locked_database_on_rule_change():
    page = MaintenanceAdminPage.__new__(MaintenanceAdminPage)
    db = _MaintenanceAdminLockDB(None, lock_on_set=True)
    page._db = db
    page._maintenance_admin_locked = False
    page._kind_keys = ['melder']
    page._kind_choice = _AdminChoice(0)
    page._btn_auto_rules = _AdminControl()
    page._grid = _AdminGrid([['zuletzt_geprueft', 'wartung', 'required', 'keine', 'Zuletzt geprüft']])
    page._lock_notice = _AdminControl()

    page._on_grid_changed(_GridChangedEvent(0))

    assert db.set_rule_calls == [('melder', 'zuletzt_geprueft', 'wartung', 'required')]
    assert db.rollback_calls == 1
    assert page._maintenance_admin_locked is True
    assert page._kind_choice.enabled is False
    assert page._btn_auto_rules.enabled is False
    assert page._grid.enabled is False
    assert page._grid.read_only[(0, 2)] is True
    assert page._lock_notice.visible is True
    assert 'nicht gespeichert' in page._lock_notice.label


def test_maintenance_admin_shows_rule_dropdown_on_cell_select(monkeypatch):
    page = MaintenanceAdminPage.__new__(MaintenanceAdminPage)
    page._maintenance_admin_locked = False
    page._rule_editor_open_pending = False
    page._grid = _AdminGrid([['zuletzt_geprueft', 'wartung', 'required', 'keine', 'Zuletzt geprüft']])
    monkeypatch.setattr(componentspage_module.wx, 'CallAfter', lambda func, *args, **kwargs: func(*args, **kwargs))

    event = _GridSelectEvent(0, 2)
    page._on_grid_select_cell(event)

    assert event.skipped is True
    assert page._rule_editor_open_pending is False
    assert page._grid.cursor == (0, 2)
    assert page._grid.visible_cell == (0, 2)
    assert page._grid.focused is True
    assert page._grid.edit_control_enabled is True
    assert page._grid.edit_control_shown is True


def test_maintenance_admin_shows_rule_dropdown_on_first_cell_click(monkeypatch):
    page = MaintenanceAdminPage.__new__(MaintenanceAdminPage)
    page._maintenance_admin_locked = False
    page._rule_editor_open_pending = False
    page._grid = _AdminGrid([['zuletzt_geprueft', 'wartung', 'required', 'keine', 'Zuletzt geprüft']])
    page._grid.cursor = (0, 2)
    monkeypatch.setattr(componentspage_module.wx, 'CallAfter', lambda func, *args, **kwargs: func(*args, **kwargs))

    event = _GridSelectEvent(0, 2)
    page._on_grid_cell_left_click(event)

    assert event.skipped is True
    assert page._rule_editor_open_pending is False
    assert page._grid.cursor == (0, 2)
    assert page._grid.visible_cell == (0, 2)
    assert page._grid.focused is True
    assert page._grid.edit_control_enabled is True
    assert page._grid.edit_control_shown is True


def test_maintenance_admin_rule_dropdown_select_is_not_reentrant(monkeypatch):
    page = MaintenanceAdminPage.__new__(MaintenanceAdminPage)
    page._maintenance_admin_locked = False
    page._rule_editor_open_pending = False
    page._grid = _AdminGrid([['zuletzt_geprueft', 'wartung', 'required', 'keine', 'Zuletzt geprüft']])
    call_after_calls = []
    monkeypatch.setattr(componentspage_module.wx, 'CallAfter', lambda *args, **kwargs: call_after_calls.append((args, kwargs)))

    first_event = _GridSelectEvent(0, 2)
    second_event = _GridSelectEvent(0, 2)
    page._on_grid_select_cell(first_event)
    page._on_grid_select_cell(second_event)

    assert first_event.skipped is True
    assert second_event.skipped is True
    assert len(call_after_calls) == 1
    assert page._rule_editor_open_pending is True


def test_maintenance_admin_does_not_show_rule_dropdown_when_locked(monkeypatch):
    page = MaintenanceAdminPage.__new__(MaintenanceAdminPage)
    page._maintenance_admin_locked = True
    page._rule_editor_open_pending = False
    page._grid = _AdminGrid([['zuletzt_geprueft', 'wartung', 'required', 'keine', 'Zuletzt geprüft']])
    call_after_calls = []
    monkeypatch.setattr(componentspage_module.wx, 'CallAfter', lambda *args, **kwargs: call_after_calls.append((args, kwargs)))

    event = _GridSelectEvent(0, 2)
    page._on_grid_select_cell(event)

    assert event.skipped is True
    assert call_after_calls == []
    assert page._grid.edit_control_enabled is False
    assert page._grid.edit_control_shown is False


def test_maintenance_start_refreshes_admin_lock_immediately():
    page = _MaintenancePageForStart.__new__(_MaintenancePageForStart)
    db = _MaintenanceStartDB()
    admin = _MaintenanceAdminRefreshSpy()
    page._parent = _Notebook([page, admin])
    page._db = db
    page._maintenance_session_id = None
    page._maintenance_status = 'idle'
    page._maintenance_mode = 'wartung'
    page._mode_choice = _AdminChoice(0)
    page._current_id = None
    page._current_kind = None
    page._selected_bmz_scope = lambda: [10]
    page._load_tree = lambda: None
    page._refresh_unchecked_detectors = lambda: None
    page._update_maintenance_buttons = lambda: None

    page._on_maintenance_start_stop(None)

    assert db.started_sessions == [('wartung', [10])]
    assert page._maintenance_session_id == 23
    assert page._maintenance_status == 'running'
    assert admin.refresh_count == 1


def test_maintenance_start_disables_admin_widgets_via_top_window(monkeypatch):
    page = _MaintenancePageForStart.__new__(_MaintenancePageForStart)
    db = _MaintenanceStartDB()
    admin = MaintenanceAdminPage.__new__(MaintenanceAdminPage)
    page._parent = _WindowNode()
    page._db = db
    page._maintenance_session_id = None
    page._maintenance_status = 'idle'
    page._maintenance_mode = 'wartung'
    page._mode_choice = _AdminChoice(0)
    page._current_id = None
    page._current_kind = None
    page._selected_bmz_scope = lambda: [10]
    page._load_tree = lambda: None
    page._refresh_unchecked_detectors = lambda: None
    page._update_maintenance_buttons = lambda: None
    admin._db = db
    admin._maintenance_admin_locked = False
    admin._kind_choice = _AdminControl()
    admin._btn_auto_rules = _AdminControl()
    admin._grid = _AdminGrid([['zuletzt_geprueft', 'wartung', 'required', 'keine', 'Zuletzt geprüft']])
    admin._lock_notice = _AdminControl()
    top_window = _WindowNode([admin])
    monkeypatch.setattr(componentspage_module.wx, 'GetTopLevelParent', lambda _window: top_window)
    monkeypatch.setattr(componentspage_module.wx, 'GetApp', lambda: None)

    page._on_maintenance_start_stop(None)

    assert db.started_sessions == [('wartung', [10])]
    assert admin._maintenance_admin_locked is True
    assert admin._kind_choice.enabled is False
    assert admin._btn_auto_rules.enabled is False
    assert admin._grid.enabled is False
    assert admin._grid.read_only[(0, 2)] is True


def test_maintenance_auto_rules_dialog_empty_grid_returns_no_rules():
    dialog = _MaintenanceAutoRulesDialog.__new__(_MaintenanceAutoRulesDialog)
    dialog._grid = _EmptyAutoRuleGrid()

    assert dialog.get_rules() == []


def test_maintenance_auto_rules_dialog_returns_source_column_for_copy_action():
    dialog = _MaintenanceAutoRulesDialog.__new__(_MaintenanceAutoRulesDialog)
    dialog._grid = _AutoRuleGrid([
        ['1', 'Esser_IQ8', 'FEUER', 'Ereigniswert übernehmen + abhaken', 'Ereignis (ereignis)'],
        ['1', '*', 'FEUER', 'Ereigniswert übernehmen + abhaken', 'Ereignis (ereignis)'],
    ])

    assert dialog.get_rules() == [
        {
            'device': 'Esser_IQ8',
            'event_pattern': 'FEUER',
            'action': 'copy_event_value',
            'source_column': 'ereignis',
            'enabled': True,
        },
        {
            'device': '*',
            'event_pattern': 'FEUER',
            'action': 'set_today',
            'source_column': '',
            'enabled': True,
        },
    ]


def test_maintenance_device_event_choices_uses_device_events():
    choices = _maintenance_device_event_choices('Esser_IQ8')

    assert 'FEUER' in choices
    assert 'Datum geändert' in choices
    assert _maintenance_device_event_choices('*') == []


def test_maintenance_device_event_choices_uses_translated_device_events_only():
    choices = _maintenance_device_event_choices('Notifier_NF3000')

    assert 'FEUER' in choices
    assert '* FEUERALARM *' not in choices


def test_maintenance_device_column_choices_uses_device_columns():
    choices = dict(_maintenance_device_column_choices('Esser_IQ8'))

    assert choices['ereignis'] == 'Ereignis (ereignis)'
    assert _maintenance_device_column_key('Esser_IQ8', 'Ereignis (ereignis)') == 'ereignis'
    assert _maintenance_device_column_choices('*') == []


def test_maintenance_page_colours_required_progress(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        ring_id = db.add_component('ring', 'Ring 1', parent_id=bmz_id)
        melder_id = db.add_component('melder', 'Melder 1', parent_id=ring_id)
        db.set_prop(melder_id, 'zuletzt_geprueft', '2026-01-10')
        session_id = db.start_maintenance_session('wartung', [bmz_id])

        page = MaintenancePage.__new__(MaintenancePage)
        page._db = db
        page._maintenance_session_id = session_id
        page._maintenance_mode = 'wartung'
        page._COL_NAME = 0
        page._COL_ADR = 1
        page._COL_GNR = 2
        page._COL_MNR = 3
        page._COL_TYP = 4
        page._COL_MTEXT = 5
        page._COL_GTEXT = 6
        root = _TreeItem()
        page._tree = _Tree(root)
        item = _TreeItem((melder_id, 'melder'))

        page._set_row_columns(item, melder_id, 'melder', 'Melder 1')
        assert item.background_colour == (248, 205, 205)

        db.set_maintenance_field_state(
            session_id, melder_id, 'zuletzt_geprueft', '2026-05-12', True,
        )
        page._set_row_columns(item, melder_id, 'melder', 'Melder 1')
        assert item.background_colour == (205, 238, 205)
    finally:
        db.close()


def test_maintenance_collapsed_parent_inherits_highest_child_priority(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        ring_id = db.add_component('ring', 'Ring 1', parent_id=bmz_id)
        melder_open_id = db.add_component('melder', 'Melder offen', parent_id=ring_id)
        melder_done_id = db.add_component('melder', 'Melder fertig', parent_id=ring_id)
        db.set_prop(melder_open_id, 'zuletzt_geprueft', '2026-01-10')
        db.set_prop(melder_done_id, 'zuletzt_geprueft', '2026-01-10')
        session_id = db.start_maintenance_session('wartung', [bmz_id])
        db.set_maintenance_field_state(
            session_id, melder_done_id, 'zuletzt_geprueft', '2026-05-12', True,
        )

        page = MaintenancePage.__new__(MaintenancePage)
        page._db = db
        page._maintenance_session_id = session_id
        page._maintenance_mode = 'wartung'
        page._COL_NAME = 0
        page._COL_ADR = 1
        page._COL_GNR = 2
        page._COL_MNR = 3
        page._COL_TYP = 4
        page._COL_MTEXT = 5
        page._COL_GTEXT = 6
        open_item = _TreeItem((melder_open_id, 'melder'))
        done_item = _TreeItem((melder_done_id, 'melder'))
        ring_item = _TreeItem((ring_id, 'ring'), [open_item, done_item])
        bmz_item = _TreeItem((bmz_id, 'bmz'), [ring_item])
        root = _TreeItem(children=[bmz_item])
        page._tree = _Tree(root)

        page._refresh_maintenance_tree_colours()

        assert open_item.background_colour == (248, 205, 205)
        assert done_item.background_colour == (205, 238, 205)
        assert ring_item.background_colour == (248, 205, 205)
        assert bmz_item.background_colour == (248, 205, 205)

        db.set_maintenance_field_state(
            session_id, melder_open_id, 'zuletzt_geprueft', '2026-05-12', True,
        )
        page._refresh_tree_row(melder_open_id, 'melder')

        assert open_item.background_colour == (205, 238, 205)
        assert ring_item.background_colour == (205, 238, 205)
        assert bmz_item.background_colour == (205, 238, 205)
    finally:
        db.close()


def test_maintenance_expanded_parent_keeps_own_status(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        ring_id = db.add_component('ring', 'Ring 1', parent_id=bmz_id)
        melder_id = db.add_component('melder', 'Melder offen', parent_id=ring_id)
        db.set_prop(melder_id, 'zuletzt_geprueft', '2026-01-10')
        session_id = db.start_maintenance_session('wartung', [bmz_id])

        page = MaintenancePage.__new__(MaintenancePage)
        page._db = db
        page._maintenance_session_id = session_id
        page._maintenance_mode = 'wartung'
        page._COL_NAME = 0
        page._COL_ADR = 1
        page._COL_GNR = 2
        page._COL_MNR = 3
        page._COL_TYP = 4
        page._COL_MTEXT = 5
        page._COL_GTEXT = 6
        melder_item = _TreeItem((melder_id, 'melder'))
        ring_item = _TreeItem((ring_id, 'ring'), [melder_item])
        bmz_item = _TreeItem((bmz_id, 'bmz'), [ring_item])
        root = _TreeItem(children=[bmz_item])
        page._tree = _Tree(root)
        bmz_item.expanded = True
        ring_item.expanded = True

        page._refresh_maintenance_tree_colours()

        assert melder_item.background_colour == (248, 205, 205)
        assert ring_item.background_colour == (232, 232, 232)
        assert bmz_item.background_colour == (232, 232, 232)
    finally:
        db.close()


def test_detect_import_device_for_mdb_case_insensitive():
    assert _detect_import_device(r'C:\Import\anlage.MDB') == 'NF3000'


def test_detect_import_device_for_unknown_suffix():
    assert _detect_import_device(r'C:\Import\anlage.xlsx') is None


class _TreeItem:
    def __init__(self, data=None, children=None):
        self.data = data
        self.children = children or []
        self.expanded = False
        self.texts = {}
        self.background_colour = None
        self.text_colour = None
        for child in self.children:
            child.parent = self
        self.parent = None

    def IsOk(self):
        return True


class _EmptyAutoRuleGrid:
    def GetNumberRows(self):
        return 0


class _AutoRuleGrid:
    def __init__(self, rows):
        self.rows = rows

    def GetNumberRows(self):
        return len(self.rows)

    def GetCellValue(self, row, col):
        return self.rows[row][col]


class _AdminControl:
    def __init__(self):
        self.enabled = True
        self.visible = False
        self.label = ''

    def Enable(self, enabled):
        self.enabled = bool(enabled)

    def SetLabel(self, label):
        self.label = label

    def Show(self, visible):
        self.visible = bool(visible)


class _AdminChoice(_AdminControl):
    def __init__(self, selection):
        super().__init__()
        self.selection = selection

    def GetSelection(self):
        return self.selection


class _AdminGrid(_AdminControl):
    def __init__(self, rows):
        super().__init__()
        self.rows = rows
        self.read_only = {}
        self.cursor = None
        self.visible_cell = None
        self.focused = False
        self.edit_control_shown = False
        self.edit_control_enabled = False

    def GetNumberRows(self):
        return len(self.rows)

    def GetCellValue(self, row, col):
        return self.rows[row][col]

    def SetCellValue(self, row, col, value):
        self.rows[row][col] = value

    def SetReadOnly(self, row, col, read_only=True):
        self.read_only[(row, col)] = bool(read_only)

    def IsReadOnly(self, row, col):
        return self.read_only.get((row, col), False)

    def SetGridCursor(self, row, col):
        self.cursor = (row, col)

    def GetGridCursorRow(self):
        return self.cursor[0] if self.cursor is not None else -1

    def GetGridCursorCol(self):
        return self.cursor[1] if self.cursor is not None else -1

    def MakeCellVisible(self, row, col):
        self.visible_cell = (row, col)

    def SetFocus(self):
        self.focused = True

    def ShowCellEditControl(self):
        self.edit_control_shown = True

    def EnableCellEditControl(self, enable=True):
        self.edit_control_enabled = bool(enable)
        if enable:
            self.ShowCellEditControl()


class _GridChangedEvent:
    def __init__(self, row):
        self.row = row

    def GetRow(self):
        return self.row


class _GridSelectEvent:
    def __init__(self, row, col):
        self.row = row
        self.col = col
        self.skipped = False

    def GetRow(self):
        return self.row

    def GetCol(self):
        return self.col

    def Skip(self):
        self.skipped = True


class _MaintenanceAdminLockDB:
    def __init__(self, session, lock_on_set=False):
        self.session = session
        self.lock_on_set = lock_on_set
        self.set_rule_calls = []
        self.rollback_calls = 0

    def find_maintenance_session(self, statuses=('running', 'paused')):
        return self.session if self.session and self.session[2] in statuses else None

    def set_maintenance_rule(self, *args):
        self.set_rule_calls.append(args)
        if self.lock_on_set:
            raise sqlite3.OperationalError('database is locked')

    def rollback(self):
        self.rollback_calls += 1


class _MaintenanceStartDB:
    def __init__(self):
        self.started_sessions = []
        self.session = None

    def start_maintenance_session(self, mode, bmz_ids):
        bmz_ids = list(bmz_ids)
        self.started_sessions.append((mode, bmz_ids))
        self.session = (23, mode, 'running', bmz_ids)
        return 23

    def find_maintenance_session(self, statuses=('running', 'paused')):
        return self.session if self.session and self.session[2] in statuses else None


class _MaintenancePageForStart(MaintenancePage):
    _parent = None

    def GetParent(self):
        return self._parent


class _MaintenanceAdminRefreshSpy:
    def __init__(self):
        self.refresh_count = 0

    def _refresh_admin_lock_state(self):
        self.refresh_count += 1
        return True


class _Notebook:
    def __init__(self, pages):
        self.pages = pages

    def GetPageCount(self):
        return len(self.pages)

    def GetPage(self, index):
        return self.pages[index]


class _WindowNode:
    def __init__(self, children=None, parent=None):
        self.children = list(children or [])
        self.parent = parent
        for child in self.children:
            if hasattr(child, 'parent'):
                child.parent = self

    def GetParent(self):
        return self.parent

    def GetChildren(self):
        return self.children


class _Tree:
    def __init__(self, root):
        self.root = root
        self.root.parent = None
        self.ensured = []
        self.selected = []
        self.focus_count = 0

    def GetRootItem(self):
        return self.root

    def DeleteAllItems(self):
        self.root.children.clear()

    def AppendItem(self, parent, _name):
        item = _TreeItem()
        item.parent = parent
        parent.children.append(item)
        return item

    def SetItemData(self, item, data):
        item.data = data

    def GetFirstChild(self, item):
        return item.children[0] if item.children else None

    def GetNextSibling(self, item):
        parent = item.parent or self._find_parent(self.root, item)
        if parent is None:
            return None
        idx = parent.children.index(item) + 1
        if idx >= len(parent.children):
            return None
        return parent.children[idx]

    def GetItemData(self, item):
        return item.data

    def SetItemText(self, item, column, text):
        item.texts[column] = text

    def SetItemBackgroundColour(self, item, colour):
        item.background_colour = colour.Get()[:3]

    def SetItemTextColour(self, item, colour):
        item.text_colour = colour.Get()[:3]

    def Expand(self, item):
        item.expanded = True

    def Collapse(self, item):
        item.expanded = False

    def IsExpanded(self, item):
        return item.expanded

    def EnsureVisible(self, item):
        self.ensured.append(item)

    def Select(self, item):
        self.selected.append(item)

    def SetFocus(self):
        self.focus_count += 1

    def _find_parent(self, parent, item):
        if item in parent.children:
            return parent
        for child in parent.children:
            found = self._find_parent(child, item)
            if found is not None:
                return found
        return None


class _ComponentsDB:
    def __init__(self, props_by_id, roots=None, children_by_id=None,
                 prop_values=None, bmz_by_id=None):
        self.props_by_id = props_by_id
        self.roots = roots or []
        self.children_by_id = children_by_id or {}
        self.prop_values = prop_values or {}
        self.bmz_by_id = bmz_by_id or {}
        self.renames = []

    def get_props(self, component_id):
        props = self.props_by_id.get(component_id, {})
        return [
            (key, 'text', value, None, idx)
            for idx, (key, value) in enumerate(props.items())
        ]

    def get_zone_text_for_component(self, _component_id):
        return ''

    def get_linked_eingang_id(self, _component_id):
        return None

    def get_roots(self):
        return list(self.roots)

    def get_component(self, component_id):
        for cid, kind, name, pos in self.roots:
            if cid == component_id:
                return (cid, None, kind, name, pos)
        for parent_id, children in self.children_by_id.items():
            for cid, kind, name, pos in children:
                if cid == component_id:
                    return (cid, parent_id, kind, name, pos)
        return None

    def rename_component(self, component_id, name):
        self.renames.append((component_id, name))
        self.roots = [
            (cid, kind, name if cid == component_id else root_name, pos)
            for cid, kind, root_name, pos in self.roots
        ]

    def get_children(self, component_id):
        return list(self.children_by_id.get(component_id, []))

    def list_prop_values(self, key):
        return list(self.prop_values.get(key, []))

    def get_bmz_for_component(self, component_id):
        return self.bmz_by_id.get(component_id)


class _MaintenanceRuleDB:
    def __init__(self, rules):
        self.rules = rules

    def get_maintenance_rule(self, kind, key, mode):
        return self.rules.get((kind, key, mode))


def _components_page(props_by_id):
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB(props_by_id)
    page._current_id = None
    page._current_kind = None
    page._COL_NAME = 0
    page._COL_ADR = 1
    page._COL_GNR = 2
    page._COL_MNR = 3
    page._COL_TYP = 4
    page._COL_MTEXT = 5
    page._COL_GTEXT = 6
    page._sort_column = None
    page._sort_ascending = True
    return page


def test_load_tree_does_not_colour_protected_root_groups():
    page = _components_page({})
    root = _TreeItem()
    page._tree = _Tree(root)
    page._db = _ComponentsDB(
        {},
        roots=[
            (1, 'group', 'Netzteile', 0),
            (2, 'group', "BMZ's", 1),
            (3, 'group', 'Sonstiges', 2),
            (4, 'group', 'Melder', 3),
        ],
    )

    page._load_tree()

    netzteile, bmz, sonstiges, melder = root.children
    for item in (netzteile, bmz, sonstiges, melder):
        assert item.background_colour is None
        assert item.text_colour is None


def test_unknown_component_type_includes_assigned_bmz_context():
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB(
        {
            1: {'hersteller': 'Notifier', 'modell': 'NF3000'},
            100: {'typ': 'NEUER_TYP'},
        },
        bmz_by_id={100: 1},
    )

    unknown = page._unknown_component_props(100, 'melder')

    assert unknown == {
        'typ': 'NEUER_TYP',
        'zugeordnet_hersteller': 'Notifier',
        'zugeordnet_modell': 'NF3000',
        'komponentenart': 'Melder',
    }


def test_unknown_fire_periphery_manufacturer_includes_component_context():
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB({100: {'hersteller': 'Neuer Hersteller'}})

    unknown = page._unknown_component_props(100, 'schluesseldepot')

    assert unknown == {
        'hersteller': 'Neuer Hersteller',
        'komponentenart': 'Schlüsseldepot',
        'komponentenbereich': 'Sonstiges',
    }


def test_esser_bmz_statistics_count_melder_and_modules_as_teilnehmer():
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB(
        {
            1: {'hersteller': 'Esser', 'modell': 'IQ8Control'},
            100: {'typ': 'IQ8Quad O'},
            101: {'typ': 'M710'},
            102: {'typ': 'IQ8Quad O'},
            103: {'typ': 'M720'},
        },
        children_by_id={
            1: [(10, 'ring', 'Ring 1', 0), (11, 'ring', 'Ring 2', 1)],
            10: [
                (100, 'melder', 'Melder 1', 0),
                (101, 'modul', 'Modul 1', 1),
            ],
            11: [
                (102, 'melder', 'Melder 2', 0),
                (103, 'modul', 'Modul 2', 1),
            ],
        },
    )

    columns, rows = page._build_bmz_statistics_data(1)

    assert columns == ['Kategorie', 'Typ', 'Gesamt', 'Ring 1', 'Ring 2']
    assert rows == [
        ('Teilnehmer', 'gesamt', 4, [2, 2]),
        ('Teilnehmer', 'IQ8Quad O', 2, [1, 1]),
        ('Teilnehmer', 'M710', 1, [1, 0]),
        ('Teilnehmer', 'M720', 1, [0, 1]),
    ]


def test_non_esser_bmz_statistics_keep_melder_and_modules_separate():
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB(
        {
            1: {'hersteller': 'Notifier', 'modell': 'NF3000'},
            100: {'typ': 'OPT'},
            101: {'typ': 'AUX'},
        },
        children_by_id={
            1: [(10, 'ring', 'Ring 1', 0)],
            10: [
                (100, 'melder', 'Melder 1', 0),
                (101, 'modul', 'Modul 1', 1),
            ],
        },
    )

    _columns, rows = page._build_bmz_statistics_data(1)

    assert rows == [
        ('Melder', 'gesamt', 1, [1]),
        ('Melder', 'OPT', 1, [1]),
        ('Module', 'gesamt', 1, [1]),
        ('Module', 'AUX', 1, [1]),
    ]


def test_esser_ring_statistics_count_melder_and_modules_as_teilnehmer():
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB(
        {
            1: {'hersteller': 'Esser', 'modell': 'IQ8Control'},
            100: {'typ': 'IQ8Quad O'},
            101: {'typ': 'M710'},
            102: {'typ': 'IQ8Quad O'},
        },
        children_by_id={
            10: [
                (100, 'melder', 'Melder 1', 0),
                (101, 'modul', 'Modul 1', 1),
                (102, 'melder', 'Melder 2', 2),
            ],
        },
        bmz_by_id={10: 1},
    )

    rows = page._build_subcomponent_statistics_data(
        10,
        page._ring_statistics_specs(10),
    )

    assert rows == [
        ('Teilnehmer', 'gesamt', 3),
        ('Teilnehmer', 'IQ8Quad O', 2),
        ('Teilnehmer', 'M710', 1),
    ]


def test_non_esser_ring_statistics_keep_melder_and_modules_separate():
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB(
        {
            1: {'hersteller': 'Notifier', 'modell': 'NF3000'},
            100: {'typ': 'OPT'},
            101: {'typ': 'AUX'},
        },
        children_by_id={
            10: [
                (100, 'melder', 'Melder 1', 0),
                (101, 'modul', 'Modul 1', 1),
            ],
        },
        bmz_by_id={10: 1},
    )

    rows = page._build_subcomponent_statistics_data(
        10,
        page._ring_statistics_specs(10),
    )

    assert rows == [
        ('Melder', 'gesamt', 1),
        ('Melder', 'OPT', 1),
        ('Module', 'gesamt', 1),
        ('Module', 'AUX', 1),
    ]


def test_root_add_selection_lists_real_components_not_group():
    page = _components_page({})

    assert page._allowed_kinds_for_selection() == [
        'bmz',
        'netzteil',
        'hauptmelder',
        'fibs',
        'schluesseldepot',
        'freischaltelement',
        'wachdienst',
    ]
    assert 'group' not in page._allowed_kinds_for_selection()


def test_root_add_uses_matching_main_group(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        g_nt = db.add_component('group', 'Netzteile', position=0)
        g_bmz = db.add_component('group', "BMZ's", position=1)
        g_fw = db.add_component('group', 'Sonstiges', position=2)
        page = ComponentsPage.__new__(ComponentsPage)
        page._db = db
        page._current_id = None
        page._current_kind = None

        assert page._parent_id_for_add('bmz') == g_bmz
        assert page._parent_id_for_add('netzteil') == g_nt
        assert page._parent_id_for_add('hauptmelder') == g_fw
        assert page._parent_id_for_add('fibs') == g_fw
        assert page._parent_id_for_add('schluesseldepot') == g_fw
        assert page._parent_id_for_add('freischaltelement') == g_fw
        assert page._parent_id_for_add('wachdienst') == g_fw
    finally:
        db.close()


def test_root_add_normalizes_old_bmzs_main_group_name():
    page = _components_page({})
    page._db = _ComponentsDB(
        {},
        roots=[(1, 'group', 'BMZs', 0)],
    )

    assert page._parent_id_for_add('bmz') == 1
    assert page._db.renames == [(1, "BMZ's")]
    assert page._db.roots == [(1, 'group', "BMZ's", 0)]


def test_root_add_normalizes_old_fire_periphery_group_name():
    page = _components_page({})
    page._db = _ComponentsDB(
        {},
        roots=[(1, 'group', 'Feuerwehr-Peripherie', 0)],
    )

    assert page._parent_id_for_add('wachdienst') == 1
    assert page._db.renames == [(1, 'Sonstiges')]
    assert page._db.roots == [(1, 'group', 'Sonstiges', 0)]


def test_old_fire_periphery_selection_allows_adding_wachdienst():
    page = _components_page({})
    page._db = _ComponentsDB(
        {},
        roots=[(1, 'group', 'Feuerwehr-Peripherie', 0)],
        children_by_id={
            1: [
                (10, 'hauptmelder', 'Hauptmelder 1', 0),
                (11, 'fibs', 'FIBS 1', 1),
            ],
        },
    )
    page._current_id = 1
    page._current_kind = 'group'

    assert page._allowed_kinds_for_selection() == [
        'hauptmelder',
        'fibs',
        'schluesseldepot',
        'freischaltelement',
        'wachdienst',
    ]
    assert page._parent_id_for_add('wachdienst') == 1
    assert page._db.renames == [(1, 'Sonstiges')]


def test_protected_main_groups_are_not_deleted(tmp_path, monkeypatch):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        protected_ids = [
            db.add_component('group', 'Netzteile', position=0),
            db.add_component('group', "BMZ's", position=1),
            db.add_component('group', 'Sonstiges', position=2),
        ]
        nested_group = db.add_component(
            'group', 'Netzteile', parent_id=protected_ids[1], position=0,
        )
        page = ComponentsPage.__new__(ComponentsPage)
        page._db = db
        page._current_kind = 'group'
        calls = []

        def message_box(message, title, *_args):
            calls.append((message, title))
            return 0

        monkeypatch.setattr(
            'atl.gui.componentspage.wx.MessageBox', message_box,
        )

        for component_id in protected_ids:
            page._current_id = component_id
            assert page._is_protected_root_group(db.get_component(component_id))
            page._on_delete(None)
            assert db.get_component(component_id) is not None

        assert not page._is_protected_root_group(db.get_component(nested_group))
        assert len(calls) == 3
        assert all(title == 'Löschen' for _message, title in calls)
    finally:
        db.close()


def test_combobox_choices_for_text_fields_include_known_values():
    page = _components_page({})
    page._db = _ComponentsDB(
        {},
        prop_values={
            'typ': ['Optisch', 'M701', ''],
            'hersteller': ['Esser', 'Notifier'],
            'akku_hersteller': ['Yuasa'],
            'akku_typ': ['NP7-12'],
        },
    )

    typ_choices = page._text_combobox_choices('typ', 'Custom-Typ', None)
    hersteller_choices = page._text_combobox_choices(
        'hersteller', 'Bosch', None,
    )

    assert 'Custom-Typ' in typ_choices
    assert 'M701' in typ_choices
    assert 'Optisch' in typ_choices
    assert typ_choices.count('M701') == 1
    assert hersteller_choices == [
        'Bosch', 'Esser', 'FG', 'Morley IAS', 'Notifier', 'Telenot',
    ]
    assert page._text_combobox_choices('akku_hersteller', 'Fiamm', None) == [
        'Fiamm', 'Panasonic', 'Yuasa',
    ]
    assert 'NP7-12' in page._text_combobox_choices('akku_typ', None, None)


def test_dependent_preset_values_are_filtered_by_context():
    assert component_preset_values('modell', 'bmz', hersteller='Notifier') == [
        'NF30', 'NF300', 'NF3000', 'NF50', 'NF500', 'NF5000',
    ]
    assert component_preset_values('modell', 'bmz', hersteller='Esser') == [
        'BMC-8000-C', 'BMC-8000-M', 'FlexES Control', 'IQ8Control',
    ]
    assert component_preset_values(
        'typ', 'modul', hersteller='Notifier', bmz_modell='NF3000',
    ) == ['AKUSTIK', 'AUX', 'BOOSTER', 'DKM', 'Steuer', 'ZMX', 'ÜBW']
    assert component_preset_values(
        'typ', 'melder', hersteller='Notifier', bmz_modell='NF3000',
    ) == ['ION', 'MULTI', 'OPT', 'SMT2', 'SMT3', 'SMT4', 'THERMO', 'VIEW']


def test_dependent_combobox_choices_do_not_include_global_db_values():
    page = _components_page({
        1: {'hersteller': 'Notifier', 'modell': 'NF30'},
        2: {'typ': 'Optisch'},
        3: {'akku_hersteller': 'Yuasa', 'akku_typ': 'NP7-12'},
    })
    page._db = _ComponentsDB(
        page._db.props_by_id,
        prop_values={
            'modell': ['IQ8Control', 'FlexES Control'],
            'typ': ['IQ8Quad O', 'M701'],
            'akku_typ': ['LC-R127R2PG'],
        },
        bmz_by_id={2: 1},
    )

    page._current_id = 1
    page._current_kind = 'bmz'
    bmz_models = page._text_combobox_choices('modell', 'NF30', None)

    assert 'NF30' in bmz_models
    assert 'NF3000' in bmz_models
    assert 'IQ8Control' not in bmz_models
    assert 'FlexES Control' not in bmz_models

    page._current_id = 2
    page._current_kind = 'melder'
    melder_types = page._text_combobox_choices('typ', 'Optisch', None)

    assert melder_types == ['Multi', 'Optisch', 'Thermo']

    page._current_id = 3
    page._current_kind = 'netzteil'
    akku_types = page._text_combobox_choices('akku_typ', 'NP7-12', None)

    assert 'NP7-12' in akku_types
    assert 'LC-R127R2PG' not in akku_types


def test_dependent_combobox_choices_refresh_after_context_change(monkeypatch):
    page = _components_page({1: {'hersteller': 'Notifier', 'modell': 'NF30'}})
    page._current_id = 1
    page._current_kind = 'bmz'

    class FakeComboBox:
        def __init__(self, value):
            self.value = value
            self.items = []

        def GetValue(self):
            return self.value

        def SetItems(self, items):
            self.items = list(items)

        def SetValue(self, value):
            self.value = value

    modell_ctrl = FakeComboBox('NF30')
    page._editors = {'modell': (modell_ctrl, 'text')}
    monkeypatch.setattr('atl.gui.componentspage.wx.ComboBox', FakeComboBox)

    page._db.props_by_id[1]['hersteller'] = 'Esser'
    page._refresh_dependent_text_comboboxes('hersteller')

    assert 'IQ8Control' in modell_ctrl.items
    assert 'NF3000' not in modell_ctrl.items


def test_list_prop_values_returns_non_empty_sorted_unique_values(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        fibs_id = db.add_component('fibs', 'FIBS')
        depot_id = db.add_component('schluesseldepot', 'Depot')
        db.set_prop(bmz_id, 'hersteller', 'Notifier')
        db.set_prop(fibs_id, 'hersteller', 'Esser')
        db.set_prop(depot_id, 'hersteller', 'Notifier')
        db.set_prop(depot_id, 'modell', '')

        assert db.list_prop_values('hersteller') == ['Esser', 'Notifier']
        assert db.list_prop_values('modell') == []
    finally:
        db.close()


def test_netzteil_schema_uses_modell_instead_of_typ():
    netzteil_keys = [key for key, _label, _dtype, _choices in FIELD_SCHEMA['netzteil']]

    assert 'modell' in netzteil_keys
    assert 'typ' not in netzteil_keys
    assert _label_for('netzteil', 'modell') == 'Modell'


def test_netzteil_schema_places_battery_fields_before_ruhestrom():
    netzteil_keys = [key for key, _label, _dtype, _choices in FIELD_SCHEMA['netzteil']]

    assert netzteil_keys[netzteil_keys.index('einbaudatum') + 1:netzteil_keys.index('ruhestrom')] == [
        'sicherung',
        'eingang_id',
        'anzahl_akkus',
        'akku_hersteller',
        'akku_typ',
        'akku_datum',
    ]
    assert _label_for('netzteil', 'sicherung') == 'Sicherung'
    assert _label_for('netzteil', 'eingang_id') == 'verknüpft mit Modul-Eingang'
    assert _label_for('netzteil', 'akku_hersteller') == 'Akku-Hersteller'
    assert _label_for('netzteil', 'akku_typ') == 'Akku-Typ'
    assert _label_for('netzteil', 'akku_datum') == 'Akku-Datum'


def test_bmz_schema_places_sicherung_after_einbaudatum():
    bmz_keys = [key for key, _label, _dtype, _choices in FIELD_SCHEMA['bmz']]

    assert bmz_keys[bmz_keys.index('einbaudatum') + 1] == 'sicherung'
    assert _label_for('bmz', 'sicherung') == 'Sicherung'


def test_fire_periphery_schema_has_no_vorhanden_field():
    for kind in ('hauptmelder', 'fibs', 'schluesseldepot', 'freischaltelement', 'wachdienst'):
        keys = [key for key, _label, _dtype, _choices in FIELD_SCHEMA[kind]]

        assert 'vorhanden' not in keys


def test_wachdienst_schema_contains_required_fields():
    fields = [
        (key, label, dtype)
        for key, label, dtype, _choices in FIELD_SCHEMA['wachdienst']
    ]

    assert fields == [
        ('name', 'Name', 'combobox'),
        ('telefonnummer', 'Telefonnummer', 'combobox'),
        ('ident_nr', 'Ident-Nr', 'text'),
        ('kennwort', 'Kennwort', 'text'),
        ('linienbelegung', 'Linienbelegung', 'linienbelegung'),
        ('bemerkungen', 'Bemerkungen', 'multiline'),
    ]
    assert _label_for('wachdienst', 'linienbelegung') == 'Linienbelegung'


def test_linienbelegung_serialization_roundtrip():
    value = _format_linienbelegung([
        ('1', 'Haupteingang'),
        ('', ''),
        ('2', 'Nebeneingang'),
    ])

    assert _parse_linienbelegung(value) == [
        ('1', 'Haupteingang'),
        ('2', 'Nebeneingang'),
    ]
    assert _parse_linienbelegung('3;Garage\n4\tTor') == [
        ('3', 'Garage'),
        ('4', 'Tor'),
    ]


def test_sample_database_uses_current_schema_and_links_examples(tmp_path):
    path = init_sample_database(str(tmp_path / 'components.db'), force=True)
    db = ComponentsDB(path)
    try:
        def component_id(kind, name):
            row = db._conn.execute(
                "SELECT id FROM components WHERE kind = ? AND name = ?",
                (kind, name),
            ).fetchone()
            assert row is not None
            return int(row[0])

        roots = [name for _id, kind, name, _pos in db.get_roots() if kind == 'group']
        assert roots == ['Netzteile', "BMZ's", 'Sonstiges']

        obsolete_props = db._conn.execute(
            "SELECT c.kind, p.key FROM component_props p "
            "JOIN components c ON c.id = p.component_id "
            "WHERE (c.kind = 'netzteil' AND p.key = 'typ') "
            "OR (c.kind IN ("
            "'hauptmelder','fibs','schluesseldepot','freischaltelement') "
            "AND p.key = 'vorhanden')"
        ).fetchall()
        assert obsolete_props == []

        nt_id = component_id('netzteil', 'Netzteil 1')
        nt_props = {
            key: value for key, _dtype, value, _choices, _pos in db.get_props(nt_id)
        }
        assert nt_props['modell'] == 'FG24204'
        assert nt_props['akku_hersteller'] == 'Yuasa'
        assert nt_props['akku_typ'] == 'NP12-12'

        eingang_id = db.get_linked_eingang_id(nt_id)
        assert eingang_id is not None
        assert db.get_linked_netzteil_id_for_eingang(eingang_id) == nt_id
        assert db.get_component(eingang_id)[2] == 'eingang'

        bmz1_id = component_id('bmz', 'BMZ 1')
        assert db.get_linked_netzteil_id(bmz1_id) == component_id(
            'netzteil', 'Netzteil BMZ 1',
        )
        assert db.get_zone_text(bmz1_id, 'melder', 1) == 'Foyer / Flur EG'

        wachdienst_id = component_id('wachdienst', 'Wachdienst')
        wachdienst_props = {
            key: value
            for key, _dtype, value, _choices, _pos in db.get_props(wachdienst_id)
        }
        assert wachdienst_props['name'] == 'Sicherheitsdienst Musterstadt'
        assert _parse_linienbelegung(wachdienst_props['linienbelegung']) == [
            ('1', 'Haupteingang'),
            ('2', 'Nebeneingang'),
        ]
    finally:
        db.close()


def test_existing_bmz_props_are_reordered_to_schema_after_migration(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        db._conn.execute(
            "DELETE FROM component_props "
            "WHERE component_id = ? AND key = 'sicherung'",
            (bmz_id,),
        )
        db.commit()
    finally:
        db.close()

    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        props = [key for key, _dtype, _value, _choices, _pos in db.get_props(bmz_id)]

        assert props[props.index('einbaudatum') + 1] == 'sicherung'
        assert props[props.index('sicherung') + 1] == 'vernetzt'
    finally:
        db.close()


def test_old_netzteil_typ_is_migrated_to_modell(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        nt_id = db.add_component('netzteil', 'Netzteil')
        db._conn.execute(
            "UPDATE component_props SET key = 'typ', value = 'PSU-1' "
            "WHERE component_id = ? AND key = 'modell'",
            (nt_id,),
        )
        db.commit()
    finally:
        db.close()

    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        props = {key: value for key, _dtype, value, _choices, _pos in db.get_props(nt_id)}

        assert props['modell'] == 'PSU-1'
        assert 'typ' not in props
    finally:
        db.close()


def test_linked_netzteil_model_fields_are_synced_from_bmz(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        nt_id = db.add_component('netzteil', 'Netzteil')
        db.set_prop(bmz_id, 'netzteil_id', str(nt_id))
        db.set_prop(bmz_id, 'hersteller', 'Notifier')
        db.set_prop(bmz_id, 'modell', 'NF3000')
        db.set_prop(bmz_id, 'einbaudatum', '2026-05-10')
        db.set_prop(bmz_id, 'sicherung', 'F1')
        db.set_prop(nt_id, 'hersteller', 'Alt')
        db.set_prop(nt_id, 'modell', 'Altmodell')
        db.set_prop(nt_id, 'einbaudatum', '2020-01-01')
        db.set_prop(nt_id, 'sicherung', 'Alt-F')

        db.set_prop(bmz_id, 'sicherung', 'F2')
        props = {key: value for key, _dtype, value, _choices, _pos in db.get_props(nt_id)}

        assert props['hersteller'] == 'Notifier'
        assert props['modell'] == 'NF3000'
        assert props['einbaudatum'] == '2026-05-10'
        assert props['sicherung'] == 'F2'
    finally:
        db.close()


def test_linked_netzteil_bmz_fields_are_disabled_in_form_model(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        nt_id = db.add_component('netzteil', 'Netzteil')
        db.set_prop(bmz_id, 'netzteil_id', str(nt_id))
        page = ComponentsPage.__new__(ComponentsPage)
        page._db = db

        assert page._linked_netzteil_disabled_fields('netzteil', nt_id) == {
            'hersteller',
            'modell',
            'einbaudatum',
            'sicherung',
        }
    finally:
        db.close()


def test_goto_component_updates_form_after_programmatic_selection():
    target = _TreeItem((2, 'netzteil'))
    root = _TreeItem(children=[
        _TreeItem((1, 'bmz')),
        _TreeItem((3, 'modul'), children=[target]),
    ])
    tree = _Tree(root)
    page = ComponentsPage.__new__(ComponentsPage)
    page._tree = tree

    shown = []

    def show_form(component_id, kind):
        shown.append((component_id, kind))

    page._show_form = show_form

    page._goto_component(2)

    assert tree.ensured == [target]
    assert tree.selected == [target]
    assert tree.focus_count == 1
    assert shown == [(2, 'netzteil')]


def test_refresh_tree_updates_form_after_programmatic_selection():
    page = _components_page({})
    root = _TreeItem()
    page._tree = _Tree(root)
    page._db = _ComponentsDB(
        {},
        roots=[(1, 'group', 'Melder', 0)],
        children_by_id={1: [(2, 'melder', 'Melder 1', 0)]},
    )

    shown = []

    def show_form(component_id, kind):
        shown.append((component_id, kind))

    page._show_form = show_form

    page._refresh_tree(select_id=2)

    target = root.children[0].children[0]
    assert page._tree.selected == [target]
    assert page._tree.ensured == [target]
    assert shown == [(2, 'melder')]


def test_row_values_show_hardware_address_only_for_melder_and_modul():
    page = _components_page({
        1: {
            'hardwareadresse': '10',
            'gruppennummer': '00003',
            'meldernummer': '4',
            'typ': 'Optisch',
            'meldertext': 'Büro',
        },
        2: {
            'hardwareadresse': '11',
            'gruppennummer': '00003',
            'meldernummer': '5',
            'typ': 'Eingang',
            'meldertext': 'Netzteil',
        },
    })

    assert page._row_values(1, 'melder') == (
        '10', '3', '04', 'Optisch', 'Büro', '',
    )
    assert page._row_values(2, 'eingang') == (
        '', '3', '05', 'Eingang', 'Netzteil', '',
    )


def test_sort_children_by_address_then_group_and_melder_number():
    page = _components_page({
        1: {'hardwareadresse': '10', 'gruppennummer': '2', 'meldernummer': '3'},
        2: {'hardwareadresse': '2', 'gruppennummer': '1', 'meldernummer': '10'},
        3: {'hardwareadresse': '2', 'gruppennummer': '1', 'meldernummer': '2'},
        4: {'hardwareadresse': '1', 'gruppennummer': '1', 'meldernummer': '1'},
    })
    page._sort_column = page._COL_ADR
    children = [
        (1, 'melder', '', 0),
        (2, 'melder', '', 1),
        (3, 'modul', '', 2),
        (4, 'melder', '', 3),
    ]

    page._sort_children(children, 'ring')

    assert [child[0] for child in children] == [4, 3, 2, 1]


def test_sort_children_by_group_and_melder_number():
    page = _components_page({
        1: {'hardwareadresse': '10', 'gruppennummer': '23', 'meldernummer': '1'},
        2: {'hardwareadresse': '2', 'gruppennummer': '16', 'meldernummer': '3'},
        3: {'hardwareadresse': '3', 'gruppennummer': '16', 'meldernummer': '1'},
        4: {'hardwareadresse': '4', 'gruppennummer': '23', 'meldernummer': '2'},
        5: {'hardwareadresse': '5', 'gruppennummer': '16', 'meldernummer': '2'},
        6: {'hardwareadresse': '6', 'gruppennummer': '2', 'meldernummer': '10'},
        7: {'hardwareadresse': '7', 'gruppennummer': '2', 'meldernummer': '2'},
        8: {'hardwareadresse': '8', 'gruppennummer': '10', 'meldernummer': '1'},
    })
    page._sort_column = page._COL_GNR
    children = [
        (1, 'melder', '', 0),
        (2, 'melder', '', 1),
        (3, 'modul', '', 2),
        (4, 'melder', '', 3),
        (5, 'melder', '', 4),
        (6, 'melder', '', 5),
        (7, 'melder', '', 6),
        (8, 'melder', '', 7),
    ]

    page._sort_children(children, 'ring')

    assert [child[0] for child in children] == [7, 6, 8, 3, 5, 2, 1, 4]


def test_sort_children_by_type_then_group_and_melder_number():
    page = _components_page({
        1: {
            'typ': 'Optisch',
            'hardwareadresse': '10',
            'gruppennummer': '2',
            'meldernummer': '3',
            'meldertext': 'Büro',
        },
        2: {
            'typ': 'MCP',
            'hardwareadresse': '2',
            'gruppennummer': '1',
            'meldernummer': '2',
            'meldertext': 'Eingang B',
        },
        3: {
            'typ': 'MCP',
            'hardwareadresse': '3',
            'gruppennummer': '1',
            'meldernummer': '1',
            'meldertext': 'Eingang A',
        },
        4: {
            'typ': 'M701',
            'hardwareadresse': '4',
            'gruppennummer': '3',
            'meldernummer': '1',
            'meldertext': 'Modul',
        },
    })
    page._sort_column = page._COL_TYP
    children = [
        (1, 'melder', '', 0),
        (2, 'melder', '', 1),
        (3, 'melder', '', 2),
        (4, 'modul', '', 3),
    ]

    page._sort_children(children, 'ring')

    assert [child[0] for child in children] == [4, 3, 2, 1]


def test_sort_children_matches_nf3000_address_order_from_view():
    page = _components_page({
        1: {'hardwareadresse': '1', 'gruppennummer': '8', 'meldernummer': '2'},
        2: {'hardwareadresse': '10', 'gruppennummer': '8', 'meldernummer': '14'},
        3: {'hardwareadresse': '11', 'gruppennummer': '8', 'meldernummer': '16'},
        4: {'hardwareadresse': '12', 'gruppennummer': '8', 'meldernummer': '13'},
        5: {'hardwareadresse': '2', 'gruppennummer': '8', 'meldernummer': '1'},
        6: {'hardwareadresse': '20', 'gruppennummer': '7', 'meldernummer': '5'},
        7: {'hardwareadresse': '3', 'gruppennummer': '8', 'meldernummer': '4'},
    })
    page._sort_column = page._COL_ADR
    children = [(cid, 'melder', '', idx) for idx, cid in enumerate(
        [1, 2, 3, 4, 5, 6, 7],
    )]

    page._sort_children(children, 'ring')

    assert [child[0] for child in children] == [1, 5, 7, 2, 3, 4, 6]


def test_sort_children_matches_nf3000_group_and_melder_order_from_view():
    page = _components_page({
        1: {'hardwareadresse': '30', 'gruppennummer': '6', 'meldernummer': '12'},
        2: {'hardwareadresse': '23', 'gruppennummer': '7', 'meldernummer': '8'},
        3: {'hardwareadresse': '35', 'gruppennummer': '7', 'meldernummer': '5'},
        4: {'hardwareadresse': '28', 'gruppennummer': '7', 'meldernummer': '13'},
        5: {'hardwareadresse': '17', 'gruppennummer': '7', 'meldernummer': '2'},
        6: {'hardwareadresse': '16', 'gruppennummer': '7', 'meldernummer': '1'},
        7: {'hardwareadresse': '11', 'gruppennummer': '8', 'meldernummer': '16'},
    })
    page._sort_column = page._COL_GNR
    children = [(cid, 'melder', '', idx) for idx, cid in enumerate(
        [1, 2, 3, 4, 5, 6, 7],
    )]

    page._sort_children(children, 'ring')

    assert [child[0] for child in children] == [1, 6, 5, 3, 2, 4, 7]


def test_header_click_uses_manual_sorting_without_native_text_sort(monkeypatch):
    page = _components_page({})
    page._current_id = 42

    class Column:
        def __init__(self):
            self.title = ''

        def SetTitle(self, title):
            self.title = title

    class DataView:
        def __init__(self):
            self.columns = {
                page._COL_ADR: Column(),
                page._COL_GNR: Column(),
                page._COL_TYP: Column(),
            }

        def GetColumn(self, column):
            return self.columns[column]

    class Tree:
        def __init__(self):
            self.data_view = DataView()

        def SetSortColumn(self, column, ascending):
            raise AssertionError('native sort column must not be used')

        def GetDataView(self):
            return self.data_view

    page._tree = Tree()

    calls = []
    monkeypatch.setattr(
        'atl.gui.componentspage.wx.CallAfter',
        lambda func, *args: calls.append((func.__name__, args)),
    )

    class Event:
        def GetColumn(self):
            return page._COL_TYP

        def Skip(self):
            raise AssertionError('native text sorting must not run')

    page._on_tree_column_header_click(Event())

    assert page._sort_column == page._COL_TYP
    assert page._sort_ascending is True
    assert page._tree.data_view.columns[page._COL_ADR].title == 'Adr'
    assert page._tree.data_view.columns[page._COL_GNR].title == 'MG'
    assert page._tree.data_view.columns[page._COL_TYP].title == 'Typ ▲'
    assert calls == [('_refresh_tree', (42, True))]


def test_header_click_toggles_sort_indicator(monkeypatch):
    page = _components_page({})
    page._current_id = 42
    page._sort_column = page._COL_GNR
    page._sort_ascending = True

    class Column:
        def __init__(self):
            self.title = ''

        def SetTitle(self, title):
            self.title = title

    class DataView:
        def __init__(self):
            self.columns = {page._COL_ADR: Column(), page._COL_GNR: Column()}

        def GetColumn(self, column):
            return self.columns[column]

    class Tree:
        def __init__(self):
            self.data_view = DataView()

        def SetSortColumn(self, column, ascending):
            raise AssertionError('native sort column must not be used')

        def GetDataView(self):
            return self.data_view

    page._tree = Tree()
    monkeypatch.setattr(
        'atl.gui.componentspage.wx.CallAfter',
        lambda *_args: None,
    )

    class Event:
        def GetColumn(self):
            return page._COL_GNR

        def Skip(self):
            raise AssertionError('native text sorting must not run')

    page._on_tree_column_header_click(Event())

    assert page._sort_column == page._COL_GNR
    assert page._sort_ascending is False
    assert page._tree.data_view.columns[page._COL_ADR].title == 'Adr'
    assert page._tree.data_view.columns[page._COL_GNR].title == 'MG ▼'


def test_header_click_disables_sorting_after_descending(monkeypatch):
    page = _components_page({})
    page._current_id = 42
    page._sort_column = page._COL_GNR
    page._sort_ascending = False

    class Column:
        def __init__(self):
            self.title = ''

        def SetTitle(self, title):
            self.title = title

    class DataView:
        def __init__(self):
            self.columns = {page._COL_ADR: Column(), page._COL_GNR: Column()}

        def GetColumn(self, column):
            return self.columns[column]

    class Tree:
        def __init__(self):
            self.data_view = DataView()

        def SetSortColumn(self, column, ascending):
            raise AssertionError('native sort column must not be used')

        def GetDataView(self):
            return self.data_view

    page._tree = Tree()
    calls = []
    monkeypatch.setattr(
        'atl.gui.componentspage.wx.CallAfter',
        lambda func, *args: calls.append((func.__name__, args)),
    )

    class Event:
        def GetColumn(self):
            return page._COL_GNR

        def Skip(self):
            raise AssertionError('native text sorting must not run')

    page._on_tree_column_header_click(Event())

    assert page._sort_column is None
    assert page._sort_ascending is True
    assert page._tree.data_view.columns[page._COL_ADR].title == 'Adr'
    assert page._tree.data_view.columns[page._COL_GNR].title == 'MG'
    assert calls == [('_refresh_tree', (42, True))]


def test_header_click_clears_previous_sort_indicator(monkeypatch):
    page = _components_page({})
    page._current_id = 42
    page._sort_column = page._COL_ADR
    page._sort_ascending = True

    class Column:
        def __init__(self):
            self.title = ''

        def SetTitle(self, title):
            self.title = title

    class DataView:
        def __init__(self):
            self.columns = {page._COL_ADR: Column(), page._COL_GNR: Column()}

        def GetColumn(self, column):
            return self.columns[column]

    class Tree:
        def __init__(self):
            self.data_view = DataView()

        def SetSortColumn(self, column, ascending):
            raise AssertionError('native sort column must not be used')

        def GetDataView(self):
            return self.data_view

    page._tree = Tree()
    monkeypatch.setattr(
        'atl.gui.componentspage.wx.CallAfter',
        lambda *_args: None,
    )

    class Event:
        def GetColumn(self):
            return page._COL_GNR

        def Skip(self):
            raise AssertionError('native text sorting must not run')

    page._on_tree_column_header_click(Event())

    assert page._sort_column == page._COL_GNR
    assert page._sort_ascending is True
    assert page._tree.data_view.columns[page._COL_ADR].title == 'Adr'
    assert page._tree.data_view.columns[page._COL_GNR].title == 'MG ▲'


def test_refresh_tree_preserves_expanded_state_when_requested():
    page = _components_page({})
    page._db = _ComponentsDB(
        {},
        roots=[(1, 'bmz', 'BMZ', 0)],
        children_by_id={
            1: [(2, 'ring', 'Ring 1', 0)],
            2: [(3, 'melder', '', 0)],
        },
    )
    page._tree = _Tree(_TreeItem())

    shown = []
    page._show_form = lambda component_id, kind: shown.append(
        (component_id, kind),
    )
    page._load_tree()
    bmz = page._find_tree_item(page._tree.GetRootItem(), 1)
    ring = page._find_tree_item(page._tree.GetRootItem(), 2)
    page._tree.Expand(bmz)
    page._tree.Expand(ring)

    page._refresh_tree(3, preserve_expansion=True)

    bmz = page._find_tree_item(page._tree.GetRootItem(), 1)
    ring = page._find_tree_item(page._tree.GetRootItem(), 2)
    assert page._tree.IsExpanded(bmz)
    assert page._tree.IsExpanded(ring)
    assert page._tree.GetItemData(page._tree.selected[-1]) == (3, 'melder')


def test_maintenance_session_visible_across_connections(tmp_path):
    """Eine auf einer ``ComponentsDB``-Connection (autocommit=False) gestartete
    Wartungs-/Inspektionssitzung muss sofort auf einer zweiten, unabhaengigen
    Connection sichtbar sein. Damit der Admin-Lock direkt beim Start einer
    Wartung greifen kann, darf ``start_maintenance_session`` sich nicht auf
    ``_maybe_commit`` verlassen, sondern muss hart committen.
    """
    db_path = str(tmp_path / 'components.db'.replace('\\', '/'))

    writer = ComponentsDB(db_path, autocommit=False)
    reader = ComponentsDB(db_path, autocommit=True)
    try:
        bmz_id = writer.add_component('bmz', 'BMZ')
        writer.commit()
        # Vor dem Start darf der Reader keine laufende Sitzung sehen.
        assert reader.find_maintenance_session(('running', 'paused')) is None

        session_id = writer.start_maintenance_session('wartung', [bmz_id])
        # Ohne expliziten Writer-Commit muss die laufende Sitzung trotzdem
        # auf der zweiten Connection sichtbar sein.
        session = reader.find_maintenance_session(('running', 'paused'))
        assert session is not None
        assert session[0] == session_id
        assert session[1] == 'wartung'
        assert session[2] == 'running'

        writer.set_maintenance_session_status(session_id, 'paused')
        session_paused = reader.find_maintenance_session(('running', 'paused'))
        assert session_paused is not None
        assert session_paused[2] == 'paused'

        writer.set_maintenance_session_status(session_id, 'finished')
        assert reader.find_maintenance_session(('running', 'paused')) is None
    finally:
        reader.close()
        writer.close()


def test_maintenance_finish_visible_across_connections(tmp_path):
    """``finish_maintenance_session`` muss connection-uebergreifend sofort
    sichtbar sein, sonst sieht ``MaintenanceAdminPage`` die abgeschlossene
    Sitzung nicht als beendet und bleibt nach dem Wartungsende gesperrt.
    """
    db_path = str(tmp_path / 'components.db'.replace('\\', '/'))

    writer = ComponentsDB(db_path, autocommit=False)
    reader = ComponentsDB(db_path, autocommit=True)
    try:
        bmz_id = writer.add_component('bmz', 'BMZ')
        writer.commit()
        session_id = writer.start_maintenance_session('wartung', [bmz_id])
        assert reader.find_maintenance_session(('running', 'paused')) is not None

        # Wartung beenden — ohne weitere Writer-Commits muss der Reader
        # sofort sehen, dass keine aktive Sitzung mehr existiert.
        writer.finish_maintenance_session(session_id)
        assert reader.find_maintenance_session(('running', 'paused')) is None
    finally:
        reader.close()
        writer.close()