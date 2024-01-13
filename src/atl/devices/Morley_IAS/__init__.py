# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

from ...gui.ObjectListView2 import ColumnDefn

# import re
#
# import wx
# from ...gui.ObjectListView2 import ColumnDefn

# Variante 1
# "                 FRE 29/12/2023 11:35:52"
# " Alle Elemente in den Spezifiationen   "
# "                 FRE 29/12/2023 11:35:53"
# " Alle Elemente in den Spezifiationen   "
# "                 FRE 29/12/2023 11:35:53"
# "*Alle Elemente in den Spezifiationen*  "
pat_zeile_1_variante_1 = re.compile(
    r"^(\s*?(?P<weekday>[A-Z]{3})?\s(?P<day>\d+)\/(?P<month>\d+)(.*)(?P<year>\d{4})\s*?(?P<system_time>\d{2}:\d{2}:\d{2}))$"
)

# Variante 2
# "ALARM          01/01  D001/2  OPT  11:35"
# "                    BÜRO                "
pat_zeile_1_variante_2 = re.compile(
    r"^(?P<event>.*?)?\s*?(?P<entry_no>\d+)\/(?P<entries_count>\d+)\s*?D(?P<mg>\d+)\/(?P<em>\d+)\s*(?P<device_type>.*?)\s*(?P<evt_time>.{5})$"
)

# Variante 3
# "STÖRUNG        01/01   G001   -    11:56"
# "                             R1 A010    "
#
# "STÖRUNG        09/78   G001   -    11:56"
# "EG Eingang                   R1 A168    "
pat_zeile_1_variante_3 = re.compile(
    r"^(?P<event>.*?)\s*?(?P<entry_no>\d+)\/(?P<entries_count>\d+)\s*?G(?P<mg>\d+)\s*?-\s*?(?P<evt_time>.{5})$"
)
pat_zeile_2_variante_3 = re.compile(
    r"^(?P<mg_text>.*?)\s*?R(?P<loop>\d+)\s*?A(?P<adr>\d+)\s*?$"
)

# Variante 4
# "ABGESCHALTET                       01:03"
# "AKUSTIK ABSCHALTEN                      "
#
# "ABGESCHALTET       G001            02:09"
# "GRUPPE ABSCHALTEN                       "
#
# "STÖRUNG                R2          11:56"
# "KURZSCHLUSS RING                        "
#
# "GRUPPENTEST        G001 - G100     00:00"
# "START GRUPPENTEST                       "
pat_zeile_1_variante_4 = re.compile(
    r"^(?P<event>.*?)\s*?(.((G(?P<mg>\d+))( - G(?P<mg2>\d+))?|(?P<loop>(?<=R)\d+?)))?\s*(?P<evt_time>\d{2}:\d{2})?$"
)


DEVICE_EVENTS = {
    # 'Text wie von Anlage': ('angepasster Text', 'zusätzliches, zB welches Pattern fürs parsen verwendet soll')
    'KURZSCHLUSS RING': ('KURZSCHLUSS RING',),
    'UNTERBRECHUNG RING': ('UNTERBRECHUNG RING',),
    'ELEMENT K. ANTWORT': ('ELEMENT K. ANTWORT',),
    'ALARM': ('ALARM',),
    'GRUPPENTEST': ('GRUPPENTEST',),
    'TEST FEUERALARM': ('TEST FEUERALARM',),
    'ABGESCHALTET': ('ABGESCHALTET',),
    'AKUSTIK ABSCHALTEN': ("Akustik abgeschaltet",),
    'ABSCH. STÖR RELAIS': ("Störungsrelais abgeschaltet",),
    'STRG. ABSCHALTEN': ("Steuerungen abgeschaltet",),
    'ABSCH. LOKALE EING.': ("Lokale Eingänge abgeschaltet",),
    'GRUPPE ABSCHALTEN': ("Gruppe abgeschaltet",),
    'x': ("Element abgeschaltet",),
    'START GRUPPENTEST': ('START GRUPPENTEST',),
    'STÖRUNG: ELEMENT K. ANTWORT': ("STÖRUNG: ELEMENT K. ANTWORT",),
    'STÖRUNG': ("STÖRUNG",),
    'STÖRUNG: KURZSCHLUSS RING': ("STÖRUNG: KURZSCHLUSS RING",),
    'STÖRUNG: UNTERBRECHUNG RING': ("STÖRUNG: UNTERBRECHUNG RING",),
    'ALARM in Test': ("ALARM in Test",),
    'STÖRUNG: AKKUS FEHLEN': ('STÖRUNG: AKKUS FEHLEN',),
    'STÖRUNG: NEUSTART CPU': ('STÖRUNG: NEUSTART CPU',),
    'STÖRUNG: NETZAUSFALL': ('STÖRUNG: NETZAUSFALL',),
    'STÖRUNG: EXT. NT NEU': ('STÖRUNG: EXT. NT NEU',),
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
    #     value_getter='LogNr',
    #     width=80,
    #     minimum_width=40
    # ),
    # ColumnDefn(
    #     title='Wochentag',
    #     value_getter='Wochentag',
    #     width=40,
    #     minimum_width=40
    # ),
    ColumnDefn(
        title='Datum',
        value_getter='datum',
        width=50,
        minimum_width=40,
        # string_converter='%d.%m.%Y'
    ),
    ColumnDefn(
        title='Uhrzeit',
        value_getter='evt_time',
        width=50,
        minimum_width=40,
        # string_converter='%X',
    ),
    ColumnDefn(
        title='Ereignis',
        value_getter='event',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='MG',
        value_getter='mg',
        width=40,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='EM',
        value_getter='em',
        width=40,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='Typ',
        value_getter='device_type',
        width=50,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='Ring',
        value_getter='loop',
        width=40,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='Adresse',
        value_getter='adr',
        width=40,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='Gruppentext',
        value_getter='mg_text',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='Meldertext',
        value_getter='em_text',
        width=140,
        minimum_width=40
    ),
)
