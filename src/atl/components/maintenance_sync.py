# -*- coding: utf-8 -*-
#
# Copyright (C) 2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Lokale Sync-Vorbereitung fuer Wartungs-/Inspektions-Checklisten."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from typing import Any, Optional


_QUEUE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS checklist_upload_queue (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    payload     TEXT NOT NULL,
    last_error  TEXT
);
"""


def get_default_queue_path() -> str:
    """Pfad zur lokalen Offline-Upload-Queue im User-Daten-Verzeichnis."""
    from ..utils import get_user_data_dir
    base = get_user_data_dir(create=True)
    return os.path.join(base, 'checklist_upload_queue.db')


class MaintenanceSyncStore:
    """Persistiert fertige Checklisten, bis sie an den Server gesendet wurden."""

    def __init__(self, path: Optional[str] = None):
        self.path = path or get_default_queue_path()
        self._conn = sqlite3.connect(self.path)

    def close(self) -> None:
        self._conn.close()

    def _table_exists(self) -> bool:
        row = self._conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'checklist_upload_queue'",
        ).fetchone()
        return row is not None

    def _ensure_table(self) -> None:
        self._conn.executescript(_QUEUE_TABLE_SQL)
        self._conn.commit()

    def pending_count(self) -> int:
        if not self._table_exists():
            return 0
        row = self._conn.execute("SELECT COUNT(*) FROM checklist_upload_queue").fetchone()
        return int(row[0] if row else 0)

    def has_pending(self) -> bool:
        return self.pending_count() > 0

    def enqueue(self, payload: dict[str, Any]) -> int:
        self._ensure_table()
        now = datetime.now().isoformat(timespec='seconds')
        cur = self._conn.execute(
            "INSERT INTO checklist_upload_queue(created_at, updated_at, payload) VALUES (?, ?, ?)",
            (now, now, json.dumps(payload, ensure_ascii=False, sort_keys=True)),
        )
        self._conn.commit()
        return int(cur.lastrowid or 0)

    def list_pending(self) -> list[tuple[int, str, dict[str, Any], Optional[str]]]:
        if not self._table_exists():
            return []
        rows = self._conn.execute(
            "SELECT id, created_at, payload, last_error FROM checklist_upload_queue ORDER BY id",
        ).fetchall()
        result: list[tuple[int, str, dict[str, Any], Optional[str]]] = []
        for row_id, created_at, payload, last_error in rows:
            try:
                data = json.loads(payload or '{}')
            except Exception:
                data = {}
            result.append((int(row_id), created_at, data, last_error))
        return result

    def mark_failed(self, queue_id: int, error: str) -> None:
        if not self._table_exists():
            return
        self._conn.execute(
            "UPDATE checklist_upload_queue SET updated_at = ?, last_error = ? WHERE id = ?",
            (datetime.now().isoformat(timespec='seconds'), error, queue_id),
        )
        self._conn.commit()

    def mark_sent(self, queue_id: int) -> None:
        if not self._table_exists():
            return
        self._conn.execute("DELETE FROM checklist_upload_queue WHERE id = ?", (queue_id,))
        self._conn.commit()
        if self.pending_count() == 0:
            self._conn.execute("DROP TABLE IF EXISTS checklist_upload_queue")
            self._conn.commit()


class MaintenanceSyncClient:
    """Platzhalter-Client fuer die spaetere Server-Anbindung."""

    def __init__(self, online: bool = False):
        self.online = online
        self.token: Optional[str] = None

    def login(self, username: str, password: str) -> bool:
        if not self.online:
            raise ConnectionError('Kein Wartungsserver konfiguriert oder keine Online-Verbindung vorhanden.')
        if not username or not password:
            return False
        self.token = 'local-placeholder-token'
        return True

    def upload_checklist(self, payload: dict[str, Any]) -> bool:
        if not self.online or not self.token:
            raise ConnectionError('Upload nur mit Online-Verbindung und erfolgreichem Login moeglich.')
        return bool(payload)
