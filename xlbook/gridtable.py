import logging
import sys
import wx
import wx.grid
from .cell import Cell, XLGridCellAttr
from .defs import GridXlColDeleted, GridXlColAppended, GridXlRowInserted, GridXlColInserted, GridXlRowAppended, \
    GridXlRowDeleted, WXGRID_TYPE_TO_XLGRID_TYPE, XLGRID_CELL_EMPTY, XLGRID_CELL_TEXT, XLGRID_CELL_NUMBER, \
    XLGRID_CELL_DATE, XLGRID_CELL_BOOLEAN, GridXlCellChanged, XLGRID_CELL_BLANK, XLGRID_CELL_ERROR
from .utils import FormatValue
from .gridmisc import XLDateEditor, XLCellRenderer, XLNumberEditor

__author__ = 'topic'


logger = logging.getLogger('xlbook')
logger.debug('importing %s' % __file__)


class XLGridTable(wx.grid.GridTableBase):
    def __init__(self, book):
        super(XLGridTable, self).__init__()
        logger.debug('XLGridTable init')
        self.cells = None
        self.book = book

    def DeleteCols(self, pos=0, numCols=1):
        logger.debug('XLGridTable DeleteCols')
        try:
            cols = len(self.cells[0]) #  self.GetNumberCols()
        except (KeyError, IndexError):
            return False
        rows = len(self.cells) #  self.GetNumberRows()
        for row in range(rows):
            for col in range(pos, pos+numCols):
                self.cells[row].pop(pos)
        self.NotifyColDeleted(cols-numCols, numCols)
        return True

    def NotifyColDeleted(self, pos, numCols):
        sheet = self.GetView()
        msg = wx.grid.GridTableMessage(self,
            wx.grid.GRIDTABLE_NOTIFY_COLS_DELETED, pos, numCols)
        sheet.ProcessTableMessage(msg)

        xlgrid = sheet.GetParent()
        evt = GridXlColDeleted(pos=pos, numCols=numCols)
        evt.SetEventObject(xlgrid)
        wx.PostEvent(xlgrid, evt)

    def AppendCols(self, numCols=1):
        logger.debug('XLGridTable AppendCols')
        self._AppendOrInsertCols(sys.maxsize, numCols)
        self.NotifyColAppended(numCols)
        return True

    def NotifyColAppended(self, numCols):
        sheet = self.GetView()
        msg = wx.grid.GridTableMessage(self,
            wx.grid.GRIDTABLE_NOTIFY_COLS_APPENDED, numCols)
        sheet.ProcessTableMessage(msg)

        xlgrid = sheet.GetParent()
        evt = GridXlColAppended(numCols=numCols)
        evt.SetEventObject(xlgrid)
        wx.PostEvent(xlgrid, evt)

    def InsertCols(self, pos=0, numCols=1):
        logger.debug('XLGridTable InsertCols')
        self._AppendOrInsertCols(pos, numCols)
        self.NotifyColInserted(pos, numCols)
        return True

    def _AppendOrInsertCols(self, pos=0, numCols=1):
        logger.debug('XLGridTable AppendOrInsertCols')
        rows = self.GetNumberRows()
        if not self.cells:
            self.cells = []
        if rows == 0:
            row = [Cell() for i in range(numCols)]
            self.cells.append(row)
            self.NotifyRowInserted(pos, 1)
        else:
            for i in range(numCols):
                for row in range(rows):
                    self.cells[row].insert(pos, Cell())

    def _AppendOrInsertRows(self, pos=0, numRows=1):
        logger.debug('XLGridTable AppendOrInsertRows')
        cols = self.GetNumberCols()
        #if cols == 0: cols = 1
        if not self.cells:
            self.cells = []

        for i in range(numRows):
            row = []
            for col in range(cols):
                row.append(Cell())
            self.cells.insert(pos, row)

    def AddCell(self, row, col):
        logger.debug('XLGridTable AddCell')
        ncols = self.GetNumberCols()
        if ncols < col+1:
            self.AppendCols(col-ncols+1)
            #self.AppendOrInsertCols(ncols, col-ncols+1)
        nrows = self.GetNumberRows()
        if nrows < row+1:
            self.AppendRows(row-nrows+1)
            #self._AppendOrInsertRows(nrows, row-nrows+1)

    '''
    def AddCell(self, row, col):
        row -= 1
        col -= 1
        logger.debug('XLGridTable AddCell')
        ncols = self.GetNumberCols() - 1
        nrows = self.GetNumberRows() - 1
        cdiff = ncols - col
        rdiff = nrows - row

        if not self.cells:
            self.cells = []

        if cdiff > 0 and rdiff > 0:
            new_row = []
            for c in range(cdiff):
                new_row.append(Cell())
            for r in range(rdiff):
                self.cells.append(new_row)
        elif cdiff > 0:
            new_row = []
            for c in range(cdiff):
                new_row.append(Cell())
            for r in range(nrows):
                self.cells[r].append(new_row)
        elif rdiff > 0:
            new_row = []
            for c in range(ncols):
                new_row.append(Cell())
            for r in range(rdiff):
                self.cells.append(new_row)
        else:
            # Zellen nach rechts verschieben in der Zeile, bei anderen anhängen
            self.cells.insert[row](col, Cell())
            for r in range(nrows):
                if r == row:
                    continue
                self.cells.append(Cell())
    '''

    def InsertRows(self, pos=0, numRows=1):
        logger.debug('XLGridTable InsertRows')
        self._AppendOrInsertRows(pos, numRows)
        self.NotifyRowInserted(pos, numRows)
        return True

    def NotifyRowInserted(self, pos, numRows):
        sheet = self.GetView()
        msg = wx.grid.GridTableMessage(self,
            wx.grid.GRIDTABLE_NOTIFY_ROWS_INSERTED, pos, numRows)
        sheet.ProcessTableMessage(msg)

        xlgrid = sheet.GetParent()
        evt = GridXlRowInserted(pos=pos, numRows=numRows)
        evt.SetEventObject(xlgrid)
        wx.PostEvent(xlgrid, evt)

    def NotifyColInserted(self, pos, numCols):
        sheet = self.GetView()
        msg = wx.grid.GridTableMessage(self,
            wx.grid.GRIDTABLE_NOTIFY_COLS_INSERTED, pos, numCols)
        sheet.ProcessTableMessage(msg)

        xlgrid = sheet.GetParent()
        evt = GridXlColInserted(pos=pos, numCols=numCols)
        evt.SetEventObject(xlgrid)
        wx.PostEvent(xlgrid, evt)

    def AppendRows(self, numRows=1):
        logger.debug('XLGridTable AppendRows')
        self._AppendOrInsertRows(sys.maxsize, numRows)
        self.NotifyRowAppended(numRows)
        return True

    def NotifyRowAppended(self, numRows):
        sheet = self.GetView()
        msg = wx.grid.GridTableMessage(self,
            wx.grid.GRIDTABLE_NOTIFY_ROWS_APPENDED, numRows)
        sheet.ProcessTableMessage(msg)

        xlgrid = sheet.GetParent()
        evt = GridXlRowAppended(numRows=numRows)
        evt.SetEventObject(xlgrid)
        wx.PostEvent(xlgrid, evt)

    def DeleteRows(self, pos=0, numRows=1):
        logger.debug('XLGridTable DeleteRows')
        rows = self.GetNumberRows()
        cols = self.GetNumberCols()
        if rows<1:
            return False
        for row in range(pos, pos+numRows):
            self.cells.pop(pos)
        self.NotifyRowDeleted(rows-numRows, numRows)
        return True

    def NotifyRowDeleted(self, pos, numRows):
        sheet = self.GetView()
        msg = wx.grid.GridTableMessage(self,
            wx.grid.GRIDTABLE_NOTIFY_ROWS_DELETED, pos, numRows)
        sheet.ProcessTableMessage(msg)

        xlgrid = sheet.GetParent()
        evt = GridXlRowDeleted(pos=pos, numRows=numRows)
        evt.SetEventObject(xlgrid)
        wx.PostEvent(xlgrid, evt)

    def SetAttr(self, attr, row, col):
        logger.debug('XLGridTable SetAttr')
        self.cells[row][col].attr = attr

    def GetAttr(self, row, col, kind=wx.grid.GridCellAttr.Any):
        #logger.debug('XLGridTable GetAttr')
        try:
          attr = self.cells[row][col].attr
          if not isinstance(attr, XLGridCellAttr):
              attr = XLGridCellAttr()
        except IndexError:
          attr = XLGridCellAttr()
        attr.IncRef()
        return attr

    def GetNumberRows(self):
        logger.debug('XLGridTable GetNumberRows')
        if not self.cells:
            return 0
        else:
            return len(self.cells)

    def GetNumberCols(self):
        logger.debug('XLGridTable GetNumberCols')
        if not self.cells:
            return 0
        else:
            return len(self.cells[0])

    def CanGetValueAs(self, row, col, typeName):
        logger.debug('XLGridTable CanGetValueAs')
        cellType = self.cells[row][col].type

        if WXGRID_TYPE_TO_XLGRID_TYPE[typeName] == cellType:
            return True
        else:
            return False

    def GetValue(self, row, col):
        logger.debug('XLGridTable GetValue')
        val = self.cells[row][col].value
        #print(row, col, XLGRID_CELL_TYPE[self.cells[row][col].type], type(val))
        return val if isinstance(val, str) else self.GetValueAsString(row, col)

    def GetValueAsString(self, row, col):
        logger.debug('XLGridTable GetValueAsString')
        cell = self.cells[row][col]
        text = FormatValue(cell)
        return(text)

    def GetValueAsBool(self, row, col):
        logger.debug('XLGridTable GetValueAsBool')
        return self.GetValue(row, col)

    def GetValueAsCustom(self, row, col, typeName):
        logger.debug('XLGridTable GetValueAsCustom')
        return 'CustomValue: '+str(typeName)

    def GetValueAsDouble(self, row, col):
        logger.debug('XLGridTable GetValueAsDouble')
        return float(self.cells[row][col].value)

    def GetValueAsLong(self, row, col):
        logger.debug('XLGridTable GetValueAsLong')
        return float(self.cells[row][col].value)

    def GetValueAsDateTime(self, row, col):
        logger.debug('XLGridTable GetValueAsDateTime')
        # TODO; prüfen ob 'value' wirklich 'DateTime' ist.
        return self.cells[row][col].value

    def SetValueAs(self, row, col, value):
        logger.debug('XLGridTable SetValueAs')
        # TODO: format_str beachten
        new_type = XLGRID_CELL_EMPTY

        if isinstance(value, str):
            new_type = XLGRID_CELL_TEXT
        elif isinstance(value, (float, int)):
            new_type = XLGRID_CELL_NUMBER
        elif isinstance(value, wx.DateTime):
            new_type = XLGRID_CELL_DATE
        elif isinstance(value, bool):
            new_type = XLGRID_CELL_BOOLEAN
        elif value in (None, ''):
            new_type = XLGRID_CELL_EMPTY
            value = ''

        try:
            self.SetType(row, col, new_type)
        except IndexError:
            self.AddCell(row, col)
            self.SetType(row, col, new_type)
        self.SetValue(row, col, value)

    def SetValue(self, row, col, value):
        logger.debug('XLGridTable SetValue')
        self.cells[row][col].value = value

        sheet = self.GetView()
        if sheet:
            msg = wx.grid.GridTableMessage(self, wx.grid.GRIDTABLE_REQUEST_VIEW_GET_VALUES)
            sheet.ProcessTableMessage(msg)

            xlgrid = sheet.GetParent()
            evt = GridXlCellChanged(row=row, col=col, value=value)
            evt.SetEventObject(xlgrid)
            wx.PostEvent(xlgrid, evt)

    def SetType(self, row, col, cell_type):
        logger.debug('XLGridTable SetType')
        self.cells[row][col].type = cell_type
        attr = self.GetAttr(row, col, wx.grid.GridCellAttr.Any)
        if cell_type == XLGRID_CELL_DATE:
            # TODO: prüfen ob schon ein gültiger DTFormatStr vorhanden ist, dann diesen nutzen
            #dt_format = '%d.%m.%Y'
            #self.SetDtFormatStr(row, col, '%x')
            #dt_format = self.cells[row][col].dt_format_str
            #if self.GetFormatStr(row, col) == u'@':
            #self.SetFormatStr(row, col, 'DD/MM/YYYY')
            attr.SetEditor(XLDateEditor())
            attr.SetRenderer(None)
            #attr.SetRenderer(wx.grid.GridCellDateTimeRenderer('%x'))
        elif cell_type == XLGRID_CELL_BOOLEAN:
            attr.SetReadOnly(True)
            attr.SetEditor(None)
            #attr.SetRenderer(XLBoolRenderer(self.GetView(), row, col))
        elif cell_type == XLGRID_CELL_NUMBER:
            attr.SetEditor(XLNumberEditor())
            attr.SetRenderer(None)
        elif cell_type in (XLGRID_CELL_EMPTY, XLGRID_CELL_BLANK, XLGRID_CELL_TEXT, XLGRID_CELL_ERROR):
            attr.SetEditor(None)
            attr.SetRenderer(XLCellRenderer())
            pass

    def SetFormatStr(self, row, col, format_str):
        logger.debug('XLGridTable SetFormatStr')
        self.cells[row][col].format_str = format_str

    def GetFormatStr(self, row, col):
        logger.debug('XLGridTable GetFormatStr')
        return self.cells[row][col].format_str

    def SetFormatType(self, row, col, format_type):
        logger.debug('XLGridTable SetFormatType')
        self.cells[row][col].format_type = format_type

    def GetFormatType(self, row, col):
        logger.debug('XLGridTable GetFormatType')
        return self.cells[row][col].format_type

    def GetDtFormatStr(self, row, col):
        logger.debug('XLGridTable GetDtFormatStr')
        return self.cells[row][col].dt_format_str

    def SetDtFormatStr(self, row, col, dt_format_str):
        logger.debug('XLGridTable SetDtFormatStr')
        self.cells[row][col].dt_format_str = dt_format_str

    def GetType(self, row, col):
        logger.debug('XLGridTable GetType')
        return self.cells[row][col].type

