# -*- coding: utf-8 -*-

# Copyright (C) 2023 Torsten Pieper <t.pieper@alarm-tec.de>

import datetime
import logging

import openpyxl
import wx
import wx.grid
import wx.lib.agw.aui
import xlrd.formatting
import xlrd.xldate
import xlwt

from .cell import Cell
from .cell import XLGridCellAttr
from .defs import *
from .gridmisc import XLDateEditor
from .gridmisc import XLNumberEditor
from .sheet import Sheet
from .utils import DropTarget
from .utils import get_dt_format_str_from_xl_format_str
from .utils import get_factor_from_wx_font
from .utils import get_factor_from_xl_font
from .utils import get_nearest_xl_colour
from .utils import get_xl_format_str_from_dt_format_str
from .utils import wx_datetime_from_xl_datetime
from .utils import wx_font_from_pyxl_font
from .utils import xf_fontweight_to_wx_fontweight
from .utils import ch_px, get_screen_dpi

logger = logging.getLogger('xlbook.book')


class Book(wx.lib.agw.aui.AuiNotebook):

    def __init__(self, parent, wxid=wx.ID_ANY, size=wx.DefaultSize,
                 name='XLBook: Main Notebook', filename=None, xlstyle=XLBOOK_ENABLE_POPUPMENU):
        super().__init__(
            parent=parent,
            id=wxid,
            name=name,
            size=size,
            agwStyle=(
                    wx.lib.agw.aui.AUI_NB_TOP
                    | wx.lib.agw.aui.AUI_NB_SCROLL_BUTTONS
                    | wx.lib.agw.aui.AUI_NB_WINDOWLIST_BUTTON
                    | wx.lib.agw.aui.AUI_NB_TAB_MOVE
                    | wx.lib.agw.aui.AUI_NB_SMART_TABS
                    | wx.lib.agw.aui.AUI_NB_ORDER_BY_ACCESS
            )
        )
        self.SetDropTarget(DropTarget(target=self))

        self.parent = parent
        self.xlstyle = xlstyle
        self._is_loaded = False
        self._is_changed = False
        self.colour_map = None
        self.width_factor = None
        self.height_factor = None

        self._bind_change()

        if filename:
            self.load(filename)

    def __getattr__(self, item) -> None:
        return getattr(self.GetCurrentPage(), item)

    def _bind_change(self):
        self.Bind(EVT_XLBOOK_CELL_CHANGED, self.on_changed)
        self.Bind(EVT_XLBOOK_SHEET_CHANGED, self.on_changed)
        self.Bind(EVT_XLBOOK_ROW_DELETED, self.on_changed)
        self.Bind(EVT_XLBOOK_ROW_INSERTED, self.on_changed)
        self.Bind(EVT_XLBOOK_ROW_APPENDED, self.on_changed)
        self.Bind(EVT_XLBOOK_COL_DELETED, self.on_changed)
        self.Bind(EVT_XLBOOK_COL_INSERTED, self.on_changed)
        self.Bind(EVT_XLBOOK_COL_APPENDED, self.on_changed)

    def _unbind_change(self):
        self.Unbind(EVT_XLBOOK_CELL_CHANGED)
        self.Unbind(EVT_XLBOOK_SHEET_CHANGED)
        self.Unbind(EVT_XLBOOK_ROW_DELETED)
        self.Unbind(EVT_XLBOOK_ROW_INSERTED)
        self.Unbind(EVT_XLBOOK_ROW_APPENDED)
        self.Unbind(EVT_XLBOOK_COL_DELETED)
        self.Unbind(EVT_XLBOOK_COL_INSERTED)
        self.Unbind(EVT_XLBOOK_COL_APPENDED)

    def on_drop_files(self, filenames):
        for fname in filenames:
            self.load(fname)

    def close(self):
        # self._unbind_change()
        for cnt in range(self.GetPageCount()):
            sheet = self.GetPage(0)
            sheet.delete()
            self.DeletePage(0)
        self.set_loaded(False)
        self.set_changed(False)

        evt = BookClosed(id=0)
        evt.SetEventObject(self)
        wx.PostEvent(self, evt)

    def is_loaded(self):
        return self._is_loaded

    def set_loaded(self, value=True):
        self._is_loaded = value

    def is_changed(self):
        return self._is_changed

    def set_changed(self, value):
        self._is_changed = value

    def on_changed(self, event):
        event.Skip()
        self.set_changed(True)

    def get_colours(self):
        colours = list()
        for value in list(self.colour_map.values()):
            if value:
                colours.append(value)
        return colours

    def add_sheet(self, label, nrows, ncols):
        # TODO: create if not loaded
        grid_sheet = Sheet(self, self.xlstyle, nrows=nrows - 1, ncols=ncols - 1)
        self.append_sheet(page=grid_sheet, caption=label, select=True)
        self.set_changed(True)
        wx.YieldIfNeeded()
        return grid_sheet

    def append_sheet(self, page, caption, select=False, bitmap=wx.NullBitmap,
                     disabled_bitmap=wx.NullBitmap, control=None, tooltip=''):
        # TODO: create if not loaded

        def check_duplicate_label(label_to_check, newlabel='', cnt=1):
            if not newlabel:
                newlabel = label_to_check
            nr = 1
            for idx in range(self.GetPageCount()):
                pagelabel = self.GetPageText(idx)
                if newlabel == pagelabel:
                    nr += 1
            if nr > 1:
                cnt += 1
                newlabel = label_to_check + ' (%d)' % cnt
                return check_duplicate_label(label_to_check, newlabel, cnt)
            return newlabel

        label = check_duplicate_label(caption)
        self.AddPage(page, label, select, bitmap, disabled_bitmap, control, tooltip)

    # noinspection PyUnusedLocal
    @staticmethod
    def insert_sheet(idx, label, nrows, ncols):
        """
        Insert a new Sheet to the book with the given index.

        idx = index/position for the new sheet
        label = Label for the sheet
        nrwos = initial number of rows
        ncols = initial number of cols
        """
        raise NotImplemented

    def import_sheet(self, filename: str, idx: int = 0) -> None:
        """ Import sheet `idx` from a file
        @param filename: path of excel file
        @type filename: str
        @param idx: index number of sheet to import
        @type idx: int
        @return: None
        """
        if not filename:
            return
        if filename.endswith('.xlsx'):
            pass  # TODO: implement
        else:
            rb = xlrd.open_workbook(filename, formatting_info=True)
            rb_sheet = rb.sheet_by_index(idx)
            grid_sheet = self._read_xls_sheet(rb_sheet)
            self.append_sheet(grid_sheet, rb_sheet.name, True)
        self.set_changed(True)

    def load(self, filename):
        if not filename:
            return

        if self.read_book(filename):
            self._book_loaded(filename)
            # wx.CallAfter(self._bind_change)
            return

        dlg = wx.MessageDialog(
            self,
            caption='Fehler',
            message='Tabelle konnte nicht geladen werden.',
            style=wx.OK | wx.ICON_ERROR
        )
        dlg.ShowModal()

    def _book_loaded(self, filename):
        self.set_loaded(True)

        evt = BookLoaded(filename=filename, id=0)
        evt.SetEventObject(self)
        wx.PostEvent(self, evt)

    def create(self):
        #  How to get rid of the following xlrd stuff?
        rb = xlrd.Book()
        rb.formatting_info = True
        rb.biff_version = 80
        xlrd.formatting.initialise_colour_map(rb)
        self.colour_map = rb.colour_map.copy()
        self.width_factor, self.height_factor = get_factor_from_wx_font(
            self.GetFont()
            # self.GetDefaultAttributes().font
        )
        self.set_loaded(True)
        self.set_changed(True)
        # send an event because we changed something ?
        evt = BookCreated(id=0)
        evt.SetEventObject(self)
        wx.PostEvent(self, evt)

    def read_book(self, filename):
        if filename.endswith('.xlsx'):
            return self._read_xlsx(filename)
        else:
            return self._read_xls(filename)

    def _read_xlsx(self, filename):
        wb = openpyxl.load_workbook(filename, read_only=False)

        # TODO: how to calculate the correct factor
        fnt = wx_font_from_pyxl_font(wb._fonts[0])
        self.height_factor = wx.GetDisplayPPI().height / 72

        self.colour_map = dict()
        for idx, item in enumerate(wb._colors):
            if len(item) == 8:
                self.colour_map.update({
                    idx: (int(item[2:4], 16), int(item[4:6], 16), int(item[6:8], 16))
                })
            elif item == 'System Foreground':
                c: wx.Colour = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT)
                self.colour_map.update({
                    idx: (c.red, c.green, c.blue)
                })
            elif item == 'system Background':
                c: wx.Colour = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOW)
                self.colour_map.update({
                    idx: (c.red, c.green, c.blue)
                })

        for sheet in wb:
            grid_sheet = self._read_xlsx_sheet(sheet)
            self.append_sheet(grid_sheet, sheet.title, select=True)
        self.SetSelection(wb.index(wb.active))
        return True

    def _read_xlsx_sheet(self, wb_sheet):
        new_sheet = Sheet(parent=self, xlgrid_style=self.xlstyle)
        table = new_sheet.GetTable()

        align_h = {
            None: wx.ALIGN_INVALID,
            'left': wx.ALIGN_LEFT,
            'center': wx.ALIGN_CENTRE,
            'right': wx.ALIGN_RIGHT,
            'general': wx.ALIGN_INVALID
        }
        align_v = {
            None: wx.ALIGN_INVALID,
            'top': wx.ALIGN_TOP,
            'center': wx.ALIGN_CENTER,
            'bottom': wx.ALIGN_BOTTOM
        }
        line_types = {
            'dashDot': XLBOOK_LINE_STYLE_THIN_DASH_DOTTED,
            'dashDotDot': XLBOOK_LINE_STYLE_THIN_DASH_DOT_DOTTED,
            'dashed': XLBOOK_LINE_STYLE_DASHED,
            'dotted': XLBOOK_LINE_STYLE_DOTTED,
            'double': XLBOOK_LINE_STYLE_DOUBLE,
            'hair': XLBOOK_LINE_STYLE_HAIR,
            'medium': XLBOOK_LINE_STYLE_MEDIUM,
            'mediumDashDot': XLBOOK_LINE_STYLE_MEDIUM_DASH_DOTTED,
            'mediumDashDotDot': XLBOOK_LINE_STYLE_MEDIUM_DASH_DOT_DOTTED,
            'mediumDashed': XLBOOK_LINE_STYLE_MEDIUM_DASHED,
            'slantDashDot': XLBOOK_LINE_STYLE_SLANTED_MEDIUM_DASH_DOTTED,
            'thick': XLBOOK_LINE_STYLE_THICK,
            'thin': XLBOOK_LINE_STYLE_THIN,
        }

        def pyxl_color2wx_colour(color):
            if color.type == 'indexed':
                return wx.Colour(*self.colour_map[color.index - 1])
            elif color.type == 'theme':
                from .utils import theme_and_tint_to_rgb
                x = theme_and_tint_to_rgb(wb_sheet.parent, color.theme, color.tint)
                r = int(x[0:2], 16)
                g = int(x[2:4], 16)
                b = int(x[4:6], 16)
                return wx.Colour(r, g, b)
            elif color.type == 'rgb':
                r = int(color.rgb[2:4], 16)
                g = int(color.rgb[4:6], 16)
                b = int(color.rgb[6:8], 16)
                return wx.Colour(r, g, b)
            else:
                raise NotImplemented(f"Colour type '{color.type}' is unknown")

        for row_idx, wb_row in enumerate(wb_sheet.rows):
            for col_idx, cell in enumerate(wb_row):
                if (
                        cell.value
                        or cell.font
                        or cell.fill
                        or cell.alignment
                        or (
                        cell.border and (
                        cell.border.bottom.style
                        or cell.border.top.style
                        or cell.border.left.style
                        or cell.border.right.style
                        or cell.border.diagonal.style
                )
                )
                ):
                    new_sheet.AddCell(row_idx, col_idx)
                    new_cell: Cell = new_sheet.GetCell(row_idx, col_idx)
                    attr = new_cell.attr
                if cell.border:
                    if cell.border.bottom.style:
                        try:
                            colour = pyxl_color2wx_colour(cell.border.bottom.color)
                        except AttributeError:
                            colour = None
                        attr.SetBorder(
                            XLBOOK_BORDER_BOTTOM,
                            line_types[cell.border.bottom.style],
                            colour
                        )
                    if cell.border.top.style:
                        try:
                            colour = pyxl_color2wx_colour(cell.border.top.color)
                        except AttributeError:
                            colour = None
                        attr.SetBorder(
                            XLBOOK_BORDER_TOP,
                            line_types[cell.border.top.style],
                            colour
                        )
                    if cell.border.left.style:
                        try:
                            colour = pyxl_color2wx_colour(cell.border.left.color)
                        except AttributeError:
                            colour = None
                        attr.SetBorder(
                            XLBOOK_BORDER_LEFT,
                            line_types[cell.border.left.style],
                            colour
                        )
                    if cell.border.right.style:
                        try:
                            colour = pyxl_color2wx_colour(cell.border.right.color)
                        except AttributeError:
                            colour = None
                        attr.SetBorder(
                            XLBOOK_BORDER_RIGHT,
                            line_types[cell.border.right.style],
                            colour
                        )
                    if cell.border.diagonal.style:
                        try:
                            colour = pyxl_color2wx_colour(cell.border.diagonal.color)
                        except AttributeError:
                            colour = None
                        if cell.border.diagonalDown:
                            attr.SetBorder(
                                XLBOOK_BORDER_DIAG_DOWN,
                                line_types[cell.border.diagonal.style],
                                colour
                            )
                        if cell.border.diagonalUp:
                            attr.SetBorder(
                                XLBOOK_BORDER_DIAG_UP,
                                line_types[cell.border.diagonal.style],
                                colour
                            )
                if cell.alignment:
                    new_sheet.SetCellAlignment(
                        row_idx, col_idx,
                        horiz=align_h[cell.alignment.horizontal],
                        vert=align_v[cell.alignment.vertical]
                    )
                if cell.fill:
                    if cell.fill.fill_type == 'solid':
                        # TODO: other fill types (needs to be implemented in CellRenderer?)
                        new_sheet.SetCellBackgroundColour(row_idx, col_idx, pyxl_color2wx_colour(cell.fill.fgColor))
                if cell.font:
                    new_sheet.SetCellFont(row_idx, col_idx, wx_font_from_pyxl_font(cell.font))
                    if cell.font.color:
                        new_sheet.SetCellTextColour(row_idx, col_idx, pyxl_color2wx_colour(cell.font.color))
                if cell.value:
                    new_sheet.SetCellFormatStr(row_idx, col_idx, cell.number_format)
                    if cell.is_date:
                        new_sheet.SetCellValueAs(row_idx, col_idx, wx.pydate2wxdate(cell.value))
                    else:
                        new_sheet.SetCellValueAs(row_idx, col_idx, cell.value)

        from openpyxl.utils.cell import column_index_from_string

        for row in wb_sheet.row_dimensions:
            row_height = int(wb_sheet.row_dimensions[row].height * self.height_factor)
            new_sheet.SetRowSize(row - 1, row_height)

        for col in wb_sheet.column_dimensions:
            col_idx = column_index_from_string(col) - 1
            if col_idx < new_sheet.GetNumberCols():
                col_width = ch_px(wb_sheet.column_dimensions[col].width)
                new_sheet.SetColSize(col_idx, int(col_width))
        return new_sheet

    def _read_xls(self, filename):
        try:
            rb = xlrd.open_workbook(filename, formatting_info=True)
        except (xlrd.XLRDError, AssertionError):
            return False
        self.width_factor, self.height_factor = get_factor_from_xl_font(rb.font_list[0])
        self.colour_map = rb.colour_map.copy()
        # TODO: colour_palette ??
        # self.colour_palette = rb.palette_record

        active_sheet = 0
        for sheetIdx in range(rb.nsheets):
            rb_sheet = rb.sheet_by_index(sheetIdx)
            grid_sheet = self._read_xls_sheet(rb_sheet)
            self.append_sheet(grid_sheet, rb_sheet.name, True)
            if rb_sheet.sheet_visible:
                active_sheet = sheetIdx
        self.SetSelection(active_sheet)
        return True

    def _read_xls_sheet(self, rb_sheet):
        new_sheet = Sheet(parent=self, xlgrid_style=self.xlstyle)

        for row in range(rb_sheet.nrows):
            for col in range(rb_sheet.ncols):
                try:
                    colinfo = rb_sheet.colinfo_map[col]
                except KeyError:
                    colinfo = None
                self._read_xls_cell(rb_sheet, row, col, colinfo, new_sheet)

        for row in range(rb_sheet.nrows):
            height = 20
            try:
                rowinfo = rb_sheet.rowinfo_map[row]
            except KeyError:
                height = round(rb_sheet.default_row_height * self.height_factor)
            else:
                if rowinfo.height:
                    height = round(rowinfo.height * self.height_factor)
                else:
                    logger.warning('No height for row %d in rowinfo.' % row)
            new_sheet.SetRowSize(row, height)

        for col in range(rb_sheet.ncols):
            try:
                colinfo = rb_sheet.colinfo_map[col]
            except KeyError:
                logger.info('No colinfo for column %d' % col)
            else:
                if colinfo.width:
                    width = round(colinfo.width * self.width_factor)
                    new_sheet.SetColSize(col, width)
                else:
                    logger.warning('No width for col %d' % col)

        return new_sheet

    def _read_xls_cell(self, rb_sheet, row, col, colinfo, new_sheet):
        new_sheet.AddCell(row, col)
        xf_index = rb_sheet.cell_xf_index(row, col)
        xf = rb_sheet.book.xf_list[xf_index]
        try:
            rowinfo = rb_sheet.rowinfo_map[row]
        except KeyError:
            rowinfo = None
        format_str, format_type = self.get_format(rb_sheet, row, col, xf, rowinfo, colinfo, new_sheet.GetTable())
        h_align, v_align = self.get_alignment(rb_sheet, row, col, xf, rowinfo, colinfo)
        bg_colour = self.get_background(rb_sheet, row, col, xf, rowinfo, colinfo)
        font, txt_colour = self.get_xl_font(rb_sheet, row, col, xf, rowinfo, colinfo, bg_colour)
        cell_attr = XLGridCellAttr()
        self.get_cell_border(rb_sheet, row, col, xf, rowinfo, colinfo, cell_attr)
        cell_attr.SetAlignment(h_align, v_align)
        cell_attr.SetBackgroundColour(bg_colour)
        cell_attr.SetFont(font)
        cell_attr.SetTextColour(txt_colour)

        # self.GetProtection(rbSheet, row, col, formatting, xf, rowinfo, colinfo, cellAttr)

        value = rb_sheet.cell_value(row, col)
        cell_type = rb_sheet.cell_type(row, col)
        if cell_type == XLBOOK_CELL_DATE:
            try:
                value = wx_datetime_from_xl_datetime(value, rb_sheet.book.datemode)
            except xlrd.xldate.XLDateAmbiguous:
                cell_type = XLBOOK_CELL_TEXT
            else:
                dt_format_str = get_dt_format_str_from_xl_format_str(value, format_str)
                new_sheet.GetTable().SetDtFormatStr(row, col, dt_format_str)
                cell_attr.SetEditor(XLDateEditor())
                # cellAttr.SetRenderer(wx.grid.GridCellDateTimeRenderer(dt_format_str))
        elif cell_type == XLBOOK_CELL_BOOLEAN:
            value = bool(value)
            cell_attr.SetReadOnly(True)
            cell_attr.SetEditor(None)  # XLBoolEditor())
            # cellAttr.SetRenderer(XLBoolRenderer(newSheet.GetTable(), row, col))
        elif cell_type == XLBOOK_CELL_NUMBER:
            # cellAttr.SetRenderer(wx.grid.GridCellNumberRenderer())
            cell_attr.SetEditor(XLNumberEditor())
            # cellAttr.SetEditor(wx.grid.GridCellFloatEditor(format=wx.grid.GRID_FLOAT_FORMAT_COMPACT))
            # cellAttr.SetRenderer(wx.grid.GridCellFloatRenderer())
        table = new_sheet.GetTable()
        table.SetType(row, col, cell_type)
        table.SetValue(row, col, value)
        table.SetFormatStr(row, col, format_str)
        table.SetFormatType(row, col, format_type)
        cell_attr.IncRef()
        table.SetAttr(cell_attr, row, col)

    @staticmethod
    def get_xf(sheet, rowinfo, colinfo):

        def inner(rb_sheet, col_info):
            try:
                xf_from_list = rb_sheet.book.xf_list[col_info.xf_index]
            except (AttributeError, KeyError):
                xf_from_list = rb_sheet.book.xf_list[15]
            return xf_from_list

        if rowinfo:
            if rowinfo.has_default_xf_index:
                xf = sheet.book.xf_list[rowinfo.xf_index]
            else:
                xf = inner(sheet, colinfo)
        else:
            xf = inner(sheet, colinfo)
        return xf

    # noinspection PyUnusedLocal
    def get_alignment(self, sheet, row, col, xf, rowinfo, colinfo):
        # noinspection PyProtectedMember
        if not xf._alignment_flag:
            xf = self.get_xf(sheet, rowinfo, colinfo)
        h_align = XLRD2XLBOOK_ALIGN_H[xf.alignment.hor_align]
        v_align = XLRD2XLBOOK_ALIGN_V[xf.alignment.vert_align]
        return h_align, v_align

    # noinspection PyUnusedLocal
    def get_background(self, sheet, row, col, xf, rowinfo, colinfo):
        # noinspection PyProtectedMember
        if not xf._background_flag:
            xf = self.get_xf(sheet, rowinfo, colinfo)
            # TODO: no background?
            # return wx.Colour(wx.TRANSPARENT)
            return None
        bg = xf.background
        colour = self.get_colour_from_book(sheet.book, bg.pattern_colour_index)
        # formatting.bg_pattern = bg.fill_pattern
        # formatting.bg_colour = self.get_colour_from_book(rbSheet.book, bg.background_colour_index)
        return colour

    # noinspection PyUnusedLocal,DuplicatedCode
    def get_cell_border(self, sheet, row, col, xf, rowinfo, colinfo, cell_attr):
        # noinspection PyProtectedMember
        if not xf._border_flag:
            xf = self.get_xf(sheet, rowinfo, colinfo)
        border = xf.border
        if border.top_line_style:
            cell_attr.SetBorder(XLBOOK_BORDER_TOP, border.top_line_style,
                                self.get_colour_from_book(sheet.book, border.top_colour_index))

        if border.right_line_style:
            cell_attr.SetBorder(XLBOOK_BORDER_RIGHT, border.right_line_style,
                                self.get_colour_from_book(sheet.book, border.right_colour_index))

        if border.bottom_line_style:
            cell_attr.SetBorder(XLBOOK_BORDER_BOTTOM, border.bottom_line_style,
                                self.get_colour_from_book(sheet.book, border.bottom_colour_index))

        if border.left_line_style:
            cell_attr.SetBorder(XLBOOK_BORDER_LEFT, border.left_line_style,
                                self.get_colour_from_book(sheet.book, border.left_colour_index))

        if border.diag_up:
            cell_attr.SetBorder(XLBOOK_BORDER_DIAG_UP, border.diag_line_style,
                                self.get_colour_from_book(sheet.book, border.diag_colour_index))

        if border.diag_down:
            cell_attr.SetBorder(XLBOOK_BORDER_DIAG_DOWN, border.diag_line_style,
                                self.get_colour_from_book(sheet.book, border.diag_colour_index))

    # noinspection PyUnusedLocal
    def get_xl_font(self, sheet, row, col, xf, rowinfo, colinfo, bg_colour):
        # noinspection PyProtectedMember
        if not xf._font_flag:
            xf = self.get_xf(sheet, rowinfo, colinfo)
        rb_font = sheet.book.font_list[xf.font_index]

        # formatting.character_set = rbFont.character_set
        # formatting.escapement = rbFont.escapement
        # formatting.outline = rbFont.outline
        # formatting.shadow = rbFont.shadow
        # formatting.underline_type = rbFont.underline_type
        colour = self.get_text_colour_from_book(sheet.book, rb_font.colour_index, bg_colour)
        size = int(round(rb_font.height / 20.0))  # in twips (1 twip = 1/20 point)
        family = XF2WX_FONT_FAMILY[rb_font.family]
        style = wx.FONTSTYLE_ITALIC if rb_font.italic else wx.FONTSTYLE_NORMAL
        weight = xf_fontweight_to_wx_fontweight(rb_font.weight)
        font = wx.Font(size, family, style, weight, rb_font.underlined, rb_font.name)
        font.SetStrikethrough(rb_font.struck_out)
        return font, colour

    # noinspection PyUnusedLocal
    def get_format(self, sheet, row, col, xf, rowinfo, colinfo, grid_data):
        # noinspection PyProtectedMember
        if not xf._format_flag:
            xf = self.get_xf(sheet, rowinfo, colinfo)
        xf_format = sheet.book.format_map[xf.format_key]
        return xf_format.format_str, xf_format.type

    # def GetProtection(self, rbSheet, row, col, formatting, xf, rowinfo, colinfo):
    # if not xf._protection_flag:
    # xf = self.get_xf(rbSheet, rowinfo, colinfo)
    # protection = xf.protection

    # formatting.cell_locked = protection.cell_locked
    # formatting.formula_hidden = protection.formula_hidden

    @staticmethod
    def get_colour_from_book(book, colour_index):
        system_colour_map = {
            0x7FFF: wx.SystemSettings().GetColour(wx.SYS_COLOUR_WINDOWTEXT),
            0x18: wx.SystemSettings().GetColour(wx.SYS_COLOUR_WINDOWTEXT),
            0x40: wx.SystemSettings().GetColour(wx.SYS_COLOUR_WINDOW),  # Cell Background
            0x19: wx.SystemSettings().GetColour(wx.SYS_COLOUR_WINDOW),
            0x41: wx.SystemSettings().GetColour(wx.SYS_COLOUR_WINDOW),
            0x43: wx.SystemSettings().GetColour(wx.SYS_COLOUR_APPWORKSPACE),
            0x4D: wx.SystemSettings().GetColour(wx.SYS_COLOUR_WINDOWTEXT),
            0x4E: wx.SystemSettings().GetColour(wx.SYS_COLOUR_APPWORKSPACE),
            0x4F: wx.BLACK,
            0x50: wx.SystemSettings().GetColour(wx.SYS_COLOUR_INFOBK),
            0x51: wx.SystemSettings().GetColour(wx.SYS_COLOUR_INFOTEXT)
        }
        # colour = wx.Colour(*book.colour_map[cIndex])
        if colour_index in system_colour_map:
            colour = system_colour_map[colour_index]
        else:
            colour = wx.Colour(*book.colour_map[colour_index])
        return colour

    def get_text_colour_from_book(self, book, colour_index, bg_colour):
        colour = self.get_colour_from_book(book, colour_index)
        if colour_index != 0x7FFF:
            return colour
        # Wenn keine Textfarbe festgelegt wurde, dann
        # 'Helligkeit' des Hintergrundes bestimmen. Wenn zu dunkel,
        # eine helle Textfarbe verwenden.
        if not bg_colour:
            bg_colour = DEFAULT_BACKGROUNDCOLOUR

        value = (0.2126 * bg_colour.red) + (0.7152 * bg_colour.green) + (0.0722 * bg_colour.blue)
        if value > 50:
            return wx.BLACK
        else:
            return wx.WHITE

    def save(self, filename):
        if not filename:
            return
        if filename.endswith('.xls'):
            self._save_xls(filename)
        else:
            self._save_xlsx(filename)

    myDC = wx.MemoryDC()

    def _calculate_column_width(self, column, row, gridsheet):
        # width = gridsheet.GetColSize(column) / 8  # * self.width_factor * 256
        inch = 2.54
        disp = wx.Display(gridsheet)
        ppi = disp.GetPPI()[0]
        fnt = gridsheet.GetCellFont(0, 0)
        w = self.myDC.GetFullTextExtent("0", fnt)[0]
        factor = (inch / ppi) * w
        text_width = (inch / ppi) * gridsheet.GetColSize(column)
        width = text_width / factor
        return width

    def _save_xlsx(self, filename):

        def wx2pyxl_color(colour: wx.Colour):
            return Color(rgb=f'00{colour.GetAsString(wx.C2S_HTML_SYNTAX)[1:]}')

        from openpyxl.cell import WriteOnlyCell
        from openpyxl.styles import Font, Color, PatternFill, Alignment, Border, Side
        from openpyxl.utils.cell import get_column_letter

        wb = openpyxl.Workbook(write_only=True)
        for idx in range(self.GetPageCount()):
            gridsheet = self.GetPage(idx)
            grid_data = gridsheet.GetTable()
            pagetext = self.GetPageText(idx)
            ws = wb.create_sheet(title=pagetext)
            for row in range(gridsheet.GetNumberRows()):
                row_data = []
                for col in range(gridsheet.GetNumberCols()):
                    ws.column_dimensions[get_column_letter(col + 1)].width = self._calculate_column_width(col, row, gridsheet)
                    cell = WriteOnlyCell(ws, value=grid_data.GetValue(row, col))

                    attr = grid_data.GetAttr(row, col, wx.grid.GridCellAttr.Any)
                    if attr.HasBackgroundColour():
                        if attr.GetBackgroundColour().IsOk():
                            cell.fill = PatternFill(
                                fgColor=wx2pyxl_color(attr.GetBackgroundColour()),
                                fill_type='solid'
                            )

                    if attr.HasFont():
                        if attr.HasFont:
                            fnt = attr.GetFont()
                            cell.font = Font(
                                name=fnt.GetFaceName(),
                                # family=WX2XF_FONT_FAMILY[fnt.GetFamily()],
                                size=fnt.GetPointSize(),  # * 20
                                bold=fnt.GetWeight() == wx.FONTWEIGHT_BOLD,
                                italic=fnt.GetStyle() == wx.FONTSTYLE_ITALIC,
                                underline='single' if fnt.GetUnderlined() else None,
                                strikethrough=fnt.GetStrikethrough(),
                                color=wx2pyxl_color(attr.GetTextColour())
                            )

                    if attr.HasAlignment():
                        align_h = {wx.ALIGN_INVALID: None, wx.ALIGN_LEFT: 'left', wx.ALIGN_CENTRE: 'center', wx.ALIGN_RIGHT: 'right'}
                        align_v = {wx.ALIGN_INVALID: None, wx.ALIGN_TOP: 'top', wx.ALIGN_CENTER: 'center', wx.ALIGN_BOTTOM: 'bottom'}

                        hal, val = attr.GetAlignment()
                        cell.alignment = Alignment(
                            horizontal=align_h[hal],
                            vertical=align_v[val]
                        )

                    line_types = {
                        XLBOOK_LINE_STYLE_NO_LINE: None,
                        XLBOOK_LINE_STYLE_THIN_DASH_DOTTED: 'dashDot',
                        XLBOOK_LINE_STYLE_THIN_DASH_DOT_DOTTED: 'dashDotDot',
                        XLBOOK_LINE_STYLE_DASHED: 'dashed',
                        XLBOOK_LINE_STYLE_DOTTED: 'dotted',
                        XLBOOK_LINE_STYLE_DOUBLE: 'double',
                        XLBOOK_LINE_STYLE_HAIR: 'hair',
                        XLBOOK_LINE_STYLE_MEDIUM: 'medium',
                        XLBOOK_LINE_STYLE_MEDIUM_DASH_DOTTED: 'mediumDashDot',
                        XLBOOK_LINE_STYLE_MEDIUM_DASH_DOT_DOTTED: 'mediumDashDotDot',
                        XLBOOK_LINE_STYLE_MEDIUM_DASHED: 'mediumDashed',
                        XLBOOK_LINE_STYLE_SLANTED_MEDIUM_DASH_DOTTED: 'slantDashDot',
                        XLBOOK_LINE_STYLE_THICK: 'thick',
                        XLBOOK_LINE_STYLE_THIN: 'thin',
                    }
                    top_side = bottom_side = left_side = right_side = diag_side = Side()
                    diag_up = diag_down = False
                    if attr.HasBorder(XLBOOK_BORDER_TOP):
                        line_style, color = attr.GetBorder(XLBOOK_BORDER_TOP)
                        top_side = Side(line_types[line_style], wx2pyxl_color(color))
                    if attr.HasBorder(XLBOOK_BORDER_RIGHT):
                        line_style, color = attr.GetBorder(XLBOOK_BORDER_RIGHT)
                        right_side = Side(line_types[line_style], wx2pyxl_color(color))
                    if attr.HasBorder(XLBOOK_BORDER_BOTTOM):
                        line_style, color = attr.GetBorder(XLBOOK_BORDER_BOTTOM)
                        bottom_side = Side(line_types[line_style], wx2pyxl_color(color))
                    if attr.HasBorder(XLBOOK_BORDER_LEFT):
                        line_style, color = attr.GetBorder(XLBOOK_BORDER_LEFT)
                        left_side = Side(line_types[line_style], wx2pyxl_color(color))
                    if attr.HasBorder(XLBOOK_BORDER_DIAG_DOWN):
                        line_style, color = attr.GetBorder(XLBOOK_BORDER_DIAG_DOWN)
                        diag_side = Side(line_types[line_style], wx2pyxl_color(color))
                        diag_down = True
                    if attr.HasBorder(XLBOOK_BORDER_DIAG_UP):
                        line_style, color = attr.GetBorder(XLBOOK_BORDER_DIAG_UP)
                        diag_side = Side(line_types[line_style], wx2pyxl_color(color))
                        diag_up = True
                    cell.border = Border(
                        left=left_side, right=right_side, top=top_side, bottom=bottom_side, diagonal=diag_side,
                        diagonalUp=diag_up, diagonalDown=diag_down
                    )

                    cell.number_format = get_xl_format_str_from_dt_format_str(grid_data.GetFormatStr(row, col))
                    cell_type = grid_data.GetType(row, col)
                    if cell_type == XLBOOK_CELL_DATE:
                        val = grid_data.GetValueAsDateTime(row, col)
                        cell.value = wx.wxdate2pydate(val)
                    elif cell_type == XLBOOK_CELL_NUMBER:
                        cell.value = float(grid_data.GetValue(row, col))
                    elif cell_type == XLBOOK_CELL_BOOLEAN:
                        cell.value = bool(grid_data.GetValue(row, col))

                    row_data.append(cell)
                ws.row_dimensions[row + 1].height = gridsheet.GetRowSize(row) / 1.3  # * self.height_factor * 256
                ws.append(row_data)
        wb.save(filename)
        self.set_changed(False)

    def _save_xls(self, filename):
        wb = xlwt.Workbook(style_compression=2)
        for idx in range(self.GetPageCount()):
            gridsheet = self.GetPage(idx)
            grid_data = gridsheet.GetTable()
            pagetext = self.GetPageText(idx)
            ws = wb.add_sheet(pagetext)
            for row in range(gridsheet.GetNumberRows()):
                grid_row_height = gridsheet.GetRowSize(row)
                xl_row_height = int(round(grid_row_height / self.height_factor))
                ws.row(row).height = xl_row_height
                ws.row(row).height_mismatch = True
                for col in range(gridsheet.GetNumberCols()):
                    style = ''
                    attr = grid_data.GetAttr(row, col, wx.grid.GridCellAttr.Any)
                    width = gridsheet.GetColSize(col)
                    ws.col(col).width = int(round(width / self.width_factor))

                    if attr.HasBackgroundColour():
                        bg_color = get_nearest_xl_colour(attr.GetBackgroundColour(), self.colour_map)
                        style += 'pattern: pattern solid, fore_colour ' + bg_color + ';'

                    if attr.HasTextColour() or attr.HasFont():
                        xlfont = ''
                        if attr.HasFont:
                            fnt = attr.GetFont()
                            bold = fnt.GetWeight() == wx.FONTWEIGHT_BOLD
                            italic = fnt.GetStyle() == wx.FONTSTYLE_ITALIC
                            undl = fnt.GetUnderlined()
                            strike = fnt.GetStrikethrough()
                            height = fnt.GetPointSize() * 20
                            name = fnt.GetFaceName()
                            family = WX2XF_FONT_FAMILY[fnt.GetFamily()]
                            xlfont = 'font: bold ' + str(bold)
                            xlfont += ', italic ' + str(italic)
                            xlfont += ', underline  ' + str(undl)
                            xlfont += ', name ' + name
                            xlfont += ', family ' + family
                            xlfont += ', height ' + str(height)
                            xlfont += ', struck_out ' + str(strike)

                        if attr.HasTextColour() and not attr.HasFont():
                            xlfont += 'font: color ' + get_nearest_xl_colour(attr.GetTextColour(), self.colour_map) + ';'
                        elif attr.HasTextColour() and attr.HasFont():
                            xlfont += ', color ' + get_nearest_xl_colour(attr.GetTextColour(), self.colour_map) + ';'
                        elif not attr.HasTextColour() and attr.HasFont():
                            xlfont += ';'
                        style += xlfont

                    if attr.HasAlignment():
                        hal, val = attr.GetAlignment()
                        halign = 'general'
                        valign = 'bottom'
                        if hal in [XLBOOK_ALIGN_LEFT, XLBOOK_ALIGN_INVALID]:
                            halign = 'left'
                        elif hal == XLBOOK_ALIGN_CENTER:
                            halign = 'center'
                        elif hal == XLBOOK_ALIGN_RIGHT:
                            halign = 'right'
                        if val in [XLBOOK_ALIGN_TOP, XLBOOK_ALIGN_INVALID]:
                            valign = 'top'
                        elif val == XLBOOK_ALIGN_CENTER:
                            valign = 'center'
                        style += 'alignment: horiz ' + halign + ', vert ' + valign + ';'

                    borders = ''
                    if attr.HasBorder(XLBOOK_BORDER_TOP):
                        line_style, color = attr.GetBorder(XLBOOK_BORDER_TOP)
                        borders += 'top ' + str(line_style) + ', top_colour ' + get_nearest_xl_colour(color, self.colour_map)
                    if attr.HasBorder(XLBOOK_BORDER_RIGHT):
                        if borders:
                            borders += ', '
                        line_style, color = attr.GetBorder(XLBOOK_BORDER_RIGHT)
                        borders += 'right ' + str(line_style) + ', right_colour ' + get_nearest_xl_colour(color, self.colour_map)
                    if attr.HasBorder(XLBOOK_BORDER_BOTTOM):
                        if borders:
                            borders += ', '
                        line_style, color = attr.GetBorder(XLBOOK_BORDER_BOTTOM)
                        borders += 'bottom ' + str(line_style) + ', bottom_colour ' + get_nearest_xl_colour(color, self.colour_map)
                    if attr.HasBorder(XLBOOK_BORDER_LEFT):
                        if borders:
                            borders += ', '
                        line_style, color = attr.GetBorder(XLBOOK_BORDER_LEFT)
                        borders += 'left ' + str(line_style) + ', left_colour ' + get_nearest_xl_colour(color, self.colour_map)
                    if attr.HasBorder(XLBOOK_BORDER_DIAG_DOWN):
                        if borders:
                            borders += ', '
                        borders += 'need_diag1 true'
                        line_style, color = attr.GetBorder(XLBOOK_BORDER_DIAG_DOWN)
                        borders += ', diag ' + str(line_style) + ', diag_colour ' + get_nearest_xl_colour(color, self.colour_map)
                    if attr.HasBorder(XLBOOK_BORDER_DIAG_UP):
                        if borders:
                            borders += ', '
                        borders += 'need_diag2 true'
                        line_style, color = attr.GetBorder(XLBOOK_BORDER_DIAG_UP)
                        borders += f', diag {line_style}, diag_colour {get_nearest_xl_colour(color, self.colour_map)}'
                    if borders:
                        style += f' borders: {borders}'

                    format_str = grid_data.GetFormatStr(row, col)
                    value = grid_data.GetValue(row, col)
                    cell_type = grid_data.GetType(row, col)

                    if cell_type == XLBOOK_CELL_DATE:
                        if isinstance(value, str):
                            pass
                        else:
                            val = grid_data.GetValueAsDateTime(row, col)
                            val = val.FormatISOCombined(' ')
                            value = datetime.datetime.strptime(val, '%Y-%m-%d %H:%M:%S')
                        format_str = get_xl_format_str_from_dt_format_str(format_str)
                        # format_str = 'DD/MM/YYYY'
                    elif cell_type == XLBOOK_CELL_NUMBER:
                        value = float(value)
                    elif cell_type == XLBOOK_CELL_BOOLEAN:
                        value = bool(value)

                    # print row, col,type(value),format_str
                    easystyle = xlwt.easyxf(style, num_format_str=format_str)
                    ws.write(row, col, value, easystyle)
        wb.save(filename)
        self.set_changed(False)

    def set_selection_alignment(self, align_h, align_v):
        grid = self.GetCurrentPage()
        if grid.IsSelection():
            self._align_cells(grid, align_h, align_v)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._align_cell(grid, row, col, align_h, align_v)
        grid.Refresh()

    def _align_cell(self, grid, row, col, align_h, align_v):
        halign, valign = grid.GetCellAlignment(row, col)
        if align_h:
            halign = align_h
        if align_v:
            valign = align_v
        grid.SetCellAlignment(row, col, halign, valign)
        self.set_changed(True)

    def _align_cells(self, grid, halign, valign):
        cols = grid.GetSelectedCols()
        rows = grid.GetSelectedRows()
        cells = grid.GetSelectedCells()
        block_tl = grid.GetSelectionBlockTopLeft()
        block_br = grid.GetSelectionBlockBottomRight()
        col_cnt = grid.GetNumberCols()
        row_cnt = grid.GetNumberRows()

        # align a column
        for row in range(row_cnt):
            for col in cols:
                self._align_cell(grid, row, col, halign, valign)

        # align a row
        for row in rows:
            for col in range(col_cnt):
                self._align_cell(grid, row, col, halign, valign)

        # align single cells
        for row, col in cells:
            self._align_cell(grid, row, col, halign, valign)

        # align blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end + 1):
                for col in range(col_start, col_end + 1):
                    self._align_cell(grid, row, col, halign, valign)

    def set_selection_bold(self):
        grid = self.GetCurrentPage()
        if grid.IsSelection():
            self._make_cells_bold(grid)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._make_cell_bold(grid, row, col)
        grid.Refresh()

    def _make_cell_bold(self, grid, row, col):
        fnt = grid.GetCellFont(row, col)
        if fnt.GetWeight() != wx.FONTWEIGHT_BOLD:
            fnt.SetWeight(wx.FONTWEIGHT_BOLD)
        else:
            fnt.SetWeight(wx.FONTWEIGHT_NORMAL)
        grid.SetCellFont(row, col, fnt)
        self.set_changed(True)

    def _make_cells_bold(self, grid):
        cols = grid.GetSelectedCols()
        rows = grid.GetSelectedRows()
        cells = grid.GetSelectedCells()
        block_tl = grid.GetSelectionBlockTopLeft()
        block_br = grid.GetSelectionBlockBottomRight()
        col_cnt = grid.GetNumberCols()
        row_cnt = grid.GetNumberRows()

        # a column
        for row in range(row_cnt):
            for col in cols:
                self._make_cell_bold(grid, row, col)

        # a row
        for row in rows:
            for col in range(col_cnt):
                self._make_cell_bold(grid, row, col)

        # single cells
        for row, col in cells:
            self._make_cell_bold(grid, row, col)

        # blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end + 1):
                for col in range(col_start, col_end + 1):
                    self._make_cell_bold(grid, row, col)

    def set_selection_italic(self):
        grid = self.GetCurrentPage()
        if grid.IsSelection():
            self._make_cells_italic(grid)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._make_cell_italic(grid, row, col)
        grid.Refresh()

    def _make_cell_italic(self, grid, row, col):
        fnt = grid.GetCellFont(row, col)
        if fnt.GetStyle() != wx.FONTSTYLE_ITALIC:
            fnt.SetStyle(wx.FONTSTYLE_ITALIC)
        else:
            fnt.SetStyle(wx.FONTSTYLE_NORMAL)
        grid.SetCellFont(row, col, fnt)
        self.set_changed(True)

    def _make_cells_italic(self, grid):
        cols = grid.GetSelectedCols()
        rows = grid.GetSelectedRows()
        cells = grid.GetSelectedCells()
        block_tl = grid.GetSelectionBlockTopLeft()
        block_br = grid.GetSelectionBlockBottomRight()
        col_cnt = grid.GetNumberCols()
        row_cnt = grid.GetNumberRows()

        # a column
        for row in range(row_cnt):
            for col in cols:
                self._make_cell_italic(grid, row, col)

        # a row
        for row in rows:
            for col in range(col_cnt):
                self._make_cell_italic(grid, row, col)

        # single cells
        for row, col in cells:
            self._make_cell_italic(grid, row, col)

        # blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end + 1):
                for col in range(col_start, col_end + 1):
                    self._make_cell_italic(grid, row, col)

    def set_selection_underline(self):
        grid = self.GetCurrentPage()
        if grid.IsSelection():
            self._make_cells_underlined(grid)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._make_cell_underlined(grid, row, col)
        grid.Refresh()

    def _make_cell_underlined(self, grid, row, col):
        fnt = grid.GetCellFont(row, col)
        fnt.SetUnderlined(not fnt.GetUnderlined())
        grid.SetCellFont(row, col, fnt)
        self.set_changed(True)

    def _make_cells_underlined(self, grid):
        cols = grid.GetSelectedCols()
        rows = grid.GetSelectedRows()
        cells = grid.GetSelectedCells()
        block_tl = grid.GetSelectionBlockTopLeft()
        block_br = grid.GetSelectionBlockBottomRight()
        col_cnt = grid.GetNumberCols()
        row_cnt = grid.GetNumberRows()

        # a column
        for row in range(row_cnt):
            for col in cols:
                self._make_cell_underlined(grid, row, col)

        # a row
        for row in rows:
            for col in range(col_cnt):
                self._make_cell_underlined(grid, row, col)

        # single cells
        for row, col in cells:
            self._make_cell_underlined(grid, row, col)

        # blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end + 1):
                for col in range(col_start, col_end + 1):
                    self._make_cell_underlined(grid, row, col)

    def set_selection_strikethrough(self):
        grid = self.GetCurrentPage()
        if grid.IsSelection():
            self._make_cells_strikethrough(grid)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._make_cell_strikethrough(grid, row, col)
        grid.Refresh()

    def _make_cell_strikethrough(self, grid, row, col):
        fnt = grid.GetCellFont(row, col)
        fnt.SetStrikethrough(not fnt.GetStrikethrough())
        grid.SetCellFont(row, col, fnt)
        self.set_changed(True)

    def _make_cells_strikethrough(self, grid):
        cols = grid.GetSelectedCols()
        rows = grid.GetSelectedRows()
        cells = grid.GetSelectedCells()
        block_tl = grid.GetSelectionBlockTopLeft()
        block_br = grid.GetSelectionBlockBottomRight()
        col_cnt = grid.GetNumberCols()
        row_cnt = grid.GetNumberRows()

        # a column
        for row in range(row_cnt):
            for col in cols:
                self._make_cell_strikethrough(grid, row, col)

        # a row
        for row in rows:
            for col in range(col_cnt):
                self._make_cell_strikethrough(grid, row, col)

        # single cells
        for row, col in cells:
            self._make_cell_strikethrough(grid, row, col)

        # blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end + 1):
                for col in range(col_start, col_end + 1):
                    self._make_cell_strikethrough(grid, row, col)

    def set_selection_font(self, font, color=wx.BLACK):
        grid = self.GetCurrentPage()
        if grid.IsSelection():
            self._set_font_cells(grid, font, color)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._set_font_cell(grid, row, col, font, color)
        grid.Refresh()

    def _set_font_cell(self, grid, row, col, font, color):
        grid.SetCellFont(row, col, font)
        grid.SetCellTextColour(row, col, color)
        self.set_changed(True)

    def _set_font_cells(self, grid, font, color):
        cols = grid.GetSelectedCols()
        rows = grid.GetSelectedRows()
        cells = grid.GetSelectedCells()
        block_tl = grid.GetSelectionBlockTopLeft()
        block_br = grid.GetSelectionBlockBottomRight()
        col_cnt = grid.GetNumberCols()
        row_cnt = grid.GetNumberRows()

        # a column
        for row in range(row_cnt):
            for col in cols:
                self._set_font_cell(grid, row, col, font, color)

        # a row
        for row in rows:
            for col in range(col_cnt):
                self._set_font_cell(grid, row, col, font, color)

        # single cells
        for row, col in cells:
            self._set_font_cell(grid, row, col, font, color)

        # block(s) of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end + 1):
                for col in range(col_start, col_end + 1):
                    self._set_font_cell(grid, row, col, font, color)

    def set_selection_background_colour(self, color):
        grid = self.GetCurrentPage()
        self._set_selection_colour(grid, grid.SetCellBackgroundColour, color)

    def set_selection_text_colour(self, color):
        grid = self.GetCurrentPage()
        self._set_selection_colour(grid, grid.SetCellTextColour, color)

    def _set_selection_colour(self, grid, func, color):
        if grid.IsSelection():
            self._color_cells(grid, func, color)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._color_cell(grid, func, row, col, color)
        grid.Refresh()

    def _color_cell(self, grid, func, row, col, color):
        func(row, col, color)
        self.set_changed(True)
        grid.Refresh()

    def _color_cells(self, grid, func, color):
        cols = grid.GetSelectedCols()
        rows = grid.GetSelectedRows()
        cells = grid.GetSelectedCells()
        block_tl = grid.GetSelectionBlockTopLeft()
        block_br = grid.GetSelectionBlockBottomRight()
        col_cnt = grid.GetNumberCols()
        row_cnt = grid.GetNumberRows()

        # a column
        for row in range(row_cnt):
            for col in cols:
                self._color_cell(grid, func, row, col, color)

        # a row
        for row in rows:
            for col in range(col_cnt):
                self._color_cell(grid, func, row, col, color)

        # single cells
        for row, col in cells:
            self._color_cell(grid, func, row, col, color)

        # blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end + 1):
                for col in range(col_start, col_end + 1):
                    self._color_cell(grid, func, row, col, color)

    def get_cell_font_data(self):
        # TODO: wenn Markierungen, dann nur gleiche Eigenschaften setzen
        grid = self.GetCurrentPage()
        row = grid.GetGridCursorRow()
        col = grid.GetGridCursorCol()
        font = grid.GetCellFont(row, col)
        color = grid.GetCellTextColour(row, col)
        font_data = wx.FontData()
        font_data.SetInitialFont(font)
        font_data.SetColour(color)
        font_data.SetAllowSymbols(False)
        return font_data
