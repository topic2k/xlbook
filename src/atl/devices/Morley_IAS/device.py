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
from .db_reader import MorleyDXcConfig
from ..base import BaseDevice
from ... import ids
from ...images import get_bitmap


class Device(BaseDevice):
    long_name = "Morley-IAS DXc"
    short_name = "Morley"
    columns = COLUMNS
    events = DEVICE_EVENTS
    default_service_filter = []
    column_for_event_filter = 2
    codepage = "utf-8"  # "iso-8859-1"
    _can_fill_service: bool = True
    _can_create_mg_list: bool = True
    _can_create_reviewer_report: bool = False
    _can_create_statistic: bool = True
    _can_read_serial: bool = True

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

    def create_servicefile(self, gui_xlbook):
        return self.do_with_device_config(gui_xlbook, self.do_create_servicefile)

    def create_mg_list(self, gui_xlbook):
        return self.do_with_device_config(gui_xlbook, self.do_create_mg_list)

    def create_statistic(self, gui_xlbook):
        return self.do_with_device_config(gui_xlbook, self.do_create_statistic)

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

    def do_with_device_config(self, gui_xlbook, func):
        wildcard = "Morley Konfiguration (*.cpo)|*.cpo"
        dlg = wx.FileDialog(
            None,
            message="Morley-Konfigurationsdatei auswählen...",
            wildcard=wildcard,
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
            defaultDir=self.config.last_path,
        )
        rc = dlg.ShowModal()
        cpo_file = dlg.GetPath()
        self.config.last_path = dlg.GetDirectory()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return False

        device_config = MorleyDXcConfig(cpo_file)
        if not device_config.is_valid():
            return False
        func(gui_xlbook, device_config)
        return True

    @staticmethod
    def do_create_servicefile(gui_xlbook, device_config):
        label = ''
        if device_config.projekt:
            label += device_config.projekt
        if device_config.objekt:
            if label:
                label += ', '
            label += device_config.objekt
        if device_config.ort:
            if label:
                label += ', '
            label += device_config.ort

        gui_xlbook.add_sheet(
            label=label if label else "Melderübersicht",
            nrows=len(device_config),
            ncols=11
        )
        year = wx.DateTime().GetCurrentYear()
        gui_xlbook.SetValueAutoType(0, 0, 'MG')
        gui_xlbook.SetValueAutoType(0, 1, 'EM')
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
        gui_xlbook.SetColAlignment(2, wx.ALIGN_LEFT, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(3, wx.ALIGN_LEFT, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(4, wx.ALIGN_LEFT, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(5, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(6, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(7, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gui_xlbook.SetColAlignment(8, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        items = device_config.get_device_list()

        row = 0
        for item in items:
            row += 1
            cat = item['cat']
            dvc_type = item['type']
            d = device_config.DEVICE_TYPES[cat]
            dev_type = d[dvc_type]

            gui_xlbook.SetValueAutoType(row, 0, item['group'])
            gui_xlbook.SetValueAutoType(row, 1, item['ref'])
            gui_xlbook.SetValueAutoType(row, 2, dev_type[0])
            gui_xlbook.SetValueAutoType(row, 3, item['label'])
            gui_xlbook.SetValueAutoType(
                row, 4, device_config.gruppentexte.get(item['group'], '')
            )
            if item.get('action'):
                gui_xlbook.SetValueAutoType(
                    row, 9, f"Modul-Aktion: {device_config.INPUT_ACTION[item['action']]}"
                )
        wx.CallAfter(gui_xlbook.AutoSizeColumns)
        return True

    @staticmethod
    def do_create_mg_list(gui_xlbook, device_config):
        groups = {}
        for dvc in device_config.devices:
            typ = device_config.DEVICE_TYPES[dvc['cat']][dvc['type']][1]
            for inp in dvc['inputs']:
                mg = inp.get('group', 0)
                try:
                    groups[mg].append(typ)
                except KeyError:
                    groups[mg] = [typ]
            for out in dvc['outputs']:
                mg = out.get('group', 0)
                try:
                    groups[mg].append(typ)
                except KeyError:
                    groups[mg] = [typ]

        title = 'Meldergruppen'
        if device_config.objekt:
            title += ' - ' + device_config.objekt
        if device_config.ort:
            title += ' - ' + device_config.ort
        gui_xlbook.add_sheet(
            label=title,
            nrows=len(groups) + 2,
            ncols=9
        )
        gui_xlbook.SetValueAutoType(0, 0, u'event')
        gui_xlbook.SetValueAutoType(0, 1, u'Anzahl Gesamt')
        gui_xlbook.SetValueAutoType(0, 2, u'DKM')
        gui_xlbook.SetValueAutoType(0, 3, u'ORM')
        gui_xlbook.SetValueAutoType(0, 4, u'Thermo')
        gui_xlbook.SetValueAutoType(0, 5, u'Multi')
        gui_xlbook.SetValueAutoType(0, 6, u'Akustik')
        gui_xlbook.SetValueAutoType(0, 7, u'Andere')
        gui_xlbook.SetValueAutoType(0, 8, u'Gruppentext')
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
        opt = {'OPT', 'ION', 'LPX', 'LPR', 'FLT'}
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
                    txt += u'{} {}\n'.format(item.count(i), i)
                gui_xlbook.SetValueAutoType(row, 7, txt.strip())
                _, h, _ = dc.GetFullMultiLineTextExtent(txt.strip())
                gui_xlbook.SetRowSize(row, h + 2)
            gui_xlbook.SetValueAutoType(row, 8, device_config.gruppentexte.get(grp, ''))
        wx.CallAfter(gui_xlbook.AutoSizeColumns)
        return True

    @staticmethod
    def do_create_statistic(gui_xlbook, device_config):
        statistic = Counter()
        for dvc in device_config.devices:
            typ = device_config.DEVICE_TYPES[dvc['cat']][dvc['type']][1]
            statistic[typ] += 1

        title = 'Statistik'
        if device_config.objekt:
            title += ' - ' + device_config.objekt
        if device_config.ort:
            title += ' - ' + device_config.ort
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
