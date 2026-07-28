# -*- coding: utf-8 -*-
# Copyright (C) 2026 Junie

import wx
import wx.adv
import pytest
from xlbook import Book
from xlbook.defs import XLBOOK_CELL_DATE


@pytest.fixture(scope='module')
def wx_app():
    app = wx.App()
    yield app


def _find_datepickers(window, acc):
    for child in window.GetChildren():
        if isinstance(child, wx.adv.DatePickerCtrl):
            acc.append(child)
        _find_datepickers(child, acc)
    return acc


def test_close_with_stray_pushed_handler(wx_app):
    """Regression: closing a sheet must not raise the wxWidgets assertion
    "any pushed event handlers must have been removed" when a stray event
    handler is still pushed onto the grid (e.g. a lingering cell-editor
    event handler)."""
    frame = wx.Frame(None)
    book = Book(frame)
    book.add_sheet("Test", 10, 10)
    grid = book.GetCurrentPage()

    # Simulate a leftover pushed event handler on the grid, which reproduces
    # the assertion in wxWindowBase::~wxWindowBase during DeletePage.
    grid.PushEventHandler(wx.EvtHandler())
    assert grid.GetEventHandler() is not grid

    # Must not raise.
    book.close()
    assert book.GetPageCount() == 0

    frame.Destroy()


def test_close_with_stray_pushed_handler_on_child(wx_app):
    """Regression: closing a sheet must not raise the wxWidgets assertion
    "any pushed event handlers must have been removed" when a stray event
    handler is still pushed onto a *child* window of the grid (e.g. the
    DatePickerCtrl of a cached XLDateEditor after editing a date cell)."""
    frame = wx.Frame(None)
    book = Book(frame)
    book.add_sheet("Test", 10, 10)
    grid = book.GetCurrentPage()

    # Simulate the cached date-editor control: a child window of the grid that
    # still carries a pushed event handler at teardown time.
    child = wx.Window(grid)
    child.PushEventHandler(wx.EvtHandler())
    assert child.GetEventHandler() is not child

    # Must not raise.
    book.close()
    assert book.GetPageCount() == 0

    frame.Destroy()


def test_close_with_multiple_stray_handlers(wx_app):
    """Regression: closing must not raise the assertion
    "cannot pop the wxWindow itself" (wxWindowBase::PopEventHandler). When
    several handlers are pushed on the grid, the cleanup loop must stop at the
    bottom of the handler stack detected via GetNextHandler() (not via a
    Python `is` identity check, which fails because wxPython wraps the same
    C++ object in a new proxy each call and would over-pop the window's /
    wxGrid's own internal handler)."""
    frame = wx.Frame(None)
    book = Book(frame)
    book.add_sheet("Test", 10, 10)
    grid = book.GetCurrentPage()

    grid.PushEventHandler(wx.EvtHandler())
    grid.PushEventHandler(wx.EvtHandler())
    grid.PushEventHandler(wx.EvtHandler())

    # Must not raise.
    book.close()
    assert book.GetPageCount() == 0

    frame.Destroy()


def test_close_plain(wx_app):
    """A normal close (no stray handler) still works and does not over-pop
    wxGrid's own internal event handler."""
    frame = wx.Frame(None)
    book = Book(frame)
    book.add_sheet("Test", 10, 10)

    book.close()
    assert book.GetPageCount() == 0

    frame.Destroy()


def test_delete_destroys_cached_date_editor(wx_app):
    """Regression: editing a date cell makes wxGrid cache an XLDateEditor whose
    DatePickerCtrl (a child window of the grid) keeps the pushed cell-editor
    event handler. If that control is only destroyed while the window
    hierarchy is torn down, the window destructor asserts "any pushed event
    handlers must have been removed" (and in a GUI/release build this surfaces
    as an access violation). Sheet.delete() must therefore destroy the cached
    editor control cleanly (via wxGrid's own DestroyControl) while the grid is
    still alive."""
    frame = wx.Frame(None)
    book = Book(frame)
    book.add_sheet("Test", 20, 20)
    grid = book.GetCurrentPage()
    frame.Show()

    grid.SetCellType(2, 2, XLBOOK_CELL_DATE)
    grid.SetGridCursor(2, 2)
    grid.EnableCellEditControl()
    wx.SafeYield()
    grid.DisableCellEditControl()
    wx.SafeYield()

    # The cached editor's DatePickerCtrl still exists as a child window.
    assert len(_find_datepickers(grid, [])) == 1

    # delete() must destroy the cached editor control cleanly.
    grid.delete()
    wx.SafeYield()
    assert len(_find_datepickers(grid, [])) == 0

    # Closing/destroying afterwards must not raise (no lingering handler).
    book.close()
    assert book.GetPageCount() == 0
    frame.Destroy()
    wx.SafeYield()


def test_close_after_date_cell_edit(wx_app):
    """Regression (end-to-end): the reported crash — load/edit a date cell,
    activate the date picker, then close — must not crash the application."""
    frame = wx.Frame(None)
    book = Book(frame)
    book.add_sheet("Test", 20, 20)
    grid = book.GetCurrentPage()
    frame.Show()

    grid.SetCellType(3, 4, XLBOOK_CELL_DATE)
    grid.SetGridCursor(3, 4)
    grid.EnableCellEditControl()
    wx.SafeYield()

    # Close while the date editor was used (control still cached).
    book.close()
    assert book.GetPageCount() == 0

    frame.Destroy()
    # Pump events so any deferred/focus-driven teardown would surface here.
    for _ in range(6):
        wx.SafeYield()
