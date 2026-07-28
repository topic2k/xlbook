# -*- coding: utf-8 -*-
# Copyright (C) 2026 Junie

"""Tests fuer den Zelltyp-Wechsel (Datum <-> Text <-> Zahl).

Regressionsfall: Eine Zelle wurde auf Datum umgestellt und spaeter wieder auf
Text. Sie oeffnete beim Anklicken weiterhin den Datepicker (statt eines
Textfelds), und der Datumswert wurde nicht gemaess Formatstring in Text
gewandelt. Ausserdem duerfen andere Typwechsel keinen Nicht-String-/Nicht-Zahl-
Wert in der Zelle hinterlassen.
"""

import wx
import pytest

from xlbook import Book
from xlbook.utils import format_value
from xlbook.gridtable import cell_type_from_format_type
from xlbook.defs import (
    XLBOOK_CELL_NUMBER,
    XLBOOK_CELL_DATE,
    XLBOOK_CELL_TEXT,
    XLBOOK_FORMAT_DATE,
    XLBOOK_FORMAT_TIME,
    XLBOOK_FORMAT_NUMBER,
    XLBOOK_FORMAT_TEXT,
    XLBOOK_FORMAT_GENERAL,
    XLBOOK_FORMAT_CUSTOM,
    XLBOOK_FORMAT_UNKNOWN,
)


@pytest.fixture(scope='module')
def wx_app():
    app = wx.App()
    yield app


def _table():
    frame = wx.Frame(None)
    book = Book(frame)
    book.create()
    sheet = book.add_sheet('Data', nrows=5, ncols=5)
    return frame, sheet.GetTable()


def test_date_to_text_converts_value_and_editor(wx_app):
    """Kern des Issues: Datum -> Text wandelt den Datumswert per Formatstring
    in einen String und entfernt den Datums-Editor (Datepicker)."""
    frame, table = _table()
    try:
        table.AddCell(0, 0)
        table.SetType(0, 0, XLBOOK_CELL_NUMBER)
        table.SetValue(0, 0, 46153)  # Excel-Seriennummer fuer 2026-05-11
        table.SetFormatType(0, 0, XLBOOK_FORMAT_DATE)
        table.SetFormatStr(0, 0, 'DD.MM.YYYY')
        table.SetType(0, 0, XLBOOK_CELL_DATE)

        cell = table.cells[0][0]
        assert isinstance(cell.value, wx.DateTime)
        assert cell.attr.HasEditor()  # Datepicker aktiv

        # Wechsel zurueck auf Text
        table.SetFormatType(0, 0, XLBOOK_FORMAT_TEXT)
        table.SetType(0, 0, XLBOOK_CELL_TEXT)

        cell = table.cells[0][0]
        assert cell.type == XLBOOK_CELL_TEXT
        assert isinstance(cell.value, str)
        assert cell.value == '11.05.2026'
        # Kein Datums-Editor mehr -> Zelle oeffnet ein normales Textfeld.
        assert not cell.attr.HasEditor()
        # GetValue darf niemals ein wx.DateTime an den Renderer geben.
        assert isinstance(table.GetValue(0, 0), str)
        assert format_value(cell) == '11.05.2026'
    finally:
        frame.Close()


def test_date_to_number_converts_to_serial(wx_app):
    """Datum -> Zahl: der Wert wird in die Excel-Seriennummer zurueckgewandelt
    (Round-Trip), statt ein wx.DateTime in einer Zahl-Zelle zu belassen."""
    frame, table = _table()
    try:
        table.AddCell(0, 0)
        table.SetType(0, 0, XLBOOK_CELL_NUMBER)
        table.SetValue(0, 0, 46153)
        table.SetType(0, 0, XLBOOK_CELL_DATE)
        assert isinstance(table.cells[0][0].value, wx.DateTime)

        table.SetType(0, 0, XLBOOK_CELL_NUMBER)
        cell = table.cells[0][0]
        assert cell.type == XLBOOK_CELL_NUMBER
        assert not isinstance(cell.value, wx.DateTime)
        assert cell.value == 46153
        # format_value darf nicht abstuerzen und liefert eine Zahl als Text.
        assert format_value(cell) == '46153'
    finally:
        frame.Close()


def test_number_to_text_converts_to_string(wx_app):
    """Zahl -> Text: der Zahlenwert wird gemaess Formatstring als String
    abgelegt (kein int/float in einer Text-Zelle)."""
    frame, table = _table()
    try:
        table.AddCell(0, 0)
        table.SetType(0, 0, XLBOOK_CELL_NUMBER)
        table.SetValue(0, 0, 1234)

        table.SetType(0, 0, XLBOOK_CELL_TEXT)
        cell = table.cells[0][0]
        assert cell.type == XLBOOK_CELL_TEXT
        assert isinstance(cell.value, str)
        assert cell.value == '1234'
        assert isinstance(table.GetValue(0, 0), str)
    finally:
        frame.Close()


def test_time_to_text_uses_dt_format(wx_app):
    """Uhrzeit-Format -> Text: auch Zeitwerte werden per dt_format_str in Text
    gewandelt."""
    frame, table = _table()
    try:
        table.AddCell(0, 0)
        table.cells[0][0].value = wx.DateTime.FromDMY(11, 4, 2026, 8, 30, 0)
        table.SetFormatType(0, 0, XLBOOK_FORMAT_TIME)
        table.SetFormatStr(0, 0, 'HH:MM')
        table.SetType(0, 0, XLBOOK_CELL_DATE)
        assert table.cells[0][0].attr.HasEditor()

        table.SetFormatType(0, 0, XLBOOK_FORMAT_TEXT)
        table.SetType(0, 0, XLBOOK_CELL_TEXT)
        cell = table.cells[0][0]
        assert isinstance(cell.value, str)
        assert cell.value == '08:30'
        assert not cell.attr.HasEditor()
    finally:
        frame.Close()


def test_empty_date_to_text_stays_empty(wx_app):
    """Eine leere, als Datum formatierte Zelle bleibt beim Wechsel auf Text
    leer (kein '### Datum ###', kein Nicht-String)."""
    frame, table = _table()
    try:
        table.AddCell(0, 0)
        table.SetValue(0, 0, '')
        table.SetFormatType(0, 0, XLBOOK_FORMAT_DATE)
        table.SetType(0, 0, XLBOOK_CELL_DATE)

        table.SetFormatType(0, 0, XLBOOK_FORMAT_TEXT)
        table.SetType(0, 0, XLBOOK_CELL_TEXT)
        cell = table.cells[0][0]
        assert cell.value == ''
        assert format_value(cell) == ''
    finally:
        frame.Close()


def test_cell_type_from_format_type_mapping(wx_app):
    assert cell_type_from_format_type(XLBOOK_FORMAT_TEXT) == XLBOOK_CELL_TEXT
    assert cell_type_from_format_type(XLBOOK_FORMAT_DATE) == XLBOOK_CELL_DATE
    assert cell_type_from_format_type(XLBOOK_FORMAT_TIME) == XLBOOK_CELL_DATE
    assert cell_type_from_format_type(XLBOOK_FORMAT_NUMBER) == XLBOOK_CELL_NUMBER
    assert cell_type_from_format_type(XLBOOK_FORMAT_GENERAL) == XLBOOK_CELL_TEXT
    # Benutzerdefiniert wird anhand des Formatstrings geraten
    assert cell_type_from_format_type(XLBOOK_FORMAT_CUSTOM, '0.00') == XLBOOK_CELL_NUMBER
    assert cell_type_from_format_type(XLBOOK_FORMAT_CUSTOM, 'DD.MM.YYYY') == XLBOOK_CELL_DATE
    assert cell_type_from_format_type(XLBOOK_FORMAT_CUSTOM, 'HH:MM:SS') == XLBOOK_CELL_DATE
    assert cell_type_from_format_type(XLBOOK_FORMAT_CUSTOM, '@') == XLBOOK_CELL_TEXT
    # Unbekannt -> Typ unveraendert lassen
    assert cell_type_from_format_type(XLBOOK_FORMAT_UNKNOWN) is None
