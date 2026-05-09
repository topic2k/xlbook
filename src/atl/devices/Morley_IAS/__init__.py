# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

from ...gui.columns import ATLColumn


# Variante 1
# "                 FRE 29/12/2023 11:35:52"
# " Alle Elemente in den Spezifiationen   "
# "                 FRE 29/12/2023 11:35:53"
# " Alle Elemente in den Spezifiationen   "
# "                 FRE 29/12/2023 11:35:53"
# "*Alle Elemente in den Spezifiationen*  "
# noinspection RegExpRedundantEscape
pat_variante_1_zeile_1 = re.compile(
r"""
^(\s*?(?P<weekday>[A-Z]{3})?\s(?P<day>\d+)\/
(?P<month>\d+)(.*)(?P<year>\d{4})\s*?(?P<system_time>\d{2}:\d{2}:\d{2}))$
""",
    flags=re.MULTILINE | re.IGNORECASE | re.VERBOSE | re.UNICODE
)

# Variante 2
# "ALARM          01/01  D001/2  OPT  11:35"
# "                    BÜRO                "
# noinspection RegExpRedundantEscape
pat_variante_2_zeile_1 = re.compile(
    r"^(?P<event>.*?)?\s*?(?P<entry_no>\d+)\/(?P<entries_count>\d+)\s*?D(?P<mg>\d+)\/"
    r"(?P<em>\d+)\s*(?P<device_type>.*?)\s*(?P<evt_time>\d{2}:\d{2})$"
)

# Variante 3
# "STÖRUNG        01/01   G001   -    11:56"
# "                             R1 A010    "
#
# "STÖRUNG        09/78   G001   -    11:56"
# "EG Eingang                   R1 A168    "
regex_str = r"""
    ^
    (?P<event>.*?)
    \s*?
    (?P<entry_no>\d+)
    \/
    (?P<entries_count>\d+)
    \s*?
    [GZ](?P<mg>\d+)
    \s*?
    (-|(?P<element_type>\w*?))
    \s*?
    (?P<evt_time>\d{2}:\d{2})
    $
    """
pat_variante_3_zeile_1 = re.compile(regex_str, re.MULTILINE | re.IGNORECASE | re.VERBOSE | re.UNICODE)
# noinspection RegExpRedundantEscape
pat_variante_3_zeile_2 = re.compile(
    r"^(?P<mg_text>.*?)\s*?[RL](?P<loop>\d+)\s*?A(?P<adr>\d+)\s*?$"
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
# noinspection RegExpRedundantEscape
pat_variante_4_zeile_1 = re.compile(
    r"^(?P<event>.*?)\s*?(.((G(?P<mg>\d+))( - G(?P<mg2>\d+))?|"
    r"(?P<loop>(?<=R)\d+?)))?\s*(?P<evt_time>\d{2}:\d{2})?$"
)


DEVICE_EVENTS = {
    # 'Text wie von Anlage': ('angepasster Text', 'zusätzliches, zB welches Pattern fürs parsen verwendet soll')
    # 'x': ("Element abgeschaltet",),
    'ABGESCHALTET': ('ABGESCHALTET',),
    'ABSCH. LOKALE EING.': ("Lokale Eingänge abgeschaltet",),
    'ABSCH. STÖR RELAIS': ("Störungsrelais abgeschaltet",),
    'AKUSTIK ABSCHALTEN': ("Akustik abgeschaltet",),
    'ALARM': ('ALARM',),
    'BEDIENUNG': ('BEDIENUNG',),
    'Element abgeschaltet': ('Element abgeschaltet',),
    'ELEMENT K. ANTWORT': ('ELEMENT K. ANTWORT',),
    'EVAKUIERUNG': ('EVAKUIERUNG',),
    'FAULT': ('FAULT',),
    'FAULT: NO MAINS SUPPLY': ('FAULT: NO MAINS SUPPLY',),
    'GRUPPE ABSCHALTEN': ("Gruppe abgeschaltet",),
    'GRUPPENTEST': ('GRUPPENTEST',),
    'KURZSCHLUSS RING': ('KURZSCHLUSS RING',),
    'L3 Change Passcode': ('L3 Change Passcode',),
    'START GRUPPENTEST': ('START GRUPPENTEST',),
    'STRG. ABSCHALTEN': ("Steuerungen abgeschaltet",),
    'STÖRUNG': ("STÖRUNG",),
    'STÖRUNG: AKKUS FEHLEN': ('STÖRUNG: AKKUS FEHLEN',),
    'STÖRUNG: ELEMENT K. ANTWORT': ("STÖRUNG: ELEMENT K. ANTWORT",),
    'STÖRUNG: EXT. NT NEU': ('STÖRUNG: EXT. NT NEU',),
    'STÖRUNG: KURZSCHLUSS RING': ("STÖRUNG: KURZSCHLUSS RING",),
    'STÖRUNG: NETZAUSFALL': ('STÖRUNG: NETZAUSFALL',),
    'STÖRUNG: NEUSTART CPU': ('STÖRUNG: NEUSTART CPU',),
    'STÖRUNG: UNTERBRECHUNG RING': ("STÖRUNG: UNTERBRECHUNG RING",),
    'TEST FEUERALARM': ('TEST FEUERALARM',),
    'UNTERBRECHUNG RING': ('UNTERBRECHUNG RING',),
}


COLUMNS = (
    ATLColumn(
        id='datum',
        title='datum',
        value_getter='datum',
        width=50,
        min_width=40,
        string_converter='%d.%m.%Y',
    ),
    ATLColumn(
        id='evt_time',
        title='uhrzeit',
        value_getter='evt_time',
        width=50,
        min_width=40,
        string_converter='%X',
    ),
    ATLColumn(
        id='event',
        title='Ereignis',
        value_getter='event',
        width=140,
        min_width=40
    ),
    ATLColumn(
        id='mg',
        title='MG',
        value_getter='mg',
        width=40,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        id='em',
        title='EM',
        value_getter='em',
        width=40,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        id='device_type',
        title='Typ',
        value_getter='device_type',
        width=50,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        id='loop',
        title='Ring',
        value_getter='loop',
        width=40,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        id='adr',
        title='Adresse',
        value_getter='adr',
        width=40,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        id='mg_text',
        title='Gruppentext',
        value_getter='mg_text',
        width=140,
        min_width=40
    ),
    ATLColumn(
        id='em_text',
        title='Meldertext',
        value_getter='em_text',
        width=140,
        min_width=40
    ),
)
