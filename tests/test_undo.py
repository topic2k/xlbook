# -*- coding: utf-8 -*-
# Copyright (C) 2024 Junie

import wx

from xlbook import Book, XLCell, UndoManager
from xlbook.defs import XLBOOK_UNDO_MAX_DEPTH, EVT_XLBOOK_HISTORY_CHANGED
from xlbook.undo import (
    Command, CellRegionCommand, ResizeCommand, snapshot_cells, restore_cells,
)


class _FakeSizeEvent:
    """Minimales EVT_GRID_*_SIZE-Ersatzobjekt für die Größen-Tests."""

    def __init__(self, index):
        self._index = index

    def GetRowOrCol(self):
        return self._index

    def Skip(self):
        pass


def _make_sheet():
    frame = wx.Frame(None)
    book = Book(frame)
    book.add_sheet('Test', 10, 10)
    grid = book.GetCurrentPage()
    return frame, book, grid, grid.GetTable()


class _RecordingCommand(Command):
    """Einfaches Kommando für die reinen Stack-Tests."""

    def __init__(self, log, name):
        super().__init__(label=name)
        self._log = log
        self._name = name

    def undo(self):
        self._log.append(('undo', self._name))

    def redo(self):
        self._log.append(('redo', self._name))


class TestUndoManagerStack:

    def test_empty_stack_is_noop(self, wx_app):
        mgr = UndoManager()
        assert mgr.can_undo() is False
        assert mgr.can_redo() is False
        # Undo/Redo auf leerem Stapel darf nicht auslösen und liefert False
        assert mgr.undo() is False
        assert mgr.redo() is False

    def test_push_undo_redo(self, wx_app):
        log = []
        mgr = UndoManager()
        mgr.push(_RecordingCommand(log, 'A'))
        assert mgr.can_undo() is True
        assert mgr.can_redo() is False
        assert mgr.undo_label() == 'A'

        assert mgr.undo() is True
        assert log == [('undo', 'A')]
        assert mgr.can_undo() is False
        assert mgr.can_redo() is True
        assert mgr.redo_label() == 'A'

        assert mgr.redo() is True
        assert log == [('undo', 'A'), ('redo', 'A')]
        assert mgr.can_undo() is True
        assert mgr.can_redo() is False

    def test_push_clears_redo_stack(self, wx_app):
        log = []
        mgr = UndoManager()
        mgr.push(_RecordingCommand(log, 'A'))
        mgr.undo()
        assert mgr.can_redo() is True
        # Neue Änderung nach einem Undo verwirft den Redo-Stapel
        mgr.push(_RecordingCommand(log, 'B'))
        assert mgr.can_redo() is False

    def test_max_depth_trims_oldest(self, wx_app):
        log = []
        mgr = UndoManager(max_depth=3)
        for name in 'ABCDE':
            mgr.push(_RecordingCommand(log, name))
        # Nur die letzten drei Kommandos bleiben erhalten
        assert len(mgr._undo_stack) == 3
        assert mgr.undo_label() == 'E'
        assert [c.label for c in mgr._undo_stack] == ['C', 'D', 'E']

    def test_default_max_depth(self, wx_app):
        mgr = UndoManager()
        assert mgr.max_depth == XLBOOK_UNDO_MAX_DEPTH

    def test_clear(self, wx_app):
        log = []
        mgr = UndoManager()
        mgr.push(_RecordingCommand(log, 'A'))
        mgr.undo()
        mgr.clear()
        assert mgr.can_undo() is False
        assert mgr.can_redo() is False
        assert mgr.undo_label() == ''
        assert mgr.redo_label() == ''


class TestSnapshotRoundtrip:

    def test_xlcell_copy_is_deep(self, wx_app):
        cell = XLCell()
        cell.value = 'hello'
        cell.attr.SetTextColour(wx.RED)
        clone = cell.copy()
        assert clone.value == 'hello'
        assert clone is not cell
        assert clone.attr is not cell.attr
        # Mutation der Kopie darf das Original nicht verändern
        clone.value = 'world'
        assert cell.value == 'hello'

    def test_snapshot_restore_roundtrip(self, wx_app):
        frame = wx.Frame(None)
        book = Book(frame)
        book.add_sheet('Test', 10, 10)
        grid = book.GetCurrentPage()
        table = grid.GetTable()

        table.SetValueAutoType(1, 1, 'original')
        coords = [(1, 1)]
        before = snapshot_cells(table, coords)

        table.SetValueAutoType(1, 1, 'changed')
        assert table.GetValue(1, 1) == 'changed'

        restore_cells(table, before)
        assert table.GetValue(1, 1) == 'original'

        frame.Close()

    def test_restore_uses_fresh_copies(self, wx_app):
        frame = wx.Frame(None)
        book = Book(frame)
        book.add_sheet('Test', 10, 10)
        grid = book.GetCurrentPage()
        table = grid.GetTable()

        table.SetValueAutoType(2, 2, 'snap')
        snap = snapshot_cells(table, [(2, 2)])

        # Erste Wiederherstellung
        table.SetValueAutoType(2, 2, 'other')
        restore_cells(table, snap)
        assert table.GetValue(2, 2) == 'snap'

        # Ändern und erneut wiederherstellen -> Schnappschuss bleibt gültig
        table.SetValueAutoType(2, 2, 'other2')
        restore_cells(table, snap)
        assert table.GetValue(2, 2) == 'snap'

        frame.Close()


class TestSheetCellEditUndo:

    def test_paste_undo_redo(self, wx_app):
        frame, book, grid, table = _make_sheet()

        grid.OnPaste(3, 3, 'hello')
        assert table.GetValue(3, 3) == 'hello'
        assert grid.undo_manager.can_undo() is True
        assert grid.undo_manager.can_redo() is False

        grid.do_undo()
        assert table.GetValue(3, 3) == ''
        assert grid.undo_manager.can_undo() is False
        assert grid.undo_manager.can_redo() is True

        grid.do_redo()
        assert table.GetValue(3, 3) == 'hello'
        assert grid.undo_manager.can_undo() is True
        assert grid.undo_manager.can_redo() is False

        frame.Close()

    def test_value_edit_command_restores_value_and_type(self, wx_app):
        frame, book, grid, table = _make_sheet()

        table.SetValueAutoType(4, 4, 'text')
        before = snapshot_cells(table, [(4, 4)])

        table.SetValueAutoType(4, 4, 123.0)
        after = snapshot_cells(table, [(4, 4)])
        grid.undo_manager.push(
            CellRegionCommand(table, before, after, label='Wert ändern')
        )
        assert table.GetCell(4, 4).value == 123.0

        grid.do_undo()
        assert table.GetCell(4, 4).value == 'text'

        grid.do_redo()
        assert table.GetCell(4, 4).value == 123.0

        frame.Close()

    def test_format_region_undo_redo_single_step(self, wx_app):
        frame, book, grid, table = _make_sheet()
        coords = [(1, 1), (1, 2)]

        assert grid.GetCellFont(1, 1).GetWeight() != wx.FONTWEIGHT_BOLD

        before = snapshot_cells(table, coords)
        for row, col in coords:
            table.EnsureOwnAttr(row, col)
            fnt = grid.GetCellFont(row, col)
            fnt.SetWeight(wx.FONTWEIGHT_BOLD)
            grid.SetCellFont(row, col, fnt)
        after = snapshot_cells(table, coords)
        grid.undo_manager.push(
            CellRegionCommand(table, before, after, label='Zellen formatieren')
        )

        assert grid.GetCellFont(1, 1).GetWeight() == wx.FONTWEIGHT_BOLD
        assert grid.GetCellFont(1, 2).GetWeight() == wx.FONTWEIGHT_BOLD

        # Ein einzelner Undo-Schritt betrifft beide Zellen.
        grid.do_undo()
        assert grid.GetCellFont(1, 1).GetWeight() != wx.FONTWEIGHT_BOLD
        assert grid.GetCellFont(1, 2).GetWeight() != wx.FONTWEIGHT_BOLD
        assert grid.undo_manager.can_undo() is False

        grid.do_redo()
        assert grid.GetCellFont(1, 1).GetWeight() == wx.FONTWEIGHT_BOLD
        assert grid.GetCellFont(1, 2).GetWeight() == wx.FONTWEIGHT_BOLD

        frame.Close()

    def test_new_edit_clears_redo(self, wx_app):
        frame, book, grid, table = _make_sheet()

        grid.OnPaste(0, 0, 'a')
        grid.do_undo()
        assert grid.undo_manager.can_redo() is True

        grid.OnPaste(1, 1, 'b')
        assert grid.undo_manager.can_redo() is False

        frame.Close()


class TestStructuralUndo:

    def test_delete_row_undo_restores_content(self, wx_app):
        frame, book, grid, table = _make_sheet()
        for c in range(3):
            table.SetValueAutoType(3, c, 'r3c%d' % c)
        n0 = grid.GetNumberRows()

        grid.OnDeleteRow(3)
        assert grid.GetNumberRows() == n0 - 1

        grid.do_undo()
        assert grid.GetNumberRows() == n0
        assert table.GetValue(3, 0) == 'r3c0'
        assert table.GetValue(3, 2) == 'r3c2'

        grid.do_redo()
        assert grid.GetNumberRows() == n0 - 1

        frame.Close()

    def test_insert_row_reversible(self, wx_app):
        frame, book, grid, table = _make_sheet()
        n0 = grid.GetNumberRows()

        grid.OnInsertRow(2, 0)
        assert grid.GetNumberRows() == n0 + 1

        grid.do_undo()
        assert grid.GetNumberRows() == n0

        grid.do_redo()
        assert grid.GetNumberRows() == n0 + 1

        frame.Close()

    def test_append_row_reversible(self, wx_app):
        frame, book, grid, table = _make_sheet()
        n0 = grid.GetNumberRows()

        grid.OnAppendRow(0)
        assert grid.GetNumberRows() == n0 + 1

        grid.do_undo()
        assert grid.GetNumberRows() == n0

        grid.do_redo()
        assert grid.GetNumberRows() == n0 + 1

        frame.Close()

    def test_delete_rows_across_unmaterialized_rows(self, wx_app):
        frame, book, grid, table = _make_sheet()
        table.SetValueAutoType(0, 0, 'keep')
        table.SetValueAutoType(1, 0, 'delete')
        assert len(table.cells) == 2

        assert table.DeleteRows(1, 20) is True
        assert grid.GetNumberRows() == 1
        assert len(table.cells) == 1
        assert table.GetValue(0, 0) == 'keep'
        assert table.DeleteRows(1, 1) is False

        frame.Close()

    def test_delete_col_undo_restores_content(self, wx_app):
        frame, book, grid, table = _make_sheet()
        for r in range(3):
            table.SetValueAutoType(r, 2, 'r%dc2' % r)
        n0 = grid.GetNumberCols()

        grid.OnDeleteCol(2)
        assert grid.GetNumberCols() == n0 - 1

        grid.do_undo()
        assert grid.GetNumberCols() == n0
        assert table.GetValue(0, 2) == 'r0c2'
        assert table.GetValue(2, 2) == 'r2c2'

        grid.do_redo()
        assert grid.GetNumberCols() == n0 - 1

        frame.Close()

    def test_insert_col_reversible(self, wx_app):
        frame, book, grid, table = _make_sheet()
        n0 = grid.GetNumberCols()

        grid.OnInsertCol(1, 0)
        assert grid.GetNumberCols() == n0 + 1

        grid.do_undo()
        assert grid.GetNumberCols() == n0

        grid.do_redo()
        assert grid.GetNumberCols() == n0 + 1

        frame.Close()

    def test_append_col_reversible(self, wx_app):
        frame, book, grid, table = _make_sheet()
        n0 = grid.GetNumberCols()

        grid.OnAppendCol(0)
        assert grid.GetNumberCols() == n0 + 1

        grid.do_undo()
        assert grid.GetNumberCols() == n0

        grid.do_redo()
        assert grid.GetNumberCols() == n0 + 1

        frame.Close()

    def test_merge_undo_redo(self, wx_app):
        frame, book, grid, table = _make_sheet()

        grid.OnMergeCells(1, 1, 2, 2)
        assert grid.merged_cells.get((1, 1)) == (2, 2)

        grid.do_undo()
        assert (1, 1) not in grid.merged_cells

        grid.do_redo()
        assert grid.merged_cells.get((1, 1)) == (2, 2)

        frame.Close()

    def test_unmerge_undo_redo(self, wx_app):
        frame, book, grid, table = _make_sheet()

        grid.OnMergeCells(3, 3, 4, 4)
        assert grid.merged_cells.get((3, 3)) == (2, 2)
        # Historie leeren, damit nur der Unmerge-Schritt getestet wird.
        grid.undo_manager.clear()

        grid.OnUnmergeCells(3, 3)
        assert (3, 3) not in grid.merged_cells

        grid.do_undo()
        assert grid.merged_cells.get((3, 3)) == (2, 2)

        grid.do_redo()
        assert (3, 3) not in grid.merged_cells

        frame.Close()


class TestBookFormattingUndo:

    def test_bold_selection_single_step(self, wx_app):
        frame, book, grid, table = _make_sheet()
        grid.SelectBlock(0, 0, 1, 1)

        book.set_selection_bold()
        for r in range(2):
            for c in range(2):
                assert grid.GetCellFont(r, c).GetWeight() == wx.FONTWEIGHT_BOLD
        assert grid.undo_manager.can_undo() is True

        # Ein einzelner Undo-Schritt stellt alle Zellen wieder her.
        grid.do_undo()
        for r in range(2):
            for c in range(2):
                assert grid.GetCellFont(r, c).GetWeight() != wx.FONTWEIGHT_BOLD
        assert grid.undo_manager.can_undo() is False

        grid.do_redo()
        for r in range(2):
            for c in range(2):
                assert grid.GetCellFont(r, c).GetWeight() == wx.FONTWEIGHT_BOLD

        frame.Close()

    def test_background_colour_undo(self, wx_app):
        frame, book, grid, table = _make_sheet()
        grid.SelectBlock(2, 2, 2, 3)

        book.set_selection_background_colour(wx.RED)
        assert grid.GetCellBackgroundColour(2, 2).Get()[:3] == wx.RED.Get()[:3]
        assert grid.undo_manager.can_undo() is True

        grid.do_undo()
        assert grid.GetCellBackgroundColour(2, 2).Get()[:3] != wx.RED.Get()[:3]

        grid.do_redo()
        assert grid.GetCellBackgroundColour(2, 2).Get()[:3] == wx.RED.Get()[:3]

        frame.Close()


class TestLabelsAndEvents:

    def test_labels_and_enabled_state(self, wx_app):
        frame, book, grid, table = _make_sheet()
        mgr = grid.undo_manager

        # Leerer Zustand: neutrale Labels, deaktiviert.
        assert mgr.can_undo() is False
        assert mgr.can_redo() is False
        assert mgr.undo_label() == ''
        assert mgr.redo_label() == ''

        grid.OnPaste(0, 0, 'x')
        assert mgr.can_undo() is True
        assert mgr.undo_label() == 'Einfügen'

        grid.do_undo()
        assert mgr.can_undo() is False
        assert mgr.can_redo() is True
        assert mgr.redo_label() == 'Einfügen'

        grid.do_redo()
        assert table.GetValue(0, 0) == 'x'

        frame.Close()

    def test_history_changed_event_fires(self, wx_app):
        frame, book, grid, table = _make_sheet()
        events = []
        grid.Bind(EVT_XLBOOK_HISTORY_CHANGED, lambda e: events.append(1))

        grid.OnPaste(0, 0, 'x')
        wx.YieldIfNeeded()
        pushed = len(events)
        assert pushed >= 1

        grid.do_undo()
        wx.YieldIfNeeded()
        assert len(events) > pushed

        frame.Close()

    def test_delete_release_clears_history(self, wx_app):
        frame, book, grid, table = _make_sheet()
        grid.OnPaste(0, 0, 'x')
        assert grid.undo_manager.can_undo() is True

        grid.release_data(dec_ref=False)
        assert grid.undo_manager.can_undo() is False
        assert grid.undo_manager.can_redo() is False

        frame.Close()


class TestResizeUndo:

    def test_col_size_command_direct(self, wx_app):
        frame, book, grid, table = _make_sheet()
        w1, w2 = grid.GetColSize(1), grid.GetColSize(2)

        cmd = ResizeCommand(
            grid, 'col', {1: w1, 2: w2}, {1: w1 + 30, 2: w2 + 30},
            label='Spaltenbreite ändern',
        )
        grid.undo_manager.push(cmd)
        cmd.redo()
        assert grid.GetColSize(1) == w1 + 30
        assert grid.GetColSize(2) == w2 + 30

        grid.do_undo()
        assert grid.GetColSize(1) == w1
        assert grid.GetColSize(2) == w2

        grid.do_redo()
        assert grid.GetColSize(1) == w1 + 30
        assert grid.GetColSize(2) == w2 + 30

        frame.Close()

    def test_row_size_command_direct(self, wx_app):
        frame, book, grid, table = _make_sheet()
        h1 = grid.GetRowSize(1)

        cmd = ResizeCommand(
            grid, 'row', {1: h1}, {1: h1 + 25}, label='Zeilenhöhe ändern',
        )
        grid.undo_manager.push(cmd)
        cmd.redo()
        assert grid.GetRowSize(1) == h1 + 25

        grid.do_undo()
        assert grid.GetRowSize(1) == h1

        grid.do_redo()
        assert grid.GetRowSize(1) == h1 + 25

        frame.Close()

    def test_col_drag_resize_undo_redo(self, wx_app):
        frame, book, grid, table = _make_sheet()
        orig = grid.GetColSize(2)

        # Vorher-Schnappschuss (wie beim Mausklick auf die Kopfleiste), dann
        # die vom Ziehen bewirkte neue Breite und schließlich das Size-Event.
        grid._col_sizes_before = {
            c: grid.GetColSize(c) for c in range(grid.GetNumberCols())
        }
        grid.SetColSize(2, orig + 40)
        grid.OnColSize(_FakeSizeEvent(2))

        assert grid.undo_manager.can_undo() is True
        assert grid.undo_manager.undo_label() == 'Spaltenbreite ändern'

        grid.do_undo()
        assert grid.GetColSize(2) == orig

        grid.do_redo()
        assert grid.GetColSize(2) == orig + 40

        frame.Close()

    def test_row_drag_resize_undo_redo(self, wx_app):
        frame, book, grid, table = _make_sheet()
        orig = grid.GetRowSize(3)

        grid._row_sizes_before = {
            r: grid.GetRowSize(r) for r in range(grid.GetNumberRows())
        }
        grid.SetRowSize(3, orig + 15)
        grid.OnRowSize(_FakeSizeEvent(3))

        assert grid.undo_manager.can_undo() is True
        assert grid.undo_manager.undo_label() == 'Zeilenhöhe ändern'

        grid.do_undo()
        assert grid.GetRowSize(3) == orig

        grid.do_redo()
        assert grid.GetRowSize(3) == orig + 15

        frame.Close()

    def test_resize_without_change_records_nothing(self, wx_app):
        frame, book, grid, table = _make_sheet()

        # Schnappschuss ablegen, aber keine tatsächliche Größenänderung.
        grid._col_sizes_before = {
            c: grid.GetColSize(c) for c in range(grid.GetNumberCols())
        }
        grid.OnColSize(_FakeSizeEvent(2))
        assert grid.undo_manager.can_undo() is False

        frame.Close()

    def test_resize_without_snapshot_records_nothing(self, wx_app):
        frame, book, grid, table = _make_sheet()

        # Kein Vorher-Schnappschuss (z. B. programmatische Änderung) -> kein Undo.
        grid._col_sizes_before = None
        grid.SetColSize(2, grid.GetColSize(2) + 50)
        grid.OnColSize(_FakeSizeEvent(2))
        assert grid.undo_manager.can_undo() is False

        frame.Close()
