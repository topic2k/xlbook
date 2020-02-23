# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2020 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2020 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from . import COLUMNS, DEVICE_EVENTS
from ..base import BaseDevice


class Device(BaseDevice):
    long_name = "Vorlage für neue Anlagen"
    short_name = "Template"
    columns = COLUMNS
    events = DEVICE_EVENTS
    column_for_event_filter = 4
    _can_fill_service: bool = False
    _can_create_element_list: bool = False
    _can_create_reviewer_report: bool = False
    _can_create_statistic: bool = False
    _can_read_serial: bool = False
    extra_info_items = dict(
        # key in event dict = label in UI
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
            item['Uhrzeit'] = self.timestring_to_wx_date(item['Uhrzeit'])
        return item
