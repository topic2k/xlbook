# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from . import logger
import re
from collections import OrderedDict

import wx
import wx.grid

#import gui


def OnAlignLeft(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.set_selection_alignment(wx.ALIGN_INVALID, None)

def OnAlignCenter(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.set_selection_alignment(wx.ALIGN_CENTER, None)

def OnAlignRight(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.set_selection_alignment(wx.ALIGN_RIGHT, None)

def OnAlignTop(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.set_selection_alignment(None, wx.ALIGN_INVALID)

def OnAlignVCenter(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.set_selection_alignment(None, wx.ALIGN_CENTER)

def OnAlignBottom(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.set_selection_alignment(None, wx.ALIGN_BOTTOM)

def OnBold(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.set_selection_bold()

def OnItalic(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.set_selection_italic()

def OnUnderline(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.set_selection_underline()

def OnStrikethrough(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.set_selection_strikethrough()

def OnBackgroundColour(event):
    obj = event.GetEventObject()
    parent = obj.GetTopLevelParent()
    color = obj.GetColour()
    parent.gui_gridxl.set_selection_background_colour(color)

def OnTextColour(event):
    parent = event.GetEventObject().GetTopLevelParent()
    color = parent.gui_Font_Color.GetColour()
    parent.gui_gridxl.set_selection_text_colour(color)

def OnFont(event):
    parent = event.GetEventObject().GetTopLevelParent()
    grid =  parent.gui_gridxl
    fontData = grid.get_cell_font_data()
    dlg = wx.FontDialog(parent, fontData)
    if dlg.ShowModal() != wx.ID_OK: return
    fontData = dlg.GetFontData()
    font  = fontData.GetChosenFont()
    color = fontData.GetColour()
    grid.set_selection_font(font, color)

def OnSelectCell(event):
    parent = event.GetEventObject().GetTopLevelParent()
    event.Skip()
    wx.CallAfter(CellSelected, parent)

def CellSelected(parent):
    grid = parent.gui_gridxl
    row   = grid.GetGridCursorRow()
    col   = grid.GetGridCursorCol()
    #print row, col
    text_color = repr( grid.GetCellFontColour(row, col).Get() )
    bg_color   = repr( grid.GetCellBackgroundColour(row, col).Get() )
    ok = parent.gui_Font_Color.get_string_selection(text_color)
    ok = parent.gui_BG_Color.get_string_selection(bg_color)




def OnPageChanged(event):
    #gridxl = event.GetEventObject()
    #parent = gridxl.GetTopLevelParent()
    #sheet = gridxl.GetCurrentPage()
    #idx = gridxl.GetPageIndex(sheet)
    event.Skip()
    pass

def SetChecked(gridxl, mg=0, em=0, dat=None):
    if mg is None or em == 0: return
    row  = FindCell(gridxl, mg, em)
    WriteDate2QCell(gridxl, row, dat)


def AddAndSetChecked(gridxl, mg, em, dat, entry, itemidx):
    row = FindBestRow(gridxl, mg, em)
    GetDefaultPage(gridxl).InsertRows(row,1)
    Update(gridxl, row, mg, em, dat, entry, itemidx)




def WriteRow(gridxl, row, values):
    rows = gridxl.GetNumberRows()
    cols = gridxl.GetNumberCols()
    nval = len(values)
    if nval >= cols:
        gridxl.AppendCols(nval-cols)
    if row >= rows:
        gridxl.AppendRows(1)
        row = rows
    for col in range(nval):
        gridxl.SetCellValueAs(row, col, values[col])

def ColorizeRows(event, gridxl):
    ''' Meldergruppen farblich abwechselnd unterlegen
    '''
    if not gridxl.is_loaded() or gridxl.defaultSheet is None:
        return
    sheet = GetDefaultPage(gridxl)
    table = sheet.GetTable()
    parent = gridxl.GetTopLevelParent()
    colidx = gridxl.colIdx
    colour = parent.gui_MG_Color.GetColour()
    rows = sheet.GetNumberRows()
    cols = table.GetNumberCols()
    colorize = False
    try:
        prev_row = sheet.GetCellValue(1, colidx['MG'][0])
    except (ValueError, IndexError):
        return
    sheet.Freeze()
    for col in range(cols):
        cell_attr = table.GetAttr(1, col, wx.grid.GridCellAttr.Cell)
        new_attr = gui.xlgrid.XLGridAttr()
        new_attr.SetAlignment(*cell_attr.get_alignment())
        new_attr.SetEditor(cell_attr.GetEditor(sheet, 1, col))
        new_attr.SetFont(cell_attr.GetFont())
        new_attr.SetKind(cell_attr.GetKind())
        new_attr.SetOverflow(cell_attr.GetOverflow())
        new_attr.SetReadOnly(cell_attr.IsReadOnly())
        new_attr.SetRenderer(cell_attr.GetRenderer(sheet, 1, col))
        new_attr.SetTextColour(cell_attr.GetTextColour())
        table.SetAttr(new_attr, 1, col)
    for row in range(2, rows):
        try:
            this_row = sheet.GetCellValue(row, colidx['MG'][0])
        except ValueError:
            continue
        if this_row != prev_row:
            colorize = not colorize
        if colorize:
            sheet.SetRowBackgroundColour(row, colour)
        else:
            for col in range(cols):
                cell_attr = table.GetAttr(row, col, wx.grid.GridCellAttr.Cell)
                new_attr = gui.xlgrid.XLGridAttr()
                new_attr.SetAlignment(*cell_attr.get_alignment())
                new_attr.SetEditor(cell_attr.GetEditor(sheet, row, col))
                new_attr.SetFont(cell_attr.GetFont())
                new_attr.SetKind(cell_attr.GetKind())
                new_attr.SetOverflow(cell_attr.GetOverflow())
                new_attr.SetReadOnly(cell_attr.IsReadOnly())
                new_attr.SetRenderer(cell_attr.GetRenderer(sheet, row, col))
                new_attr.SetTextColour(cell_attr.GetTextColour())
                table.SetAttr(new_attr, row, col)
        prev_row = this_row
    sheet.Thaw()

def ColumnMappingDialog(gridxl, sheetIdx):
    labels = OrderedDict()
    labels.update({'MG' : u'Meldergruppe (MG)'})
    labels.update({'EM' : u'Melder (EM)'})
    labels.update({'Q1' : u'1. Quartal'})
    labels.update({'Q2' : u'2. Quartal'})
    labels.update({'Q3' : u'3. Quartal'})
    labels.update({'Q4' : u'4. Quartal'})

    if sheetIdx != gridxl.defaultSheet:
        colidx = EmptyColumnIdx()
    else:
        colidx = gridxl.colIdx
    headers = GetHeaders(gridxl.GetPage(sheetIdx))
    for col in headers:
        if not headers[col].strip():
            colLabel = gridxl.GetColLabelValue(col)
            headers[col] = '<Spalte '+colLabel+'>'
    aname = wx.GetApp().GetAppName()
    dlg = gui.LinkColumnsDialog(gridxl, aname,
        info=u'Zuordnung der Tabellenspalten\n%s <-> Excel' % aname,
        headers=headers, colidx=colidx, labels=labels, flags=gui.LCD_LINK_ALL)
    if dlg.ShowModal() ==  wx.ID_OK:
        SetDefaultPage(gridxl, sheetIdx)
        gridxl.colIdx.update(dlg.get_header_values())

def OnColumnInserted(event):
    pos = event.pos
    numCols = event.numCols
    gridxl = event.GetEventObject()
    if gridxl.GetCurrentPage() == GetDefaultPage(gridxl):
        for key in gridxl.colIdx:
            idx, value = gridxl.colIdx[key]
            if idx >= pos:
                idx += numCols
                gridxl.colIdx.update({ key : [idx, value] })

def OnColumnDeleted(event):
    pos = event.pos
    numCols = event.numCols
    gridxl = event.GetEventObject()
    if gridxl.GetCurrentPage() == GetDefaultPage(gridxl):
        for key in gridxl.colIdx:
            idx, value = gridxl.colIdx[key]
            if idx >= pos:
                idx -= numCols
                if idx < pos:
                    idx = -1  # neuer idx wäre kleiner als Spaltenr ab der gelöscht wurde,d.H. die Spalte wurde gelöscht
                    value = u'<nicht zugeordnet>'
                    UnmarkDefaultPage(gridxl)
                gridxl.colIdx.update({ key : [idx, value] })

def OnTabPopupMenu(event):
    sheetIdx = event.get_selection()
    sheetxl = event.GetEventObject()
    gridxl = sheetxl.GetParent()
    gridxl.get_selection(sheetIdx)

    menu = wx.Menu()

    mn = menu.Append(wx.ID_ANY, u'Spalten für Wartungstabelle zuordnen')
    menu.Bind(wx.EVT_MENU, lambda event: ColumnMappingDialog(gridxl, sheetIdx), mn)

    mn = menu.Append(wx.ID_ANY, u'Blatt als Wartungstabelle markieren')
    menu.Bind(wx.EVT_MENU, lambda event: SetDefaultPage(gridxl, sheetIdx), mn)

    menu.AppendSeparator()

    mn = menu.Append(wx.ID_ANY, u'Blatt löschen')
    menu.Bind(wx.EVT_MENU, lambda event: OnDeleteSheet(gridxl, sheetIdx), mn)

    gridxl.PopupMenu(menu)
    menu.Destroy()

def OnColumnMapping(gridxl):
    if not gridxl.is_loaded():
        return
    sheetIdx = gridxl.get_selection()
    ColumnMappingDialog(gridxl, sheetIdx)

def OnDeleteSheet(gridxl, sheetIdx):
    #sheetxl = gridxl.GetPage(sheetIdx)
    #if sheetxl == gridxl.default_sheet:
    if sheetIdx == gridxl.defaultSheet:
        gridxl.defaultSheet = None
        SetDefaultPage(gridxl, None)
    gridxl.DeletePage(sheetIdx)


