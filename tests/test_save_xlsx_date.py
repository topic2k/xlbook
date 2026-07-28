# -*- coding: utf-8 -*-
# Copyright (C) 2026 Junie

"""Regression tests for saving date cells to .xlsx.

`Book._save_xlsx` used to call `wx.wxdate2pydate()` unconditionally for every
cell typed as `XLBOOK_CELL_DATE`. When such a cell did not actually hold a
`wx.DateTime` (e.g. an empty date cell, or a cell whose value is a plain
python datetime), `wx.wxdate2pydate` raised an `AssertionError`, crashing the
whole save operation. These tests make sure saving works regardless of the
concrete value type stored in a date-typed cell.
"""

import datetime
import os
import tempfile

import openpyxl
import pytest
import wx

from xlbook import Book
from xlbook.defs import (
    XLBOOK_CELL_DATE,
    XLBOOK_CELL_EMPTY,
    XLBOOK_FORMAT_DATE,
)


@pytest.fixture(scope='module')
def wx_app():
    app = wx.App()
    yield app


def _make_book():
    frame = wx.Frame(None)
    book = Book(frame)
    book.create()
    sheet = book.add_sheet('Data', nrows=5, ncols=5)
    return frame, book, sheet.GetTable()


def _save_and_read(book, cell_ref='A1'):
    fd, path = tempfile.mkstemp(suffix='.xlsx')
    os.close(fd)
    try:
        book.save(path)
        wb = openpyxl.load_workbook(path)
        ws = wb.active
        return ws[cell_ref].value
    finally:
        os.remove(path)


def test_save_valid_wx_datetime(wx_app):
    """A proper wx.DateTime in a date cell is written as a python datetime."""
    frame, book, table = _make_book()
    table.AddCell(0, 0)
    table.SetFormatType(0, 0, XLBOOK_FORMAT_DATE)
    table.SetType(0, 0, XLBOOK_CELL_DATE)
    table.cells[0][0].value = wx.DateTime.FromDMY(11, 4, 2026)  # 2026-05-11

    value = _save_and_read(book)
    assert isinstance(value, datetime.datetime)
    assert (value.year, value.month, value.day) == (2026, 5, 11)
    frame.Close()


def test_save_empty_date_cell_does_not_crash(wx_app):
    """An empty cell typed as date must not crash the .xlsx writer."""
    frame, book, table = _make_book()
    table.AddCell(0, 0)
    table.SetType(0, 0, XLBOOK_CELL_EMPTY)
    table.SetValue(0, 0, '')
    table.SetFormatType(0, 0, XLBOOK_FORMAT_DATE)
    table.SetType(0, 0, XLBOOK_CELL_DATE)

    # Must not raise AssertionError.
    value = _save_and_read(book)
    assert value in (None, '')
    frame.Close()


def test_save_python_datetime_value(wx_app):
    """A native python datetime stored in a date cell is written as-is."""
    frame, book, table = _make_book()
    table.AddCell(0, 0)
    table.SetFormatType(0, 0, XLBOOK_FORMAT_DATE)
    table.SetType(0, 0, XLBOOK_CELL_DATE)
    table.cells[0][0].value = datetime.datetime(2026, 5, 11, 8, 30)

    value = _save_and_read(book)
    assert isinstance(value, datetime.datetime)
    assert (value.year, value.month, value.day) == (2026, 5, 11)
    frame.Close()
