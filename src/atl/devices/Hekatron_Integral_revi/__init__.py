# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

from ...gui.ObjectListView2 import ColumnDefn


DEVICE_EVENTS = {
    # IntegralAssistent v7
    u'zu prüfen': (u'zu prüfen', None),
    u'Geprüft': (u'Geprüft', None),
    u'1x Geprüft': (u'1x Geprüft', None),
    u'2x Geprüft': (u'2x Geprüft', None),
    u'3x Geprüft': (u'3x Geprüft', None),
    u'4x Geprüft': (u'4x Geprüft', None),
    u'5x Geprüft': (u'5x Geprüft', None),
    u'6x Geprüft': (u'6x Geprüft', None),
    u'7x Geprüft': (u'7x Geprüft', None),
    u'8x Geprüft': (u'8x Geprüft', None),
    u'9x Geprüft': (u'9x Geprüft', None),
}

PATTERN = re.compile(
    r'.*<RevisionEntry '
    r'ElementNumber="(?P<MG>.*?)" '
    r'End="(?P<Datum>(.{10})?) ?(?P<uhrzeit>(.{8})?)" '
    r'IndicatorNumber="(?P<EM>.*?)".*'
    r'Slave="(?P<Typ>.*?)" '
    r'Start="(?P<Datum2>(.{10})?) ?(?P<Uhrzeit2>(.{8})?)" '
    r'State="(?P<checked>.*?)" .*'
    r'Typ="(?P<Art>.*?)".*'
)

COLUMNS = (
    ColumnDefn(title=u'Datum', value_getter='datum', align='left', width=80, minimum_width=40, string_converter="%d.%m.%Y"),
    ColumnDefn(title=u'Uhrzeit', value_getter='uhrzeit', align='left', width=80, minimum_width=40, string_converter="%X"),
    ColumnDefn(title=u'event', value_getter='ElementNumber', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'event', value_getter='IndicatorNumber', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Typ', value_getter='Typ', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Ereignis', value_getter='event', align='left', width=80, minimum_width=40),
    # ColumnDefn(title=u'TopAdresse', value_getter='TopAdresse', align='left', width=80, minimum_width=40),
)
