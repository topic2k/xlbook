# -*- coding: utf-8 -*-

import logging

import wx
import wx.grid

from .defs import *
from .gridmisc import XLCellRenderer, XLValidator
from .gridtable import XLGridTable


logger = logging.getLogger('xlbook.sheet')
logger.debug('importing %s' % __file__)


# noinspection PyPep8Naming
class Sheet(wx.grid.Grid):

    def __init__(self, parent, xlgrid_style=0, nrows=0, ncols=0):
        super(Sheet, self).__init__(parent, name='Sheet')
        logger.debug('Sheet init')

        self._xlgridStyle = xlgrid_style

        self._table = XLGridTable(self)
        self.SetTable(self._table)

        self.SetDefaultCellOverflow(False)
        self.EnableGridLines(False)

        self.Bind(wx.EVT_KEY_UP, self.OnKeyUp)
        if xlgrid_style & XLGRID_ENABLE_POPUPMENU:
            self.Bind(wx.grid.EVT_GRID_CELL_RIGHT_CLICK, self.OnGridPopupMenu)
            self.Bind(wx.grid.EVT_GRID_LABEL_RIGHT_CLICK, self.OnGridPopupMenu)
            wx.GetTopLevelParent(self).Bind(wx.EVT_CLOSE, self.delete)

        if nrows > 0 or ncols > 0:
            wx.CallAfter(self.AddCell, nrows, ncols)

        self.SetDefaultRenderer(XLCellRenderer())
        self.GetGridWindow().SetValidator(XLValidator())

    def delete(self, event=None):
        try:
            if self.IsCellEditControlEnabled():
                self.HideCellEditControl()
        except RuntimeError:
            pass
        if event:
            event.Skip()

    def OnKeyUp(self, event):
        logger.debug('Sheet OnKeyUp')
        if not event.ControlDown():
            event.Skip()
            return
        if event.GetKeyCode() == 67:
            # Strg-C
            self.OnCopy(event)

    def OnCopy(self, _):
        logger.debug('Sheet OnCopy')

        class Selection:
            cells = self.GetSelectedCells()
            blocksTL = self.GetSelectionBlockTopLeft()
            blocksBR = self.GetSelectionBlockBottomRight()
            rows = self.GetSelectedRows()
            cols = self.GetSelectedCols()

        h_align_to_str = {
            XLGRID_ALIGN_INVALID: 'inherit',
            XLGRID_ALIGN_LEFT: 'left',
            XLGRID_ALIGN_RIGHT: 'right',
            XLGRID_ALIGN_CENTER: 'middle',
            XLGRID_ALIGN_BLOCK: 'justify',
            XLGRID_ALIGN_FILLED: 'middle'
        }
        v_align_to_str = {
            XLGRID_ALIGN_TOP: 'top',
            XLGRID_ALIGN_CENTER: 'middle',
            XLGRID_ALIGN_BOTTOM: 'bottom',
        }

        # print()
        # print('isSelection', self.IsSelection())
        # print('mode', self.GetSelectionMode())
        # print('cells', len(Selection.cells), Selection.cells)
        # print('sel rows', len(Selection.rows), Selection.rows)
        # print('sel cols', len(Selection.cols), Selection.cols)
        # print('blocks TL', len(Selection.blocksTL), Selection.blocksTL)
        # print('blocks BR', len(Selection.blocksBR), Selection.blocksBR)
        # print('-----------------------------------------------')
        block_cnt = len(Selection.blocksTL)
        cell_cnt = len(Selection.cells)
        if block_cnt > 1 or cell_cnt > 1:
            dlg = wx.MessageDialog(self, 'Es kann nur ein/e einzelne/r Block/Zelle kopiert werden.', 'Hinweis',
                                   wx.ICON_INFORMATION)
            dlg.ShowModal()
            return

        copy_text = ''
        copy_html = ''
        t_body = ''
        if not self.IsSelection():
            row_start = row_end = self.GetGridCursorRow()
            col_start = col_end = self.GetGridCursorCol()
        elif len(Selection.rows) > 0:
            row_start, row_end = min(Selection.rows), max(Selection.rows)
            col_start, col_end = 0, self.GetNumberCols() - 1
        elif len(Selection.cols) > 0:
            row_start, row_end = 0, self.GetNumberRows() - 1
            col_start, col_end = min(Selection.cols), max(Selection.cols)
        elif block_cnt == 1:
            row_start, col_start = Selection.blocksTL[0]
            row_end, col_end = Selection.blocksBR[0]
        elif cell_cnt == 1:
            row_start, col_start = Selection.cells[0]
            row_end, col_end = Selection.cells[0]
        else:
            return
        # print('von (%d, %d) bis (%d, %d)' % (row_start, col_start, row_end, col_end))
        # print('-----------------------------------------------')
        for row in range(row_start, row_end + 1):
            row_text = ''
            row_html = ''
            for col in range(col_start, col_end + 1):
                # print(row, col)
                h, v = self.GetCellAlignment(row, col)
                alignh = h_align_to_str[h]
                alignv = v_align_to_str[v]
                text = self.GetCellValueAsString(row, col)
                row_text += '%s\t' % text
                row_html += '<td style="text-align: %s; vertical-align: %s">%s</td>' % (alignh, alignv, text)
            copy_text += '%s\n' % row_text
            t_body += '<tr>%s</tr>\n' % row_html
        copy_html += '<table>\n%s</table>' % t_body
        # print(copyText)
        # print('-----------------------------------------------')
        self.CopyToClipboard(copy_text, copy_html)

    @staticmethod
    def CopyToClipboard(copy_text, copy_html=None):
        data = wx.DataObjectComposite()
        if copy_html:
            data.Add(wx.HTMLDataObject(copy_html), True)
        data.Add(wx.TextDataObject(copy_text))

        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(data)
            wx.TheClipboard.Close()
        return

    def OnGridPopupMenu(self, event):
        logger.debug('Sheet OnGridPopupMenu')
        # if not self.IsSelection():
        #    return

        rows = self.GetNumberRows()
        if rows == 0:
            return

        rc_row = event.GetRow()
        rc_col = event.GetCol()

        selected_rows = len(self.GetSelectedRows())
        selected_cols = len(self.GetSelectedCols())

        menu = wx.Menu()

        if rc_row > -1:  # im Bereich von Zeilen
            if selected_rows > 1:  # mehr als eine Zeile markiert
                mn1 = menu.Append(wx.ID_ANY, "Zeilen vor dieser einfügen")
                mn2 = menu.Append(wx.ID_ANY, "Zeilen am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, "Zeilen löschen")
            else:  # keine oder nur eine Zeile markiert bzw. auf einer geklickt
                mn1 = menu.Append(wx.ID_ANY, "Zeile vor dieser einfügen")
                mn2 = menu.Append(wx.ID_ANY, "Zeile am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, "Zeile löschen")
            self.Bind(wx.EVT_MENU, lambda func: self.OnInsertRow(rc_row, selected_rows), mn1)
            self.Bind(wx.EVT_MENU, lambda func: self.OnAppendRow(selected_rows), mn2)
            self.Bind(wx.EVT_MENU, lambda func: self.OnDeleteRow(rc_row), mn3)
        # else:   # oberhalb der ersten Zeile (Spaltenheader)
        #    pass

        if rc_col > -1:  # im Bereich von Spalten
            if selected_cols > 1:
                mn1 = menu.Append(wx.ID_ANY, "Spalten vor dieser einfügen")
                mn2 = menu.Append(wx.ID_ANY, "Spalten am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, "Spalten löschen")
            else:
                mn1 = menu.Append(wx.ID_ANY, "Spalte vor dieser einfügen")
                mn2 = menu.Append(wx.ID_ANY, "Spalte am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, "Spalte löschen")
            self.Bind(wx.EVT_MENU, lambda func: self.OnInsertCol(rc_col, selected_cols), mn1)
            self.Bind(wx.EVT_MENU, lambda func: self.OnAppendCol(selected_cols), mn2)
            self.Bind(wx.EVT_MENU, lambda func: self.OnDeleteCol(rc_col), mn3)
        # else:   # links von der ersten Spalte (Zeilenheader)
        #    pass
        if rc_col > -1 or rc_row > -1:
            menu.AppendSeparator()
        if rc_col == -1:
            mn = menu.Append(wx.ID_ANY, "Optimale Spaltenbreite (alle)")
        else:
            mn = menu.Append(wx.ID_ANY, "Optimale Spaltenbreite")
        self.Bind(wx.EVT_MENU, lambda func: self.OnColAutosize(rc_col), mn)
        if rc_row == -1:
            mn = menu.Append(wx.ID_ANY, "Optimale Zeilenhöhe (alle)")
        else:
            mn = menu.Append(wx.ID_ANY, "Optimale Zeilenhöhe")
        self.Bind(wx.EVT_MENU, lambda func: self.OnRowAutosize(rc_row), mn)
        menu.AppendSeparator()
        mn = menu.Append(wx.ID_ANY, "Kopieren")
        self.Bind(wx.EVT_MENU, self.OnCopy, mn)

        text = ''
        avail = False
        if wx.TheClipboard.Open():
            data = wx.TextDataObject()
            avail = wx.TheClipboard.GetData(data)
            if avail:
                text = data.GetText()
            wx.TheClipboard.Close()

        mn = menu.Append(wx.ID_ANY, "Einfügen")
        mn.Enable(avail)
        self.Bind(wx.EVT_MENU, lambda func: self.OnPaste(rc_row, rc_col, text), mn)
        self.PopupMenu(menu)
        menu.Destroy()

    def OnPaste(self, row, col, text):
        self.SetCellValue(row, col, text)

    def OnInsertRow(self, rc_row, selected_rows):
        new_rows = selected_rows if selected_rows > 0 else 1
        self.InsertRows(rc_row, new_rows)

    def OnAppendRow(self, selected_rows):
        new_rows = selected_rows if selected_rows > 0 else 1
        self.AppendRows(new_rows)

    def OnDeleteRow(self, rc_row):
        if rc_row == -1:
            return
        delrows = self.GetSelectedRows()
        if not delrows:
            delrows = [rc_row]
        delrows.sort(reverse=True)
        for row in delrows:
            try:
                self.DeleteRows(row, 1)
            except IndexError:
                continue

    def OnInsertCol(self, rc_col, selected_cols):
        newcols = selected_cols if selected_cols > 0 else 1
        self.InsertCols(rc_col, newcols)

    def OnAppendCol(self, selected_cols):
        newcols = selected_cols if selected_cols > 0 else 1
        self.AppendCols(newcols)

    def OnDeleteCol(self, rc_col):
        if rc_col == -1:
            return
        delcols = self.GetSelectedCols()
        if not delcols:
            delcols = [rc_col]
        delcols.sort(reverse=True)
        for col in delcols:
            try:
                self.DeleteCols(col, 1)
            except IndexError:
                continue

    def OnColAutosize(self, rc_col):
        if rc_col > -1:
            cols = self.GetSelectedCols()
            if not cols:
                cols = [rc_col]
            for col in cols:
                self.AutoSizeColumn(col)
        else:
            self.AutoSizeColumns()

    def OnRowAutosize(self, rc_row):
        if rc_row > -1:
            rows = self.GetSelectedRows()
            if not rows:
                rows = [rc_row]
            for row in rows:
                self.AutoSizeRow(row)
        else:
            self.AutoSizeRows()

    def AddCell(self, row, col):
        self.GetTable().AddCell(row, col)

    def GetCell(self, row, col):
        return self.GetTable().GetCell(row, col)

    def GetCellBorder(self, row, col, border):
        logger.debug('Sheet get_cell_border')
        attr = self.GetTable().GetAttr(row, col)
        return attr.GetBorder(border)

    def SetCellValue(self, row, col, value):
        logger.debug('Sheet SetCellValue')
        self.GetTable().SetValue(row, col, value)

    def SetCellValueAs(self, row, col, value):
        """ Set cell value and automaticaly set the cell type. """
        logger.debug('Sheet SetCellValueAs')
        self.GetTable().SetValueAs(row, col, value)

    def SetCellType(self, row, col, cell_typ):
        logger.debug('Sheet SetCellType')
        self.GetTable().SetType(row, col, cell_typ)

    def SetRowBackgroundColour(self, row, colour):
        logger.debug('Sheet SetRowBackgroundColour')
        nrows = self.GetNumberRows()
        if row > nrows:
            raise ValueError

        for col in range(self.GetNumberCols()):
            self.SetCellBackgroundColour(row, col, colour)

    def GetCellValueAsString(self, row, col):
        logger.debug('Sheet GetCellValueAsString')
        return self.GetTable().GetValueAsString(row, col)

    def GetCellValueAsCustom(self, row, col, type_name):
        return self.GetTable().GetValueAsCustom(row, col, type_name)

    def SetColAlignment(self, col, horiz, vert):
        logger.debug('Sheet SetColAlignment')
        for row in range(self.GetNumberRows()):
            self.SetCellAlignment(row, col, horiz, vert)

    def SetRowAlignment(self, row, horiz, vert):
        logger.debug('Sheet SetRowAlignment')
        for col in range(self.GetNumberCols()):
            self.SetCellAlignment(row, col, horiz, vert)

    def GetTable(self) -> XLGridTable:
        """
        GetTable() -> GridTableBase

        Returns a base pointer to the current table object.
        """
        return self._table
