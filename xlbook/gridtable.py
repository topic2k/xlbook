# -*- coding: utf-8 -*-

# Copyright (C) 2023 Torsten Pieper <t.pieper@alarm-tec.de>

import logging
import sys

import wx
import wx.grid

from defaultlist import defaultlist

from .xlcell import XLCell, XLCellAttr
from .defs import *
from .gridmisc import XLCellRenderer, XLDateEditor, XLTimeEditor, XLNumberEditor
from .utils import format_value, get_xl_format_str_from_dt_format_str, get_dt_format_str_from_xl_format_str


logger = logging.getLogger('xlbook.gridtable')


# noinspection PyPep8Naming
class XLTable(wx.grid.GridTableBase):

    def __init__(self, book):
        super().__init__()
        self.cells = defaultlist(lambda: defaultlist(XLCell))
        self._attr_pool = {}
        self._attr_owners = {}
        self._orphan_attrs = []
        self._rows_count = 0
        self._cols_count = 0
        self.book = book

    def _register_attr_owner(self, attr):
        self._attr_owners[id(attr)] = self._attr_owners.get(id(attr), 0) + 1

    def _unregister_attr_owner(self, attr):
        attr_id = id(attr)
        cnt = self._attr_owners.get(attr_id, 0)
        if cnt <= 1:
            self._attr_owners.pop(attr_id, None)
        else:
            self._attr_owners[attr_id] = cnt - 1

    def InternAttr(self, row, col):
        attr = self.cells[row][col].attr
        key = attr.style_key()
        pooled = self._attr_pool.get(key)
        if pooled is None:
            self._attr_pool[key] = attr
            self._register_attr_owner(attr)
            return attr
        if pooled is not attr:
            self._unregister_attr_owner(attr)
            self.cells[row][col].attr = pooled
            self._orphan_attrs.append(attr)
            self._register_attr_owner(pooled)
        return pooled

    def SetSharedAttr(self, row, col, attr):
        old_attr = self.cells[row][col].attr
        self.cells[row][col].attr = attr
        self._register_attr_owner(attr)
        self._orphan_attrs.append(old_attr)

    def EnsureOwnAttr(self, row, col):
        attr = self.cells[row][col].attr
        if self._attr_owners.get(id(attr), 0) > 1:
            self._unregister_attr_owner(attr)
            attr = attr.copy()
            self.cells[row][col].attr = attr
        return attr

    def DeleteCols(self, pos=0, num_cols=1):
        try:
            cols = len(self.cells[0])
        except (KeyError, IndexError):
            return False
        rows = len(self.cells)
        for row in range(rows):
            for col in range(pos, pos + num_cols):
                try:
                    self.cells[row].pop(pos)
                except IndexError:
                    pass
        self.NotifyColDeleted(pos, num_cols)
        return True

    def NotifyColDeleted(self, pos, num_cols):
        sheet = self.GetView()
        msg = wx.grid.GridTableMessage(self, wx.grid.GRIDTABLE_NOTIFY_COLS_DELETED, pos, num_cols)
        sheet.ProcessTableMessage(msg)

        evt = GridXlColDeleted(pos=pos, num_cols=num_cols, id=0)
        evt.SetEventObject(sheet)
        wx.PostEvent(sheet, evt)

    def AppendCols(self, num_cols=1):
        self._AppendOrInsertCols(sys.maxsize, num_cols)
        return True

    def NotifyColAppended(self, num_cols):
        sheet = self.GetView()
        msg = wx.grid.GridTableMessage(self, wx.grid.GRIDTABLE_NOTIFY_COLS_APPENDED, num_cols)
        sheet.ProcessTableMessage(msg)

        evt = GridXlColAppended(num_cols=num_cols, id=0)
        evt.SetEventObject(sheet)
        wx.PostEvent(sheet, evt)

    def InsertCols(self, pos=0, num_cols=1):
        self._AppendOrInsertCols(pos, num_cols)
        return True

    def _AppendOrInsertCols(self, pos=0, num_cols=1):
        if self._rows_count == 0:
            self.AppendRows(1)
        else:
            if pos < self._cols_count:
                for row in range(self._rows_count):
                    for i in range(num_cols):
                        self.cells[row].insert(pos, XLCell())
        self._cols_count += num_cols
        if pos >= self._cols_count:
            self.NotifyColAppended(num_cols)
        else:
            self.NotifyColInserted(pos, num_cols)

    def _append_or_insert_rows(self, pos=0, num_rows=1):
        if pos < self._rows_count:
            for i in range(num_rows):
                self.cells.insert(pos, defaultlist(XLCell))
        self._rows_count += num_rows
        if pos >= self._rows_count:
            self.NotifyRowAppended(num_rows)
        else:
            self.NotifyRowInserted(pos, num_rows)

    def GetCell(self, row, col):
        return self.cells[row][col]

    def AddCell(self, row, col):
        ncols = self.GetNumberCols()
        if ncols < col + 1:
            self.AppendCols(col - ncols + 1)
        nrows = self.GetNumberRows()
        if nrows < row + 1:
            self.AppendRows(row - nrows + 1)

    def InsertRows(self, pos=0, num_rows=1):
        self._append_or_insert_rows(pos, num_rows)
        return True

    def NotifyRowInserted(self, pos, num_rows):
        sheet = self.GetView()
        msg = wx.grid.GridTableMessage(self, wx.grid.GRIDTABLE_NOTIFY_ROWS_INSERTED, pos, num_rows)
        sheet.ProcessTableMessage(msg)

        evt = GridXlRowInserted(pos=pos, num_rows=num_rows, id=0)
        evt.SetEventObject(sheet)
        wx.PostEvent(sheet, evt)

    def NotifyColInserted(self, pos, num_cols):
        sheet = self.GetView()
        msg = wx.grid.GridTableMessage(self, wx.grid.GRIDTABLE_NOTIFY_COLS_INSERTED, pos, num_cols)
        sheet.ProcessTableMessage(msg)

        evt = GridXlColInserted(pos=pos, num_cols=num_cols, id=0)
        evt.SetEventObject(sheet)
        wx.PostEvent(sheet, evt)

    def AppendRows(self, num_rows=1):
        self._append_or_insert_rows(sys.maxsize, num_rows)
        return True

    def NotifyRowAppended(self, num_rows):
        sheet = self.GetView()
        msg = wx.grid.GridTableMessage(self, wx.grid.GRIDTABLE_NOTIFY_ROWS_APPENDED, num_rows)
        sheet.ProcessTableMessage(msg)

        evt = GridXlRowAppended(num_rows=num_rows, id=0)
        evt.SetEventObject(sheet)
        wx.PostEvent(sheet, evt)

    def DeleteRows(self, pos=0, num_rows=1):
        rows = self.GetNumberRows()
        if rows < 1:
            return False
        for row in range(pos, pos + num_rows):
            self.cells.pop(pos)
        self.NotifyRowDeleted(pos, num_rows)
        return True

    def NotifyRowDeleted(self, pos, num_rows):
        sheet = self.GetView()
        msg = wx.grid.GridTableMessage(self, wx.grid.GRIDTABLE_NOTIFY_ROWS_DELETED, pos, num_rows)
        sheet.ProcessTableMessage(msg)

        evt = GridXlRowDeleted(pos=pos, num_rows=num_rows, id=0)
        evt.SetEventObject(sheet)
        wx.PostEvent(sheet, evt)

    def SetAttr(self, attr, row, col):
        old_attr = self.cells[row][col].attr
        self._unregister_attr_owner(old_attr)
        self.cells[row][col].attr = attr

    def GetAttr(self, row, col, kind=wx.grid.GridCellAttr.Cell):
        attr = self.cells[row][col].attr
        attr.IncRef()
        return attr

    def GetNumberRows(self):
        return self._rows_count

    def GetNumberCols(self):
        return self._cols_count

    def CanGetValueAs(self, row, col, type_name):
        cell_type = self.cells[row][col].type
        if WXGRID_TYPE_TO_XLBOOK_TYPE[type_name] == cell_type:
            return True
        else:
            return False

    def GetValue(self, row, col):
        val = self.cells[row][col].value
        return val if isinstance(val, str) else self.GetValueAsString(row, col)

    def GetValueAsString(self, row, col):
        cell = self.cells[row][col]
        text = format_value(cell)
        return text

    def GetValueAsBool(self, row, col):
        return self.GetValue(row, col)

    # noinspection PyUnusedLocal
    def GetValueAsCustom(self, row, col, type_name):
        # TODO: type conversion
        return self.cells[row][col].value

    def GetValueAsDouble(self, row, col):
        return float(self.cells[row][col].value)

    def GetValueAsLong(self, row, col):
        return float(self.cells[row][col].value)

    def GetValueAsDateTime(self, row, col):
        val = self.cells[row][col].value
        if isinstance(val, wx.DateTime):
            return val
        # Versuche Python-datetime oder String in wx.DateTime zu konvertieren
        import datetime as _dt
        if isinstance(val, (_dt.datetime, _dt.date)):
            wxdt = wx.DateTime()
            if isinstance(val, _dt.datetime):
                wxdt.Set(val.day, val.month - 1, val.year, val.hour, val.minute, val.second)
            else:
                wxdt.Set(val.day, val.month - 1, val.year)
            return wxdt
        if isinstance(val, str) and val.strip():
            for fmt in ('%d.%m.%Y %H:%M:%S', '%d.%m.%Y %H:%M', '%d.%m.%Y',
                        '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d'):
                try:
                    d = _dt.datetime.strptime(val.strip(), fmt)
                    wxdt = wx.DateTime()
                    wxdt.Set(d.day, d.month - 1, d.year, d.hour, d.minute, d.second)
                    return wxdt
                except ValueError:
                    continue
        # Fallback: Rohwert zurückgeben (Aufrufer muss prüfen)
        return val

    def ResetCell(self, row, col):
        """Setzt Wert UND alle Attribute (Typ, Format, Border, Alignment,
        Font, Farben) der Zelle auf die Defaults zurück, indem die XLCell
        durch eine frische Instanz ersetzt wird."""
        try:
            cell = self.cells[row][col]
            if cell._attr is not None:
                self._unregister_attr_owner(cell._attr)
            self.cells[row][col] = XLCell()
        except IndexError:
            self.AddCell(row, col)
            self.cells[row][col] = XLCell()
        sheet = self.GetView()
        if sheet:
            xlgrid = sheet.GetParent()
            evt = GridXlCellChanged(row=row, col=col, value='', id=0)
            evt.SetEventObject(xlgrid)
            wx.PostEvent(xlgrid, evt)

    def SetValueAutoType(self, row, col, value):
        # TODO: format_str beachten
        new_type = XLBOOK_CELL_EMPTY

        if isinstance(value, str):
            new_type = XLBOOK_CELL_TEXT
        elif isinstance(value, (float, int)):
            new_type = XLBOOK_CELL_NUMBER
        elif isinstance(value, wx.DateTime):
            new_type = XLBOOK_CELL_DATE
        elif isinstance(value, bool):
            new_type = XLBOOK_CELL_BOOLEAN
        elif value in (None, ''):
            new_type = XLBOOK_CELL_EMPTY
            value = ''

        try:
            self.SetType(row, col, new_type)
        except IndexError:
            self.AddCell(row, col)
        self.SetType(row, col, new_type)
        self.SetValue(row, col, value)

    def SetValue(self, row, col, value):
        self.cells[row][col].value = value

        sheet = self.GetView()
        if sheet:
            xlgrid = sheet.GetParent()
            evt = GridXlCellChanged(row=row, col=col, value=value, id=0)
            evt.SetEventObject(xlgrid)
            wx.PostEvent(xlgrid, evt)

    def SetType(self, row, col, cell_type):
        self.cells[row][col].type = cell_type
        attr = self.EnsureOwnAttr(row, col)
        if cell_type == XLBOOK_CELL_DATE:
            # TODO: prüfen ob schon ein gültiger DTFormatStr vorhanden ist, dann diesen nutzen
            # dt_format = '%d.%m.%Y'
            # self.SetDtFormatStr(row, col, '%x')
            # dt_format = self.cells[row][col].dt_format_str
            # if self.GetFormatStr(row, col) == u'@':
            # self.SetFormatStr(row, col, 'DD/MM/YYYY')
            if self.cells[row][col].format_type == XLBOOK_FORMAT_TIME:
                attr.SetEditor(XLTimeEditor())
            else:
                attr.SetEditor(XLDateEditor())
            attr.SetRenderer(None)
            # attr.SetRenderer(wx.grid.GridCellDateTimeRenderer('%x'))
        elif cell_type == XLBOOK_CELL_BOOLEAN:
            attr.SetReadOnly(True)
            attr.SetEditor(None)
            # attr.SetRenderer(XLBoolRenderer(self.GetView(), row, col))
        elif cell_type == XLBOOK_CELL_NUMBER:
            attr.SetEditor(XLNumberEditor())
            attr.SetRenderer(None)
        elif cell_type in (XLBOOK_CELL_EMPTY, XLBOOK_CELL_BLANK, XLBOOK_CELL_TEXT, XLBOOK_CELL_ERROR):
            attr.SetEditor(None)
            attr.SetRenderer(XLCellRenderer())
            pass

    def SetFormatStr(self, row, col, format_str):
        self.cells[row][col].format_str = format_str
        val = self.cells[row][col].value
        if isinstance(val, wx.DateTime):
            dt = val
        else:
            dt = wx.DateTime().Now()
        self.cells[row][col].dt_format_str = get_dt_format_str_from_xl_format_str(dt, format_str)

    def GetFormatStr(self, row, col):
        return self.cells[row][col].format_str

    def SetFormatType(self, row, col, format_type):
        self.cells[row][col].format_type = format_type
        if self.cells[row][col].type == XLBOOK_CELL_DATE:
            attr = self.EnsureOwnAttr(row, col)
            if format_type == XLBOOK_FORMAT_TIME:
                attr.SetEditor(XLTimeEditor())
            else:
                attr.SetEditor(XLDateEditor())

    def GetFormatType(self, row, col):
        return self.cells[row][col].format_type

    def GetDtFormatStr(self, row, col):
        return self.cells[row][col].dt_format_str

    def SetDtFormatStr(self, row, col, dt_format_str):
        self.cells[row][col].dt_format_str = dt_format_str
        self.cells[row][col].format_str = get_xl_format_str_from_dt_format_str(dt_format_str)

    def GetType(self, row, col):
        return self.cells[row][col].type

    def IsEmptyCell(self, row, col):
        return self.cells[row][col].type == XLBOOK_CELL_BLANK
