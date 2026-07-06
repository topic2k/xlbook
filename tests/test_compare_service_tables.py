# -*- coding: utf-8 -*-
"""
Tests für ServiceFileCtrl._compare_table_dicts (Wartungstabellenvergleich).

Testet die reine, GUI-freie Vergleichslogik.
"""
import pytest
from atl.gui.servicefilectrl import ServiceFileCtrl


# ---------------------------------------------------------------------------
# Hilfsfunktion
# ---------------------------------------------------------------------------

def _cmp(cur_data, ext_data, headers, cur_name='Tabelle A', ext_name='datei_b.xlsx'):
    return ServiceFileCtrl._compare_table_dicts(cur_data, ext_data, headers, cur_name, ext_name)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_identical_tables_no_differences():
    """Gleiche Daten → keine Unterschiede."""
    data = {(1, 1): {'Typ': 'OPT', 'Meldertext': 'Flur'}}
    result = _cmp(data, data, ['Typ', 'Meldertext'])
    assert result == []


def test_entry_only_in_current():
    """EM nur in aktueller Tabelle → 'nur in Tabelle'."""
    cur = {(1, 1): {'Typ': 'OPT'}}
    ext = {}
    result = _cmp(cur, ext, ['Typ'])
    assert len(result) == 1
    mg, em, desc, src_cur, src_ext = result[0]
    assert mg == 1
    assert em == 1
    assert desc == 'nur in Tabelle'
    assert src_cur == 'Tabelle A'
    assert src_ext == ''


def test_entry_only_in_external():
    """EM nur in externer Datei → 'nur in Datei'."""
    cur = {}
    ext = {(2, 3): {'Typ': 'DKM'}}
    result = _cmp(cur, ext, ['Typ'])
    assert len(result) == 1
    mg, em, desc, src_cur, src_ext = result[0]
    assert mg == 2
    assert em == 3
    assert desc == 'nur in Datei'
    assert src_cur == ''
    assert src_ext == 'datei_b.xlsx'


def test_changed_single_field():
    """Ein Feld geändert → Feldname in Unterschied-Spalte."""
    cur = {(1, 1): {'Typ': 'OPT', 'Meldertext': 'Alt'}}
    ext = {(1, 1): {'Typ': 'OPT', 'Meldertext': 'Neu'}}
    result = _cmp(cur, ext, ['Typ', 'Meldertext'])
    assert len(result) == 1
    assert result[0][2] == 'Meldertext'


def test_changed_multiple_fields():
    """Mehrere Felder geändert → kommagetrennte Liste."""
    cur = {(5, 2): {'Typ': 'OPT', 'Meldertext': 'Alt', 'Ring': '1'}}
    ext = {(5, 2): {'Typ': 'DKM', 'Meldertext': 'Neu', 'Ring': '1'}}
    result = _cmp(cur, ext, ['Typ', 'Meldertext', 'Ring'])
    assert len(result) == 1
    diffs = result[0][2].split(', ')
    assert 'Typ' in diffs
    assert 'Meldertext' in diffs
    assert 'Ring' not in diffs  # Ring ist gleich


def test_identical_after_strip():
    """Whitespace-Unterschiede führen nicht zu falsch-positiven Treffern."""
    cur = {(1, 1): {'Meldertext': ' Flur '}}
    ext = {(1, 1): {'Meldertext': 'Flur'}}
    result = _cmp(cur, ext, ['Meldertext'])
    assert result == []


def test_missing_header_treated_as_empty():
    """Fehlende Schlüssel in einem Dict werden als leer behandelt."""
    cur = {(1, 1): {'Typ': 'OPT'}}
    ext = {(1, 1): {}}  # Typ fehlt → gilt als ''
    result = _cmp(cur, ext, ['Typ'])
    assert len(result) == 1
    assert result[0][2] == 'Typ'


def test_sort_order_numeric():
    """Ergebnis-Zeilen werden nach MG, EM numerisch sortiert."""
    cur = {(2, 1): {'Typ': 'A'}, (1, 1): {'Typ': 'B'}}
    ext = {}
    result = _cmp(cur, ext, ['Typ'])
    mgs = [r[0] for r in result]
    assert mgs == sorted(mgs)


def test_multiple_entries_mixed():
    """Mischung: identisch, nur in Tabelle, nur in Datei, geändert."""
    cur = {
        (1, 1): {'Typ': 'OPT'},   # identisch
        (1, 2): {'Typ': 'DKM'},   # nur in Tabelle
        (2, 1): {'Typ': 'OPT'},   # geändert
    }
    ext = {
        (1, 1): {'Typ': 'OPT'},   # identisch
        (2, 1): {'Typ': 'TDIFF'}, # geändert
        (3, 1): {'Typ': 'OPT'},   # nur in Datei
    }
    result = _cmp(cur, ext, ['Typ'])
    descs = [r[2] for r in result]
    assert 'nur in Tabelle' in descs
    assert 'nur in Datei' in descs
    assert 'Typ' in descs
    # Die identische Zeile (1,1) darf nicht erscheinen
    assert not any(r[0] == 1 and r[1] == 1 for r in result)
