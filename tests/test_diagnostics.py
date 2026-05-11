# -*- coding: utf-8 -*-

import sqlite3
import time

from atl import diagnostics
from sentry_sdk.envelope import Envelope


class DummyConfig:
    sentry_error_reports_enabled = False
    sentry_unknown_component_reports_enabled = False
    sentry_dsn = diagnostics.SENTRY_DSN


def test_before_send_removes_pii_and_frame_vars():
    diagnostics._error_reports_enabled = True
    event = {
        'request': {'url': 'https://example.test'},
        'user': {'email': 'kunde@example.test'},
        'server_name': 'PC-Name',
        'extra': {
            'project_path': r'C:\Kunde\Projekt\anlage.atldb',
            'safe_value': 'ok',
            'nested': {'token': 'secret-token'},
        },
        'breadcrumbs': {
            'values': [
                {'data': {'logfile': r'C:\Temp\atlogger.log', 'status': 'failed'}},
            ],
        },
        'exception': {
            'values': [
                {'stacktrace': {'frames': [{'abs_path': r'C:\src\app.py', 'vars': {'x': 1}, 'function': 'run'}]}},
            ],
        },
    }

    cleaned = diagnostics.before_send(event)

    assert 'request' not in cleaned
    assert 'user' not in cleaned
    assert 'server_name' not in cleaned
    assert cleaned['extra']['project_path'] == '[Filtered]'
    assert cleaned['extra']['safe_value'] == 'ok'
    assert cleaned['extra']['nested']['token'] == '[Filtered]'
    assert cleaned['breadcrumbs']['values'][0]['data']['logfile'] == '[Filtered]'
    assert cleaned['breadcrumbs']['values'][0]['data']['status'] == 'failed'
    frame = cleaned['exception']['values'][0]['stacktrace']['frames'][0]
    assert 'abs_path' not in frame
    assert 'vars' not in frame
    assert frame['function'] == 'run'


def test_init_sentry_is_disabled_by_default():
    diagnostics._initialized = False
    assert diagnostics.init_sentry(DummyConfig()) is False
    assert diagnostics.error_reports_enabled() is False
    assert diagnostics.unknown_component_reports_enabled() is False


def test_unknown_component_payload_allows_only_explicit_fields():
    payload = diagnostics.unknown_component_payload(
        'melder',
        {
            'hersteller': 'Neuer Hersteller',
            'modell': 'Modell X',
            'typ': 'Optisch',
            'komponentenbereich': 'Feuerwehr-Peripherie',
            'komponentenart': 'FIBS',
            'zugeordnet_hersteller': 'Notifier',
            'zugeordnet_modell': 'NF3000',
            'meldertext': 'Büro Kunde',
            'dateipfad': r'C:\Kunde\anlage.xml',
        },
    )

    assert payload == {
        'kind': 'melder',
        'hersteller': 'Neuer Hersteller',
        'modell': 'Modell X',
        'typ': 'Optisch',
        'komponentenbereich': 'Feuerwehr-Peripherie',
        'komponentenart': 'FIBS',
        'zugeordnet_hersteller': 'Notifier',
        'zugeordnet_modell': 'NF3000',
    }


def test_report_unknown_component_requires_opt_in():
    diagnostics._initialized = False
    diagnostics._error_reports_enabled = False
    diagnostics._unknown_component_reports_enabled = False

    assert diagnostics.report_unknown_component('melder', {'typ': 'Neu'}) is False


def _event_envelope():
    envelope = Envelope()
    envelope.add_event({
        'message': 'Testfehler',
        'request': {'url': 'https://example.test'},
        'user': {'email': 'kunde@example.test'},
        'extra': {
            'project_path': r'C:\Kunde\Projekt\anlage.atldb',
            'safe_value': 'ok',
        },
        'exception': {
            'values': [
                {'stacktrace': {'frames': [{'abs_path': r'C:\src\app.py', 'vars': {'x': 1}}]}},
            ],
        },
    })
    return envelope


def test_sentry_outbox_stores_only_sanitized_envelopes(tmp_path):
    diagnostics._error_reports_enabled = True
    outbox = diagnostics.SentryOutbox(str(tmp_path / 'outbox.sqlite3'))

    entry_id = outbox.add(_event_envelope())

    assert entry_id is not None
    rows = outbox.iter_oldest()
    stored = Envelope.deserialize(rows[0][1])
    event = stored.get_event()
    assert 'request' not in event
    assert 'user' not in event
    assert event['extra']['project_path'] == '[Filtered]'
    assert event['extra']['safe_value'] == 'ok'
    frame = event['exception']['values'][0]['stacktrace']['frames'][0]
    assert 'abs_path' not in frame
    assert 'vars' not in frame


def test_sentry_outbox_prunes_by_count_and_age(tmp_path):
    diagnostics._error_reports_enabled = True
    outbox = diagnostics.SentryOutbox(str(tmp_path / 'outbox.sqlite3'), max_entries=2, max_age_days=30)

    outbox.add(_event_envelope())
    outbox.add(_event_envelope())
    outbox.add(_event_envelope())

    assert outbox.count() == 2

    with sqlite3.connect(outbox.path) as conn:
        conn.execute(
            'UPDATE sentry_envelopes SET created_at = ?',
            (time.time() - 31 * 24 * 60 * 60,),
        )
    outbox.prune()

    assert outbox.count() == 0


class FakeHttpTransport:
    def __init__(self, fail=True):
        self.fail = fail
        self.sent = 0

    def _send_envelope(self, _envelope):
        if self.fail:
            raise OSError('offline')
        self.sent += 1

    def _flush_client_reports(self):
        pass


def test_persistent_transport_keeps_failed_and_deletes_successful_entries(tmp_path):
    diagnostics._error_reports_enabled = True
    outbox = diagnostics.SentryOutbox(str(tmp_path / 'outbox.sqlite3'))
    outbox.add(_event_envelope())
    transport = diagnostics.PersistentSentryTransport.__new__(diagnostics.PersistentSentryTransport)
    transport._outbox = outbox
    transport._transport = FakeHttpTransport(fail=True)

    assert transport.flush_outbox() == 0
    assert outbox.count() == 1

    transport._transport = FakeHttpTransport(fail=False)

    assert transport.flush_outbox() == 1
    assert outbox.count() == 0