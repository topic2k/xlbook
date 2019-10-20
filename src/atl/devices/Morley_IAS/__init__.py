# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

import wx
from ObjectListView2 import ColumnDefn


DEVICE_EVENTS = {
    # 'Text wie von Anlage': ('angepasster Text', 'zusätzliches, zB welches Pattern fürs parsen verwendet soll')
}

PATTERN = (
    # pattern 0: erste Zeile
    # re.compile(
    #     r'(?P<LogNr>[0-9]*?):\s*'
    #     r'(?P<Wochentag>...)\s*'
    #     r'(?P<Datum>[0-9]{2}-...-[0-9]{2})\s*'
    #     r'(?P<Uhrzeit>[0-9]{2}:[0-9]{2}:[0-9]{2}):\s*'
    #     r'(?P<Event>\D*)?'
    # ),
)

COLUMNS = (
    # ColumnDefn(
    #     title='LogNr',
    #     valueGetter='LogNr',
    #     width=80,
    #     minimumWidth=40
    # ),
    # ColumnDefn(
    #     title='Wochentag',
    #     valueGetter='Wochentag',
    #     width=40,
    #     minimumWidth=40
    # ),
    # ColumnDefn(
    #     title='Datum',
    #     valueGetter='Datum',
    #     width=50,
    #     minimumWidth=40,
    #     stringConverter=wx.DateTime.FormatDate
    # ),
    # ColumnDefn(
    #     title='Uhrzeit',
    #     valueGetter='Uhrzeit',
    #     width=50,
    #     minimumWidth=40,
    #     stringConverter=wx.DateTime.FormatTime,
    #     # sortFunc=sortByTime
    # ),
    # ColumnDefn(
    #     title='Ereignis',
    #     valueGetter='Event',
    #     width=140,
    #     minimumWidth=40
    # ),
    # ColumnDefn(
    #     title='MG',
    #     valueGetter='MG',
    #     width=40,
    #     minimumWidth=40,
    #     align='center'
    # ),
    # ColumnDefn(
    #     title='EM',
    #     valueGetter='EM',
    #     width=40,
    #     minimumWidth=40,
    #     align='center'
    # ),
    # ColumnDefn(
    #     title='Typ',
    #     valueGetter='Typ',
    #     width=50,
    #     minimumWidth=40,
    #     align='center'
    # ),
    # ColumnDefn(
    #     title='Gruppentext',
    #     valueGetter='MGText',
    #     width=140,
    #     minimumWidth=40
    # ),
    # ColumnDefn(
    #     title='Meldertext',
    #     valueGetter='EMText',
    #     width=140,
    #     minimumWidth=40
    # ),
)
