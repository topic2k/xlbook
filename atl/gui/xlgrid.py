# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import re
from collections import OrderedDict

import xlbook
import wx

from .dialogs import SingleChoiceDialog
from ..ids import ids
from .. import logger


HEADER_REGEX = dict(
    MG=re.compile(r'(?i)(\AM)?(?(1)((elder)?)).?G(?(1)(ruppe)?|(ruppe)+)\Z'),
    EM=re.compile(r'(?i)\A(E)?(?(1)((inzel)?)).?M(?(1)(elder)?|(elder)+)\Z'),
    Q1=re.compile(r'(?i)\A(1)+?.*?(Q)+.*\Z'),
    Q2=re.compile(r'(?i)\A(2)+?.*?(Q)+.*\Z'),
    Q3=re.compile(r'(?i)\A(3)+?.*?(Q)+.*\Z'),
    Q4=re.compile(r'(?i)\A(4)+?.*?(Q)+.*\Z'),
)

EMPTY_COLUMN_IDX = OrderedDict(
    # key: [Spalten-Nr, Spalten-Titel]
    MG=[-1, -1],
    EM=[-1, -1],
    Q1=[-1, -1],
    Q2=[-1, -1],
    Q3=[-1, -1],
    Q4=[-1, -1],
)


class XlMgNotFound(Exception):
    def __init__(self, mg, em):
        self.MG = mg
        self.EM = em

    def __str__(self):
        return 'Gruppe %04d wurde nicht in der Tabelle gefunden.' % self.MG

    def __repr__(self):
        return 'Gruppe %04d wurde nicht in der Tabelle gefunden.' % self.MG


class XlEmNotFound(Exception):
    def __init__(self, mg, em):
        self.MG = mg
        self.EM = em

    def __str__(self):
        return 'Melder %04d/%02d wurde nicht in der Tabelle gefunden.' % (
            self.MG, self.EM
        )

    def __repr__(self):
        return 'Melder %04d/%02d wurde nicht in der Tabelle gefunden.' % (
            self.MG, self.EM
        )


class BookCtrl(xlbook.Book):
    def __init__(self, parent):
        super().__init__(parent=parent, id=ids.ID_XLBOOK)
        self.toplevel = parent.GetTopLevelParent()
        self.toplevel.Bind(wx.EVT_TOOL, self.on_open, id=ids.ID_OPEN_SERVICE)
        self.toplevel.Bind(wx.EVT_TOOL, self.on_close, id=ids.ID_CLOSE_SERVICE)
        self.default_sheet = None
        self.col_idx = EMPTY_COLUMN_IDX.copy()

    @logger.log_it
    def on_open(self, event):
        event.Skip()
        dlg = wx.FileDialog(
            parent=None,
            message='Wartungstabelle laden',
            style=wx.FD_FILE_MUST_EXIST | wx.FD_OPEN
        )
        rc = dlg.ShowModal()
        if rc != wx.ID_OK:
            return
        pth = dlg.GetPath()  # fname with path
        dlg.Destroy()
        wx.CallAfter(self.open, pth)

    @logger.log_it
    def open(self, fname):
        self.LoadBook(fname)

    @logger.log_it
    def on_close(self, event):
        event.Skip()
        self.CloseBook()

    @logger.log_it
    def new_service_file(self, filename):
        if not filename:
            return
        # TODO: result = self.AskSaveChanges()
        # if not result:
        #     return
        self.Freeze()
        self.LoadBook(filename)
        self.Thaw()
        self.toplevel.GetStatusBar().SetStatusText('* <neue Datei>', 2)
        self.toplevel.app_cfg.Write('ServiceFile', '')
        self.toplevel.app_cfg.Flush()

    @logger.log_it
    def get_headers(self, sheet):
        """ return a dict with {columnNr : title} """
        # headers = {}
        cols = sheet.GetNumberCols()
        # [sheet.GetCellValue(0, col) for col in range(cols)]
        headers = {col: sheet.GetCellValue(0, col) for col in range(cols)}
        # for col in range(cols):
        #     headers[col] = sheet.GetCellValue(0, col)
        return headers

    @logger.log_it
    def find_and_set_default_service_sheet(self):
        # Im Workbook nach einem Blatt mit den nötigen Spalten suchen.
        #
        old_default = self.default_sheet  # get_default_page(gridxl)
        sheets = {}
        for sheetIdx in range(self.GetPageCount()):
            label = self.GetPageText(sheetIdx)
            if self.has_default_columns(sheetIdx):
                sheets.update({label: sheetIdx})

        if len(sheets) == 1:
            self.set_default_service_page(0)
        elif len(sheets) > 1:
            dlg = SingleChoiceDialog(
                self, ids.DLG_SINGLECHOICE,
                'Mehrere passende Tabellen gefunden.\n'
                'Bitte eine Tabelle auswählen:',
                'Wartungstabelle', choices=sheets.keys()
            )
            if dlg.ShowModal() != wx.ID_OK:
                self.set_default_service_page(old_default)
            else:
                self.set_default_service_page(sheets[dlg.get_string_selection()])
        else:
            self.set_default_service_page(old_default)

    @logger.log_it
    def set_default_service_page(self, sheet_idx=None):
        if self.default_sheet is not None:
            self.unmark_default_page()
        if sheet_idx is None:
            self.default_sheet = None
            col_idx = EMPTY_COLUMN_IDX.copy()
        else:
            self.default_sheet = sheet_idx
            sheet = self.GetPage(sheet_idx)
            col_idx = self.get_column_index(sheet)
            self.mark_default_page()
        self.col_idx.update(col_idx)

    @logger.log_it_with_return
    def has_default_columns(self, sheet_idx=None):
        # Überprüfen ob das angegebene Blatt oder das aktuelle
        # die nötigen Spalten enthält.
        # returns: True/False
        if sheet_idx is None:
            sheet = self.GetCurrentPage()
        else:
            sheet = self.GetPage(sheet_idx)
        col_idx = self.get_column_index(sheet)
        if self.is_column_index_ok(col_idx):
            return True
        return False

    @logger.log_it_with_return
    def get_column_index(self, sheet):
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

    @logger.log_it_with_return
    def is_column_index_ok(self, colidx):
        """ Überprüft ob alle erforderlichen Spalten zugeordnet sind. """
        if -1 in [nr for nr, txt in colidx.values()]:
            return False
        return True

    @logger.log_it_with_return
    def get_default_page(self):
        if self.default_sheet is not None:
            return self.GetPage(self.default_sheet)
        else:
            return None

    def unmark_default_page(self):
        if self.defaultSheet is not None:
            self.SetPageTextColour(self.default_sheet, wx.BLACK)

    def mark_default_page(self):
        logger.debug('mark_default_page')
        if self.default_sheet is not None:
            self.SetPageTextColour(
                self.default_sheet,
                wx.ColourDatabase().Find('forest green')
            )

    @logger.log_it_with_return
    def find_cell(self, fnd_mg, fnd_em):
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
                    mg2 = int(float(mg2))
                if mg2 == fnd_mg:
                    m = True

                if fnd_em:
                    if type(fnd_em) == int:
                        em2 = int(float(em2))
                    if em2 == fnd_em:
                        e = True
                else:
                    # für MG ohne EM
                    if em2 in (None, 1, '1', ''):
                        e = True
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
    def find_best_row(self, mg, em):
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

    @logger.log_it
    def update_item(self, row, mg, em, dat, entry, itemidx):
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

    @logger.log_it
    def check_or_add_column(self):
        if self.is_column_index_ok(self.col_idx):
            return
        sheet = self.get_default_page()
        for key in self.col_idx.keys():
            if self.col_idx[key][0] == -1:
                newcolnr = sheet.GetNumberCols()
                sheet.AppendCols(1)
                sheet.SetColLabelValue(newcolnr, key)
                self.col_idx.update({key: (newcolnr, key)})

    @logger.log_it
    def write_date_to_qcell(self, row, dat):
        year = dat.GetYear()
        colidx = self.col_idx
        if dat.IsBetween(
            wx.DateTimeFromDMY(1, 0, year),
            wx.DateTimeFromDMY(31, 2, year)
        ):
            column = colidx["Q1"][0]
        elif dat.IsBetween(
            wx.DateTimeFromDMY(1, 3, year),
            wx.DateTimeFromDMY(30, 5, year)
        ):
            column = colidx["Q2"][0]
        elif dat.IsBetween(
            wx.DateTimeFromDMY(1, 6, year),
            wx.DateTimeFromDMY(30, 8, year)
        ):
            column = colidx["Q3"][0]
        elif dat.IsBetween(
            wx.DateTimeFromDMY(1, 9, year),
            wx.DateTimeFromDMY(31, 11, year)
        ):
            column = colidx["Q4"][0]
        else:
            raise ValueError
        self.get_default_page().SetCellValueAs(row, column, dat)
