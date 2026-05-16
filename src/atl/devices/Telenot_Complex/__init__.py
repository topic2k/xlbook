# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

from ...gui.columns import ATLColumn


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
    'Fern PSP senden': ('Fern PSP senden', 1),
    # Senden/Errichter-Varianten
    'Fern PSP senden Errichter': ('Fern PSP senden', 1),
    'Fernbedien.  ein': ('Fernbedien.  ein', 1),
    'Fernbedien.  aus': ('Fernbedien.  aus', 1),
    # Errichter-Varianten (Einzeiler wie die normalen Fernbedien-Meldungen)
    'Fernbedien.  einErrichter': ('Fernbedien.  ein', 1),
    'Fernbedien.  ausErrichter': ('Fernbedien.  aus', 1),
    # Uhrzeit-Fernabgleich (Errichter-Variante als Einzeiler)
    'Uhrzeit (fern)  Errichter': ('Uhrzeit (fern)', 1),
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
    'unscharf': ('unscharf', 3),
}

PATTERN = (
    re.compile(
        r"^(?P<lognr>[0-9]{4}) (?P<uhrzeit>[0-9]{2}h[0-9]{2}) "
        r"(?P<datum>[0-9]{2}.[0-9]{2}) (?P<event>.+?)(?P<nr>[0-9]*?)\s*?$"
    ),
    re.compile(r"(?P<alarmtypnr>.*): (?P<alarmtyp>.*)"),
    re.compile(r"(?P<event>.*)"),
    re.compile(r"\s*(?P<node>.*?)\s*-(?P<hwtyp>(Mbus|MG|DK|Adr...))\s*(?P<adr>\S*)\s*"),
    re.compile(r"(\s*Key\s*(?P<key>.*))?(?(key)|(?P<ort>.*))"),
    re.compile(r"(\s*Bereich.?\s*(?P<bereich>.*))?(?(bereich)|(?P<ort>.*))"),
    re.compile(
        r"(?P<lognr>[0-9]{4}) (?P<uhrzeit>[0-9]{2}h[0-9]{2}) "
        r"(?P<datum>[0-9]{2}.[0-9]{2})\s*(?P<d1>MB)?(?(d1)\s*(?P<meldebereich>\d*)\s*)"
        r"(?P<event>.*?(?= Ber\.|$))(?P<ber>\s*Ber\.)?(?(ber)\s*(?P<bereich>.*))"
    ),
)

COLUMNS = (
    ATLColumn(id='lognr', title='LogNr', value_getter='lognr', align='left'),  #, width=80, min_width=40),
    ATLColumn(id='datum', title='Datum', value_getter='datum', align='center', width=80, min_width=40, string_converter='%x'),  # "%d.%m.%Y"),
    ATLColumn(id='uhrzeit', title='Uhrzeit', value_getter='uhrzeit', align='center', width=80, min_width=40, string_converter='%H:%M'),
    ATLColumn(id='event', title='Ereignis', value_getter='event', align='left', width=80, min_width=40),
    ATLColumn(id='alarmtypnr', title='AlarmTypNr', value_getter='alarmtypnr', align='center', width=80, min_width=40),
    ATLColumn(id='alarmtyp', title='AlarmTyp', value_getter='alarmtyp', align='left', width=80, min_width=40),
    ATLColumn(id='node', title='Node', value_getter='node', align='left', width=80, min_width=40),
    ATLColumn(id='hwtyp', title='HWTyp', value_getter='hwtyp', align='left', width=80, min_width=40),
    ATLColumn(id='adr', title='Adr', value_getter='adr', align='left', width=80, min_width=40),
    ATLColumn(id='ort', title='Ort', value_getter='ort', align='left', width=80, min_width=40),
    ATLColumn(id='key', title='Key', value_getter='key', align='left', width=80, min_width=40),
    ATLColumn(id='bereich', title='Bereich', value_getter='bereich', align='left', width=80, min_width=40),
    ATLColumn(id='meldebereich', title='Meldebereich', value_getter='meldebereich', align='left', width=80, min_width=40),
)
