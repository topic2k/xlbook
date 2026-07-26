# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from __future__ import annotations

import copy
import logging
import os
import sqlite3
import threading
import time
from typing import Any, Optional

from . import __app__, __channel__, __version__

try:
    from sentry_sdk.transport import Transport as _SentryTransport
except Exception:
    _SentryTransport = object


SENTRY_DSN = 'https://4c46c39536a545ddaba68338080f6df5@o194806.ingest.sentry.io/1545467'
SENTRY_DISABLE_ENV = 'ATLOGGER_DISABLE_SENTRY'
SENTRY_OUTBOX_FILENAME = 'sentry_outbox.sqlite3'
SENTRY_OUTBOX_MAX_ENTRIES = 100
SENTRY_OUTBOX_MAX_AGE_DAYS = 30
SENTRY_OUTBOX_FLUSH_LIMIT = 20
SENTRY_OUTBOX_FLUSH_INTERVAL_MS = 5 * 60 * 1000
_SENSITIVE_KEY_PARTS = (
    'password',
    'passwort',
    'token',
    'secret',
    'dsn',
    'key',
    'pfad',
    'path',
    'file',
    'datei',
    'log',
    'content',
    'inhalt',
    'raw',
)
_ALLOWED_COMPONENT_KEYS = (
    'hersteller',
    'modell',
    'typ',
    'komponentenbereich',
    'komponentenart',
    'zugeordnet_hersteller',
    'zugeordnet_modell',
)
_PERSISTABLE_RAW_ITEM_TYPES = ('client_report', 'session', 'sessions', 'check_in')

_initialized = False
_error_reports_enabled = False
_unknown_component_reports_enabled = False
_reported_unknown_components: set[tuple[str, ...]] = set()
_outbox: Optional['SentryOutbox'] = None
_transport: Optional['PersistentSentryTransport'] = None


class SentryOutbox:
    def __init__(
            self,
            path: str,
            max_entries: int = SENTRY_OUTBOX_MAX_ENTRIES,
            max_age_days: int = SENTRY_OUTBOX_MAX_AGE_DAYS,
    ) -> None:
        self.path = path
        self.max_entries = max(0, int(max_entries or 0))
        self.max_age_seconds = max(0, int(max_age_days or 0)) * 24 * 60 * 60
        self._lock = threading.RLock()
        self._ensure_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=1.0)
        conn.execute('PRAGMA journal_mode=WAL')
        return conn

    def _ensure_db(self) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with self._lock, self._connect() as conn:
            conn.execute(
                'CREATE TABLE IF NOT EXISTS sentry_envelopes ('
                'id INTEGER PRIMARY KEY AUTOINCREMENT, '
                'created_at REAL NOT NULL, '
                'envelope BLOB NOT NULL)'
            )
            conn.execute(
                'CREATE INDEX IF NOT EXISTS idx_sentry_envelopes_created_at '
                'ON sentry_envelopes(created_at)'
            )

    def add(self, envelope) -> Optional[int]:
        if self.max_entries <= 0:
            return None
        try:
            payload = _sanitize_envelope(envelope).serialize()
        except Exception:
            return None
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                'INSERT INTO sentry_envelopes(created_at, envelope) VALUES (?, ?)',
                (time.time(), sqlite3.Binary(payload)),
            )
            entry_id = int(cur.lastrowid or 0)
            self.prune(conn)
            return entry_id

    def iter_oldest(self, limit: int = SENTRY_OUTBOX_FLUSH_LIMIT) -> list[tuple[int, bytes]]:
        self.prune()
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                'SELECT id, envelope FROM sentry_envelopes '
                'ORDER BY created_at ASC, id ASC LIMIT ?',
                (max(1, int(limit or 1)),),
            ).fetchall()
        return [(int(row[0]), bytes(row[1])) for row in rows]

    def delete(self, entry_id: int) -> None:
        with self._lock, self._connect() as conn:
            conn.execute('DELETE FROM sentry_envelopes WHERE id = ?', (entry_id,))

    def prune(self, conn: Optional[sqlite3.Connection] = None) -> None:
        if conn is None:
            with self._lock, self._connect() as own_conn:
                self.prune(own_conn)
            return
        if self.max_age_seconds > 0:
            conn.execute(
                'DELETE FROM sentry_envelopes WHERE created_at < ?',
                (time.time() - self.max_age_seconds,),
            )
        if self.max_entries <= 0:
            conn.execute('DELETE FROM sentry_envelopes')
            return
        count = conn.execute('SELECT COUNT(*) FROM sentry_envelopes').fetchone()[0]
        overflow = int(count) - self.max_entries
        if overflow > 0:
            conn.execute(
                'DELETE FROM sentry_envelopes WHERE id IN ('
                'SELECT id FROM sentry_envelopes '
                'ORDER BY created_at ASC, id ASC LIMIT ?) ',
                (overflow,),
            )

    def count(self) -> int:
        with self._lock, self._connect() as conn:
            return int(conn.execute('SELECT COUNT(*) FROM sentry_envelopes').fetchone()[0])


class PersistentSentryTransport(_SentryTransport):
    def __init__(self, options) -> None:
        from sentry_sdk.transport import HttpTransport

        super().__init__(options)
        self._transport = HttpTransport(dict(options or {}))
        self._outbox = _outbox

    def capture_envelope(self, envelope) -> None:
        entry_id = self._outbox.add(envelope) if self._outbox is not None else None
        if entry_id is None:
            self._transport.capture_envelope(envelope)
            return
        self._submit_entry(entry_id)

    def flush_outbox(self, limit: int = SENTRY_OUTBOX_FLUSH_LIMIT) -> int:
        if self._outbox is None:
            return 0
        sent = 0
        for entry_id, payload in self._outbox.iter_oldest(limit):
            try:
                if self._send_payload(payload):
                    self._outbox.delete(entry_id)
                    sent += 1
                else:
                    break
            except Exception:
                break
        return sent

    def flush_outbox_async(self, limit: int = SENTRY_OUTBOX_FLUSH_LIMIT) -> bool:
        worker = getattr(self._transport, '_worker', None)
        if worker is None:
            return False
        return bool(worker.submit(lambda: self.flush_outbox(limit)))

    def flush(self, timeout: float, callback: Optional[Any] = None) -> None:
        self.flush_outbox()
        self._transport.flush(timeout, callback)

    def kill(self) -> None:
        self._transport.kill()

    def record_lost_event(self, *args, **kwargs) -> None:
        return self._transport.record_lost_event(*args, **kwargs)

    def is_healthy(self) -> bool:
        return self._transport.is_healthy()

    def _submit_entry(self, entry_id: int) -> None:
        def send_entry() -> None:
            if self._outbox is None:
                return
            rows = [
                row for row in self._outbox.iter_oldest(self._outbox.max_entries or 1)
                if row[0] == entry_id
            ]
            if not rows:
                return
            try:
                if self._send_payload(rows[0][1]):
                    self._outbox.delete(entry_id)
            except Exception:
                pass

        worker = getattr(self._transport, '_worker', None)
        if worker is None or not worker.submit(send_entry):
            return

    def _send_payload(self, payload: bytes) -> bool:
        from sentry_sdk.envelope import Envelope

        envelope = Envelope.deserialize(payload)
        self._transport._send_envelope(envelope)
        self._transport._flush_client_reports()
        return True


def _is_sensitive_key(key: Any) -> bool:
    key_text = str(key or '').casefold()
    return any(part in key_text for part in _SENSITIVE_KEY_PARTS)


def _scrub_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): '[Filtered]' if _is_sensitive_key(key) else _scrub_value(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_scrub_value(item) for item in value]
    if isinstance(value, tuple):
        return [_scrub_value(item) for item in value]
    return value


def _sanitize_event(event: dict[str, Any]) -> Optional[dict[str, Any]]:
    cleaned = before_send(copy.deepcopy(event))
    if cleaned is None:
        return None
    contexts = cleaned.get('contexts')
    if isinstance(contexts, dict):
        cleaned['contexts'] = _scrub_value(contexts)
    tags = cleaned.get('tags')
    if isinstance(tags, dict):
        cleaned['tags'] = _scrub_value(tags)
    return cleaned


def _sanitize_envelope(envelope):
    import json

    from sentry_sdk.envelope import Envelope, Item, PayloadRef

    items = []
    for item in envelope.items:
        item_headers = {str(key): value for key, value in dict(item.headers).items()}
        if item.type in ('event', 'transaction'):
            item_json = item.payload.json
            if item_json is None:
                item_json = json.loads(item.get_bytes().decode('utf-8'))
            event = _sanitize_event(item_json)
            if event is None:
                continue
            items.append(Item(PayloadRef(json=event), headers=item_headers))
        elif item.type in _PERSISTABLE_RAW_ITEM_TYPES:
            items.append(Item(item.get_bytes(), headers=item_headers))
    envelope_headers = {str(key): value for key, value in dict(envelope.headers).items()}
    return Envelope(headers=envelope_headers, items=items)


def _outbox_path(config) -> str:
    config_file_path = str(getattr(config, 'config_file_path', '') or '')
    if config_file_path:
        base_dir = os.path.dirname(config_file_path)
    else:
        base_dir = str(getattr(config, 'temp_dir', '') or os.getcwd())
    return os.path.join(base_dir, SENTRY_OUTBOX_FILENAME)


def flush_outbox(limit: int = SENTRY_OUTBOX_FLUSH_LIMIT) -> int:
    if _transport is None:
        return 0
    try:
        return _transport.flush_outbox(limit)
    except Exception:
        return 0


def flush_outbox_async(limit: int = SENTRY_OUTBOX_FLUSH_LIMIT) -> bool:
    if _transport is None:
        return False
    try:
        return _transport.flush_outbox_async(limit)
    except Exception:
        return False


def before_send(event, hint=None):
    if not _error_reports_enabled:
        return None

    event.pop('request', None)
    event.pop('user', None)
    event.pop('server_name', None)

    extra = event.get('extra')
    if isinstance(extra, dict):
        event['extra'] = _scrub_value(extra)

    breadcrumbs = event.get('breadcrumbs')
    if isinstance(breadcrumbs, dict):
        values = breadcrumbs.get('values')
        if isinstance(values, list):
            for crumb in values:
                if isinstance(crumb, dict) and isinstance(crumb.get('data'), dict):
                    crumb['data'] = _scrub_value(crumb['data'])

    for exc in event.get('exception', {}).get('values', []):
        frames = exc.get('stacktrace', {}).get('frames', [])
        for frame in frames:
            frame.pop('vars', None)
            frame.pop('abs_path', None)

    return event


def init_sentry(config) -> bool:
    global _initialized, _error_reports_enabled, _unknown_component_reports_enabled, _outbox, _transport

    _error_reports_enabled = bool(getattr(config, 'sentry_error_reports_enabled', False))
    _unknown_component_reports_enabled = bool(
        _error_reports_enabled
        and getattr(config, 'sentry_unknown_component_reports_enabled', False)
    )
    if not _error_reports_enabled:
        return False
    if os.environ.get(SENTRY_DISABLE_ENV):
        return False

    dsn = str(getattr(config, 'sentry_dsn', SENTRY_DSN) or '').strip()
    if not dsn:
        return False

    max_entries = int(getattr(config, 'sentry_outbox_max_entries', SENTRY_OUTBOX_MAX_ENTRIES) or 0)
    max_age_days = int(getattr(config, 'sentry_outbox_max_age_days', SENTRY_OUTBOX_MAX_AGE_DAYS) or 0)
    _outbox = SentryOutbox(_outbox_path(config), max_entries, max_age_days)

    try:
        import sentry_sdk
        from sentry_sdk.integrations.logging import LoggingIntegration
    except Exception:
        return False

    if _initialized:
        flush_outbox()
        return True

    sentry_sdk.init(
        dsn=dsn,
        release=__version__,
        environment='beta' if __channel__ == 'beta' else 'production',
        send_default_pii=False,
        before_send=before_send,
        transport=PersistentSentryTransport,
        integrations=[LoggingIntegration(level=None, event_level=logging.ERROR)],
        traces_sample_rate=0.0,
        profiles_sample_rate=0.0,
    )
    sentry_sdk.set_tag('app', __app__)
    sentry_sdk.set_tag('channel', __channel__)
    client_transport = sentry_sdk.get_client().transport
    if isinstance(client_transport, PersistentSentryTransport):
        _transport = client_transport
    _initialized = True
    flush_outbox()
    return True


def error_reports_enabled() -> bool:
    return _initialized and _error_reports_enabled


def unknown_component_reports_enabled() -> bool:
    return _initialized and _unknown_component_reports_enabled


def unknown_component_payload(kind: str, props: dict[str, Any]) -> Optional[dict[str, str]]:
    payload: dict[str, str] = {'kind': str(kind or '').strip()}
    for key in _ALLOWED_COMPONENT_KEYS:
        value = str(props.get(key) or '').strip()
        if value:
            payload[key] = value
    if len(payload) <= 1:
        return None
    return payload


def report_unknown_component(kind: str, props: dict[str, Any]) -> bool:
    if not unknown_component_reports_enabled():
        return False
    payload = unknown_component_payload(kind, props)
    if not payload:
        return False

    fingerprint = tuple(payload.get(key, '') for key in ('kind', *_ALLOWED_COMPONENT_KEYS))
    if fingerprint in _reported_unknown_components:
        return False
    _reported_unknown_components.add(fingerprint)

    try:
        import sentry_sdk
    except Exception:
        return False

    with sentry_sdk.new_scope() as scope:
        scope.set_tag('diagnostic', 'unknown_component')
        scope.set_context('unknown_component', payload)
        sentry_sdk.capture_message('Unbekannte Komponente', level='info')
    return True
