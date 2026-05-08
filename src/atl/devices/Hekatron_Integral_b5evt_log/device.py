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
    long_name = "Hekatron Integral Ereignisspeicher (.b5evt)"
    short_name = "Integral_b5evt"
    columns = COLUMNS
    events = DEVICE_EVENTS
    default_service_filter = []
    column_for_event_filter = 3
    _can_fill_service: bool = False
    _can_create_mg_list: bool = False
    _can_create_reviewer_report: bool = False
    _can_create_statistic: bool = False
    _can_read_serial: bool = False
    wildcard = "Integral Ereignisspeicher (*.b5evtb)|*.b5evtb|Alle Dateien (*.*)|*.*"
    extra_info_items = dict(
        # key in event dict = label in UI
        Elementinfo='Meldertyp',
    )

    @staticmethod
    def get_module_name():
        return __package__

    def prepare_for_loglist(self, item: dict) -> dict:
        for k, v in item.items():
            if v is None:
                item[k] = ''

        dt = wx.DateTime()
        dt.ParseDateTime(item['datum'])
        item['datum'] = item['uhrzeit'] = dt

        return item
