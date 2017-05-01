# -*- coding: utf-8 -*-

rev = "$Rev: 269 $"
dat = "$Date: 2016-11-14 20:04:43 +0100 (Mo, 14. Nov 2016) $"

import logging
logger = logging.getLogger('atl.excel')
logger.debug('import %s' % __file__)

import re
from collections import OrderedDict

import wx
import wx.grid

import gui

class XlMgNotFound(Exception):
    def __init__(self, mg, em):
        self.MG = mg
        self.EM = em
    def __str__(self):
        return u"Gruppe %04d wurde nicht in der Tabelle gefunden." % self.MG
    def __repr__(self):
        return u"Gruppe %04d wurde nicht in der Tabelle gefunden." % self.MG
        
class XlEmNotFound(Exception):
    def __init__(self, mg, em):
        self.MG = mg
        self.EM = em
    def __str__(self):
        return u"Melder %04d/%02d wurde nicht in der Tabelle gefunden." % (self.MG, self.EM)
    def __repr__(self):
        return u"Melder %04d/%02d wurde nicht in der Tabelle gefunden." % (self.MG, self.EM)


def OnAlignLeft(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.SetSelectionAlignment(wx.ALIGN_INVALID, None)
    
def OnAlignCenter(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.SetSelectionAlignment(wx.ALIGN_CENTER, None)
    
def OnAlignRight(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.SetSelectionAlignment(wx.ALIGN_RIGHT, None)

def OnAlignTop(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.SetSelectionAlignment(None, wx.ALIGN_INVALID)
    
def OnAlignVCenter(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.SetSelectionAlignment(None, wx.ALIGN_CENTER)
    
def OnAlignBottom(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.SetSelectionAlignment(None, wx.ALIGN_BOTTOM)
    
def OnBold(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.SetSelectionBold()
    
def OnItalic(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.SetSelectionItalic()
    
def OnUnderline(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.SetSelectionUnderline()
    
def OnStrikethrough(event):
    parent = event.GetEventObject().GetTopLevelParent()
    parent.gui_gridxl.SetSelectionStrikethrough()
    
def OnBackgroundColour(event):
    obj = event.GetEventObject()
    parent = obj.GetTopLevelParent()
    color = obj.GetColour()
    parent.gui_gridxl.SetSelectionBackgroundColour(color)
    
def OnTextColour(event):
    parent = event.GetEventObject().GetTopLevelParent()
    color = parent.gui_Font_Color.GetColour()
    parent.gui_gridxl.SetSelectionTextColour(color)

def OnFont(event):
    parent = event.GetEventObject().GetTopLevelParent()
    grid =  parent.gui_gridxl
    fontData = grid.GetCellFontData()
    dlg = wx.FontDialog(parent, fontData)
    if dlg.ShowModal() != wx.ID_OK: return
    fontData = dlg.GetFontData()
    font  = fontData.GetChosenFont()
    color = fontData.GetColour()
    grid.SetSelectionFont(font, color)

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
    ok = parent.gui_Font_Color.SetStringSelection(text_color)
    ok = parent.gui_BG_Color.SetStringSelection(bg_color)

def GetHeaders(sheet):
    ''' return a dict with {columnNr : title} '''
    headers = {}
    cols = sheet.GetNumberCols()
    for col in range(cols):
        val = unicode(sheet.GetCellValue(0, col))
        headers.update({ col : val })
    return headers

HEADER_REGEX = {
    "MG" : re.compile(r"(?i)(\AM)?(?(1)((elder)?)).?G(?(1)(ruppe)?|(ruppe)+)\Z"),
    "EM" : re.compile(r"(?i)\A(E)?(?(1)((inzel)?)).?M(?(1)(elder)?|(elder)+)\Z"),
    "Q1" : re.compile(r"(?i)\A(1)+?.*?(Q)+.*\Z"),
    "Q2" : re.compile(r"(?i)\A(2)+?.*?(Q)+.*\Z"),
    "Q3" : re.compile(r"(?i)\A(3)+?.*?(Q)+.*\Z"),
    "Q4" : re.compile(r"(?i)\A(4)+?.*?(Q)+.*\Z"),
    }

def FindAndSetDefaultSheet(gridxl):
    logger.debug('FindAndSetDefaultSheet')
    # Im Workbook nach einem Blatt mit den nötigen Spalten suchen.
    #
    old_default = gridxl.defaultSheet  # GetDefaultPage(gridxl)
    sheets = {}
    for sheetIdx in range(gridxl.GetPageCount()):
        label = gridxl.GetPageText(sheetIdx)
        if HasDefaultColumns(gridxl, sheetIdx):
            sheets.update({label: sheetIdx})

    if len(sheets) == 1:
        SetDefaultPage(gridxl, 0)
    elif len(sheets) > 1:
        dlg = gui.SingleChoiceDialog(gridxl, gui.ID_DLG_SINGLECHOICE, u'Mehrere passende Tabellen gefunden.\nBitte eine auswählen:',
                        'Wartungstabelle', choices=sheets.keys())
        if dlg.ShowModal() != wx.ID_OK:
            SetDefaultPage(gridxl, old_default)
        else:
            SetDefaultPage(gridxl, sheets[dlg.GetStringSelection()])
    else:
        SetDefaultPage(gridxl, old_default)

def SetDefaultPage(gridxl, sheetIdx=None):
    logger.debug('SetDefaultPage')
    if gridxl.defaultSheet is not None:
        UnmarkDefaultPage(gridxl)
    if sheetIdx is None:
        gridxl.defaultSheet = None
        colIdx = EmptyColumnIdx()
    else:
        gridxl.defaultSheet = sheetIdx
        sheet = gridxl.GetPage(sheetIdx)
        colIdx = GetColumnIndex(sheet)
        MarkDefaultPage(gridxl)
    gridxl.colIdx.update(colIdx)

def HasDefaultColumns(gridxl, sheetIdx=None):
    # Überprüfen ob das angegebene Blatt oder das aktuelle die nötigen Spalten
    # enthält.
    # returns: True/False
    logger.debug('HasDefaultColumns')
    if sheetIdx is None:
        sheet = gridxl.GetCurrentPage()
    else:
        sheet = gridxl.GetPage(sheetIdx)
    colIdx = GetColumnIndex(sheet)
    if IsColumnIndexOk(colIdx):
        return True
    return False
        
def GetColumnIndex(sheet):
    logger.debug('GetColumnIndex')
    headerRegex = HEADER_REGEX.copy()
    headers = GetHeaders(sheet)
    idx = EmptyColumnIdx()
    for nr,txt in headers.iteritems():
        for key in headerRegex:
            match = headerRegex[key].match(txt)
            if match:
                idx.update({key:[nr,txt]})
                headerRegex.pop(key)
                break
        if not headerRegex:
            break
    return idx
                
def IsColumnIndexOk(colidx):
    ''' Überprüft ob alle erforderlichen Spalten zugeordnet sind. '''
    logger.debug('IsColumnIndexOk')
    if -1 in [nr for nr,txt in colidx.values()]:
        return False
    return True

def EmptyColumnIdx():
    logger.debug('EmptyColumnIdx')
    return { # key: [Spalten-Nr, Spalten-Titel]
        "MG" : [-1,-1],
        "EM" : [-1,-1],
        "Q1" : [-1,-1],
        "Q2" : [-1,-1],
        "Q3" : [-1,-1],
        "Q4" : [-1,-1],
        }

def GetDefaultPage(gridxl):
    logger.debug('GetDefaultPage')
    if gridxl.defaultSheet is not None:
        return gridxl.GetPage(gridxl.defaultSheet)
    else:
        return None

def UnmarkDefaultPage(gridxl):
    logger.debug('UnmarkDefaultPage')
    if gridxl.defaultSheet is not None:
        gridxl.SetPageTextColour(gridxl.defaultSheet, wx.BLACK)

def MarkDefaultPage(gridxl):
    logger.debug('MarkDefaultPage')
    if gridxl.defaultSheet is not None:
        gridxl.SetPageTextColour(gridxl.defaultSheet, wx.TheColourDatabase.Find('forest green'))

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
    
def FindCell(gridxl, fnd_mg, fnd_em):
    ''' mg-em finden oder Fehler werfen wenn nicht gefunden '''
    m = e = False
    colidx = gridxl.colIdx
    sheet = GetDefaultPage(gridxl)
    for row in range(sheet.GetNumberRows()):
        m = e = False
        try:
            mg2 = sheet.GetCellValue(row, colidx["MG"][0])
            em2 = sheet.GetCellValue(row, colidx["EM"][0])
            if type(fnd_mg) == int: mg2 = int(float(mg2))
            if mg2 == fnd_mg: m = True
            
            if fnd_em:
                if type(fnd_em) == int: em2 = int(float(em2))
                if em2 == fnd_em: e = True
            else:
                # für MG ohne EM
                if em2 in (None, 1, u'1', u''): e = True
                
        except ValueError, err:
            pass    # Eine der Zellen enthielt keine Zahl
        if m and e:
            break
    if not e:       # Die Gruppe aber nicht der Einzelmelder wurde gefunden
        raise XlEmNotFound(fnd_mg, fnd_em)
    if not m:       # Auch die Gruppe existiert nicht in der Liste
        raise XlMgNotFound(fnd_mg, fnd_em)
    return row

def AddAndSetChecked(gridxl, mg, em, dat, entry, itemidx):
    row = FindBestRow(gridxl, mg, em)
    GetDefaultPage(gridxl).InsertRows(row,1)
    Update(gridxl, row, mg, em, dat, entry, itemidx)
    
def FindBestRow(gridxl, mg, em):
    ''' Zeilennummer finden wo mg-em ein-/angefügt werden muss '''
    row = 1
    sheet = GetDefaultPage(gridxl)
    rows = sheet.GetNumberRows()
    colidx = gridxl.colIdx
    while row < rows:
        col = colidx["MG"][0]
        m = sheet.GetCellValue(row, col)
        if m:
            if type(mg) == int:
                m = int(float(m))
            else:
                mg = mg.strip()
                m = m.strip()
            if m == mg:
                # MG gibts schon, jetzt EM vergleichen
                ok = (row < rows) and (m == mg)
                while ok:
                    e = sheet.GetCellValue(row, colidx["EM"][0])
                    if type(em) == int:
                        e = int(float(e))
                    else:
                        #em = em.strip()
                        e = e.strip()
                    if em == e or em < e or em == None:
                        break
                        
                    row += 1
                    if row < rows:
                        m = sheet.GetCellValue(row, col)
                        if type(mg) == int:
                            m = int(float(m))
                        else:
                            m = m.strip()
                    else:
                        break
                    ok = (row < rows) and (m == mg)
                break
            elif m > mg:
                # MG gibts noch nicht, also neue Zeile einfügen vor m
                break
        row += 1
    return row

def Update(gridxl, row, mg, em, dat, entry, itemidx):
    #logger.debug('Update(row=%s, mg=%s, em=%s, dat=%s, entry=%s, itemidx=%s' %
    #    (repr(row),repr(mg),repr(em),repr(dat),repr(entry),repr(itemidx)))
    itemcolidx = {}
    for key,(col, label) in itemidx.iteritems(): itemcolidx.update({col:key})
    sheet = GetDefaultPage(gridxl)
    for col in range(sheet.GetNumberCols()):
        if col in itemcolidx:
            val = sheet.GetCellValue(row, col)
            #logger.debug('val = '+repr(val))
            try:
                value = entry[itemcolidx[col]]
                #logger.debug('value = '+repr(value))
            except KeyError:
                value = val
                #logger.debug('value = val')
            if not val:
                sheet.SetCellValueAs(row, col, value)
                #logger.debug('SetCellValue (not val): '+repr(value))
            elif not val.strip():
                sheet.SetCellValueAs(row, col, value)
                #logger.debug('SetCellValue (not val.strip()): '+repr(value))
        else:
            value = u''
            #logger.debug("value = ''")
    CheckOrAddColumn(gridxl)
    colidx = gridxl.colIdx
    sheet.SetCellValueAs(row, colidx["MG"][0], mg)
    sheet.SetCellValueAs(row, colidx["EM"][0], em)
    if dat:
        WriteDate2QCell(gridxl, row, dat)
        
def WriteDate2QCell(gridxl, row, dat):
    #logger.debug('Update: dat vorhanden')
    year = dat.GetYear()
    colidx = gridxl.colIdx
    if dat.IsBetween(wx.DateTimeFromDMY(1,0,year),
        wx.DateTimeFromDMY(31,2,year)): column = colidx["Q1"][0]
    elif dat.IsBetween( wx.DateTimeFromDMY(1,3,year),
        wx.DateTimeFromDMY(30,5,year)): column = colidx["Q2"][0]
    elif dat.IsBetween( wx.DateTimeFromDMY(1,6,year),
        wx.DateTimeFromDMY(30,8,year)): column = colidx["Q3"][0]
    elif dat.IsBetween( wx.DateTimeFromDMY(1,9,year),
        wx.DateTimeFromDMY(31,11,year)): column = colidx["Q4"][0]
    else:
        raise ValueError
    #GetDefaultPage(gridxl).SetCellValueAs(row, column, dat.Format('%x'))
    GetDefaultPage(gridxl).SetCellValueAs(row, column, dat)
    logger.debug('WriteDate2QCell(row=%s, col=%s, date=%s)' %
        (repr(row), repr(column), repr(dat)))

def CheckOrAddColumn(gridxl):
    logger.debug('CheckOrAddColumn()')
    if IsColumnIndexOk(gridxl.colIdx):
        logger.debug('CheckOrAddColumn: ColumnIndex Ok')
        return
    logger.debug('CheckOrAddColumn: ColumnIndex not Ok')
    sheet = GetDefaultPage(gridxl)
    for key in gridxl.colIdx.keys():
        if gridxl.colIdx[key][0] == -1:
            newcolnr = sheet.GetNumberCols()
            sheet.AppendCols(1)
            sheet.SetColLabelValue(newcolnr, key) 
            gridxl.colIdx.update({ key:(newcolnr,key) })
            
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
    if not gridxl.IsLoaded() or gridxl.defaultSheet is None:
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
        new_attr.SetAlignment(*cell_attr.GetAlignment())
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
                new_attr.SetAlignment(*cell_attr.GetAlignment())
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
    
    if sheetIdx <> gridxl.defaultSheet:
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
        gridxl.colIdx.update(dlg.GetHeaderValues())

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
    sheetIdx = event.GetSelection()
    sheetxl = event.GetEventObject()
    gridxl = sheetxl.GetParent()
    gridxl.SetSelection(sheetIdx)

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
    if not gridxl.IsLoaded():
        return
    sheetIdx = gridxl.GetSelection()
    ColumnMappingDialog(gridxl, sheetIdx)

def OnDeleteSheet(gridxl, sheetIdx):
    #sheetxl = gridxl.GetPage(sheetIdx)
    #if sheetxl == gridxl.defaultSheet:
    if sheetIdx == gridxl.defaultSheet:
        gridxl.defaultSheet = None
        SetDefaultPage(gridxl, None)
    gridxl.DeletePage(sheetIdx)
