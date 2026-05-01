# -*- coding: utf-8 -*-

# Copyright (C) 2023 Torsten Pieper <t.pieper@alarm-tec.de>

import logging

import wx
import wx.grid

from .defs import *
from .celldlg import CellFormatDialog
from .gridmisc import XLCellRenderer, XLValidator
from .gridtable import XLTable


logger = logging.getLogger('xlbook.sheet')


# noinspection PyPep8Naming
class Sheet(wx.grid.Grid):

    def __init__(self, parent, xlgrid_style=0, nrows=0, ncols=0):
        super().__init__(parent=parent, name='Sheet')
        self._xlgridStyle = xlgrid_style

        self._table = XLTable(parent)
        self.SetTable(self._table)

        self.SetDefaultCellOverflow(True)
        self.EnableGridLines(False)

        self.Bind(wx.EVT_KEY_UP, self.OnKeyUp)
        if xlgrid_style & XLBOOK_ENABLE_POPUPMENU:
            self.Bind(wx.grid.EVT_GRID_CELL_RIGHT_CLICK, self.OnGridPopupMenu)
            self.Bind(wx.grid.EVT_GRID_LABEL_RIGHT_CLICK, self.OnGridPopupMenu)
            wx.GetTopLevelParent(self).Bind(wx.EVT_CLOSE, self.delete)

        if nrows > 0 or ncols > 0:
            wx.CallAfter(self.AddCell, nrows, ncols)

        self.SetDefaultRenderer(XLCellRenderer())
        self.GetGridWindow().SetValidator(XLValidator())

        self.merged_cells = {}  # (row, col) -> (num_rows, num_cols)


    def delete(self, event=None):
        try:
            if self.IsCellEditControlEnabled():
                self.HideCellEditControl()
        except RuntimeError:
            pass
        if event:
            event.Skip()

    def OnKeyUp(self, event):
        if not event.ControlDown():
            event.Skip()
            return
        if event.GetKeyCode() == 67:
            # Strg-C
            self.OnCopy(event)

    def OnCopy(self, _):

        class Selection:
            cells = self.GetSelectedCells()
            blocksTL = self.GetSelectionBlockTopLeft()
            blocksBR = self.GetSelectionBlockBottomRight()
            rows = self.GetSelectedRows()
            cols = self.GetSelectedCols()

        h_align_to_str = {
            XLBOOK_ALIGN_INVALID: 'inherit',
            XLBOOK_ALIGN_LEFT: 'left',
            XLBOOK_ALIGN_RIGHT: 'right',
            XLBOOK_ALIGN_CENTER: 'middle',
            XLBOOK_ALIGN_BLOCK: 'justify',
            XLBOOK_ALIGN_FILLED: 'middle'
        }
        v_align_to_str = {
            XLBOOK_ALIGN_TOP: 'top',
            XLBOOK_ALIGN_CENTER: 'middle',
            XLBOOK_ALIGN_BOTTOM: 'bottom',
        }

        block_cnt = len(Selection.blocksTL)
        cell_cnt = len(Selection.cells)
        if block_cnt > 1 or cell_cnt > 1:
            dlg = wx.MessageDialog(
                parent=self,
                message="Es kann nur ein/e einzelne/r Block/Zelle kopiert werden.",
                caption="Hinweis",
                style=wx.ICON_INFORMATION
            )
            dlg.ShowModal()
            return

        copy_text = ''
        copy_html = '<html>\n<body>\n'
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

        for row in range(row_start, row_end + 1):
            row_text = ''
            row_html = ''
            for col in range(col_start, col_end + 1):
                h, v = self.GetCellAlignment(row, col)
                alignh = h_align_to_str[h]
                alignv = v_align_to_str[v]
                text = self.GetCellValueAsString(row, col)
                row_text += '%s' % text
                row_html += '\t<td style="text-align: %s; vertical-align: %s">%s</td>' % (alignh, alignv, text)
            copy_text += '%s\n' % row_text
            t_body += '<tr>%s</tr>\n' % row_html
        copy_html += '<table>\n%s</table>' % t_body
        copy_html += '\n</body>\n</html>'

        self.CopyToClipboard(copy_text, copy_html)

    @staticmethod
    def CopyToClipboard(copy_text, copy_html=None):
        data = wx.DataObjectComposite()
        data.Add(wx.TextDataObject(text=copy_text))
        if copy_html:
            data.Add(wx.HTMLDataObject(html=copy_html), preferred=True)

        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(data)
            wx.TheClipboard.Close()

    def OnGridPopupMenu(self, event):
        rows = self.GetNumberRows()
        if rows == 0:
            return

        rc_row = event.GetRow()
        rc_col = event.GetCol()

        selected_rows = self.GetSelectedRows()
        selected_cols = self.GetSelectedCols()
        selected_rows_count = len(selected_rows)
        selected_cols_count = len(selected_cols)

        row_label = self.GetRowLabelValue(rc_row)
        col_label = self.GetColLabelValue(rc_col)

        menu = wx.Menu()

        if rc_row > -1:  # im Bereich von Zeilen
            if selected_rows_count > 1:  # mehr als eine Zeile markiert
                mn1 = menu.Append(wx.ID_ANY, f"{selected_rows_count} Zeilen vor dieser (Zeile {row_label}) einfügen")
                mn2 = menu.Append(wx.ID_ANY, f"{selected_rows_count} Zeilen am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, f"{selected_rows_count} markierte Zeilen löschen")
            else:  # keine oder nur eine Zeile markiert bzw. auf einer geklickt
                mn1 = menu.Append(wx.ID_ANY, f"eine Zeile vor dieser (Zeile {row_label}) einfügen")
                mn2 = menu.Append(wx.ID_ANY, "eine Zeile am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, f"Zeile {row_label} löschen")
            self.Bind(wx.EVT_MENU, lambda func: self.OnInsertRow(rc_row, selected_rows_count), mn1)
            self.Bind(wx.EVT_MENU, lambda func: self.OnAppendRow(selected_rows_count), mn2)
            self.Bind(wx.EVT_MENU, lambda func: self.OnDeleteRow(rc_row), mn3)
        # else:   # oberhalb der ersten Zeile (im Spaltenheader)
        #    pass

        if rc_col > -1:  # im Bereich von Spalten
            if selected_cols_count > 1:
                mn1 = menu.Append(wx.ID_ANY, f"{selected_cols_count} Spalten vor dieser (Spalte {col_label}) einfügen")
                mn2 = menu.Append(wx.ID_ANY, f"{selected_cols_count} Spalten am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, f"{selected_cols_count} Spalten löschen")
            else:
                mn1 = menu.Append(wx.ID_ANY, f"eine Spalte vor dieser (Spalte {col_label}) einfügen")
                mn2 = menu.Append(wx.ID_ANY, "eine Spalte am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, f"Spalte {col_label} löschen")
            self.Bind(wx.EVT_MENU, lambda func: self.OnInsertCol(rc_col, selected_cols_count), mn1)
            self.Bind(wx.EVT_MENU, lambda func: self.OnAppendCol(selected_cols_count), mn2)
            self.Bind(wx.EVT_MENU, lambda func: self.OnDeleteCol(rc_col), mn3)
        # else:   # links von der ersten Spalte (im Zeilenheader)
        #    pass

        # Merged cells menu items
        menu.AppendSeparator()
        # "Zellen verbinden" – nur bei genau einem zusammenhängenden Block
        block_tl = self.GetSelectionBlockTopLeft()
        block_br = self.GetSelectionBlockBottomRight()
        cursor_row = self.GetGridCursorRow()
        cursor_col = self.GetGridCursorCol()
        can_merge = (
            len(block_tl) == 1
            and len(self.GetSelectedCells()) == 0
            and len(self.GetSelectedRows()) == 0
            and len(self.GetSelectedCols()) == 0
        )
        mn_merge = menu.Append(wx.ID_ANY, "Zellen verbinden")
        mn_merge.Enable(can_merge)
        if can_merge:
            merge_r1, merge_c1 = block_tl[0]
            merge_r2, merge_c2 = block_br[0]
            self.Bind(wx.EVT_MENU, lambda e, r1=merge_r1, c1=merge_c1, r2=merge_r2, c2=merge_c2: self.OnMergeCells(r1, c1, r2, c2), mn_merge)

        # "Verbindung aufheben" – wenn Cursor oder Selektion eine verbundene Zelle berührt
        def _find_merge_origin(row, col):
            """Gibt (r, c) der Ursprungszelle zurück, wenn (row, col) Teil eines Merge ist, sonst None."""
            if (row, col) in self.merged_cells:
                return row, col
            # Prüfe ob diese Zelle von einer anderen Zelle überdeckt wird
            nr, nc, kind = self.GetCellSize(row, col)
            if nr < 0 or nc < 0:
                # Überdeckte Zelle – suche Ursprung
                for (mr, mc), (mnr, mnc) in self.merged_cells.items():
                    if mr <= row < mr + mnr and mc <= col < mc + mnc:
                        return mr, mc
            return None

        merge_origin = _find_merge_origin(cursor_row, cursor_col)
        mn_unmerge = menu.Append(wx.ID_ANY, "Verbindung aufheben")
        mn_unmerge.Enable(merge_origin is not None)
        if merge_origin is not None:
            self.Bind(wx.EVT_MENU, lambda e, orig=merge_origin: self.OnUnmergeCells(*orig), mn_unmerge)

        menu.AppendSeparator()
        mn = menu.Append(wx.ID_ANY, "Kopieren")
        self.Bind(wx.EVT_MENU, self.OnCopy, mn)
        mn = menu.Append(wx.ID_ANY, f"Einfügen (in Zelle {col_label}:{row_label})")
        self.Bind(wx.EVT_MENU, lambda func: self.OnPaste(rc_row, rc_col, text), mn)

        text = ''
        if wx.TheClipboard.Open():
            data = wx.TextDataObject()
            clipboard_has_data = wx.TheClipboard.GetData(data)
            mn.Enable(clipboard_has_data)
            if clipboard_has_data:
                text = data.GetText()
            wx.TheClipboard.Close()

        if rc_col > -1 or rc_row > -1:
            menu.AppendSeparator()
        if rc_col == -1:
            mn = menu.Append(wx.ID_ANY, "Optimale Spaltenbreite (alle)")
        else:
            mn = menu.Append(wx.ID_ANY, f"Optimale Spaltenbreite (Spalte {col_label})")
        self.Bind(wx.EVT_MENU, lambda func: self.OnColAutosize(rc_col), mn)
        if rc_row == -1:
            mn = menu.Append(wx.ID_ANY, "Optimale Zeilenhöhe (alle)")
        else:
            mn = menu.Append(wx.ID_ANY, f"Optimale Zeilenhöhe (Zeile {row_label})")
        self.Bind(wx.EVT_MENU, lambda func: self.OnRowAutosize(rc_row), mn)

        menu.AppendSeparator()
        mn_fmt = menu.Append(wx.ID_ANY, "Zelle(n) formatieren...")
        self.Bind(wx.EVT_MENU, lambda e: self.OnFormatCells(rc_row, rc_col), mn_fmt)

        self.PopupMenu(menu)
        menu.Destroy()

    def OnFormatCells(self, rc_row, rc_col):
        """Öffnet den Dialog 'Zelle(n) formatieren' und wendet die Einstellungen an."""
        # Referenzzelle für Vorschau: Cursor oder angeklickte Zelle
        cursor_row = self.GetGridCursorRow()
        cursor_col = self.GetGridCursorCol()
        if rc_row >= 0:
            cursor_row = rc_row
        if rc_col >= 0:
            cursor_col = rc_col

        cell = self.GetCell(cursor_row, cursor_col)
        attr = cell.attr if cell else None

        dlg = CellFormatDialog(self, cell, attr)
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return

        fmt_type = dlg.get_format_type()
        fmt_str = dlg.get_format_str()
        font = dlg.get_font()
        txt_colour = dlg.get_text_colour()
        halign = dlg.get_halign()
        valign = dlg.get_valign()
        wrap = dlg.get_wrap()
        border_state = dlg.get_border_state()
        line_style = dlg.get_line_style()
        line_colour = dlg.get_line_colour()
        dlg.Destroy()

        # Alle betroffenen Zellen ermitteln
        cols = self.GetSelectedCols()
        rows = self.GetSelectedRows()
        cells = self.GetSelectedCells()
        block_tl = self.GetSelectionBlockTopLeft()
        block_br = self.GetSelectionBlockBottomRight()
        col_cnt = self.GetNumberCols()
        row_cnt = self.GetNumberRows()

        target_cells = set()
        for col in cols:
            for row in range(row_cnt):
                target_cells.add((row, col))
        for row in rows:
            for col in range(col_cnt):
                target_cells.add((row, col))
        for row, col in cells:
            target_cells.add((row, col))
        for nr in range(len(block_tl)):
            r1, c1 = block_tl[nr]
            r2, c2 = block_br[nr]
            for row in range(r1, r2 + 1):
                for col in range(c1, c2 + 1):
                    target_cells.add((row, col))
        if not target_cells:
            target_cells.add((cursor_row, cursor_col))

        for row, col in target_cells:
            # Zelle ggf. anlegen
            c = self.GetCell(row, col)
            if c is None:
                self.AddCell(row, col)
                c = self.GetCell(row, col)
            if c is None:
                continue

            # Format
            self.GetTable().SetFormatType(row, col, fmt_type)
            self.GetTable().SetFormatStr(row, col, fmt_str)
            if fmt_type in (XLBOOK_FORMAT_DATE, XLBOOK_FORMAT_TIME):
                self.GetTable().SetType(row, col, XLBOOK_CELL_DATE)

            # Schrift
            if font.IsOk():
                self.SetCellFont(row, col, font)
            self.SetCellTextColour(row, col, txt_colour)

            # Ausrichtung
            self.SetCellAlignment(row, col, halign, valign)
            c.attr.align_h = halign
            c.attr.align_v = valign
            c.attr.text_wrapped = 1 if wrap else 0

            # Rahmen – Außenrahmen und Diagonalen direkt auf jede Zelle
            a = c.attr
            _no = XLBOOK_LINE_STYLE_NO_LINE

            def _set(border, active):
                if active:
                    a.SetBorder(border, line_style, line_colour)
                else:
                    # Rahmen löschen: direkt Attribut setzen
                    if border == XLBOOK_BORDER_TOP:
                        a.border_top_line_style = _no
                    elif border == XLBOOK_BORDER_RIGHT:
                        a.border_right_line_style = _no
                    elif border == XLBOOK_BORDER_BOTTOM:
                        a.border_bottom_line_style = _no
                    elif border == XLBOOK_BORDER_LEFT:
                        a.border_left_line_style = _no
                    elif border == XLBOOK_BORDER_DIAG_UP:
                        a.border_diag_up = False
                    elif border == XLBOOK_BORDER_DIAG_DOWN:
                        a.border_diag_down = False

            _set(XLBOOK_BORDER_TOP,       border_state['outer_top'])
            _set(XLBOOK_BORDER_RIGHT,     border_state['outer_right'])
            _set(XLBOOK_BORDER_BOTTOM,    border_state['outer_bottom'])
            _set(XLBOOK_BORDER_LEFT,      border_state['outer_left'])
            _set(XLBOOK_BORDER_DIAG_UP,   border_state['diag_up'])
            _set(XLBOOK_BORDER_DIAG_DOWN, border_state['diag_down'])

        self.Refresh()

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
                self.AutoSizeColumn(col, setAsMin=False)
        else:
            self.AutoSizeColumns(setAsMin=False)

    def OnRowAutosize(self, rc_row):
        if rc_row > -1:
            rows = self.GetSelectedRows()
            if not rows:
                rows = [rc_row]
            for row in rows:
                self.AutoSizeRow(row, setAsMin=False)
        else:
            self.AutoSizeRows(setAsMin=False)

    def OnMergeCells(self, r1, c1, r2, c2):
        nr = r2 - r1 + 1
        nc = c2 - c1 + 1
        self.SetCellSize(r1, c1, nr, nc)
        self.merged_cells[(r1, c1)] = (nr, nc)
        self.Refresh()

    def OnUnmergeCells(self, row, col):
        if (row, col) not in self.merged_cells:
            return
        nr, nc = self.merged_cells.pop((row, col))
        self.SetCellSize(row, col, 1, 1)
        self.Refresh()

    def AddCell(self, row, col):
        self.GetTable().AddCell(row, col)

    def GetCell(self, row, col):
        return self.GetTable().GetCell(row, col)

    def GetCellBorder(self, row, col, border):
        attr = self.GetTable().GetAttr(row, col)
        return attr.GetBorder(border)

    def SetCellValue(self, row, col, value):
        self.GetTable().SetValue(row, col, value)

    def SetValueAutoType(self, row, col, value):
        """ Set cell value and automaticaly set the cell type. """
        self.GetTable().SetValueAutoType(row, col, value)

    def SetCellType(self, row, col, cell_typ):
        self.GetTable().SetType(row, col, cell_typ)
        
    def SetCellFormatStr(self, row, col, format_str):
        self.GetTable().SetFormatStr(row, col, format_str)

    def SetCellDtFormatStr(self, row, col, format_str):
        self.GetTable().SetDtFormatStr(row, col, format_str)

    def SetRowBackgroundColour(self, row, colour):
        nrows = self.GetNumberRows()
        if row > nrows:
            raise ValueError

        for col in range(self.GetNumberCols()):
            self.SetCellBackgroundColour(row, col, colour)

    def GetCellValueAsString(self, row, col):
        return self.GetTable().GetValueAsString(row, col)

    def GetCellValueAsCustom(self, row, col, type_name):
        return self.GetTable().GetValueAsCustom(row, col, type_name)

    def SetColAlignment(self, col, horiz, vert):
        for row in range(self.GetNumberRows()):
            self.SetCellAlignment(row, col, horiz, vert)

    def SetRowAlignment(self, row, horiz, vert):
        for col in range(self.GetNumberCols()):
            self.SetCellAlignment(row, col, horiz, vert)

    def GetTable(self) -> XLTable:
        """
        GetTable() -> GridTableBase

        Returns a base pointer to the current table object.
        """
        return self._table
