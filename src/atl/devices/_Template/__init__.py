# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

import wx
from ...gui.ObjectListView2 import ColumnDefn


DEVICE_EVENTS = {
    'Text wie von Anlage': ('angepasster Text', 'zusätzliches, zB welches Pattern fürs parsen verwendet soll')
}

PATTERN = (
    # pattern 0: erste Zeile
    re.compile(
        r'(?P<LogNr>[0-9]*?):\s*'
        r'(?P<Wochentag>...)\s*'
        r'(?P<Datum>[0-9]{2}-...-[0-9]{2})\s*'
        r'(?P<uhrzeit>[0-9]{2}:[0-9]{2}:[0-9]{2}):\s*'
        r'(?P<event>\D*)?'
    ),
)

COLUMNS = (
    ColumnDefn(
        title='LogNr',
        value_getter='LogNr',
        width=80,
        minimum_width=40
    ),
    ColumnDefn(
        title='Wochentag',
        value_getter='Wochentag',
        width=40,
        minimum_width=40
    ),
    ColumnDefn(
        title='Datum',
        value_getter='datum',
        width=50,
        minimum_width=40,
        string_converter='%d.%m.%Y'
    ),
    ColumnDefn(
        title='uhrzeit',
        value_getter='uhrzeit',
        width=50,
        minimum_width=40,
        string_converter='%X',
        # sortFunc=sortByTime
    ),
    ColumnDefn(
        title='Ereignis',
        value_getter='event',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='event',
        value_getter='event',
        width=40,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='event',
        value_getter='event',
        width=40,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='Typ',
        value_getter='Typ',
        width=50,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='Gruppentext',
        value_getter='MGText',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='Meldertext',
        value_getter='EMText',
        width=140,
        minimum_width=40
    ),
)
