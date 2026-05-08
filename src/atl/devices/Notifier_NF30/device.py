# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
from collections import Counter

import wx
from wx.lib.agw import aui

from . import COLUMNS, DEVICE_EVENTS
from .db_reader import NF30Config
from ..base import BaseDevice
from ... import ids
from ...images import get_bitmap


class Device(BaseDevice):
    long_name = 'Notifier NF30-50'
    short_name = 'NF30-50'
    codepage = 'cp1252'
    columns = COLUMNS
    events = DEVICE_EVENTS
    default_service_filter = []
    column_for_event_filter = 3
    _can_fill_service: bool = True
    _can_create_mg_list: bool = True
    _can_create_reviewer_report: bool = False
    _can_create_statistic: bool = True
    _can_read_serial: bool = True
    wildcard = "NF 30/50 Ereignisspeicher (*.csv, *.txt, *.log)|*.csv;*.CSV;*.txt;*.TXT;*.log;*.LOG|" \
               "Alle Dateien (*.*)|*.*"
    extra_info_items = dict(
        # key in event dict = label in UI
        Typ="Meldertyp",
        MGText="Meldergruppentext",
        EMText="Meldertext"
    )

    @staticmethod
    def get_module_name():
        return __package__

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

        if 'datum' in item:
            item['datum'] = self.datestring_to_wx_date(item['datum'])
        if 'uhrzeit' in item:
            item['uhrzeit'] = self.timestring_to_wx_date(item['uhrzeit'])
        return item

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

    def create_servicefile(self, gui_xlbook):
        return self.do_with_device_config(gui_xlbook, self.do_create_servicefile)

    def create_mg_list(self, gui_xlbook):
        return self.do_with_device_config(gui_xlbook, self.do_create_mg_list)

    def create_statistic(self, gui_xlbook):
        return self.do_with_device_config(gui_xlbook, self.do_create_statistic)

    def do_with_device_config(self, gui_xlbook, func):
        wildcard = "NF30/50 Konfiguration (*.UDF)|*.UDF"
        dlg = wx.FileDialog(
            None,
            message=u"NF 30/50-Konfigurationsdatei auswählen...",
            wildcard=wildcard,
            defaultDir=self.config.last_path,
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
        )
        rc = dlg.ShowModal()
        udf_file = dlg.GetPath()
        self.config.last_path = dlg.GetDirectory()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return False

        device_config = NF30Config(udf_file)
        if not device_config.is_valid():
            return False
        func(gui_xlbook, device_config)
        return True

    @staticmethod
    def do_create_servicefile(gui_xlbook, device_config):
        gui_xlbook.add_sheet(
            label=f'{device_config.object_name} ({device_config.bmz_type})',
            nrows=len(device_config.sensors) + len(device_config.modules) + 1,
            ncols=11
        )
        year = wx.DateTime().GetCurrentYear()
        gui_xlbook.SetValueAutoType(0, 0, 'event')
        gui_xlbook.SetValueAutoType(0, 1, 'EM (Adresse)')
        gui_xlbook.SetValueAutoType(0, 2, 'Typ')
        gui_xlbook.SetValueAutoType(0, 3, 'Meldertext')
        gui_xlbook.SetValueAutoType(0, 4, 'Gruppentext')
        gui_xlbook.SetValueAutoType(0, 5, f'1.Q {year}')
        gui_xlbook.SetValueAutoType(0, 6, f'2.Q {year}')
        gui_xlbook.SetValueAutoType(0, 7, f'3.Q {year}')
        gui_xlbook.SetValueAutoType(0, 8, f'4.Q {year}')
        gui_xlbook.SetValueAutoType(0, 9, 'Bemerkung')
        gui_xlbook.SetColAlignment(0, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(1, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(2, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(3, wx.ALIGN_LEFT, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(4, wx.ALIGN_LEFT, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(5, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(6, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(7, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(8, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        items = device_config.sensors + device_config.modules
        items.sort(key=lambda x: x['Gruppe'])
        row = 0
        for item in items:
            row += 1
            gui_xlbook.SetValueAutoType(row, 0, item['Gruppe'])
            gui_xlbook.SetValueAutoType(row, 1, item['Adresse'])
            gui_xlbook.SetValueAutoType(row, 2, item['Typ'])
            gui_xlbook.SetValueAutoType(row, 3, item['Beschreibung'])
            gui_xlbook.SetValueAutoType(
                row, 4, device_config.group_text[item['Gruppe'] - 1]
            )
            if item.get('Aktion'):
                gui_xlbook.SetValueAutoType(
                    row, 9, u'Modul-Aktion: {}'.format(item['Aktion'])
                )
            # gui_xlbook.SetValueAutoType(
            #     row, 10, repr(item.get('Steuerm.-Liste', ''))
            # )
        wx.CallAfter(gui_xlbook.AutoSizeColumns)
        return True

    @staticmethod
    def do_create_mg_list(gui_xlbook, device_config):
        items = device_config.sensors + device_config.modules
        groups = {}
        for item in items:
            try:
                groups[item['Gruppe']].append(item['Typ'])
            except KeyError:
                groups[item['Gruppe']] = [item['Typ']]

        gui_xlbook.add_sheet(
            label=f'Gruppenübersicht: {device_config.object_name} ({device_config.bmz_type})',
            nrows=len(groups) + 2,
            ncols=9
        )
        gui_xlbook.SetValueAutoType(0, 0, 'event')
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
        dkm = {'DKM'}
        opt = {'OPT', 'ION', 'LPX', 'LPR'}
        thermo = {'TH', 'TFIX58', 'TDIFF', 'TFIX78'}
        multi = {'MLT', 'SM2', 'SM3', 'SM4', 'SMT2', 'SMT3', 'SMT4'}
        ak = {'AK'}
        other = dkm | opt | thermo | multi | ak

        def count(the_set, the_list):
            cnt = 0
            for x in the_set:
                cnt += the_list.count(x)
            return cnt

        dc = wx.MemoryDC()

        row = 0
        for grp, item in groups.items():
            row += 1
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
                _, h, _ = dc.GetMultiLineTextExtent(txt.strip())
                gui_xlbook.SetRowSize(row, h + 2)
            gui_xlbook.SetValueAutoType(row, 8, device_config.group_text[grp])
        wx.CallAfter(gui_xlbook.AutoSizeColumns)
        return True

    @staticmethod
    def do_create_statistic(gui_xlbook, device_config):
        items = device_config.sensors + device_config.modules
        statistic = Counter()
        for item in items:
            statistic[item['Typ']] += 1

        title = 'Statistik'
        if device_config.object_name:
            title += ' - ' + device_config.object_name
        if device_config.bmz_type:
            title += f'({device_config.bmz_type})'

        gui_xlbook.add_sheet(
            label=title,
            nrows=len(statistic) + 10,
            ncols=10
        )

        row = 0
        for typ in statistic:
            row += 1
            gui_xlbook.SetValueAutoType(row, 0, typ)
            gui_xlbook.SetValueAutoType(row, 1, statistic[typ])
        return True
