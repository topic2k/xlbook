# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import locale
import os
from typing import Callable

import wx
from wx.lib.agw import aui
from xlbook import Book

from . import COLUMNS, DEVICE_EVENTS
from ..base import BaseDevice
from ... import ids
from ...gui.dlg_printout import MGListDialog
from ...gui.servicefilectrl import XlEmNotFound, XlMgNotFound
from ... import __app__
from ...utils import get_data_dir
from ...images import get_bitmap
from .db_reader import NF3000Config

# dt = wx.DateTime()
# self.monthnames = [dt.GetMonthName(i, dt.Name_Abbr) for i in range(12)]
# ^^ ergibt: ['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez']
# NF nutzt aber 'Mrz' statt 'Mär'
MONTH_ABBR = ['Jan', 'Feb', 'Mrz', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez']

# from db_reader
MG = 0
EM = 1
UGRP = 2
TYP = 3
LOOP = 4
ADR = 5
EM_TEXT = 6


class Device(BaseDevice):
    long_name = "Notifier NF300-NF5000"
    short_name = "NF3000"
    columns = COLUMNS
    events = DEVICE_EVENTS
    default_service_filter = [
        'FEUER',
        'THERMO-ALARM',
        'FEUER abgeschalteter Melder',
        'Voralarm abgeschalteter Melder',
        'VORALARM',
        'Test: Feuer',
    ]
    column_for_event_filter = 4
    wildcard = "NF 300-5000 Ereignisspeicher (*.txt, *.log)|*.txt;*.TXT;*.log;*.LOG|" \
               "Alle Dateien (*.*)|*.*"
    _can_fill_service: bool = True
    _can_create_mg_list: bool = True
    _can_create_reviewer_report: bool = True
    _can_create_statistic: bool = True
    _can_read_serial: bool = True

    # Daten die aus dem Ereignisspeicher ausgelesen werden können
    # TODO: default Zuordnungen
    extra_info_items = dict(
        # key in event dict = label in UI
        Typ='Meldertyp',
        EMText='Meldertext',
        MGText='Meldergruppentext',
    )

    @staticmethod
    def get_module_name():
        return __package__

    def get_options_panel(self, parent, config):
        pnl = OptionsPanel(parent, config)
        return pnl

    @staticmethod
    def get_device_menu():
        mnu = wx.Menu()
        mnu.Append(
            id=int(ids.ID_NEW_SHEET_DEVICE),
            helpString='Wartungstabelle aus Anlagenprogrammierung erstellen',
            item='Wartungstabelle aus Anlagenprogrammierung erstellen',
            kind=wx.ITEM_NORMAL
        )
        mnu.Append(
            id=int(ids.ID_MG_LIST_FROM_CONFIG),
            helpString='Gruppenübersicht aus Anlagenprogrammierung erstellen',
            item='Gruppenübersicht aus Anlagenprogrammierung erstellen',
            kind=wx.ITEM_NORMAL
        )
        mnu.Append(
            id=int(ids.ID_STATISTIC),
            helpString='Statistik aus Anlagenprogrammierung erstellen',
            item='Statistik aus Anlagenprogrammierung erstellen',
            kind=wx.ITEM_NORMAL
        )
        return mnu

    @staticmethod
    def get_new_sheet_popup(tb):
        bmp = get_bitmap('empty.png')
        return [
            tb.AddSeparator(),
            tb.AddSimpleTool(
                tool_id=ids.ID_NEW_SHEET_DEVICE,
                label='Wartungstabelle aus Anlagenprogrammierung erstellen',
                bitmap=bmp,
                short_help_string='Wartungstabelle aus Anlagenprogrammierung erstellen',
                kind=aui.ITEM_NORMAL
            ),
            tb.AddSimpleTool(
                tool_id=ids.ID_MG_LIST_FROM_CONFIG,
                label='Gruppenübersicht aus Anlagenprogrammierung erstellen',
                bitmap=bmp,
                short_help_string='Gruppenübersicht aus Anlagenprogrammierung erstellen',
                kind=aui.ITEM_NORMAL
            ),
            tb.AddSimpleTool(
                tool_id=ids.ID_STATISTIC,
                label='Statistik aus Anlagenprogrammierung erstellen',
                bitmap=bmp,
                short_help_string='Statistik aus Anlagenprogrammierung erstellen',
                kind=aui.ITEM_NORMAL
            ),
        ]

    def prepare_for_loglist(self, item: dict) -> dict:
        for k, v in item.items():
            if v is None:
                item[k] = ''

        if 'adr' in item and not item.get('event'):
            item['event'] = item.get('adr', '')

        if 'datum' in item:
            item['datum'] = item['uhrzeit'] = self.make_wx_date(item['datum'], item.get('uhrzeit', ''))
        return item

    @staticmethod
    def make_wx_date(datestr, timestr):
        dt = wx.DateTime().Now()
        dt.ParseTime(timestr)

        # Zeit-Komponenten vor Set() sichern, da Set() die Zeit auf 00:00:00 zurücksetzt
        hour = dt.GetHour()
        minute = dt.GetMinute()
        second = dt.GetSecond()

        parts = datestr.split('-')
        if len(parts) != 3:
            return dt

        d, m, y = parts
        y = int(y)
        cy = dt.GetCurrentYear()
        cy2 = int(str(cy)[2:4])
        if y > cy2:
            y += 1900
        else:
            y += 2000

        try:
            day = int(d)
            month = MONTH_ABBR.index(m)
            # Set() setzt die Zeit auf 00:00:00 zurück, daher Zeit-Komponenten mitübergeben
            if 0 <= month <= 11 and 1 <= day <= wx.DateTime.GetNumberOfDays(month, y):
                dt.Set(day, month, y, hour, minute, second)
        except (ValueError, IndexError):
            pass

        return dt

    def on_printout(self, items):
        if not self.config.device_cfg[self.long_name].get(
            'extract_from_printout', False
        ):
            return
        if len(items) == 0:
            return
        # aname = wx.GetApp().GetAppName()
        dlg = MGListDialog(
            None,
            'Sollen die ausgedruckten Melder in die Tabelle übernommen'
            ' werden?\n(Ist keine Tabelle geladen, wird eine erstellt.)',
            f'{__app__} {wx.Now()}',
            msg2=items,
        )
        dlg.items = items
        dlg.Bind(wx.EVT_BUTTON, self.add_items_from_printout)
        dlg.Show()

    def add_items_from_printout(self, event):
        dlg = event.GetEventObject().GetTopLevelParent()
        items = dlg.items[:]
        wxid = event.GetId()
        dlg.Destroy()
        if wxid == wx.ID_CANCEL:
            return

        sb = self.toplevel.GetStatusBar()
        sb.PushStatusText("Wartungstabelle ergänzen...")

        xlgrid = self.toplevel.FindWindowById(ids.ID_XLBOOK)
        if not xlgrid.is_loaded():
            xlgrid.new_servicefile(
                os.path.join(get_data_dir(), 'Template.xlsx')
            )
            xlgrid.find_and_set_default_service_sheet()
        sheetxl = xlgrid.get_default_page()
        if not sheetxl:
            xlgrid.import_sheet(
                os.path.join(get_data_dir(), 'Template.xlsx')
            )
            xlgrid.find_and_set_default_service_sheet()
        sheetxl = xlgrid.get_default_page()

        extra_items = self.get_extra_items(xlgrid)
        xlgrid.Freeze()
        for entry in items:
            mg, em = self.get_mg_em_from_entry(entry)
            try:
                xlgrid.find_cell(mg, em)
            except (XlMgNotFound, XlEmNotFound):
                row = xlgrid.find_best_row(mg, em)
                sheetxl.InsertRows(row, 1)
                xlgrid.update_item(row, mg, em, None, entry, extra_items)
        xlgrid.Thaw()
        sb.PopStatusText()

    @staticmethod
    def get_mg_em_from_entry(entry):
        mg = entry.get('mg', None)
        if mg and isinstance(mg, str):
            try:
                mg = int(float(mg))
            except ValueError:
                pass
        em = entry.get('em', None)
        if em and isinstance(em, str):
            try:
                em = int(float(em))
            except ValueError:
                pass
        return mg, em

    def create_servicefile(self, gui_xlbook: Book):
        return self.do_with_device_config(gui_xlbook, self.do_create_servicefile)

    def create_mg_list(self, gui_xlbook: Book):
        return self.do_with_device_config(gui_xlbook, self.do_create_mg_list)

    def create_statistic(self, gui_xlbook: Book):
        return self.do_with_device_config(gui_xlbook, self.do_create_statistic)

    def do_with_device_config(self, gui_xlbook: Book, func: Callable):
        wildcard = "NF300-5000 Konfiguration (*.mdb)|*.mdb"
        dlg = wx.FileDialog(
            parent=None,
            message="NF-Konfigurationsdatei auswählen...",
            wildcard=wildcard,
            defaultDir=self.config.last_path,
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
        )
        rc = dlg.ShowModal()
        database = dlg.GetPath()
        self.config.last_path = dlg.GetDirectory()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return False

        sheets = NF3000Config().get_elements(database)
        if not sheets or sheets == wx.ID_CANCEL:
            return False
        elif sheets == wx.NOT_FOUND:
            dlg = wx.MessageDialog(
                parent=None,
                message='Die Datei enthält keine Anlagendaten '
                        'oder ist defekt.',
                caption='Fehler',
                style=wx.OK | wx.ICON_EXCLAMATION
            )
            dlg.ShowModal()
            return False
        func(gui_xlbook, sheets)
        return True

    @staticmethod
    def do_create_servicefile(gui_xlbook: Book, sheets: dict):
        for label in sheets:
            sheet = sheets[label]
            gui_xlbook.add_sheet(label, len(sheet[0]) + 1, 15)
            row = 1
            year = wx.DateTime().GetCurrentYear()
            gui_xlbook.SetValueAutoType(0, 0, 'MG')
            gui_xlbook.SetValueAutoType(0, 1, 'EM')
            gui_xlbook.SetValueAutoType(0, 2, 'Untergruppe')
            gui_xlbook.SetValueAutoType(0, 3, 'Typ')
            gui_xlbook.SetValueAutoType(0, 4, 'Ring')
            gui_xlbook.SetValueAutoType(0, 5, 'Adresse')
            gui_xlbook.SetValueAutoType(0, 6, 'Gruppentext')
            gui_xlbook.SetValueAutoType(0, 7, 'Meldertext')
            gui_xlbook.SetValueAutoType(0, 8, '1.Q %d' % year)
            gui_xlbook.SetValueAutoType(0, 9, '2.Q %d' % year)
            gui_xlbook.SetValueAutoType(0, 10, '3.Q %d' % year)
            gui_xlbook.SetValueAutoType(0, 11, '4.Q %d' % year)
            gui_xlbook.SetColAlignment(0, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(1, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(2, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(3, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(4, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(5, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(8, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(9, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(10, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(11, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            for item in sheet[0]:
                gui_xlbook.SetValueAutoType(row, 0, item[MG])  # MG
                gui_xlbook.SetValueAutoType(row, 1, item[EM])  # EM
                gui_xlbook.SetValueAutoType(row, 2, item[UGRP])  # Untergruppe
                gui_xlbook.SetValueAutoType(row, 3, item[TYP])  # Typ
                gui_xlbook.SetValueAutoType(row, 4, item[LOOP])  # Ring
                gui_xlbook.SetValueAutoType(row, 5, item[ADR])  # Adresse
                try:
                    gui_xlbook.SetValueAutoType(row, 6, sheet[1][item[MG]])  # Gruppentext
                except KeyError:
                    # kein Gruppentext
                    pass
                try:
                    gui_xlbook.SetValueAutoType(row, 7, item[EM_TEXT])  # Meldertext
                except KeyError:
                    # kein Meldertext
                    pass
                row += 1
            Device._set_servicefile_column_widths(gui_xlbook)

    @staticmethod
    def _set_servicefile_column_widths(gui_xlbook: Book):
        sheet = gui_xlbook.GetCurrentPage()
        if sheet is None:
            return
        for col in range(sheet.GetNumberCols()):
            max_len = 0
            for row in range(sheet.GetNumberRows()):
                max_len = max(max_len, len(sheet.GetCellValue(row, col)))
            sheet.SetColSize(col, max(40, min(500, max_len * 7 + 12)))

    @staticmethod
    def do_create_mg_list(gui_xlbook: Book, sheets: dict):
        def count(the_set, the_list):
            cnt = 0
            for x in the_set:
                cnt += the_list.count(x)
            return cnt

        for label in sheets:
            sheet = sheets[label]

            groups = dict()
            sheet[0].sort(key=lambda x: x[0])
            for item in sheet[0]:
                try:
                    groups[item[0]].append(item[3])
                except KeyError:
                    groups[item[0]] = [item[3]]

            gui_xlbook.add_sheet(
                label='Gruppenübersicht',
                nrows=len(groups) + 2,
                ncols=9
            )

            gui_xlbook.SetValueAutoType(0, 0, 'MG')
            gui_xlbook.SetValueAutoType(0, 1, 'Anzahl Gesamt')
            gui_xlbook.SetValueAutoType(0, 2, 'DKM')
            gui_xlbook.SetValueAutoType(0, 3, 'ORM')
            gui_xlbook.SetValueAutoType(0, 4, 'Thermo')
            gui_xlbook.SetValueAutoType(0, 5, 'Multi')
            gui_xlbook.SetValueAutoType(0, 6, 'Akustik')
            gui_xlbook.SetValueAutoType(0, 7, 'Andere')
            gui_xlbook.SetValueAutoType(0, 8, 'Gruppentext')
            gui_xlbook.SetColAlignment(0, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(1, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(2, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(3, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(4, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(5, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(6, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(7, wx.ALIGN_LEFT, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(8, wx.ALIGN_LEFT, wx.ALIGN_INVALID)

            row = 1
            dkm = {'DKM'}
            opt = {'Optisch', 'ION', 'VIEW'}
            thermo = {'THERMO'}
            multi = {'MULTI', 'SMT2', 'SMT3', 'SMT4'}
            ak = {'AKUSTIK'}
            other = dkm | opt | thermo | multi | ak

            dc = wx.MemoryDC()

            for grp, item in groups.items():
                gui_xlbook.SetValueAutoType(row, 0, grp)

                cnt_set = dkm.intersection(item)
                cnt_dkm = count(cnt_set, item)
                cnt_set = opt.intersection(item)
                cnt_opt = count(cnt_set, item)
                cnt_set = thermo.intersection(item)
                cnt_thermo = count(cnt_set, item)
                cnt_set = multi.intersection(item)
                cnt_multi = count(cnt_set, item)
                cnt_set = ak.intersection(item)
                cnt_ak = count(cnt_set, item)
                cnt_set = set(item) - other
                cnt_other = count(cnt_set, item)
                cnt_all = (
                    cnt_dkm
                    + cnt_opt
                    + cnt_thermo
                    + cnt_multi
                    + cnt_ak
                    + cnt_other
                )

                if cnt_all:
                    gui_xlbook.SetValueAutoType(row, 1, cnt_all)
                if cnt_dkm:
                    gui_xlbook.SetValueAutoType(row, 2, cnt_dkm)
                if cnt_opt:
                    gui_xlbook.SetValueAutoType(row, 3, cnt_opt)
                if cnt_thermo:
                    gui_xlbook.SetValueAutoType(row, 4, cnt_thermo)
                if cnt_multi:
                    gui_xlbook.SetValueAutoType(row, 5, cnt_multi)
                if cnt_ak:
                    gui_xlbook.SetValueAutoType(row, 6, cnt_ak)
                if cnt_set:
                    txt = ''
                    for i in cnt_set:
                        txt += f'{item.count(i)} {i}\n'
                    gui_xlbook.SetValueAutoType(row, 7, txt.strip())
                    gui_xlbook.SetRowSize(
                        row=row,
                        height=dc.GetMultiLineTextExtent(txt.strip()).GetHeight() + 2
                    )
                try:
                    # Gruppentext
                    gui_xlbook.SetValueAutoType(row, 8, sheet[1][grp])
                except KeyError:
                    # kein Gruppentext
                    pass

                row += 1
            wx.CallAfter(gui_xlbook.AutoSizeColumns)

    @staticmethod
    def do_create_statistic(gui_xlbook: Book, sheets: dict):
        statistic = dict()
        statistic['Gesamt'] = dict()
        # statistic[ Zentrale ][ Ring ][ Meldertyp ]
        lines = 1
        for node in sheets:
            lines += 2
            statistic[node] = [dict()]
            for element in sheets[node][0]:
                try:
                    statistic['Gesamt'][element[TYP]] += 1
                except KeyError:
                    statistic['Gesamt'][element[TYP]] = 1
                    lines += 1

                try:
                    statistic[node][0][element[TYP]] += 1
                except KeyError:
                    statistic[node][0][element[TYP]] = 1
                    lines += 1

                try:
                    loop = statistic[node][int(element[LOOP])]
                    try:
                        loop[element[TYP]] += 1
                    except KeyError:
                        loop[element[TYP]] = 1
                        lines += 1
                except IndexError:
                    statistic[node].append({element[TYP]: 1})
                    lines += 1

        def make_bold(nrow, ncol):
            fnt = gui_xlbook.GetCellFont(nrow, ncol)
            if fnt.GetWeight() != wx.FONTWEIGHT_BOLD:
                fnt.SetWeight(wx.FONTWEIGHT_BOLD)
            else:
                fnt.SetWeight(wx.FONTWEIGHT_NORMAL)
            gui_xlbook.SetCellFont(nrow, ncol, fnt)

        gui_xlbook.add_sheet(
            label='Statistik',
            nrows=lines + 10,
            ncols=10
        )

        row = 0
        gui_xlbook.SetColAlignment(3, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gui_xlbook.SetValueAutoType(row, 0, 'Gesamt Anlage')
        make_bold(row, 0)
        elements = sorted(statistic['Gesamt'], key=locale.strxfrm)
        for item in elements:
            row += 1
            gui_xlbook.SetValueAutoType(row, 1, item)
            gui_xlbook.SetValueAutoType(row, 2, statistic["Gesamt"][item])
            gui_xlbook.SetCellAlignment(row, 2, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        statistic.pop('Gesamt')
        nodes = sorted(statistic, key=locale.strxfrm)

        for node in nodes:
            row += 2
            gui_xlbook.SetValueAutoType(row, 0, node)
            make_bold(row, 0)
            for loop in range(len(statistic[node])):
                row += 1
                gui_xlbook.SetValueAutoType(row, 1, 'Gesamt Zentrale' if loop == 0 else f'\tRing {loop}')
                elements = sorted(statistic[node][loop], key=locale.strxfrm)
                for item in elements:
                    row += 1
                    gui_xlbook.SetValueAutoType(row, 2, item)
                    gui_xlbook.SetValueAutoType(row, 3, statistic[node][loop][item])
        wx.CallAfter(gui_xlbook.AutoSizeColumns)


class OptionsPanel(wx.Panel):
    def __init__(self, parent, config):
        super().__init__(parent)

        self.chk = wx.CheckBox(
            parent=self,
            label='Daten von Ausdruck benutzen, um Tabelle zu '
                  'erstellen/ergänzen'
        )
        self.chk.SetValue(config.get('extract_from_printout', False))
        szr = wx.BoxSizer(wx.HORIZONTAL)
        szr.Add(self.chk, 0, wx.ALL, 15)
        self.SetSizer(szr)

    def get_config(self):
        return dict(extract_from_printout=self.chk.IsChecked())
