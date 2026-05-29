# -*- coding: utf-8 -*-
"""Smoke-Test für die Sortier-Logik der Loglist.

Testet die reinen Sortier-Schlüsselfunktionen aus LoglistDV, ohne ein
wx-Control instanziieren zu müssen — wir mocken das Minimum, das
`_column_sort_key`/`_apply_sort` benötigen.
"""
import datetime
import sys
import types
import pytest

# Stelle sicher, dass src/ im Pfad liegt, falls Test direkt ausgeführt wird
import os
_SRC = os.path.join(os.path.dirname(__file__), '..', 'src')
if _SRC not in sys.path:
    sys.path.insert(0, os.path.abspath(_SRC))

# wx ist Voraussetzung — falls nicht vorhanden, Test überspringen
wx = pytest.importorskip('wx')

from atl.gui.columns import ATLColumn
from atl.gui.loglistctrl import LoglistDV


class _FakeLog:
    def warning(self, *_a, **_k): pass
    def debug(self, *_a, **_k): pass
    def exception(self, *_a, **_k): pass


def _make_dv():
    """Erzeugt eine LoglistDV-Instanz ohne __init__ (umgeht wx-GUI-Setup)."""
    inst = LoglistDV.__new__(LoglistDV)
    inst._log = _FakeLog()
    inst.columns = []
    inst.filtered_data = []
    inst._sort_keys = []
    return inst


def test_number_sort_strips_leading_zeros():
    dv = _make_dv()
    dv.columns = [ATLColumn(id='mg', title='MG', value_getter='mg')]
    dv.filtered_data = [
        {'mg': '10'}, {'mg': '2'}, {'mg': '01'}, {'mg': '1'}, {'mg': ''},
    ]
    kf = dv._column_sort_key(0)
    sorted_data = sorted(dv.filtered_data, key=kf)
    seq = [r['mg'] for r in sorted_data]
    # '01' und '1' beide = 1; '2' < '10'; leerer Wert ans Ende
    assert seq[0] in ('1', '01')
    assert seq[1] in ('1', '01')
    assert seq[2] == '2'
    assert seq[3] == '10'
    assert seq[4] == ''


def test_string_sort_casefold():
    dv = _make_dv()
    dv.columns = [ATLColumn(id='event', title='E', value_getter='event')]
    dv.filtered_data = [
        {'event': 'banane'}, {'event': 'Apfel'}, {'event': 'CITRONE'},
    ]
    kf = dv._column_sort_key(0)
    sorted_data = sorted(dv.filtered_data, key=kf)
    seq = [r['event'] for r in sorted_data]
    assert seq == ['Apfel', 'banane', 'CITRONE']


def test_date_sort_strftime_converter():
    dv = _make_dv()
    dv.columns = [ATLColumn(id='datum', title='D', value_getter='datum',
                            string_converter='%d.%m.%Y')]
    dv.filtered_data = [
        {'datum': datetime.date(2024, 5, 1)},
        {'datum': datetime.date(2023, 12, 31)},
        {'datum': datetime.date(2024, 1, 15)},
    ]
    kf = dv._column_sort_key(0)
    sorted_data = sorted(dv.filtered_data, key=kf)
    seq = [r['datum'].isoformat() for r in sorted_data]
    assert seq == ['2023-12-31', '2024-01-15', '2024-05-01']


def test_time_sort_strftime_converter():
    dv = _make_dv()
    dv.columns = [ATLColumn(id='uhrzeit', title='U', value_getter='uhrzeit',
                            string_converter='%X')]
    dv.filtered_data = [
        {'uhrzeit': datetime.time(12, 0, 0)},
        {'uhrzeit': datetime.time(9, 30, 0)},
        {'uhrzeit': datetime.time(23, 59, 59)},
    ]
    kf = dv._column_sort_key(0)
    sorted_data = sorted(dv.filtered_data, key=kf)
    seq = [r['uhrzeit'].isoformat() for r in sorted_data]
    assert seq == ['09:30:00', '12:00:00', '23:59:59']


def test_secondary_sort_via_shift_click():
    """Erst nach Spalte A sortieren; bei gleichen Werten nach Spalte B."""
    dv = _make_dv()
    dv.columns = [
        ATLColumn(id='mg', title='MG', value_getter='mg'),
        ATLColumn(id='em', title='EM', value_getter='em'),
    ]
    dv.filtered_data = [
        {'mg': '2', 'em': '10'},
        {'mg': '2', 'em': '01'},
        {'mg': '1', 'em': '5'},
        {'mg': '10', 'em': '1'},
        {'mg': '1', 'em': '2'},
    ]
    # Primär nach MG aufsteigend, sekundär nach EM aufsteigend
    dv._sort_keys = [(0, True), (1, True)]
    sorted_data = dv._apply_sort(dv.filtered_data)
    seq = [(r['mg'], r['em']) for r in sorted_data]
    # MG aufsteigend (1,1,2,2,10), bei gleichem MG EM aufsteigend
    assert seq == [('1', '2'), ('1', '5'), ('2', '01'), ('2', '10'), ('10', '1')]


def test_up_to_four_sort_keys():
    """Bis zu 4 Sortierspalten gleichzeitig (Primär + 3 Sekundäre)."""
    dv = _make_dv()
    dv.columns = [
        ATLColumn(id='a', title='A', value_getter='a'),
        ATLColumn(id='b', title='B', value_getter='b'),
        ATLColumn(id='c', title='C', value_getter='c'),
        ATLColumn(id='d', title='D', value_getter='d'),
    ]
    dv.filtered_data = [
        {'a': '1', 'b': '1', 'c': '1', 'd': '2'},
        {'a': '1', 'b': '1', 'c': '1', 'd': '1'},
        {'a': '1', 'b': '1', 'c': '2', 'd': '1'},
        {'a': '1', 'b': '2', 'c': '1', 'd': '1'},
        {'a': '2', 'b': '1', 'c': '1', 'd': '1'},
    ]
    dv._sort_keys = [(0, True), (1, True), (2, True), (3, True)]
    assert dv.MAX_SORT_KEYS == 4
    sorted_data = dv._apply_sort(dv.filtered_data)
    seq = [(r['a'], r['b'], r['c'], r['d']) for r in sorted_data]
    assert seq == [
        ('1', '1', '1', '1'),
        ('1', '1', '1', '2'),
        ('1', '1', '2', '1'),
        ('1', '2', '1', '1'),
        ('2', '1', '1', '1'),
    ]


def test_shift_click_removes_column_from_sort_order():
    """Zweiter Shift-Klick entfernt die Spalte aus der Sortier-Reihenfolge.

    Die Liste schließt sich automatisch (kein Loch), und der nächste Eintrag
    rückt ggf. zur neuen Primärsortierung auf.
    """
    dv = _make_dv()
    dv.columns = [
        ATLColumn(id='a', title='A', value_getter='a'),
        ATLColumn(id='b', title='B', value_getter='b'),
        ATLColumn(id='c', title='C', value_getter='c'),
        ATLColumn(id='d', title='D', value_getter='d'),
    ]
    # Aufbau: Klick A (primär), Shift+B, Shift+C, Shift+D
    dv._mutate_sort_keys(0, False)
    dv._mutate_sort_keys(1, True)
    dv._mutate_sort_keys(2, True)
    dv._mutate_sort_keys(3, True)
    assert [m for m, _ in dv._sort_keys] == [0, 1, 2, 3]

    # Zweiter Shift-Klick auf C (Rang 3) entfernt es; D rückt von Rang 4 auf 3.
    dv._mutate_sort_keys(2, True)
    assert [m for m, _ in dv._sort_keys] == [0, 1, 3]

    # Zweiter Shift-Klick auf die Primärspalte A entfernt sie ebenfalls;
    # B wird zur neuen Primärsortierung.
    dv._mutate_sort_keys(0, True)
    assert [m for m, _ in dv._sort_keys] == [1, 3]

    # Restliche Spalten per Shift-Klick entfernen — Liste leert sich vollständig.
    dv._mutate_sort_keys(1, True)
    dv._mutate_sort_keys(3, True)
    assert dv._sort_keys == []


def test_direct_click_cycles_asc_desc_off():
    """Direkt-Klick (ohne Shift) zyklisch: asc → desc → deaktiviert.

    Sekundärschlüssel werden dabei beim ersten Direkt-Klick verworfen.
    """
    dv = _make_dv()
    dv.columns = [
        ATLColumn(id='a', title='A', value_getter='a'),
        ATLColumn(id='b', title='B', value_getter='b'),
    ]
    # Erster Klick: setzt aufsteigende Primärsortierung
    dv._mutate_sort_keys(0, False)
    assert dv._sort_keys == [(0, True)]
    # Zweiter Klick auf dieselbe Spalte: desc
    dv._mutate_sort_keys(0, False)
    assert dv._sort_keys == [(0, False)]
    # Dritter Klick: deaktiviert (leer = Originalreihenfolge)
    dv._mutate_sort_keys(0, False)
    assert dv._sort_keys == []
    # Vierter Klick: wieder aufsteigend
    dv._mutate_sort_keys(0, False)
    assert dv._sort_keys == [(0, True)]

    # Sekundärschlüssel werden beim Direkt-Klick verworfen
    dv._mutate_sort_keys(1, True)  # Shift+B → sekundär
    assert dv._sort_keys == [(0, True), (1, True)]
    dv._mutate_sort_keys(0, False)  # Direkt-Klick A (war asc) → desc, B verworfen
    assert dv._sort_keys == [(0, False)]


def test_descending_primary_sort():
    dv = _make_dv()
    dv.columns = [ATLColumn(id='n', title='N', value_getter='n')]
    dv.filtered_data = [{'n': '1'}, {'n': '10'}, {'n': '2'}]
    dv._sort_keys = [(0, False)]
    sorted_data = dv._apply_sort(dv.filtered_data)
    assert [r['n'] for r in sorted_data] == ['10', '2', '1']
