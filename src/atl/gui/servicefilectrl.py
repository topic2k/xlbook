# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os
import re
from typing import Any
from typing import Union

import wx
import wx.grid
import xlbook
from wx.adv import DatePickerCtrl
from wx.lib.agw import aui
from wx.lib.agw import persist

from ..utils import get_user_documents_dir, get_user_data_dir, get_prog_dir
from xlbook.sheet import Sheet
from xlrd.formatting import excel_default_palette_b8

from .dialogs import LCD_ALLOW_NONE
from .dialogs import LCD_LINK_ALL
from .dialogs import LinkColumnsDialog
from .dialogs import MessageDialog
from .dialogs import SingleChoiceDialog
from .dlg_fillservice import FillServiceDialog
from .dlg_itemspicker import ItemsPickerDialog
from .colourchoice import ColourChoice
from .loglistctrl import LoglistDV
from .statusbar import CustomStatusBar
from .. import ids
from .. import logger
from ..atlevents import NBPageChanged
from ..atlevents import NBPageUnchanged
from ..images import get_bitmap


WILDCARD_OPEN = (
    "Alle unterstützten Dateitypen|*.xls;*.XLS;*.xlsx;*.XLSX"
    "|Excel 97-2003 (*.xls)|*.xls;*.XLS"
    "|Excel 2007-2019 (*.xlsx)|*.xlsx;*.XLSX"
    "|Alle Dateien (*.*)|*.*"
)

WILDCARD_SAVE = (
    "Excel 2007-2019 (*.xlsx)|*.xlsx;*.XLSX"
    # xls (Excel 97-2003) wird bewusst nur gelesen, aber nicht geschrieben.
    # "|Excel 97-2003 (*.xls)|*.xls;*.XLS"
    # "|ODF-Tabellendokument (*.ods)|*.ods;*.ODS"
    # "|CSV, TSV, SSV (*.csv, *.tsv, *.ssv)|*.csv;*.tsv;*.ssv;*.CSV;*.TSV;*.SSV"
)

DEFAULT_COLOUR_CHOICES = tuple(repr(item) for item in excel_default_palette_b8)

HEADER_REGEX = dict(
    mg=re.compile(r'(?i)(\AM)?(?(1)((elder)?)).?G(?(1)(ruppe)?|(ruppe)+)\Z'),
    em=re.compile(r'(?i)\A(E)?(?(1)((inzel)?)).?M(?(1)(elder)?|(elder)+)\Z'),
    Q1=re.compile(r'(?i)\A(1)+?.*?(Q)+.*\Z'),
    Q2=re.compile(r'(?i)\A(2)+?.*?(Q)+.*\Z'),
    Q3=re.compile(r'(?i)\A(3)+?.*?(Q)+.*\Z'),
    Q4=re.compile(r'(?i)\A(4)+?.*?(Q)+.*\Z'),
)

EMPTY_COLUMN_IDX = dict(
    # key: [Spalten-Nr, Spalten-Titel]
    mg=[-1, -1],
    em=[-1, -1],
    Q1=[-1, -1],
    Q2=[-1, -1],
    Q3=[-1, -1],
    Q4=[-1, -1],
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


class _ServiceTableDiffDialog(wx.Dialog):
    """Meld-artiger Diff-Dialog für den Wartungstabellenvergleich.

    Zeigt Zeilen, deren MG/EM-Schlüssel nur in einer der beiden Tabellen
    vorhanden sind, zweispaltig mit Farb-Highlighting:
    - Grün  (#c5efca): Zeile nur in der externen Datei vorhanden.
    - Rot   (#f8cdcd): Zeile nur in der aktuellen Tabelle vorhanden.
    """

    _COL_ONLY_FILE  = wx.Colour(197, 239, 202)   # grün  – nur in Datei
    _COL_ONLY_TABLE = wx.Colour(248, 205, 205)   # rot   – nur in Tabelle
    _COL_NEUTRAL    = wx.Colour(232, 232, 232)   # grau  – Kopfzeile

    def __init__(
        self,
        parent: wx.Window,
        cur_name: str,
        ext_name: str,
        diff_rows: list,
        all_headers: list,
    ) -> None:
        """
        Parameters
        ----------
        diff_rows : list of (mg, em, kind, cur_row_dict, ext_row_dict)
            kind  – 'only_cur' | 'only_ext'
            *_row_dict – {col_header: value_str}; empty dict if side absent.
        all_headers : list of str
            Content-Spalten (ohne MG/EM) in Anzeigereihenfolge.
        """
        super().__init__(
            parent,
            title=f'Wartungstabellen-Vergleich: {cur_name} ↔ {ext_name}',
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self._diff_rows = diff_rows
        self._all_headers = all_headers
        self._cur_name = cur_name
        self._ext_name = ext_name
        # checkbox-Liste: ein wx.CheckBox pro diff_rows-Eintrag (gleicher Index)
        self._checkboxes: list[wx.CheckBox] = []

        main = wx.BoxSizer(wx.VERTICAL)

        # ── Infozeile ─────────────────────────────────────────────────────
        count_only_cur = sum(1 for _, _, k, _, _ in diff_rows if k == 'only_cur')
        count_only_ext = sum(1 for _, _, k, _, _ in diff_rows if k == 'only_ext')
        info_txt = (
            f'Vergleich abgeschlossen. Unterschiede (nur MG/EM-Schlüssel):\n'
            f'  Nur in Tabelle [{cur_name}]: {count_only_cur} Zeile(n)\n'
            f'  Nur in Datei   [{ext_name}]: {count_only_ext} Zeile(n)'
        )
        main.Add(wx.StaticText(self, label=info_txt), 0, wx.EXPAND | wx.ALL, 10)

        # ── Legende ───────────────────────────────────────────────────────
        legend = wx.BoxSizer(wx.HORIZONTAL)
        for colour, text in (
            (self._COL_ONLY_TABLE, f'nur in Tabelle [{cur_name}] → Zeile löschen'),
            (self._COL_ONLY_FILE,  f'nur in Datei [{ext_name}] → Zeile hinzufügen'),
        ):
            swatch = wx.Panel(self, size=wx.Size(14, 14))
            swatch.SetBackgroundColour(colour)
            lbl = wx.StaticText(self, label=text)
            legend.Add(swatch, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
            legend.Add(lbl,    0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 20)
        main.Add(legend, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        if not diff_rows:
            main.Add(
                wx.StaticText(self, label='Keine Unterschiede gefunden – die Tabellen sind identisch.'),
                0, wx.ALL, 16,
            )
        else:
            # ── Schnellauswahl ─────────────────────────────────────────────
            quick = wx.BoxSizer(wx.HORIZONTAL)
            btn_all        = wx.Button(self, label='Alle auswählen')
            btn_none       = wx.Button(self, label='Keine auswählen')
            btn_deletions  = wx.Button(self, label='Löschungen auswählen')
            btn_additions  = wx.Button(self, label='Hinzufügungen auswählen')
            btn_all.Bind(wx.EVT_BUTTON,       self._on_select_all)
            btn_none.Bind(wx.EVT_BUTTON,      self._on_select_none)
            btn_deletions.Bind(wx.EVT_BUTTON, self._on_select_deletions)
            btn_additions.Bind(wx.EVT_BUTTON, self._on_select_additions)
            quick.Add(btn_all,       0, wx.RIGHT, 8)
            quick.Add(btn_none,      0, wx.RIGHT, 8)
            quick.Add(btn_deletions, 0, wx.RIGHT, 8)
            quick.Add(btn_additions, 0)
            main.Add(quick, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

            # ── Scroll-Bereich ────────────────────────────────────────────
            scroll = wx.ScrolledWindow(self, style=wx.VSCROLL | wx.HSCROLL)
            scroll.SetScrollRate(10, 10)

            # 4 Spalten: [Checkbox+Aktion | Akt. Tabelle | Trennlinie | Datei]
            grid = wx.FlexGridSizer(cols=4, vgap=2, hgap=4)
            grid.AddGrowableCol(1, 1)
            grid.AddGrowableCol(3, 1)

            # Kopfzeile
            for label in (
                'Übernehmen?',
                f'Tabelle [{cur_name}]',
                '',
                f'Datei [{ext_name}]',
            ):
                hdr = wx.StaticText(scroll, label=label)
                font = hdr.GetFont()
                font.SetWeight(wx.FONTWEIGHT_BOLD)
                hdr.SetFont(font)
                hdr.SetBackgroundColour(self._COL_NEUTRAL)
                grid.Add(hdr, 0, wx.EXPAND | wx.BOTTOM, 4)

            for mg, em, kind, cur_row, ext_row in diff_rows:
                if kind == 'only_cur':
                    bg        = self._COL_ONLY_TABLE
                    cb_label  = 'löschen'
                    cb_tip    = f'MG {mg} / EM {em} aus der Tabelle löschen'
                else:
                    bg        = self._COL_ONLY_FILE
                    cb_label  = 'hinzufügen'
                    cb_tip    = f'MG {mg} / EM {em} in die Tabelle einfügen'

                cur_text = self._format_row(mg, em, cur_row, all_headers)
                ext_text = self._format_row(mg, em, ext_row, all_headers)

                # Checkbox-Zelle
                cb = wx.CheckBox(scroll, label=cb_label)
                cb.SetToolTip(cb_tip)
                cb.SetBackgroundColour(bg)
                self._checkboxes.append(cb)
                grid.Add(cb, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 4)

                cell_cur = self._diff_cell(scroll, cur_text, bg if kind == 'only_cur' else wx.Colour(245, 245, 245))
                cell_ext = self._diff_cell(scroll, ext_text, bg if kind == 'only_ext' else wx.Colour(245, 245, 245))

                grid.Add(cell_cur, 1, wx.EXPAND)
                sep = wx.StaticLine(scroll, style=wx.LI_VERTICAL)
                grid.Add(sep, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 4)
                grid.Add(cell_ext, 1, wx.EXPAND)

            scroll.SetSizer(grid)
            main.Add(scroll, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)

        btns = self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)
        main.Add(btns, 0, wx.EXPAND | wx.ALL, 10)
        self.SetSizer(main)
        self.SetMinSize(wx.Size(900, 500))
        self.SetSize(wx.Size(1150, 700))
        self.Layout()

    # ------------------------------------------------------------------

    def _on_select_all(self, _: wx.Event) -> None:
        for cb in self._checkboxes:
            cb.SetValue(True)

    def _on_select_none(self, _: wx.Event) -> None:
        for cb in self._checkboxes:
            cb.SetValue(False)

    def _on_select_deletions(self, _: wx.Event) -> None:
        for cb, (_, _, kind, _, _) in zip(self._checkboxes, self._diff_rows):
            cb.SetValue(kind == 'only_cur')

    def _on_select_additions(self, _: wx.Event) -> None:
        for cb, (_, _, kind, _, _) in zip(self._checkboxes, self._diff_rows):
            cb.SetValue(kind == 'only_ext')

    def get_selected_rows(self) -> list:
        """Gibt die diff_rows zurück, deren Checkbox aktiviert ist."""
        return [
            row for cb, row in zip(self._checkboxes, self._diff_rows)
            if cb.GetValue()
        ]

    @staticmethod
    def _format_row(mg, em, row_dict: dict, all_headers: list) -> str:
        """Formatiert eine Tabellenzeile als mehrzeiligen Text."""
        parts = [f'MG: {mg}', f'EM: {em}']
        for hdr in all_headers:
            val = row_dict.get(hdr, '')
            if val:
                parts.append(f'{hdr}: {val}')
        return '\n'.join(parts)

    @staticmethod
    def _diff_cell(parent: wx.Window, value: str, bg: wx.Colour) -> wx.TextCtrl:
        """Schreibgeschützte, farbig hinterlegte Diff-Zelle."""
        ctrl = wx.TextCtrl(
            parent,
            value=value,
            style=wx.TE_READONLY | wx.TE_MULTILINE | wx.BORDER_SIMPLE,
        )
        ctrl.SetBackgroundColour(bg)
        ctrl.SetMinSize(wx.Size(300, 72))
        return ctrl


class ServiceFileCtrl(wx.Window):
    def __init__(self, parent: wx.Window) -> None:
        super().__init__(parent=parent, id=ids.ID_XLBOOK, name='xlBook')
        aui_mgr = aui.GetManager(parent)

        self._book = xlbook.Book(self, wxid=ids.ID_SERVICE_BOOK)
        self.config = wx.GetApp().get_config()
        self.devices = None  # toplevel.mcp.devices
        self.default_sheet = None
        self.col_idx = EMPTY_COLUMN_IDX.copy()

        # Kombinierte Edit-Toolbar (Font & Align) oberhalb des Filter-Panels
        self.tb_editxl = self._build_editxl_toolbar()
        show_tb = self.config.get('show_editxl_tb', False)
        self.tb_editxl.Show(show_tb)

        # Filter-Panel am oberen Rand
        self.filter_panel = wx.Panel(self)
        self.btn_toggle_editxl = wx.BitmapButton(
            self.filter_panel, id=ids.ID_TOGGLE_EDITXL_TB,
            bitmap=get_bitmap('up.png' if show_tb else 'down.png', size=18)
        )
        self.btn_toggle_editxl.SetToolTip("Toolbar ein-/ausblenden")

        self.btn_toggle_autofilter = wx.ToggleButton(
            self.filter_panel, label="AutoFilter ein/aus"
        )
        self.btn_show_all = wx.Button(self.filter_panel, label="Alle anzeigen")
        self.btn_show_unchecked = wx.Button(self.filter_panel, label="ungeprüfte")

        self.num_freeze_rows = wx.SpinCtrl(
            self.filter_panel,
            value='0',
            min=0,
            max=0,
            initial=0,
        )
        self.btn_freeze_rows = wx.ToggleButton(
            self.filter_panel, label="Zeilen fixieren"
        )
        self.btn_freeze_rows.SetToolTip("Zeilen im aktuellen Blatt fixieren")

        self.num_freeze_cols = wx.SpinCtrl(
            self.filter_panel,
            value='0',
            min=0,
            max=0,
            initial=0,
        )
        self.btn_freeze_cols = wx.ToggleButton(
            self.filter_panel, label="Spalten fixieren"
        )
        self.btn_freeze_cols.SetToolTip("Spalten im aktuellen Blatt fixieren")

        fp_szr = wx.BoxSizer(wx.HORIZONTAL)
        fp_szr.Add(self.btn_toggle_editxl, 0, wx.ALL | wx.ALIGN_CENTER_VERTICAL, 5)
        fp_szr.AddStretchSpacer(1)
        fp_szr.Add(self.btn_toggle_autofilter, 0, wx.ALL, 5)
        fp_szr.Add(self.btn_show_all, 0, wx.ALL, 5)
        fp_szr.Add(self.btn_show_unchecked, 0, wx.ALL, 5)
        fp_szr.AddSpacer(40)
        fp_szr.Add(self.num_freeze_rows, 0, wx.LEFT | wx.ALIGN_CENTER_VERTICAL, 5)
        fp_szr.Add(self.btn_freeze_rows, 0, wx.ALIGN_CENTER_VERTICAL)
        fp_szr.AddSpacer(15)
        fp_szr.Add(self.num_freeze_cols, 0, wx.LEFT | wx.ALIGN_CENTER_VERTICAL, 5)
        fp_szr.Add(self.btn_freeze_cols, 0, wx.ALIGN_CENTER_VERTICAL)
        fp_szr.AddStretchSpacer(1)
        self.filter_panel.SetSizer(fp_szr)
        self.btn_toggle_editxl.Bind(wx.EVT_BUTTON, self.on_toggle_editxl_toolbar)
        self.btn_toggle_autofilter.Bind(wx.EVT_TOGGLEBUTTON, self.on_toggle_autofilter)
        self.btn_show_all.Bind(wx.EVT_BUTTON, self.on_show_all)
        self.btn_show_unchecked.Bind(wx.EVT_BUTTON, self.on_show_unchecked)
        self.btn_freeze_rows.Bind(wx.EVT_TOGGLEBUTTON, self.on_toggle_freeze_rows)
        self.btn_freeze_cols.Bind(wx.EVT_TOGGLEBUTTON, self.on_toggle_freeze_cols)

        szr = wx.BoxSizer(wx.VERTICAL)
        szr.Add(self.tb_editxl, 0, wx.EXPAND)
        szr.Add(self.filter_panel, 0, wx.EXPAND)
        szr.Add(self._book, 1, wx.EXPAND)
        self.SetSizer(szr)

        self.gui_mg_colour = wx.FindWindowByName('ServiceMGColor')
        self.gui_txt_colour = wx.FindWindowByName('TB_Text_Colour')
        self.gui_bg_colour = wx.FindWindowByName('TB_Background_Colour')
        self.gui_tb_service = aui_mgr.GetPaneByName('Pane_Service').window
        self.statusbar: CustomStatusBar = parent.GetTopLevelParent().GetStatusBar()
        self.menubar: wx.MenuBar = self.GetTopLevelParent().GetMenuBar()
        mb: wx.MenuBar = self.GetTopLevelParent().GetMenuBar()

        mb.Bind(wx.EVT_MENU, self.on_column_mapping, id=ids.ID_SERVICE_COLUMNS)
        mb.Bind(wx.EVT_MENU, self.on_new_servicefile, id=ids.ID_NEW_BOOK_EMPTY)
        mb.Bind(wx.EVT_MENU, self.on_new_servicefile_from_template, id=ids.ID_NEW_BOOK_TEMPLATE)
        mb.Bind(wx.EVT_MENU, self.on_compare_service_tables, id=ids.ID_COMPARE_SERVICE_TABLES)
        aui_mgr.Bind(aui.EVT_AUITOOLBAR_TOOL_DROPDOWN, self.on_new_sheet_dropdown, ids.ID_NEW_SHEET)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_open_servicefile, id=ids.ID_OPEN_SERVICE)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_close_servicefile, id=ids.ID_CLOSE_SERVICE)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_save, id=ids.ID_SAVE_SERVICE)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_save_as, id=ids.ID_SAVE_SERVICE_AS)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_fill_servicefile, id=ids.ID_FILL_SERVICE)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_compare_service_tables, id=ids.ID_COMPARE_SERVICE_TABLES)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_colourize_rows, id=ids.ID_COLOURIZE_MG)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_reviewer_report, id=ids.ID_REVIEW)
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
        self._book.Bind(xlbook.EVT_XLBOOK_TAB_RIGHT_UP, self.on_tab_popup_menu)
        self.Bind(xlbook.EVT_XLBOOK_LOADED, self.on_servicefile_loaded)
        self.Bind(xlbook.EVT_XLBOOK_CLOSED, self.on_servicefile_closed)
        self.Bind(xlbook.EVT_XLBOOK_SHEET_CHANGED, self.on_sheet_changed_freeze)
        self.num_freeze_rows.Bind(wx.EVT_SPINCTRL, self.on_spinctrl_freeze_rows)
        self.num_freeze_cols.Bind(wx.EVT_SPINCTRL, self.on_spinctrl_freeze_cols)
        self.Bind(xlbook.EVT_XLBOOK_CELL_SELECTED, self.on_select_cell)
        self.Bind(xlbook.EVT_XLBOOK_COL_DELETED, self.on_column_deleted)
        self.Bind(xlbook.EVT_XLBOOK_COL_INSERTED, self.on_column_inserted)
        self.Bind(xlbook.EVT_XLBOOK_CELL_CHANGED, self.on_change)
        self.Bind(xlbook.EVT_XLBOOK_COL_APPENDED, self.on_change)
        self.Bind(xlbook.EVT_XLBOOK_COL_INSERTED, self.on_change)
        self.Bind(xlbook.EVT_XLBOOK_COL_DELETED, self.on_change)
        self.Bind(xlbook.EVT_XLBOOK_ROW_APPENDED, self.on_change)
        self.Bind(xlbook.EVT_XLBOOK_ROW_INSERTED, self.on_change)
        self.Bind(xlbook.EVT_XLBOOK_ROW_DELETED, self.on_change)

        self._update_freeze_widgets(None)

    def _build_editxl_toolbar(self) -> aui.AuiToolBar:
        """Kombinierte Edit-Toolbar (Font & Align) oberhalb des servicefilectrl.

        Die Tool-Events werden direkt an diese Toolbar gebunden, da sie nicht
        mehr Teil des AUI-Managers ist.
        """
        tb = aui.AuiToolBar(
            parent=self,
            id=ids.ID_TB_EDITXL_FONT,  # Wir behalten eine ID bei
            agwStyle=aui.AUI_TB_OVERFLOW
        )
        tb.SetName('Toolbar_EditXl')

        # Initialisierung der Linien-Einstellungen
        self._cur_line_style = xlbook.XLBOOK_LINE_STYLE_THIN

        bg_colour = ColourChoice(
            parent=tb,
            wxid=ids.ID_BG_COLOUR,
            choices=DEFAULT_COLOUR_CHOICES,
            size=(50, 24),
            name='TB_Background_Colour'
        )
        bg_colour.SetToolTip(wx.ToolTip('Hintergrundfarbe'))

        font_colour = ColourChoice(
            parent=tb,
            wxid=ids.ID_TXT_COLOUR,
            choices=DEFAULT_COLOUR_CHOICES,
            size=(50, 24),
            name='TB_Text_Colour'
        )
        font_colour.SetToolTip(wx.ToolTip('Schriftfarbe'))

        # --- Font-Tools ---
        tb.AddControl(control=bg_colour, label="Farbe für Zellenhintergrund")
        tb.AddControl(control=font_colour, label="Schriftfarbe")
        tb.AddSimpleTool(
            tool_id=ids.ID_FONT,
            label='Schriftauswahl',
            bitmap=get_bitmap('font.png'),
            short_help_string='Schriftauswahl'
        )
        tb.AddSeparator()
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
        
        # --- Trenner zwischen Font und Align ---
        tb.AddSeparator()

        # --- Align-Tools ---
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

        # # --- Trenner zwischen Align und Border ---
        # tb.AddSeparator()
        #
        # # --- Border-Tools ---
        # tb.AddSimpleTool(
        #     tool_id=ids.ID_BORDER_LEFT,
        #     label='Rand links',
        #     bitmap=get_bitmap('icons8-grenze-links-24.png'),
        #     short_help_string='Rand links'
        # )
        # tb.AddSimpleTool(
        #     tool_id=ids.ID_BORDER_TOP,
        #     label='Rand oben',
        #     bitmap=get_bitmap('icons8-grenze-oben-24.png'),
        #     short_help_string='Rand oben'
        # )
        # tb.AddSimpleTool(
        #     tool_id=ids.ID_BORDER_RIGHT,
        #     label='Rand rechts',
        #     bitmap=get_bitmap('icons8-grenze-rechts-24.png'),
        #     short_help_string='Rand rechts'
        # )
        # tb.AddSimpleTool(
        #     tool_id=ids.ID_BORDER_BOTTOM,
        #     label='Rand unten',
        #     bitmap=get_bitmap('icons8-grenze-horizontal-24.png'),
        #     short_help_string='Rand unten'
        # )
        # tb.AddSimpleTool(
        #     tool_id=ids.ID_BORDER_HORIZONTAL,
        #     label='Rand horizontal (innen)',
        #     bitmap=get_bitmap('icons8-grenze-horizontal-24.png'),
        #     short_help_string='Rand horizontal (innen)'
        # )
        # tb.AddSeparator()
        #
        # # Linienart Dropdown
        # tb.AddSimpleTool(
        #     tool_id=ids.ID_LINE_STYLE,
        #     label='Linienart',
        #     bitmap=get_bitmap('icons8-linienart-24.png'),
        #     short_help_string='Linienart wählen'
        # )
        # tb.SetToolDropDown(ids.ID_LINE_STYLE, True)

        tb.Realize()

        # Event-Bindings
        tb.Bind(wx.EVT_TOOL, self.on_bold, id=ids.ID_BOLD)
        tb.Bind(wx.EVT_TOOL, self.on_italic, id=ids.ID_ITALIC)
        tb.Bind(wx.EVT_TOOL, self.on_underline, id=ids.ID_UNDERLINE)
        tb.Bind(wx.EVT_TOOL, self.on_strikethrough, id=ids.ID_STRIKETHROUGH)
        tb.Bind(wx.EVT_TOOL, self.on_font, id=ids.ID_FONT)
        tb.Bind(wx.EVT_COMBOBOX, self.on_text_colour, id=ids.ID_TXT_COLOUR)
        tb.Bind(wx.EVT_COMBOBOX, self.on_background_colour, id=ids.ID_BG_COLOUR)

        tb.Bind(wx.EVT_TOOL, self.on_align_left, id=ids.ID_ALIGN_LEFT)
        tb.Bind(wx.EVT_TOOL, self.on_align_center, id=ids.ID_ALIGN_HCENTER)
        tb.Bind(wx.EVT_TOOL, self.on_align_right, id=ids.ID_ALIGN_RIGHT)
        tb.Bind(wx.EVT_TOOL, self.on_align_top, id=ids.ID_ALIGN_TOP)
        tb.Bind(wx.EVT_TOOL, self.on_align_v_center, id=ids.ID_ALIGN_VCENTER)
        tb.Bind(wx.EVT_TOOL, self.on_align_bottom, id=ids.ID_ALIGN_BOTTOM)

        # tb.Bind(wx.EVT_TOOL, self.on_border_left, id=ids.ID_BORDER_LEFT)
        # tb.Bind(wx.EVT_TOOL, self.on_border_top, id=ids.ID_BORDER_TOP)
        # tb.Bind(wx.EVT_TOOL, self.on_border_right, id=ids.ID_BORDER_RIGHT)
        # tb.Bind(wx.EVT_TOOL, self.on_border_bottom, id=ids.ID_BORDER_BOTTOM)
        # tb.Bind(wx.EVT_TOOL, self.on_border_horizontal, id=ids.ID_BORDER_HORIZONTAL)
        
        # # Dropdown Handler
        # tb.Bind(aui.EVT_AUITOOLBAR_TOOL_DROPDOWN, self.on_line_style_dropdown, id=ids.ID_LINE_STYLE)

        return tb

    def on_change(self, event: wx.Event) -> None:
        event.Skip()
        if self._book.is_changed():
            self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_align_left(self, _: wx.Event) -> None:
        self._book.set_selection_alignment(wx.ALIGN_INVALID, None)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_align_center(self, _: wx.Event) -> None:
        self._book.set_selection_alignment(wx.ALIGN_CENTER, None)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_align_right(self, _: wx.Event) -> None:
        self._book.set_selection_alignment(wx.ALIGN_RIGHT, None)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_align_top(self, _: wx.Event) -> None:
        self._book.set_selection_alignment(None, wx.ALIGN_INVALID)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_align_v_center(self, _: wx.Event) -> None:
        self._book.set_selection_alignment(None, wx.ALIGN_CENTER)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_align_bottom(self, _: wx.Event) -> None:
        self._book.set_selection_alignment(None, wx.ALIGN_BOTTOM)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_border_left(self, _: wx.Event) -> None:
        self._book.set_selection_border(xlbook.XLBOOK_BORDER_LEFT, line_style=self._cur_line_style)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_border_top(self, _: wx.Event) -> None:
        self._book.set_selection_border(xlbook.XLBOOK_BORDER_TOP, line_style=self._cur_line_style)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_border_right(self, _: wx.Event) -> None:
        self._book.set_selection_border(xlbook.XLBOOK_BORDER_RIGHT, line_style=self._cur_line_style)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_border_bottom(self, _: wx.Event) -> None:
        self._book.set_selection_border(xlbook.XLBOOK_BORDER_BOTTOM, line_style=self._cur_line_style)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_border_horizontal(self, _: wx.Event) -> None:
        self._book.set_selection_border(xlbook.XLBOOK_BORDER_TOP | xlbook.XLBOOK_BORDER_BOTTOM, line_style=self._cur_line_style)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_line_style_dropdown(self, event: aui.AuiToolBarEvent) -> None:
        if event.IsDropDownClicked():
            tb = event.GetEventObject()
            
            menu = wx.Menu()
            styles = [
                (xlbook.XLBOOK_LINE_STYLE_NO_LINE, 'Kein Rahmen'),
                (xlbook.XLBOOK_LINE_STYLE_HAIR, 'Haarlinie'),
                (xlbook.XLBOOK_LINE_STYLE_THIN, 'Dünn'),
                (xlbook.XLBOOK_LINE_STYLE_MEDIUM, 'Mittel'),
                (xlbook.XLBOOK_LINE_STYLE_THICK, 'Dick'),
                (xlbook.XLBOOK_LINE_STYLE_DASHED, 'Gestrichelt'),
                (xlbook.XLBOOK_LINE_STYLE_DOTTED, 'Gepunktet'),
                (xlbook.XLBOOK_LINE_STYLE_DOUBLE, 'Doppelt'),
            ]
            
            for style_id, label in styles:
                item = menu.AppendRadioItem(wx.ID_ANY, label)
                if self._cur_line_style == style_id:
                    item.Check(True)
                self.Bind(wx.EVT_MENU, lambda evt, s=style_id: self._set_line_style(s), item)
                
            rect = tb.GetToolRect(event.GetId())
            pt = tb.ClientToScreen(rect.GetBottomLeft())
            self.PopupMenu(menu, self.ScreenToClient(pt))
            menu.Destroy()
        else:
            event.Skip()

    def _set_line_style(self, style: int) -> None:
        self._cur_line_style = style

    def on_bold(self, _: wx.Event) -> None:
        self._book.set_selection_bold()
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_italic(self, _: wx.Event) -> None:
        self._book.set_selection_italic()
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_underline(self, _: wx.Event) -> None:
        self._book.set_selection_underline()
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_strikethrough(self, _: wx.Event) -> None:
        self._book.set_selection_strikethrough()
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_background_colour(self, event: wx.Event) -> None:
        color = event.GetEventObject().get_colour()
        self._book.set_selection_background_colour(color)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_text_colour(self, event: wx.Event) -> None:
        color = event.GetEventObject().get_colour()
        self._book.set_selection_text_colour(color)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_font(self, _: wx.Event) -> None:
        font_data = self._book.get_cell_font_data()
        dlg = wx.FontDialog(self, font_data)
        if dlg.ShowModal() != wx.ID_OK:
            return
        font_data = dlg.GetFontData()
        font = font_data.GetChosenFont()
        color = font_data.GetColour()
        self._book.set_selection_font(font, color)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_select_cell(self, event):
        event.Skip()
        wx.CallAfter(self.cell_selected)

    def cell_selected(self):
        book = self._book
        if not book.is_loaded() or book.GetCurrentPage() is None:
            return
        grid = book.GetCurrentPage()
        row = grid.GetGridCursorRow()
        col = grid.GetGridCursorCol()

        # Schriftfarbe aktualisieren
        if self.gui_txt_colour:
            txt_colour = grid.GetCellTextColour(row, col)
            self._update_colour_choice(self.gui_txt_colour, txt_colour)

        # Hintergrundfarbe aktualisieren
        if self.gui_bg_colour:
            bg_colour = grid.GetCellBackgroundColour(row, col)
            self._update_colour_choice(self.gui_bg_colour, bg_colour)

    def _update_colour_choice(self, ctrl: ColourChoice, colour: wx.Colour):
        """Aktualisiert eine ColourChoice-Komponente mit der gegebenen Farbe."""
        c_tuple = colour.Get()[:3]
        c_str = repr(c_tuple)
        
        choices = ctrl.GetItems()
        if c_str not in choices:
            choices.append(c_str)
            ctrl.SetItems(choices)
        
        ctrl.SetStringSelection(c_str)

    def _get_active_sheet(self) -> Union[Sheet, None]:
        """ Aktuelles Blatt zurückgeben (für Filter-Aktionen). """
        if not self._book.is_loaded():
            return None
        sheet = self._book.GetCurrentPage()
        return sheet

    def on_toggle_editxl_toolbar(self, _: wx.Event) -> None:
        """Blendet die Edit-Toolbar ein oder aus."""
        is_shown = not self.tb_editxl.IsShown()
        self.tb_editxl.Show(is_shown)
        self.btn_toggle_editxl.SetBitmap(get_bitmap('up.png' if is_shown else 'down.png', size=18))
        self.Layout()

        # Zustand persistieren
        self.config.show_editxl_tb = is_shown
        self.config.save()

    def on_toggle_autofilter(self, _: wx.Event) -> None:
        sheet = self._get_active_sheet()
        if sheet is None:
            self.btn_toggle_autofilter.SetValue(False)
            return
        enabled = self.btn_toggle_autofilter.GetValue()
        sheet.enable_autofilter(enabled)

    def on_show_all(self, _: wx.Event) -> None:
        sheet = self._get_active_sheet()
        if sheet is None:
            return
        sheet.clear_autofilter()

    def on_show_unchecked(self, _: wx.Event) -> None:
        """ AutoFilter setzen und Q1..Q4 auf "leere Zellen" filtern. """
        if not self._book.is_loaded() or self.default_sheet is None:
            return
        sheet = self.get_default_page()
        if sheet is None:
            return
        # Auf das Wartungs-Blatt umschalten
        if self._book.GetCurrentPage() is not sheet:
            self._book.SetSelection(self.default_sheet)
        sheet.enable_autofilter(True)
        self.btn_toggle_autofilter.SetValue(True)
        for key in ('Q1', 'Q2', 'Q3', 'Q4'):
            col = self.col_idx.get(key, [-1, -1])[0]
            if col is not None and col >= 0:
                sheet.set_column_empty_filter(col)

    def load_servicefile(self, filename: str) -> None:
        if self.if_unsaved_on_close() == wx.ID_CANCEL:
            return
        self._book.Freeze()
        try:
            self.config.last_servicefile = filename
            self._book.load(filename)
        finally:
            self._book.Thaw()

    def restore_from_csv_dump(self, csv_text: str) -> None:
        """Stellt die Wartungstabelle aus einem CSV-Crash-Dump wieder her.

        Der CSV-Dump enthält Sektionen der Form:
            === Tabellenblatt: <Name> ===
            <Datenzeilen>

        Es wird kein Dateiname gesetzt (last_servicefile bleibt leer),
        um ein unbeabsichtigtes Überschreiben bestehender Dateien zu vermeiden.
        """
        import csv as _csv
        import io as _io
        if self.if_unsaved_on_close() == wx.ID_CANCEL:
            return
        self._book.Freeze()
        try:
            self.config.last_servicefile = ''
            self._book.create()
            reader = _csv.reader(_io.StringIO(csv_text), delimiter=';')
            rows = list(reader)
            # Sektionen aufteilen: Trennzeile '=== Tabellenblatt: <Name> ==='
            sections = []  # [(name, [rows])]
            cur_name = None
            cur_rows = []
            for row in rows:
                if row and row[0].startswith('=== Tabellenblatt:') and row[0].endswith('==='):
                    if cur_name is not None:
                        sections.append((cur_name, cur_rows))
                    cur_name = row[0][len('=== Tabellenblatt:'):].rstrip('=').strip()
                    cur_rows = []
                elif cur_name is not None:
                    cur_rows.append(row)
            if cur_name is not None:
                sections.append((cur_name, cur_rows))
            if not sections:
                # Kein Tabellenblatt-Marker: alles als ein Sheet behandeln
                sections = [('Tabelle 1', rows)]
            for sheet_name, sheet_rows in sections:
                # Leere Zeilen am Ende entfernen
                while sheet_rows and all(c == '' for c in sheet_rows[-1]):
                    sheet_rows.pop()
                if not sheet_rows:
                    continue
                n_cols = max((len(r) for r in sheet_rows), default=1)
                n_data = len(sheet_rows)
                sheet = self._book.add_sheet(sheet_name, n_data, n_cols)
                for r, row in enumerate(sheet_rows):
                    self.write_row(sheet, r, row)
        finally:
            self._book.Thaw()
        wx.CallAfter(self.on_servicefile_loaded)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def new_sheet(self):
        self._book.Freeze()
        self._book.add_sheet('Tabelle 1', 50, 20)
        self._book.Thaw()
        wx.CallAfter(self.on_servicefile_loaded)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_new_servicefile(self, event):
        event.Skip()
        wx.CallAfter(self.new_servicefile)

    def new_servicefile(self) -> None:
        if self.if_unsaved_on_close() == wx.ID_CANCEL:
            return
        self.config.last_servicefile = ''
        self._book.Freeze()
        self._book.create()
        self._book.add_sheet('Tabelle 1', 50, 20)
        self._book.Thaw()
        colours = tuple(repr(i) for i in self._book.get_colours()) or DEFAULT_COLOUR_CHOICES
        for ctrl in (self.gui_mg_colour, self.gui_txt_colour, self.gui_bg_colour):
            old_val = ctrl.GetStringSelection()
            ctrl.SetItems(colours)
            if old_val in colours:
                ctrl.SetStringSelection(old_val)
        self.gui_tb_service.EnableTool(ids.ID_SAVE_SERVICE_AS, True)
        self.gui_tb_service.EnableTool(ids.ID_CLOSE_SERVICE, True)
        self.gui_tb_service.EnableTool(ids.ID_COMPARE_SERVICE_TABLES, True)
        wx.CallAfter(self.gui_tb_service.Refresh)
        wx.CallAfter(self.on_servicefile_loaded)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def new_sheet_from_template(self):
        self._book.Freeze()
        self._book.create()
        self._book.load(self.find_path('Template.xlsx'))
        # self.find_and_set_default_sheet()
        self._book.Thaw()
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_new_servicefile_from_template(self, event):
        event.Skip()
        wx.CallAfter(self.new_servicefile_from_template)

    def new_servicefile_from_template(self):
        if self.if_unsaved_on_close() == wx.ID_CANCEL:
            return
        self.config.last_servicefile = ''
        self._book.Freeze()
        self._book.create()
        self._book.load(self.find_path('Template.xlsx'))
        self.find_and_set_default_sheet()
        self._book.Thaw()
        colours = tuple(repr(i) for i in self._book.get_colours()) or DEFAULT_COLOUR_CHOICES
        for ctrl in (self.gui_mg_colour, self.gui_txt_colour, self.gui_bg_colour):
            old_val = ctrl.GetStringSelection()
            ctrl.SetItems(colours)
            if old_val in colours:
                ctrl.SetStringSelection(old_val)
        self.gui_tb_service.EnableTool(ids.ID_SAVE_SERVICE_AS, True)
        self.gui_tb_service.EnableTool(ids.ID_CLOSE_SERVICE, True)
        self.gui_tb_service.EnableTool(ids.ID_COMPARE_SERVICE_TABLES, True)
        wx.CallAfter(self.gui_tb_service.Refresh)
        self.QueueEvent(NBPageChanged(page=self, id=0))
        self.set_default_service_page(0)

    def on_save(self, event):
        event.Skip()
        wx.CallAfter(self.save)

    def save(self):
        if self._book.is_loaded() and self._book.is_changed():
            last = self.config.last_servicefile
            # xls-Dateien werden nur gelesen, nicht geschrieben -> immer als
            # xlsx speichern ("Speichern unter" erzwingen, um Format/Namen
            # festzulegen).
            if not last or last.lower().endswith('.xls'):
                self.save_as()
            else:
                self.do_save()

    def do_save(self):
        try:
            self._book.save(self.config.last_servicefile)
            self.gui_tb_service.EnableTool(ids.ID_SAVE_SERVICE, True)
            wx.CallAfter(self.gui_tb_service.Refresh)
        except IOError as err:
            dlg = wx.MessageDialog(
                parent=self,
                message="Datei konnte nicht gespeichert werden!\n"
                        f"Meldung: {err.message}",
                caption="Fehler",
                style=wx.OK | wx.ICON_ERROR
            )
            dlg.ShowModal()
            dlg.Destroy()
        else:
            self.QueueEvent(NBPageUnchanged(page=self, id=0))

    def on_save_as(self, event):
        event.Skip()
        wx.CallAfter(self.save_as)

    def save_as(self):
        if not self._book.is_loaded():
            return
        dlg = wx.FileDialog(
            parent=self,
            message="Wartungstabelle speichern",
            defaultDir=self.config.last_path,
            wildcard=WILDCARD_SAVE,
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )
        rc = dlg.ShowModal()
        self.config.last_path = dlg.GetDirectory()
        path = dlg.GetPath()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return
        # Wartungstabellen werden ausschließlich im xlsx-Format geschrieben;
        # eine (versehentlich) andere Endung wird auf .xlsx normalisiert.
        root, ext = os.path.splitext(path)
        if ext.lower() != '.xlsx':
            path = root + '.xlsx'
        self.config.last_servicefile = path
        self.do_save()

    def if_unsaved_on_close(self):
        if self._book.is_loaded() and self._book.is_changed():
            dlg = MessageDialog(
                parent=self,
                message="Änderungen in der Wartungstabelle speichern?",
                caption="Achtung",
                style=wx.YES_NO | wx.CANCEL | wx.ICON_EXCLAMATION,
                wxid=ids.DLG_ASK_SAVE_SERVICEFILE
            )
            rc = dlg.ShowModal()
            dlg.Destroy()
            if rc == wx.ID_YES:
                self.save()
            if rc in [wx.ID_NO, wx.ID_YES]:
                self.close_servicefile()
            return rc
        return wx.ID_OK

    def on_open_servicefile(self, event) -> None:
        event.Skip()
        wx.CallAfter(self.open_servicefile)

    def open_servicefile(self) -> None:
        dlg = wx.FileDialog(
            parent=self,
            message='Wartungstabelle laden',
            wildcard=WILDCARD_OPEN,
            defaultDir=self.config.last_path,
            style=wx.FD_FILE_MUST_EXIST | wx.FD_OPEN
        )
        rc = dlg.ShowModal()
        fname = dlg.GetPath()
        self.config.last_path = dlg.GetDirectory()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return
        wx.CallAfter(self.load_servicefile, fname)

    def on_close_servicefile(self, event) -> None:
        event.Skip()
        wx.CallAfter(self.do_close_servicefile)

    def do_close_servicefile(self):
        if self.if_unsaved_on_close() == wx.ID_CANCEL:
            return
        self.close_servicefile()

    def close_servicefile(self):
        self._book.close()
        self.unmark_default_page()
        self.col_idx = EMPTY_COLUMN_IDX.copy()
        self.statusbar.SetStatusText('', 2)
        self.btn_toggle_autofilter.SetValue(False)
        self.gui_tb_service.EnableTool(ids.ID_SAVE_SERVICE, False)
        self.gui_tb_service.EnableTool(ids.ID_SAVE_SERVICE_AS, False)
        self.gui_tb_service.EnableTool(ids.ID_CLOSE_SERVICE, False)
        self.gui_tb_service.EnableTool(ids.ID_COMPARE_SERVICE_TABLES, False)
        self.QueueEvent(NBPageUnchanged(page=self, id=0))
        wx.CallAfter(self.gui_tb_service.Refresh)

    def add_sheet(self, *args, **kwargs) -> None:
        self._book.add_sheet(*args, **kwargs)

    def on_servicefile_closed(self, event):
        event.Skip()
        self.menubar.Enable(ids.ID_SERVICE_COLUMNS, False)
        self.menubar.Enable(ids.ID_COMPARE_SERVICE_TABLES, False)
        self.btn_toggle_autofilter.SetValue(False)
        self._update_freeze_widgets(None)

    def _get_current_sheet(self):
        """Gibt das aktuell sichtbare Sheet zurück oder None."""
        if not self._book.is_loaded():
            return None
        page = self._book.GetCurrentPage()
        return page if page else None

    def _update_freeze_widgets(self, sheet):
        """Synchronisiert NumCtrls und ToggleButtons mit dem aktuellen Sheet."""
        if not sheet:
            self.num_freeze_rows.SetRange(0, 0)
            self.num_freeze_rows.SetValue(0)
            self.num_freeze_rows.Enable(False)
            self.btn_freeze_rows.SetValue(False)
            self.btn_freeze_rows.Enable(False)
            self.num_freeze_cols.SetRange(0, 0)
            self.num_freeze_cols.SetValue(0)
            self.num_freeze_cols.Enable(False)
            self.btn_freeze_cols.SetValue(False)
            self.btn_freeze_cols.Enable(False)
            return

        max_rows = max(0, sheet.GetNumberRows() - 1)
        max_cols = max(10, sheet.GetNumberCols())
        frozen_rows = getattr(sheet, 'GetFrozenRows', lambda: 0)()
        frozen_cols = getattr(sheet, 'GetFrozenCols', lambda: 0)()

        self.num_freeze_rows.SetRange(0, max_rows)
        self.num_freeze_rows.SetValue(frozen_rows)
        self.num_freeze_rows.Enable(True)
        self.btn_freeze_rows.SetValue(frozen_rows > 0)
        self.btn_freeze_rows.Enable(True)

        self.num_freeze_cols.SetRange(0, max_cols)
        self.num_freeze_cols.SetValue(frozen_cols)
        self.num_freeze_cols.Enable(True)
        self.btn_freeze_cols.SetValue(frozen_cols > 0)
        self.btn_freeze_cols.Enable(True)

    def on_spinctrl_freeze_rows(self, event):
        if not self.btn_freeze_rows.GetValue():
            return
        sheet = self._get_current_sheet()
        if sheet is None:
            return
        rows = self.num_freeze_rows.GetValue() or 1
        rows = max(1, min(rows, sheet.GetNumberRows() - 1))
        cols = self.num_freeze_cols.GetValue() if self.btn_freeze_cols.GetValue() else 0
        sheet.FreezeTo(rows, cols)
        self.num_freeze_rows.SetValue(rows)

    def on_spinctrl_freeze_cols(self, event):
        if not self.btn_freeze_cols.GetValue():
            return
        sheet = self._get_current_sheet()
        if sheet is None:
            return
        cols = self.num_freeze_cols.GetValue() or 1
        cols = max(1, min(cols, sheet.GetNumberCols()))
        rows = self.num_freeze_rows.GetValue() if self.btn_freeze_rows.GetValue() else 0
        sheet.FreezeTo(rows, cols)
        self.num_freeze_cols.SetValue(cols)

    def on_sheet_changed_freeze(self, event):
        event.Skip()
        sheet = self._get_current_sheet()
        wx.CallAfter(self._update_freeze_widgets, sheet)
        if sheet:
            self.btn_toggle_autofilter.SetValue(sheet.is_autofilter_enabled())
        else:
            self.btn_toggle_autofilter.SetValue(False)

    def on_toggle_freeze_rows(self, event):
        sheet = self._get_current_sheet()
        if sheet is None:
            return
        if self.btn_freeze_rows.GetValue():
            rows = self.num_freeze_rows.GetValue() or 1
            rows = max(1, min(rows, sheet.GetNumberRows() - 1))
            cols = self.num_freeze_cols.GetValue() if self.btn_freeze_cols.GetValue() else 0
            sheet.SetGridFrozenBorderColour(wx.Colour(110, 85, 0))
            sheet.SetGridFrozenBorderPenWidth(4)
            sheet.FreezeTo(rows, cols)
            self.num_freeze_rows.SetValue(rows)
        else:
            cols = self.num_freeze_cols.GetValue() if self.btn_freeze_cols.GetValue() else 0
            sheet.FreezeTo(0, cols)
            self.num_freeze_rows.SetValue(0)

    def on_toggle_freeze_cols(self, event):
        sheet = self._get_current_sheet()
        if sheet is None:
            return
        if self.btn_freeze_cols.GetValue():
            cols = self.num_freeze_cols.GetValue() or 1
            cols = max(1, min(cols, sheet.GetNumberCols()))
            rows = self.num_freeze_rows.GetValue() if self.btn_freeze_rows.GetValue() else 0
            sheet.SetGridFrozenBorderColour(wx.Colour(110, 85, 0))
            sheet.SetGridFrozenBorderPenWidth(4)
            sheet.FreezeTo(rows, cols)
            self.num_freeze_cols.SetValue(cols)
        else:
            rows = self.num_freeze_rows.GetValue() if self.btn_freeze_rows.GetValue() else 0
            sheet.FreezeTo(rows, 0)
            self.num_freeze_cols.SetValue(0)

    def on_servicefile_loaded(self, event: wx.Event = None) -> None:
        if event:
            event.Skip()
        sheet = self._get_current_sheet()
        wx.CallAfter(self._update_freeze_widgets, sheet)
        if sheet:
            self.btn_toggle_autofilter.SetValue(sheet.is_autofilter_enabled())
        else:
            self.btn_toggle_autofilter.SetValue(False)

        self.menubar.Enable(int(ids.ID_SERVICE_COLUMNS), True)
        self.menubar.Enable(int(ids.ID_COMPARE_SERVICE_TABLES), True)
        self.statusbar.SetStatusText(os.path.basename(self.config.last_servicefile), 2)
        self.find_and_set_default_sheet()
        colours = tuple(repr(i) for i in self._book.get_colours()) or DEFAULT_COLOUR_CHOICES

        for ctrl in (self.gui_mg_colour, self.gui_txt_colour, self.gui_bg_colour):
            old_val = ctrl.GetStringSelection()
            ctrl.SetItems(colours)
            if old_val in colours:
                ctrl.SetStringSelection(old_val)

        self.gui_tb_service.EnableTool(ids.ID_SAVE_SERVICE, True)
        self.gui_tb_service.EnableTool(ids.ID_SAVE_SERVICE_AS, True)
        self.gui_tb_service.EnableTool(ids.ID_CLOSE_SERVICE, True)
        self.gui_tb_service.EnableTool(ids.ID_COMPARE_SERVICE_TABLES, True)
        self.QueueEvent(NBPageChanged(page=self, id=0))
        wx.CallAfter(self.gui_tb_service.Refresh)

    def is_loaded(self) -> bool:
        return self._book.is_loaded()

    def on_new_sheet_dropdown(self, event):
        if event.IsDropDownClicked():
            self.new_sheet_dropdown(event.GetEventObject())
        else:
            wx.CallAfter(self.new_servicefile_from_template)
        event.Skip()

    def new_sheet_dropdown(self, tb_service):
        art_provider = tb_service.GetArtProvider()

        tb_popup = aui.AuiToolBar(self, wx.ID_ANY, agwStyle=aui.AUI_TB_OVERFLOW)
        tb_popup.SetName('Service_NewSheet_Popup')
        tb_popup.Hide()

        bmp = get_bitmap('empty.png')
        menu_popup = [
            tb_popup.AddSimpleTool(
                tool_id=ids.ID_NEW_BOOK_EMPTY,
                label='Neue leere Tabelle',
                bitmap=bmp,
                short_help_string='Neue leere Tabelle',
                kind=aui.ITEM_NORMAL
            ),
            tb_popup.AddSimpleTool(
                tool_id=ids.ID_NEW_BOOK_TEMPLATE,
                label='Neue Tabelle von Vorlage',
                bitmap=bmp,
                short_help_string='Neue Tabelle von Vorlage',
                kind=aui.ITEM_NORMAL
            ),
            # Add additional menu items specific for the current device type
            *self.devices.get_new_sheet_popup(tb_popup)
        ]

        if self._book.is_loaded():
            menu_popup.extend([
                tb_popup.AddSeparator(),
                tb_popup.AddSimpleTool(
                    tool_id=ids.ID_NEW_SHEET_EMPTY,
                    label='Neues leeres Blatt',
                    bitmap=bmp,
                    short_help_string='Neues leeres Blatt',
                    kind=aui.ITEM_NORMAL
                ),
                tb_popup.AddSimpleTool(
                    tool_id=ids.ID_NEW_SHEET_TEMPLATE,
                    label='Neues Blatt von Vorlage',
                    bitmap=bmp,
                    short_help_string='Neues Blatt von Vorlage',
                    kind=aui.ITEM_NORMAL
                )
            ])

        rc = art_provider.ShowDropDown(tb_service, menu_popup)
        wx.CallAfter(self.do_after_new_sheet_popup, rc)

    def do_after_new_sheet_popup(self, popup_rc):
        match popup_rc:
            case ids.ID_NEW_BOOK_EMPTY:
                self.new_servicefile()
            case ids.ID_NEW_BOOK_TEMPLATE:
                self.new_servicefile_from_template()
            case ids.ID_NEW_SHEET_EMPTY:
                self.new_sheet()
            case ids.ID_NEW_SHEET_TEMPLATE:
                self.new_sheet_from_template()
            case ids.ID_NEW_SHEET_DEVICE:
                self.sheet_from_device(self.devices.create_servicefile)
            case ids.ID_MG_LIST_FROM_CONFIG:
                self.sheet_from_device(self.devices.create_mg_list)
            case ids.ID_STATISTIC:
                self.sheet_from_device(self.devices.create_statistic)

    def sheet_from_device(self, func):
        ok = func(self._book)
        if not ok:
            return
        new = not self._book.is_loaded()
        if new:
            if self.if_unsaved_on_close() == wx.ID_CANCEL:
                return
            self.config.last_servicefile = ''
            self._book.create()
        self._book.Freeze()
        self.find_and_set_default_sheet()
        self._book.Thaw()
        # self._book.Refresh()
        colours = tuple(repr(i) for i in self._book.get_colours()) or DEFAULT_COLOUR_CHOICES
        for ctrl in (self.gui_mg_colour, self.gui_txt_colour, self.gui_bg_colour):
            old_val = ctrl.GetStringSelection()
            ctrl.SetItems(colours)
            if old_val in colours:
                ctrl.SetStringSelection(old_val)
        self.gui_tb_service.EnableTool(ids.ID_SAVE_SERVICE_AS, True)
        self.gui_tb_service.EnableTool(ids.ID_CLOSE_SERVICE, True)
        self.gui_tb_service.EnableTool(ids.ID_COMPARE_SERVICE_TABLES, True)
        wx.CallAfter(self.gui_tb_service.Refresh)
        wx.CallAfter(self.on_servicefile_loaded)
        self.QueueEvent(NBPageChanged(page=self, id=0))

    @staticmethod
    def get_headers(sheet: Sheet) -> dict:
        """ return a dict with {columnNr : title} """
        cols = sheet.GetNumberCols()
        headers = {col: sheet.GetCellValue(0, col) for col in range(cols) if sheet.GetCellValue(0, col)}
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
            try:
                sheet = self._book.GetPage(sheet_idx)
            except:
                return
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

    def get_column_index(self, sheet: Sheet) -> dict:
        header_regex = HEADER_REGEX.copy()
        headers = self.get_headers(sheet)
        idx = EMPTY_COLUMN_IDX.copy()
        for nr, txt in headers.items():
            for key in header_regex:
                mtch = header_regex[key].match(txt)
                if mtch:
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
            if self.default_sheet < self._book.GetPageCount():
                return self._book.GetPage(self.default_sheet)
            else:
                # Index ungültig (z. B. nach Löschen von Seiten) – zurücksetzen
                self.default_sheet = None
        return None

    def get_current_page(self):
        return self._book.GetCurrentPage()

    def unmark_default_page(self) -> None:
        if self.default_sheet is not None:
            self._book.SetPageTextColour(self.default_sheet, wx.BLACK)
        self.gui_tb_service.EnableTool(ids.ID_COLOURIZE_MG, False)
        self.gui_mg_colour.Enable(False)
        wx.CallAfter(self.gui_tb_service.Refresh)

    def mark_default_page(self) -> None:
        if self.default_sheet is not None:
            self._book.SetPageTextColour(
                self.default_sheet,
                wx.ColourDatabase().Find('forest green')
            )
            self.gui_tb_service.EnableTool(ids.ID_COLOURIZE_MG, True)
            self.gui_mg_colour.Enable(True)
            wx.CallAfter(self.gui_tb_service.Refresh)

    def on_colourize_rows(self, event) -> None:
        event.Skip()
        wx.CallAfter(self.colourize_rows)

    @logger.log_it
    def colourize_rows(self):
        """ Meldergruppen abwechselnd farblich unterlegen. """
        device = self.devices
        book = self._book
        if not book.is_loaded() or self.default_sheet is None:
            logger.debug("colourize_rows: abgebrochen – kein Buch geladen oder kein Default-Sheet")
            return
        sheet = self.get_default_page()
        colidx = self.col_idx
        colour = self.gui_mg_colour.get_colour()
        rows = sheet.GetNumberRows()
        logger.debug("colourize_rows: %d Zeilen, Farbe=%s, colidx=%s", rows, colour, colidx)
        colorize = False
        try:
            prev_row_mg = sheet.GetCellValue(1, colidx['mg'][0])
            prev_row_em = sheet.GetCellValue(1, colidx['em'][0])
        except (ValueError, IndexError) as exc:
            logger.debug("colourize_rows: Startwert nicht lesbar – %s", exc)
            return
        sheet.Freeze()
        coloured_count = 0
        for row in range(2, rows):
            try:
                this_row_mg = sheet.GetCellValue(row, colidx['mg'][0])
                this_row_em = sheet.GetCellValue(row, colidx['em'][0])
            except ValueError:
                logger.debug("colourize_rows: Zeile %d übersprungen (ValueError)", row)
                continue
            if not device.is_same_group(prev_row_mg, prev_row_em, this_row_mg, this_row_em, ):
                colorize = not colorize
            if colorize:
                sheet.SetRowBackgroundColour(row, colour)
                coloured_count += 1
            prev_row_mg = this_row_mg
            prev_row_em = this_row_em
        sheet.Thaw()
        logger.debug("colourize_rows: fertig – %d von %d Zeilen eingefärbt", coloured_count, rows - 2)

    def on_column_mapping(self, _):
        wx.CallAfter(
            self.column_mapping_dialog,
            self._book.GetPageIndex(self._book.GetCurrentPage())
        )

    def column_mapping_dialog(self, sheet_idx: int) -> None:
        labels = dict()
        labels.update({'mg': "Meldergruppe (MG)"})
        labels.update({'em': "Melder (EM)"})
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
        persist_mgr = persist.PersistenceManager.Get()
        persist_mgr.RegisterAndRestore(dlg)
        if dlg.ShowModal() == wx.ID_OK:
            self.col_idx.update(dlg.get_header_values())
            self.set_default_service_page(sheet_idx)
        persist_mgr.SaveAndUnregister(dlg)
        dlg.Destroy()

    def on_column_inserted(self, event: wx.Event) -> None:
        pos = event.pos
        num_cols = event.num_cols
        sheet = event.GetEventObject()
        event.Skip()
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
        event.Skip()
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
        wx.CallAfter(self.tab_popup_menu, event.GetEventObject())
        event.Skip()

    def tab_popup_menu(self, tabctrl):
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

        menu.AppendSeparator()

        mn = menu.Append(wx.ID_ANY, f"Blatt '{lbl}' umbennen")
        menu.Bind(wx.EVT_MENU, lambda func: self.on_rename_sheet(sheet_idx), mn)

        tabctrl.PopupMenu(menu)
        menu.Destroy()

    @logger.log_it_with_return
    def find_cell(self, sheet: Sheet, fnd_mg: int, fnd_em: int) -> Union[int, None]:
        """ mg-em finden oder Fehler werfen wenn nicht gefunden """
        m = e = False
        colidx = self.col_idx
        row = None
        for row in range(sheet.GetNumberRows()):
            m = e = False
            try:
                mg2 = sheet.GetCellValue(row, colidx['mg'][0])
                em2 = sheet.GetCellValue(row, colidx['em'][0])

                if isinstance(fnd_mg, int):
                    mg2 = int(float(mg2))

                m = (mg2 == fnd_mg)

                if fnd_em:
                    if isinstance(fnd_em, int):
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

    def find_best_row(self, sheet: Sheet, mg: Union[int, str], em: Union[int, str]) -> int:
        """ Zeilennummer finden wo mg-em ein-/angefügt werden muss """
        row = 1
        rows = sheet.GetNumberRows()
        colidx = self.col_idx

        def get_val(r, c):
            val = sheet.GetCellValue(r, c)
            if val and isinstance(val, str):
                try:
                    return int(val.strip())
                except ValueError:
                    return val
            return val
        if isinstance(mg, str):
            mg = mg.strip()

        while row < rows:
            col = colidx['mg'][0]
            m = sheet.GetCellValue(row, col)  # get_val(row, col)
            if isinstance(mg, int):
                try:
                    m = int(float(m))
                except ValueError:
                    m = mg + 1

            if m is not None:
                if m == mg:
                    # MG gibts schon, jetzt EM vergleichen
                    ok = (row < rows) and (m == mg)
                    while ok:
                        e = sheet.GetCellValue(row, colidx['em'][0])
                        if isinstance(em, int):
                            try:
                                e = int(float(e))
                            except ValueError:
                                logger.warning(f'Konnte String nicht in Zahl konvertieren: {e} (MG: {mg}, EM: {em})')
                                e = -1
                        else:
                            e = e.strip()
                        if em == e or em < e or em is None:
                            break

                        row += 1
                        if row < rows:
                            m = sheet.GetCellValue(row, col)  # get_val(row, col)
                            if isinstance(mg, int):
                                try:
                                    m = int(float(m))
                                except ValueError:
                                    m = mg + 1
                        else:
                            break
                        ok = (row < rows) and (m == mg)
                    break
                elif not m or m > mg:
                    # MG gibts noch nicht, also neue Zeile einfügen vor m
                    break
            row += 1

        return row

    def update_item(
            self, sheet: Sheet, row: int, mg: int, em: int, dat: Any, entry: dict, itemidx: dict) -> None:
        itemcolidx = {col: key for key, (col, label) in itemidx.items()}
        for col in range(sheet.GetNumberCols()):
            if col in itemcolidx:
                val = sheet.GetCellValue(row, col)
                try:
                    value = entry[itemcolidx[col]]
                except KeyError:
                    value = val
                if not val:
                    sheet.SetValueAutoType(row, col, value)
                elif not val.strip():
                    sheet.SetValueAutoType(row, col, value)
        self.check_or_add_column(sheet)
        colidx = self.col_idx
        sheet.SetValueAutoType(row, colidx['mg'][0], mg)
        sheet.SetValueAutoType(row, colidx['em'][0], em)
        if dat:
            self.write_date_to_qcell(sheet, row, dat)

    def check_or_add_column(self, sheet: Sheet) -> None:
        if self.is_column_index_ok(self.col_idx):
            return
        for key in self.col_idx.keys():
            if self.col_idx[key][0] == -1:
                newcolnr = sheet.GetNumberCols()
                sheet.AppendCols(1)
                sheet.SetColLabelValue(newcolnr, key)
                self.col_idx.update({key: (newcolnr, key)})

    def write_date_to_qcell(self, sheet: Sheet, row: int, date: wx.DateTime) -> None:
        month = date.GetMonth()  # 0-based: 0=Jan, 11=Dez
        colidx = self.col_idx
        if month <= 2:       # Jan–Mär
            column = colidx["Q1"][0]
        elif month <= 5:     # Apr–Jun
            column = colidx["Q2"][0]
        elif month <= 8:     # Jul–Sep
            column = colidx["Q3"][0]
        elif month <= 11:    # Okt–Dez
            column = colidx["Q4"][0]
        else:
            raise ValueError
        sheet.SetValueAutoType(row, column, date)
        sheet.SetCellDtFormatStr(row, column, '%d.%m.%Y')

    def set_checked(self, sheet: Sheet, mg=0, em=0, dat=None) -> None:
        if mg is None or em == 0:
            return
        row = self.find_cell(sheet, mg, em)
        self.write_date_to_qcell(sheet, row, dat)

    def add_and_set_checked(self, sheet: Sheet, mg, em, dat, entry, itemidx):
        row = self.find_best_row(sheet, mg, em)
        sheet.InsertRows(row, 1)
        self.update_item(sheet, row, mg, em, dat, entry, itemidx)

    def on_delete_sheet(self, sheet_idx):
        self._book.DeletePage(sheet_idx)
        if sheet_idx == self.default_sheet:
            self.unmark_default_page()
            self.find_and_set_default_sheet()
        elif self.default_sheet is not None and sheet_idx < self.default_sheet:
            # Eine Seite vor dem Default-Sheet wurde gelöscht → Index anpassen
            self.default_sheet -= 1

    def on_rename_sheet(self, sheet_idx):
        old_label =  self._book.GetPageText(sheet_idx)
        dlg = wx.TextEntryDialog(
            parent=self,
            message=f"Blatt '{old_label}' umbennen in:",
            caption="Blatt umbennen",
            value=old_label
        )
        rc = dlg.ShowModal()
        if rc != wx.ID_OK:
            return
        new_label = dlg.GetValue()
        if new_label:
            self._book.SetPageText(sheet_idx, new_label)

    def on_compare_service_tables(self, event):
        event.Skip()
        wx.CallAfter(self.compare_service_tables)

    def compare_service_tables(self):
        """Aktuelle Wartungstabelle mit einer externen xlsx-Datei (Tabelle) vergleichen.

        Vergleicht die Zeilen anhand ihrer MG/EM-Schlüssel (Präsenz, nicht Inhalte).
        Zeilen, die nur in einer der beiden Tabellen vorhanden sind, werden in einem
        Meld-artigen Diff-Dialog farbig hervorgehoben. Alle weiteren Spalten werden
        zur Information mit angezeigt.
        Bei mehreren Tabellenblättern in der Zieldatei kann der Benutzer das zu
        vergleichende Blatt auswählen.
        """
        import openpyxl

        if not self._book.is_loaded() or self.default_sheet is None:
            dlg = wx.MessageDialog(
                parent=self,
                message='Es ist keine Wartungstabelle geladen\n'
                        'oder kein Standard-Blatt festgelegt.',
                caption='Kein Standard-Blatt',
                style=wx.OK | wx.ICON_EXCLAMATION
            )
            dlg.ShowModal()
            dlg.Destroy()
            return

        if not self.is_column_index_ok(self.col_idx):
            dlg = wx.MessageDialog(
                parent=self,
                message='Die aktuelle Tabelle hat keine erkennbaren MG/EM-Spalten.\n'
                        'Bitte zuerst das Spalten-Mapping prüfen.',
                caption='Fehler',
                style=wx.OK | wx.ICON_ERROR
            )
            dlg.ShowModal()
            dlg.Destroy()
            return

        # Externe xlsx-Datei auswählen
        dlg = wx.FileDialog(
            parent=self,
            message='Vergleichsdatei auswählen...',
            wildcard=WILDCARD_OPEN,
            defaultDir=self.config.last_path if hasattr(self.config, 'last_path') else '',
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
        )
        rc = dlg.ShowModal()
        ext_path = dlg.GetPath()
        if hasattr(self.config, 'last_path'):
            self.config.last_path = dlg.GetDirectory()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return

        # Externe Datei mit openpyxl öffnen
        try:
            wb = openpyxl.load_workbook(ext_path, read_only=True, data_only=True)
        except Exception as exc:
            dlg = wx.MessageDialog(
                parent=self,
                message=f'Die Datei konnte nicht geöffnet werden:\n{exc}',
                caption='Fehler',
                style=wx.OK | wx.ICON_ERROR
            )
            dlg.ShowModal()
            dlg.Destroy()
            return

        sheet_names = wb.sheetnames
        if not sheet_names:
            dlg = wx.MessageDialog(
                parent=self,
                message='Die Datei enthält keine Tabellenblätter.',
                caption='Fehler',
                style=wx.OK | wx.ICON_ERROR
            )
            dlg.ShowModal()
            dlg.Destroy()
            wb.close()
            return

        # Bei mehreren Sheets: Auswahl
        if len(sheet_names) == 1:
            chosen_sheet_name = sheet_names[0]
        else:
            dlg = SingleChoiceDialog(
                self, ids.DLG_SINGLECHOICE,
                'Mehrere Tabellenblätter in der Vergleichsdatei.\n'
                'Bitte ein Tabellenblatt auswählen:',
                'Tabellenblatt wählen',
                choices=sheet_names
            )
            if dlg.ShowModal() != wx.ID_OK:
                dlg.Destroy()
                wb.close()
                return
            chosen_sheet_name = dlg.get_string_selection()
            dlg.Destroy()

        ext_ws = wb[chosen_sheet_name]

        # Externe Tabelle in dict einlesen: {(mg, em): {col_header: value}}
        ext_rows_raw = list(ext_ws.iter_rows(values_only=True))
        wb.close()

        if not ext_rows_raw:
            dlg = wx.MessageDialog(
                parent=self,
                message='Das gewählte Tabellenblatt ist leer.',
                caption='Fehler',
                style=wx.OK | wx.ICON_ERROR
            )
            dlg.ShowModal()
            dlg.Destroy()
            return

        # Kopfzeile der externen Tabelle ermitteln (erste nicht-leere Zeile)
        ext_header_row = ext_rows_raw[0]
        ext_headers = {col: str(val).strip() if val is not None else ''
                       for col, val in enumerate(ext_header_row)}

        # MG/EM-Spalten in externer Tabelle per HEADER_REGEX finden
        ext_mg_col = ext_em_col = None
        header_regex = HEADER_REGEX.copy()
        for col, txt in ext_headers.items():
            if not txt:
                continue
            for key in list(header_regex.keys()):
                if header_regex[key].match(txt):
                    if key == 'mg':
                        ext_mg_col = col
                    elif key == 'em':
                        ext_em_col = col
                    del header_regex[key]
                    break

        if ext_mg_col is None or ext_em_col is None:
            dlg = wx.MessageDialog(
                parent=self,
                message='Das externe Tabellenblatt hat keine erkennbaren MG/EM-Spalten.',
                caption='Fehler',
                style=wx.OK | wx.ICON_ERROR
            )
            dlg.ShowModal()
            dlg.Destroy()
            return

        def _to_num(val):
            """Wert in Zahl konvertieren, falls möglich."""
            if val is None:
                return None
            try:
                return int(float(str(val).strip()))
            except (ValueError, TypeError):
                return str(val).strip() if val != '' else None

        # Externe Tabelle als dict aufbauen: {(mg, em): {header: value}}
        ext_data = {}
        for raw_row in ext_rows_raw[1:]:
            mg_val = _to_num(raw_row[ext_mg_col] if ext_mg_col < len(raw_row) else None)
            em_val = _to_num(raw_row[ext_em_col] if ext_em_col < len(raw_row) else None)
            if mg_val is None and em_val is None:
                continue
            row_dict = {ext_headers[c]: (str(raw_row[c]).strip() if raw_row[c] is not None else '')
                        for c in range(len(raw_row)) if c in ext_headers and ext_headers[c]}
            ext_data[(mg_val, em_val)] = row_dict

        # Aktuelle Tabelle auslesen
        cur_sheet: Sheet = self.get_default_page()
        cur_col_idx = self.col_idx
        mg_col = cur_col_idx['mg'][0]
        em_col = cur_col_idx['em'][0]
        cur_headers = self.get_headers(cur_sheet)
        nrows = cur_sheet.GetNumberRows()

        cur_data = {}
        for row in range(1, nrows):  # Zeile 0 = Kopfzeile
            mg_val = _to_num(cur_sheet.GetCellValue(row, mg_col))
            em_val = _to_num(cur_sheet.GetCellValue(row, em_col))
            if mg_val is None and em_val is None:
                continue
            row_dict = {cur_headers[c]: cur_sheet.GetCellValue(row, c)
                        for c in cur_headers}
            cur_data[(mg_val, em_val)] = row_dict

        # Alle Spalten-Überschriften (Vereinigung, ohne MG/EM) – nur für die Anzeige
        mg_header = cur_col_idx['mg'][1]
        em_header = cur_col_idx['em'][1]
        skip_headers = {mg_header, em_header}

        cur_content_headers = [h for c, h in sorted(cur_headers.items())
                                if h not in skip_headers]
        ext_content_headers = [h for c, h in sorted(ext_headers.items())
                                if h not in {ext_headers[ext_mg_col], ext_headers[ext_em_col]}]
        all_content_headers = list(dict.fromkeys(cur_content_headers + ext_content_headers))

        # Vergleich – nur MG/EM-Schlüssel auf Präsenz prüfen
        import os as _os
        ext_name = _os.path.basename(ext_path)
        cur_name = self._book.GetPageText(self.default_sheet)

        diff_rows = self._compare_table_keys(cur_data, ext_data, all_content_headers)

        # Ergebnis im Meld-artigen Dialog anzeigen
        dlg = _ServiceTableDiffDialog(
            self, cur_name, ext_name, diff_rows, all_content_headers
        )
        if dlg.ShowModal() == wx.ID_OK:
            selected = dlg.get_selected_rows()
            if selected:
                self._apply_diff_selections(selected, all_content_headers)
        dlg.Destroy()

    def _apply_diff_selections(
        self, selected_rows: list, all_content_headers: list
    ) -> None:
        """Übernimmt ausgewählte Diff-Zeilen in die aktuelle Wartungstabelle.

        only_ext  → Zeile in die Tabelle einfügen.
        only_cur  → Zeile aus der Tabelle löschen.
        """
        cur_sheet = self.get_default_page()
        if cur_sheet is None:
            return

        colidx   = self.col_idx
        mg_col   = colidx['mg'][0]
        em_col   = colidx['em'][0]
        mg_hdr   = colidx['mg'][1]
        em_hdr   = colidx['em'][1]
        cur_hdrs = self.get_headers(cur_sheet)           # {col_nr: header_text}
        hdr_to_col = {h: c for c, h in cur_hdrs.items()}  # {header_text: col_nr}

        additions = [(mg, em, ext_row)
                     for mg, em, kind, _, ext_row in selected_rows if kind == 'only_ext']
        deletions = [(mg, em)
                     for mg, em, kind, _, _ in selected_rows if kind == 'only_cur']

        self._book.Freeze()
        try:
            # ── Zeilen einfügen (only_ext) ─────────────────────────────
            for mg, em, ext_row in additions:
                row = self.find_best_row(cur_sheet, mg, em)
                cur_sheet.InsertRows(row, 1)
                cur_sheet.SetValueAutoType(row, mg_col, mg)
                cur_sheet.SetValueAutoType(row, em_col, em)
                for hdr, col in hdr_to_col.items():
                    if hdr in (mg_hdr, em_hdr):
                        continue
                    val = ext_row.get(hdr, '')
                    if val:
                        cur_sheet.SetValueAutoType(row, col, val)

            # ── Zeilen löschen (only_cur) – von unten nach oben ────────
            rows_to_delete = []
            for mg, em in deletions:
                try:
                    row = self.find_cell(cur_sheet, mg, em)
                    rows_to_delete.append(row)
                except (XlMgNotFound, XlEmNotFound):
                    pass
            for row in sorted(rows_to_delete, reverse=True):
                cur_sheet.DeleteRows(row, 1)
        finally:
            self._book.Thaw()

        from ..atlevents import NBPageChanged
        self.QueueEvent(NBPageChanged(page=self, id=0))

    @staticmethod
    def _compare_table_keys(cur_data: dict, ext_data: dict, all_content_headers: list) -> list:
        """Vergleicht zwei Tabellen-Dicts {(mg, em): {header: value}} anhand der
        MG/EM-Schlüssel (nur Präsenz) und gibt eine Liste von Diff-Einträgen zurück.

        Rückgabe: Liste von (mg, em, kind, cur_row_dict, ext_row_dict)
            kind – 'only_cur' | 'only_ext'
            *_row_dict – vollständige Zeile der jeweiligen Seite oder {}
        """
        all_keys = sorted(
            set(cur_data.keys()) | set(ext_data.keys()),
            key=lambda k: (k[0] if isinstance(k[0], (int, float)) else 0,
                           k[1] if isinstance(k[1], (int, float)) else 0)
        )
        diff_rows = []
        for key in all_keys:
            mg_val, em_val = key
            in_cur = key in cur_data
            in_ext = key in ext_data

            if in_cur and not in_ext:
                diff_rows.append((mg_val, em_val, 'only_cur', cur_data[key], {}))
            elif in_ext and not in_cur:
                diff_rows.append((mg_val, em_val, 'only_ext', {}, ext_data[key]))
            # Beide vorhanden → kein Unterschied im Schlüssel, wird nicht angezeigt
        return diff_rows

    def on_fill_servicefile(self, event):
        event.Skip()
        wx.CallAfter(self.fill_servicefile)

    def fill_servicefile(self):
        """ geprüfte Melder in Wartungs-Tabelle eintragen """

        dlg = FillServiceDialog(self)
        persist_mgr = persist.PersistenceManager.Get()
        persist_mgr.RegisterAndRestore(dlg)
        rc = dlg.ShowModal()
        persist_mgr.SaveAndUnregister(dlg)
        dat1, dat2 = dlg.get_dates()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return

        if not self._book.is_loaded():
            self.new_servicefile_from_template()
            wx.Yield()

        if self.default_sheet is None:
            dlg = wx.MessageDialog(
                parent=self,
                message="Es wurde kein Blatt als Wartungstabelle festgelegt.",
                caption="Fehler",
                style=wx.OK | wx.ICON_ERROR
            )
            dlg.ShowModal()
            dlg.Destroy()
            return

        if not self.is_column_index_ok(self.col_idx):
            dlg = wx.MessageDialog(
                parent=self,
                message="Die Tabelle erfüllt nicht die Anforderungen.\n"
                "Das ausfüllen der Wartungstabelle kann nicht\n"
                "fortgesetzt werden.",
                caption="Fehler",
                style=wx.OK | wx.ICON_ERROR
            )
            dlg.ShowModal()
            dlg.Destroy()
            return

        wx.CallAfter(self._do_fill_servicefile, dat1, dat2)

    def _do_fill_servicefile(self, dat1, dat2):
        # self.parent.set_timed_status_text(u"Die Wartungs-Tabelle wird ausgefüllt...")

        device = self.devices
        found = {}
        dnf_mg = {}
        dnf_em = {}
        checked = 0
        gui_loglist = wx.FindWindowById(ids.ID_LOGLIST)
        config = self.config

        loglist = gui_loglist.GetObjects()
        sheet = self.get_default_page()
        self._book.Freeze()
        service_filter = config.service_filter[str(device)]
        for entry in loglist:
            if entry['event'] in service_filter:
                mg, em = device.get_mg_em_from_entry(entry)
                if mg is not None:
                    try:
                        rc = entry['datum'].IsBetween(dat1, dat2)
                    except AssertionError:
                        rc = False
                    if rc:
                        checked += 1
                        try:
                            self.set_checked(sheet, mg, em, entry['datum'])
                        except XlMgNotFound as err:
                            if isinstance(mg, int):
                                ky = f"{err.MG:04}-{err.EM:02}"
                            else:
                                ky = f"{err.MG}-{err.EM}"
                            try:
                                dnf_mg[ky].append(entry)
                            except KeyError:
                                dnf_mg.update({ky: [entry, ]})
                        except XlEmNotFound as err:
                            if isinstance(mg, int):
                                if err.EM:
                                    ky = f"{err.MG:04}-{err.EM:02}"
                                else:
                                    ky = f"{err.MG:04}"
                            else:
                                ky = f"{err.MG}-{err.EM}"
                            try:
                                dnf_em[ky].append(entry)
                            except KeyError:
                                dnf_em.update({ky: [entry, ]})
                        else:
                            if isinstance(mg, int):
                                if em:
                                    ky = f"{mg:04}-{em:02}"
                                else:
                                    ky = f"{mg:04}"
                            else:
                                ky = f"{mg}-{em}"
                            found.update({ky: None})
                            # else:
                            # print "-----------------------"
                            # print "nicht im Bereich"
                            # print 'dat1:',dat1
                            # print 'dat:', entry["Datum"]
                            # print 'dat2:',dat2
                            # else:
                            # print 'keine MG-EM.'

        self._book.Thaw()
        dat = wx.DateTime().Now()
        daystr = dat.Format()  # '%d.%m.%Y')

        dlg = wx.MessageDialog(
            parent=self,
            message=f"Prüfungsergebnis\nStand: {daystr}\n"
            f"-------------------------------\n"
            f"Einträge in der Ereignisliste: {len(loglist)}\n"
            f"Meldungen bearbeitet: {checked:5}\n"
            f"Geprüfte Melder     : {len(found) + len(dnf_mg) + len(dnf_em):5}\n"
            f"eingetragene Melder : {len(found):5}\n"
            f"nicht gefundene MG  : {len(dnf_mg):5}\n"
            f"nicht gefundene EM  : {len(dnf_em):5}\n",
            caption="Wartungs-Tabelle ausfüllen beendet",
            style=wx.OK
        )
        dlg.ShowModal()
        dlg.Destroy()

        notfound = dnf_mg
        notfound_keys = notfound.keys()
        for key in dnf_em:
            if key in notfound_keys:
                notfound[key].append(dnf_em[key])
            else:
                notfound.update({key: dnf_em[key]})

        if len(notfound) > 0:
            keylst = list(notfound.keys())
            dlg = ItemsPickerDialog(
                parent=self,
                title="Für die faulen :-)",
                info="Fehlende Melder in die Liste eintragen?",
                items=keylst,
                selected=keylst
            )
            if dlg.ShowModal() == wx.ID_OK:
                selections = dlg.get_selections()
                # self.parent.set_timed_status_text(u"Wartungstabelle ergänzen...")

                self._book.Freeze()
                extra_items = self.get_extra_items(sheet, device.get_extra_items())
                for key in selections:
                    entry = notfound[key][0]
                    mg, em = device.get_mg_em_from_entry(entry)
                    self.add_and_set_checked(sheet, mg, em, entry['datum'], entry, extra_items)
                    # for idx in range(1, len(notfound[key])):
                    #     entry = notfound[key][idx]
                        # mg, em = device.get_mg_em_from_entry(entry)
                        # self.set_checked(sheet, mg, em, entry['datum'])
                self._book.Thaw()
            dlg.Destroy()
        # self.parent.set_timed_status_text("Fertig.")

    def get_extra_items(self, sheet, link_items):
        if not link_items:
            return {}
        free_col_idx = {i: (-1, '') for i in link_items.keys()}
        colidx = self.col_idx
        headers = self.get_headers(sheet)
        for key in colidx:
            headers.pop(colidx[key][0], None)
        dlg = LinkColumnsDialog(
            self,
            # wx.GetApp().AppDisplayName,
            info='Zuordnung weiterer Tabellenspalten möglich',
            headers=headers,
            colidx=free_col_idx,
            labels=link_items,
            flags=LCD_ALLOW_NONE
        )
        dlg.ShowModal()
        extra_items = dlg.get_header_values()
        extra_items.pop(-1, None)
        dlg.Destroy()
        return extra_items

    def on_reviewer_report(self, event) -> None:
        event.Skip()
        wx.CallAfter(self.reviewer_report)

    def reviewer_report(self) -> None:
        self._book.Freeze()
        if not self._book.is_loaded():
            self.config.last_servicefile = ''
            self._book.create()
        date_ctrl: DatePickerCtrl = wx.FindWindowById(ids.ID_REVIEW_DATE)
        gui_loglist: LoglistDV = wx.FindWindowById(ids.ID_LOGLIST)
        date: wx.DateTime = date_ctrl.GetValue()
        items = gui_loglist.GetObjects()
        sheet = self._book.add_sheet(f"Prüfbericht {date.Format('%d.%m.%Y')}", 0, 15)
        self.on_servicefile_loaded()
        event_filter = self.config.service_filter[str(self.devices)]
        self.create_review_report(sheet, date, items, event_filter)
        self._book.Thaw()
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def create_review_report(self, sheet: Sheet, review_date: wx.DateTime, loglist: list, event_filter: list):
        check_list = dict()
        for entry in loglist:
            if entry['event'] in event_filter:
                entry_date = entry['datum']
                if entry_date.IsSameDate(review_date):
                    mg, em = self.devices.get_mg_em_from_entry(entry)
                    mg = str(mg)
                    em = str(em)
                    key = mg + '-' + em
                    if key in check_list:
                        # cnt = check_list[key]['count'] + 1
                        # first = check_list[key]['first']
                        check_list.update({
                            key: {
                                'mg': mg,  # entry['event'],
                                'em': em,  # entry['event'],
                                'type': entry["Typ"] if 'Typ' in entry else '',
                                'count': check_list[key]['count'] + 1,  # cnt,
                                'first': check_list[key]['first'],  # first,
                                'last': entry["Uhrzeit"].FormatTime(),
                                'mgtext': entry["MGText"] if 'MGText' in entry else '',
                                'emtext': entry["EMText"] if 'EMText' in entry else '',
                            }
                        })
                    else:
                        check_list.update({
                            key: {
                                'mg': mg,  # entry['event'],
                                'em': em,  # entry['event'],
                                'type': entry["Typ"] if 'Typ' in entry else '',
                                'count': 1,
                                'first': entry["Uhrzeit"].FormatTime(),
                                'last': '',
                                'mgtext': entry["MGText"] if 'MGText' in entry else '',
                                'emtext': entry["EMText"] if 'EMText' in entry else '',
                            }
                        })

        self.write_row(
            sheet=sheet,
            row=0,
            values=[
                'Meldergruppe',
                'Melder',
                'Typ',
                'erste Auslösung',
                'letzte Auslösung',
                'Anzahl Auslösungen',
                'Gruppentext',
                'Meldertext'
            ]
        )
        for row, item in enumerate(check_list.values()):
            line = [
                item['mg'],
                item['em'],
                item['type'],
                item['first'],
                item['last'],
                str(item['count']),
                item['mgtext'],
                item['emtext']
            ]
            self.write_row(sheet, row + 1, line)
        sheet.SetDefaultCellAlignment(wx.ALIGN_CENTER_HORIZONTAL, wx.ALIGN_CENTER_VERTICAL)
        sheet.AutoSizeColumns()

        dlg = wx.MessageDialog(
            parent=self,
            message=
            f"Prüfliste vom {review_date.Format('%d.%m.%Y')} wurde erstellt.\n"
            f"Geprüfte Melder     : {len(check_list):5}\n",
            caption="Fertig",
            style=wx.OK
        )
        dlg.ShowModal()
        dlg.Destroy()

    @staticmethod
    def write_row(sheet, row, values):
        rows = sheet.GetNumberRows()
        cols = sheet.GetNumberCols()
        nval = len(values)
        if nval >= cols:
            sheet.AppendCols(nval - cols)
        if row >= rows:
            sheet.AppendRows(1)
            row = rows
        for col in range(nval):
            sheet.SetValueAutoType(row, col, values[col])

    def find_path(self, fname):
        """ Pfad für Vorlagedatei ermitteln: Programmpfad oder Appdata. """
        filename = os.path.join(get_user_documents_dir(), fname)
        if not os.path.isfile(filename):
            filename = os.path.join(get_user_data_dir(), fname)
            if not os.path.isfile(filename):
                filename = os.path.join(get_prog_dir(), fname)
                if not os.path.isfile(filename):
                    dlg = wx.MessageDialog(
                        self.toplevel,
                        message=f'Die Vorlage {fname} wurde nicht gefunden. Diese muss\n'
                        f'in einem der folgenden Ordner liegen:\n\n'
                        f'{get_user_documents_dir()}\n'
                        f'{get_user_data_dir()}\n'
                        f'{get_prog_dir()}',
                        caption="Achtung",
                        style=wx.OK | wx.ICON_ERROR
                    )
                    dlg.ShowModal()
                    dlg.Destroy()
                    filename = None
        return filename
