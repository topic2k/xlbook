# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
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
    default_service_filter = []
    column_for_event_filter = 2
    _can_fill_service: bool = True
    _can_create_mg_list: bool = False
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

        try:
            d, m, y = map(int, item['datum'].split('-'))
            m -= 1
            cy = wx.DateTime.GetCurrentYear()
            y += 2000 if y+2000 < cy else 1900
            if 0 <= m <= 11 and 1 <= d <= wx.DateTime.GetNumberOfDays(m, y):
                item['datum'] = wx.DateTime().FromDMY(day=d, month=m, year=y)
            else:
                item['datum'] = wx.DateTime()
        except (ValueError, IndexError):
            item['datum'] = wx.DateTime()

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
