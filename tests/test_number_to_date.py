# -*- coding: utf-8 -*-
# Copyright (C) 2026 Junie

import wx
import pytest

from xlbook import Book
from xlbook.utils import format_value
from xlbook.defs import (
    XLBOOK_CELL_NUMBER,
    XLBOOK_CELL_DATE,
    XLBOOK_CELL_EMPTY,
    XLBOOK_FORMAT_DATE,
)


@pytest.fixture(scope='module')
def wx_app():
    app = wx.App()
    yield app


def test_number_to_date_conversion(wx_app):
    """When a cell holding an Excel serial number is retyped as a date,
    the numeric value must be converted into the corresponding wx.DateTime
    instead of staying a plain number (which rendered as '### Datum ###')."""
    frame = wx.Frame(None)
    book = Book(frame)
    book.create()
    sheet = book.add_sheet('Data', nrows=5, ncols=5)
    table = sheet.GetTable()

    # a numeric cell holding the Excel serial number for 2026-05-11
    table.AddCell(0, 0)
    table.SetType(0, 0, XLBOOK_CELL_NUMBER)
    table.SetValue(0, 0, 46153)
    assert table.GetType(0, 0) == XLBOOK_CELL_NUMBER
    assert table.cells[0][0].value == 46153

    # user changes the format/type to date
    table.SetFormatType(0, 0, XLBOOK_FORMAT_DATE)
    table.SetType(0, 0, XLBOOK_CELL_DATE)

    dt = table.cells[0][0].value
    assert isinstance(dt, wx.DateTime)
    assert dt.GetYear() == 2026
    assert dt.GetMonth() == 4  # May (wx months are 0-based)
    assert dt.GetDay() == 11
    frame.Close()


def test_number_to_date_conversion_float(wx_app):
    """Float serial numbers must be converted as well."""
    frame = wx.Frame(None)
    book = Book(frame)
    book.create()
    sheet = book.add_sheet('Data', nrows=5, ncols=5)
    table = sheet.GetTable()

    table.AddCell(0, 0)
    table.SetType(0, 0, XLBOOK_CELL_NUMBER)
    table.SetValue(0, 0, 46064.0)  # 2026-02-11
    table.SetType(0, 0, XLBOOK_CELL_DATE)

    dt = table.cells[0][0].value
    assert isinstance(dt, wx.DateTime)
    assert dt.GetYear() == 2026
    assert dt.GetMonth() == 1  # February
    assert dt.GetDay() == 11
    frame.Close()


def test_empty_cell_to_date_stays_empty(wx_app):
    """Empty cells that are re-formatted as date must stay visually empty
    instead of rendering the '### Datum ###' placeholder."""
    frame = wx.Frame(None)
    book = Book(frame)
    book.create()
    sheet = book.add_sheet('Data', nrows=5, ncols=5)
    table = sheet.GetTable()

    table.AddCell(0, 0)
    # empty cell (no value) formatted/typed as date
    table.SetType(0, 0, XLBOOK_CELL_EMPTY)
    table.SetValue(0, 0, '')
    table.SetFormatType(0, 0, XLBOOK_FORMAT_DATE)
    table.SetType(0, 0, XLBOOK_CELL_DATE)

    cell = table.cells[0][0]
    assert not isinstance(cell.value, wx.DateTime)
    assert format_value(cell) == ''
    frame.Close()
