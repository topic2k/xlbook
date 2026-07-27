# -*- coding: utf-8 -*-
# Copyright (C) 2024 Junie

import os

import wx
import pytest

from xlbook import Book
from xlbook.defs import (
    XLBOOK_CELL_TEXT,
    XLBOOK_CELL_NUMBER,
    XLBOOK_CELL_DATE,
    XLBOOK_CELL_BOOLEAN,
    XLBOOK_BORDER_TOP,
    XLBOOK_BORDER_BOTTOM,
    XLBOOK_BORDER_LEFT,
    XLBOOK_BORDER_RIGHT,
)

SAMPLE_XLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'sample.xls')


@pytest.fixture(scope='module')
def wx_app():
    app = wx.App()
    yield app


def _read_sample(book):
    ok = book.read_book(SAMPLE_XLS, select=True)
    assert ok is True
    return book


def test_read_xls_fixture_exists():
    assert os.path.isfile(SAMPLE_XLS), 'sample.xls fixture missing'


def test_read_xls_dispatch_and_sheets(wx_app):
    frame = wx.Frame(None)
    book = Book(frame)
    _read_sample(book)
    # both sheets from the workbook must be imported, in order
    assert book.GetPageCount() == 2
    assert book.GetPageText(0) == 'Data'
    assert book.GetPageText(1) == 'Second'
    frame.Close()


def test_read_xls_values_and_types(wx_app):
    frame = wx.Frame(None)
    book = Book(frame)
    _read_sample(book)
    table = book.GetPage(0).GetTable()

    # text
    assert table.GetType(0, 0) == XLBOOK_CELL_TEXT
    assert table.cells[0][0].value == 'Hello'
    assert table.cells[0][1].value == 'World'

    # numbers
    assert table.GetType(1, 0) == XLBOOK_CELL_NUMBER
    assert table.cells[1][0].value == 42
    assert abs(table.cells[1][1].value - 3.14159) < 1e-6

    # date -> wx.DateTime
    assert table.GetType(2, 0) == XLBOOK_CELL_DATE
    dt = table.cells[2][0].value
    assert isinstance(dt, wx.DateTime)
    assert dt.GetYear() == 2024
    assert dt.GetMonth() == 0  # January (wx months are 0-based)
    assert dt.GetDay() == 15

    # boolean
    assert table.GetType(3, 0) == XLBOOK_CELL_BOOLEAN
    assert table.cells[3][0].value is True

    frame.Close()


def test_read_xls_second_sheet(wx_app):
    frame = wx.Frame(None)
    book = Book(frame)
    _read_sample(book)
    table = book.GetPage(1).GetTable()
    assert table.cells[0][0].value == 'Sheet2'
    assert table.cells[1][0].value == 100
    frame.Close()


def test_read_xls_borders(wx_app):
    frame = wx.Frame(None)
    book = Book(frame)
    _read_sample(book)
    table = book.GetPage(0).GetTable()
    attr = table.cells[4][0].attr
    # the 'Bordered' cell has thin borders on all four sides
    assert attr.HasBorder(XLBOOK_BORDER_TOP)
    assert attr.HasBorder(XLBOOK_BORDER_BOTTOM)
    assert attr.HasBorder(XLBOOK_BORDER_LEFT)
    assert attr.HasBorder(XLBOOK_BORDER_RIGHT)
    frame.Close()
