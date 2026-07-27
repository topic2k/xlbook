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
'schluesseldepot', 'freischaltelement', 'wachdienst', 'group'). 'group'
steht fuer reine Container-Knoten ohne eigene Eingabefelder ('Netzteile',
'BMZ's', 'Sonstiges', 'Melder', 'Module', 'Ring 1', ...).

`dtype` einer Property: 'text' | 'int' | 'float' | 'date' | 'bool' | 'choice'
| 'combobox' | 'multiline' | 'linienbelegung'. Bei 'choice' enthaelt
`choices` die durch '|' getrennten Optionen.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from typing import Any, Iterable, List, Optional, Tuple

from .. import logger
from .. import const

# ---------------------------------------------------------------------------
# Schema fuer die Eingabefelder pro Komponentenart
# ---------------------------------------------------------------------------

# (key, label, dtype, choices_or_None)
FieldDef = Tuple[str, str, str, Optional[str]]

MAINTENANCE_MODES = (const.MODE_WARTUNG, const.MODE_INSPEKTION)
MAINTENANCE_REQUIREMENTS = ('required', 'optional', 'readonly', 'hidden')
MAINTENANCE_AUTO_ACTIONS = ('check', 'set_today', 'copy_event_value')

DEFAULT_MAINTENANCE_RULES: tuple[tuple[str, str, str, str, Optional[str], Optional[str]], ...] = (
    (const.KIND_MELDER, const.KEY_ZULETZT_GEPRUEFT, const.MODE_WARTUNG, 'required', '*', 'feuer'),
    (const.KIND_MELDER, const.KEY_MELDERTEXT, const.MODE_WARTUNG, 'optional', None, None),
    (const.KIND_MELDER, const.KEY_ZULETZT_GEPRUEFT, const.MODE_INSPEKTION, 'required', '*', 'feuer'),
    (const.KIND_MODUL, const.KEY_ZULETZT_GEPRUEFT, const.MODE_WARTUNG, 'required', '*', 'feuer'),
    (const.KIND_MODUL, const.KEY_MELDERTEXT, const.MODE_WARTUNG, 'optional', None, None),
    (const.KIND_MODUL, const.KEY_ZULETZT_GEPRUEFT, const.MODE_INSPEKTION, 'required', '*', 'feuer'),
    (const.KIND_EINGANG, const.KEY_ZULETZT_GEPRUEFT, const.MODE_WARTUNG, 'required', '*', 'stoerung'),
    (const.KIND_EINGANG, const.KEY_FUNKTION, const.MODE_WARTUNG, 'optional', None, None),
    (const.KIND_AUSGANG, const.KEY_ZULETZT_GEPRUEFT, const.MODE_WARTUNG, 'required', '*', 'ansteuerung'),
    (const.KIND_AUSGANG, const.KEY_FUNKTION, const.MODE_WARTUNG, 'optional', None, None),
    (const.KIND_NETZTEIL, 'akku_datum', const.MODE_WARTUNG, 'required', None, None),
    (const.KIND_NETZTEIL, 'ruhestrom', const.MODE_WARTUNG, 'optional', None, None),
    (const.KIND_NETZTEIL, 'alarmstrom', const.MODE_WARTUNG, 'optional', None, None),
    (const.KIND_NETZTEIL, 'ladespannung', const.MODE_WARTUNG, 'required', None, None),
    (const.KIND_NETZTEIL, 'akkuspannung', const.MODE_WARTUNG, 'required', None, None),
    (const.KIND_NETZTEIL, 'spannung_10min', const.MODE_WARTUNG, 'required', None, None),
)

FIELD_SCHEMA: dict[str, List[FieldDef]] = {
    const.KIND_NETZTEIL: [
        (const.KEY_STANDORT, 'Standort', 'text', None),
        (const.KEY_HERSTELLER, 'Hersteller', 'text', None),
        (const.KEY_MODELL, 'Modell', 'text', None),
        (const.KEY_EINBAUDATUM, 'Einbau-Datum', 'date', None),
        ('sicherung', 'Sicherung', 'text', None),
        # Optionale Verknuepfung an einen Modul-Eingang (alternativ zur
        # BMZ-Bindung). Wird nur genutzt, wenn das Netzteil keiner BMZ
        # zugeordnet ist.
        ('eingang_id', 'verknüpft mit Modul-Eingang', 'ref_modul_eingang', None),
        ('anzahl_akkus', 'Anzahl Akkus', 'int', None),
        ('akku_hersteller', 'Akku-Hersteller', 'text', None),
        ('akku_typ', 'Akku-Typ', 'text', None),
        ('akku_datum', 'Akku-Datum', 'date', None),
        ('ruhestrom', 'Ruhestrom', 'text', None),
        ('alarmstrom', 'Alarmstrom', 'text', None),
        ('ladespannung', 'Ladespannung', 'text', None),
        ('akkuspannung', 'Akkuspannung', 'text', None),
        ('spannung_10min', 'Spannung nach 10 Minuten', 'text', None),
    ],
    const.KIND_BMZ: [
        (const.KEY_STANDORT, 'Standort', 'text', None),
        (const.KEY_HERSTELLER, 'Hersteller', 'text', None),
        (const.KEY_MODELL, 'Modell', 'text', None),
        (const.KEY_EINBAUDATUM, 'Einbau-Datum', 'date', None),
        ('sicherung', 'Sicherung', 'text', None),
        ('vernetzt', 'vernetzt', 'bool', None),
        ('netzteil_id', 'Netzteil', 'ref_netzteil', None),
    ],
    const.KIND_MELDER: [
        (const.KEY_TYP, 'Typ', 'text', None),
        (const.KEY_EINBAUDATUM, 'Einbau-Datum', 'date', None),
        (const.KEY_ZULETZT_GEPRUEFT, 'zuletzt geprueft am', 'date', None),
        (const.KEY_HARDWAREADRESSE, 'Hardware-Adresse', 'int', None),
        (const.KEY_GRUPPENNUMMER, 'Gruppennummer', 'int', None),
        # gruppentext wird zentral in 'zone_texts' verwaltet (siehe DB-Helper)
        # und im UI als virtuelles Feld gerendert; daher hier nicht im Schema.
        (const.KEY_MELDERNUMMER, 'Meldernummer', 'int', None),
        (const.KEY_MELDERTEXT, 'Meldertext', 'text', None),
    ],
    const.KIND_MODUL: [
        (const.KEY_TYP, 'Typ', 'text', None),
        (const.KEY_EINBAUDATUM, 'Einbau-Datum', 'date', None),
        (const.KEY_ZULETZT_GEPRUEFT, 'zuletzt geprueft am', 'date', None),
        (const.KEY_HARDWAREADRESSE, 'Hardware-Adresse', 'int', None),
        (const.KEY_GRUPPENNUMMER, 'Gruppennummer', 'int', None),
        # gruppentext wird zentral in 'zone_texts' verwaltet.
        (const.KEY_MELDERNUMMER, 'Meldernummer', 'int', None),
        (const.KEY_MELDERTEXT, 'Meldertext', 'text', None),
    ],
    const.KIND_EINGANG: [
        (const.KEY_FUNKTION, 'Funktion', 'text', None),
        (const.KEY_ZULETZT_GEPRUEFT, 'zuletzt geprueft am', 'date', None),
        (const.KEY_GRUPPENNUMMER, 'Gruppennummer', 'int', None),
        (const.KEY_MELDERNUMMER, 'Meldernummer', 'int', None),
    ],
    const.KIND_AUSGANG: [
        (const.KEY_FUNKTION, 'Funktion', 'text', None),
        (const.KEY_ZULETZT_GEPRUEFT, 'zuletzt geprueft am', 'date', None),
        (const.KEY_GRUPPENNUMMER, 'Gruppennummer', 'int', None),
        (const.KEY_MELDERNUMMER, 'Meldernummer', 'int', None),
    ],
    const.KIND_HAUPTMELDER: [
        (const.KEY_STANDORT, 'Standort', 'text', None),
        ('konzessionaer', 'Konzessionär', 'choice', 'Bosch|Siemens|Büttner'),
        ('min', 'MIN', 'text', None),
        ('kennwort', 'Kennwort', 'text', None),
    ],
    const.KIND_FIBS: [
        (const.KEY_STANDORT, 'Standort', 'text', None),
        (const.KEY_HERSTELLER, 'Hersteller', 'text', None),
        (const.KEY_MODELL, 'Modell', 'text', None),
        (const.KEY_EINBAUDATUM, 'Einbau-Datum', 'date', None),
        ('laufkartengroesse', 'Laufkartengroesse', 'choice', 'A4|A3'),
    ],
    const.KIND_SCHLUESSELDEPOT: [
        (const.KEY_STANDORT, 'Standort', 'text', None),
        (const.KEY_HERSTELLER, 'Hersteller', 'text', None),
        (const.KEY_MODELL, 'Modell', 'text', None),
        (const.KEY_EINBAUDATUM, 'Einbau-Datum', 'date', None),
    ],
    const.KIND_FREISCHALTELEMENT: [
        (const.KEY_STANDORT, 'Standort', 'text', None),
        (const.KEY_HERSTELLER, 'Hersteller', 'text', None),
        (const.KEY_MODELL, 'Modell', 'text', None),
        (const.KEY_EINBAUDATUM, 'Einbau-Datum', 'date', None),
    ],
    const.KIND_WACHDIENST: [
        ('name', 'Name', 'combobox', None),
        ('telefonnummer', 'Telefonnummer', 'combobox', None),
        ('ident_nr', 'Ident-Nr', 'text', None),
        ('kennwort', 'Kennwort', 'text', None),
        ('linienbelegung', 'Linienbelegung', 'linienbelegung', None),
        ('bemerkungen', 'Bemerkungen', 'multiline', None),
    ],
    # 'group' hat keine eigenen Felder
    const.KIND_GROUP: [],
}

# Default-Werte fuer einzelne Felder, die beim Anlegen einer neuen Komponente
# vorbelegt werden sollen.
_DEFAULT_VALUES: dict[str, dict[str, str]] = {
    const.KIND_MODUL: {
        const.KEY_TYP: 'M701',
    },
}

# Veraltete Schema-Schlüssel, die bei der Migration aus alten DBs entfernt
# werden duerfen. Pro `kind`.
_OBSOLETE_KEYS: dict[str, set[str]] = {
    const.KIND_MODUL: {'hat_eigene_nummer', const.KEY_GRUPPENTEXT},
    const.KIND_MELDER: {const.KEY_GRUPPENTEXT},
    const.KIND_HAUPTMELDER: {'vorhanden'},
    const.KIND_FIBS: {'vorhanden'},
    const.KIND_SCHLUESSELDEPOT: {'vorhanden'},
    const.KIND_FREISCHALTELEMENT: {'vorhanden'},
    # 'modul_id' am Netzteil wurde durch 'eingang_id' (Verknuepfung mit
    # Modul-Eingang statt Modul) ersetzt. 'typ' wurde in 'modell' umbenannt.
    const.KIND_NETZTEIL: {'modul_id', const.KEY_TYP},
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

_HERSTELLER_PRESETS: tuple[str, ...] = (
    'Esser',
    'FG',
    'Morley IAS',
    'Notifier',
    'Telenot',
)

_BMZ_MODELL_PRESETS: dict[str, tuple[str, ...]] = {
    'Esser': ('IQ8Control', 'FlexES Control', 'BMC-8000-C', 'BMC-8000-M'),
    'Morley IAS': ('ZX', 'DXc'),
    'Notifier': ('NF30', 'NF50', 'NF300', 'NF500', 'NF3000', 'NF5000'),
    'Telenot': ('complex', 'hiplex'),
}

_NETZTEIL_MODELL_PRESETS: dict[str, tuple[str, ...]] = {
    'Esser': ('IQ8-PSU',),
    'FG': ('FG24204',),
    'Notifier': ('NF-PSU',),
}

_MELDER_TYP_NF300_BIS_NF5000 = ('OPT', 'THERMO', 'SMT2', 'SMT3', 'SMT4', 'ION', 'MULTI', 'VIEW')
_MELDER_TYP_NF30_NF50 = ('Optisch', 'Thermo', 'Multi')
_MELDER_TYP_PRESETS: dict[tuple[str, str], tuple[str, ...]] = {
    ('Esser', 'IQ8Control'): ('IQ8Quad O', 'IQ8Quad OT', 'IQ8Quad O2T'),
    ('Notifier', 'NF30'): _MELDER_TYP_NF30_NF50,
    ('Notifier', 'NF50'): _MELDER_TYP_NF30_NF50,
    ('Notifier', 'NF300'): _MELDER_TYP_NF300_BIS_NF5000,
    ('Notifier', 'NF3000'): _MELDER_TYP_NF300_BIS_NF5000,
    ('Notifier', 'NF500'): _MELDER_TYP_NF300_BIS_NF5000,
    ('Notifier', 'NF5000'): _MELDER_TYP_NF300_BIS_NF5000,
}

_MODUL_TYP_NF300_BIS_NF5000 = ('BOOSTER', 'ZMX', 'AKUSTIK', 'AUX', 'DKM', 'Steuer', 'ÜBW')
_MODUL_TYP_PRESETS: dict[tuple[str, str], tuple[str, ...]] = {
    ('Esser', 'IQ8Control'): ('M701', 'M710', 'M720', 'M721', 'eK 4/2'),
    ('Notifier', 'NF300'): _MODUL_TYP_NF300_BIS_NF5000,
    ('Notifier', 'NF3000'): _MODUL_TYP_NF300_BIS_NF5000,
    ('Notifier', 'NF500'): _MODUL_TYP_NF300_BIS_NF5000,
    ('Notifier', 'NF5000'): _MODUL_TYP_NF300_BIS_NF5000,
}

_AKKU_TYP_PRESETS: dict[str, tuple[str, ...]] = {
    'Yuasa': ('NP7-12', 'NP12-12', 'NP17-12'),
    'Panasonic': ('LC-R127R2PG', 'LC-RA1212PG'),
    'Fiamm': ('FG20721', 'FG21202'),
}


def modul_type_spec(typ: Optional[str]) -> dict:
    """Liefert die Spezifikation fuer einen Modul-Typ.

    Bei unbekanntem oder leerem Typ wird ein permissiver Default
    zurueckgeliefert (eigene Nummer erlaubt, Ein-/Ausgaenge offen).
    """
    if not typ:
        return dict(_DEFAULT_MODUL_SPEC)
    return dict(MODUL_TYPE_SPECS.get(typ, _DEFAULT_MODUL_SPEC))


def _same_text(left: Optional[str], right: Optional[str]) -> bool:
    return (left or '').strip().casefold() == (right or '').strip().casefold()


def _unique_sorted(values: Iterable[str]) -> List[str]:
    result: List[str] = []
    seen: set[str] = set()
    for item in values:
        text = str(item or '').strip()
        if not text or text.casefold() in seen:
            continue
        seen.add(text.casefold())
        result.append(text)
    result.sort(key=str.casefold)
    return result


def _manufacturer_values(
    mapping: dict[str, tuple[str, ...]],
    hersteller: Optional[str],
) -> List[str]:
    if hersteller:
        for manufacturer, values in mapping.items():
            if _same_text(manufacturer, hersteller):
                return list(values)
        return []
    values: List[str] = []
    for items in mapping.values():
        values.extend(items)
    return values


def _panel_type_values(
    mapping: dict[tuple[str, str], tuple[str, ...]],
    hersteller: Optional[str],
    bmz_modell: Optional[str],
) -> List[str]:
    values: List[str] = []
    for (manufacturer, model), items in mapping.items():
        if hersteller and not _same_text(manufacturer, hersteller):
            continue
        if bmz_modell and not _same_text(model, bmz_modell):
            continue
        values.extend(items)
    return values


def component_preset_values(
    key: str,
    kind: Optional[str] = None,
    *,
    hersteller: Optional[str] = None,
    bmz_modell: Optional[str] = None,
) -> List[str]:
    """Liefert kontextabhaengige Vorgaben fuer freitextfaehige Comboboxen."""
    values: List[str] = []
    if key == const.KEY_HERSTELLER:
        values.extend(_HERSTELLER_PRESETS)
    elif key == const.KEY_MODELL:
        if kind == const.KIND_NETZTEIL:
            values.extend(_manufacturer_values(_NETZTEIL_MODELL_PRESETS, hersteller))
        elif kind == const.KIND_BMZ:
            values.extend(_manufacturer_values(_BMZ_MODELL_PRESETS, hersteller))
        else:
            values.extend(_manufacturer_values(_BMZ_MODELL_PRESETS, hersteller))
            values.extend(_manufacturer_values(_NETZTEIL_MODELL_PRESETS, hersteller))
    elif key == const.KEY_TYP:
        if kind == const.KIND_MELDER:
            values.extend(_panel_type_values(_MELDER_TYP_PRESETS, hersteller, bmz_modell))
        elif kind == const.KIND_MODUL:
            values.extend(_panel_type_values(_MODUL_TYP_PRESETS, hersteller, bmz_modell))
        else:
            values.extend(_panel_type_values(_MELDER_TYP_PRESETS, hersteller, bmz_modell))
            values.extend(_panel_type_values(_MODUL_TYP_PRESETS, hersteller, bmz_modell))
    elif key == 'akku_hersteller':
        values.extend(_AKKU_TYP_PRESETS.keys())
    elif key == 'akku_typ':
        values.extend(_manufacturer_values(_AKKU_TYP_PRESETS, hersteller))
    return _unique_sorted(values)

# Anzeigename pro `kind` (fuer den Tree).
KIND_LABEL: dict[str, str] = {
    const.KIND_GROUP: 'Gruppe',
    const.KIND_NETZTEIL: 'Netzteil',
    const.KIND_BMZ: 'BMZ',
    const.KIND_RING: 'Ring',
    const.KIND_MELDER: 'Melder',
    const.KIND_MODUL: 'Modul',
    const.KIND_EINGANG: 'Eingang',
    const.KIND_AUSGANG: 'Ausgang',
    const.KIND_HAUPTMELDER: 'Hauptmelder',
    const.KIND_FIBS: 'FIBS',
    const.KIND_SCHLUESSELDEPOT: 'Schlüsseldepot',
    const.KIND_FREISCHALTELEMENT: 'Freischaltelement',
    const.KIND_WACHDIENST: 'Wachdienst',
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

CREATE TABLE IF NOT EXISTS component_prop_history (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    component_id INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    key          TEXT NOT NULL,
    changed_at   TEXT NOT NULL,
    value        TEXT,
    source       TEXT
);

CREATE INDEX IF NOT EXISTS idx_prop_history_component_key
ON component_prop_history(component_id, key, changed_at DESC, id DESC);

CREATE TABLE IF NOT EXISTS maintenance_rules (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    kind         TEXT NOT NULL,
    key          TEXT NOT NULL,
    mode         TEXT NOT NULL,
    requirement  TEXT NOT NULL,
    auto_device  TEXT,
    auto_event   TEXT,
    UNIQUE(kind, key, mode)
);

CREATE TABLE IF NOT EXISTS maintenance_auto_rules (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    kind          TEXT NOT NULL,
    key           TEXT NOT NULL,
    mode          TEXT NOT NULL,
    device        TEXT NOT NULL,
    event_pattern TEXT NOT NULL,
    action        TEXT NOT NULL DEFAULT 'set_today',
    source_column TEXT,
    enabled       INTEGER NOT NULL DEFAULT 1,
    position      INTEGER NOT NULL DEFAULT 0,
    UNIQUE(kind, key, mode, device, event_pattern)
);

CREATE INDEX IF NOT EXISTS idx_maintenance_auto_rules_rule
ON maintenance_auto_rules(kind, key, mode, position, id);

CREATE TABLE IF NOT EXISTS maintenance_sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    mode        TEXT NOT NULL,
    status      TEXT NOT NULL,
    bmz_ids     TEXT NOT NULL,
    started_at  TEXT NOT NULL,
    stopped_at  TEXT,
    ended_at    TEXT
);

CREATE TABLE IF NOT EXISTS maintenance_field_state (
    session_id     INTEGER NOT NULL REFERENCES maintenance_sessions(id) ON DELETE CASCADE,
    component_id   INTEGER NOT NULL REFERENCES components(id) ON DELETE CASCADE,
    key            TEXT NOT NULL,
    previous_value TEXT,
    current_value  TEXT,
    checked        INTEGER NOT NULL DEFAULT 0,
    updated_at     TEXT NOT NULL,
    PRIMARY KEY(session_id, component_id, key)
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
        self._migrate_netzteil_typ_to_modell()
        self._migrate_maintenance_auto_rule_source_column()
        self._seed_default_maintenance_rules()
        self._migrate_legacy_maintenance_auto_rules()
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
                        if old_key == const.KEY_GRUPPENTEXT and kind in (const.KIND_MELDER, const.KIND_MODUL):
                            self._migrate_gruppentext_to_zone(cid, kind)
                        self._conn.execute(
                            "DELETE FROM component_props "
                            "WHERE component_id = ? AND key = ?",
                            (cid, old_key),
                        )
                if kind in (const.KIND_NETZTEIL, const.KIND_BMZ):
                    self._sync_prop_positions_to_schema(cid, schema)
        self._conn.commit()

    def _seed_default_maintenance_rules(self) -> None:
        """Legt eine bearbeitbare Startkonfiguration fuer Wartung/Inspektion an."""
        for kind, key, mode, requirement, auto_device, auto_event in DEFAULT_MAINTENANCE_RULES:
            self._conn.execute(
                "INSERT OR IGNORE INTO maintenance_rules"
                "(kind, key, mode, requirement, auto_device, auto_event) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (kind, key, mode, requirement, auto_device, auto_event),
            )

    def _migrate_maintenance_auto_rule_source_column(self) -> None:
        columns = {
            row[1]
            for row in self._conn.execute("PRAGMA table_info(maintenance_auto_rules)").fetchall()
        }
        if 'source_column' not in columns:
            self._conn.execute("ALTER TABLE maintenance_auto_rules ADD COLUMN source_column TEXT")
        self._conn.execute(
            "UPDATE maintenance_auto_rules "
            "SET action = 'set_today', source_column = NULL "
            "WHERE action = 'copy_event_value' "
            "AND (device = '*' OR source_column IS NULL OR TRIM(source_column) = '')",
        )
        self._conn.execute(
            "UPDATE maintenance_auto_rules SET source_column = NULL "
            "WHERE action != 'copy_event_value'",
        )

    def _migrate_legacy_maintenance_auto_rules(self) -> None:
        """Uebernimmt alte Einzel-Auto-Regeln in die Mehrfachregel-Tabelle."""
        rows = self._conn.execute(
            "SELECT kind, key, mode, auto_device, auto_event "
            "FROM maintenance_rules "
            "WHERE COALESCE(auto_device, '') <> '' OR COALESCE(auto_event, '') <> ''",
        ).fetchall()
        for kind, key, mode, auto_device, auto_event in rows:
            device = str(auto_device or '*').strip() or '*'
            event_pattern = str(auto_event or '').strip()
            if not event_pattern:
                continue
            self._conn.execute(
                "INSERT OR IGNORE INTO maintenance_auto_rules"
                "(kind, key, mode, device, event_pattern, action, enabled, position) "
                "VALUES (?, ?, ?, ?, ?, 'set_today', 1, 0)",
                (kind, key, mode, device, event_pattern),
            )

    def _sync_prop_positions_to_schema(
        self,
        component_id: int,
        schema: list[FieldDef],
    ) -> None:
        """Setzt Property-Positionen auf die aktuelle Schema-Reihenfolge."""
        for pos, (key, _label, _dtype, _choices) in enumerate(schema):
            self._conn.execute(
                "UPDATE component_props SET position = ? "
                "WHERE component_id = ? AND key = ?",
                (pos, component_id, key),
            )

    def _migrate_netzteil_typ_to_modell(self) -> None:
        """Migriert alte Netzteil-Property ``typ`` auf ``modell``."""
        rows = self._conn.execute(
            "SELECT p.component_id, p.value, p.position "
            "FROM component_props p "
            "JOIN components c ON c.id = p.component_id "
            "WHERE c.kind = 'netzteil' AND p.key = 'typ'",
        ).fetchall()
        for component_id, typ_value, typ_position in rows:
            existing = self._conn.execute(
                "SELECT value FROM component_props "
                "WHERE component_id = ? AND key = 'modell'",
                (component_id,),
            ).fetchone()
            if existing is None:
                self._conn.execute(
                    "INSERT INTO component_props"
                    "(component_id, key, dtype, value, choices, position) "
                    "VALUES (?, 'modell', 'text', ?, NULL, ?)",
                    (component_id, typ_value, typ_position),
                )
            elif existing[0] in (None, '') and typ_value not in (None, ''):
                self._conn.execute(
                    "UPDATE component_props SET value = ? "
                    "WHERE component_id = ? AND key = 'modell'",
                    (typ_value, component_id),
                )
            self._conn.execute(
                "DELETE FROM component_props "
                "WHERE component_id = ? AND key = 'typ'",
                (component_id,),
            )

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
            if k == const.KIND_BMZ:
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

    def list_prop_values(self, key: str) -> List[str]:
        """Liefert alle vorhandenen, nicht-leeren Werte eines Property-Keys."""
        cur = self._conn.execute(
            "SELECT DISTINCT value FROM component_props "
            "WHERE key = ? AND value IS NOT NULL AND TRIM(value) != '' "
            "ORDER BY lower(value), value",
            (key,),
        )
        return [str(row[0]) for row in cur.fetchall()]

    def get_component(self, component_id: int) -> Optional[Tuple[int, Optional[int], str, str, int]]:
        cur = self._conn.execute(
            "SELECT id, parent_id, kind, name, position FROM components WHERE id = ?",
            (component_id,),
        )
        row = cur.fetchone()
        return row if row else None

    def list_components(self, kind: Optional[str] = None) -> List[Tuple[int, Optional[int], str, str, int]]:
        """Liefert Komponenten optional nach Art gefiltert."""
        if kind is None:
            cur = self._conn.execute(
                "SELECT id, parent_id, kind, name, position FROM components "
                "ORDER BY kind, name, id",
            )
        else:
            cur = self._conn.execute(
                "SELECT id, parent_id, kind, name, position FROM components "
                "WHERE kind = ? ORDER BY name, id",
                (kind,),
            )
        return list(cur.fetchall())

    def get_prop_value(self, component_id: int, key: str) -> Optional[str]:
        cur = self._conn.execute(
            "SELECT value FROM component_props WHERE component_id = ? AND key = ?",
            (component_id, key),
        )
        row = cur.fetchone()
        return row[0] if row else None

    def list_field_history(
        self,
        component_id: int,
        key: str,
        limit: int = 12,
    ) -> List[Tuple[str, Optional[str], Optional[str]]]:
        cur = self._conn.execute(
            "SELECT changed_at, value, source FROM component_prop_history "
            "WHERE component_id = ? AND key = ? "
            "ORDER BY changed_at DESC, id DESC LIMIT ?",
            (component_id, key, int(limit)),
        )
        return list(cur.fetchall())

    def add_field_history(
        self,
        component_id: int,
        key: str,
        value: Optional[str],
        source: Optional[str] = None,
        changed_at: Optional[str] = None,
    ) -> None:
        self._conn.execute(
            "INSERT INTO component_prop_history(component_id, key, changed_at, value, source) "
            "VALUES (?, ?, ?, ?, ?)",
            (component_id, key, changed_at or datetime.now().isoformat(timespec='seconds'), value, source),
        )
        self._maybe_commit()

    def list_maintenance_rules(
        self,
        kind: Optional[str] = None,
        mode: Optional[str] = None,
    ) -> List[Tuple[str, str, str, str, Optional[str], Optional[str]]]:
        where: list[str] = []
        params: list[str] = []
        if kind is not None:
            where.append('kind = ?')
            params.append(kind)
        if mode is not None:
            where.append('mode = ?')
            params.append(mode)
        sql = (
            "SELECT kind, key, mode, requirement, auto_device, auto_event "
            "FROM maintenance_rules"
        )
        if where:
            sql += ' WHERE ' + ' AND '.join(where)
        sql += " ORDER BY kind, key, mode"
        cur = self._conn.execute(sql, tuple(params))
        return list(cur.fetchall())

    def get_maintenance_rule(
        self,
        kind: str,
        key: str,
        mode: str,
    ) -> Optional[Tuple[str, Optional[str], Optional[str]]]:
        cur = self._conn.execute(
            "SELECT requirement, auto_device, auto_event FROM maintenance_rules "
            "WHERE kind = ? AND key = ? AND mode = ?",
            (kind, key, mode),
        )
        row = cur.fetchone()
        return row if row else None

    def set_maintenance_rule(
        self,
        kind: str,
        key: str,
        mode: str,
        requirement: str,
        auto_device: Optional[str] = None,
        auto_event: Optional[str] = None,
    ) -> None:
        if mode not in MAINTENANCE_MODES:
            raise ValueError(f'Ungueltiger Wartungsmodus: {mode}')
        if requirement not in MAINTENANCE_REQUIREMENTS:
            raise ValueError(f'Ungueltige Feldregel: {requirement}')
        self._conn.execute(
            "INSERT INTO maintenance_rules(kind, key, mode, requirement, auto_device, auto_event) "
            "VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(kind, key, mode) DO UPDATE SET "
            "requirement = excluded.requirement, "
            "auto_device = excluded.auto_device, "
            "auto_event = excluded.auto_event",
            (kind, key, mode, requirement, auto_device, auto_event),
        )
        if auto_device or auto_event:
            device = str(auto_device or '*').strip() or '*'
            event_pattern = str(auto_event or '').strip()
            if event_pattern:
                self._conn.execute(
                    "INSERT OR IGNORE INTO maintenance_auto_rules"
                    "(kind, key, mode, device, event_pattern, action, enabled, position) "
                    "VALUES (?, ?, ?, ?, ?, 'set_today', 1, 0)",
                    (kind, key, mode, device, event_pattern),
                )
        self._maybe_commit()

    def list_maintenance_auto_rules(
        self,
        kind: str,
        key: str,
        mode: str,
    ) -> List[Tuple[int, str, str, str, str, bool, int]]:
        cur = self._conn.execute(
            "SELECT id, device, event_pattern, action, source_column, enabled, position "
            "FROM maintenance_auto_rules "
            "WHERE kind = ? AND key = ? AND mode = ? "
            "ORDER BY position, id",
            (kind, key, mode),
        )
        return [
            (
                int(rule_id),
                device or '',
                event_pattern or '',
                action or 'set_today',
                source_column or '',
                bool(enabled),
                int(position or 0),
            )
            for rule_id, device, event_pattern, action, source_column, enabled, position in cur.fetchall()
        ]

    def set_maintenance_auto_rules(
        self,
        kind: str,
        key: str,
        mode: str,
        rules: Iterable[dict[str, Any] | tuple],
    ) -> None:
        if mode not in MAINTENANCE_MODES:
            raise ValueError(f'Ungueltiger Wartungsmodus: {mode}')
        self._conn.execute(
            "DELETE FROM maintenance_auto_rules WHERE kind = ? AND key = ? AND mode = ?",
            (kind, key, mode),
        )
        for position, rule in enumerate(rules):
            if isinstance(rule, dict):
                device = str(rule.get('device') or '').strip()
                event_pattern = str(
                    rule.get('event_pattern') or rule.get('auto_event') or '',
                ).strip()
                action = str(rule.get('action') or 'set_today').strip()
                source_column = str(rule.get('source_column') or '').strip()
                enabled = bool(rule.get('enabled', True))
            else:
                values = list(rule)
                device = str(values[0] if len(values) > 0 and values[0] is not None else '').strip()
                event_pattern = str(values[1] if len(values) > 1 and values[1] is not None else '').strip()
                action = str(values[2] if len(values) > 2 and values[2] is not None else 'set_today').strip()
                if len(values) > 4:
                    source_column = str(values[3] if values[3] is not None else '').strip()
                    enabled = bool(values[4])
                else:
                    source_column = ''
                    enabled = bool(values[3]) if len(values) > 3 else True
            if not device or not event_pattern:
                continue
            if action not in MAINTENANCE_AUTO_ACTIONS:
                action = 'set_today'
            if action == 'copy_event_value':
                if device == '*' or not source_column:
                    action = 'set_today'
                    source_column = ''
            else:
                source_column = ''
            self._conn.execute(
                "INSERT OR IGNORE INTO maintenance_auto_rules"
                "(kind, key, mode, device, event_pattern, action, source_column, enabled, position) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    kind, key, mode, device, event_pattern, action, source_column,
                    1 if enabled else 0, position,
                ),
            )
        self._maybe_commit()

    def start_maintenance_session(self, mode: str, bmz_ids: Iterable[int]) -> int:
        """Startet eine Sitzung und leert regelbasierte Felder im Arbeitsbestand."""
        if mode not in MAINTENANCE_MODES:
            raise ValueError(f'Ungueltiger Wartungsmodus: {mode}')
        bmz_list = [int(bid) for bid in bmz_ids]
        now = datetime.now().isoformat(timespec='seconds')
        cur = self._conn.execute(
            "INSERT INTO maintenance_sessions(mode, status, bmz_ids, started_at) "
            "VALUES (?, 'running', ?, ?)",
            (mode, json.dumps(bmz_list), now),
        )
        session_id = int(cur.lastrowid)
        for component_id in self._component_ids_for_bmz_scope(bmz_list):
            comp = self.get_component(component_id)
            if not comp:
                continue
            kind = comp[2]
            for key, _dtype, value, _choices, _pos in self.get_props(component_id):
                rule = self.get_maintenance_rule(kind, key, mode)
                if not rule:
                    continue
                requirement, _auto_device, _auto_event = rule
                if requirement == 'hidden':
                    continue
                checked = 0
                self._conn.execute(
                    "INSERT OR REPLACE INTO maintenance_field_state"
                    "(session_id, component_id, key, previous_value, current_value, checked, updated_at) "
                    "VALUES (?, ?, ?, ?, '', ?, ?)",
                    (session_id, component_id, key, value, checked, now),
                )
                self._conn.execute(
                    "UPDATE component_props SET value = '' WHERE component_id = ? AND key = ?",
                    (component_id, key),
                )
        # Wartungs-/Inspektionssitzungen muessen ueber Connection-Grenzen hinweg
        # sofort sichtbar sein (z.B. damit MaintenanceAdminPage in einer anderen
        # SQLite-Verbindung den Admin-Lock korrekt setzen kann). Deshalb hier
        # unabhaengig vom Autocommit-Modus explizit committen.
        self._conn.commit()
        return session_id

    def find_maintenance_session(self, statuses: Iterable[str] = ('running', 'paused')) -> Optional[Tuple[int, str, str, List[int]]]:
        placeholders = ','.join('?' for _ in statuses)
        cur = self._conn.execute(
            "SELECT id, mode, status, bmz_ids FROM maintenance_sessions "
            f"WHERE status IN ({placeholders}) ORDER BY id DESC LIMIT 1",
            tuple(statuses),
        )
        row = cur.fetchone()
        if not row:
            return None
        sid, mode, status, bmz_json = row
        try:
            bmz_ids = [int(v) for v in json.loads(bmz_json or '[]')]
        except Exception:
            bmz_ids = []
        return int(sid), mode, status, bmz_ids

    def set_maintenance_session_status(self, session_id: int, status: str) -> None:
        if status == 'paused':
            self._conn.execute(
                "UPDATE maintenance_sessions SET status = ?, stopped_at = ? WHERE id = ?",
                (status, datetime.now().isoformat(timespec='seconds'), session_id),
            )
        elif status == 'running':
            self._conn.execute(
                "UPDATE maintenance_sessions SET status = ?, stopped_at = NULL WHERE id = ?",
                (status, session_id),
            )
        else:
            self._conn.execute(
                "UPDATE maintenance_sessions SET status = ? WHERE id = ?",
                (status, session_id),
            )
        # Status-Wechsel (running/paused/finished) muss connection-uebergreifend
        # sofort sichtbar sein, damit der Admin-Lock korrekt greift.
        self._conn.commit()

    def get_maintenance_field_state(
        self,
        session_id: int,
        component_id: int,
        key: str,
    ) -> Optional[Tuple[Optional[str], Optional[str], bool]]:
        cur = self._conn.execute(
            "SELECT previous_value, current_value, checked FROM maintenance_field_state "
            "WHERE session_id = ? AND component_id = ? AND key = ?",
            (session_id, component_id, key),
        )
        row = cur.fetchone()
        if not row:
            return None
        return row[0], row[1], bool(row[2])

    def set_maintenance_field_state(
        self,
        session_id: int,
        component_id: int,
        key: str,
        current_value: Optional[str],
        checked: bool,
    ) -> None:
        self._conn.execute(
            "UPDATE maintenance_field_state SET current_value = ?, checked = ?, updated_at = ? "
            "WHERE session_id = ? AND component_id = ? AND key = ?",
            (
                current_value,
                1 if checked else 0,
                datetime.now().isoformat(timespec='seconds'),
                session_id,
                component_id,
                key,
            ),
        )
        self._maybe_commit()

    def maintenance_component_progress(
        self,
        session_id: int,
        component_id: int,
        mode: str,
    ) -> Tuple[int, int, bool]:
        comp = self.get_component(component_id)
        if not comp:
            return 0, 0, False
        required = 0
        checked = 0
        has_any_rule = False
        for key, _dtype, _value, _choices, _pos in self.get_props(component_id):
            rule = self.get_maintenance_rule(comp[2], key, mode)
            if not rule:
                continue
            requirement, _auto_device, _auto_event = rule
            if requirement == 'hidden':
                continue
            if requirement in ('required', 'optional'):
                has_any_rule = True
            if requirement != 'required':
                continue
            required += 1
            state = self.get_maintenance_field_state(session_id, component_id, key)
            if state and state[2]:
                checked += 1
        return required, checked, has_any_rule

    def can_finish_maintenance_session(self, session_id: int) -> bool:
        session = self._conn.execute(
            "SELECT mode, bmz_ids FROM maintenance_sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
        if not session:
            return False
        mode, bmz_json = session
        try:
            bmz_ids = [int(v) for v in json.loads(bmz_json or '[]')]
        except Exception:
            bmz_ids = []
        for component_id in self._component_ids_for_bmz_scope(bmz_ids):
            required, checked, _has_any_rule = self.maintenance_component_progress(session_id, component_id, mode)
            if required and checked < required:
                return False
        return True

    def finish_maintenance_session(self, session_id: int) -> None:
        if not self.can_finish_maintenance_session(session_id):
            raise ValueError('Wartung/Inspektion kann erst beendet werden, wenn alle Pflichtfelder abgehakt sind.')
        now = datetime.now().isoformat(timespec='seconds')
        rows = self._conn.execute(
            "SELECT component_id, key, previous_value, current_value FROM maintenance_field_state "
            "WHERE session_id = ?",
            (session_id,),
        ).fetchall()
        for component_id, key, previous_value, current_value in rows:
            self._conn.execute(
                "INSERT INTO component_prop_history(component_id, key, changed_at, value, source) "
                "VALUES (?, ?, ?, ?, 'maintenance')",
                (component_id, key, now, previous_value),
            )
            self._conn.execute(
                "UPDATE component_props SET value = ? WHERE component_id = ? AND key = ?",
                (current_value, component_id, key),
            )
        self._conn.execute(
            "UPDATE maintenance_sessions SET status = 'finished', ended_at = ? WHERE id = ?",
            (now, session_id),
        )
        # Wartungsabschluss muss connection-uebergreifend sofort sichtbar sein,
        # damit MaintenanceAdminPage den Lock nach Beenden zuverlaessig loest
        # und keine zweite Connection beim Schreiben einen 'database is locked'
        # Fehler bekommt (der den Admin-Lock erneut aktivieren wuerde).
        self._conn.commit()

    def build_maintenance_checklist_payload(
        self,
        session_id: int,
        history_limit: int = 4,
    ) -> dict[str, Any]:
        """Erzeugt das lokale Upload-Payload fuer eine abgeschlossene Checkliste."""
        row = self._conn.execute(
            "SELECT id, mode, status, bmz_ids, started_at, stopped_at, ended_at "
            "FROM maintenance_sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
        if not row:
            raise ValueError(f'Unbekannte Wartungs-/Inspektionssitzung: {session_id}')
        sid, mode, status, bmz_json, started_at, stopped_at, ended_at = row
        try:
            bmz_ids = [int(v) for v in json.loads(bmz_json or '[]')]
        except Exception:
            bmz_ids = []
        label_by_kind_key = {
            (kind, key): label
            for kind, fields in FIELD_SCHEMA.items()
            for key, label, _dtype, _choices in fields
        }
        state_rows = self._conn.execute(
            "SELECT component_id, key, previous_value, current_value, checked, updated_at "
            "FROM maintenance_field_state WHERE session_id = ? "
            "ORDER BY component_id, key",
            (session_id,),
        ).fetchall()
        state_by_component: dict[int, list[tuple[str, Optional[str], Optional[str], bool, str]]] = {}
        for component_id, key, previous_value, current_value, checked, updated_at in state_rows:
            state_by_component.setdefault(int(component_id), []).append(
                (key, previous_value, current_value, bool(checked), updated_at),
            )
        component_payload: list[dict[str, Any]] = []
        checklist_payload: list[dict[str, Any]] = []
        for component_id in self._component_ids_for_bmz_scope(bmz_ids):
            comp = self.get_component(component_id)
            if not comp:
                continue
            cid, parent_id, kind, name, position = comp
            props = self.get_props(cid)
            component_payload.append({
                'id': cid,
                'parent_id': parent_id,
                'kind': kind,
                'name': name,
                'position': position,
                'props': [
                    {
                        'key': key,
                        'label': label_by_kind_key.get((kind, key), key),
                        'dtype': dtype,
                        'value': value,
                        'choices': choices,
                        'position': prop_position,
                    }
                    for key, dtype, value, choices, prop_position in props
                ],
            })
            for key, previous_value, current_value, checked, updated_at in state_by_component.get(cid, []):
                rule = self.get_maintenance_rule(kind, key, mode)
                requirement, _auto_device, _auto_event = rule or ('readonly', None, None)
                auto_rules = [
                    {
                        'id': rule_id,
                        'device': device,
                        'event_pattern': event_pattern,
                        'action': action,
                        'source_column': source_column,
                        'enabled': enabled,
                        'position': rule_position,
                    }
                    for rule_id, device, event_pattern, action, source_column, enabled, rule_position
                    in self.list_maintenance_auto_rules(kind, key, mode)
                ]
                checklist_payload.append({
                    'component_id': cid,
                    'kind': kind,
                    'key': key,
                    'label': label_by_kind_key.get((kind, key), key),
                    'requirement': requirement,
                    'previous_value': previous_value,
                    'current_value': current_value,
                    'checked': checked,
                    'updated_at': updated_at,
                    'auto_rules': auto_rules,
                    'history': [
                        {'changed_at': changed_at, 'value': value, 'source': source}
                        for changed_at, value, source in self.list_field_history(cid, key, history_limit)
                    ],
                })
        return {
            'schema_version': 1,
            'session': {
                'id': int(sid),
                'mode': mode,
                'status': status,
                'bmz_ids': bmz_ids,
                'started_at': started_at,
                'stopped_at': stopped_at,
                'ended_at': ended_at,
            },
            'components': component_payload,
            'checklist': checklist_payload,
        }

    def list_unchecked_detectors(
        self,
        session_id: int,
    ) -> List[Tuple[int, str, Optional[str], Optional[str], Optional[str]]]:
        """Melder/Module mit nicht abgehaktem Feld ``zuletzt_geprueft``."""
        cur = self._conn.execute(
            "SELECT c.id, c.name, g.value, m.value, t.value "
            "FROM components c "
            "JOIN maintenance_field_state s ON s.component_id = c.id "
            "LEFT JOIN component_props g ON g.component_id = c.id AND g.key = 'gruppennummer' "
            "LEFT JOIN component_props m ON m.component_id = c.id AND m.key = 'meldernummer' "
            "LEFT JOIN component_props t ON t.component_id = c.id AND t.key = 'meldertext' "
            "WHERE s.session_id = ? AND c.kind IN ('melder', 'modul') "
            "AND s.key = 'zuletzt_geprueft' AND s.checked = 0 "
            "ORDER BY CAST(g.value AS INTEGER), CAST(m.value AS INTEGER), c.name",
            (session_id,),
        )
        return list(cur.fetchall())

    def _component_ids_for_bmz_scope(self, bmz_ids: Iterable[int]) -> List[int]:
        bmz_set = {int(bid) for bid in bmz_ids}
        if not bmz_set:
            return [int(row[0]) for row in self._conn.execute("SELECT id FROM components")]
        result: list[int] = []
        for cid, _parent_id, _kind, _name, _pos in self.list_components():
            if int(cid) in bmz_set or self.get_bmz_for_component(int(cid)) in bmz_set:
                result.append(int(cid))
        return result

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
        if kind == const.KIND_BMZ:
            self.sync_linked_netzteil_from_bmz(cid)
        self._maybe_commit()
        return cid

    def set_prop(self, component_id: int, key: str, value: Optional[str]) -> None:
        self._conn.execute(
            "UPDATE component_props SET value = ? WHERE component_id = ? AND key = ?",
            (value, component_id, key),
        )
        if key in (const.KEY_HERSTELLER, const.KEY_MODELL, const.KEY_EINBAUDATUM, 'sicherung', 'netzteil_id'):
            kind = self._conn.execute(
                "SELECT kind FROM components WHERE id = ?",
                (component_id,),
            ).fetchone()
            if kind and kind[0] == const.KIND_BMZ:
                self.sync_linked_netzteil_from_bmz(component_id)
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

    def sync_linked_netzteil_from_bmz(self, bmz_id: int) -> None:
        """Uebernimmt BMZ-Stammdaten in ihr Netzteil."""
        nt_id = self.get_linked_netzteil_id(bmz_id)
        if nt_id is None:
            return
        props = {
            key: value
            for key, _dtype, value, _choices, _pos in self.get_props(bmz_id)
        }
        for key in (const.KEY_HERSTELLER, const.KEY_MODELL, const.KEY_EINBAUDATUM, 'sicherung'):
            self._conn.execute(
                "UPDATE component_props SET value = ? "
                "WHERE component_id = ? AND key = ?",
                (props.get(key, ''), nt_id, key),
            )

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
            if kind == const.KIND_BMZ:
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
        if kind not in (const.KIND_MELDER, const.KIND_MODUL):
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
        if kind not in (const.KIND_MELDER, const.KIND_MODUL):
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
        g_nt = db.add_component(const.KIND_GROUP, 'Netzteile', position=0)
        nt_extra = db.add_component(
            const.KIND_NETZTEIL, 'Netzteil 1', parent_id=g_nt, position=0,
            props=_props_with_values(const.KIND_NETZTEIL, {
                const.KEY_STANDORT: 'Technikraum UG',
                const.KEY_HERSTELLER: 'FG',
                const.KEY_MODELL: 'FG24204',
                const.KEY_EINBAUDATUM: '2022-05-12',
                'sicherung': 'UV-UG/F12',
                'anzahl_akkus': 2,
                'akku_hersteller': 'Yuasa',
                'akku_typ': 'NP12-12',
                'akku_datum': '2025-02-10',
                'ruhestrom': '120 mA',
                'alarmstrom': '450 mA',
                'ladespannung': '27,3 V',
                'akkuspannung': '26,8 V',
                'spannung_10min': '24,1 V',
            }),
        )
        nt_bmz1 = db.add_component(
            const.KIND_NETZTEIL, 'Netzteil BMZ 1', parent_id=g_nt, position=1,
            props=_props_with_values(const.KIND_NETZTEIL, {
                const.KEY_STANDORT: 'BMZ-Raum EG',
                const.KEY_HERSTELLER: 'Notifier',
                const.KEY_MODELL: 'NF-PSU',
                const.KEY_EINBAUDATUM: '2023-09-01',
                'sicherung': 'UV-EG/F3',
                'anzahl_akkus': 2,
                'akku_hersteller': 'Yuasa',
                'akku_typ': 'NP17-12',
                'akku_datum': '2025-01-20',
                'ruhestrom': '95 mA',
                'alarmstrom': '380 mA',
                'ladespannung': '27,4 V',
                'akkuspannung': '26,9 V',
                'spannung_10min': '24,5 V',
            }),
        )
        nt_bmz2 = db.add_component(
            const.KIND_NETZTEIL, 'Netzteil BMZ 2', parent_id=g_nt, position=2,
            props=_props_with_values(const.KIND_NETZTEIL, {
                const.KEY_STANDORT: 'BMZ-Raum 1. OG',
                const.KEY_HERSTELLER: 'Esser',
                const.KEY_MODELL: 'IQ8-PSU',
                const.KEY_EINBAUDATUM: '2024-04-15',
                'sicherung': 'UV-OG/F7',
                'anzahl_akkus': 2,
                'akku_hersteller': 'Panasonic',
                'akku_typ': 'LC-R127R2PG',
                'akku_datum': '2025-03-05',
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
        g_bmz = db.add_component(const.KIND_GROUP, "BMZ's", position=1)
        bmz1 = db.add_component(
            const.KIND_BMZ, 'BMZ 1', parent_id=g_bmz, position=0,
            props=_props_with_values(const.KIND_BMZ, {
                const.KEY_STANDORT: 'BMZ-Raum EG',
                const.KEY_HERSTELLER: 'Notifier',
                const.KEY_MODELL: 'NF3000',
                const.KEY_EINBAUDATUM: '2023-09-01',
                'sicherung': 'UV-EG/F3',
                'vernetzt': '1',
                'netzteil_id': nt_bmz1,
            }),
        )
        ring1 = db.add_component(const.KIND_RING, 'Ring 1', parent_id=bmz1, position=0,
                                 props=[])
        # Ring 1 -> Melder
        g_melder = db.add_component(const.KIND_GROUP, 'Melder', parent_id=ring1, position=0)
        db.add_component(
            const.KIND_MELDER, 'Melder 1', parent_id=g_melder, position=0,
            props=_props_with_values(const.KIND_MELDER, {
                const.KEY_TYP: 'OOH',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 1,
                const.KEY_GRUPPENNUMMER: 1,
                const.KEY_MELDERNUMMER: 1,
                const.KEY_MELDERTEXT: 'Foyer EG',
            }),
        )
        db.add_component(
            const.KIND_MELDER, 'Melder 2', parent_id=g_melder, position=1,
            props=_props_with_values(const.KIND_MELDER, {
                const.KEY_TYP: 'OOH',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 2,
                const.KEY_GRUPPENNUMMER: 1,
                const.KEY_MELDERNUMMER: 2,
                const.KEY_MELDERTEXT: 'Flur EG',
            }),
        )
        db.set_zone_text(bmz1, const.KIND_MELDER, 1, 'Foyer / Flur EG')
        # Ring 1 -> Module (je ein Beispielmodul pro bekanntem Modul-Typ).
        g_modul = db.add_component(const.KIND_GROUP, 'Module', parent_id=ring1, position=1)

        # M701: keine eigene Gruppen-/Meldernummer, ein Ausgang.
        m_m701 = db.add_component(
            const.KIND_MODUL, 'Modul M701', parent_id=g_modul, position=0,
            props=_props_with_values(const.KIND_MODUL, {
                const.KEY_TYP: 'M701',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 11,
                const.KEY_MELDERTEXT: 'RWA-Ausgang',
            }),
        )
        db.add_component(
            const.KIND_AUSGANG, 'Ausgang 1', parent_id=m_m701, position=0,
            props=_props_with_values(const.KIND_AUSGANG, {
                const.KEY_FUNKTION: 'Ansteuerung RWA',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 5,
                const.KEY_MELDERNUMMER: 1,
            }),
        )

        # M710: keine eigene Gruppen-/Meldernummer, ein Eingang.
        m_m710 = db.add_component(
            const.KIND_MODUL, 'Modul M710', parent_id=g_modul, position=1,
            props=_props_with_values(const.KIND_MODUL, {
                const.KEY_TYP: 'M710',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 12,
                const.KEY_MELDERTEXT: 'Netzteil-Störmeldung',
            }),
        )
        m_m710_eingang = db.add_component(
            const.KIND_EINGANG, 'Eingang 1', parent_id=m_m710, position=0,
            props=_props_with_values(const.KIND_EINGANG, {
                const.KEY_FUNKTION: 'Stoerung Netzteil 1',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 6,
                const.KEY_MELDERNUMMER: 1,
            }),
        )
        db.set_prop(nt_extra, 'eingang_id', str(m_m710_eingang))

        # M720: keine eigene Gruppen-/Meldernummer, zwei Eingaenge.
        m_m720 = db.add_component(
            const.KIND_MODUL, 'Modul M720', parent_id=g_modul, position=2,
            props=_props_with_values(const.KIND_MODUL, {
                const.KEY_TYP: 'M720',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 13,
                const.KEY_MELDERTEXT: 'Technik-Störungen',
            }),
        )
        db.add_component(
            const.KIND_EINGANG, 'Eingang 1', parent_id=m_m720, position=0,
            props=_props_with_values(const.KIND_EINGANG, {
                const.KEY_FUNKTION: 'Stoerung Lueftung',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 7,
                const.KEY_MELDERNUMMER: 1,
            }),
        )
        db.add_component(
            const.KIND_EINGANG, 'Eingang 2', parent_id=m_m720, position=1,
            props=_props_with_values(const.KIND_EINGANG, {
                const.KEY_FUNKTION: 'Stoerung Heizung',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 7,
                const.KEY_MELDERNUMMER: 2,
            }),
        )

        # M721: keine eigene Gruppen-/Meldernummer, zwei Eingaenge + ein Ausgang.
        m_m721 = db.add_component(
            const.KIND_MODUL, 'Modul M721', parent_id=g_modul, position=3,
            props=_props_with_values(const.KIND_MODUL, {
                const.KEY_TYP: 'M721',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 14,
                const.KEY_MELDERTEXT: 'Türsteuerung',
            }),
        )
        db.add_component(
            const.KIND_EINGANG, 'Eingang 1', parent_id=m_m721, position=0,
            props=_props_with_values(const.KIND_EINGANG, {
                const.KEY_FUNKTION: 'Tuerkontakt',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 8,
                const.KEY_MELDERNUMMER: 1,
            }),
        )
        db.add_component(
            const.KIND_EINGANG, 'Eingang 2', parent_id=m_m721, position=1,
            props=_props_with_values(const.KIND_EINGANG, {
                const.KEY_FUNKTION: 'Sabotagekontakt',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 8,
                const.KEY_MELDERNUMMER: 2,
            }),
        )
        db.add_component(
            const.KIND_AUSGANG, 'Ausgang 1', parent_id=m_m721, position=2,
            props=_props_with_values(const.KIND_AUSGANG, {
                const.KEY_FUNKTION: 'Ansteuerung Tuer',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_GRUPPENNUMMER: 8,
                const.KEY_MELDERNUMMER: 3,
            }),
        )

        # eK 4/2: hat eigene Gruppen-/Meldernummer, vier Eingaenge + zwei Ausgaenge.
        m_ek = db.add_component(
            const.KIND_MODUL, 'Modul eK 4/2', parent_id=g_modul, position=4,
            props=_props_with_values(const.KIND_MODUL, {
                const.KEY_TYP: 'eK 4/2',
                const.KEY_EINBAUDATUM: '2023-09-01',
                const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                const.KEY_HARDWAREADRESSE: 15,
                const.KEY_GRUPPENNUMMER: 9,
                const.KEY_MELDERNUMMER: 1,
                const.KEY_MELDERTEXT: 'Technikmodul eK 4/2',
            }),
        )
        for i in range(4):
            db.add_component(
                const.KIND_EINGANG, f'Eingang {i + 1}', parent_id=m_ek, position=i,
                props=_props_with_values(const.KIND_EINGANG, {
                    const.KEY_FUNKTION: f'Eingang {i + 1}',
                    const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                    const.KEY_GRUPPENNUMMER: 9,
                    const.KEY_MELDERNUMMER: i + 2,
                }),
            )
        for i in range(2):
            db.add_component(
                const.KIND_AUSGANG, f'Ausgang {i + 1}', parent_id=m_ek, position=4 + i,
                props=_props_with_values(const.KIND_AUSGANG, {
                    const.KEY_FUNKTION: f'Ausgang {i + 1}',
                    const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                    const.KEY_GRUPPENNUMMER: 9,
                    const.KEY_MELDERNUMMER: 6 + i,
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
            g_meld = db.add_component(const.KIND_GROUP, 'Melder', parent_id=ring_id, position=0)
            for i in range(melder_count):
                db.add_component(
                    const.KIND_MELDER, f'Melder {i + 1}', parent_id=g_meld, position=i,
                    props=_props_with_values(const.KIND_MELDER, {
                        const.KEY_TYP: 'OOH',
                        const.KEY_EINBAUDATUM: '2023-09-01',
                        const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                        const.KEY_HARDWAREADRESSE: i + 1,
                        const.KEY_GRUPPENNUMMER: group_no,
                        const.KEY_MELDERNUMMER: i + 1,
                        const.KEY_MELDERTEXT: f'Meldertext {group_no}.{i + 1}',
                    }),
                )
            if not modul_specs:
                return
            g_mod = db.add_component(const.KIND_GROUP, 'Module', parent_id=ring_id, position=1)
            for mi, (mtyp, mname) in enumerate(modul_specs):
                spec_ = MODUL_TYPE_SPECS.get(mtyp, _DEFAULT_MODUL_SPEC)
                m_props = {
                    const.KEY_TYP: mtyp,
                    const.KEY_EINBAUDATUM: '2023-09-01',
                    const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                    const.KEY_HARDWAREADRESSE: 100 + group_no * 10 + mi,
                    const.KEY_MELDERTEXT: mname,
                }
                if spec_.get('has_own_number'):
                    m_props[const.KEY_GRUPPENNUMMER] = group_no + 10 + mi
                    m_props[const.KEY_MELDERNUMMER] = 1
                m_id = db.add_component(
                    const.KIND_MODUL, mname, parent_id=g_mod, position=mi,
                    props=_props_with_values(const.KIND_MODUL, m_props),
                )
                # Eingaenge
                for ei in range(int(spec_.get('max_inputs', 0))):
                    db.add_component(
                        const.KIND_EINGANG, f'Eingang {ei + 1}',
                        parent_id=m_id, position=ei,
                        props=_props_with_values(const.KIND_EINGANG, {
                            const.KEY_FUNKTION: f'Eingang {ei + 1}',
                            const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                            const.KEY_GRUPPENNUMMER: group_no + 20 + mi,
                            const.KEY_MELDERNUMMER: ei + 1,
                        }),
                    )
                # Ausgaenge
                base = int(spec_.get('max_inputs', 0))
                for oi in range(int(spec_.get('max_outputs', 0))):
                    db.add_component(
                        const.KIND_AUSGANG, f'Ausgang {oi + 1}',
                        parent_id=m_id, position=base + oi,
                        props=_props_with_values(const.KIND_AUSGANG, {
                            const.KEY_FUNKTION: f'Ausgang {oi + 1}',
                            const.KEY_ZULETZT_GEPRUEFT: '2026-03-15',
                            const.KEY_GRUPPENNUMMER: group_no + 20 + mi,
                            const.KEY_MELDERNUMMER: base + oi + 1,
                        }),
                    )

        ring2 = db.add_component(const.KIND_RING, 'Ring 2', parent_id=bmz1, position=1, props=[])
        _populate_simple_ring(
            ring2, group_no=2, melder_count=4,
            modul_specs=[('M710', 'Modul 1'), ('M720', 'Modul 2')],
        )
        ring3 = db.add_component(const.KIND_RING, 'Ring 3', parent_id=bmz1, position=2, props=[])
        _populate_simple_ring(
            ring3, group_no=3, melder_count=6,
            modul_specs=[('M701', 'Modul 1'), ('eK 4/2', 'Modul 2')],
        )

        # ---- BMZ 2 ----------------------------------------------------
        bmz2 = db.add_component(
            const.KIND_BMZ, 'BMZ 2', parent_id=g_bmz, position=1,
            props=_props_with_values(const.KIND_BMZ, {
                const.KEY_STANDORT: 'BMZ-Raum 1. OG',
                const.KEY_HERSTELLER: 'Esser',
                const.KEY_MODELL: 'IQ8Control C',
                const.KEY_EINBAUDATUM: '2024-04-15',
                'sicherung': 'UV-OG/F7',
                'vernetzt': '1',
                'netzteil_id': nt_bmz2,
            }),
        )
        bmz2_ring1 = db.add_component(const.KIND_RING, 'Ring 1', parent_id=bmz2, position=0, props=[])
        _populate_simple_ring(
            bmz2_ring1, group_no=11, melder_count=5,
            modul_specs=[('M721', 'Modul 1')],
        )
        bmz2_ring2 = db.add_component(const.KIND_RING, 'Ring 2', parent_id=bmz2, position=1, props=[])
        _populate_simple_ring(
            bmz2_ring2, group_no=12, melder_count=3,
            modul_specs=[('M710', 'Modul 1'), ('M701', 'Modul 2')],
        )

        # ---- Sonstiges ------------------------------------------------
        g_fw = db.add_component(const.KIND_GROUP, 'Sonstiges', position=2)
        db.add_component(
            const.KIND_HAUPTMELDER, 'Hauptmelder', parent_id=g_fw, position=0,
            props=_props_with_values(const.KIND_HAUPTMELDER, {
                const.KEY_STANDORT: 'Feuerwehr-Zugang Haupteingang',
                'konzessionaer': 'Bosch',
                'min': 'FPI-510123',
                'kennwort': 'geheim',
            }),
        )
        db.add_component(
            const.KIND_FIBS, 'FIBS', parent_id=g_fw, position=1,
            props=_props_with_values(const.KIND_FIBS, {
                const.KEY_STANDORT: 'Feuerwehr-Informationszentrale',
                const.KEY_HERSTELLER: 'Sysco',
                const.KEY_MODELL: 'FIBS-2',
                const.KEY_EINBAUDATUM: '2023-09-01',
                'laufkartengroesse': 'A4',
            }),
        )
        db.add_component(
            const.KIND_SCHLUESSELDEPOT, 'Schlüsseldepot', parent_id=g_fw, position=2,
            props=_props_with_values(const.KIND_SCHLUESSELDEPOT, {
                const.KEY_STANDORT: 'Fassade Haupteingang',
                const.KEY_HERSTELLER: 'Kruse',
                const.KEY_MODELL: 'SD3',
                const.KEY_EINBAUDATUM: '2023-09-01',
            }),
        )
        db.add_component(
            const.KIND_FREISCHALTELEMENT, 'Freischaltelement', parent_id=g_fw, position=3,
            props=_props_with_values(const.KIND_FREISCHALTELEMENT, {
                const.KEY_STANDORT: 'Feuerwehr-Zugang Haupteingang',
                const.KEY_HERSTELLER: 'Kruse',
                const.KEY_MODELL: 'FSE 2003',
                const.KEY_EINBAUDATUM: '2023-09-01',
            }),
        )
        db.add_component(
            const.KIND_WACHDIENST, 'Wachdienst', parent_id=g_fw, position=4,
            props=_props_with_values(const.KIND_WACHDIENST, {
                'name': 'Sicherheitsdienst Musterstadt',
                'telefonnummer': '+49 123 456789',
                'ident_nr': 'WD-4711',
                'kennwort': 'Brandmeldeanlage',
                'linienbelegung': '[{"nr": "1", "bezeichnung": "Haupteingang"}, {"nr": "2", "bezeichnung": "Nebeneingang"}]',
                'bemerkungen': 'Interventionszeit ca. 20 Minuten.',
            }),
        )

        return db.path
    finally:
        db.close()
