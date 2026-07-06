# -*- coding: utf-8 -*-
"""Tests für _compare_table_keys und _apply_diff_selections-Logik in ServiceFileCtrl.

_compare_table_keys vergleicht zwei Wartungstabellen-Dicts {(mg, em): {header: value}}
ausschließlich anhand der MG/EM-Schlüssel (Präsenz) und gibt Diff-Einträge zurück.

_apply_diff_selections wendet ausgewählte Diff-Zeilen auf eine Dummy-Tabelle an
(ohne wx – rein logische Testsuite).
"""

import pytest


# ---------------------------------------------------------------------------
# Hilfsfunktion – spiegelt _compare_table_keys aus ServiceFileCtrl
# ---------------------------------------------------------------------------

def _compare_table_keys(cur_data: dict, ext_data: dict, all_content_headers: list) -> list:
    """Identische Logik wie ServiceFileCtrl._compare_table_keys."""
    all_keys = sorted(
        set(cur_data.keys()) | set(ext_data.keys()),
        key=lambda k: (k[0] if isinstance(k[0], (int, float)) else 0,
                       k[1] if isinstance(k[1], (int, float)) else 0)
    )
    diff_rows = []
    for key in all_keys:
        mg_val, em_val = key
        in_cur = key in cur_data
        in_ext = key in ext_data

        if in_cur and not in_ext:
            diff_rows.append((mg_val, em_val, 'only_cur', cur_data[key], {}))
        elif in_ext and not in_cur:
            diff_rows.append((mg_val, em_val, 'only_ext', {}, ext_data[key]))
    return diff_rows


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_no_differences_when_identical():
    data = {(1, 1): {'Q1': '01.01.2025'}, (1, 2): {'Q1': '02.01.2025'}}
    result = _compare_table_keys(data, data.copy(), ['Q1'])
    assert result == []


def test_row_only_in_cur():
    cur = {(1, 1): {'Q1': '01.01.2025'}, (2, 1): {'Q1': '10.02.2025'}}
    ext = {(1, 1): {'Q1': '01.01.2025'}}
    result = _compare_table_keys(cur, ext, ['Q1'])
    assert len(result) == 1
    mg, em, kind, cur_row, ext_row = result[0]
    assert mg == 2 and em == 1
    assert kind == 'only_cur'
    assert cur_row == {'Q1': '10.02.2025'}
    assert ext_row == {}


def test_row_only_in_ext():
    cur = {(1, 1): {'Q1': '01.01.2025'}}
    ext = {(1, 1): {'Q1': '01.01.2025'}, (3, 5): {'Q2': '15.05.2025'}}
    result = _compare_table_keys(cur, ext, ['Q1', 'Q2'])
    assert len(result) == 1
    mg, em, kind, cur_row, ext_row = result[0]
    assert mg == 3 and em == 5
    assert kind == 'only_ext'
    assert cur_row == {}
    assert ext_row == {'Q2': '15.05.2025'}


def test_value_differences_ignored():
    """Unterschiedliche Spaltenwerte dürfen KEINEN Diff-Eintrag erzeugen."""
    cur = {(1, 1): {'Q1': 'alt'}}
    ext = {(1, 1): {'Q1': 'neu'}}
    result = _compare_table_keys(cur, ext, ['Q1'])
    assert result == []


def test_both_absent_in_other_not_shown():
    cur = {(1, 1): {'Q1': 'x'}}
    ext = {(2, 1): {'Q1': 'y'}}
    result = _compare_table_keys(cur, ext, ['Q1'])
    assert len(result) == 2
    kinds = {r[2] for r in result}
    assert kinds == {'only_cur', 'only_ext'}


def test_sorted_output_order():
    cur = {(5, 1): {}, (1, 2): {}, (1, 1): {}}
    ext = {}
    result = _compare_table_keys(cur, ext, [])
    mg_em = [(r[0], r[1]) for r in result]
    assert mg_em == sorted(mg_em)


def test_empty_both_tables():
    result = _compare_table_keys({}, {}, [])
    assert result == []


def test_full_row_data_preserved():
    cur = {}
    ext = {(10, 3): {'Q1': 'Jan', 'Q2': 'Apr', 'Q3': ''}}
    result = _compare_table_keys(cur, ext, ['Q1', 'Q2', 'Q3'])
    assert len(result) == 1
    _, _, kind, cur_row, ext_row = result[0]
    assert kind == 'only_ext'
    assert ext_row['Q1'] == 'Jan'
    assert ext_row['Q2'] == 'Apr'
    assert ext_row['Q3'] == ''
    assert cur_row == {}


# ---------------------------------------------------------------------------
# Tests für _apply_diff_selections (rein logisch, ohne wx)
# Simuliert die Tabelle als einfaches In-Memory-Dict.
# ---------------------------------------------------------------------------

class _FakeSheet:
    """Minimalste Tabellensimulation: {row: {col: value}}, Kopfzeile in row 0."""

    def __init__(self, rows_data: list[dict]):
        # rows_data[0] = Kopfzeile {col: header}, rows_data[1..] = Daten
        self._data: list[dict] = [dict(r) for r in rows_data]

    def GetNumberRows(self):
        return len(self._data)

    def GetNumberCols(self):
        if not self._data:
            return 0
        return max((max(r.keys(), default=-1) for r in self._data), default=-1) + 1

    def GetCellValue(self, row, col):
        return str(self._data[row].get(col, ''))

    def SetValueAutoType(self, row, col, value):
        if row >= len(self._data):
            self._data.extend([{} for _ in range(row - len(self._data) + 1)])
        self._data[row][col] = value

    def InsertRows(self, row, count=1):
        for _ in range(count):
            self._data.insert(row, {})

    def DeleteRows(self, row, count=1):
        del self._data[row:row + count]

    def rows_as_dicts(self, mg_col, em_col):
        """Gibt alle Datenzeilen (ohne Kopfzeile) als (mg, em)-Liste zurück."""
        return [
            (self._data[r].get(mg_col), self._data[r].get(em_col))
            for r in range(1, len(self._data))
        ]


def _apply_diff_logic(sheet: _FakeSheet, selected_rows: list,
                      colidx: dict, cur_hdrs: dict) -> None:
    """Spiegelt die Kernlogik von ServiceFileCtrl._apply_diff_selections (ohne wx)."""
    mg_col = colidx['mg'][0]
    em_col = colidx['em'][0]
    mg_hdr = colidx['mg'][1]
    em_hdr = colidx['em'][1]
    hdr_to_col = {h: c for c, h in cur_hdrs.items()}

    additions = [(mg, em, ext_row)
                 for mg, em, kind, _, ext_row in selected_rows if kind == 'only_ext']
    deletions = [(mg, em)
                 for mg, em, kind, _, _ in selected_rows if kind == 'only_cur']

    # Einfügen: find_best_row-Simulation (hinter letztem MG/EM kleiner als mg/em)
    def _find_best_row(mg, em):
        for r in range(1, sheet.GetNumberRows()):
            try:
                m = int(float(sheet.GetCellValue(r, mg_col) or '0'))
                e = int(float(sheet.GetCellValue(r, em_col) or '0'))
            except ValueError:
                continue
            if m > mg or (m == mg and e >= em):
                return r
        return sheet.GetNumberRows()

    for mg, em, ext_row in additions:
        row = _find_best_row(mg, em)
        sheet.InsertRows(row)
        sheet.SetValueAutoType(row, mg_col, mg)
        sheet.SetValueAutoType(row, em_col, em)
        for hdr, col in hdr_to_col.items():
            if hdr in (mg_hdr, em_hdr):
                continue
            val = ext_row.get(hdr, '')
            if val:
                sheet.SetValueAutoType(row, col, val)

    # Löschen von unten nach oben
    def _find_cell(mg, em):
        for r in range(1, sheet.GetNumberRows()):
            try:
                m = int(float(sheet.GetCellValue(r, mg_col) or '-1'))
                e = int(float(sheet.GetCellValue(r, em_col) or '-1'))
            except ValueError:
                continue
            if m == mg and e == em:
                return r
        return None

    rows_to_delete = []
    for mg, em in deletions:
        r = _find_cell(mg, em)
        if r is not None:
            rows_to_delete.append(r)
    for r in sorted(rows_to_delete, reverse=True):
        sheet.DeleteRows(r)


# Tabellenstruktur: Spalte 0=MG, Spalte 1=EM, Spalte 2=Q1
_COLIDX = {'mg': [0, 'MG'], 'em': [1, 'EM']}
_CUR_HDRS = {0: 'MG', 1: 'EM', 2: 'Q1'}


def _make_sheet(*rows):
    header = {0: 'MG', 1: 'EM', 2: 'Q1'}
    data_rows = [{0: mg, 1: em} for mg, em in rows]
    return _FakeSheet([header] + data_rows)


def test_apply_addition_inserts_row():
    sheet = _make_sheet((1, 1), (1, 3))
    selected = [(1, 2, 'only_ext', {}, {'MG': 1, 'EM': 2, 'Q1': 'Feb'})]
    _apply_diff_logic(sheet, selected, _COLIDX, _CUR_HDRS)
    mg_em = sheet.rows_as_dicts(0, 1)
    assert (1, 2) in mg_em
    assert len(mg_em) == 3


def test_apply_deletion_removes_row():
    sheet = _make_sheet((1, 1), (2, 1), (3, 1))
    selected = [(2, 1, 'only_cur', {'MG': 2, 'EM': 1}, {})]
    _apply_diff_logic(sheet, selected, _COLIDX, _CUR_HDRS)
    mg_em = sheet.rows_as_dicts(0, 1)
    assert (2, 1) not in mg_em
    assert len(mg_em) == 2


def test_apply_no_selection_leaves_table_unchanged():
    sheet = _make_sheet((1, 1), (2, 1))
    _apply_diff_logic(sheet, [], _COLIDX, _CUR_HDRS)
    mg_em = sheet.rows_as_dicts(0, 1)
    assert mg_em == [(1, 1), (2, 1)]


def test_apply_mixed_additions_and_deletions():
    sheet = _make_sheet((1, 1), (3, 1))
    selected = [
        (2, 1, 'only_ext', {}, {'MG': 2, 'EM': 1, 'Q1': 'x'}),
        (3, 1, 'only_cur', {3: 1}, {}),
    ]
    _apply_diff_logic(sheet, selected, _COLIDX, _CUR_HDRS)
    mg_em = sheet.rows_as_dicts(0, 1)
    assert (2, 1) in mg_em
    assert (3, 1) not in mg_em
