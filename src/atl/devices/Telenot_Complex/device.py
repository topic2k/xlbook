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
    long_name = "Telenot Complex 200(H)-400(H)"
    short_name = "Complex"
    # Die Complex-Geräte liefern serielle Textausgaben typischerweise in Windows-1252
    # (cp1252). Mit cp850 kam es zu Zeichensalat in der Live-Ansicht.
    codepage = 'cp1252'
    columns = COLUMNS
    events = DEVICE_EVENTS
    default_service_filter = []
    column_for_event_filter = 3
    _can_fill_service: bool = True
    _can_create_mg_list: bool = False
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

        if 'datum' in item:
            item['datum'] = self.datestring_to_wx_date(item['datum'])
        if 'uhrzeit' in item:
            # Seit der zentralen Normalisierung in ParserBase.prepare_evententry
            # kann die Uhrzeit bereits als "HH:MM" vorliegen. Ältere Pfade
            # liefern ggf. noch "HHhMM". Beide Formate unterstützen.
            try:
                uts = str(item['uhrzeit']) if item['uhrzeit'] is not None else ''
                if 'h' in uts and ':' not in uts:
                    uts = uts.replace('h', ':', 1)
                # wx kann "HH:MM[:SS]" direkt parsen
                t = self.timestring_to_wx_date(uts)
                item['uhrzeit'] = t if t.IsValid() else wx.DateTime()
            except Exception:
                item['uhrzeit'] = wx.DateTime()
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

    @staticmethod
    def get_mg_em_from_entry(entry):
        mg = "{0}{1}{2}".format(
            entry.get('node', ''),
            '-' if (entry.get('node') and entry.get('hwtyp')) else '',
            entry.get('hwtyp', '')
        )
        if mg == '':
            mg = None
        em = entry.get('adr')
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
