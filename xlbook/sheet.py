import logging
import wx
import wx.grid
from .defs import XLGRID_ENABLE_POPUPMENU, XLGRID_ALIGN_INVALID, XLGRID_ALIGN_LEFT, XLGRID_ALIGN_RIGHT, \
    XLGRID_ALIGN_CENTER, XLGRID_ALIGN_TOP, XLGRID_ALIGN_BOTTOM, XLGRID_ALIGN_BLOCK, XLGRID_ALIGN_FILLED
from .gridmisc import XLCellRenderer, XLValidator
from .gridtable import XLGridTable


__author__ = 'topic'


logger = logging.getLogger('xlbook.sheet')
logger.debug('importing %s' % __file__)


class Sheet(wx.grid.Grid):
    def __init__(self, parent, xlgridStyle=0, nrows=0, ncols=0):
        super(Sheet, self).__init__(parent, name='Sheet')
        logger.debug('Sheet init')

        self._xlgridStyle = xlgridStyle
        self.SetDefaultCellOverflow(False)
        self.EnableGridLines(False)

        self.Bind(wx.EVT_KEY_UP, self.OnKeyUp)
        if xlgridStyle & XLGRID_ENABLE_POPUPMENU:
            self.Bind(wx.grid.EVT_GRID_CELL_RIGHT_CLICK, self.OnGridPopupMenu)
            self.Bind(wx.grid.EVT_GRID_LABEL_RIGHT_CLICK, self.OnGridPopupMenu)
        wx.GetTopLevelParent(self).Bind(wx.EVT_CLOSE, self.OnClose)

        self._table = XLGridTable(self)
        self.SetTable(self._table)

        self.AddCell(nrows, ncols)

        self.SetDefaultRenderer(XLCellRenderer())
        self.GetGridWindow().SetValidator(XLValidator())

    def OnClose(self, event):
        if self.IsCellEditControlEnabled():
            print('jupp')
            self.HideCellEditControl()
        event.Skip()

    def OnKeyUp(self, event):
        logger.debug('Sheet OnKeyUp')
        if not event.ControlDown():
            event.Skip()
            return
        if event.GetKeyCode() == 67:
            # Strg-C
            self.OnCopy(event)

    def OnCopy(self, event):
        logger.debug('Sheet OnCopy')
        class Selection:
            cells = self.GetSelectedCells()
            blocksTL = self.GetSelectionBlockTopLeft()
            blocksBR = self.GetSelectionBlockBottomRight()
            rows = self.GetSelectedRows()
            cols = self.GetSelectedCols()
        hAlignToStr = {
            XLGRID_ALIGN_INVALID : 'inherit',
            XLGRID_ALIGN_LEFT : 'left',
            XLGRID_ALIGN_RIGHT : 'right',
            XLGRID_ALIGN_CENTER : 'middle',
            XLGRID_ALIGN_BLOCK : 'justify',
            XLGRID_ALIGN_FILLED : 'middle'
            }
        vAlignToStr = {
            XLGRID_ALIGN_TOP : 'top',
            XLGRID_ALIGN_CENTER : 'middle',
            XLGRID_ALIGN_BOTTOM : 'bottom',
            }

        #print()
        #print('isSelection', self.IsSelection())
        #print('mode', self.GetSelectionMode())
        #print('cells', len(Selection.cells), Selection.cells)
        #print('sel rows', len(Selection.rows), Selection.rows)
        #print('sel cols', len(Selection.cols), Selection.cols)
        #print('blocks TL', len(Selection.blocksTL), Selection.blocksTL)
        #print('blocks BR', len(Selection.blocksBR), Selection.blocksBR)
        #print('-----------------------------------------------')
        block_cnt = len(Selection.blocksTL)
        cell_cnt = len(Selection.cells)
        if block_cnt > 1 or cell_cnt > 1:
            dlg = wx.MessageDialog(self,'Es kann nur ein/e einzelne/r Block/Zelle kopiert werden.', 'Hinweis', wx.ICON_INFORMATION)
            dlg.ShowModal()
            return

        copyText = ''
        copyHtml = ''
        tBody = ''
        if not self.IsSelection():
            row_start = row_end = self.GetGridCursorRow()
            col_start = col_end = self.GetGridCursorCol()
        elif len(Selection.rows) > 0:
            row_start, row_end = min(Selection.rows), max(Selection.rows)
            col_start, col_end = 0, self.GetNumberCols()-1
        elif len(Selection.cols) > 0:
            row_start, row_end = 0, self.GetNumberRows()-1
            col_start, col_end = min(Selection.cols), max(Selection.cols)
        elif block_cnt == 1:
            row_start, col_start = Selection.blocksTL[0]
            row_end, col_end = Selection.blocksBR[0]
        elif cell_cnt == 1:
            row_start, col_start = Selection.cells[0]
            row_end, col_end = Selection.cells[0]
        else:
            return
        #print('von (%d, %d) bis (%d, %d)' % (row_start, col_start, row_end, col_end))
        #print('-----------------------------------------------')
        for row in range(row_start, row_end+1):
            rowText = ''
            rowHtml = ''
            for col in range(col_start, col_end+1):
                #print(row, col)
                h, v = self.GetCellAlignment(row, col)
                alignh = hAlignToStr[h]
                alignv = vAlignToStr[v]
                text = self.GetCellValueAsString(row, col)
                rowText += '%s\t' % text
                rowHtml += '<td style="text-align: %s; vertical-align: %s">%s</td>' % (alignh, alignv, text)
            copyText += '%s\n' % rowText
            tBody += '<tr>%s</tr>\n' % rowHtml
        copyHtml += '<table>\n%s</table>' %  tBody
        #print(copyText)
        #print('-----------------------------------------------')
        self.CopyToClipboard(copyText, copyHtml)

    def CopyToClipboard(self, copyText, copyHtml=None):
        data = wx.DataObjectComposite()
        if copyHtml:
            data.Add(wx.HTMLDataObject(copyHtml), True)
        data.Add(wx.TextDataObject(copyText))

        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(data)
            wx.TheClipboard.Close()
        return

    def OnGridPopupMenu(self, event):
        logger.debug('Sheet OnGridPopupMenu')
        #if not self.IsSelection():
        #    return

        rows = self.GetNumberRows()
        if rows == 0:
            return

        rcRow = event.GetRow()
        rcCol = event.GetCol()

        selectedRows = len(self.GetSelectedRows())
        selectedCols = len(self.GetSelectedCols())

        menu = wx.Menu()

        if rcRow > -1: # im Bereich von Zeilen
            if selectedRows>1: # mehr als eine Zeile markiert
                mn1 = menu.Append(wx.ID_ANY, "Zeilen vor dieser einfügen")
                mn2 = menu.Append(wx.ID_ANY, "Zeilen am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, "Zeilen löschen")
            else:   # keine oder nur eine Zeile markiert bzw. auf einer geklickt
                mn1 = menu.Append(wx.ID_ANY, "Zeile vor dieser einfügen")
                mn2 = menu.Append(wx.ID_ANY, "Zeile am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, "Zeile löschen")
            self.Bind(wx.EVT_MENU, lambda event: self.OnInsertRow(rcRow, selectedRows), mn1)
            self.Bind(wx.EVT_MENU, lambda event: self.OnAppendRow(selectedRows), mn2)
            self.Bind(wx.EVT_MENU, lambda event: self.OnDeleteRow(rcRow), mn3)
        #else:   # oberhalb der ersten Zeile (Spaltenheader)
        #    pass

        if rcCol > -1: # im Bereich von Spalten
            if selectedCols > 1:
                mn1 = menu.Append(wx.ID_ANY, "Spalten vor dieser einfügen")
                mn2 = menu.Append(wx.ID_ANY, "Spalten am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, "Spalten löschen")
            else:
                mn1 = menu.Append(wx.ID_ANY, "Spalte vor dieser einfügen")
                mn2 = menu.Append(wx.ID_ANY, "Spalte am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, "Spalte löschen")
            self.Bind(wx.EVT_MENU, lambda event: self.OnInsertCol(rcCol, selectedCols), mn1)
            self.Bind(wx.EVT_MENU, lambda event: self.OnAppendCol(selectedCols), mn2)
            self.Bind(wx.EVT_MENU, lambda event: self.OnDeleteCol(rcCol), mn3)
        #else:   # links von der ersten Spalte (Zeilenheader)
        #    pass
        if rcCol > -1 or rcRow > -1:
            menu.AppendSeparator()
        if rcCol == -1:
            mn = menu.Append(wx.ID_ANY, "Optimale Spaltenbreite (alle)")
        else:
            mn = menu.Append(wx.ID_ANY, "Optimale Spaltenbreite")
        self.Bind(wx.EVT_MENU, lambda event: self.OnColAutosize(rcCol), mn)
        if rcRow == -1:
            mn = menu.Append(wx.ID_ANY, "Optimale Zeilenhöhe (alle)")
        else:
            mn = menu.Append(wx.ID_ANY, "Optimale Zeilenhöhe")
        self.Bind(wx.EVT_MENU, lambda event: self.OnRowAutosize(rcRow), mn)
        menu.AppendSeparator()
        mn = menu.Append(wx.ID_ANY, "Kopieren")
        self.Bind(wx.EVT_MENU,self.OnCopy, mn)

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
        self.Bind(wx.EVT_MENU, lambda event: self.OnPaste(rcRow, rcCol, text), mn)
        self.PopupMenu(menu)
        menu.Destroy()

    def OnPaste(self, row, col, text):
        self.SetCellValue(row, col, text)

    def OnInsertRow(self, rcRow, selectedRows):
        newRows = selectedRows if selectedRows>0 else 1
        self.InsertRows(rcRow, newRows)

    def OnAppendRow(self, selectedRows):
        newRows = selectedRows if selectedRows>0 else 1
        self.AppendRows(newRows)

    def OnDeleteRow(self, rcRow):
        if rcRow == -1:
            return
        delrows = self.GetSelectedRows()
        if not delrows: delrows = [rcRow]
        delrows.sort(reverse=True)
        for row in delrows:
            try:
                self.DeleteRows(row, 1)
            except IndexError:
                continue

    def OnInsertCol(self, rcCol, selectedCols):
        newcols = selectedCols if selectedCols>0 else 1
        self.InsertCols(rcCol, newcols)

    def OnAppendCol(self, selectedCols):
        newcols = selectedCols if selectedCols>0 else 1
        self.AppendCols(newcols)

    def OnDeleteCol(self, rcCol):
        if rcCol == -1:
            return
        delcols = self.GetSelectedCols()
        if not delcols: delcols = [rcCol]
        delcols.sort(reverse=True)
        for col in delcols:
            try:
                self.DeleteCols(col, 1)
            except IndexError:
                continue

    def OnColAutosize(self, rcCol):
        if rcCol > -1:
            cols = self.GetSelectedCols()
            if not cols: cols = [rcCol]
            for col in cols: self.AutoSizeColumn(col)
        else:
            self.AutoSizeColumns()

    def OnRowAutosize(self, rcRow):
        if rcRow > -1:
            rows = self.GetSelectedRows()
            if not rows: rows = [rcRow]
            for row in rows: self.AutoSizeRow(row)
        else:
            self.AutoSizeRows()

    def AddCell(self, row, col):
        self._table.AddCell(row, col)

    def GetCell(self, row, col):
        return self._table.GetCell(row, col)

    def GetCellBorder(self, row, col, border):
        logger.debug('Sheet GetCellBorder')
        attr = self.GetTable().GetAttr(row, col)
        return attr.GetBorder(border)

    def SetCellValue(self, row, col, value):
        logger.debug('Sheet SetCellValue')
        self._table.SetValue(row, col, value)

    def SetCellValueAs(self, row, col, value):
        ''' Set cell value and automaticaly set the cell type. '''
        logger.debug('Sheet SetCellValueAs')
        self._table.SetValueAs(row, col, value)

    def SetCellType(self, row, col, cell_typ):
        logger.debug('Sheet SetCellType')
        self._table.SetType(row, col, cell_typ)

    def SetRowBackgroundColour(self, row, colour):
        logger.debug('Sheet SetRowBackgroundColour')
        nrows = self.GetNumberRows()
        if row > nrows: raise ValueError

        for col in range(self.GetNumberCols()):
            self.SetCellBackgroundColour(row, col, colour)

    def GetCellValueAsString(self, row, col):
        logger.debug('Sheet GetCellValueAsString')
        logger.debug('Sheet GetCellBorder')
        return self._table.GetValueAsString(row, col)

    def GetCellValueAsCustom(self, row, col, typeName):
        return self._table.GetValueAsCustom(row, col, typeName)

    def SetColAlignment(self, col, horiz, vert):
        logger.debug('Sheet SetColAlignment')
        logger.debug('Sheet GetCellBorder')
        for row in range(self.GetNumberRows()):
            self.SetCellAlignment(row, col, horiz, vert)

    def SetRowAlignment(self, row, horiz, vert):
        logger.debug('Sheet SetRowAlignment')
        for col in range(self.GetNumberCols()):
            self.SetCellAlignment(row, col, horiz, vert)

