# -*- coding: utf-8 -*-
"""
Tests für Device.do_compare_servicefiles (Esser IQ8).

Testet die reine Vergleichslogik ohne echte GUI / xlbook-Datei.
"""
import pytest
from atl.devices.Esser_IQ8.device import Device


# ---------------------------------------------------------------------------
# Minimaler Stub für gui_xlbook
# ---------------------------------------------------------------------------

class FakeXlBook:
    """Minimaler Stub, der SetValueAutoType-Aufrufe in einer Tabelle speichert."""

    def __init__(self):
        self.sheets = []
        self.current = None  # Liste von Zeilen {(row,col): value}

    def add_sheet(self, label, nrows, ncols):
        self.current = {}
        self.sheets.append({'label': label, 'cells': self.current})

    def SetValueAutoType(self, row, col, value):
        self.current[(row, col)] = value

    def SetColAlignment(self, col, horiz, vert):
        pass

    def AutoSizeColumns(self):
        pass


# ---------------------------------------------------------------------------
# Hilfsfunktion
# ---------------------------------------------------------------------------

def _make_device(typ='OPT', loop=1, pos=5, label='Rauchmelder'):
    return {
        'Type': typ,
        'LoopNumber': loop,
        'PositionOnLoop': pos,
        'Label': label,
    }


def _run_compare(sheets_a, labels_a, sheets_b, labels_b, name_a='A.xml', name_b='B.xml'):
    book = FakeXlBook()
    Device.do_compare_servicefiles(
        book,
        sheets_a, labels_a,
        sheets_b, labels_b,
        path_a=f'/tmp/{name_a}',
        path_b=f'/tmp/{name_b}',
    )
    assert len(book.sheets) == 1, "Genau ein Tabellenblatt erwartet"
    cells = book.sheets[0]['cells']
    # Datenzeilen (ab Zeile 1)
    data_rows = {}
    for (row, col), val in cells.items():
        if row == 0:
            continue
        data_rows.setdefault(row, {})[col] = val
    return cells, data_rows


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_identical_files_produce_no_differences():
    """Wenn beide Dateien identisch sind, darf keine Unterschiedzeile erscheinen."""
    dev = {1: {1: _make_device()}}
    sheets = {'Meldergruppen': dev}
    labels = {1: 'EG Flur'}
    cells, data_rows = _run_compare(sheets, labels, sheets, labels)
    # Einzige Datenzelle: "Keine Unterschiede gefunden."
    assert cells.get((1, 0)) == 'Keine Unterschiede gefunden.'


def test_em_only_in_a():
    """EM nur in Datei A → Zeile mit 'nur in A'."""
    dev_a = {1: {1: _make_device()}}
    sheets_a = {'Meldergruppen': dev_a}
    sheets_b = {'Meldergruppen': {}}  # leer
    labels = {1: 'Keller'}
    cells, data_rows = _run_compare(sheets_a, labels, sheets_b, labels)

    # Es muss mindestens eine Datenzeile geben
    assert len(data_rows) >= 1
    # Letzte Spalte (col 11) muss 'nur in A' enthalten
    diff_values = [row.get(11) for row in data_rows.values()]
    assert 'nur in A' in diff_values


def test_em_only_in_b():
    """EM nur in Datei B → Zeile mit 'nur in B'."""
    dev_b = {2: {3: _make_device(typ='DKM', label='Druckknopfmelder')}}
    sheets_a = {'Meldergruppen': {}}
    sheets_b = {'Meldergruppen': dev_b}
    labels = {}
    cells, data_rows = _run_compare(sheets_a, labels, sheets_b, labels)

    diff_values = [row.get(11) for row in data_rows.values()]
    assert 'nur in B' in diff_values


def test_changed_label():
    """Meldertext geändert → Zeile mit 'Meldertext' in Unterschied-Spalte."""
    dev_a = {1: {1: _make_device(label='Alt')}}
    dev_b = {1: {1: _make_device(label='Neu')}}
    sheets_a = {'Meldergruppen': dev_a}
    sheets_b = {'Meldergruppen': dev_b}
    labels = {1: 'OG 1'}
    cells, data_rows = _run_compare(sheets_a, labels, sheets_b, labels)

    diff_values = [row.get(11) for row in data_rows.values()]
    assert any('Meldertext' in str(v) for v in diff_values)


def test_changed_type():
    """Gerätetyp geändert → 'Typ' in Unterschied-Spalte."""
    dev_a = {5: {2: _make_device(typ='OPT')}}
    dev_b = {5: {2: _make_device(typ='DKM')}}
    sheets_a = {'Meldergruppen': dev_a}
    sheets_b = {'Meldergruppen': dev_b}
    labels = {}
    cells, data_rows = _run_compare(sheets_a, labels, sheets_b, labels)

    diff_values = [row.get(11) for row in data_rows.values()]
    assert any('Typ' in str(v) for v in diff_values)


def test_changed_group_label():
    """Gruppentext unterschiedlich → Zeile mit 'Gruppentext'."""
    dev = {3: {1: _make_device()}}
    sheets_a = {'Meldergruppen': dev}
    sheets_b = {'Meldergruppen': dev}
    labels_a = {3: 'Treppenhaus A'}
    labels_b = {3: 'Treppenhaus B'}
    cells, data_rows = _run_compare(sheets_a, labels_a, sheets_b, labels_b)

    diff_values = [row.get(11) for row in data_rows.values()]
    assert 'Gruppentext' in diff_values


def test_multiple_differences_reported():
    """Mehrere geänderte Felder werden kommagetrennt gemeldet."""
    dev_a = {1: {1: _make_device(typ='OPT', label='Alt')}}
    dev_b = {1: {1: _make_device(typ='DKM', label='Neu')}}
    sheets_a = {'Meldergruppen': dev_a}
    sheets_b = {'Meldergruppen': dev_b}
    labels = {}
    cells, data_rows = _run_compare(sheets_a, labels, sheets_b, labels)

    diff_values = [row.get(11) for row in data_rows.values()]
    # Beide Felder müssen in der Unterschied-Spalte auftauchen
    combined = ' '.join(str(v) for v in diff_values)
    assert 'Typ' in combined
    assert 'Meldertext' in combined


def test_sheet_label():
    """Tabellenblatt trägt den festen Label 'Unterschiede MG/EM'."""
    book = FakeXlBook()
    Device.do_compare_servicefiles(
        book,
        {'Meldergruppen': {}}, {},
        {'Meldergruppen': {}}, {},
        path_a='/tmp/a.xml', path_b='/tmp/b.xml',
    )
    assert book.sheets[0]['label'] == 'Unterschiede MG/EM'


def test_header_contains_filenames():
    """Kopfzeile enthält die Dateinamen beider Dateien."""
    book = FakeXlBook()
    Device.do_compare_servicefiles(
        book,
        {'Meldergruppen': {}}, {},
        {'Meldergruppen': {}}, {},
        path_a='/tmp/referenz.xml', path_b='/tmp/vergleich.xml',
    )
    cells = book.sheets[0]['cells']
    header_values = [cells.get((0, c), '') for c in range(12)]
    combined = ' '.join(str(v) for v in header_values)
    assert 'referenz.xml' in combined
    assert 'vergleich.xml' in combined
