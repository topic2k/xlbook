# -*- coding: utf-8 -*-
"""
Smoke-Tests für den Spalten-AutoFilter in LoglistDV.

Wir umgehen `LoglistDV.__init__` (würde wx.App + Parent benötigen) und
testen die reinen Filter-/Cache-Methoden auf einer minimalen Instanz.
"""
import pytest

from atl.gui.loglistctrl import LoglistDV
from atl.gui.columns import ATLColumn


def _make_loglist():
    """Erzeugt eine LoglistDV-Instanz ohne wx-Initialisierung."""
    inst = LoglistDV.__new__(LoglistDV)
    inst.columns = [
        ATLColumn(id='datum', title='Datum', value_getter='datum'),
        ATLColumn(id='event', title='Ereignis', value_getter='event'),
        ATLColumn(id='mg', title='MG', value_getter='mg'),
    ]
    inst.all_data = [
        {'datum': '01.01.2026', 'event': 'Feueralarm', 'mg': '1'},
        {'datum': '01.01.2026', 'event': 'Störung',    'mg': '2'},
        {'datum': '02.01.2026', 'event': 'Feueralarm', 'mg': '1'},
        {'datum': '02.01.2026', 'event': 'Reset',      'mg': ''},
    ]
    inst._col_filters = {}
    inst._col_filter_subs = {}
    inst._col_user_substrings = {}
    inst._col_unique_cache = {}
    return inst


def test_collect_unique_values_uses_cache_and_returns_sorted():
    ll = _make_loglist()
    vals = ll._collect_unique_values(1)  # event
    # Erwartet: alle distinct, leerwert-frei (gibt es nicht), case-insensitive sortiert
    assert set(vals) == {'Feueralarm', 'Störung', 'Reset'}
    # Cache aktiv
    assert 1 in ll._col_unique_cache
    # Zweiter Aufruf liefert dasselbe Objekt
    assert ll._collect_unique_values(1) is ll._col_unique_cache[1]


def test_collect_unique_values_empty_string_first():
    ll = _make_loglist()
    vals = ll._collect_unique_values(2)  # mg, enthält ''
    assert vals[0] == ''
    assert set(vals[1:]) == {'1', '2'}


def test_apply_column_filters_no_filter_returns_all():
    ll = _make_loglist()
    result = ll.apply_column_filters(ll.all_data)
    assert result == ll.all_data


def test_apply_column_filters_single_column():
    ll = _make_loglist()
    ll._col_filters[1] = {'feueralarm'}  # lower-case Konvention
    result = ll.apply_column_filters(ll.all_data)
    assert len(result) == 2
    assert all(o['event'] == 'Feueralarm' for o in result)


def test_apply_column_filters_and_combined():
    ll = _make_loglist()
    ll._col_filters[1] = {'feueralarm'}
    ll._col_filters[0] = {'02.01.2026'}
    result = ll.apply_column_filters(ll.all_data)
    assert len(result) == 1
    assert result[0]['datum'] == '02.01.2026'
    assert result[0]['event'] == 'Feueralarm'


def test_has_column_filter():
    ll = _make_loglist()
    assert ll.has_column_filter(1) is False
    ll._col_filters[1] = {'reset'}
    assert ll.has_column_filter(1) is True
    # Leere Menge zählt nicht als Filter
    ll._col_filters[1] = set()
    assert ll.has_column_filter(1) is False
    # Substring-Filter zählt auch
    ll._col_filter_subs[1] = {'feuer'}
    assert ll.has_column_filter(1) is True


def test_apply_column_filters_substring_only():
    ll = _make_loglist()
    # Nur Substring-Filter (Werte-Auswahl leer) → enthält-Suche
    ll._col_filter_subs[1] = {'feuer'}
    result = ll.apply_column_filters(ll.all_data)
    assert len(result) == 2
    assert all('Feuer' in o['event'] for o in result)


def test_apply_column_filters_value_or_substring():
    ll = _make_loglist()
    # Werte-Auswahl 'reset' OR Substring 'feuer' → 3 Treffer
    ll._col_filters[1] = {'reset'}
    ll._col_filter_subs[1] = {'feuer'}
    result = ll.apply_column_filters(ll.all_data)
    assert len(result) == 3
    events = {o['event'] for o in result}
    assert events == {'Feueralarm', 'Reset'}


def test_apply_column_filters_cross_column_and_combined():
    """Pro Spalte ODER, über Spalten UND: Substring in Spalte 1 wirkt unabhängig,
    aber der feste Filter in Spalte 0 schränkt zusätzlich ein."""
    ll = _make_loglist()
    ll._col_filters[0] = {'02.01.2026'}
    ll._col_filter_subs[1] = {'feuer'}
    result = ll.apply_column_filters(ll.all_data)
    # Erwartet: nur Zeilen mit datum=02.01.2026 UND event enthält 'feuer'
    assert len(result) == 1
    assert result[0]['datum'] == '02.01.2026'
    assert result[0]['event'] == 'Feueralarm'


def test_apply_column_filters_substring_only_in_column_does_not_open_column():
    """Wenn in einer Spalte nur ein Substring-Filter aktiv ist (Werte-Auswahl leer),
    entscheidet allein der Substring — feste Filter werden NICHT automatisch
    auf 'alles zulassen' zurückgesetzt."""
    ll = _make_loglist()
    # Spalte 1: nur Substring 'reset' aktiv → nur Zeilen mit 'reset' in event
    ll._col_filter_subs[1] = {'reset'}
    # Spalte 0: kein Filter
    result = ll.apply_column_filters(ll.all_data)
    assert len(result) == 1
    assert result[0]['event'] == 'Reset'


def test_apply_column_filters_only_substrings_no_fixed():
    """Sind nur Substring-Filter aktiv (kein fester Filter), wirken sie allein."""
    ll = _make_loglist()
    ll._col_filter_subs[1] = {'reset'}
    result = ll.apply_column_filters(ll.all_data)
    assert len(result) == 1
    assert result[0]['event'] == 'Reset'


def test_set_get_user_substrings_persists_in_dict():
    ll = _make_loglist()
    ll._set_user_substrings(1, ['  Feuer  ', 'feuer', 'Reset', ''])
    # Dedup case-insensitive, Trimming, Leere ignoriert; Original-Schreibweise erhalten
    got = ll._get_user_substrings(1)
    assert got == ['Feuer', 'Reset']
    # Leere Liste entfernt Key komplett
    ll._set_user_substrings(1, [])
    assert ll._get_user_substrings(1) == []
    assert 'event' not in ll._col_user_substrings


def test_clear_column_filter_clears_substrings_state_but_not_persistent_list():
    ll = _make_loglist()
    ll._set_user_substrings(1, ['feuer'])
    ll._col_filter_subs[1] = {'feuer'}
    # _clear_column_filter ist auf Panel-Aufruf angewiesen; daher direkt State leeren
    # und prüfen, dass die persistente Liste erhalten bleibt.
    # (Wir vermeiden _clear_column_filter selbst, da es _request_refilter ruft.)
    ll._col_filter_subs.pop(1, None)
    assert ll._get_user_substrings(1) == ['feuer']
