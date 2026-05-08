# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

from ...gui.columns import ATLColumn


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
        r'(?P<datum>\d{2}-\d{2}-\d{2})\s*'
        r'(?P<uhrzeit>\d{2}:\d{2}:\d{2})\s*'
        r'(?P<info>.*)?'
    ),
    # pattern 1:
    re.compile(
        r'\s*((AW:\s'
        r'(?P<aw>\d+))|St.: Loop\s'
        r'(?P<loop>\d+)\s'
        r'(?P<fault>..).*$|\s*?'
        r'(?P<event>.*?)\s*?G'
        r'(?P<mg>\d+)(\s*M'
        r'(?P<em>\d+)\s.'
        r'S(?P<s>\d+)\sA'
        r'(?P<a>\d+).)?)'
    ),
    # pattern 2:
    re.compile(
        r'\s*(AW:\s'
        r'(?P<aw>\d+)(\s*AS:\s*'
        r'(?P<as>\d+)\s*Typ:\s*'
        r'(?P<typ>.*))?|'
        r'(?P<ort>.*))'
    ),
    # pattern 3:
    re.compile(
        r'\s*'
        r'(?P<event>.*?)\s*: G0*'
        r'(?P<mg>\d*)\s*M0*'
        r'(?P<em>\d*)'
    ),
)

COLUMNS = (
    ATLColumn(id='datum', title=u'Datum', value_getter='datum', align='center', width=80, min_width=40, string_converter="%d.%m.%Y"),
    ATLColumn(id='uhrzeit', title=u'Uhrzeit', value_getter='uhrzeit', align='center', width=80, min_width=40, string_converter="%X"),
    ATLColumn(id='event', title=u'Ereignis', value_getter='event', align='left', width=80, min_width=40),
    ATLColumn(id='aw', title=u'AW', value_getter='aw', align='center', width=80, min_width=40),
    ATLColumn(id='ort', title=u'Ort', value_getter='ort', align='left', width=80, min_width=40),
    ATLColumn(id='gruppe', title=u'Gruppe', value_getter='event', align='center', width=80, min_width=40),
    ATLColumn(id='melder', title=u'Melder', value_getter='event', align='center', width=80, min_width=40),
    ATLColumn(id='s', title=u'S', value_getter='s', align='center', width=80, min_width=40),
    ATLColumn(id='a', title=u'A', value_getter='a', align='center', width=80, min_width=40),
)
