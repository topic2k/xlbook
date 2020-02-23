# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2020 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2020 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx

from . import COLUMNS, DEVICE_EVENTS
from ..base import BaseDevice


class Device(BaseDevice):
    long_name = "Telenot Complex 200(H)-400(H)"
    short_name = "Complex"
    columns = COLUMNS
    events = DEVICE_EVENTS
    column_for_event_filter = 3
    _can_fill_service: bool = True
    _can_create_element_list: bool = False
    _can_create_reviewer_report: bool = True
    _can_create_statistic: bool = False
    _can_read_serial: bool = True
    extra_info_items = dict(
        # key in event dict = label in UI
        Ort="Ort",
        Bereich="Bereich",
        Meldebereich="Meldebereich"
    )

    @staticmethod
    def get_module_name():
        return __package__

    def prepare_for_loglist(self, item: dict) -> dict:
        for k, v in item.items():
            if v is None:
                item[k] = ''

        if 'Datum' in item:
            item['Datum'] = self.datestring_to_wx_date(item['Datum'])
        if 'Uhrzeit' in item:
            item['Uhrzeit'] = wx.DateTime().SetHMS(*map(int, item['Uhrzeit'].split('h')))
        return item

    def datestring_to_wx_date(self, datestr):
        d, m = datestr.split('.')
        d = int(d)
        m = int(m) - 1
        y = self.relativ_to_date.GetYear()
        if m > self.relativ_to_date.GetMonth():
            y -= 1
        dt = wx.DateTime()
        try:
            dt.Set(d, m, y)
        except AssertionError:
            pass
        return dt

    @staticmethod
    def get_mg_em_from_entry(entry):
        mg = "{0}{1}{2}".format(
            entry.get('Node', ''),
            '-' if (entry.get('Node') and entry.get('HWTyp')) else '',
            entry.get('HWTyp', '')
        )
        if mg == '':
            mg = None
        em = entry.get('Adr')
        return mg, em

    @staticmethod
    def is_same_group(prev_row_mg, prev_row_em, this_row_mg, this_row_em, **kwargs) -> bool:
        if prev_row_mg == this_row_mg:
            if '/' in prev_row_em and '/' in this_row_em:
                prev_bus, prev_adr = prev_row_em.split('/')
                this_bus, this_adr = this_row_em.split('/')
                if prev_bus == this_bus:
                    return True
        return False
