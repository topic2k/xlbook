# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

from ...gui.ObjectListView2 import ColumnDefn


DEVICE_EVENTS = {
    '<unbekannte Meldung>': ('<unbekannte Meldung>', None),
    'Al': ('Alarm', None),
    'Aus': ('Aus', None),
    'Aus: ext. Sign.': ('Akustik ausgeschaltet', None),
    'Aus: Revision': ('Revision ausgeschaltet', None),
    'Aus: Verzögerung': ('Verzögerung ausgeschaltet', None),
    'Aus: üE': ('ÜE ausgeschaltet', None),
    'Ein': ('Ein', None),
    'Ein: ext. Sign.': ('Akustik eingeschaltet', None),
    'Ein: Revision': ('Revision eingeschaltet', None),
    'Ein: üE': ('ÜE eingeschaltet', None),
    'Feuerwehr alarmiert': ('Feuerwehr alarmiert', None),
    'Feuerwehr rufen': ('Feuerwehr rufen', None),
    'Hauptalarm': ('Hauptalarm', None),
    'Melder ausgelöst': ('Melder ausgelöst', None),
    'PC  FIFO auslesen': ('PC  FIFO auslesen', None),
    'PC  Param. auslesen': ('PC  Param. auslesen', None),
    'PC  Texte auslesen': ('PC  Texte auslesen', None),
    'Reset BMZ': ('Reset BMZ', None),
    'Ruh': ('Ruh', None),
    'Ruh: Akku            Db': ('Akku wieder vorhanden', None),
    'Ruh: Netzausfall': ('Netz wieder vorhanden', None),
    'SD entriegelt': ('SD entriegelt', None),
    'SD-Alarm': ('SD-Alarm', None),
    'Stö': ('Störung', None),
    'Stö: Akku            Db': ('Störung Akku', None),
    'Stö: Erdschluss': ('Erdschluss', None),
    'Stö: Netzausfall': ('Netzausfall', None),
    'Störung Ringleitung (Drahtbruch)': ('Störung Ringleitung (Drahtbruch)', None),
    'Störung Ringleitung (Kurzschluß)': ('Störung Ringleitung (Kurzschluß)', None),
    'Störung Ringleitung': ('Störung Ringleitung', None),
    'TA': ('TA', None),
}

PATTERN = (
    # pattern 0:
    re.compile(
        r'(?P<Datum>\d{2}-\d{2}-\d{2})\s*'
        r'(?P<uhrzeit>\d{2}:\d{2}:\d{2})\s*'
        r'(?P<Info>.*)?'
    ),
    # pattern 1:
    re.compile(
        r'\s*((AW:\s'
        r'(?P<AW>\d+))|St.: Loop\s'
        r'(?P<Loop>\d+)\s'
        r'(?P<Fault>..).*$|\s*?'
        r'(?P<event>.*?)\s*?G'
        r'(?P<MG>\d+)(\s*M'
        r'(?P<EM>\d+)\s.'
        r'S(?P<S>\d+)\sA'
        r'(?P<A>\d+).)?)'
    ),
    # pattern 2:
    re.compile(
        r'\s*(AW:\s'
        r'(?P<AW>\d+)(\s*AS:\s*'
        r'(?P<AS>\d+)\s*Typ:\s*'
        r'(?P<Typ>.*))?|'
        r'(?P<Ort>.*))'
    ),
    # pattern 3:
    re.compile(
        r'\s*'
        r'(?P<event>.*?)\s*: G0*'
        r'(?P<MG>\d*)\s*M0*'
        r'(?P<EM>\d*)'
    ),
)

COLUMNS = (
    ColumnDefn(title=u'Datum', value_getter='datum', align='center', width=80, minimum_width=40, string_converter="%d.%m.%Y"),
    ColumnDefn(title=u'Uhrzeit', value_getter='uhrzeit', align='center', width=80, minimum_width=40, string_converter="%X"),
    ColumnDefn(title=u'Ereignis', value_getter='event', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'AW', value_getter='AW', align='center', width=80, minimum_width=40),
    ColumnDefn(title=u'Ort', value_getter='Ort', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Gruppe', value_getter='event', align='center', width=80, minimum_width=40),
    ColumnDefn(title=u'Melder', value_getter='event', align='center', width=80, minimum_width=40),
    ColumnDefn(title=u'S', value_getter='S', align='center', width=80, minimum_width=40),
    ColumnDefn(title=u'A', value_getter='A', align='center', width=80, minimum_width=40),
)
