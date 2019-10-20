# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re
from typing import Union, Any

import wx
import wx.grid
# noinspection PyUnresolvedReferences
import xlbook
from wx.lib.agw import aui
from xlrd.formatting import excel_default_palette_b8

from .colourchoice import ColourChoice
from .dialogs import SingleChoiceDialog, LinkColumnsDialog, LCD_LINK_ALL
from .. import ids
from .. import logger
from ..images import get_bitmap


DEFAULT_COLOUR_CHOICES = tuple(repr(item) for item in excel_default_palette_b8)

HEADER_REGEX = dict(
    MG=re.compile(r'(?i)(\AM)?(?(1)((elder)?)).?G(?(1)(ruppe)?|(ruppe)+)\Z'),
    EM=re.compile(r'(?i)\A(E)?(?(1)((inzel)?)).?M(?(1)(elder)?|(elder)+)\Z'),
    Q1=re.compile(r'(?i)\A(1)+?.*?(Q)+.*\Z'),
    Q2=re.compile(r'(?i)\A(2)+?.*?(Q)+.*\Z'),
    Q3=re.compile(r'(?i)\A(3)+?.*?(Q)+.*\Z'),
    Q4=re.compile(r'(?i)\A(4)+?.*?(Q)+.*\Z'),
)

EMPTY_COLUMN_IDX = dict(
    # key: [Spalten-Nr, Spalten-Titel]
    MG=[-1, -1],
    EM=[-1, -1],
    Q1=[-1, -1],
    Q2=[-1, -1],
    Q3=[-1, -1],
    Q4=[-1, -1],
)


def create_toolbar_editxl_font(parent: wx.Window, aui_mgr: aui.AuiManager) -> None:
    tb = aui.AuiToolBar(
        parent=parent,
        id=ids.ID_TB_EDITXL_FONT,
        agwStyle=aui.AUI_TB_OVERFLOW
    )
    tb.SetName('Toolbar_EditXl_Font')

    bg_colour = ColourChoice(
        parent=tb,
        id=ids.ID_BG_COLOUR,
        # choices=palette,
        size=(50, 24),
        name='TB_Background_Colour'
    )
    bg_colour.SetToolTip(wx.ToolTip('Hintergrundfarbe'))
    # bg_colour.SetValue(palette[0])

    font_colour = ColourChoice(
        parent=tb,
        id=ids.ID_TXT_COLOUR,
        # choices=palette,
        size=(50, 24),
        name='TB_Text_Colour'
    )
    font_colour.SetToolTip(wx.ToolTip('Schriftfarbe'))
    # font_colour.SetValue(palette[0])

    tb.AddSimpleTool(
        tool_id=ids.ID_BOLD,
        label='Fett',
        bitmap=get_bitmap('text_bold.png'),
        short_help_string='Fett'
    )
    tb.AddSimpleTool(
        tool_id=ids.ID_ITALIC,
        label='Kursiv',
        bitmap=get_bitmap('text_italic.png'),
        short_help_string='Kursiv'
    )
    tb.AddSimpleTool(
        tool_id=ids.ID_UNDERLINE,
        label='Unterstrichen',
        bitmap=get_bitmap('text_underline.png'),
        short_help_string='Unterstrichen'
    )
    tb.AddSimpleTool(
        tool_id=ids.ID_STRIKETHROUGH,
        label='Durchgestrichen',
        bitmap=get_bitmap('text_strikethrough.png'),
        short_help_string='Durchgestrichen'
    )
    tb.AddSeparator()
    tb.AddControl(control=bg_colour, label="Farbe für Zellenhintergrund")
    tb.AddControl(control=font_colour, label="Schriftfarbe")
    tb.AddSimpleTool(
        tool_id=ids.ID_FONT,
        label='Schriftauswahl',
        bitmap=get_bitmap('font.png'),
        short_help_string='Schriftauswahl'
    )

    tb.Realize()
    aui_mgr.AddPane(
        tb,
        aui.AuiPaneInfo()
        .Name('Pane_EditXl_Font')
        # .Caption('Font & Colour')
        .Top()
        .Row(1)
        .ToolbarPane()
        .Gripper(True)
        .CloseButton(False)
        .Floatable(True)
    )


def create_toolbar_editxl_align(parent: wx.Window, aui_mgr: aui.AuiManager) -> None:
    tb = aui.AuiToolBar(
        parent=parent,
        id=ids.ID_TB_EDITXL_ALIGN,
        agwStyle=aui.AUI_TB_OVERFLOW
    )
    tb.SetName('Toolbar_EditXl_Align')

    tb.AddSimpleTool(
        tool_id=ids.ID_ALIGN_LEFT,
        label='Linksbündig',
        bitmap=get_bitmap('text_align_left.png'),
        short_help_string='Linksbündig'
    )
    tb.AddSimpleTool(
        tool_id=ids.ID_ALIGN_HCENTER,
        label='Horizontal zentrieren',
        bitmap=get_bitmap('text_align_center.png'),
        short_help_string='Horizontal zentrieren'
    )
    tb.AddSimpleTool(
        tool_id=ids.ID_ALIGN_RIGHT,
        label='Rechtsbündig',
        bitmap=get_bitmap('text_align_right.png'),
        short_help_string='Rechtsbündig'
    )
    tb.AddSeparator()
    tb.AddSimpleTool(
        tool_id=ids.ID_ALIGN_TOP,
        label='Oben',
        bitmap=get_bitmap('align_above.png'),
        short_help_string='Oben'
    )
    tb.AddSimpleTool(
        tool_id=ids.ID_ALIGN_VCENTER,
        label='Vertikal zentrieren',
        bitmap=get_bitmap('align_middle.png'),
        short_help_string='Vertikal zentrieren'
    )
    tb.AddSimpleTool(
        tool_id=ids.ID_ALIGN_BOTTOM,
        label='Unten',
        bitmap=get_bitmap('align_below.png'),
        short_help_string='Unten'
    )

    tb.Realize()
    aui_mgr.AddPane(
        tb,
        aui.AuiPaneInfo()
        .Name('Pane_EditXl_Align')
        # .Caption('Text Alignment')
        .Top().Row(1)
        .ToolbarPane()
        .Gripper(True)
        .CloseButton(False)
        .Floatable(True)
    )


class XlMgNotFound(Exception):
    def __init__(self, mg: int, em: int) -> None:
        self.MG = mg
        self.EM = em

    def __str__(self) -> str:
        return f'Gruppe {self.MG:04} wurde nicht in der Tabelle gefunden.'

    def __repr__(self) -> str:
        return self.__str__()


class XlEmNotFound(Exception):
    def __init__(self, mg: int, em: int) -> None:
        self.MG = mg
        self.EM = em

    def __str__(self) -> str:
        return f'Melder {self.MG:04}/{self.EM:02} wurde nicht in der Tabelle gefunden.'

    def __repr__(self) -> str:
        return self.__str__()


class ServiceFileCtrl(wx.Window):
    def __init__(self, parent: wx.Window) -> None:
        super().__init__(parent=parent, id=ids.ID_XLBOOK, name='xlBook')
        self.default_sheet = None
        self._book = xlbook.Book(self)
        szr = wx.BoxSizer()
        szr.Add(self._book, 1, wx.EXPAND)
        self.SetSizer(szr)
        self.col_idx = EMPTY_COLUMN_IDX.copy()
        toplevel = parent.GetTopLevelParent()
        aui_mgr = aui.GetManager(parent)

        create_toolbar_editxl_font(toplevel, aui_mgr)
        create_toolbar_editxl_align(toplevel, aui_mgr)

        self.gui_mg_colour = toplevel.FindWindowByName('ServiceMGColor')
        self.gui_txt_colour = toplevel.FindWindowByName('TB_Text_Colour')
        self.gui_bg_colour = toplevel.FindWindowByName('TB_Background_Colour')

        aui_mgr.Bind(wx.EVT_TOOL, self.on_align_top, id=ids.ID_ALIGN_TOP)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_align_v_center, id=ids.ID_ALIGN_VCENTER)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_align_bottom, id=ids.ID_ALIGN_BOTTOM)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_align_left, id=ids.ID_ALIGN_LEFT)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_align_center, id=ids.ID_ALIGN_HCENTER)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_align_right, id=ids.ID_ALIGN_RIGHT)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_bold, id=ids.ID_BOLD)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_italic, id=ids.ID_ITALIC)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_underline, id=ids.ID_UNDERLINE)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_strikethrough, id=ids.ID_STRIKETHROUGH)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_font, id=ids.ID_FONT)
        aui_mgr.Bind(wx.EVT_COMBOBOX, self.on_text_colour, id=ids.ID_TXT_COLOUR)
        aui_mgr.Bind(wx.EVT_COMBOBOX, self.on_background_colour, id=ids.ID_BG_COLOUR)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_colourize_rows, id=ids.ID_COLOURIZE_MG)
        self._book.Bind(xlbook.EVT_XLBOOK_TAB_RIGHT_UP, self.on_tab_popup_menu)
        self.Bind(xlbook.EVT_XLBOOK_LOADED, self.on_servicefile_loaded)
        self.Bind(xlbook.EVT_XLBOOK_CREATED, self.on_servicefile_loaded)
        self.Bind(xlbook.EVT_XLBOOK_CELL_SELECTED, self.on_select_cell)
        self._book.Bind(xlbook.EVT_XLBOOK_COL_DELETED, self.on_column_deleted)
        self.Bind(xlbook.EVT_XLBOOK_COL_DELETED, self.on_column_deleted)
        toplevel.Bind(xlbook.EVT_XLBOOK_COL_DELETED, self.on_column_deleted)
        self.Bind(xlbook.EVT_XLBOOK_COL_INSERTED, self.on_column_inserted)

    def on_align_left(self, _: wx.Event) -> None:
        self._book.set_selection_alignment(wx.ALIGN_INVALID, None)

    def on_align_center(self, _: wx.Event) -> None:
        self._book.set_selection_alignment(wx.ALIGN_CENTER, None)

    def on_align_right(self, _: wx.Event) -> None:
        self._book.set_selection_alignment(wx.ALIGN_RIGHT, None)

    def on_align_top(self, _: wx.Event) -> None:
        self._book.set_selection_alignment(None, wx.ALIGN_INVALID)

    def on_align_v_center(self, _: wx.Event) -> None:
        self._book.set_selection_alignment(None, wx.ALIGN_CENTER)

    def on_align_bottom(self, _: wx.Event) -> None:
        self._book.set_selection_alignment(None, wx.ALIGN_BOTTOM)

    def on_bold(self, _: wx.Event) -> None:
        self._book.set_selection_bold()

    def on_italic(self, _: wx.Event) -> None:
        self._book.set_selection_italic()

    def on_underline(self, _: wx.Event) -> None:
        self._book.set_selection_underline()

    def on_strikethrough(self, _: wx.Event) -> None:
        self._book.set_selection_strikethrough()

    def on_background_colour(self, event: wx.Event) -> None:
        color = event.GetEventObject().GetColour()
        self._book.set_selection_background_colour(color)

    def on_text_colour(self, event: wx.Event) -> None:
        color = event.GetEventObject().GetColour()
        self._book.set_selection_text_colour(color)

    def on_font(self, _: wx.Event) -> None:
        font_data = self._book.get_cell_font_data()
        dlg = wx.FontDialog(self, font_data)
        if dlg.ShowModal() != wx.ID_OK:
            return
        font_data = dlg.GetFontData()
        font = font_data.GetChosenFont()
        color = font_data.GetColour()
        self._book.set_selection_font(font, color)

    def on_select_cell(self, event):
        event.Skip()
        wx.CallAfter(self.cell_selected)

    def cell_selected(self):
        book = self._book
        row = book.GetGridCursorRow()
        col = book.GetGridCursorCol()

        colour = repr(book.GetCellTextColour(row, col).Get()[:3])
        choices = self.gui_txt_colour.GetItems()
        if colour not in choices:
            choices.append(colour)
            self.gui_txt_colour.SetItems(choices)
        self.gui_txt_colour.SetStringSelection(colour)

        colour = repr(book.GetCellBackgroundColour(row, col).Get()[:3])
        choices = self.gui_bg_colour.GetItems()
        if colour not in choices:
            choices.append(colour)
            self.gui_bg_colour.SetItems(choices)
        self.gui_bg_colour.SetStringSelection(colour)

    def create(self) -> None:
        self._book.create()

    def load_servicefile(self, filename: str) -> None:
        self._book.Freeze()
        self._book.load(filename)
        self._book.Thaw()

    def new_service_file(self, label: str, nrows: int, ncols: int) -> None:
        self._book.create()
        self._book.add_sheet(label, nrows, ncols)
        # TODO: result = self.AskSaveChanges()

    def open_servicefile(self) -> None:
        dlg = wx.FileDialog(
            parent=None,
            message='Wartungstabelle laden',
            style=wx.FD_FILE_MUST_EXIST | wx.FD_OPEN
        )
        rc = dlg.ShowModal()
        fname = dlg.GetPath()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return
        self.load_servicefile(fname)

    def close_servicefile(self) -> None:
        self._book.close()

    def add_sheet(self, *args, **kwargs) -> None:
        self._book.add_sheet(*args, **kwargs)

    def on_servicefile_loaded(self, event: wx.Event) -> None:
        event.Skip()
        self.find_and_set_default_sheet()
        colours = tuple(repr(i) for i in self._book.get_colours())  # or DEFAULT_COLOUR_CHOICES
        self.gui_mg_colour.SetItems(colours)
        self.gui_txt_colour.SetItems(colours)
        self.gui_bg_colour.SetItems(colours)

    def is_loaded(self) -> bool:
        return self._book.is_loaded()

    @staticmethod
    def get_headers(sheet: xlbook.Sheet) -> dict:
        """ return a dict with {columnNr : title} """
        cols = sheet.GetNumberCols()
        headers = {col: sheet.GetCellValue(0, col) for col in range(cols)}
        return headers

    def find_and_set_default_sheet(self) -> None:
        """ Im Workbook nach einem Blatt mit den nötigen Spalten suchen. """
        book = self._book
        old_default = self.default_sheet
        new_default = 0
        sheets = {}
        for sheet_idx in range(book.GetPageCount()):
            label = book.GetPageText(sheet_idx)
            if self.has_default_columns(sheet_idx):
                new_default = sheet_idx
                sheets.update({label: sheet_idx})

        if len(sheets) == 1:
            self.set_default_service_page(new_default)
        elif len(sheets) > 1:
            dlg = SingleChoiceDialog(
                self, ids.DLG_SINGLECHOICE,
                'Mehrere passende Tabellen gefunden.\n'
                'Bitte eine Tabelle auswählen:',
                'Wartungstabelle', choices=list(sheets.keys())
            )
            if dlg.ShowModal() != wx.ID_OK:
                self.set_default_service_page(old_default)
            else:
                self.set_default_service_page(sheets[dlg.get_string_selection()])
        else:
            self.set_default_service_page(old_default)

    def set_default_service_page(self, sheet_idx: int = None) -> None:
        if self.default_sheet is not None:
            self.unmark_default_page()
        if sheet_idx is None:
            self.default_sheet = None
            col_idx = EMPTY_COLUMN_IDX.copy()
        else:
            self.default_sheet = sheet_idx
            sheet = self._book.GetPage(sheet_idx)
            col_idx = self.get_column_index(sheet)
            self.mark_default_page()
        self.col_idx.update(col_idx)

    def has_default_columns(self, sheet_idx: int = None) -> bool:
        """
        Überprüft ob das angegebene Blatt oder das aktuelle
        die nötigen Spalten zum Ausfüllen der Tabelle enthält.
        """
        if sheet_idx is None:
            sheet = self._book.GetCurrentPage()
        else:
            sheet = self._book.GetPage(sheet_idx)
        col_idx = self.get_column_index(sheet)
        if self.is_column_index_ok(col_idx):
            return True
        return False

    def get_column_index(self, sheet: xlbook.Sheet) -> dict:
        header_regex = HEADER_REGEX.copy()
        headers = self.get_headers(sheet)
        idx = EMPTY_COLUMN_IDX.copy()
        for nr, txt in headers.items():
            for key in header_regex:
                match = header_regex[key].match(txt)
                if match:
                    idx.update({key: [nr, txt]})
                    header_regex.pop(key)
                    break
            if not header_regex:
                break
        return idx

    @staticmethod
    def is_column_index_ok(colidx: dict) -> bool:
        """ Überprüft ob alle erforderlichen Spalten zugeordnet sind. """
        if -1 in [nr for nr, txt in colidx.values()]:
            return False
        return True

    def get_default_page(self) -> Union[wx.Window, None]:
        if self.default_sheet is not None:
            return self._book.GetPage(self.default_sheet)
        else:
            return None

    def unmark_default_page(self) -> None:
        if self.default_sheet is not None:
            self._book.SetPageTextColour(self.default_sheet, wx.BLACK)

    def mark_default_page(self) -> None:
        if self.default_sheet is not None:
            self._book.SetPageTextColour(
                self.default_sheet,
                wx.ColourDatabase().Find('forest green')
            )

    def on_colourize_rows(self, _: wx.Event) -> None:
        """ Meldergruppen farblich abwechselnd unterlegen. """
        book = self._book
        if not book.is_loaded() or self.default_sheet is None:
            return
        sheet = self.get_default_page()
        table = sheet.GetTable()
        colidx = self.col_idx
        colour = self.gui_mg_colour.GetColour()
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
            new_attr = xlbook.XLGridCellAttr()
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
                    new_attr = xlbook.XLGridCellAttr()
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

    def column_mapping_dialog(self, sheet_idx: int) -> None:
        labels = dict()
        labels.update({'MG': "Meldergruppe (MG)"})
        labels.update({'EM': "Melder (EM)"})
        labels.update({'Q1': "1. Quartal"})
        labels.update({'Q2': "2. Quartal"})
        labels.update({'Q3': "3. Quartal"})
        labels.update({'Q4': "4. Quartal"})

        sheet = self._book.GetPage(sheet_idx)
        if sheet_idx != self.default_sheet:
            colidx = EMPTY_COLUMN_IDX.copy()
        else:
            colidx = self.col_idx
        headers = self.get_headers(sheet)
        for col in headers:
            if not headers[col].strip():
                col_label = sheet.GetColLabelValue(col)
                headers[col] = f"<Spalte {col_label}>"
        appname = wx.GetApp().GetAppName()
        dlg = LinkColumnsDialog(
            parent=self,
            title=appname,
            info=f"Zuordnung der Tabellenspalten\n{appname} <-> Excel",
            headers=headers,
            colidx=colidx,
            labels=labels,
            flags=LCD_LINK_ALL
        )
        if dlg.ShowModal() == wx.ID_OK:
            self.col_idx.update(dlg.get_header_values())
            self.set_default_service_page(sheet_idx)

    def on_column_inserted(self, event: wx.Event) -> None:
        pos = event.pos
        num_cols = event.num_cols
        sheet = event.GetEventObject()
        if sheet == self.get_default_page():
            for key in self.col_idx:
                idx, value = self.col_idx[key]
                if idx >= pos:
                    idx += num_cols
                    self.col_idx.update({key: [idx, value]})

    def on_column_deleted(self, event: wx.Event) -> None:
        pos = event.pos
        num_cols = event.num_cols
        sheet = event.GetEventObject()
        if sheet == self.get_default_page():
            for key in self.col_idx:
                idx, value = self.col_idx[key]
                if idx >= pos:
                    idx -= num_cols
                    if idx < pos:
                        # neuer idx wäre Kleiner als Spalten-Nr ab der gelöscht wurde,
                        # d.H. die Spalte wurde gelöscht
                        idx = -1
                        value = "<nicht zugeordnet>"
                        self.unmark_default_page()
                    self.col_idx.update({key: [idx, value]})

    def on_tab_popup_menu(self, event: wx.Event) -> None:
        tabctrl = event.GetEventObject()
        tab_under_mouse = tabctrl.GetPointedToTab()
        sheet_idx = self._book.GetPageIndex(tab_under_mouse)
        lbl = self._book.GetPageText(sheet_idx)

        menu = wx.Menu()

        mn = menu.Append(wx.ID_ANY, "Spalten für Wartungstabelle zuordnen")
        menu.Bind(wx.EVT_MENU, lambda func: self.column_mapping_dialog(sheet_idx), mn)

        mn = menu.Append(wx.ID_ANY, "Blatt als Wartungstabelle markieren")
        menu.Bind(wx.EVT_MENU, lambda func: self.set_default_service_page(sheet_idx), mn)

        menu.AppendSeparator()

        mn = menu.Append(wx.ID_ANY, f"Blatt '{lbl}' löschen")
        menu.Bind(wx.EVT_MENU, lambda func: self.on_delete_sheet(sheet_idx), mn)

        tabctrl.PopupMenu(menu)
        menu.Destroy()

    @logger.log_it_with_return
    def find_cell(self, fnd_mg: int, fnd_em: int) -> Union[int, None]:
        """ mg-em finden oder Fehler werfen wenn nicht gefunden """
        m = e = False
        colidx = self.col_idx
        sheet = self.get_default_page()
        row = None
        for row in range(sheet.GetNumberRows()):
            m = e = False
            try:
                mg2 = sheet.GetCellValue(row, colidx["MG"][0])
                em2 = sheet.GetCellValue(row, colidx["EM"][0])

                if type(fnd_mg) == int:
                    # warum?
                    mg2 = int(float(mg2))

                m = (mg2 == fnd_mg)

                if fnd_em:
                    if type(fnd_em) == int:
                        # warum?
                        em2 = int(float(em2))
                    e = (em2 == fnd_em)
                else:
                    # für MG ohne EM
                    e = em2 in (None, 1, '1', '')
            except ValueError:
                pass  # Eine der Zellen enthielt keine Zahl
            if m and e:
                break
        if not e:
            # Die Gruppe aber nicht der Einzelmelder wurde gefunden
            raise XlEmNotFound(fnd_mg, fnd_em)
        if not m:
            # Auch die Gruppe existiert nicht in der Liste
            raise XlMgNotFound(fnd_mg, fnd_em)
        return row

    @logger.log_it_with_return
    def find_best_row(self, mg: int, em: int) -> int:
        """ Zeilennummer finden wo mg-em ein-/angefügt werden muss """
        row = 1
        sheet = self.get_default_page()
        rows = sheet.GetNumberRows()
        colidx = self.col_idx
        while row < rows:
            col = colidx["MG"][0]
            m = sheet.GetCellValue(row, col)
            if m:
                if type(mg) == int:
                    # warum?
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
                            # warum?
                            e = int(float(e))
                        else:
                            # em = em.strip()
                            e = e.strip()
                        if em == e or em < e or em is None:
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

    def update_item(self, row: int, mg: int, em: int, dat: Any, entry: dict, itemidx: dict) -> None:
        itemcolidx = {col: key for key, (col, label) in itemidx.items()}
        # itemcolidx = {}
        # for key, (col, label) in itemidx.iteritems():
        #     itemcolidx.update({col: key})
        sheet = self.get_default_page()
        for col in range(sheet.GetNumberCols()):
            if col in itemcolidx:
                val = sheet.GetCellValue(row, col)
                try:
                    value = entry[itemcolidx[col]]
                except KeyError:
                    value = val
                if not val:
                    sheet.SetCellValueAs(row, col, value)
                elif not val.strip():
                    sheet.SetCellValueAs(row, col, value)
        self.check_or_add_column()
        colidx = self.col_idx
        sheet.SetCellValueAs(row, colidx["MG"][0], mg)
        sheet.SetCellValueAs(row, colidx["EM"][0], em)
        if dat:
            self.write_date_to_qcell(row, dat)

    def check_or_add_column(self) -> None:
        if self.is_column_index_ok(self.col_idx):
            return
        sheet = self.get_default_page()
        for key in self.col_idx.keys():
            if self.col_idx[key][0] == -1:
                newcolnr = sheet.GetNumberCols()
                sheet.AppendCols(1)
                sheet.SetColLabelValue(newcolnr, key)
                self.col_idx.update({key: (newcolnr, key)})

    def write_date_to_qcell(self, row: int, date: wx.DateTime) -> None:
        year = date.GetYear()
        colidx = self.col_idx
        if date.IsBetween(
            wx.DateTimeFromDMY(1, 0, year),
            wx.DateTimeFromDMY(31, 2, year)
        ):
            column = colidx["Q1"][0]
        elif date.IsBetween(
            wx.DateTimeFromDMY(1, 3, year),
            wx.DateTimeFromDMY(30, 5, year)
        ):
            column = colidx["Q2"][0]
        elif date.IsBetween(
            wx.DateTimeFromDMY(1, 6, year),
            wx.DateTimeFromDMY(30, 8, year)
        ):
            column = colidx["Q3"][0]
        elif date.IsBetween(
            wx.DateTimeFromDMY(1, 9, year),
            wx.DateTimeFromDMY(31, 11, year)
        ):
            column = colidx["Q4"][0]
        else:
            raise ValueError
        self.get_default_page().SetCellValueAs(row, column, date)

    def set_checked(self, gridxl, mg=0, em=0, dat=None) -> None:
        if mg is None or em == 0:
            return
        row = FindCell(gridxl, mg, em)
        WriteDate2QCell(gridxl, row, dat)

    def add_and_set_checked(self, gridxl, mg, em, dat, entry, itemidx):
        row = FindBestRow(gridxl, mg, em)
        GetDefaultPage(gridxl).InsertRows(row, 1)
        Update(gridxl, row, mg, em, dat, entry, itemidx)

    def write_row(gridxl, row, values):
        rows = gridxl.GetNumberRows()
        cols = gridxl.GetNumberCols()
        nval = len(values)
        if nval >= cols:
            gridxl.AppendCols(nval - cols)
        if row >= rows:
            gridxl.AppendRows(1)
            row = rows
        for col in range(nval):
            gridxl.SetCellValueAs(row, col, values[col])

    def on_column_mapping(self, gridxl):
        if not gridxl.is_loaded():
            return
        sheet_idx = gridxl.get_selection()
        self.column_mapping_dialog(sheet_idx)

    def on_delete_sheet(self, sheet_idx):
        if sheet_idx == self.default_sheet:
            self.default_sheet = None
            self.find_and_set_default_sheet()
        self._book.DeletePage(sheet_idx)
