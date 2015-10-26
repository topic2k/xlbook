import logging
import wx
import wx.grid
import wx.lib.agw.aui
import xlwt
import xlrd
import xlrd.formatting
import xlrd.xldate
from .defs import XLGRID_ENABLE_POPUPMENU, EVT_XLGRID_CELL_CHANGED, EVT_XLGRID_SHEET_CHANGED, EVT_XLGRID_ROW_DELETED, \
    EVT_XLGRID_ROW_INSERTED, EVT_XLGRID_ROW_APPENDED, EVT_XLGRID_COL_DELETED, EVT_XLGRID_COL_INSERTED, \
    EVT_XLGRID_COL_APPENDED, BookClosed, BookOpened, XLGRID_CELL_DATE, XLGRID_CELL_TEXT, XLGRID_CELL_BOOLEAN, \
    XLGRID_CELL_NUMBER, XLRD2XLGRID_ALIGN_H, XLRD2XLGRID_ALIGN_V, XLGRID_BORDER_TOP, XLGRID_BORDER_RIGHT, \
    XLGRID_BORDER_BOTTOM, XLGRID_BORDER_LEFT, XLGRID_BORDER_DIAG_UP, XLGRID_BORDER_DIAG_DOWN, XF2WX_FONT_FAMILY, \
    DEFAULT_BACKGROUNDCOLOUR, WX2XF_FONT_FAMILY, XLGRID_ALIGN_LEFT, XLGRID_ALIGN_CENTER, XLGRID_ALIGN_INVALID, \
    XLGRID_ALIGN_RIGHT, XLGRID_ALIGN_TOP
from .sheet import Sheet
from .cell import XLGridCellAttr
from .utils import GetFactorFromWxFont, GetFactorFromXlFont, WxDateTimeFromXlDateTime, \
    GetDtFormatStrFromXlFormatStr, XfFontWeight2wx, GetXlFormatStrFromDtFormatStr
from .gridmisc import XLDateEditor, XLNumberEditor
from wx.tools.dbg import Logger
__author__ = 'topic'


logger = logging.getLogger('xlbook.book')
logger.debug('importing %s' % __file__)
#dbg = Logger()
#dbg(enable=1)
#dbg('logtext')

class Book(wx.lib.agw.aui.AuiNotebook):
    def __init__(self, parent, id=wx.ID_ANY, size=wx.DefaultSize,
                name='XLBook: Main Notebook', filename=None, xlstyle=XLGRID_ENABLE_POPUPMENU):
        super(Book, self).__init__(parent, id, name=name, size=size,
            agwStyle=wx.lib.agw.aui.AUI_NB_TOP|wx.lib.agw.aui.AUI_NB_SCROLL_BUTTONS|
            wx.lib.agw.aui.AUI_NB_WINDOWLIST_BUTTON|wx.lib.agw.aui.AUI_NB_TAB_MOVE|
            wx.lib.agw.aui.AUI_NB_SMART_TABS|wx.lib.agw.aui.AUI_NB_ORDER_BY_ACCESS)

        logger.info("XLBook init")
        self.parent = parent
        self.xlstyle = xlstyle
        #self.CreateBook()
        self.SetLoaded(False)
        self.SetChanged(False)
        self.Bind(EVT_XLGRID_CELL_CHANGED, self.OnChanged)
        self.Bind(EVT_XLGRID_SHEET_CHANGED, self.OnChanged)
        self.Bind(EVT_XLGRID_ROW_DELETED, self.OnChanged)
        self.Bind(EVT_XLGRID_ROW_INSERTED, self.OnChanged)
        self.Bind(EVT_XLGRID_ROW_APPENDED, self.OnChanged)
        self.Bind(EVT_XLGRID_COL_DELETED, self.OnChanged)
        self.Bind(EVT_XLGRID_COL_INSERTED, self.OnChanged)
        self.Bind(EVT_XLGRID_COL_APPENDED, self.OnChanged)

    def CloseBook(self):
        logger.info("XLBook CloseBook")
        for cnt in range(self.GetPageCount()):
            self.DeletePage(0)
        self.SetLoaded(False)

        evt = BookClosed()
        evt.SetEventObject(self)
        wx.PostEvent(self, evt)

    def IsLoaded(self):
        return self.is_loaded

    def SetLoaded(self, value):
        self.is_loaded = value

    def IsChanged(self):
        return self.is_changed

    def SetChanged(self, value):
        self.is_changed = value

    def OnChanged(self, event):
        logger.info("XLBook OnChanged")
        self.SetChanged(True)
        event.Skip()

    def GetColours(self):
        return [value for value in list(self.colour_map.values())]

    def GoToCell(self, *args, **kwargs):
        p = self.GetCurrentPage()
        if p: p.GoToCell(*args, **kwargs)

    def GetColLabelValue(self, col):
        return self.GetCurrentPage().GetColLabelValue(col)

    def GetGridCursorRow(self):
        return self.GetCurrentPage().GetGridCursorRow()

    def GetGridCursorCol(self):
        return self.GetCurrentPage().GetGridCursorCol()

    def GetCellFontColour(self, row, col):
        return self.GetCurrentPage().GetCellTextColour(row, col)

    def GetCellBackgroundColour(self, row, col):
        return self.GetCurrentPage().GetCellBackgroundColour(row, col)

    def GetNumberCols(self):
        return self.GetCurrentPage().GetNumberCols()

    def GetNumberRows(self):
        return self.GetCurrentPage().GetNumberRows()

    def SetDefaultCellAlignment(self, horiz, vert):
        return self.GetCurrentPage().SetDefaultCellAlignment(horiz, vert)

    def AppendCols(self, numCols=1, updateLabels=True):
        return self.GetCurrentPage().AppendCols(numCols, updateLabels)

    def AppendRows(self, numRows=1, updateLabels=True):
        return self.GetCurrentPage().AppendRows(numRows, updateLabels)

    def SetCellValue(self, row, col, value):
        return self.GetCurrentPage().SetCellValue(row, col, value)

    def SetCellValueAs(self, row, col, value):
        return self.GetCurrentPage().SetCellValueAs(row, col, value)

    def AutoSizeColumns(self, setAsMin=True):
        return self.GetCurrentPage().AutoSizeColumns(setAsMin)

    def AddSheet(self, label, nrows, ncols):
        logger.info("XLBook AddSheet")
        gridSheet = Sheet(self, self.xlstyle, nrows=nrows-1, ncols=ncols-1)
        #self.AddPage(page=gridSheet, caption=label, select=True)
        self.AppendSheet(page=gridSheet, caption=label, select=True)
        self.SetChanged(True)

    def AppendSheet(self, page, caption, select=False, bitmap=wx.NullBitmap,
                disabled_bitmap=wx.NullBitmap, control=None, tooltip=''):
        def CheckDuplicateLabel(label, newlabel='', cnt=1):
            logger.info("XLBook AppendPage CheckDuplicateLabel")
            if not newlabel: newlabel = label
            nr = 1
            for idx in range(self.GetPageCount()):
                pagelabel = self.GetPageText(idx)
                if newlabel == pagelabel: nr += 1
            if nr > 1:
                cnt += 1
                newlabel = label + ' (%d)' % cnt
                return CheckDuplicateLabel(label, newlabel, cnt)
            return newlabel

        logger.info("XLBook AppendPage")
        label = CheckDuplicateLabel(caption)
        self.AddPage(page, label, select, bitmap, disabled_bitmap, control, tooltip)
        #self.AppendPage(page, label, select, bitmap, disabled_bitmap, control, tooltip)

    def InsertSheet(self, idx, label, nrows, ncols):
        ''' Insert a new Sheet to the book with the given index.

            idx = index/position for the new sheet
            label = Label for the sheet
            nrwos = initial number of rows
            ncols = initial number of cols
        '''
        logger.info("XLBook InsertSheet")
        pass

    def ImportSheet(self, filename):
        logger.info("XLBook ImportSheet")
        if not filename:
            return
        rb = xlrd.open_workbook(filename, formatting_info=True)
        rbSheet = rb.sheet_by_index(0)
        gridSheet = self.ReadSheet(rbSheet)
        self.AppendSheet(gridSheet, rbSheet.name, True)
        self.SetChanged(True)

    def LoadBook(self, filename):
        logger.info("XLBook LoadBook")
        if not filename:
            return

        if self.ReadBook(filename):
            self._BookLoaded(filename)
            return

        dlg = wx.MessageDialog(self, caption='Fehler',
                               message='Tabelle konnte nicht geladen werden.',
                               style=wx.OK | wx.ICON_ERROR)
        dlg.ShowModal()

    def _BookLoaded(self, filename):
        logger.info("XLBook _BookLoaded")
        self.SetLoaded(True)

        evt = BookOpened(filename=filename)
        evt.SetEventObject(self)
        wx.PostEvent(self, evt)

    def CreateBook(self):
        logger.info("XLBook CreateBook")

        #  How to get rid of the following xlrd stuff?
        rb=xlrd.Book()
        rb.formatting_info = True
        rb.biff_version = 80
        xlrd.formatting.initialise_colour_map(rb)
        self.colour_map = rb.colour_map.copy()
        self.width_factor, self.height_factor = GetFactorFromWxFont(self.GetDefaultAttributes().font)

        # send an event because we changed something
        self._BookLoaded(None)

    def ReadBook(self, filename):
        logger.info("XLBook ReadBook")
        try:
            rb = xlrd.open_workbook(filename, formatting_info=True)
        except (xlrd.XLRDError, AssertionError):
            return False
        self.width_factor, self.height_factor = GetFactorFromXlFont(rb.font_list[0])
        self.colour_map = rb.colour_map.copy()
        #self.colour_palette = rb.palette_record

        active_sheet = 0
        for sheetIdx in range(rb.nsheets):
            rbSheet = rb.sheet_by_index(sheetIdx)
            gridSheet = self.ReadSheet(rbSheet)
            self.AppendSheet(gridSheet, rbSheet.name, True)
            if rbSheet.sheet_visible:
                logger.debug('active sheet %d' % sheetIdx)
                active_sheet = sheetIdx
        self.SetSelection(active_sheet)
        logger.info("XLBook ReadBook done")
        return True

    def ReadSheet(self, rbSheet):
        logger.info("XLBook ReadSheet")
        newSheet = Sheet(self, self.xlstyle)

        for row in range(rbSheet.nrows):
            for col in range(rbSheet.ncols):
                try:
                    colinfo = rbSheet.colinfo_map[col]
                except KeyError:
                    colinfo = None
                self.ReadCell(rbSheet, row, col, colinfo, newSheet)

        for row in range(rbSheet.nrows):
            try:
                rowinfo = rbSheet.rowinfo_map[row]
            except KeyError:
                height = rbSheet.default_row_height * self.height_factor
            else:
                if rowinfo.height:
                    height = rowinfo.height * self.height_factor
                else:
                    logger.warn('No height for row %d in rowinfo.' % row)
            newSheet.SetRowSize(row, height)

        for col in range(rbSheet.ncols):
            try:
                colinfo = rbSheet.colinfo_map[col]
            except KeyError:
                logger.info('No colinfo for column %d' % col)
            else:
                if colinfo.width:
                    width = colinfo.width * self.width_factor
                    newSheet.SetColSize(col, width)
                else:
                    logger.warn('No width for col %d' % col)

        logger.info("XLBook ReadSheet done")
        return newSheet

    def ReadCell(self, rbSheet, row, col, colinfo, newSheet):
        logger.info("XLBook ReadCell")
        newSheet.AddCell(row, col)
        xfIndex = rbSheet.cell_xf_index(row, col)
        xf = rbSheet.book.xf_list[xfIndex]
        try:
            rowinfo = rbSheet.rowinfo_map[row]
        except KeyError:
            rowinfo = None
        format_str, format_type = self.GetFormat(rbSheet, row, col, xf, rowinfo, colinfo, newSheet._table)
        hAlign, vAlign = self.GetAlignment(rbSheet, row, col, xf, rowinfo, colinfo)
        bgColour = self.GetBackground(rbSheet, row, col, xf, rowinfo, colinfo)
        font, txtColour = self.GetXLFont(rbSheet, row, col, xf, rowinfo, colinfo, bgColour)
        cellAttr = XLGridCellAttr()
        self.GetCellBorder(rbSheet, row, col, xf, rowinfo, colinfo, cellAttr)
        cellAttr.SetAlignment(hAlign, vAlign)
        cellAttr.SetBackgroundColour(bgColour)
        cellAttr.SetFont(font)
        cellAttr.SetTextColour(txtColour)

        #self.GetProtection(rbSheet, row, col, formatting, xf, rowinfo, colinfo, cellAttr)

        value = rbSheet.cell_value(row, col)
        cell_type = rbSheet.cell_type(row, col)
        if cell_type == XLGRID_CELL_DATE:
            try:
                value = WxDateTimeFromXlDateTime(value, rbSheet.book.datemode)
            except xlrd.xldate.XLDateAmbiguous:
                cell_type = XLGRID_CELL_TEXT
            else:
                dt_format_str = GetDtFormatStrFromXlFormatStr(value, format_str)
                newSheet._table.SetDtFormatStr(row, col, dt_format_str)
                cellAttr.SetEditor(XLDateEditor())
                #cellAttr.SetRenderer(wx.grid.GridCellDateTimeRenderer(dt_format_str))
        elif cell_type == XLGRID_CELL_BOOLEAN:
            value = bool(value)
            cellAttr.SetReadOnly(True)
            cellAttr.SetEditor(None) #XLBoolEditor())
            #cellAttr.SetRenderer(XLBoolRenderer(newSheet._table, row, col))
        elif cell_type == XLGRID_CELL_NUMBER:
            #cellAttr.SetRenderer(wx.grid.GridCellNumberRenderer())
            cellAttr.SetEditor(XLNumberEditor())
            #cellAttr.SetEditor(wx.grid.GridCellFloatEditor(format=wx.grid.GRID_FLOAT_FORMAT_COMPACT))
            #cellAttr.SetRenderer(wx.grid.GridCellFloatRenderer())

        newSheet._table.SetType(row, col, cell_type)
        newSheet._table.SetValue(row, col, value)
        newSheet._table.SetFormatStr(row, col, format_str)
        newSheet._table.SetFormatType(row, col, format_type)
        cellAttr.IncRef()
        newSheet._table.SetAttr(cellAttr, row, col)
        logger.info("XLBook ReadCell done")

    def GetXf(self, rbSheet, rowinfo, colinfo):
        logger.info("XLBook GetXf")
        def Inner(rbSheet, colinfo):
            logger.info("XLBook GetXf Inner")
            try:
                xf = rbSheet.book.xf_list[colinfo.xf_index]
            except (AttributeError, KeyError):
                xf = rbSheet.book.xf_list[15]
            return xf

        if rowinfo:
            if rowinfo.has_default_xf_index:
                xf = rbSheet.book.xf_list[rowinfo.xf_index]
            else:
                xf = Inner(rbSheet, colinfo)
        else:
            xf = Inner(rbSheet, colinfo)
        return xf

    def GetAlignment(self, rbSheet, row, col, xf, rowinfo, colinfo):
        logger.info("XLBook GetAlignment")
        if not xf._alignment_flag:
            xf = self.GetXf(rbSheet, rowinfo, colinfo)
        hAlign = XLRD2XLGRID_ALIGN_H[xf.alignment.hor_align]
        vAlign = XLRD2XLGRID_ALIGN_V[xf.alignment.vert_align]
        #logger.info(u'align_h = %s' % XLGRID2XLWT_ALIGN_H[hAlign])
        #logger.info(u'align_v = %s' % XLGRID2XLWT_ALIGN_V[vAlign])
        return hAlign, vAlign

    def GetBackground(self, rbSheet, row, col, xf, rowinfo, colinfo):
        logger.info("XLBook GetBackground")
        if not xf._background_flag:
            xf = self.GetXf(rbSheet, rowinfo, colinfo)
            #print('row:', row, 'col', col, 'xf bg-flag:', xf._background_flag)
            #return wx.Colour(wx.TRANSPARENT)
            return None
        bg = xf.background
        colour = self.GetColourFromBook(rbSheet.book, bg.pattern_colour_index)
        #formatting.bg_pattern = bg.fill_pattern
        #formatting.bg_colour = self.GetColourFromBook(rbSheet.book, bg.background_colour_index)
        return colour

    def GetCellBorder(self, rbSheet, row, col, xf, rowinfo, colinfo, cellAttr):
        if not xf._border_flag:
            xf = self.GetXf(rbSheet, rowinfo, colinfo)
        border = xf.border
        if border.top_line_style:
            cellAttr.SetBorder(XLGRID_BORDER_TOP, border.top_line_style,
                self.GetColourFromBook(rbSheet.book, border.top_colour_index))

        if border.right_line_style:
            cellAttr.SetBorder(XLGRID_BORDER_RIGHT, border.right_line_style,
                self.GetColourFromBook(rbSheet.book, border.right_colour_index))

        if border.bottom_line_style:
            cellAttr.SetBorder(XLGRID_BORDER_BOTTOM, border.bottom_line_style,
                self.GetColourFromBook(rbSheet.book, border.bottom_colour_index))

        if border.left_line_style:
            cellAttr.SetBorder(XLGRID_BORDER_LEFT, border.left_line_style,
                self.GetColourFromBook(rbSheet.book, border.left_colour_index))

        if border.diag_up:
            cellAttr.SetBorder(XLGRID_BORDER_DIAG_UP, border.diag_line_style,
                self.GetColourFromBook(rbSheet.book, border.diag_colour_index))

        if border.diag_down:
            cellAttr.SetBorder(XLGRID_BORDER_DIAG_DOWN, border.diag_line_style,
                self.GetColourFromBook(rbSheet.book, border.diag_colour_index))

    def GetXLFont(self, rbSheet, row, col, xf, rowinfo, colinfo, bgColour):
        if not xf._font_flag:
            xf = self.GetXf(rbSheet, rowinfo, colinfo)
        rbFont = rbSheet.book.font_list[xf.font_index]

        #formatting.character_set = rbFont.character_set
        #formatting.escapement = rbFont.escapement
        #formatting.outline = rbFont.outline
        #formatting.shadow = rbFont.shadow
        #formatting.underline_type = rbFont.underline_type
        colour = self.GetTextColourFromBook(rbSheet.book, rbFont.colour_index, bgColour)
        size = int(round(rbFont.height / 20.0)) # in twips (1 twip = 1/20 point)
        family = XF2WX_FONT_FAMILY[rbFont.family]
        style = wx.FONTSTYLE_ITALIC if rbFont.italic else wx.FONTSTYLE_NORMAL
        weight = XfFontWeight2wx(rbFont.weight)
        font = wx.Font(size, family, style, weight, rbFont.underlined, rbFont.name)
        font.SetStrikethrough(rbFont.struck_out)
        return font, colour

    def GetFormat(self, rbSheet, row, col, xf, rowinfo, colinfo, gridData):
        if not xf._format_flag:
            xf = self.GetXf(rbSheet, rowinfo, colinfo)
        format = rbSheet.book.format_map[xf.format_key]
        return format.format_str, format.type

    # def GetProtection(self, rbSheet, row, col, formatting, xf, rowinfo, colinfo):
        # if not xf._protection_flag:
            # xf = self.GetXf(rbSheet, rowinfo, colinfo)
        # protection = xf.protection

        # formatting.cell_locked = protection.cell_locked
        # formatting.formula_hidden = protection.formula_hidden

    def GetColourFromBook(self, book, cIndex):
        SystemColourMap = {
            0x7FFF  : wx.SystemSettings().GetColour(wx.SYS_COLOUR_WINDOWTEXT),
            0x18    : wx.SystemSettings().GetColour(wx.SYS_COLOUR_WINDOWTEXT),
            0x40    : wx.SystemSettings().GetColour(wx.SYS_COLOUR_WINDOW), # Cell Background
            0x19    : wx.SystemSettings().GetColour(wx.SYS_COLOUR_WINDOW),
            0x41    : wx.SystemSettings().GetColour(wx.SYS_COLOUR_WINDOW),
            0x43    : wx.SystemSettings().GetColour(wx.SYS_COLOUR_APPWORKSPACE),
            0x4D    : wx.SystemSettings().GetColour(wx.SYS_COLOUR_WINDOWTEXT),
            0x4E    : wx.SystemSettings().GetColour(wx.SYS_COLOUR_APPWORKSPACE),
            0x4F    : wx.BLACK,
            0x50    : wx.SystemSettings().GetColour(wx.SYS_COLOUR_INFOBK),
            0x51    : wx.SystemSettings().GetColour(wx.SYS_COLOUR_INFOTEXT)
            }
        #colour = wx.Colour(*book.colour_map[cIndex])
        if cIndex in SystemColourMap:
            colour = SystemColourMap[cIndex]
        else:
            colour = wx.Colour(*book.colour_map[cIndex])
        return colour

    def GetTextColourFromBook(self, book, cIndex, bgColour):
        colour = self.GetColourFromBook(book, cIndex)
        if cIndex != 0x7FFF: return colour
        # Wenn keine Textfarbe festgelegt wurde, dann
        # 'Helligkeit' des Hintergrundes bestimmen. Wenn zu dunkel,
        # eine helle Textfarbe verwenden.
        if not bgColour:
            bgColour = DEFAULT_BACKGROUNDCOLOUR

        l = (0.2126 * bgColour.red) + (0.7152 * bgColour.green) + (0.0722 * bgColour.blue)
        if l > 50:
            return wx.BLACK
        else:
            return wx.WHITE

    def SaveBook(self, file):
        if not file:
            return
        import datetime

        def XlColour(colour):
            c = colour.Get()
            nc = xlrd.formatting.nearest_colour_index(self.colour_map, c)
            return str(nc)

        wb = xlwt.Workbook(style_compression=2)
        for idx in range(self.GetPageCount()):
            gridsheet = self.GetPage(idx)
            gridData = gridsheet.GetTable()
            pagetext = self.GetPageText(idx)
            ws = wb.add_sheet(pagetext)
            for row in range(gridsheet.GetNumberRows()):
                grid_row_height = gridsheet.GetRowSize(row)
                xl_row_height = int(round(grid_row_height/self.height_factor))
                ws.row(row).height = xl_row_height
                ws.row(row).height_mismatch = True
                for col in range(gridsheet.GetNumberCols()):
                    style = ''
                    attr = gridData.GetAttr(row, col, wx.grid.GridCellAttr.Any)
                    width = gridsheet.GetColSize(col)
                    ws.col(col).width = int(round(width/self.width_factor))

                    if attr.HasBackgroundColour():
                        bg_color  = XlColour(attr.GetBackgroundColour())
                        style += 'pattern: pattern solid, fore_colour '+ bg_color +';'

                    if attr.HasTextColour() or attr.HasFont():
                        if attr.HasFont:
                            fnt    = attr.GetFont()
                            bold   = fnt.GetWeight() == wx.FONTWEIGHT_BOLD
                            italic = fnt.GetStyle() == wx.FONTSTYLE_ITALIC
                            undl   = fnt.GetUnderlined()
                            strike = fnt.GetStrikethrough()
                            height = fnt.GetPointSize() * 20
                            name   = fnt.GetFaceName()
                            family = WX2XF_FONT_FAMILY[fnt.GetFamily()]
                            xlfont  = 'font: bold ' + str(bold)
                            xlfont += ', italic ' + str(italic)
                            xlfont += ', underline  ' + str(undl)
                            xlfont += ', name ' + name
                            xlfont += ', family ' + family
                            xlfont += ', height ' + str(height)
                            xlfont += ', struck_out ' + str(strike)

                        if attr.HasTextColour() and not attr.HasFont():
                            xlfont += 'font: color ' + XlColour(attr.GetTextColour()) + ';'
                        elif attr.HasTextColour() and attr.HasFont():
                            xlfont += ', color ' + XlColour(attr.GetTextColour()) + ';'
                        elif not attr.HasTextColour() and attr.HasFont():
                            xlfont += ';'
                        style += xlfont

                    if attr.HasAlignment():
                        hal, val = attr.GetAlignment()
                        halign = 'general'
                        valign = 'bottom'
                        if   hal in [XLGRID_ALIGN_LEFT, XLGRID_ALIGN_INVALID]: halign = 'left'
                        elif hal == XLGRID_ALIGN_CENTER: halign = 'center'
                        elif hal == XLGRID_ALIGN_RIGHT : halign = 'right'
                        if   val in [XLGRID_ALIGN_TOP, XLGRID_ALIGN_INVALID]: valign = 'top'
                        elif val == XLGRID_ALIGN_CENTER: valign = 'center'
                        style += 'alignment: horiz ' + halign + ', vert ' + valign + ';'

                    borders = ''
                    if attr.HasBorder(XLGRID_BORDER_TOP):
                        line_style, color = attr.GetBorder(XLGRID_BORDER_TOP)
                        borders += 'top ' + str(line_style) + ', top_colour ' + XlColour(color)
                    if attr.HasBorder(XLGRID_BORDER_RIGHT):
                        if borders: borders += ', '
                        line_style, color = attr.GetBorder(XLGRID_BORDER_RIGHT)
                        borders += 'right ' + str(line_style) + ', right_colour ' + XlColour(color)
                    if attr.HasBorder(XLGRID_BORDER_BOTTOM):
                        if borders: borders += ', '
                        line_style, color = attr.GetBorder(XLGRID_BORDER_BOTTOM)
                        borders += 'bottom ' + str(line_style) + ', bottom_colour ' + XlColour(color)
                    if attr.HasBorder(XLGRID_BORDER_LEFT):
                        if borders: borders += ', '
                        line_style, color = attr.GetBorder(XLGRID_BORDER_LEFT)
                        borders += 'left ' + str(line_style) + ', left_colour ' + XlColour(color)
                    if attr.HasBorder(XLGRID_BORDER_DIAG_DOWN):
                        if borders: borders += ', '
                        borders += 'need_diag1 true'
                        line_style, color = attr.GetBorder(XLGRID_BORDER_DIAG_UP)
                        borders += ', diag ' + str(line_style) + ', diag_colour ' + XlColour(color)
                    if attr.HasBorder(XLGRID_BORDER_DIAG_UP):
                        if borders: borders += ', '
                        borders += 'need_diag2 true'
                        line_style, color = attr.GetBorder(XLGRID_BORDER_DIAG_UP)
                        borders += ', diag ' + str(line_style) + ', diag_colour ' + XlColour(color)
                    if borders:
                        style += ' borders: ' + borders

                    format_str = gridData.GetFormatStr(row, col)
                    value = gridData.GetValue(row, col)
                    cell_type = gridData.GetType(row, col)

                    if cell_type == XLGRID_CELL_DATE:
                        value = value.FormatISOCombined(' ')
                        value = datetime.datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
                        format_str = GetXlFormatStrFromDtFormatStr(format_str)
                        #format_str = 'DD/MM/YYYY'
                    elif cell_type == XLGRID_CELL_NUMBER:
                        value = float(value)
                    elif cell_type == XLGRID_CELL_BOOLEAN:
                        value = bool(value)

                    #print row, col,type(value),format_str
                    easystyle = xlwt.easyxf(style, num_format_str=format_str)
                    ws.write(row, col, value, easystyle)
        try:
            wb.save(file)
            self.last_wb = wb
        except:
            raise
        else:
            self.SetChanged(False)

    def SetRowAlignment(self, row, horiz, vert):
        return self.GetCurrentPage().SetRowAlignment(row, horiz, vert)

    def SetColAlignment(self, col, horiz, vert):
        return self.GetCurrentPage().SetColAlignment(col, horiz, vert)

    def SetCellAlignment(self, row, col, horiz, vert):
        return self.GetCurrentPage().SetCellAlignment(row, col, horiz, vert)

    def SetCellFont(self, row, col, font):
        return self.GetCurrentPage().SetCellFont(row, col, font)

    def SetCellTextColour (self, row, col, colour):
        return self.GetCurrentPage().SetCellTextColour(row, col, colour)

    def SetCellBackgroundColour(self, row, col, colour):
        return self.GetCurrentPage().SetCellBackgroundColour(row, col, colour)

    def SetSelectionAlignment(self, align_h, align_v):
        grid = self.GetCurrentPage()
        if grid.IsSelection():
            self._AlignCells(grid, align_h, align_v)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._AlignCell(grid, row, col, align_h, align_v)
        grid.Refresh()

    def _AlignCell(self, grid, row, col, align_h, align_v):
        halign, valign = grid.GetCellAlignment(row, col)
        if align_h: halign = align_h
        if align_v: valign = align_v
        grid.SetCellAlignment(row, col, halign, valign)
        self.SetChanged(True)

    def _AlignCells(self, grid, halign, valign):
        cols     = grid.GetSelectedCols()
        rows     = grid.GetSelectedRows()
        cells    = grid.GetSelectedCells()
        block_tl = grid.GetSelectionBlockTopLeft()
        block_br = grid.GetSelectionBlockBottomRight()
        col_cnt  = grid.GetNumberCols()
        row_cnt  = grid.GetNumberRows()

        # align a column
        for row in range(row_cnt):
            for col in cols:
                self._AlignCell(grid, row, col, halign, valign)

        # align a row
        for row in rows:
            for col in range(col_cnt):
                self._AlignCell(grid, row, col, halign, valign)

        # align single cells
        for row, col in cells:
            self._AlignCell(grid, row, col, halign, valign)

        # align blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end+1):
                for col in range(col_start, col_end+1):
                    self._AlignCell(grid, row, col, halign, valign)

    def SetSelectionBold(self):
        grid = self.GetCurrentPage()
        if grid.IsSelection():
            self._MakeCellsBold(grid)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._MakeCellBold(grid, row, col)
        grid.Refresh()

    def _MakeCellBold(self, grid, row, col):
        fnt = grid.GetCellFont(row, col)
        if fnt.GetWeight() != wx.FONTWEIGHT_BOLD:
            fnt.SetWeight(wx.FONTWEIGHT_BOLD)
        else:
            fnt.SetWeight(wx.FONTWEIGHT_NORMAL)
        grid.SetCellFont(row, col, fnt)
        self.SetChanged(True)

    def _MakeCellsBold(self, grid):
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
                self._MakeCellBold(grid, row, col)

        # a row
        for row in rows:
            for col in range(col_cnt):
                self._MakeCellBold(grid, row, col)

        # single cells
        for row, col in cells:
            self._MakeCellBold(grid, row, col)

        # blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end+1):
                for col in range(col_start, col_end+1):
                    self._MakeCellBold(grid, row, col)

    def SetSelectionItalic(self):
        grid = self.GetCurrentPage()
        if grid.IsSelection():
            self._MakeCellsItalic(grid)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._MakeCellItalic(grid, row, col)
        grid.Refresh()

    def _MakeCellItalic(self, grid, row, col):
        fnt = grid.GetCellFont(row, col)
        if fnt.GetStyle() != wx.FONTSTYLE_ITALIC:
            fnt.SetStyle(wx.FONTSTYLE_ITALIC)
        else:
            fnt.SetStyle(wx.FONTSTYLE_NORMAL)
        grid.SetCellFont(row, col, fnt)
        self.SetChanged(True)

    def _MakeCellsItalic(self, grid):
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
                self._MakeCellItalic(grid, row, col)

        # a row
        for row in rows:
            for col in range(col_cnt):
                self._MakeCellItalic(grid, row, col)

        # single cells
        for row, col in cells:
            self._MakeCellItalic(grid, row, col)

        # blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end+1):
                for col in range(col_start, col_end+1):
                    self._MakeCellItalic(grid, row, col)

    def SetSelectionUnderline(self):
        grid = self.GetCurrentPage()
        if grid.IsSelection():
            self._MakeCellsUnderlined(grid)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._MakeCellUnderlined(grid, row, col)
        grid.Refresh()

    def _MakeCellUnderlined(self, grid, row, col):
        fnt = grid.GetCellFont(row, col)
        fnt.SetUnderlined(not fnt.GetUnderlined())
        grid.SetCellFont(row, col, fnt)
        self.SetChanged(True)

    def _MakeCellsUnderlined(self, grid):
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
                self._MakeCellUnderlined(grid, row, col)

        # a row
        for row in rows:
            for col in range(col_cnt):
                self._MakeCellUnderlined(grid, row, col)

        # single cells
        for row, col in cells:
            self._MakeCellUnderlined(grid, row, col)

        # blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end+1):
                for col in range(col_start, col_end+1):
                    self._MakeCellUnderlined(grid, row, col)

    def SetSelectionStrikethrough(self):
        grid = self.GetCurrentPage()
        if grid.IsSelection():
            self._MakeCellsStrikethrough(grid)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._MakeCellStrikethrough(grid, row, col)
        grid.Refresh()

    def _MakeCellStrikethrough(self, grid, row, col):
        fnt = grid.GetCellFont(row, col)
        fnt.SetStrikethrough(not fnt.GetStrikethrough())
        grid.SetCellFont(row, col, fnt)
        self.SetChanged(True)

    def _MakeCellsStrikethrough(self, grid):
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
                self._MakeCellStrikethrough(grid, row, col)

        # a row
        for row in rows:
            for col in range(col_cnt):
                self._MakeCellStrikethrough(grid, row, col)

        # single cells
        for row, col in cells:
            self._MakeCellStrikethrough(grid, row, col)

        # blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end+1):
                for col in range(col_start, col_end+1):
                    self._MakeCellStrikethrough(grid, row, col)

    def SetSelectionFont(self, font, color=wx.BLACK):
        grid = self.GetCurrentPage()
        if grid.IsSelection():
            self._SetFontCells(grid, font, color)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._SetFontCell(grid, row, col, font, color)
        grid.Refresh()

    def _SetFontCell(self, grid, row, col, font, color):
        grid.SetCellFont(row, col, font)
        grid.SetCellTextColour(row, col, color)
        self.SetChanged(True)

    def _SetFontCells(self, grid, font, color):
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
                self._SetFontCell(grid, row, col, font, color)

        # a row
        for row in rows:
            for col in range(col_cnt):
                self._SetFontCell(grid, row, col, font, color)

        # single cells
        for row, col in cells:
            self._SetFontCell(grid, row, col, font, color)

        # block(s) of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end+1):
                for col in range(col_start, col_end+1):
                    self._SetFontCell(grid, row, col, font, color)

    def SetSelectionBackgroundColour(self, color):
        grid = self.GetCurrentPage()
        self._SetSelectionColour(grid, grid.SetCellBackgroundColour, color)

    def SetSelectionTextColour(self, color):
        grid = self.GetCurrentPage()
        self._SetSelectionColour(grid, grid.SetCellTextColour, color)

    def _SetSelectionColour(self, grid, func, color):
        if grid.IsSelection():
            self._ColorCells(grid, func, color)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._ColorCell(grid, func, row, col, color)
        grid.Refresh()

    def _ColorCell(self, grid, func, row, col, color):
        func(row, col, color)
        self.SetChanged(True)
        grid.Refresh()

    def _ColorCells(self, grid, func, color):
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
                self._ColorCell(grid, func, row, col, color)

        # a row
        for row in rows:
            for col in range(col_cnt):
                self._ColorCell(grid, func, row, col, color)

        # single cells
        for row, col in cells:
            self._ColorCell(grid, func, row, col, color)

        # blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end+1):
                for col in range(col_start, col_end+1):
                    self._ColorCell(grid, func, row, col, color)

    def GetCellFontData(self):
        # TODO: wenn Markierungen, dann nur gleiche Eigenschaften setzen
        grid  = self.GetCurrentPage()
        row   = grid.GetGridCursorRow()
        col   = grid.GetGridCursorCol()
        font  = grid.GetCellFont(row, col)
        color = grid.GetCellTextColour(row, col)
        fontData = wx.FontData()
        fontData.SetInitialFont(font)
        fontData.SetColour(color)
        fontData.SetAllowSymbols(False)
        return fontData

    def GetCellValueAsString(self, row, col):
        return self.GetCurrentPage().GetCellValueAsString(row, col)

    def ClearSelection(self):
        self.GetCurrentPage().ClearSelection()

    def SelectBlock(self, topRow, leftCol, bottomRow, rightCol, addToSelected=False):
        self.GetCurrentPage().SelectBlock(topRow, leftCol, bottomRow, rightCol, addToSelected=False)

