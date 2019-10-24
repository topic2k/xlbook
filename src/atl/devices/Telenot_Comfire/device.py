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
    long_name = "Telenot Comfire"
    short_name = "Comfire"
    columns = COLUMNS
    events = DEVICE_EVENTS
    column_for_event_filter = 2
    _can_fill_service: bool = True
    _can_create_element_list: bool = False
    _can_create_reviewer_report: bool = True
    _can_create_statistic: bool = False
    _can_read_serial: bool = False
    extra_info_items = dict(Ort="Ort")

    @staticmethod
    def get_module_name():
        return __package__

    def prepare_for_loglist(self, item: dict) -> dict:
        for k, v in item.items():
            if v is None:
                item[k] = ''

        d, m, y = map(int, item['Datum'].split('-'))
        m -= 1
        cy = wx.DateTime.GetCurrentYear()
        y += 2000 if y+2000 < cy else 1900
        item['Datum'] = wx.DateTime().FromDMY(day=d, month=m, year=y)

        item['Uhrzeit'] = self.timestring_to_wx_date(item['Uhrzeit'])

        return item
