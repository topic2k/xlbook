# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

import wx
from ...gui.columns import ATLColumn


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
    ATLColumn(
        title='LogNr',
        value_getter='LogNr',
        width=80,
        min_width=40
    ),
    ATLColumn(
        title='Wochentag',
        value_getter='Wochentag',
        width=40,
        min_width=40
    ),
    ATLColumn(
        title='Datum',
        value_getter='datum',
        width=50,
        min_width=40,
        string_converter='%d.%m.%Y'
    ),
    ATLColumn(
        title='uhrzeit',
        value_getter='uhrzeit',
        width=50,
        min_width=40,
        string_converter='%X',
        # sortFunc=sortByTime
    ),
    ATLColumn(
        title='Ereignis',
        value_getter='event',
        width=140,
        min_width=40
    ),
    ATLColumn(
        title='event',
        value_getter='event',
        width=40,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        title='event',
        value_getter='event',
        width=40,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        title='Typ',
        value_getter='Typ',
        width=50,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        title='Gruppentext',
        value_getter='MGText',
        width=140,
        min_width=40
    ),
    ATLColumn(
        title='Meldertext',
        value_getter='EMText',
        width=140,
        min_width=40
    ),
)
