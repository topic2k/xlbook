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
    long_name = "Telenot hiplex 8400H"
    short_name = "hiplex"
    columns = COLUMNS
    events = DEVICE_EVENTS
    default_service_filter = []
    column_for_event_filter = 3
    _can_fill_service: bool = False
    _can_create_mg_list: bool = False
    _can_create_reviewer_report: bool = False
    _can_create_statistic: bool = False
    _can_read_serial: bool = True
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

        if 'datum' in item:
            item['datum'] = self.datestring_to_wx_date(item['datum'])
        if 'uhrzeit' in item:
            try:
                parts = list(map(int, item['uhrzeit'].split('h')))
                # Fallback für Formate ohne Sekunden
                h = parts[0]
                m = parts[1] if len(parts) > 1 else 0
                s = parts[2] if len(parts) > 2 else 0
                
                if 0 <= h <= 23 and 0 <= m <= 59 and 0 <= s <= 59:
                    item['uhrzeit'] = wx.DateTime().SetHMS(h, m, s)
                else:
                    item['uhrzeit'] = wx.DateTime()
            except (ValueError, IndexError, wx.wxAssertionError):
                item['uhrzeit'] = wx.DateTime()

        if item['event'] == "Ethernet":
            item['allg_text1'] = f"{item.get('lbl_ipv4')} {item.get('ipv4_adr')}"
            item['allg_text2'] = f"{item.get('lbl_port')} {item.get('port_nr')}"
            item['allg_text3'] = f"{item.get('lbl_socket')} {item.get('socket_nr')}"
            for k in ['lbl_ipv4', 'ipv4_adr', 'lbl_port', 'port_nr', 'lbl_socket', 'socket_nr']:
                try:
                    item.pop(k)
                except KeyError:
                    pass
        elif item['event'] == "DHCP - Zuweisung":
            item['allg_text1'] = f"{item.pop('lbl_ipv4')} {item.pop('ipv4_adr')}"
            item['allg_text1'] = f"{item.pop('lbl_gw')} {item.pop('std_gw_adr')}"


        return item

    def datestring_to_wx_date(self, datestr):
        try:
            d, m = datestr.split('.')
            d = int(d)
            m = int(m) - 1
            y = self.relativ_to_date.GetYear()
            if m > self.relativ_to_date.GetMonth():
                y -= 1
            
            if 0 <= m <= 11 and 1 <= d <= wx.DateTime.GetNumberOfDays(m, y):
                return wx.DateTime().Set(d, m, y)
        except (ValueError, IndexError):
            pass
        return wx.DateTime()
