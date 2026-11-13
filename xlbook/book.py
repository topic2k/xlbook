# -*- coding: utf-8 -*-

# Copyright (C) 2023 Torsten Pieper <t.pieper@alarm-tec.de>

import datetime
import logging
import os
import time
from contextlib import contextmanager

import openpyxl
from openpyxl.cell.cell import MergedCell
import xlrd
import xlrd.xldate
import wx
import wx.grid
import wx.lib.agw.aui

from .xlcell import XLCell
from .xlcell import XLCellAttr
from .aui_lifecycle import ManagedAuiNotebook
from .defs import *
from .gridmisc import XLDateEditor
from .gridmisc import XLNumberEditor
from .gridtable import XLTable
from .sheet import Sheet
from .undo import CellRegionCommand, snapshot_cells
from .utils import DropTarget
from .utils import get_dt_format_str_from_xl_format_str
from .utils import get_xl_format_str_from_dt_format_str
from .utils import get_factor_from_wx_font
from .utils import get_factor_from_xl_font
from .utils import wx_datetime_from_xl_datetime
from .utils import xf_fontweight_to_wx_fontweight
from .utils import wx_font_from_pyxl_font
from .utils import ch_px, get_screen_dpi
from .gridmisc import XLCellRenderer
from .gridmisc import XLTimeEditor


logger = logging.getLogger('xlbook.book')


def _get_grid_attr_alignment(attr):
    if isinstance(attr, XLCellAttr):
        return attr.align_h, attr.align_v
    try:
        return attr.GetAlignment()
    except (wx.wxAssertionError, RuntimeError, SystemError):
        return wx.ALIGN_INVALID, wx.ALIGN_INVALID


def _elapsed_ms(start):
    return (time.perf_counter() - start) * 1000


class Book(ManagedAuiNotebook):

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
            if sheet is not None:
                sheet.release_data(dec_ref=False)
            self.DeletePage(0)
            if sheet is not None:
                sheet.release_data(dec_ref=True)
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

    def add_colour(self, rgb_tuple):
        """Fügt eine benutzerdefinierte Farbe zur colour_map hinzu.

        @param rgb_tuple: (R, G, B) Tupel
        @return: Index der Farbe in der colour_map (neu oder bereits vorhanden).
        """
        if self.colour_map is None:
            self.colour_map = dict()
        for idx, existing in self.colour_map.items():
            if existing == rgb_tuple:
                return idx
        next_idx = max(self.colour_map.keys(), default=-1) + 1
        self.colour_map[next_idx] = rgb_tuple
        return next_idx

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

    def load(self, filename, select=True):
        if not filename:
            return

        start = time.perf_counter()
        logger.info('Book.load start: %s', filename)
        try:
            if self.read_book(filename, select=select):
                self.set_changed(False)
                self._book_loaded(filename)
                logger.info('Book.load done: %.1f ms, pages=%s', _elapsed_ms(start), self.GetPageCount())
                return
        finally:
            if not self.is_loaded():
                logger.info('Book.load failed: %.1f ms, pages=%s', _elapsed_ms(start), self.GetPageCount())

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

    def read_book(self, filename, select=True):
        if filename.endswith('.xlsx'):
            return self._read_xlsx(filename, select=select)
        if filename.endswith('.ods'):
            return self._read_ods(filename, select=select)
        if filename.endswith('.xls'):
            return self._read_xls(filename, select=select)
        return False

    def _read_xlsx(self, filename, select=True):
        start = time.perf_counter()
        step = time.perf_counter()
        wb = openpyxl.load_workbook(filename, read_only=False)
        logger.info('Book._read_xlsx openpyxl.load_workbook: %.1f ms', _elapsed_ms(step))

        step = time.perf_counter()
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
        logger.info('Book._read_xlsx setup: %.1f ms', _elapsed_ms(step))

        first_new_page = self.GetPageCount()
        for sheet in wb:
            step = time.perf_counter()
            grid_sheet = self._read_xlsx_sheet(sheet)
            logger.info(
                'Book._read_xlsx sheet read "%s": %.1f ms, rows=%s, cols=%s',
                sheet.title,
                _elapsed_ms(step),
                grid_sheet.GetNumberRows(),
                grid_sheet.GetNumberCols()
            )
            # Active cell & Selection
            if sheet.views.sheetView:
                view = sheet.views.sheetView[0]
                if view.selection:
                    sel = view.selection[0]
                    from openpyxl.utils.cell import coordinate_to_tuple, range_boundaries
                    if sel.activeCell:
                        try:
                            r, c = coordinate_to_tuple(sel.activeCell)
                            # Bounds check for cursor
                            if 1 <= r <= grid_sheet.GetNumberRows() and 1 <= c <= grid_sheet.GetNumberCols():
                                grid_sheet.SetGridCursor(r - 1, c - 1)
                                grid_sheet.MakeCellVisible(r - 1, c - 1)
                                # Scroll slightly more if at the top to avoid header overlap
                                try:
                                    row_to_show = min(grid_sheet.GetNumberRows() - 1, r + 2)
                                    grid_sheet.MakeCellVisible(row_to_show, c - 1)
                                    grid_sheet.MakeCellVisible(r - 1, c - 1)
                                except:
                                    pass
                        except Exception as e:
                            logger.error("Error setting grid cursor from XLSX: %s", e)
                    if sel.sqref:
                        try:
                            for range_str in str(sel.sqref).split(' '):
                                min_col, min_row, max_col, max_row = range_boundaries(range_str)
                                # Only select if it's not just the active cell
                                if sel.activeCell:
                                    ar, ac = coordinate_to_tuple(sel.activeCell)
                                    if min_row == max_row == ar and min_col == max_col == ac:
                                        continue
                                # Bounds check for selection block
                                max_rows = grid_sheet.GetNumberRows()
                                max_cols = grid_sheet.GetNumberCols()
                                if 1 <= min_row <= max_rows and 1 <= max_row <= max_rows and \
                                   1 <= min_col <= max_cols and 1 <= max_col <= max_cols:
                                    grid_sheet.SelectBlock(min_row - 1, min_col - 1, max_row - 1, max_col - 1, addToSelected=True)
                                    grid_sheet.ForceRefresh()
                        except Exception as e:
                            logger.error("Error setting selection from XLSX: %s", e)

            step = time.perf_counter()
            self.append_sheet(grid_sheet, sheet.title, select=select)
            logger.info('Book._read_xlsx append_sheet "%s": %.1f ms', sheet.title, _elapsed_ms(step))
        if select:
            idx = first_new_page + wb.index(wb.active)
            self.SetSelection(idx)
            grid = self.GetPage(idx)
            if grid:
                grid.SetFocus()
        logger.info('Book._read_xlsx done: %.1f ms, sheets=%s', _elapsed_ms(start), len(wb.worksheets))
        return True

    def _read_xlsx_sheet(self, wb_sheet):
        start = time.perf_counter()
        new_sheet = Sheet(parent=self, xlgrid_style=self.xlstyle)
        table = new_sheet.GetTable()
        table._suppress_change_events = True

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
                try:
                    return wx.Colour(*self.colour_map[color.index - 1])
                except (KeyError, TypeError):
                    return wx.BLACK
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

        style_attr_cache = {}
        typed_style_attr_cache = {}

        def get_style_attr(pyxl_cell):
            style_id = pyxl_cell.style_id
            attr = style_attr_cache.get(style_id)
            if attr is not None:
                return attr

            def set_border(border_type, side):
                if not side or not side.style:
                    return

                try:
                    colour = pyxl_color2wx_colour(side.color)
                except AttributeError:
                    colour = None
                attr.SetBorder(
                    border_type,
                    line_types[side.style],
                    colour
                )

            attr = XLCellAttr()
            if pyxl_cell.border:
                set_border(XLBOOK_BORDER_BOTTOM, pyxl_cell.border.bottom)
                set_border(XLBOOK_BORDER_TOP, pyxl_cell.border.top)
                set_border(XLBOOK_BORDER_LEFT, pyxl_cell.border.left)
                set_border(XLBOOK_BORDER_RIGHT, pyxl_cell.border.right)
                if pyxl_cell.border.diagonal and pyxl_cell.border.diagonal.style:
                    try:
                        colour = pyxl_color2wx_colour(pyxl_cell.border.diagonal.color)
                    except AttributeError:
                        colour = None
                    if pyxl_cell.border.diagonalDown:
                        attr.SetBorder(
                            XLBOOK_BORDER_DIAG_DOWN,
                            line_types[pyxl_cell.border.diagonal.style],
                            colour
                        )
                    if pyxl_cell.border.diagonalUp:
                        attr.SetBorder(
                            XLBOOK_BORDER_DIAG_UP,
                            line_types[pyxl_cell.border.diagonal.style],
                            colour
                        )
            if pyxl_cell.alignment:
                h_val = align_h.get(pyxl_cell.alignment.horizontal, wx.ALIGN_LEFT)
                v_val = align_v.get(pyxl_cell.alignment.vertical, wx.ALIGN_BOTTOM)
                attr.SetAlignment(h_val, v_val)
                attr.align_h = h_val
                attr.align_v = v_val
            if pyxl_cell.fill:
                if pyxl_cell.fill.fill_type == 'solid':
                    # TODO: other fill types (needs to be implemented in CellRenderer?)
                    attr.SetBackgroundColour(pyxl_color2wx_colour(pyxl_cell.fill.fgColor))
            if pyxl_cell.font:
                attr.SetFont(wx_font_from_pyxl_font(pyxl_cell.font))
                if pyxl_cell.font.color:
                    attr.SetTextColour(pyxl_color2wx_colour(pyxl_cell.font.color))

            style_attr_cache[style_id] = attr
            return attr

        def get_typed_style_attr(pyxl_cell, cell_type, format_type):
            key = (pyxl_cell.style_id, cell_type, format_type)
            attr = typed_style_attr_cache.get(key)
            if attr is not None:
                return attr

            attr = get_style_attr(pyxl_cell).copy()
            if cell_type == XLBOOK_CELL_DATE:
                if format_type == XLBOOK_FORMAT_TIME:
                    attr.SetEditor(XLTimeEditor())
                else:
                    attr.SetEditor(XLDateEditor())
                attr.SetRenderer(None)
            elif cell_type == XLBOOK_CELL_BOOLEAN:
                attr.SetReadOnly(True)
                attr.SetEditor(None)
            elif cell_type == XLBOOK_CELL_NUMBER:
                attr.SetEditor(XLNumberEditor())
                attr.SetRenderer(None)
            elif cell_type in (XLBOOK_CELL_EMPTY, XLBOOK_CELL_BLANK, XLBOOK_CELL_TEXT, XLBOOK_CELL_ERROR):
                attr.SetEditor(None)
                attr.SetRenderer(XLCellRenderer())

            typed_style_attr_cache[key] = attr
            return attr

        def get_cell_value_type(pyxl_cell):
            if pyxl_cell.is_date and isinstance(pyxl_cell.value, (datetime.date, datetime.datetime)):
                return wx.pydate2wxdate(pyxl_cell.value), XLBOOK_CELL_DATE, XLBOOK_FORMAT_DATE
            if pyxl_cell.is_date and isinstance(pyxl_cell.value, datetime.time):
                t = pyxl_cell.value
                wx_dt = wx.DateTime().FromHMS(t.hour, t.minute, t.second, t.microsecond // 1000)
                return wx_dt, XLBOOK_CELL_DATE, XLBOOK_FORMAT_TIME
            if isinstance(pyxl_cell.value, bool):
                return pyxl_cell.value, XLBOOK_CELL_BOOLEAN, XLBOOK_FORMAT_UNKNOWN
            if isinstance(pyxl_cell.value, str):
                return pyxl_cell.value, XLBOOK_CELL_TEXT, XLBOOK_FORMAT_UNKNOWN
            if isinstance(pyxl_cell.value, (float, int)):
                return pyxl_cell.value, XLBOOK_CELL_NUMBER, XLBOOK_FORMAT_UNKNOWN
            if pyxl_cell.value in (None, ''):
                return '', XLBOOK_CELL_EMPTY, XLBOOK_FORMAT_UNKNOWN
            return pyxl_cell.value, XLBOOK_CELL_EMPTY, XLBOOK_FORMAT_UNKNOWN

        step = time.perf_counter()
        processed_cells = 0
        created_cells = 0
        for row_idx, wb_row in enumerate(wb_sheet.rows):
            for col_idx, cell in enumerate(wb_row):
                if isinstance(cell, MergedCell):
                    continue
                processed_cells += 1
                new_cell = None
                has_value = cell.value is not None and cell.value != ''
                if (
                        has_value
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
                    created_cells += 1
                    new_sheet.AddCell(row_idx, col_idx)
                    new_cell: XLCell = new_sheet.GetCell(row_idx, col_idx)
                    value, cell_type, format_type = get_cell_value_type(cell)
                    new_cell.format_str = cell.number_format
                    if has_value:
                        dt = value if isinstance(value, wx.DateTime) else wx.DateTime().Now()
                        new_cell.dt_format_str = get_dt_format_str_from_xl_format_str(dt, cell.number_format)
                        new_cell.value = value
                        new_cell.type = cell_type
                        new_cell.format_type = format_type
                    table.SetSharedAttr(row_idx, col_idx, get_typed_style_attr(cell, new_cell.type, new_cell.format_type))
        for attr in style_attr_cache.values():
            try:
                while attr.GetRefCount() > 0:
                    attr.DecRef()
            except Exception:
                pass
        style_attr_cache.clear()
        logger.info(
            'Book._read_xlsx_sheet "%s" cells: %.1f ms, processed=%s, created=%s, rows=%s, cols=%s',
            wb_sheet.title,
            _elapsed_ms(step),
            processed_cells,
            created_cells,
            new_sheet.GetNumberRows(),
            new_sheet.GetNumberCols()
        )

        from openpyxl.utils.cell import column_index_from_string

        # Merged cells
        step = time.perf_counter()
        from openpyxl.utils.cell import range_boundaries
        merged_count = 0
        for mc in wb_sheet.merged_cells.ranges:
            merged_count += 1
            min_col, min_row, max_col, max_row = range_boundaries(str(mc))
            r = min_row - 1
            c = min_col - 1
            nr = max_row - min_row + 1
            nc = max_col - min_col + 1
            new_sheet.SetCellSize(r, c, nr, nc)
            new_sheet.merged_cells[(r, c)] = (nr, nc)
        logger.info('Book._read_xlsx_sheet "%s" merged cells: %.1f ms, count=%s', wb_sheet.title, _elapsed_ms(step), merged_count)

        step = time.perf_counter()
        row_height_count = 0
        for row in wb_sheet.row_dimensions:
            if wb_sheet.row_dimensions[row].height is None:
                continue
            row_height = int(wb_sheet.row_dimensions[row].height * self.height_factor)
            new_sheet.SetRowSize(row - 1, row_height)
            row_height_count += 1
        logger.info('Book._read_xlsx_sheet "%s" row heights: %.1f ms, count=%s', wb_sheet.title, _elapsed_ms(step), row_height_count)

        step = time.perf_counter()
        col_width_count = 0
        for col in wb_sheet.column_dimensions:
            col_idx = column_index_from_string(col) - 1
            ch_val = wb_sheet.column_dimensions[col].width
            if ch_val and col_idx < new_sheet.GetNumberCols():
                col_width = ch_px(ch_val)
                new_sheet.SetColSize(col_idx, int(col_width))
                col_width_count += 1
        logger.info('Book._read_xlsx_sheet "%s" column widths: %.1f ms, count=%s', wb_sheet.title, _elapsed_ms(step), col_width_count)
        logger.info('Book._read_xlsx_sheet "%s" done: %.1f ms', wb_sheet.title, _elapsed_ms(start))
        table._suppress_change_events = False
        return new_sheet

    def _read_xls(self, filename, select=True):
        """ Read a legacy ``.xls`` workbook (BIFF) via ``xlrd``.

        ``.xls`` is supported for reading only; saving is always done as
        ``.xlsx`` (openpyxl) or ``.ods`` (odfdo).
        """
        start = time.perf_counter()
        step = time.perf_counter()
        try:
            rb = xlrd.open_workbook(filename, formatting_info=True)
        except Exception as e:
            logger.error('Book._read_xls open_workbook failed: %s', e)
            return False
        logger.info('Book._read_xls xlrd.open_workbook: %.1f ms', _elapsed_ms(step))

        self.width_factor, self.height_factor = get_factor_from_xl_font(rb.font_list[0])
        self.colour_map = rb.colour_map.copy()

        first_new_page = self.GetPageCount()
        active_sheet = first_new_page
        for sheet_idx in range(rb.nsheets):
            step = time.perf_counter()
            rb_sheet = rb.sheet_by_index(sheet_idx)
            grid_sheet = self._read_xls_sheet(rb_sheet)
            self.append_sheet(grid_sheet, rb_sheet.name, select=select)
            logger.info(
                'Book._read_xls sheet "%s": %.1f ms, rows=%s, cols=%s',
                rb_sheet.name, _elapsed_ms(step),
                grid_sheet.GetNumberRows(), grid_sheet.GetNumberCols()
            )
        if select and self.GetPageCount() > active_sheet:
            self.SetSelection(active_sheet)
            grid = self.GetPage(active_sheet)
            if grid:
                grid.SetFocus()
        logger.info('Book._read_xls done: %.1f ms, sheets=%s', _elapsed_ms(start), rb.nsheets)
        return True

    def _read_xls_sheet(self, rb_sheet):
        new_sheet = Sheet(parent=self, xlgrid_style=self.xlstyle)
        table = new_sheet.GetTable()
        table._suppress_change_events = True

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
                default_height = getattr(rb_sheet, 'default_row_height', 0) or 0
                height = round(default_height * self.height_factor) or 20
            else:
                if rowinfo.height:
                    height = round(rowinfo.height * self.height_factor)
                else:
                    logger.warning('No height for row %d in rowinfo.', row)
            new_sheet.SetRowSize(row, height)

        for col in range(rb_sheet.ncols):
            try:
                colinfo = rb_sheet.colinfo_map[col]
            except KeyError:
                logger.info('No colinfo for column %d', col)
            else:
                if colinfo.width:
                    width = round(colinfo.width * self.width_factor)
                    new_sheet.SetColSize(col, width)
                else:
                    logger.warning('No width for col %d', col)

        table._suppress_change_events = False
        return new_sheet

    def _read_xls_cell(self, rb_sheet, row, col, colinfo, new_sheet):
        new_sheet.AddCell(row, col)
        xf_index = rb_sheet.cell_xf_index(row, col)
        xf = rb_sheet.book.xf_list[xf_index]
        try:
            rowinfo = rb_sheet.rowinfo_map[row]
        except KeyError:
            rowinfo = None
        table = new_sheet.GetTable()
        format_str, format_type = self.get_format(rb_sheet, row, col, xf, rowinfo, colinfo, table)
        h_align, v_align = self.get_alignment(rb_sheet, row, col, xf, rowinfo, colinfo)
        bg_colour = self.get_background(rb_sheet, row, col, xf, rowinfo, colinfo)
        font, txt_colour = self.get_xl_font(rb_sheet, row, col, xf, rowinfo, colinfo, bg_colour)

        cell_attr = XLCellAttr()
        self.get_cell_border(rb_sheet, row, col, xf, rowinfo, colinfo, cell_attr)
        cell_attr.SetAlignment(h_align, v_align)
        cell_attr.align_h = h_align
        cell_attr.align_v = v_align
        if bg_colour is not None:
            cell_attr.SetBackgroundColour(bg_colour)
        if font is not None:
            cell_attr.SetFont(font)
        if txt_colour is not None:
            cell_attr.SetTextColour(txt_colour)

        value = rb_sheet.cell_value(row, col)
        cell_type = rb_sheet.cell_type(row, col)
        if cell_type == XLBOOK_CELL_DATE:
            try:
                value = wx_datetime_from_xl_datetime(value, rb_sheet.book.datemode)
            except xlrd.xldate.XLDateError:
                cell_type = XLBOOK_CELL_TEXT
                value = rb_sheet.cell_value(row, col)
                cell_attr.SetEditor(None)
                cell_attr.SetRenderer(XLCellRenderer())
            else:
                cell_attr.SetEditor(XLDateEditor())
                cell_attr.SetRenderer(None)
        elif cell_type == XLBOOK_CELL_BOOLEAN:
            value = bool(value)
            cell_attr.SetReadOnly(True)
            cell_attr.SetEditor(None)
        elif cell_type == XLBOOK_CELL_NUMBER:
            cell_attr.SetEditor(XLNumberEditor())
            cell_attr.SetRenderer(None)
        else:
            cell_attr.SetEditor(None)
            cell_attr.SetRenderer(XLCellRenderer())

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

    # noinspection PyUnusedLocal,PyProtectedMember
    def get_alignment(self, sheet, row, col, xf, rowinfo, colinfo):
        if not xf._alignment_flag:
            xf = self.get_xf(sheet, rowinfo, colinfo)
        h_idx = xf.alignment.hor_align
        v_idx = xf.alignment.vert_align
        h_align = XLRD2XLBOOK_ALIGN_H[h_idx] if h_idx < len(XLRD2XLBOOK_ALIGN_H) else XLBOOK_ALIGN_INVALID
        v_align = XLRD2XLBOOK_ALIGN_V[v_idx] if v_idx < len(XLRD2XLBOOK_ALIGN_V) else XLBOOK_ALIGN_BOTTOM
        return h_align, v_align

    # noinspection PyUnusedLocal,PyProtectedMember
    def get_background(self, sheet, row, col, xf, rowinfo, colinfo):
        if not xf._background_flag:
            self.get_xf(sheet, rowinfo, colinfo)
            return None
        bg = xf.background
        return self.get_colour_from_book(sheet.book, bg.pattern_colour_index)

    # noinspection PyUnusedLocal,PyProtectedMember,DuplicatedCode
    def get_cell_border(self, sheet, row, col, xf, rowinfo, colinfo, cell_attr):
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

    # noinspection PyUnusedLocal,PyProtectedMember
    def get_xl_font(self, sheet, row, col, xf, rowinfo, colinfo, bg_colour):
        if not xf._font_flag:
            xf = self.get_xf(sheet, rowinfo, colinfo)
        rb_font = sheet.book.font_list[xf.font_index]
        colour = self.get_text_colour_from_book(sheet.book, rb_font.colour_index, bg_colour)
        size = max(1, int(round(rb_font.height / 20.0)))  # xlrd height is in twips (1 twip = 1/20 point)
        family = XF2WX_FONT_FAMILY.get(rb_font.family, wx.FONTFAMILY_DEFAULT)
        style = wx.FONTSTYLE_ITALIC if rb_font.italic else wx.FONTSTYLE_NORMAL
        weight = xf_fontweight_to_wx_fontweight(rb_font.weight)
        font = wx.Font(size, family, style, weight, bool(rb_font.underlined), rb_font.name)
        font.SetStrikethrough(bool(rb_font.struck_out))
        return font, colour

    # noinspection PyUnusedLocal,PyProtectedMember
    def get_format(self, sheet, row, col, xf, rowinfo, colinfo, grid_data):
        if not xf._format_flag:
            xf = self.get_xf(sheet, rowinfo, colinfo)
        xf_format = sheet.book.format_map[xf.format_key]
        return xf_format.format_str, xf_format.type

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
        if colour_index in system_colour_map:
            return system_colour_map[colour_index]
        rgb = book.colour_map.get(colour_index) if isinstance(book.colour_map, dict) else None
        if not rgb:
            return wx.BLACK
        return wx.Colour(*rgb)

    def get_text_colour_from_book(self, book, colour_index, bg_colour):
        colour = self.get_colour_from_book(book, colour_index)
        if colour_index != 0x7FFF:
            return colour
        # If no text colour was set, pick black or white depending on how
        # bright the background is (so text stays readable).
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
        lower = filename.lower()
        if lower.endswith('.ods'):
            self._save_ods(filename)
        elif lower.endswith(('.csv', '.tsv', '.ssv')):
            self._save_csv(filename)
        else:
            self._save_xlsx(filename)

    def _save_csv(self, filename):
        """Exportiert das aktuell sichtbare Blatt als CSV (,), TSV (Tab) oder SSV (;)."""
        import csv

        delimiter = {'.tsv': '\t', '.ssv': ';'}.get(os.path.splitext(filename)[1].lower(), ',')
        gridsheet = self.GetCurrentPage()
        if gridsheet is None:
            return
        n_rows = gridsheet.GetNumberRows()
        n_cols = gridsheet.GetNumberCols()
        rows = [
            [str(gridsheet.GetCellValue(row, col) or '') for col in range(n_cols)]
            for row in range(n_rows)
        ]
        # leere Zeilen/Spalten am Ende abschneiden
        while rows and not any(rows[-1]):
            rows.pop()
        last_col = max((max((i for i, v in enumerate(r) if v), default=-1) for r in rows), default=-1)
        with open(filename, 'w', newline='', encoding='utf-8-sig') as fh:
            writer = csv.writer(fh, delimiter=delimiter, quoting=csv.QUOTE_ALL)
            for r in rows:
                writer.writerow(r[:last_col + 1])

    def _read_ods(self, filename, select=True):
        from odfdo import Document as OdfdoDocument
        import traceback

        start = time.perf_counter()
        step = time.perf_counter()
        try:
            doc = OdfdoDocument(filename)
        except Exception as e:
            msg = f'Failed to load document for file {filename}'
            logger.error('Book._read_ods: %s: %s', msg, e)
            wx.MessageBox(f'{msg}\n\n{e}', 'Error', wx.OK | wx.ICON_ERROR)
            return False
        logger.info('Book._read_ods OdfdoDocument: %.1f ms', _elapsed_ms(step))

        self.colour_map = dict()
        self.height_factor = wx.GetDisplayPPI().height / 72

        def _hex_to_wx_colour(hex_str):
            """Convert '#rrggbb' to wx.Colour."""
            if not hex_str or hex_str in ('transparent', 'none'):
                return None
            h = hex_str.lstrip('#')
            if len(h) == 6:
                return wx.Colour(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
            return None

        def _cm_to_px(val_str):
            """Convert '2.5cm', '25.4mm' or '72pt' to pixels."""
            dpi = wx.GetDisplayPPI().x
            if not val_str:
                return 0
            if val_str.endswith('cm'):
                return int(float(val_str[:-2]) / 2.54 * dpi)
            if val_str.endswith('mm'):
                return int(float(val_str[:-2]) / 25.4 * dpi)
            if val_str.endswith('in'):
                return int(float(val_str[:-2]) * dpi)
            if val_str.endswith('pt'):
                return int(float(val_str[:-2]) / 72 * dpi)
            return 0

        def _parse_border(border_str):
            """'1.76pt solid #000000' → (XLBOOK_LINE_STYLE_*, wx.Colour) or (None, None)."""
            if not border_str or border_str == 'none':
                return None, None
            parts = border_str.split()
            if len(parts) < 2:
                return None, None
            try:
                width_pt = float(parts[0].replace('pt', ''))
            except ValueError:
                width_pt = 0.5
            style_str = parts[1] if len(parts) > 1 else 'solid'
            color_str = parts[2] if len(parts) > 2 else None
            if style_str == 'double':
                line_style = XLBOOK_LINE_STYLE_DOUBLE
            elif width_pt >= 1.5:
                line_style = XLBOOK_LINE_STYLE_THICK
            elif width_pt >= 0.9:
                line_style = XLBOOK_LINE_STYLE_MEDIUM
            elif style_str == 'dashed':
                line_style = XLBOOK_LINE_STYLE_DASHED
            elif style_str == 'dotted':
                line_style = XLBOOK_LINE_STYLE_DOTTED
            else:
                line_style = XLBOOK_LINE_STYLE_THIN
            colour = _hex_to_wx_colour(color_str) if color_str else None
            return line_style, colour

        align_h_map = {
            'start': wx.ALIGN_LEFT,
            'left': wx.ALIGN_LEFT,
            'center': wx.ALIGN_CENTRE,
            'end': wx.ALIGN_RIGHT,
            'right': wx.ALIGN_RIGHT,
        }
        align_v_map = {
            'top': wx.ALIGN_TOP,
            'middle': wx.ALIGN_CENTER,
            'bottom': wx.ALIGN_BOTTOM,
            'automatic': wx.ALIGN_BOTTOM,
        }
        border_sides = {
            'fo:border-top': XLBOOK_BORDER_TOP,
            'fo:border-bottom': XLBOOK_BORDER_BOTTOM,
            'fo:border-left': XLBOOK_BORDER_LEFT,
            'fo:border-right': XLBOOK_BORDER_RIGHT,
        }

        _CP_DEFAULTS = {
            'fo:background-color': ('#ffffff', 'transparent'),
            'fo:border': ('none',),
            'fo:border-top': ('none',),
            'fo:border-bottom': ('none',),
            'fo:border-left': ('none',),
            'fo:border-right': ('none',),
            'style:diagonal-bl-tr': ('none',),
            'style:diagonal-tl-br': ('none',),
            'style:vertical-align': ('automatic', 'bottom'),
            'fo:text-align': ('start', 'automatic'),
        }
        _CP_IGNORED = {
            'style:cell-protect', 'style:print-content',
            'style:glyph-orientation-vertical', 'style:text-align-source',
            'style:repeat-content', 'fo:wrap-option', 'style:direction',
            'fo:padding', 'style:rotation-angle', 'style:rotation-align',
            'style:shrink-to-fit', 'loext:vertical-justify',
        }
        _TP_DEFAULTS = {
            'fo:color': ('#000000',),
            'fo:font-weight': ('normal',),
            'fo:font-style': ('normal',),
            'fo:font-size': ('10pt',),
            'style:text-underline-style': ('none',),
            'style:text-line-through-style': ('none',),
            'style:text-line-through-type': ('none',),
            'fo:text-shadow': ('none',),
            'style:text-outline': ('false',),
        }
        _TP_IGNORED = {
            'style:font-name-asian', 'style:language-asian', 'style:country-asian',
            'style:font-name-complex', 'style:language-complex', 'style:country-complex',
            'fo:language', 'fo:country',
            'style:font-size-asian', 'style:font-style-asian', 'style:font-weight-asian',
            'style:font-size-complex', 'style:font-style-complex', 'style:font-weight-complex',
            'style:border-line-width-left', 'style:border-line-width-right',
            'style:border-line-width-top', 'style:border-line-width-bottom',
        }

        first_new_page = self.GetPageCount()

        def _is_meaningful(attrs, defaults, ignored):
            for k, v in attrs.items():
                if k in ignored:
                    continue
                if k in defaults and v in defaults[k]:
                    continue
                return True
            return False

        try:
            sheets = doc.body.get_sheets()
        except Exception as e:
            msg = f'Failed to parse sheets for file {filename}'
            logger.error('Book._read_ods: %s: %s', msg, e)
            wx.MessageBox(f'{msg}\n\n{e}', 'Error', wx.OK | wx.ICON_ERROR)
            return False

        for sheet_idx in range(len(sheets)):
            sheet_start = time.perf_counter()
            ods_sheet = doc.body.get_sheet(sheet_idx)
            new_sheet = Sheet(parent=self, xlgrid_style=self.xlstyle)
            table = new_sheet.GetTable()
            table._suppress_change_events = True
            
            style_attr_cache = {}

            # Rows and cells
            cells_start = time.perf_counter()
            row_idx = 0
            processed_cells = 0
            created_cells = 0
            merged_count = 0
            for row_elem in ods_sheet._get_rows():
                if row_idx % 500 == 0:
                    wx.YieldIfNeeded()
                row_repeat = row_elem.repeated or 1
                # Skip large repeated empty rows at end of sheet
                if row_repeat > 100:
                    row_idx += row_repeat
                    continue

                # Row height
                row_st = doc.get_style('table-row', row_elem.style)
                if row_st:
                    rp = row_st.get_element('style:table-row-properties')
                    if rp:
                        rh_str = rp.attributes.get('style:row-height')
                        if rh_str:
                            px = _cm_to_px(rh_str)
                            if row_idx < new_sheet.GetNumberRows():
                                new_sheet.SetRowSize(row_idx, int(px * self.height_factor))

                col_idx = 0
                for cell in row_elem._get_cells():
                    processed_cells += 1
                    repeat = cell.repeated or 1
                    # Skip covered cells (part of a merged range)
                    if cell.tag == 'table:covered-table-cell':
                        col_idx += repeat
                        continue
                    value = cell.value
                    val_type = cell.type

                    # Date handling
                    if val_type == 'date' and value is None:
                        date_str = cell.get_attribute('office:date-value')
                        if date_str:
                            try:
                                import datetime as _dt
                                d = _dt.date.fromisoformat(date_str[:10])
                                value = wx.pydate2wxdate(d)
                            except (ValueError, AttributeError):
                                value = cell.string_value
                    elif val_type == 'date' and value is not None:
                        import datetime as _dt
                        if isinstance(value, (_dt.date, _dt.datetime)):
                            value = wx.pydate2wxdate(value)

                    # Only treat as styled if there are meaningful (non-default) attributes
                    has_style = False
                    style_name = cell.style
                    cached_attr = None
                    
                    if style_name:
                        if style_name in style_attr_cache:
                            cached_attr = style_attr_cache[style_name]
                            has_style = cached_attr is not None
                        else:
                            # Get style properties (skip default style None)
                            cp_attrs = {}
                            tp_attrs = {}
                            pp_attrs = {}
                            st = doc.get_style('table-cell', style_name)
                            cp = st.get_element('style:table-cell-properties') if st else None
                            tp = st.get_element('style:text-properties') if st else None
                            pp = st.get_element('style:paragraph-properties') if st else None
                            cp_attrs = cp.attributes if cp else {}
                            tp_attrs = tp.attributes if tp else {}
                            pp_attrs = pp.attributes if pp else {}

                            if _is_meaningful(cp_attrs, _CP_DEFAULTS, _CP_IGNORED) or \
                               _is_meaningful(tp_attrs, _TP_DEFAULTS, _TP_IGNORED):
                                
                                has_style = True
                                # Use a temporary attribute for parsing to avoid creating many native objects
                                temp_attr = XLCellAttr()

                                # Background colour
                                bg = cp_attrs.get('fo:background-color')
                                if bg and bg not in ('transparent', 'none'):
                                    c = _hex_to_wx_colour(bg)
                                    if c:
                                        temp_attr.SetBackgroundColour(c)

                                # Borders (individual sides)
                                for attr_key, border_side in border_sides.items():
                                    border_val = cp_attrs.get(attr_key)
                                    if not border_val or border_val == 'none':
                                        # Check shorthand 'fo:border'
                                        border_val = cp_attrs.get('fo:border')
                                    line_style, colour = _parse_border(border_val)
                                    if line_style:
                                        temp_attr.SetBorder(border_side, line_style, colour)

                                # Diagonal borders
                                diag_bl_tr = cp_attrs.get('style:diagonal-bl-tr')
                                if diag_bl_tr and diag_bl_tr != 'none':
                                    line_style, colour = _parse_border(diag_bl_tr)
                                    if line_style:
                                        temp_attr.SetBorder(XLBOOK_BORDER_DIAG_UP, line_style, colour)
                                diag_tl_br = cp_attrs.get('style:diagonal-tl-br')
                                if diag_tl_br and diag_tl_br != 'none':
                                    line_style, colour = _parse_border(diag_tl_br)
                                    if line_style:
                                        temp_attr.SetBorder(XLBOOK_BORDER_DIAG_DOWN, line_style, colour)

                                # Font
                                fontname = tp_attrs.get('style:font-name') or ''
                                fontsize_str = tp_attrs.get('fo:font-size') or ''
                                bold = tp_attrs.get('fo:font-weight') == 'bold'
                                italic = tp_attrs.get('fo:font-style') == 'italic'
                                underline = tp_attrs.get('style:text-underline-style') not in (None, 'none')
                                strike = tp_attrs.get('style:text-line-through-style') not in (None, 'none')
                                try:
                                    fontsize = int(float(fontsize_str.replace('pt', ''))) if fontsize_str else 0
                                except ValueError:
                                    fontsize = 0
                                if fontname or fontsize or bold or italic or underline or strike:
                                    fnt = wx.Font(
                                        fontsize if fontsize else 10,
                                        wx.FONTFAMILY_DEFAULT,
                                        wx.FONTSTYLE_ITALIC if italic else wx.FONTSTYLE_NORMAL,
                                        wx.FONTWEIGHT_BOLD if bold else wx.FONTWEIGHT_NORMAL,
                                        underline,
                                        fontname
                                    )
                                    fnt.SetStrikethrough(strike)
                                    temp_attr.SetFont(fnt)

                                # Text colour
                                color = tp_attrs.get('fo:color')
                                if color:
                                    c = _hex_to_wx_colour(color)
                                    if c:
                                        temp_attr.SetTextColour(c)

                                # Alignment
                                halign_str = pp_attrs.get('fo:text-align') or cp_attrs.get('fo:text-align', '')
                                valign_str = cp_attrs.get('style:vertical-align', 'automatic')
                                halign = align_h_map.get(halign_str, wx.ALIGN_INVALID)
                                valign = align_v_map.get(valign_str, wx.ALIGN_BOTTOM)
                                temp_attr.SetAlignment(halign, valign)
                                temp_attr.align_h = halign
                                temp_attr.align_v = valign
                                
                                cached_attr = temp_attr
                                style_attr_cache[style_name] = cached_attr
                            else:
                                style_attr_cache[style_name] = None

                    if value is not None or has_style:
                        created_cells += 1
                        new_sheet.AddCell(row_idx, col_idx)
                        new_cell: XLCell = new_sheet.GetCell(row_idx, col_idx)

                        if has_style and cached_attr:
                            # Pool the attribute
                            new_cell.attr = cached_attr.copy()
                            new_sheet.GetTable().InternAttr(row_idx, col_idx)

                        if value is not None:
                            new_sheet.SetValueAutoType(row_idx, col_idx, value)
                            if val_type == 'date':
                                new_cell.format_type = XLBOOK_FORMAT_DATE

                    # Merged cells (cell spanning)
                    col_span = int(cell.get_attribute('table:number-columns-spanned') or 1)
                    row_span = int(cell.get_attribute('table:number-rows-spanned') or 1)
                    if col_span > 1 or row_span > 1:
                        if col_idx < new_sheet.GetNumberCols() and row_idx < new_sheet.GetNumberRows():
                            new_sheet.SetCellSize(row_idx, col_idx, row_span, col_span)
                            new_sheet.merged_cells[(row_idx, col_idx)] = (row_span, col_span)
                            merged_count += 1

                    col_idx += repeat
                row_idx += row_repeat
            logger.info(
                'Book._read_ods sheet "%s" cells: %.1f ms, processed=%s, created=%s, merged=%s, rows=%s, cols=%s',
                ods_sheet.name,
                _elapsed_ms(cells_start),
                processed_cells,
                created_cells,
                merged_count,
                new_sheet.GetNumberRows(),
                new_sheet.GetNumberCols()
            )

            # Column widths (after cells are loaded so GetNumberCols() > 0)
            widths_start = time.perf_counter()
            col_width_count = 0
            col_idx = 0
            for col_elem in ods_sheet._get_columns():
                st = doc.get_style('table-column', col_elem.style)
                repeat = col_elem.repeated or 1
                if st:
                    cp = st.get_element('style:table-column-properties')
                    if cp:
                        w_str = cp.attributes.get('style:column-width')
                        if w_str:
                            px = _cm_to_px(w_str)
                            for _ in range(repeat):
                                if col_idx < new_sheet.GetNumberCols():
                                    new_sheet.SetColSize(col_idx, px)
                                    col_width_count += 1
                                col_idx += 1
                            continue
                col_idx += repeat
            logger.info('Book._read_ods sheet "%s" column widths: %.1f ms, count=%s', ods_sheet.name, _elapsed_ms(widths_start), col_width_count)

            append_start = time.perf_counter()
            table._suppress_change_events = False
            self.append_sheet(new_sheet, ods_sheet.name, select=select)
            logger.info('Book._read_ods append_sheet "%s": %.1f ms', ods_sheet.name, _elapsed_ms(append_start))
            logger.info('Book._read_ods sheet "%s" done: %.1f ms', ods_sheet.name, _elapsed_ms(sheet_start))

        if sheets and select and first_new_page != wx.NOT_FOUND:
            self.SetSelection(first_new_page)

        # ODS settings.xml: Active cell / View settings
        try:
            settings_part = doc.get_part('settings.xml')
            if settings_part:
                # We need to find the CursorPositionX/Y for each sheet
                # odfdo doesn't have a high-level API for this yet, so we use XPath or manual traversal
                from lxml import etree
                from io import BytesIO
                # settings_part might be a bytes object or an odfdo Part object
                data = settings_part
                if hasattr(data, 'get_content'):
                    data = data.get_content()
                elif hasattr(data, 'content'):
                    data = data.content
                elif hasattr(data, 'serialize'):
                    data = data.serialize()
                root = etree.parse(BytesIO(data)).getroot()
                namespaces = {'config': 'urn:oasis:names:tc:opendocument:xmlns:config:1.0'}
                # Find all table view settings
                view_settings = root.xpath("//config:config-item-map-named[@config:name='Tables']/config:config-item-map-entry",
                                           namespaces=namespaces)

                # Active sheet
                active_table = root.xpath("//config:config-item[@config:name='ActiveTable']/text()", namespaces=namespaces)
                if active_table:
                    active_name = active_table[0]
                    for idx in range(first_new_page, self.GetPageCount()):
                        if self.GetPageText(idx) == active_name:
                            self.SetSelection(idx)
                            # Ensure the grid page is actually updated/shown
                            # so SelectBlock works later
                            wx.YieldIfNeeded()
                            grid = self.GetPage(idx)
                            if grid:
                                grid.SetFocus()
                            break

                for entry in view_settings:
                    sheet_name = entry.get('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}name')
                    # Find this sheet in our book
                    for idx in range(first_new_page, self.GetPageCount()):
                        if self.GetPageText(idx) == sheet_name:
                            grid_sheet = self.GetPage(idx)
                            pos_x = entry.xpath("config:config-item[@config:name='CursorPositionX']/text()",
                                                namespaces={'config': 'urn:oasis:names:tc:opendocument:xmlns:config:1.0'})
                            pos_y = entry.xpath("config:config-item[@config:name='CursorPositionY']/text()",
                                                namespaces={'config': 'urn:oasis:names:tc:opendocument:xmlns:config:1.0'})
                            if pos_x and pos_y:
                                try:
                                    r_cursor = int(pos_y[0])
                                    c_cursor = int(pos_x[0])
                                    if 0 <= r_cursor < grid_sheet.GetNumberRows() and 0 <= c_cursor < grid_sheet.GetNumberCols():
                                        grid_sheet.SetGridCursor(r_cursor, c_cursor)
                                        grid_sheet.MakeCellVisible(r_cursor, c_cursor)
                                        # Scroll slightly more if at the top to avoid header overlap
                                        try:
                                            row_to_show = min(grid_sheet.GetNumberRows() - 1, r_cursor + 3)
                                            grid_sheet.MakeCellVisible(row_to_show, c_cursor)
                                            grid_sheet.MakeCellVisible(r_cursor, c_cursor)
                                        except:
                                            pass
                                except Exception as e:
                                    logger.error("Error setting ODS grid cursor for sheet %s: %s", sheet_name, e)

                            # Selection Ranges
                            selection_left = entry.xpath("config:config-item[@config:name='SelectionLeft']/text()",
                                                         namespaces={'config': 'urn:oasis:names:tc:opendocument:xmlns:config:1.0'})
                            selection_top = entry.xpath("config:config-item[@config:name='SelectionTop']/text()",
                                                        namespaces={'config': 'urn:oasis:names:tc:opendocument:xmlns:config:1.0'})
                            selection_right = entry.xpath("config:config-item[@config:name='SelectionRight']/text()",
                                                          namespaces={'config': 'urn:oasis:names:tc:opendocument:xmlns:config:1.0'})
                            selection_bottom = entry.xpath("config:config-item[@config:name='SelectionBottom']/text()",
                                                           namespaces={'config': 'urn:oasis:names:tc:opendocument:xmlns:config:1.0'})
                            if selection_left and selection_top and selection_right and selection_bottom:
                                try:
                                    r1, c1, r2, c2 = int(selection_top[0]), int(selection_left[0]), int(selection_bottom[0]), int(selection_right[0])
                                    # Basic bounds check
                                    max_rows = grid_sheet.GetNumberRows()
                                    max_cols = grid_sheet.GetNumberCols()
                                    if 0 <= r1 < max_rows and 0 <= c1 < max_cols and \
                                       0 <= r2 < max_rows and 0 <= c2 < max_cols:
                                        # Only select if it's not just the active cell
                                        cursor_r = grid_sheet.GetGridCursorRow()
                                        cursor_c = grid_sheet.GetGridCursorCol()
                                        if not (r1 == r2 == cursor_r and c1 == c2 == cursor_c):
                                            grid_sheet.SelectBlock(r1, c1, r2, c2, addToSelected=True)
                                            # Ensure visual update
                                            grid_sheet.ForceRefresh()
                                except Exception as e:
                                    logger.error("Error setting ODS selection for sheet %s: %s", sheet_name, e)
                            break
        except Exception as e:
            logger.warning("Could not read ODS settings.xml for cursor positions: %s", e)

        logger.info('Book._read_ods done: %.1f ms, sheets=%s', _elapsed_ms(start), len(sheets))
        return True

    def _save_ods(self, filename):
        from odfdo import Document as OdfdoDocument
        from odfdo.style import Style
        from odfdo.table import Table, Row, Cell, Column
        from odfdo.element import Element

        def _wx_colour_to_hex(colour):
            return colour.GetAsString(wx.C2S_HTML_SYNTAX)

        def _px_to_cm(px):
            dpi = wx.GetDisplayPPI().x
            return f'{px / dpi * 2.54:.3f}cm'

        def _border_str(xlbook_cell, side_const):
            """Convert xlbook border to ODF border string '0.74pt solid #rrggbb'."""
            if not xlbook_cell.attr.HasBorder(side_const):
                return None
            line_style, colour = xlbook_cell.attr.GetBorder(side_const)
            line_map = {
                XLBOOK_LINE_STYLE_THIN: '0.74pt solid',
                XLBOOK_LINE_STYLE_MEDIUM: '1.06pt solid',
                XLBOOK_LINE_STYLE_THICK: '1.76pt solid',
                XLBOOK_LINE_STYLE_DASHED: '0.74pt dashed',
                XLBOOK_LINE_STYLE_DOTTED: '0.74pt dotted',
                XLBOOK_LINE_STYLE_DOUBLE: '0.74pt double',
                XLBOOK_LINE_STYLE_HAIR: '0.05pt solid',
                XLBOOK_LINE_STYLE_MEDIUM_DASHED: '1.06pt dashed',
                XLBOOK_LINE_STYLE_THIN_DASH_DOTTED: '0.74pt dashed',
                XLBOOK_LINE_STYLE_MEDIUM_DASH_DOTTED: '1.06pt dashed',
                XLBOOK_LINE_STYLE_THIN_DASH_DOT_DOTTED: '0.74pt dashed',
                XLBOOK_LINE_STYLE_MEDIUM_DASH_DOT_DOTTED: '1.06pt dashed',
                XLBOOK_LINE_STYLE_SLANTED_MEDIUM_DASH_DOTTED: '1.06pt dashed',
            }
            base = line_map.get(line_style, '0.74pt solid')
            if colour and colour.IsOk():
                return f'{base} {_wx_colour_to_hex(colour)}'
            return f'{base} #000000'

        doc = OdfdoDocument('spreadsheet')
        # Remove default empty sheet
        for s in doc.body.get_sheets():
            s.delete()

        font_face_cache = set()

        def _ensure_font_face(font_name):
            """Insert a style:font-face declaration if not already present."""
            if not font_name or font_name in font_face_cache:
                return
            from odfdo.element import Element
            e = Element.from_tag('style:font-face')
            e.set_attribute('style:name', font_name)
            e.set_attribute('svg:font-family', font_name)
            doc.insert_style(e)
            font_face_cache.add(font_name)

        style_cache = {}
        style_counter = [0]

        align_h_map = {
            wx.ALIGN_LEFT: 'start', wx.ALIGN_CENTRE: 'center',
            wx.ALIGN_RIGHT: 'end', wx.ALIGN_INVALID: 'start'
        }
        align_v_map = {
            wx.ALIGN_TOP: 'top', wx.ALIGN_CENTER: 'middle',
            wx.ALIGN_BOTTOM: 'bottom', wx.ALIGN_INVALID: 'automatic'
        }
        border_sides_out = [
            (XLBOOK_BORDER_TOP, 'border_top'),
            (XLBOOK_BORDER_BOTTOM, 'border_bottom'),
            (XLBOOK_BORDER_LEFT, 'border_left'),
            (XLBOOK_BORDER_RIGHT, 'border_right'),
        ]
        diag_sides_out = [
            (XLBOOK_BORDER_DIAG_UP, 'diagonal_bl_tr'),
            (XLBOOK_BORDER_DIAG_DOWN, 'diagonal_tl_br'),
        ]

        def _get_or_create_style(wx_attr, xlbook_cell, grid_hal=None, grid_val=None):
            """Return an odfdo Style name for the given wx GridCellAttr, reusing if identical."""
            key_parts = []
            bg = None
            if wx_attr.HasBackgroundColour() and wx_attr.GetBackgroundColour().IsOk():
                bg = _wx_colour_to_hex(wx_attr.GetBackgroundColour())
                key_parts.append(f'bg={bg}')
            fnt_name = fnt_size = fnt_bold = fnt_italic = fnt_underline = fnt_strike = fnt_color = None
            if wx_attr.HasFont():
                fnt = wx_attr.GetFont()
                if fnt is not None and fnt.IsOk():
                    fnt_name = fnt.GetFaceName() or None
                    fnt_size = fnt.GetPointSize()
                    fnt_bold = fnt.GetWeight() == wx.FONTWEIGHT_BOLD
                    fnt_italic = fnt.GetStyle() == wx.FONTSTYLE_ITALIC
                    fnt_underline = fnt.GetUnderlined()
                    fnt_strike = fnt.GetStrikethrough()
                    key_parts.append(f'fn={fnt_name},fs={fnt_size},b={fnt_bold},i={fnt_italic},u={fnt_underline},s={fnt_strike}')
            if wx_attr.HasTextColour() and wx_attr.GetTextColour().IsOk():
                fnt_color = _wx_colour_to_hex(wx_attr.GetTextColour())
                key_parts.append(f'fc={fnt_color}')
            hal = grid_hal if grid_hal not in (None, wx.ALIGN_INVALID) else None
            val = grid_val if grid_val not in (None, wx.ALIGN_INVALID) else None
            if hal is not None or val is not None:
                key_parts.append(f'ha={hal},va={val}')
            # Borders
            border_strs = {}
            if xlbook_cell:
                for side_const, prop_name in border_sides_out:
                    bs = _border_str(xlbook_cell, side_const)
                    if bs:
                        border_strs[prop_name] = bs
                        key_parts.append(f'{prop_name}={bs}')
                for side_const, prop_name in diag_sides_out:
                    bs = _border_str(xlbook_cell, side_const)
                    if bs:
                        border_strs[prop_name] = bs
                        key_parts.append(f'{prop_name}={bs}')
            key = '|'.join(key_parts)
            if key in style_cache:
                return style_cache[key]

            style_counter[0] += 1
            sname = f'xlbook{style_counter[0]}'
            s = Style(name=sname, family='table-cell')

            # Table-cell properties
            tcp_kwargs = {}
            if bg:
                tcp_kwargs['background_color'] = bg
            if val is not None:
                tcp_kwargs['vertical_align'] = align_v_map.get(val, 'automatic')
            for prop_name, bs in border_strs.items():
                tcp_kwargs[prop_name] = bs
            if tcp_kwargs:
                s.set_properties(area='table-cell', **tcp_kwargs)

            # Text properties
            tp_kwargs = {}
            if fnt_name:
                _ensure_font_face(fnt_name)
                tp_kwargs['font_name'] = fnt_name
            if fnt_size:
                tp_kwargs['font_size'] = f'{fnt_size}pt'
            if fnt_bold:
                tp_kwargs['font_weight'] = 'bold'
            if fnt_italic:
                tp_kwargs['font_style'] = 'italic'
            if fnt_underline:
                tp_kwargs['text_underline_style'] = 'solid'
            if fnt_strike:
                tp_kwargs['text_line_through_style'] = 'solid'
            if fnt_color:
                tp_kwargs['color'] = fnt_color
            if tp_kwargs:
                s.set_properties(area='text', **tp_kwargs)

            # Paragraph properties (fo:text-align belongs here in ODF)
            if hal is not None:
                s.set_properties(area='paragraph', text_align=align_h_map.get(hal, 'start'))

            doc.insert_style(s, automatic=True)
            style_cache[key] = sname
            return sname

        for idx in range(self.GetPageCount()):
            gridsheet = self.GetPage(idx)
            grid_data = gridsheet.GetTable()
            pagetext = self.GetPageText(idx)
            ods_sheet = Table(name=pagetext)
            doc.body.append(ods_sheet)

            # Column widths
            for col in range(gridsheet.GetNumberCols()):
                col_cm = _px_to_cm(gridsheet.GetColSize(col))
                cs = Style(name=f'co_{idx}_{col}', family='table-column')
                cs.set_properties(area='table-column', column_width=col_cm, break_before='auto')
                doc.insert_style(cs, automatic=True)
                ods_sheet.append(Column(style=f'co_{idx}_{col}'))

            for row in range(gridsheet.GetNumberRows()):
                row_cm = _px_to_cm(gridsheet.GetRowSize(row))
                rs = Style(name=f'ro_{idx}_{row}', family='table-row')
                rs.set_properties(area='table-row', row_height=row_cm, break_before='auto')
                doc.insert_style(rs, automatic=True)
                ods_row = Row(style=f'ro_{idx}_{row}')

                col = 0
                while col < gridsheet.GetNumberCols():
                    # Check if this cell is covered by a span from another cell
                    cell_nr, cell_nc, _cell_kind = gridsheet.GetCellSize(row, col)
                    if cell_nr < 0 or cell_nc < 0:
                        # This cell is covered – emit a covered-table-cell
                        tc = Element.from_tag('table:covered-table-cell')
                        ods_row.append(tc)
                        col += 1
                        continue

                    xlbook_cell = grid_data.GetCell(row, col)
                    value = xlbook_cell.value
                    cell_type = xlbook_cell.type
                    wx_attr = grid_data.GetAttr(row, col, wx.grid.GridCellAttr.Any)
                    try:
                        grid_hal, grid_val = _get_grid_attr_alignment(wx_attr)
                        sname = _get_or_create_style(wx_attr, xlbook_cell, grid_hal, grid_val)
                    finally:
                        wx_attr.DecRef()

                    if cell_type == XLBOOK_CELL_DATE and isinstance(value, wx.DateTime) and value.IsValid():
                        import datetime
                        dt = wx.wxdate2pydate(value)
                        tc = Cell(style=sname, cell_type='date', value=dt)
                    elif cell_type == XLBOOK_CELL_BOOLEAN:
                        tc = Cell(style=sname, cell_type='boolean', value=bool(value))
                    elif cell_type == XLBOOK_CELL_NUMBER:
                        tc = Cell(style=sname, cell_type='float', value=float(value))
                    elif cell_type == XLBOOK_CELL_TEXT and value != '':
                        tc = Cell(style=sname, cell_type='string', value=str(value))
                    else:
                        tc = Cell(style=sname)

                    # If this cell spans multiple rows/cols, set ODF span attributes
                    if (row, col) in gridsheet.merged_cells:
                        nr, nc = gridsheet.merged_cells[(row, col)]
                        tc.set_attribute('table:number-rows-spanned', str(nr))
                        tc.set_attribute('table:number-columns-spanned', str(nc))

                    ods_row.append(tc)
                    col += 1
                ods_sheet.append(ods_row)

        # Save view settings (active cell) to settings.xml
        try:
            # Create a basic settings.xml structure
            settings_xml = """<?xml version="1.0" encoding="UTF-8"?>
<office:document-settings xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:config="urn:oasis:names:tc:opendocument:xmlns:config:1.0" office:version="1.3">
  <office:settings>
    <config:config-item-set config:name="ooo:view-settings">
      <config:config-item-map-indexed config:name="Views">
        <config:config-item-map-entry>
          <config:config-item-map-named config:name="Tables">
          </config:config-item-map-named>
        </config:config-item-map-entry>
      </config:config-item-map-indexed>
    </config:config-item-set>
  </office:settings>
</office:document-settings>"""
            from lxml import etree
            root = etree.fromstring(settings_xml.encode('utf-8'))
            tables_map = root.xpath("//config:config-item-map-named[@config:name='Tables']",
                                   namespaces={'config': 'urn:oasis:names:tc:opendocument:xmlns:config:1.0'})[0]

            for idx in range(self.GetPageCount()):
                gridsheet = self.GetPage(idx)
                if not gridsheet: continue
                sheet_name = self.GetPageText(idx)
                r = gridsheet.GetGridCursorRow()
                c = gridsheet.GetGridCursorCol()

                entry = etree.SubElement(tables_map, '{urn:oasis:names:tc:opendocument:xmlns:config:1.0}config-item-map-entry')
                entry.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}name', sheet_name)

                cur_x = etree.SubElement(entry, '{urn:oasis:names:tc:opendocument:xmlns:config:1.0}config-item')
                cur_x.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}name', 'CursorPositionX')
                cur_x.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}type', 'int')
                cur_x.text = str(max(0, c))

                cur_y = etree.SubElement(entry, '{urn:oasis:names:tc:opendocument:xmlns:config:1.0}config-item')
                cur_y.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}name', 'CursorPositionY')
                cur_y.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}type', 'int')
                cur_y.text = str(max(0, r))

                try:
                    tl = gridsheet.GetSelectionBlockTopLeft()
                    br = gridsheet.GetSelectionBlockBottomRight()
                except Exception:
                    tl = br = None

                if tl and br and len(tl) > 0 and len(br) > 0:
                    # ODS settings usually store one selection block
                    r1, c1 = tl[0]
                    r2, c2 = br[0]

                    sel_left = etree.SubElement(entry, '{urn:oasis:names:tc:opendocument:xmlns:config:1.0}config-item')
                    sel_left.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}name', 'SelectionLeft')
                    sel_left.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}type', 'int')
                    sel_left.text = str(c1)

                    sel_top = etree.SubElement(entry, '{urn:oasis:names:tc:opendocument:xmlns:config:1.0}config-item')
                    sel_top.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}name', 'SelectionTop')
                    sel_top.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}type', 'int')
                    sel_top.text = str(r1)

                    sel_right = etree.SubElement(entry, '{urn:oasis:names:tc:opendocument:xmlns:config:1.0}config-item')
                    sel_right.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}name', 'SelectionRight')
                    sel_right.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}type', 'int')
                    sel_right.text = str(c2)

                    sel_bottom = etree.SubElement(entry, '{urn:oasis:names:tc:opendocument:xmlns:config:1.0}config-item')
                    sel_bottom.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}name', 'SelectionBottom')
                    sel_bottom.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}type', 'int')
                    sel_bottom.text = str(r2)

            # Set ActiveTable
            active_idx = self.GetSelection()
            if active_idx != wx.NOT_FOUND:
                active_sheet_name = self.GetPageText(active_idx)
                view_item_set = root.xpath("//config:config-item-set[@config:name='ooo:view-settings']",
                                         namespaces={'config': 'urn:oasis:names:tc:opendocument:xmlns:config:1.0'})
                if view_item_set:
                    active_table = etree.SubElement(view_item_set[0], '{urn:oasis:names:tc:opendocument:xmlns:config:1.0}config-item')
                    active_table.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}name', 'ActiveTable')
                    active_table.set('{urn:oasis:names:tc:opendocument:xmlns:config:1.0}type', 'string')
                    active_table.text = active_sheet_name

            doc.set_part('settings.xml', etree.tostring(root, xml_declaration=True, encoding='UTF-8'))

        except Exception as e:
            logger.error("Could not save ODS settings.xml: %s", e)

        doc.save(filename)
        self.set_changed(False)

    def _save_xlsx(self, filename):

        def wx2pyxl_color(colour: wx.Colour):
            return Color(rgb=f'00{colour.GetAsString(wx.C2S_HTML_SYNTAX)[1:]}')

        from openpyxl.styles import Font, Color, PatternFill, Alignment, Border, Side
        from openpyxl.utils.cell import get_column_letter

        wb = openpyxl.Workbook()
        wb.remove(wb.active)
        for idx in range(self.GetPageCount()):
            gridsheet = self.GetPage(idx)
            grid_data = gridsheet.GetTable()
            pagetext = self.GetPageText(idx)
            # Excel-Blattnamen dürfen max. 31 Zeichen lang sein und keines der
            # Zeichen  / \ ? * [ ] :  enthalten.
            _invalid = r'/\?*[]:'
            for _ch in _invalid:
                pagetext = pagetext.replace(_ch, '-')
            pagetext = pagetext[:31]
            ws = wb.create_sheet(title=pagetext)

            # Active cell & Selection
            try:
                r = gridsheet.GetGridCursorRow()
                c = gridsheet.GetGridCursorCol()
                if r >= 0 and c >= 0:
                    ws.sheet_view.selection[0].activeCell = get_column_letter(c + 1) + str(r + 1)

                    blocks = []
                    try:
                        tl = gridsheet.GetSelectionBlockTopLeft()
                        br = gridsheet.GetSelectionBlockBottomRight()
                    except Exception:
                        tl = br = None

                    if tl:
                        for i in range(len(tl)):
                            r1, c1 = tl[i]
                            r2, c2 = br[i]
                            blocks.append(f"{get_column_letter(c1 + 1)}{r1 + 1}:{get_column_letter(c2 + 1)}{r2 + 1}")
                    else:
                        # Single cell selection (the cursor)
                        blocks.append(ws.sheet_view.selection[0].activeCell)

                    ws.sheet_view.selection[0].sqref = " ".join(blocks)
            except Exception as e:
                logger.error("Error saving XLSX selection for sheet %s: %s", pagetext, e)

            for col in range(gridsheet.GetNumberCols()):
                ws.column_dimensions[get_column_letter(col + 1)].width = ch_px(gridsheet.GetColSize(col), unit='px')
            for row in range(gridsheet.GetNumberRows()):
                for col in range(gridsheet.GetNumberCols()):
                    cell = ws.cell(row=row + 1, column=col + 1)

                    attr = grid_data.GetAttr(row, col, wx.grid.GridCellAttr.Any)
                    if attr.HasBackgroundColour():
                        if attr.GetBackgroundColour().IsOk():
                            cell.fill = PatternFill(
                                fgColor=wx2pyxl_color(attr.GetBackgroundColour()),
                                fill_type='solid'
                            )

                    if attr.HasFont():
                        fnt = attr.GetFont()
                        if fnt is not None and fnt.IsOk():
                            txt_colour = attr.GetTextColour() if attr.HasTextColour() else wx.BLACK
                            cell.font = Font(
                                name=fnt.GetFaceName(),
                                size=fnt.GetPointSize(),
                                bold=fnt.GetWeight() == wx.FONTWEIGHT_BOLD,
                                italic=fnt.GetStyle() == wx.FONTSTYLE_ITALIC,
                                underline='single' if fnt.GetUnderlined() else None,
                                strikethrough=fnt.GetStrikethrough(),
                                color=wx2pyxl_color(txt_colour)
                            )

                    align_h_map = {wx.ALIGN_INVALID: None, wx.ALIGN_LEFT: 'left', wx.ALIGN_CENTRE: 'center', wx.ALIGN_RIGHT: 'right'}
                    align_v_map = {wx.ALIGN_INVALID: None, wx.ALIGN_TOP: 'top', wx.ALIGN_CENTER: 'center', wx.ALIGN_BOTTOM: 'bottom'}
                    hal, val = _get_grid_attr_alignment(attr)
                    h_str = align_h_map.get(hal)
                    v_str = align_v_map.get(val)
                    if h_str or v_str:
                        cell.alignment = Alignment(
                            horizontal=h_str,
                            vertical=v_str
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
                    attr.DecRef()

                    cell.number_format = get_xl_format_str_from_dt_format_str(grid_data.GetFormatStr(row, col))
                    cell_type = grid_data.GetType(row, col)
                    if cell_type == XLBOOK_CELL_DATE:
                        val = grid_data.GetValueAsDateTime(row, col)
                        if isinstance(val, wx.DateTime):
                            cell.value = wx.wxdate2pydate(val) if val.IsValid() else None
                        elif isinstance(val, (datetime.datetime, datetime.date, datetime.time)):
                            cell.value = val
                        elif val:
                            cell.value = str(val)
                        else:
                            cell.value = None
                    elif cell_type == XLBOOK_CELL_NUMBER:
                        cell.value = float(grid_data.GetValue(row, col))
                    elif cell_type == XLBOOK_CELL_BOOLEAN:
                        cell.value = bool(grid_data.GetCell(row, col).value)
                    elif cell_type == XLBOOK_CELL_TEXT:
                        cell.value = str(grid_data.GetValue(row, col))

                ws.row_dimensions[row + 1].height = gridsheet.GetRowSize(row) / 1.3  # * self.height_factor * 256
            # Merged cells
            for (r, c), (nr, nc) in gridsheet.merged_cells.items():
                ws.merge_cells(
                    start_row=r + 1, start_column=c + 1,
                    end_row=r + nr, end_column=c + nc
                )
        wb.save(filename)
        self.set_changed(False)

    def set_selection_alignment(self, align_h, align_v):
        grid = self.GetCurrentPage()
        if not grid:
            return
        with self._record_undo(grid, 'Ausrichtung ändern'):
            if grid.IsSelection():
                self._align_cells(grid, align_h, align_v)
            else:
                row = grid.GetGridCursorRow()
                col = grid.GetGridCursorCol()
                self._align_cell(grid, row, col, align_h, align_v)
        grid.Refresh()

    def _align_cell(self, grid, row, col, align_h, align_v):
        grid.GetTable().EnsureOwnAttr(row, col)
        halign, valign = grid.GetCellAlignment(row, col)
        if align_h:
            halign = align_h
        if align_v:
            valign = align_v
        grid.SetCellAlignment(row, col, halign, valign)
        self.set_changed(True)

    def _align_cells(self, grid, halign, valign):
        def _align(r, c):
            self._align_cell(grid, r, c, halign, valign)
        self._walk_selection(grid, _align)

    def set_selection_bold(self):
        grid = self.GetCurrentPage()
        if not grid:
            return
        with self._record_undo(grid, 'Fett'):
            if grid.IsSelection():
                self._make_cells_bold(grid)
            else:
                row = grid.GetGridCursorRow()
                col = grid.GetGridCursorCol()
                self._make_cell_bold(grid, row, col)
        grid.Refresh()

    def _make_cell_bold(self, grid, row, col):
        grid.GetTable().EnsureOwnAttr(row, col)
        fnt = grid.GetCellFont(row, col)
        if fnt.GetWeight() != wx.FONTWEIGHT_BOLD:
            fnt.SetWeight(wx.FONTWEIGHT_BOLD)
        else:
            fnt.SetWeight(wx.FONTWEIGHT_NORMAL)
        grid.SetCellFont(row, col, fnt)
        self.set_changed(True)

    def _make_cells_bold(self, grid):
        self._walk_selection(grid, lambda r, c: self._make_cell_bold(grid, r, c))

    def set_selection_italic(self):
        grid = self.GetCurrentPage()
        if not grid:
            return
        with self._record_undo(grid, 'Kursiv'):
            if grid.IsSelection():
                self._make_cells_italic(grid)
            else:
                row = grid.GetGridCursorRow()
                col = grid.GetGridCursorCol()
                self._make_cell_italic(grid, row, col)
        grid.Refresh()

    def _make_cell_italic(self, grid, row, col):
        grid.GetTable().EnsureOwnAttr(row, col)
        fnt = grid.GetCellFont(row, col)
        if fnt.GetStyle() != wx.FONTSTYLE_ITALIC:
            fnt.SetStyle(wx.FONTSTYLE_ITALIC)
        else:
            fnt.SetStyle(wx.FONTSTYLE_NORMAL)
        grid.SetCellFont(row, col, fnt)
        self.set_changed(True)

    def _make_cells_italic(self, grid):
        self._walk_selection(grid, lambda r, c: self._make_cell_italic(grid, r, c))

    def set_selection_underline(self):
        grid = self.GetCurrentPage()
        if not grid:
            return
        with self._record_undo(grid, 'Unterstrichen'):
            if grid.IsSelection():
                self._make_cells_underlined(grid)
            else:
                row = grid.GetGridCursorRow()
                col = grid.GetGridCursorCol()
                self._make_cell_underlined(grid, row, col)
        grid.Refresh()

    def _make_cell_underlined(self, grid, row, col):
        grid.GetTable().EnsureOwnAttr(row, col)
        fnt = grid.GetCellFont(row, col)
        fnt.SetUnderlined(not fnt.GetUnderlined())
        grid.SetCellFont(row, col, fnt)
        self.set_changed(True)

    def _make_cells_underlined(self, grid):
        self._walk_selection(grid, lambda r, c: self._make_cell_underlined(grid, r, c))

    def set_selection_strikethrough(self):
        grid = self.GetCurrentPage()
        if not grid:
            return
        with self._record_undo(grid, 'Durchgestrichen'):
            if grid.IsSelection():
                self._make_cells_strikethrough(grid)
            else:
                row = grid.GetGridCursorRow()
                col = grid.GetGridCursorCol()
                self._make_cell_strikethrough(grid, row, col)
        grid.Refresh()

    def _make_cell_strikethrough(self, grid, row, col):
        grid.GetTable().EnsureOwnAttr(row, col)
        fnt = grid.GetCellFont(row, col)
        fnt.SetStrikethrough(not fnt.GetStrikethrough())
        grid.SetCellFont(row, col, fnt)
        self.set_changed(True)

    def _make_cells_strikethrough(self, grid):
        self._walk_selection(grid, lambda r, c: self._make_cell_strikethrough(grid, r, c))

    def set_selection_font(self, font, color=wx.BLACK):
        grid = self.GetCurrentPage()
        if not grid:
            return
        with self._record_undo(grid, 'Schrift ändern'):
            if grid.IsSelection():
                self._set_font_cells(grid, font, color)
            else:
                row = grid.GetGridCursorRow()
                col = grid.GetGridCursorCol()
                self._set_font_cell(grid, row, col, font, color)
        grid.Refresh()

    def _set_font_cell(self, grid, row, col, font, color):
        grid.GetTable().EnsureOwnAttr(row, col)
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
        if not grid:
            return
        with self._record_undo(grid, 'Hintergrundfarbe ändern'):
            self._set_selection_colour(grid, grid.SetCellBackgroundColour, color)

    def intern_selection_attrs(self):
        grid = self.GetCurrentPage()
        if not grid:
            return
        table = grid.GetTable()

        def _intern(r, c):
            table.InternAttr(r, c)

        self._walk_selection(grid, _intern)
        grid.Refresh()

    def _selection_coords(self, grid):
        """Ermittelt die von der aktuellen Auswahl betroffenen Koordinaten.

        Spiegelt die Logik von :meth:`_walk_selection` wider (inkl. Cursor-
        Fallback ohne Auswahl) und wird genutzt, um Formatierungsaktionen als
        einen einzelnen Undo-Schritt aufzuzeichnen.
        """
        coords = set()
        cols = grid.GetSelectedCols()
        rows = grid.GetSelectedRows()
        cells = grid.GetSelectedCells()
        block_tl = grid.GetSelectionBlockTopLeft()
        block_br = grid.GetSelectionBlockBottomRight()
        col_cnt = grid.GetNumberCols()
        row_cnt = grid.GetNumberRows()

        if not any([cols, rows, cells, block_tl]):
            coords.add((grid.GetGridCursorRow(), grid.GetGridCursorCol()))
            return coords

        for row in range(row_cnt):
            for col in cols:
                coords.add((row, col))
        for row in rows:
            for col in range(col_cnt):
                coords.add((row, col))
        for row, col in cells:
            coords.add((row, col))
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end + 1):
                for col in range(col_start, col_end + 1):
                    coords.add((row, col))
        return coords

    @contextmanager
    def _record_undo(self, grid, label):
        """Kontextmanager: erfasst vor/nach dem Block einen Schnappschuss der
        Auswahl und legt die Änderung als einen Undo-Schritt auf dem Sheet ab."""
        coords = self._selection_coords(grid)
        table = grid.GetTable()
        before = snapshot_cells(table, coords)
        try:
            yield
        finally:
            mgr = getattr(grid, 'undo_manager', None)
            if mgr is not None and coords:
                after = snapshot_cells(table, coords)
                mgr.push(CellRegionCommand(table, before, after, label=label))

    def _walk_selection(self, grid, func):
        cols = grid.GetSelectedCols()
        rows = grid.GetSelectedRows()
        cells = grid.GetSelectedCells()
        block_tl = grid.GetSelectionBlockTopLeft()
        block_br = grid.GetSelectionBlockBottomRight()
        col_cnt = grid.GetNumberCols()
        row_cnt = grid.GetNumberRows()

        if not any([cols, rows, cells, block_tl]):
            # No selection, use cursor
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            func(row, col)
            return

        # a column
        for row in range(row_cnt):
            for col in cols:
                func(row, col)

        # a row
        for row in rows:
            for col in range(col_cnt):
                func(row, col)

        # single cells
        for row, col in cells:
            func(row, col)

        # blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end + 1):
                for col in range(col_start, col_end + 1):
                    func(row, col)

    def set_selection_text_colour(self, color):
        grid = self.GetCurrentPage()
        if not grid:
            return
        with self._record_undo(grid, 'Textfarbe ändern'):
            self._set_selection_colour(grid, grid.SetCellTextColour, color)

    def set_selection_border(self, border_side, line_style=XLBOOK_LINE_STYLE_THIN, color=wx.BLACK):
        grid = self.GetCurrentPage()
        if not grid:
            return

        def _set_border(r, c):
            grid.GetTable().EnsureOwnAttr(r, c)
            attr = grid.GetOrCreateCellAttr(r, c)
            attr.SetBorder(border_side, line_style, color)
            self.set_changed(True)

        with self._record_undo(grid, 'Rahmen ändern'):
            self._walk_selection(grid, _set_border)
        grid.Refresh()

    def _set_selection_colour(self, grid, func, color):
        if grid.IsSelection():
            self._color_cells(grid, func, color)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self._color_cell(grid, func, row, col, color)
        grid.Refresh()

    def _color_cell(self, grid, func, row, col, color):
        grid.GetTable().EnsureOwnAttr(row, col)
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
