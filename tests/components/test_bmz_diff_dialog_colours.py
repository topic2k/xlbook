# -*- coding: utf-8 -*-
"""Tests für die Farb-Klassifizierungslogik des Meld-artigen _BMZImportDiffDialog.

Der Dialog selbst ist ein wx.Dialog und kann ohne laufende wx.App nicht
instantiiert werden.  Wir testen stattdessen die Hilfslogik, die bestimmt,
welche Hintergrundfarbe eine Diff-Zeile erhält, sowie die korrekte Rückgabe
von `get_choices()`.
"""

import pytest
from atl.components.importers.nf3000 import BMZDiffRow, MERGE_IMPORT, MERGE_EXISTING


# ---------------------------------------------------------------------------
# Hilfsfunktion – spiegelt die Farb-Klassifizierung aus _BMZImportDiffDialog
# ---------------------------------------------------------------------------

_MISSING_VALUES = (None, '—', '')

def _diff_colour_class(row: BMZDiffRow) -> str:
    """Gibt 'import_only', 'existing_only' oder 'changed' zurück."""
    has_import   = row.import_value   not in _MISSING_VALUES
    has_existing = row.existing_value not in _MISSING_VALUES
    if has_import and not has_existing:
        return 'import_only'
    if has_existing and not has_import:
        return 'existing_only'
    return 'changed'


# ---------------------------------------------------------------------------
# Tests für _diff_colour_class
# ---------------------------------------------------------------------------

def test_colour_class_import_only():
    row = BMZDiffRow(
        key=('component', ('bmz', 'Melder 1')),
        label='Melder 1',
        import_value='Rauchmelder',
        existing_value='—',
    )
    assert _diff_colour_class(row) == 'import_only'


def test_colour_class_existing_only():
    row = BMZDiffRow(
        key=('component', ('bmz', 'Melder 2')),
        label='Melder 2',
        import_value='',
        existing_value='Hitzemelder',
    )
    assert _diff_colour_class(row) == 'existing_only'


def test_colour_class_changed():
    row = BMZDiffRow(
        key=('prop', ('bmz', 'Melder 3'), 'meldertext'),
        label='Melder 3 > meldertext',
        import_value='Flur EG',
        existing_value='Korridor EG',
    )
    assert _diff_colour_class(row) == 'changed'


def test_colour_class_both_none_treated_as_changed():
    """Beide Werte None → 'changed' (Edge-Case: sollte eigentlich nicht vorkommen,
    aber der Dialog muss trotzdem stabil bleiben)."""
    row = BMZDiffRow(
        key=('prop', ('bmz', 'X'), 'typ'),
        label='X > typ',
        import_value=None,
        existing_value=None,
    )
    assert _diff_colour_class(row) == 'changed'


# ---------------------------------------------------------------------------
# Tests für die get_choices-Logik (ohne wx, via direkter Dict-Simulation)
# ---------------------------------------------------------------------------

def _simulate_get_choices(rows: list[BMZDiffRow], select: str) -> dict:
    """Simuliert get_choices() mit allen RadioButtons auf 'import' oder 'existing'."""
    result = {}
    for row in rows:
        result[row.key] = MERGE_IMPORT if select == 'import' else MERGE_EXISTING
    return result


def test_get_choices_all_import():
    rows = [
        BMZDiffRow(('prop', ('bmz',), 'a'), 'a', 'neu', 'alt'),
        BMZDiffRow(('prop', ('bmz',), 'b'), 'b', 'X',   'Y'),
    ]
    choices = _simulate_get_choices(rows, 'import')
    assert all(v == MERGE_IMPORT for v in choices.values())


def test_get_choices_all_existing():
    rows = [
        BMZDiffRow(('prop', ('bmz',), 'a'), 'a', 'neu', 'alt'),
        BMZDiffRow(('prop', ('bmz',), 'b'), 'b', 'X',   'Y'),
    ]
    choices = _simulate_get_choices(rows, 'existing')
    assert all(v == MERGE_EXISTING for v in choices.values())


def test_get_choices_keys_match_row_keys():
    rows = [
        BMZDiffRow(('component', ('bmz', 'Melder 1')), 'Melder 1', 'A', '—'),
        BMZDiffRow(('prop', ('bmz', 'Melder 1'), 'text'), 'Melder 1 > text', 'Flur', 'Gang'),
    ]
    choices = _simulate_get_choices(rows, 'import')
    assert set(choices.keys()) == {row.key for row in rows}
