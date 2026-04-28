# -*- coding: utf-8 -*-

# Copyright (C) 2023 Torsten Pieper <t.pieper@alarm-tec.de>

import datetime
import logging

import openpyxl
import wx
import wx.grid
import wx.lib.agw.aui

from .cell import Cell
from .cell import XLGridCellAttr
from .defs import *
from .gridmisc import XLDateEditor
from .gridmisc import XLNumberEditor
from .sheet import Sheet
from .utils import DropTarget
from .utils import get_dt_format_str_from_xl_format_str
from .utils import get_xl_format_str_from_dt_format_str
from .utils import get_factor_from_wx_font
from .utils import wx_font_from_pyxl_font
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
        grid_sheet = Sheet(self, self.xlstyle, nrows=nrows - 1, ncols=ncols - 1)
        self.append_sheet(page=grid_sheet, caption=label, select=True)
        self.set_changed(True)
        wx.YieldIfNeeded()
        return grid_sheet

    def append_sheet(self, page, caption, select=False, bitmap=wx.NullBitmap,
                     disabled_bitmap=wx.NullBitmap, control=None, tooltip=''):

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
        self.colour_map = dict()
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
        return False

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
                        horiz=align_h.get(cell.alignment.horizontal, wx.ALIGN_LEFT),
                        vert=align_v.get(cell.alignment.vertical, wx.ALIGN_BOTTOM)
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
                        new_sheet.SetValueAutoType(row_idx, col_idx, wx.pydate2wxdate(cell.value))
                    else:
                        new_sheet.SetValueAutoType(row_idx, col_idx, cell.value)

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

    def save(self, filename):
        if not filename:
            return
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

    def set_selection_alignment(self, align_h, align_v):
        grid = self.GetCurrentPage()
        if not grid():
            return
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
        if not grid():
            return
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
        if not grid():
            return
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
        if not grid():
            return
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
        if not grid():
            return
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
        if not grid():
            return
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
        if not grid():
            return
        self._set_selection_colour(grid, grid.SetCellBackgroundColour, color)

    def set_selection_text_colour(self, color):
        grid = self.GetCurrentPage()
        if not grid():
            return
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
