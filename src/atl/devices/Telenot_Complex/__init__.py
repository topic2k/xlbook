# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

from ...gui.ObjectListView2 import ColumnDefn


DEVICE_EVENTS = {
    # 0: self.parse_line
    # 1: self.parsing_1 = Einzeiler
    # 2: self.parsing_2 = Zweizeiler
    # 3: self.parsing_4 = Dreizeiler
    # 4: self.parsing_7 = Fünfzeiler
    'Akku ok': ('Akkustörung aufgehoben', 2),
    'Akkustoerung': ('Akkustörung', 2),
    'Alarm': ('Alarm', 4),
    'Code entsperrt': ('Code entsperrt', 3),
    'Code geaendert': ('Code geändert', 3),
    'Code gesperrt': ('Code gesperrt', 3),
    'DK-Slave': ('DK-Slave', 4),
    'Einmannrevision': ('Einmannrevision', 4),
    'entsperrt': ('MB entsperrt', 3),
    'ext.scharf': ('ext.scharf', 3),
    'Fern ESP empf.': ('Fern ESP empf.', 1),
    'Fern PSP empf.': ('Fern PSP empf.', 1),
    'Fernbedien.  ein': ('Fernbedien.  ein', 1),
    'Fernbedien.  aus': ('Fernbedien.  aus', 1),
    'Gehtest ein': ('Gehtest ein', 1),
    'gesperrt': ('MB gesperrt', 3),
    'int.scharf': ('int.scharf', 3),
    'Klarmeldung': ('Klarmeldung', 0),
    'Netz ok': ('Netz ok', 2),
    'Netzstoerung': ('Netzstörung', 2),
    'Neustart': ('Neustart', 1),
    'Neustart Master': ('Neustart Master', 1),
    'Ruecksetzen': ('Rücksetzen', 3),
    'Sabo ruecksetzen': ('Sabotage zurückgesetzt', 3),
    'Schaltfunkt.': ('Schaltfunktion', 3),
    'Scharf-Versuch M': ('Scharf-Versuch', 4),
    'Service ein': ('Service ein', 3),
    'unbekannt': ('unbekannt (Einmannrevesion PC?)', 1),
    'unscharf': ('unscharf', 3),
}

PATTERN = (
    re.compile(
        r"^(?P<LogNr>[0-9]{4}) (?P<Uhrzeit>[0-9]{2}h[0-9]{2}) "
        r"(?P<Datum>[0-9]{2}.[0-9]{2}) (?P<Event>.+?)(?P<NR>[0-9]*?)\s*?$"
    ),
    re.compile(r"(?P<AlarmTypNr>.*): (?P<AlarmTyp>.*)"),
    re.compile(r"(?P<Event>.*)"),
    re.compile(r"\s*(?P<Node>.*?)\s*-(?P<HWTyp>(Mbus|MG|DK|Adr...))\s*(?P<Adr>\S*)\s*"),
    re.compile(r"(\s*Key\s*(?P<Key>.*))?(?(Key)|(?P<Ort>.*))"),
    re.compile(r"(\s*Bereich.?\s*(?P<Bereich>.*))?(?(Bereich)|(?P<Ort>.*))"),
    re.compile(
        r"(?P<LogNr>[0-9]{4}) (?P<Uhrzeit>[0-9]{2}h[0-9]{2}) "
        r"(?P<Datum>[0-9]{2}.[0-9]{2})\s*(?P<d1>MB)?(?(d1)\s*(?P<Meldebereich>\d*)\s*)"
        r"(?P<Event>.*?(?= Ber\.|$))(?P<Ber>\s*Ber\.)?(?(Ber)\s*(?P<Bereich>.*))"
    ),
)

COLUMNS = (
    ColumnDefn(title='LogNr', value_getter='LogNr', align='left'), #, width=80, minimum_width=40),
    ColumnDefn(title='Datum', value_getter='Datum', align='center', width=80, minimum_width=40, string_converter='%x'),  # "%d.%m.%Y"),
    ColumnDefn(title='Uhrzeit', value_getter='Uhrzeit', align='center', width=80, minimum_width=40, string_converter='%X'),
    ColumnDefn(title='Ereignis', value_getter='Event', align='left', width=80, minimum_width=40),
    ColumnDefn(title='AlarmTypNr', value_getter='AlarmTypNr', align='center', width=80, minimum_width=40),
    ColumnDefn(title='AlarmTyp', value_getter='AlarmTyp', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Node', value_getter='Node', align='left', width=80, minimum_width=40),
    ColumnDefn(title='HWTyp', value_getter='HWTyp', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Adr', value_getter='Adr', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Ort', value_getter='Ort', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Key', value_getter='Key', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Bereich', value_getter='Bereich', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Meldebereich', value_getter='Meldebereich', align='left', width=80, minimum_width=40),
)
