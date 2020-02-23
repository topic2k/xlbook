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
    long_name = "Hekatron Integral (RevisionsAssistant XML)"
    short_name = "Integral_Revi"
    columns = COLUMNS
    events = DEVICE_EVENTS
    column_for_event_filter = 5
    wildcard = "RevisionsAssistant (*.xml)|*.xml|Alle Dateien (*.*)|*.*"
    _can_fill_service: bool = False
    _can_create_element_list: bool = False
    _can_create_reviewer_report: bool = False
    _can_create_statistic: bool = False
    _can_read_serial: bool = False

    @staticmethod
    def get_module_name():
        return __package__

    def prepare_for_loglist(self, item: dict) -> dict:
        for k, v in item.items():
            if v is None:
                item[k] = ''

        dt = wx.DateTime()
        dt.ParseDateTime(item['Datum'])
        item['Datum'] = item['Uhrzeit'] = dt

        return item
