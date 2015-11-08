# -*- coding: utf-8 -*-

import logging
import wx
import wx.adv
import wx.grid
import wx.lib.agw.aui
import wx.lib.newevent
import wx.lib.masked
from .defs import XLGRID_LINE_STYLE_NO_LINE, XLGRID_BORDER_TOP, XLGRID_BORDER_RIGHT, XLGRID_BORDER_BOTTOM, XLGRID_BORDER_LEFT, \
    XLGRID_BORDER_DIAG_UP, XLGRID_BORDER_DIAG_DOWN, XLGRID_ALIGN_RIGHT, XLGRID_ALIGN_CENTER, XLGRID_ALIGN_BOTTOM


__author__ = 'topic'


logger = logging.getLogger('xlbook.xlgrid')
logger.debug('importing %s' % __file__)


class XLBaseRenderer(wx.grid.GridCellRenderer):
    def __init__(self):
        super(XLBaseRenderer, self).__init__()
        logger.debug('XLBaseRenderer init')

        system_settings = wx.SystemSettings()
        self._selectcolor = system_settings.GetColour(index=wx.SYS_COLOUR_HIGHLIGHT)
        self._gridlinecolour = system_settings.GetColour(index=wx.SYS_COLOUR_3DLIGHT)

    def DrawLine(self, dc, x, y, w, h, lineStyle, lineColour):
        logger.debug('XLBaseRenderer DrawLine')
        if lineStyle == XLGRID_LINE_STYLE_NO_LINE:
            penColour = wx.LIGHT_GREY
            penWidth = 1
            penStyle = wx.PENSTYLE_SOLID
        else:
            penColour = lineColour
            penWidth = 3 if lineStyle >= 2 else 1 #2 if lineStyle == LINE_STYLE_MEDIUM else 1
            penStyle = wx.PENSTYLE_SOLID
        penlist = wx.PenList()
        pen = penlist.FindOrCreatePen(penColour, penWidth, penStyle)
        dc.SetPen(pen)
        dc.DrawLine(x, y, w, h)
        logger.debug('XLBaseRenderer DrawLine done')

    def DrawBG(self, grid, attr, dc, rect, row, col, isSelected):
        logger.debug('XLBaseRenderer DrawBG')
        x = rect.GetX()
        y = rect.GetY()
        w = rect.GetWidth()
        h = rect.GetHeight()

        #print('row', row, 'col', col, 'x', x, 'y', y, 'w', w, 'h', h)

        dc.SetBackgroundMode(wx.SOLID)
        try:
            colour = attr.GetBackgroundColour()
        except AssertionError:
            print(row, col)
        dc.SetBrush(wx.Brush(colour, wx.SOLID))
        #dc.SetPen(wx.TRANSPARENT_PEN)
        dc.DrawRectangle(x, y, w-1, h-1)
        if isSelected:
            dc.SetPen(wx.Pen(self._selectcolor))
            dc.SetBrush(wx.Brush(self._selectcolor, wx.SOLID))
            dc.DrawRectangle(x-1, y-1, w+1, h+1)

        # draw grid lines
        dc.SetPen(wx.Pen(self._gridlinecolour))
        dc.DrawRectangle(x-1, y-1, w+1, h+1)

        
        dc.SetBackgroundMode(wx.TRANSPARENT)

        spaceX = 1 if col == grid.GetNumberCols()-1 else 0
        spaceY = 1 if row == grid.GetNumberRows()-1 else 0
        
        #dc.SetLogicalFunction(wx.SET)
        if attr.HasBorder(XLGRID_BORDER_TOP):
            typ, clr = attr.GetBorder(XLGRID_BORDER_TOP)
            self.DrawLine(dc, x, y, x+w, y, typ, clr) # TOP
        if attr.HasBorder(XLGRID_BORDER_RIGHT):
            typ, clr = attr.GetBorder(XLGRID_BORDER_RIGHT)
            self.DrawLine(dc, x+w-spaceX, y, x+w-spaceX, y+h, typ, clr) # RIGHT
        if attr.HasBorder(XLGRID_BORDER_BOTTOM):
            typ, clr = attr.GetBorder(XLGRID_BORDER_BOTTOM)
            self.DrawLine(dc, x, y+h-spaceY, x+w, y+h-spaceY, typ, clr) # BOTTOM
        if attr.HasBorder(XLGRID_BORDER_LEFT):
            typ, clr = attr.GetBorder(XLGRID_BORDER_LEFT)
            self.DrawLine(dc, x, y, x, y+h, typ, clr) # LEFT
        if attr.HasBorder(XLGRID_BORDER_DIAG_UP):
            typ, clr = attr.GetBorder(XLGRID_BORDER_DIAG_UP)
            self.DrawLine(dc, x, y+h-spaceY, x+w, y-spaceY, typ, clr) # DIAGONAL UP
        if attr.HasBorder(XLGRID_BORDER_DIAG_DOWN):
            typ, clr = attr.GetBorder(XLGRID_BORDER_DIAG_DOWN)
            self.DrawLine(dc, x, y-spaceY, x+w, y+h-spaceY, typ, clr) # DIAGONAL DOWN
        dc.SetLogicalFunction(wx.COPY)

        logger.debug('XLBaseRenderer DrawBG done')


class XLBoolRenderer(XLBaseRenderer):
    def __init__(self, parent, row, col):
        super(XLBoolRenderer, self).__init__()
        logger.debug('XLBoolRenderer Init')
        if not parent: return
        self._chkbox = wx.CheckBox(parent.GetGridWindow(), wx.ID_ANY)
        self._parent = parent
        self._row = row
        self._col = col
        self._chkbox.Bind(wx.EVT_CHECKBOX, self.OnCheckbox)

    def OnCheckbox(self, event):
        logger.debug('XLBoolRenderer OnCheckbox')
        _gridData = self._parent.GetTable()
        value = self._chkbox.GetValue()
        _gridData.SetValue(self._row, self._col, value)
        logger.debug('XLBoolRenderer OnCheckbox done')

    def Draw(self, grid, attr, dc, rect, row, col, isSelected):
        logger.debug('XLBoolRenderer Draw')
        x = rect.GetX()
        y = rect.GetY()
        w = rect.GetWidth()
        h = rect.GetHeight()
        
        _gridData = self._parent.GetTable()
        attr = _gridData.GetAttr(row, col, wx.grid.GridCellAttr.Any)
        self.DrawBG(grid, attr, dc, rect, row, col, isSelected)
        
        self._chkbox.SetPosition((x+4, y+2))
        value = _gridData.GetValue(row, col)
        self._chkbox.SetValue(value)
        logger.debug('XLBoolRenderer Draw done')

    def GetBestSize(self, grid, attr, dc, row, col):
        logger.debug('XLBoolRenderer GetBestSize')
        return self._chkbox.GetBestSize()

    def Clone(self):
        logger.debug('XLBoolRenderer Clone')
        return XLBoolRenderer(self._parent, self._row, self._col)


class XLCellRenderer(XLBaseRenderer):
    def Draw(self, grid, attr, dc, rect, row, col, isSelected):
        logger.debug('XLBoolRenderer Draw')
        x = rect.GetX()
        y = rect.GetY()
        w = rect.GetWidth()
        h = rect.GetHeight()
        
        _gridData = grid.GetTable()
        attr = _gridData.GetAttr(row, col, wx.grid.GridCellAttr.Cell)
        self.DrawBG(grid, attr, dc, rect, row, col, isSelected)
        
        dc.SetFont(attr.GetFont())
        text = _gridData.GetValueAsString(row, col)
        if type(text) not in [str, str]:
            text = str(text)
        
        tw, th = dc.GetTextExtent(text)
        hAlign, vAlign = attr.GetAlignment()
        
        if hAlign == XLGRID_ALIGN_RIGHT:
            x += w - tw - 1
        elif hAlign == XLGRID_ALIGN_CENTER:
            x += w/2 - tw/2
        else:
            x += 1
        if vAlign == XLGRID_ALIGN_CENTER:
            y += h/2 - th/2
        elif vAlign == XLGRID_ALIGN_BOTTOM:
            y += h - th
        else:
            y += 1
        dc.SetTextForeground(attr.GetTextColour())
        dc.SetClippingRegion(rect)
        dc.DrawText(text, x, y)
        dc.DestroyClippingRegion()
        logger.debug('XLBoolRenderer Draw done')

    def GetBestSize(self, grid, attr, dc, row, col):
        logger.debug('XLBoolRenderer GetBestSize')
        gridData = grid.GetTable()
        text = gridData.GetValueAsString(row, col)
        dc.SetFont(attr.GetFont())
        w, h = dc.GetTextExtent(text)
        logger.debug('XLBoolRenderer GetBestSize done')
        return wx.Size(w, h)

    def Clone(self):
        logger.debug('XLBoolRenderer Clone')
        return XLCellRenderer()


class XLBoolEditor(wx.grid.GridCellEditor):
    def __init__(self):
        super(XLBoolEditor, self).__init__()
        logger.debug('XLBoolEditor init')
        self._handler = None

    def Create(self, parent, id, evtHandler):
        logger.debug('XLBoolEditor Create')
        self._chkbox = wx.CheckBox(parent, wx.ID_ANY)
        self.SetControl(self._chkbox)
        if evtHandler:
            self._handler = evtHandler
            self._chkbox.PushEventHandler(evtHandler)

    def Destroy(self):
        if self._handler:
            self._chkbox.RemoveEventHandler(self._handler)
            self._handler = None
        wx.grid.GridCellEditor.Destroy(self)

    def SetSize(self, rect):
        logger.debug('XLBoolEditor SetSize')
        self._chkbox.SetSize(rect.x, rect.y,
            -1, -1, wx.SIZE_AUTO)
    
    def BeginEdit(self, row, col, grid):
        logger.debug('XLBoolEditor BeginEdit')
        self._startValue = grid.GetTable().GetValue(row, col)
        x,y = self._chkbox.GetPosition()
        self._chkbox.SetPosition((x+4, y+2))
        self._chkbox.SetValue(self._startValue)
        self._chkbox.SetFocus()
        
    def EndEdit(self, row, col, grid, oldVal):
        logger.debug('XLBoolEditor EndEdit')
        val = self._chkbox.GetValue()
        if val != self._startValue:
            return val
        else:
            return None
    
    def ApplyEdit(self, row, col, grid):
        logger.debug('XLBoolEditor ApplyEdit')
        val = self._chkbox.GetValue()
        grid.GetTable().SetValue(row, col, val)
        self._startValue = False
        
    def Reset(self):
        logger.debug('XLBoolEditor Reset')
        self._chkbox.SetValue(self._startValue)

    def Clone(self):
        logger.debug('XLBoolEditor Clone')
        return XLBoolEditor()


class XLDateEditor(wx.grid.GridCellEditor):
    def __init__(self):
        super(XLDateEditor, self).__init__()
        logger.debug('XLDateEditor init')
        self._handler = None

    def Create(self, parent, id, evtHandler):
        logger.debug('XLDateEditor Create')
        self._dtpicker = wx.adv.DatePickerCtrl(parent, id, style=wx.adv.DP_DROPDOWN)
        self.SetControl(self._dtpicker)
        if evtHandler:
            self._handler = evtHandler
            self._dtpicker.PushEventHandler(evtHandler)

    def Destroy(self):
        if self._handler:
            self._dtpicker.RemoveEventHandler(self._handler)
            self._handler = None
        wx.grid.GridCellEditor.Destroy(self)

    def SetSize(self, rect):
        logger.debug('XLDateEditor SetSize')
        self._dtpicker.SetSize(rect.x, rect.y,
            rect.width+2, rect.height+2, wx.SIZE_AUTO)
    
    def BeginEdit(self, row, col, grid):
        logger.debug('XLDateEditor BeginEdit')
        self._startValue = grid.GetTable().GetValueAsDateTime(row, col)
        self._dtpicker.SetValue(self._startValue)
        self._dtpicker.SetFocus()
        
    def EndEdit(self, row, col, grid, oldVal):
        logger.debug('XLDateEditor EndEdit')
        val = self._dtpicker.GetValue()
        if self._handler:
            self._dtpicker.RemoveEventHandler(self._handler)
            self._handler = None
        if val != self._startValue:
            return val
        else:
            return None
    
    def ApplyEdit(self, row, col, grid):
        logger.debug('XLDateEditor ApplyEdit')
        val = self._dtpicker.GetValue()
        grid.GetTable().SetValue(row, col, val)
        self._startValue = wx.DefaultDateTime
        
    def Reset(self):
        logger.debug('XLDateEditor Reset')
        self._dtpicker.SetValue(self._startValue)
        
    def Clone(self):
        logger.debug('XLDateEditor Clone')
        return XLDateEditor()

class XLNumberEditor(wx.grid.GridCellEditor):
    def __init__(self):
        super(XLNumberEditor, self).__init__()
        logger.debug('XLNumberEditor init')
        self._handler = None

    def Create(self, parent, id, evtHandler):
        logger.debug('XLNumberEditor Create')
        self._nmbCtrl = wx.lib.masked.NumCtrl(parent, id) #, value=None, allowNone=True, groupDigits=True, groupChar='.', decimalChar = ',',)
        self.SetControl(self._nmbCtrl)
        if evtHandler:
            self._handler = evtHandler
            self._nmbCtrl.PushEventHandler(evtHandler)

    def Destroy(self):
        if self._handler:
            self._nmbCtrl.RemoveEventHandler(self._handler)
            self._handler = None
        wx.grid.GridCellEditor.Destroy(self)

    def SetSize(self, rect):
        logger.debug('XLNumberEditor SetSize')
        self._nmbCtrl.SetSize(rect.x, rect.y,
            rect.width+2, rect.height+2, wx.SIZE_AUTO)

    def BeginEdit(self, row, col, grid):
        logger.debug('XLNumberEditor BeginEdit')
        self._startValue = grid.GetTable().GetValueAsLong(row, col)
        self._nmbCtrl.SetValue(self._startValue)
        self._nmbCtrl.SetFocus()

    def EndEdit(self, row, col, grid, oldVal):
        logger.debug('XLNumberEditor EndEdit')
        val = self._nmbCtrl.GetValue()
        if self._handler:
            self._nmbCtrl.RemoveEventHandler(self._handler)
            self._handler = None
        if val != self._startValue:
            return val
        else:
            return None

    def ApplyEdit(self, row, col, grid):
        logger.debug('XLNumberEditor ApplyEdit')
        val = self._nmbCtrl.GetValue()
        grid.GetTable().SetValue(row, col, val)
        self._startValue = 0

    def Reset(self):
        logger.debug('XLNumberEditor Reset')
        self._nmbCtrl.SetValue(self._startValue)

    def Clone(self):
        logger.debug('XLNumberEditor Clone')
        return XLNumberEditor()



###########################################################################

class XLValidator(wx.Validator):
    def __init__(self):
        super(XLValidator, self).__init__()
        self.Bind(wx.EVT_CHAR_HOOK, self.OnChar)

    def Clone(self):
        return XLValidator()

    def Validate(self, win):
        return True

    def OnChar(self, event):
        key = event.GetKeyCode()
        
        if event.ControlDown() and key == 46:
            logger.info("Ctrl-.")
            self.OnInsertDateToday()
        elif key == wx.WXK_DELETE:
            logger.info("Delete")
            self.OnDelete()
        else:
            logger.info("skip()")
            event.Skip()
        return

    def OnInsertDateToday(self):
        grid = self.GetWindow().GetParent()
        row = grid.GetGridCursorRow()
        col = grid.GetGridCursorCol()
        grid.SetCellValueAs(row, col, wx.DateTime().Today())
    
    def OnDelete(self):
        grid = self.GetWindow().GetParent()

        # TODO: Dialog zur Abfrage, was gelöscht werden soll:
        #   Inhalt/Werte
        #   Formate
        #   Beides
        
        if grid.IsSelection():
            self.DeleteMany(grid)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self.DeleteOne(grid, row, col)

    def DeleteMany(self, grid):
        cols     = grid.GetSelectedCols()
        rows     = grid.GetSelectedRows()
        cells    = grid.GetSelectedCells()
        block_tl = grid.GetSelectionBlockTopLeft()
        block_br = grid.GetSelectionBlockBottomRight()
        col_cnt  = grid.GetNumberCols()
        row_cnt  = grid.GetNumberRows()
        
        # a column
        for row in range(row_cnt):
            for col in cols:
                self.DeleteOne(grid, row, col)
        
        # a row
        for row in rows:
            for col in range(col_cnt):
                self.DeleteOne(grid, row, col)
        
        # single cells
        for row, col in cells:
            self.DeleteOne(grid, row, col)
        
        # blocks of cells    
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end+1):
                for col in range(col_start, col_end+1):
                    self.DeleteOne(grid, row, col)
        
    def DeleteOne(self, grid, row, col):
        grid.SetCellValueAs(row, col, None)
        grid.GetParent().SetChanged(True)
        
# EOF