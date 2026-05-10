# -*- coding: utf-8 -*-
#
# Copyright (C) 2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""SQLite-Backend fuer BMA-Komponenten.

Datenmodell:

    components(id, parent_id, kind, name, position)
    component_props(id, component_id, key, dtype, value, choices, position)

`kind` ist ein technischer Bezeichner (z.B. 'netzteil', 'bmz', 'ring',
'melder', 'modul', 'eingang', 'ausgang', 'hauptmelder', 'fibs',
'schluesseldepot', 'freischaltelement', 'group'). 'group' steht fuer reine
Container-Knoten ohne eigene Eingabefelder ('Netzteile', 'BMZ's',
'Feuerwehr-Peripherie', 'Melder', 'Module', 'Ring 1', ...).

`dtype` einer Property: 'text' | 'int' | 'float' | 'date' | 'bool' | 'choice'.
Bei 'choice' enthaelt `choices` die durch '|' getrennten Optionen.
"""

from __future__ import annotations

import os
import sqlite3
from typing import Iterable, List, Optional, Tuple

from atl import logger

# ---------------------------------------------------------------------------
# Schema fuer die Eingabefelder pro Komponentenart
# ---------------------------------------------------------------------------

# (key, label, dtype, choices_or_None)
FieldDef = Tuple[str, str, str, Optional[str]]

FIELD_SCHEMA: dict[str, List[FieldDef]] = {
    'netzteil': [
        ('standort', 'Standort', 'text', None),
        ('anzahl_akkus', 'Anzahl Akkus', 'int', None),
        ('hersteller', 'Hersteller', 'text', None),
        ('typ', 'Typ', 'text', None),
        ('einbaudatum', 'Einbau-Datum', 'date', None),
        ('ruhestrom', 'Ruhestrom', 'text', None),
        ('alarmstrom', 'Alarmstrom', 'text', None),
        ('ladespannung', 'Ladespannung', 'text', None),
        ('akkuspannung', 'Akkuspannung', 'text', None),
        ('spannung_10min', 'Spannung nach 10 Minuten', 'text', None),
        # Optionale Verknuepfung an einen Modul-Eingang (alternativ zur
        # BMZ-Bindung). Wird nur genutzt, wenn das Netzteil keiner BMZ
        # zugeordnet ist.
        ('eingang_id', 'verknüpft mit Modul-Eingang', 'ref_modul_eingang', None),
    ],
    'bmz': [
        ('standort', 'Standort', 'text', None),
        ('hersteller', 'Hersteller', 'text', None),
        ('modell', 'Modell', 'text', None),
        ('einbaudatum', 'Einbau-Datum', 'date', None),
        ('vernetzt', 'vernetzt', 'bool', None),
        ('netzteil_id', 'Netzteil', 'ref_netzteil', None),
    ],
    'melder': [
        ('typ', 'Typ', 'text', None),
        ('einbaudatum', 'Einbau-Datum', 'date', None),
        ('zuletzt_geprueft', 'zuletzt geprueft am', 'date', None),
        ('hardwareadresse', 'Hardware-Adresse', 'int', None),
        ('gruppennummer', 'Gruppennummer', 'int', None),
        # gruppentext wird zentral in 'zone_texts' verwaltet (siehe DB-Helper)
        # und im UI als virtuelles Feld gerendert; daher hier nicht im Schema.
        ('meldernummer', 'Meldernummer', 'int', None),
        ('meldertext', 'Meldertext', 'text', None),
    ],
    'modul': [
        ('typ', 'Typ', 'text', None),
        ('einbaudatum', 'Einbau-Datum', 'date', None),
        ('zuletzt_geprueft', 'zuletzt geprueft am', 'date', None),
        ('hardwareadresse', 'Hardware-Adresse', 'int', None),
        ('gruppennummer', 'Gruppennummer', 'int', None),
        # gruppentext wird zentral in 'zone_texts' verwaltet.
        ('meldernummer', 'Meldernummer', 'int', None),
        ('meldertext', 'Meldertext', 'text', None),
    ],
    'eingang': [
        ('funktion', 'Funktion', 'text', None),
        ('zuletzt_geprueft', 'zuletzt geprueft am', 'date', None),
        ('gruppennummer', 'Gruppennummer', 'int', None),
        ('meldernummer', 'Meldernummer', 'int', None),
    ],
    'ausgang': [
        ('funktion', 'Funktion', 'text', None),
        ('zuletzt_geprueft', 'zuletzt geprueft am', 'date', None),
        ('gruppennummer', 'Gruppennummer', 'int', None),
        ('meldernummer', 'Meldernummer', 'int', None),
    ],
    'hauptmelder': [
        ('vorhanden', 'vorhanden', 'bool', None),
        ('standort', 'Standort', 'text', None),
        ('konzessionaer', 'Konzessionaer', 'choice', 'Bosch|Siemens|Buettner'),
        ('min', 'MIN', 'text', None),
        ('kennwort', 'Kennwort', 'text', None),
    ],
    'fibs': [
        ('vorhanden', 'vorhanden', 'bool', None),
        ('standort', 'Standort', 'text', None),
        ('hersteller', 'Hersteller', 'text', None),
        ('modell', 'Modell', 'text', None),
        ('einbaudatum', 'Einbau-Datum', 'date', None),
        ('laufkartengroesse', 'Laufkartengroesse', 'choice', 'A4|A3'),
    ],
    'schluesseldepot': [
        ('vorhanden', 'vorhanden', 'bool', None),
        ('standort', 'Standort', 'text', None),
        ('hersteller', 'Hersteller', 'text', None),
        ('modell', 'Modell', 'text', None),
        ('einbaudatum', 'Einbau-Datum', 'date', None),
    ],
    'freischaltelement': [
        ('vorhanden', 'vorhanden', 'bool', None),
        ('standort', 'Standort', 'text', None),
        ('hersteller', 'Hersteller', 'text', None),
        ('modell', 'Modell', 'text', None),
        ('einbaudatum', 'Einbau-Datum', 'date', None),
    ],
    # 'group' hat keine eigenen Felder
    'group': [],
}

# Default-Werte fuer einzelne Felder, die beim Anlegen einer neuen Komponente
# vorbelegt werden sollen.
_DEFAULT_VALUES: dict[str, dict[str, str]] = {
    'modul': {
        'typ': 'M701',
    },
}

# Veraltete Schema-Schluessel, die bei der Migration aus alten DBs entfernt
# werden duerfen. Pro `kind`.
_OBSOLETE_KEYS: dict[str, set[str]] = {
    'modul': {'hat_eigene_nummer', 'gruppentext'},
    'melder': {'gruppentext'},
    # 'modul_id' am Netzteil wurde durch 'eingang_id' (Verknuepfung mit
    # Modul-Eingang statt Modul) ersetzt.
    'netzteil': {'modul_id'},
}

# ---------------------------------------------------------------------------
# Modul-Typ-Spezifikation
# ---------------------------------------------------------------------------
# Pro bekanntem Modul-Typ: ob das Modul eine eigene Gruppen-/Meldernummer hat
# und wieviele Eingaenge / Ausgaenge es maximal besitzt.
MODUL_TYPE_SPECS: dict[str, dict] = {
    # Esser
    'M701':   {'has_own_number': False, 'max_inputs': 0, 'max_outputs': 1},
    'M710':   {'has_own_number': False, 'max_inputs': 1, 'max_outputs': 0},
    'M720':   {'has_own_number': False, 'max_inputs': 2, 'max_outputs': 0},
    'M721':   {'has_own_number': False, 'max_inputs': 2, 'max_outputs': 1},
    'eK 4/2': {'has_own_number': True,  'max_inputs': 4, 'max_outputs': 2},
    # Notifier NF3000 (PhysicalDevType)
    # 'UEBW' = UEbertragungseinrichtung (Hauptmelder-Anschaltung), kein eigener IO im Komponentenbaum
    'UEBW':   {'has_own_number': True,  'max_inputs': 0, 'max_outputs': 0},
    'AUX':    {'has_own_number': True,  'max_inputs': 0, 'max_outputs': 1},
    'Steuer': {'has_own_number': True,  'max_inputs': 0, 'max_outputs': 1},
}

_DEFAULT_MODUL_SPEC = {'has_own_number': True, 'max_inputs': 8, 'max_outputs': 8}


def modul_type_spec(typ: Optional[str]) -> dict:
    """Liefert die Spezifikation fuer einen Modul-Typ.

    Bei unbekanntem oder leerem Typ wird ein permissiver Default
    zurueckgeliefert (eigene Nummer erlaubt, Ein-/Ausgaenge offen).
    """
    if not typ:
        return dict(_DEFAULT_MODUL_SPEC)
    return dict(MODUL_TYPE_SPECS.get(typ, _DEFAULT_MODUL_SPEC))

# Anzeigename pro `kind` (fuer den Tree).
KIND_LABEL: dict[str, str] = {
    'group': 'Gruppe',
    'netzteil': 'Netzteil',
    'bmz': 'BMZ',
    'ring': 'Ring',
    'melder': 'Melder',
    'modul': 'Modul',
    'eingang': 'Eingang',
    'ausgang': 'Ausgang',
    'hauptmelder': 'Hauptmelder',
    'fibs': 'FIBS',
    'schluesseldepot': 'Schluesseldepot',
    'freischaltelement': 'Freischaltelement',
}


# ---------------------------------------------------------------------------
# DB-Klasse
# ---------------------------------------------------------------------------

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS components (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_id INTEGER REFERENCES components(id) ON DELETE CASCADE,
    kind      TEXT NOT NULL,
    name      TEXT NOT NULL,
    position  INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_components_parent ON components(parent_id);

CREATE TABLE IF NOT EXISTS component_props (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    component_id INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    key          TEXT NOT NULL,
    dtype        TEXT NOT NULL,
    value        TEXT,
    choices      TEXT,
    position     INTEGER NOT NULL DEFAULT 0,
    UNIQUE(component_id, key)
);

CREATE INDEX IF NOT EXISTS idx_props_component ON component_props(component_id);

-- Zentrale Verwaltung der Gruppentexte je BMZ.
-- Pro (bmz_id, kind_class, nummer) genau ein Eintrag; ``kind_class`` ist
-- 'melder' oder 'modul'. Damit wird vermieden, dass dieselbe Gruppe in
-- mehreren Komponenten den Text mehrfach speichert.
CREATE TABLE IF NOT EXISTS zone_texts (
    bmz_id     INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    kind_class TEXT NOT NULL,
    nummer     INTEGER NOT NULL,
    text       TEXT,
    PRIMARY KEY (bmz_id, kind_class, nummer)
);
"""


def get_default_db_path() -> str:
    """Pfad zur Komponenten-DB im User-Daten-Verzeichnis."""
    # Lokaler Import, um wx-Abhaengigkeiten zur Importzeit zu vermeiden,
    # wenn das Modul aus einem reinen CLI/Script-Kontext geladen wird.
    from ..utils import get_user_data_dir
    base = get_user_data_dir(create=True)
    return os.path.join(base, 'components.db')


class ComponentsDB:
    """Schmaler Wrapper um die SQLite-DB."""

    def __init__(self, path: Optional[str] = None, autocommit: bool = True):
        self.path = path or get_default_db_path()
        logger.debug(f'Using DB at {self.path}')
        self._conn = sqlite3.connect(self.path)
        self._conn.execute('PRAGMA foreign_keys = ON')
        self._conn.executescript(SCHEMA_SQL)
        self._conn.commit()
        self._migrate_schema_props()
        # Im Nicht-Autocommit-Modus werden Mutationen erst beim expliziten
        # ``commit()`` persistiert; ``rollback()`` verwirft sie.
        self._autocommit = bool(autocommit)

    def set_autocommit(self, value: bool) -> None:
        """Schaltet zwischen Auto-Commit und manuellem Commit/Rollback um."""
        # Ausstehende Aenderungen werden vor einem Modus-Wechsel verworfen.
        try:
            self._conn.rollback()
        except Exception:
            pass
        self._autocommit = bool(value)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        try:
            self._conn.rollback()
        except Exception:
            pass

    def _maybe_commit(self) -> None:
        if self._autocommit:
            self._conn.commit()

    def _migrate_schema_props(self) -> None:
        """Ergaenzt fehlende Schema-Properties an bestehenden Komponenten.

        Wird das ``FIELD_SCHEMA`` einer Komponente nachtraeglich erweitert
        (z.B. neues Feld ``hat_eigene_nummer`` an ``modul``), legt diese
        Migration die fehlenden Property-Zeilen mit ihren Default-Werten an,
        damit das UI die neuen Felder unmittelbar anzeigen kann.
        """
        cur = self._conn.execute("SELECT DISTINCT kind FROM components")
        kinds = [row[0] for row in cur.fetchall()]
        for kind in kinds:
            schema = FIELD_SCHEMA.get(kind, [])
            if not schema:
                continue
            defaults = _DEFAULT_VALUES.get(kind, {})
            comps = self._conn.execute(
                "SELECT id FROM components WHERE kind = ?", (kind,)
            ).fetchall()
            for (cid,) in comps:
                existing = {
                    row[0] for row in self._conn.execute(
                        "SELECT key FROM component_props WHERE component_id = ?",
                        (cid,),
                    ).fetchall()
                }
                last_pos = self._conn.execute(
                    "SELECT COALESCE(MAX(position), -1) FROM component_props "
                    "WHERE component_id = ?", (cid,),
                ).fetchone()[0]
                for key, _label, dtype, choices in schema:
                    if key in existing:
                        # dtype/choices an aktuelles Schema angleichen
                        self._conn.execute(
                            "UPDATE component_props SET dtype = ?, choices = ? "
                            "WHERE component_id = ? AND key = ?",
                            (dtype, choices, cid, key),
                        )
                        continue
                    last_pos += 1
                    self._conn.execute(
                        "INSERT INTO component_props"
                        "(component_id, key, dtype, value, choices, position) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        (cid, key, dtype, defaults.get(key), choices, last_pos),
                    )
                # Veraltete Schema-Felder entfernen, die nicht mehr im
                # FIELD_SCHEMA stehen (z.B. 'hat_eigene_nummer').
                schema_keys = {k for k, _l, _d, _c in schema}
                for old_key in existing - schema_keys:
                    if old_key in _OBSOLETE_KEYS.get(kind, set()):
                        # Bei 'gruppentext' den vorhandenen Wert vor dem
                        # Loeschen in die zentrale zone_texts-Tabelle uebernehmen.
                        if old_key == 'gruppentext' and kind in ('melder', 'modul'):
                            self._migrate_gruppentext_to_zone(cid, kind)
                        self._conn.execute(
                            "DELETE FROM component_props "
                            "WHERE component_id = ? AND key = ?",
                            (cid, old_key),
                        )
        self._conn.commit()

    def _migrate_gruppentext_to_zone(self, component_id: int, kind: str) -> None:
        """Uebernimmt einen alten ``gruppentext``-Property-Wert in zone_texts.

        Wird nur waehrend der Migration aufgerufen (vor dem DELETE des Props).
        """
        row = self._conn.execute(
            "SELECT value FROM component_props "
            "WHERE component_id = ? AND key = 'gruppentext'",
            (component_id,),
        ).fetchone()
        if not row or row[0] in (None, ''):
            return
        text = row[0]
        # BMZ und gruppennummer ermitteln.
        cid: Optional[int] = component_id
        bmz_id: Optional[int] = None
        for _ in range(64):
            if cid is None:
                break
            r = self._conn.execute(
                "SELECT parent_id, kind FROM components WHERE id = ?", (cid,),
            ).fetchone()
            if not r:
                break
            parent_id, k = r
            if k == 'bmz':
                bmz_id = int(cid)
                break
            cid = parent_id
        if bmz_id is None:
            return
        nrow = self._conn.execute(
            "SELECT value FROM component_props "
            "WHERE component_id = ? AND key = 'gruppennummer'",
            (component_id,),
        ).fetchone()
        if not nrow or nrow[0] in (None, ''):
            return
        try:
            nummer = int(nrow[0])
        except (TypeError, ValueError):
            return
        # In zone_texts uebernehmen (ueberschreibt bewusst Mehrdeutigkeit).
        self._conn.execute(
            "INSERT INTO zone_texts(bmz_id, kind_class, nummer, text) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT(bmz_id, kind_class, nummer) DO UPDATE "
            "SET text = excluded.text",
            (bmz_id, kind, nummer, text),
        )

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass

    def __enter__(self) -> 'ComponentsDB':
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Lesen
    # ------------------------------------------------------------------
    def get_roots(self) -> List[Tuple[int, str, str, int]]:
        """Liste der Root-Komponenten: (id, kind, name, position)."""
        cur = self._conn.execute(
            "SELECT id, kind, name, position FROM components "
            "WHERE parent_id IS NULL ORDER BY position, id"
        )
        return list(cur.fetchall())

    def get_children(self, parent_id: int) -> List[Tuple[int, str, str, int]]:
        cur = self._conn.execute(
            "SELECT id, kind, name, position FROM components "
            "WHERE parent_id = ? ORDER BY position, id",
            (parent_id,),
        )
        return list(cur.fetchall())

    def get_props(self, component_id: int) -> List[Tuple[str, str, Optional[str], Optional[str], int]]:
        """Liste der Properties: (key, dtype, value, choices, position)."""
        cur = self._conn.execute(
            "SELECT key, dtype, value, choices, position FROM component_props "
            "WHERE component_id = ? ORDER BY position, id",
            (component_id,),
        )
        return list(cur.fetchall())

    def get_component(self, component_id: int) -> Optional[Tuple[int, Optional[int], str, str, int]]:
        cur = self._conn.execute(
            "SELECT id, parent_id, kind, name, position FROM components WHERE id = ?",
            (component_id,),
        )
        row = cur.fetchone()
        return row if row else None

    # ------------------------------------------------------------------
    # Schreiben
    # ------------------------------------------------------------------
    def add_component(
        self,
        kind: str,
        name: str,
        parent_id: Optional[int] = None,
        position: int = 0,
        props: Optional[Iterable[Tuple[str, str, Optional[str], Optional[str]]]] = None,
    ) -> int:
        cur = self._conn.execute(
            "INSERT INTO components(parent_id, kind, name, position) VALUES (?, ?, ?, ?)",
            (parent_id, kind, name, position),
        )
        cid = int(cur.lastrowid)
        # Default-Felder aus FIELD_SCHEMA anlegen, wenn keine props uebergeben wurden.
        if props is None:
            schema = FIELD_SCHEMA.get(kind, [])
            defaults = _DEFAULT_VALUES.get(kind, {})
            props = [
                (k, dt, defaults.get(k), ch)
                for (k, _label, dt, ch) in schema
            ]
        for pos, (key, dtype, value, choices) in enumerate(props):
            self._conn.execute(
                "INSERT OR REPLACE INTO component_props"
                "(component_id, key, dtype, value, choices, position) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (cid, key, dtype, value, choices, pos),
            )
        self._maybe_commit()
        return cid

    def set_prop(self, component_id: int, key: str, value: Optional[str]) -> None:
        self._conn.execute(
            "UPDATE component_props SET value = ? WHERE component_id = ? AND key = ?",
            (value, component_id, key),
        )
        self._maybe_commit()

    def rename_component(self, component_id: int, name: str) -> None:
        self._conn.execute(
            "UPDATE components SET name = ? WHERE id = ?", (name, component_id)
        )
        self._maybe_commit()

    def delete_component(self, component_id: int) -> None:
        """Loescht eine Komponente (samt aller Nachfahren via ON DELETE CASCADE)."""
        self._conn.execute("DELETE FROM components WHERE id = ?", (component_id,))
        self._maybe_commit()

    def count_siblings_of_kind(self, parent_id: Optional[int], kind: str) -> int:
        if parent_id is None:
            cur = self._conn.execute(
                "SELECT COUNT(*) FROM components WHERE parent_id IS NULL AND kind = ?",
                (kind,),
            )
        else:
            cur = self._conn.execute(
                "SELECT COUNT(*) FROM components WHERE parent_id = ? AND kind = ?",
                (parent_id, kind),
            )
        (n,) = cur.fetchone()
        return n

    def is_empty(self) -> bool:
        cur = self._conn.execute("SELECT COUNT(*) FROM components")
        (n,) = cur.fetchone()
        return n == 0

    # ------------------------------------------------------------------
    # BMZ <-> Netzteil Verknuepfung
    # ------------------------------------------------------------------
    def list_netzteile(self) -> List[Tuple[int, str]]:
        """Liefert (id, name) aller vorhandenen Netzteile."""
        cur = self._conn.execute(
            "SELECT id, name FROM components WHERE kind = 'netzteil' "
            "ORDER BY name"
        )
        return [(int(r[0]), r[1]) for r in cur.fetchall()]

    def get_linked_netzteil_id(self, bmz_id: int) -> Optional[int]:
        """Liefert die Netzteil-ID, die einer BMZ zugeordnet ist (oder None)."""
        cur = self._conn.execute(
            "SELECT value FROM component_props "
            "WHERE component_id = ? AND key = 'netzteil_id'",
            (bmz_id,),
        )
        row = cur.fetchone()
        if not row or not row[0]:
            return None
        try:
            nid = int(row[0])
        except (TypeError, ValueError):
            return None
        # Sicherstellen, dass das Netzteil tatsaechlich existiert.
        c2 = self._conn.execute(
            "SELECT 1 FROM components WHERE id = ? AND kind = 'netzteil'",
            (nid,),
        )
        return nid if c2.fetchone() else None

    # ------------------------------------------------------------------
    # Gruppen-Texte (zone_texts)
    # ------------------------------------------------------------------
    def get_bmz_for_component(self, component_id: int) -> Optional[int]:
        """Walks parent chain bis zur naechsten BMZ; liefert deren id oder None."""
        cid: Optional[int] = component_id
        # Maximaltiefe absichern, um Endlosschleifen bei korrupter DB zu vermeiden.
        for _ in range(64):
            if cid is None:
                return None
            row = self._conn.execute(
                "SELECT parent_id, kind FROM components WHERE id = ?", (cid,),
            ).fetchone()
            if not row:
                return None
            parent_id, kind = row
            if kind == 'bmz':
                return int(cid)
            cid = parent_id
        return None

    def get_zone_text(self, bmz_id: int, kind_class: str, nummer: int) -> Optional[str]:
        cur = self._conn.execute(
            "SELECT text FROM zone_texts WHERE bmz_id = ? AND kind_class = ? "
            "AND nummer = ?",
            (bmz_id, kind_class, nummer),
        )
        row = cur.fetchone()
        return row[0] if row else None

    def set_zone_text(
        self, bmz_id: int, kind_class: str, nummer: int, text: Optional[str]
    ) -> None:
        """Setzt/aktualisiert den Gruppentext zentral.

        Wirkt automatisch fuer alle Komponenten gleicher (bmz, kind_class,
        nummer), da der Text nur einmal gespeichert ist.
        """
        if text is None or text == '':
            self._conn.execute(
                "DELETE FROM zone_texts WHERE bmz_id = ? AND kind_class = ? "
                "AND nummer = ?",
                (bmz_id, kind_class, nummer),
            )
        else:
            self._conn.execute(
                "INSERT INTO zone_texts(bmz_id, kind_class, nummer, text) "
                "VALUES (?, ?, ?, ?) "
                "ON CONFLICT(bmz_id, kind_class, nummer) DO UPDATE "
                "SET text = excluded.text",
                (bmz_id, kind_class, nummer, text),
            )
        self._maybe_commit()

    def get_zone_text_for_component(self, component_id: int) -> Optional[str]:
        """Liefert gruppentext fuer einen melder/modul anhand BMZ + gruppennummer."""
        comp = self.get_component(component_id)
        if not comp:
            return None
        kind = comp[2]
        if kind not in ('melder', 'modul'):
            return None
        bmz_id = self.get_bmz_for_component(component_id)
        if bmz_id is None:
            return None
        nummer = self._read_int_prop(component_id, 'gruppennummer')
        if nummer is None:
            return None
        return self.get_zone_text(bmz_id, kind, nummer)

    def set_zone_text_for_component(
        self, component_id: int, text: Optional[str]
    ) -> bool:
        """Schreibt gruppentext zentral fuer die Gruppe der Komponente.

        Liefert True, wenn geschrieben wurde (BMZ + gruppennummer ermittelbar).
        """
        comp = self.get_component(component_id)
        if not comp:
            return False
        kind = comp[2]
        if kind not in ('melder', 'modul'):
            return False
        bmz_id = self.get_bmz_for_component(component_id)
        if bmz_id is None:
            return False
        nummer = self._read_int_prop(component_id, 'gruppennummer')
        if nummer is None:
            return False
        self.set_zone_text(bmz_id, kind, nummer, text)
        return True

    def _read_int_prop(self, component_id: int, key: str) -> Optional[int]:
        cur = self._conn.execute(
            "SELECT value FROM component_props "
            "WHERE component_id = ? AND key = ?",
            (component_id, key),
        )
        row = cur.fetchone()
        if not row or row[0] in (None, ''):
            return None
        try:
            return int(row[0])
        except (TypeError, ValueError):
            return None

    def get_linked_bmz_id(self, netzteil_id: int) -> Optional[int]:
        """Liefert die BMZ-ID, die ein Netzteil verlinkt (oder None)."""
        cur = self._conn.execute(
            "SELECT component_id FROM component_props "
            "WHERE key = 'netzteil_id' AND value = ?",
            (str(netzteil_id),),
        )
        row = cur.fetchone()
        if not row:
            return None
        bmz_id = int(row[0])
        c2 = self._conn.execute(
            "SELECT 1 FROM components WHERE id = ? AND kind = 'bmz'",
            (bmz_id,),
        )
        return bmz_id if c2.fetchone() else None

    # ------------------------------------------------------------------
    # Netzteil <-> Modul-Eingang Verknuepfung (alternativ zur BMZ-Bindung)
    # ------------------------------------------------------------------
    def list_modul_eingaenge(
        self,
    ) -> List[Tuple[int, Optional[int], Optional[int], str, str]]:
        """Liefert (id, gruppennummer, meldernummer, meldertext, modul_name)
        fuer alle Eingaenge, deren Parent ein ``modul`` ist.

        Sortiert nach Gruppen-/Meldernummer (None ans Ende), dann Modulname.
        """
        # 'meldertext' wird primaer vom Eingang genommen; faellt der Eintrag
        # leer/fehlend aus, wird der Meldertext des Parent-Moduls verwendet.
        cur = self._conn.execute(
            "SELECT e.id, "
            "  (SELECT value FROM component_props "
            "     WHERE component_id = e.id AND key = 'gruppennummer') AS gnr, "
            "  (SELECT value FROM component_props "
            "     WHERE component_id = e.id AND key = 'meldernummer') AS mnr, "
            "  COALESCE(NULLIF((SELECT value FROM component_props "
            "     WHERE component_id = e.id AND key = 'meldertext'), ''), "
            "    (SELECT value FROM component_props "
            "     WHERE component_id = m.id AND key = 'meldertext')) AS mt, "
            "  m.name "
            "FROM components e "
            "JOIN components m ON m.id = e.parent_id AND m.kind = 'modul' "
            "WHERE e.kind = 'eingang' "
            "ORDER BY m.name, e.position"
        )
        out: List[Tuple[int, Optional[int], Optional[int], str, str]] = []
        for r in cur.fetchall():
            try:
                gnr = int(r[1]) if r[1] not in (None, '') else None
            except (TypeError, ValueError):
                gnr = None
            try:
                mnr = int(r[2]) if r[2] not in (None, '') else None
            except (TypeError, ValueError):
                mnr = None
            mt = r[3] or ''
            mname = r[4] or ''
            out.append((int(r[0]), gnr, mnr, mt, mname))
        return out

    def get_linked_eingang_id(self, netzteil_id: int) -> Optional[int]:
        """Liefert die Eingang-ID, der ein Netzteil zugeordnet ist (oder None).

        Nur Eingaenge, deren Parent ein ``modul`` ist, gelten als gueltig.
        """
        cur = self._conn.execute(
            "SELECT value FROM component_props "
            "WHERE component_id = ? AND key = 'eingang_id'",
            (netzteil_id,),
        )
        row = cur.fetchone()
        if not row or not row[0]:
            return None
        try:
            eid = int(row[0])
        except (TypeError, ValueError):
            return None
        c2 = self._conn.execute(
            "SELECT 1 FROM components e "
            "JOIN components m ON m.id = e.parent_id AND m.kind = 'modul' "
            "WHERE e.id = ? AND e.kind = 'eingang'",
            (eid,),
        )
        return eid if c2.fetchone() else None

    def get_linked_netzteil_id_for_eingang(
        self, eingang_id: int
    ) -> Optional[int]:
        """Liefert die Netzteil-ID, die einem Modul-Eingang zugeordnet ist
        (oder None).
        """
        cur = self._conn.execute(
            "SELECT component_id FROM component_props "
            "WHERE key = 'eingang_id' AND value = ?",
            (str(eingang_id),),
        )
        row = cur.fetchone()
        if not row:
            return None
        nid = int(row[0])
        c2 = self._conn.execute(
            "SELECT 1 FROM components WHERE id = ? AND kind = 'netzteil'",
            (nid,),
        )
        return nid if c2.fetchone() else None


# ---------------------------------------------------------------------------
# Beispiel-Daten
# ---------------------------------------------------------------------------

def _props_with_values(kind: str, values: dict) -> List[Tuple[str, str, Optional[str], Optional[str]]]:
    """Helper: schemabasiertes Property-Tupel mit gefuellten Werten."""
    out: List[Tuple[str, str, Optional[str], Optional[str]]] = []
    for key, _label, dtype, choices in FIELD_SCHEMA.get(kind, []):
        v = values.get(key)
        out.append((key, dtype, None if v is None else str(v), choices))
    return out


def init_sample_database(path: Optional[str] = None, force: bool = False) -> str:
    """Erzeugt eine Beispiel-DB. Gibt den Pfad zurueck.

    Wenn die DB bereits Daten enthaelt und ``force`` False ist, wird sie
    unveraendert zurueckgegeben.
    """
    db = ComponentsDB(path)
    try:
        if not db.is_empty() and not force:
            return db.path
        if force:
            db._conn.execute('DELETE FROM component_props')
            db._conn.execute('DELETE FROM components')
            db._conn.commit()

        # ---- Netzteile ------------------------------------------------
        g_nt = db.add_component('group', 'Netzteile', position=0)
        nt_extra = db.add_component(
            'netzteil', 'Netzteil 1', parent_id=g_nt, position=0,
            props=_props_with_values('netzteil', {
                'anzahl_akkus': 2,
                'hersteller': 'FG',
                'typ': 'FG24204',
                'einbaudatum': '2022-05-12',
                'ruhestrom': '120 mA',
                'alarmstrom': '450 mA',
                'ladespannung': '27,3 V',
                'akkuspannung': '26,8 V',
                'spannung_10min': '24,1 V',
            }),
        )
        nt_bmz1 = db.add_component(
            'netzteil', 'Netzteil BMZ 1', parent_id=g_nt, position=1,
            props=_props_with_values('netzteil', {
                'anzahl_akkus': 2,
                'hersteller': 'Notifier',
                'typ': 'NF-PSU',
                'einbaudatum': '2023-09-01',
                'ruhestrom': '95 mA',
                'alarmstrom': '380 mA',
                'ladespannung': '27,4 V',
                'akkuspannung': '26,9 V',
                'spannung_10min': '24,5 V',
            }),
        )
        nt_bmz2 = db.add_component(
            'netzteil', 'Netzteil BMZ 2', parent_id=g_nt, position=2,
            props=_props_with_values('netzteil', {
                'anzahl_akkus': 2,
                'hersteller': 'Esser',
                'typ': 'IQ8-PSU',
                'einbaudatum': '2024-04-15',
                'ruhestrom': '110 mA',
                'alarmstrom': '420 mA',
                'ladespannung': '27,5 V',
                'akkuspannung': '27,0 V',
                'spannung_10min': '24,3 V',
            }),
        )
        # Variable wird beim Verlinken weiter unten genutzt; hier markieren.
        _ = nt_extra

        # ---- BMZ's ----------------------------------------------------
        g_bmz = db.add_component('group', "BMZ's", position=1)
        bmz1 = db.add_component(
            'bmz', 'BMZ 1', parent_id=g_bmz, position=0,
            props=_props_with_values('bmz', {
                'hersteller': 'Notifier',
                'modell': 'NF3000',
                'einbaudatum': '2023-09-01',
                'vernetzt': '1',
                'netzteil_id': nt_bmz1,
            }),
        )
        ring1 = db.add_component('ring', 'Ring 1', parent_id=bmz1, position=0,
                                 props=[])
        # Ring 1 -> Melder
        g_melder = db.add_component('group', 'Melder', parent_id=ring1, position=0)
        db.add_component(
            'melder', 'Melder 1', parent_id=g_melder, position=0,
            props=_props_with_values('melder', {
                'typ': 'OOH',
                'einbaudatum': '2023-09-01',
                'zuletzt_geprueft': '2026-03-15',
                'gruppennummer': 1,
                'meldernummer': 1,
            }),
        )
        db.add_component(
            'melder', 'Melder 2', parent_id=g_melder, position=1,
            props=_props_with_values('melder', {
                'typ': 'OOH',
                'einbaudatum': '2023-09-01',
                'zuletzt_geprueft': '2026-03-15',
                'gruppennummer': 1,
                'meldernummer': 2,
            }),
        )
        # Ring 1 -> Module (je ein Beispielmodul pro bekanntem Modul-Typ).
        g_modul = db.add_component('group', 'Module', parent_id=ring1, position=1)

        # M701: keine eigene Gruppen-/Meldernummer, ein Ausgang.
        m_m701 = db.add_component(
            'modul', 'Modul M701', parent_id=g_modul, position=0,
            props=_props_with_values('modul', {
                'typ': 'M701',
                'einbaudatum': '2023-09-01',
                'zuletzt_geprueft': '2026-03-15',
            }),
        )
        db.add_component(
            'ausgang', 'Ausgang 1', parent_id=m_m701, position=0,
            props=_props_with_values('ausgang', {
                'funktion': 'Ansteuerung RWA',
                'zuletzt_geprueft': '2026-03-15',
                'gruppennummer': 5,
                'meldernummer': 1,
            }),
        )

        # M710: keine eigene Gruppen-/Meldernummer, ein Eingang.
        m_m710 = db.add_component(
            'modul', 'Modul M710', parent_id=g_modul, position=1,
            props=_props_with_values('modul', {
                'typ': 'M710',
                'einbaudatum': '2023-09-01',
                'zuletzt_geprueft': '2026-03-15',
            }),
        )
        db.add_component(
            'eingang', 'Eingang 1', parent_id=m_m710, position=0,
            props=_props_with_values('eingang', {
                'funktion': 'Stoerung Klima',
                'zuletzt_geprueft': '2026-03-15',
                'gruppennummer': 6,
                'meldernummer': 1,
            }),
        )

        # M720: keine eigene Gruppen-/Meldernummer, zwei Eingaenge.
        m_m720 = db.add_component(
            'modul', 'Modul M720', parent_id=g_modul, position=2,
            props=_props_with_values('modul', {
                'typ': 'M720',
                'einbaudatum': '2023-09-01',
                'zuletzt_geprueft': '2026-03-15',
            }),
        )
        db.add_component(
            'eingang', 'Eingang 1', parent_id=m_m720, position=0,
            props=_props_with_values('eingang', {
                'funktion': 'Stoerung Lueftung',
                'zuletzt_geprueft': '2026-03-15',
                'gruppennummer': 7,
                'meldernummer': 1,
            }),
        )
        db.add_component(
            'eingang', 'Eingang 2', parent_id=m_m720, position=1,
            props=_props_with_values('eingang', {
                'funktion': 'Stoerung Heizung',
                'zuletzt_geprueft': '2026-03-15',
                'gruppennummer': 7,
                'meldernummer': 2,
            }),
        )

        # M721: keine eigene Gruppen-/Meldernummer, zwei Eingaenge + ein Ausgang.
        m_m721 = db.add_component(
            'modul', 'Modul M721', parent_id=g_modul, position=3,
            props=_props_with_values('modul', {
                'typ': 'M721',
                'einbaudatum': '2023-09-01',
                'zuletzt_geprueft': '2026-03-15',
            }),
        )
        db.add_component(
            'eingang', 'Eingang 1', parent_id=m_m721, position=0,
            props=_props_with_values('eingang', {
                'funktion': 'Tuerkontakt',
                'zuletzt_geprueft': '2026-03-15',
                'gruppennummer': 8,
                'meldernummer': 1,
            }),
        )
        db.add_component(
            'eingang', 'Eingang 2', parent_id=m_m721, position=1,
            props=_props_with_values('eingang', {
                'funktion': 'Sabotagekontakt',
                'zuletzt_geprueft': '2026-03-15',
                'gruppennummer': 8,
                'meldernummer': 2,
            }),
        )
        db.add_component(
            'ausgang', 'Ausgang 1', parent_id=m_m721, position=2,
            props=_props_with_values('ausgang', {
                'funktion': 'Ansteuerung Tuer',
                'zuletzt_geprueft': '2026-03-15',
                'gruppennummer': 8,
                'meldernummer': 3,
            }),
        )

        # eK 4/2: hat eigene Gruppen-/Meldernummer, vier Eingaenge + zwei Ausgaenge.
        m_ek = db.add_component(
            'modul', 'Modul eK 4/2', parent_id=g_modul, position=4,
            props=_props_with_values('modul', {
                'typ': 'eK 4/2',
                'einbaudatum': '2023-09-01',
                'zuletzt_geprueft': '2026-03-15',
                'gruppennummer': 9,
                'meldernummer': 1,
            }),
        )
        for i in range(4):
            db.add_component(
                'eingang', f'Eingang {i + 1}', parent_id=m_ek, position=i,
                props=_props_with_values('eingang', {
                    'funktion': f'Eingang {i + 1}',
                    'zuletzt_geprueft': '2026-03-15',
                    'gruppennummer': 9,
                    'meldernummer': i + 2,
                }),
            )
        for i in range(2):
            db.add_component(
                'ausgang', f'Ausgang {i + 1}', parent_id=m_ek, position=4 + i,
                props=_props_with_values('ausgang', {
                    'funktion': f'Ausgang {i + 1}',
                    'zuletzt_geprueft': '2026-03-15',
                    'gruppennummer': 9,
                    'meldernummer': 6 + i,
                }),
            )

        # ---- Weitere Ringe an BMZ 1 ----------------------------------
        def _populate_simple_ring(ring_id: int, group_no: int,
                                  melder_count: int,
                                  modul_specs: list[tuple[str, str]]) -> None:
            """Legt in einem Ring eine Melder-Gruppe (mit ``melder_count``
            Meldern) und eine Modul-Gruppe (mit den in ``modul_specs``
            angegebenen Modulen ``(typ, name)``) an.

            ``group_no`` wird als Gruppennummer fuer Melder/Eingaenge/
            Ausgaenge der ohne eigene Nummer ausgestatteten Module
            verwendet.
            """
            g_meld = db.add_component('group', 'Melder', parent_id=ring_id, position=0)
            for i in range(melder_count):
                db.add_component(
                    'melder', f'Melder {i + 1}', parent_id=g_meld, position=i,
                    props=_props_with_values('melder', {
                        'typ': 'OOH',
                        'einbaudatum': '2023-09-01',
                        'zuletzt_geprueft': '2026-03-15',
                        'gruppennummer': group_no,
                        'meldernummer': i + 1,
                    }),
                )
            if not modul_specs:
                return
            g_mod = db.add_component('group', 'Module', parent_id=ring_id, position=1)
            for mi, (mtyp, mname) in enumerate(modul_specs):
                spec_ = MODUL_TYPE_SPECS.get(mtyp, _DEFAULT_MODUL_SPEC)
                m_props = {
                    'typ': mtyp,
                    'einbaudatum': '2023-09-01',
                    'zuletzt_geprueft': '2026-03-15',
                }
                if spec_.get('has_own_number'):
                    m_props['gruppennummer'] = group_no + 10 + mi
                    m_props['meldernummer'] = 1
                m_id = db.add_component(
                    'modul', mname, parent_id=g_mod, position=mi,
                    props=_props_with_values('modul', m_props),
                )
                # Eingaenge
                for ei in range(int(spec_.get('max_inputs', 0))):
                    db.add_component(
                        'eingang', f'Eingang {ei + 1}',
                        parent_id=m_id, position=ei,
                        props=_props_with_values('eingang', {
                            'funktion': f'Eingang {ei + 1}',
                            'zuletzt_geprueft': '2026-03-15',
                            'gruppennummer': group_no + 20 + mi,
                            'meldernummer': ei + 1,
                        }),
                    )
                # Ausgaenge
                base = int(spec_.get('max_inputs', 0))
                for oi in range(int(spec_.get('max_outputs', 0))):
                    db.add_component(
                        'ausgang', f'Ausgang {oi + 1}',
                        parent_id=m_id, position=base + oi,
                        props=_props_with_values('ausgang', {
                            'funktion': f'Ausgang {oi + 1}',
                            'zuletzt_geprueft': '2026-03-15',
                            'gruppennummer': group_no + 20 + mi,
                            'meldernummer': base + oi + 1,
                        }),
                    )

        ring2 = db.add_component('ring', 'Ring 2', parent_id=bmz1, position=1, props=[])
        _populate_simple_ring(
            ring2, group_no=2, melder_count=4,
            modul_specs=[('M710', 'Modul 1'), ('M720', 'Modul 2')],
        )
        ring3 = db.add_component('ring', 'Ring 3', parent_id=bmz1, position=2, props=[])
        _populate_simple_ring(
            ring3, group_no=3, melder_count=6,
            modul_specs=[('M701', 'Modul 1'), ('eK 4/2', 'Modul 2')],
        )

        # ---- BMZ 2 ----------------------------------------------------
        bmz2 = db.add_component(
            'bmz', 'BMZ 2', parent_id=g_bmz, position=1,
            props=_props_with_values('bmz', {
                'hersteller': 'Esser',
                'modell': 'IQ8Control C',
                'einbaudatum': '2024-04-15',
                'vernetzt': '1',
                'netzteil_id': nt_bmz2,
            }),
        )
        bmz2_ring1 = db.add_component('ring', 'Ring 1', parent_id=bmz2, position=0, props=[])
        _populate_simple_ring(
            bmz2_ring1, group_no=11, melder_count=5,
            modul_specs=[('M721', 'Modul 1')],
        )
        bmz2_ring2 = db.add_component('ring', 'Ring 2', parent_id=bmz2, position=1, props=[])
        _populate_simple_ring(
            bmz2_ring2, group_no=12, melder_count=3,
            modul_specs=[('M710', 'Modul 1'), ('M701', 'Modul 2')],
        )

        # ---- Feuerwehr-Peripherie ------------------------------------
        g_fw = db.add_component('group', 'Feuerwehr-Peripherie', position=2)
        db.add_component(
            'hauptmelder', 'Hauptmelder', parent_id=g_fw, position=0,
            props=_props_with_values('hauptmelder', {
                'vorhanden': '1',
                'konzessionaer': 'Bosch',
                'min': 'FPI-510123',
                'kennwort': 'geheim',
            }),
        )
        db.add_component(
            'fibs', 'FIBS', parent_id=g_fw, position=1,
            props=_props_with_values('fibs', {
                'vorhanden': '1',
                'hersteller': 'Sysco',
                'modell': 'FIBS-2',
                'einbaudatum': '2023-09-01',
                'laufkartengroesse': 'A4',
            }),
        )
        db.add_component(
            'schluesseldepot', 'Schluesseldepot', parent_id=g_fw, position=2,
            props=_props_with_values('schluesseldepot', {
                'vorhanden': '1',
                'hersteller': 'Kruse',
                'modell': 'SD3',
                'einbaudatum': '2023-09-01',
            }),
        )
        db.add_component(
            'freischaltelement', 'Freischaltelement', parent_id=g_fw, position=3,
            props=_props_with_values('freischaltelement', {
                'vorhanden': '0',
                'hersteller': '',
                'modell': '',
                'einbaudatum': '',
            }),
        )

        return db.path
    finally:
        db.close()
