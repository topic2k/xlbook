# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from wx.lib.agw import aui

from . import COLUMNS, DEVICE_EVENTS
from ..base import BaseDevice
from ... import ids
from ...images import get_bitmap


class Device(BaseDevice):
    long_name = 'Notifire NF30/50'
    short_name = 'NF30/50'
    codepage = 'cp1252'
    columns = COLUMNS
    events = DEVICE_EVENTS
    column_for_event_filter = 3
    wildcard = "NF 30/50 Ereignisspeicher (*.csv, *.txt, *.log)|*.csv;*.CSV;*.txt;*.TXT;*.log;*.LOG|" \
               "Alle Dateien (*.*)|*.*"

    @staticmethod
    def get_module_name():
        return __package__

    @staticmethod
    def get_device_menu():
        mnu = wx.Menu()
        mnu.Append(
            id=ids.ID_NEW_SHEET_DEVICE,
            helpString='Wartungstabelle aus Anlagenprogrammierung erstellen',
            item='Wartungstabelle aus Anlagenprogrammierung erstellen',
            kind=wx.ITEM_NORMAL
        )
        mnu.Append(
            id=ids.ID_MG_LIST_FROM_CONFIG,
            helpString='Gruppenübersicht aus Anlagenprogrammierung erstellen',
            item='Gruppenübersicht aus Anlagenprogrammierung erstellen',
            kind=wx.ITEM_NORMAL
        )
        mnu.Append(
            id=ids.ID_MG_STATISTIC,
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
                tool_id=ids.ID_MG_STATISTIC,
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

        if 'Datum' in item:
            item['Datum'] = self.datestring_to_wx_date(item['Datum'])
        if 'Uhrzeit' in item:
            item['Uhrzeit'] = self.timestring_to_wx_date(item['Uhrzeit'])
        return item
