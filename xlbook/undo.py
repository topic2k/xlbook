# -*- coding: utf-8 -*-

# Copyright (C) 2024 Torsten Pieper <t.pieper@alarm-tec.de>

"""Rückgängig-/Wiederholen-Mechanik (Undo/Redo) für xlbook.

Jede Änderung an einer Tabelle wird als kleines :class:`Command` mit
``undo()``/``redo()`` gekapselt und auf einem :class:`UndoManager` pro Sheet
abgelegt. Zell-Inhalt und -Formatierung werden über generische
Vorher-/Nachher-Schnappschüsse zurückgesetzt bzw. wiederhergestellt.
"""

import wx

from .xlcell import XLCell
from .defs import *


def snapshot_cells(table, coords):
    """Liefert einen Schnappschuss der angegebenen Zellen.

    :param table: die :class:`~xlbook.gridtable.XLTable`
    :param coords: iterierbare Menge von ``(row, col)``-Tupeln
    :return: ``dict`` von ``(row, col)`` -> tiefer :class:`XLCell`-Kopie
    """
    snapshot = {}
    for (row, col) in coords:
        try:
            cell = table.cells[row][col]
        except IndexError:
            cell = XLCell()
        snapshot[(row, col)] = cell.copy()
    return snapshot


def restore_cells(table, snapshot):
    """Stellt die in ``snapshot`` gespeicherten Zellen wieder her.

    Für jede Zelle wird eine frische Kopie eingesetzt (damit der Schnappschuss
    selbst unveränderlich bleibt und mehrfach – z.B. bei Undo/Redo – genutzt
    werden kann) und ein ``GridXlCellChanged``-Event ausgelöst, damit
    ``Book.on_changed`` und weitere Listener reagieren.
    """
    sheet = table.GetView()
    xlgrid = sheet.GetParent() if sheet else None
    for (row, col), cell in snapshot.items():
        table.AddCell(row, col)
        old = table.cells[row][col]
        if old._attr is not None:
            table._unregister_attr_owner(old._attr)
        table.cells[row][col] = cell.copy()
        # wxGrid cacht Zell-Attribute; nach dem Austausch der XLCell muss der
        # Cache für die Zelle verworfen werden, sonst zeigt das Grid weiterhin
        # das alte (mutierte) Attribut an (z.B. Hintergrundfarbe).
        if sheet:
            try:
                sheet.RefreshAttr(row, col)
            except Exception:
                pass
        if xlgrid:
            evt = GridXlCellChanged(row=row, col=col, value=cell.value, id=0)
            evt.SetEventObject(xlgrid)
            wx.PostEvent(xlgrid, evt)
    if sheet:
        sheet.Refresh()


class Command(object):
    """Basisklasse für eine rückgängig machbare Aktion."""

    def __init__(self, label=''):
        self.label = label

    def undo(self):
        raise NotImplementedError

    def redo(self):
        raise NotImplementedError


class CellRegionCommand(Command):
    """Rückgängig machbare Änderung an einer Menge von Zellen.

    Speichert je einen Vorher- und Nachher-Schnappschuss der betroffenen
    Koordinaten. ``undo()`` stellt den Vorher-, ``redo()`` den Nachher-Zustand
    wieder her. Deckt Werteingaben, Einfügen, Zurücksetzen, den Format-Dialog
    sowie alle ``set_selection_*``-Formatierungen ab.
    """

    def __init__(self, table, before, after, label=''):
        super().__init__(label)
        self._table = table
        self._before = before
        self._after = after

    def undo(self):
        restore_cells(self._table, self._before)

    def redo(self):
        restore_cells(self._table, self._after)


def snapshot_row(table, row, ncols):
    """Kopiert den Inhalt einer ganzen Zeile: ``{col -> XLCell-Kopie}``."""
    content = {}
    for col in range(ncols):
        try:
            content[col] = table.cells[row][col].copy()
        except IndexError:
            content[col] = XLCell()
    return content


def snapshot_col(table, col, nrows):
    """Kopiert den Inhalt einer ganzen Spalte: ``{row -> XLCell-Kopie}``."""
    content = {}
    for row in range(nrows):
        try:
            content[row] = table.cells[row][col].copy()
        except IndexError:
            content[row] = XLCell()
    return content


class _LineCommand(Command):
    """Basisklasse für Zeilen-/Spalten-Kommandos.

    ``axis`` ist ``'row'`` oder ``'col'``.
    """

    def __init__(self, sheet, axis, label=''):
        super().__init__(label)
        self._sheet = sheet
        self._axis = axis

    def _insert(self, pos, num):
        if self._axis == 'row':
            self._sheet.InsertRows(pos, num)
        else:
            self._sheet.InsertCols(pos, num)

    def _delete(self, pos, num):
        if self._axis == 'row':
            self._sheet.DeleteRows(pos, num)
        else:
            self._sheet.DeleteCols(pos, num)


class InsertRowsCommand(_LineCommand):
    """Fügt Zeilen ein; Undo entfernt sie wieder."""

    def __init__(self, sheet, pos, num, label='Zeile einfügen'):
        super().__init__(sheet, 'row', label)
        self._pos = pos
        self._num = num

    def undo(self):
        self._delete(self._pos, self._num)
        self._sheet.ForceRefresh()

    def redo(self):
        self._insert(self._pos, self._num)
        self._sheet.ForceRefresh()


class AppendRowsCommand(InsertRowsCommand):
    """Hängt Zeilen am Ende an; Undo entfernt sie wieder."""

    def __init__(self, sheet, pos, num, label='Zeile anhängen'):
        super().__init__(sheet, pos, num, label)


class InsertColsCommand(_LineCommand):
    """Fügt Spalten ein; Undo entfernt sie wieder."""

    def __init__(self, sheet, pos, num, label='Spalte einfügen'):
        super().__init__(sheet, 'col', label)
        self._pos = pos
        self._num = num

    def undo(self):
        self._delete(self._pos, self._num)
        self._sheet.ForceRefresh()

    def redo(self):
        self._insert(self._pos, self._num)
        self._sheet.ForceRefresh()


class AppendColsCommand(InsertColsCommand):
    """Hängt Spalten am Ende an; Undo entfernt sie wieder."""

    def __init__(self, sheet, pos, num, label='Spalte anhängen'):
        super().__init__(sheet, pos, num, label)


class DeleteRowsCommand(_LineCommand):
    """Löscht Zeilen; Undo fügt sie mit ursprünglichem Inhalt wieder ein.

    ``deleted`` ist eine nach Zeilenindex aufsteigend sortierte Liste von
    ``(index, {col -> XLCell-Kopie})``-Tupeln.
    """

    def __init__(self, sheet, deleted, label='Zeile löschen'):
        super().__init__(sheet, 'row', label)
        self._deleted = deleted

    def undo(self):
        table = self._sheet.GetTable()
        for index, content in self._deleted:
            self._insert(index, 1)
            snapshot = {(index, col): cell for col, cell in content.items()}
            restore_cells(table, snapshot)
        self._sheet.ForceRefresh()

    def redo(self):
        for index, _content in reversed(self._deleted):
            self._delete(index, 1)
        self._sheet.ForceRefresh()


class DeleteColsCommand(_LineCommand):
    """Löscht Spalten; Undo fügt sie mit ursprünglichem Inhalt wieder ein.

    ``deleted`` ist eine nach Spaltenindex aufsteigend sortierte Liste von
    ``(index, {row -> XLCell-Kopie})``-Tupeln.
    """

    def __init__(self, sheet, deleted, label='Spalte löschen'):
        super().__init__(sheet, 'col', label)
        self._deleted = deleted

    def undo(self):
        table = self._sheet.GetTable()
        for index, content in self._deleted:
            self._insert(index, 1)
            snapshot = {(row, index): cell for row, cell in content.items()}
            restore_cells(table, snapshot)
        self._sheet.ForceRefresh()

    def redo(self):
        for index, _content in reversed(self._deleted):
            self._delete(index, 1)
        self._sheet.ForceRefresh()


class MergeCellsCommand(Command):
    """Verbundene Zellen; Undo hebt den Zellverbund wieder auf."""

    def __init__(self, sheet, row, col, nrows, ncols, label='Zellen verbinden'):
        super().__init__(label)
        self._sheet = sheet
        self._row = row
        self._col = col
        self._nrows = nrows
        self._ncols = ncols

    def undo(self):
        self._sheet.merged_cells.pop((self._row, self._col), None)
        self._sheet.SetCellSize(self._row, self._col, 1, 1)
        self._sheet.Refresh()

    def redo(self):
        self._sheet.SetCellSize(self._row, self._col, self._nrows, self._ncols)
        self._sheet.merged_cells[(self._row, self._col)] = (self._nrows, self._ncols)
        self._sheet.Refresh()


class UnmergeCellsCommand(Command):
    """Aufgehobener Zellverbund; Undo stellt den Verbund wieder her."""

    def __init__(self, sheet, row, col, nrows, ncols, label='Zellverbund aufheben'):
        super().__init__(label)
        self._sheet = sheet
        self._row = row
        self._col = col
        self._nrows = nrows
        self._ncols = ncols

    def undo(self):
        self._sheet.SetCellSize(self._row, self._col, self._nrows, self._ncols)
        self._sheet.merged_cells[(self._row, self._col)] = (self._nrows, self._ncols)
        self._sheet.Refresh()

    def redo(self):
        self._sheet.merged_cells.pop((self._row, self._col), None)
        self._sheet.SetCellSize(self._row, self._col, 1, 1)
        self._sheet.Refresh()


class ResizeCommand(Command):
    """Rückgängig machbare Änderung von Zeilenhöhen bzw. Spaltenbreiten.

    ``axis`` ist ``'row'`` oder ``'col'``. ``before`` und ``after`` sind
    ``{index -> size}``-Dictionaries der betroffenen Zeilen/Spalten. ``undo()``
    stellt die Vorher-, ``redo()`` die Nachher-Größen wieder her.
    """

    def __init__(self, sheet, axis, before, after, label=''):
        super().__init__(label)
        self._sheet = sheet
        self._axis = axis
        self._before = dict(before)
        self._after = dict(after)

    def _apply(self, sizes):
        if self._axis == 'row':
            for index, size in sizes.items():
                self._sheet.SetRowSize(index, size)
        else:
            for index, size in sizes.items():
                self._sheet.SetColSize(index, size)
        self._sheet.ForceRefresh()

    def undo(self):
        self._apply(self._before)

    def redo(self):
        self._apply(self._after)


class UndoManager(object):
    """Verwaltet die Undo-/Redo-Historie eines Sheets.

    Die Historie ist auf ``max_depth`` Einträge begrenzt; ältere Einträge
    werden verworfen. Beim :meth:`push` eines neuen Kommandos wird der
    Redo-Stapel geleert.
    """

    def __init__(self, owner=None, max_depth=XLBOOK_UNDO_MAX_DEPTH):
        self._undo_stack = []
        self._redo_stack = []
        self.max_depth = max_depth
        self._owner = owner

    def push(self, cmd):
        """Legt ein neues Kommando ab, leert den Redo-Stapel und begrenzt die Tiefe."""
        self._undo_stack.append(cmd)
        self._redo_stack.clear()
        while len(self._undo_stack) > self.max_depth:
            self._undo_stack.pop(0)
        self._fire_changed()

    def undo(self):
        """Macht das zuletzt abgelegte Kommando rückgängig."""
        if not self._undo_stack:
            return False
        cmd = self._undo_stack.pop()
        cmd.undo()
        self._redo_stack.append(cmd)
        self._fire_changed()
        return True

    def redo(self):
        """Wiederholt das zuletzt rückgängig gemachte Kommando."""
        if not self._redo_stack:
            return False
        cmd = self._redo_stack.pop()
        cmd.redo()
        self._undo_stack.append(cmd)
        self._fire_changed()
        return True

    def can_undo(self):
        return bool(self._undo_stack)

    def can_redo(self):
        return bool(self._redo_stack)

    def undo_label(self):
        return self._undo_stack[-1].label if self._undo_stack else ''

    def redo_label(self):
        return self._redo_stack[-1].label if self._redo_stack else ''

    def clear(self):
        """Verwirft die gesamte Historie."""
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._fire_changed()

    def _fire_changed(self):
        if self._owner:
            evt = GridXlHistoryChanged(id=0)
            evt.SetEventObject(self._owner)
            wx.PostEvent(self._owner, evt)
