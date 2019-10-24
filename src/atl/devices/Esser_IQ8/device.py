# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import wx

from . import COLUMNS, DEVICE_EVENTS
from ..base import BaseDevice


class Device(BaseDevice):
    long_name = 'Esser IQ8control (CSV)'
    short_name = 'IQ8_CSV'
    codepage = 'cp1252'
    openlog_codepage = ('utf16', 'utf-8', 'cp1252', 'latin_1', 'cp850')
    columns = COLUMNS
    events = DEVICE_EVENTS
    column_for_event_filter = 2
    _can_fill_service: bool = False
    _can_create_element_list: bool = False
    _can_create_reviewer_report: bool = False
    _can_create_statistic: bool = False
    _can_read_serial: bool = False
    wildcard = "IQ8control Ereignisspeicher (*.csv)|*.csv;*.CSV|Alle Dateien (*.*)|*.*"

    @staticmethod
    def get_module_name():
        return __package__

    def prepare_for_loglist(self, item: dict) -> dict:
        for k, v in item.items():
            if v is None:
                item[k] = ''

        try:
            d, m, _ = item['Datum'].split('.')
            d = int(d)
            m = int(m) - 1
            y = self.relativ_to_date.GetYear()
            if m > self.relativ_to_date.GetMonth():
                y -= 1
            item['Datum'] = wx.DateTime().FromDMY(day=d, month=m, year=y)
        except ValueError:
            print("Datumsfehler:", repr(item))
        item['Uhrzeit'] = self.timestring_to_wx_date(item['Uhrzeit'])
        return item
