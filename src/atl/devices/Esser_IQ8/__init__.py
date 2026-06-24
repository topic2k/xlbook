# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from ...gui.columns import ATLColumn

DEVICE_TYPES = {
    'DO': 'OPT',
    'DO2T': 'O²T',
    'DO2T_ALARM': 'O²T/Akustik',
    'DOT': 'OT',
    'DOTI': 'OTI',
    'DOTG': 'OTG',
    'DO_ALARM': 'OPT/Akustik',
    'DTDIFF': 'TDIFF',
    'DTMAX': 'TMAX',
    'MCP': 'DKM',
    'SALARM_NG': 'IQ8 Sounder',
    'T1G': 'eK 1G',
    'T12R': 'eK 12R',
    'T4G2R': 'eK 4G2R',
    'T4G2R_EOL': 'eK 4G2R EOL',
    'TAL': 'TAL',
    'TFAAST_LT_EB': 'FAAST LT EB',
    'TFCT': 'eK FCT',
}

DEVICE_EVENTS = {
    # False : Zweizeilige Ereignisse
    # True : Dreizeilige Ereignisse
    "ÜE abgeschaltet": ("ÜE abgeschaltet", False),
    "ÜE eingeschaltet": ("ÜE eingeschaltet", False),
    "ÜE-Rückmeldung erkannt": ("ÜE-Rückmeldung erkannt", False),
    "ABSCHALTUNG": ("ABSCHALTUNG", False),
    "ABSCHALTUNG-ENDE": ("ABSCHALTUNG-ENDE", False),
    "Akustik abgeschaltet": ("Akustik abgeschaltet", False),
    "Akustik eingeschaltet": ("Akustik eingeschaltet", False),
    "ANSTEUERUNG": ("ANSTEUERUNG", False),
    "ANSTEUERUNG-ENDE": ("ANSTEUERUNG-ENDE", False),
    "BEDIENSTUFE geändert": ("BEDIENSTUFE geändert", False),
    "Datum geändert": ("Datum geändert", False),
    "DECKELKONTAKT geschl.": ("DECKELKONTAKT geschl.", False),
    "DECKELKONTAKT offen": ("DECKELKONTAKT offen", False),
    "EINSCHALTEN": ("EINSCHALTEN", False),
    "EINSCHALTEN-ENDE": ("EINSCHALTEN-ENDE", False),
    "FEUER": ("FEUER", False),
    "FEUER Ltg.": ("FEUER Ltg.", False),
    "FEUER Ltg.-ENDE": ("FEUER Ltg.-ENDE", False),
    "FEUER-ENDE": ("FEUER-ENDE", False),
    "LTG-STÖRUNG": ("LTG-STÖRUNG", False),
    "LTG-STÖRUNG-ENDE": ("LTG-STÖRUNG-ENDE", False),
    "MELDERTAUSCH": ("MELDERTAUSCH", False),
    "MELDERTAUSCH-ENDE": ("MELDERTAUSCH-ENDE", False),
    "REVISION gesetzt": ("REVISION gesetzt", False),
    "REVISION zurückges.": ("REVISION zurückges.", False),
    "Signalgeber zurückgesetzt": ("Signalgeber zurückgesetzt", False),
    "STÖRUNG": ("STÖRUNG", False),
    "STÖRUNG-ENDE": ("STÖRUNG-ENDE", False),
    "SYST. STÖRUNG": ("SYST. STÖRUNG", False),
    "SYST. STÖRUNG-ENDE": ("SYST. STÖRUNG-ENDE", False),
    "TAL": ("TAL", False),
    "TAL-ENDE": ("TAL-ENDE", False),
    "TASTATUR frei": ("TASTATUR frei", False),
    "TASTATUR gesperrt": ("TASTATUR gesperrt", False),
    "TEST-ALARM": ("TEST-ALARM", False),
    "TEST-ALARM-ENDE": ("TEST-ALARM-ENDE", False),
    "TESTBETRIEB": ("TESTBETRIEB", False),
    "TESTBETRIEB-ENDE": ("TESTBETRIEB-ENDE", False),
    "VORALARM": ("VORALARM", False),
    "VORALARM-ENDE": ("VORALARM-ENDE", False),
    "Warten auf ÜE Rückmeldung": ("Warten auf ÜE Rückmeldung", False),
    "Uhrzeit geändert": ("Uhrzeit geändert", False),
    "Zentrale zurückges.": ("Zentrale zurückges.", False),
}

# Zuordnung serieller Raw-Event-Namen → kanonische Event-Namen.
# Diese Umbenennung geschieht ausschließlich beim seriellen Parsen,
# nicht über DEVICE_EVENTS (das nur für CSV-Events zuständig ist).
SERIAL_EVENT_MAP = {
    "ABSCHALTUNG aufgehoben": "ABSCHALTUNG-ENDE",
    "ANGESTEUERT": "ANSTEUERUNG",
    "ANSTEUERUNG beendet": "ANSTEUERUNG-ENDE",
    "D A T U M  geändert": "Datum geändert",
    "EINSCHALTEN beendet": "EINSCHALTEN-ENDE",
    "LTG-STÖRUNG aufgehoben": "LTG-STÖRUNG-ENDE",
    "REVISION zurückgesetzt": "REVISION zurückges.",
    "STÖRUNG aufgehoben": "STÖRUNG-ENDE",
    "SYST. STÖRUNG erkannt": "SYST. STÖRUNG",
    "SYST. STÖRUNG beendet": "SYST. STÖRUNG-ENDE",
    "SYST. STÖRUNG  beendet": "SYST. STÖRUNG-ENDE",
    "TEST-ALARM zurückgesetzt": "TEST-ALARM-ENDE",
    "TESTBETRIEB beendet": "TESTBETRIEB-ENDE",
    "Z E I T  geändert": "Uhrzeit geändert",
    "DECKELKONTAKT geschlossen": "DECKELKONTAKT geschl.",
}

COLUMNS = (
    ATLColumn(id='datum', title='Datum', value_getter='datum', align='left', width=80, min_width=40, string_converter="%d.%m.%Y"),
    ATLColumn(id='uhrzeit', title='Uhrzeit', value_getter='uhrzeit', align='left', width=80, min_width=40, string_converter="%X"),
    ATLColumn(id='event', title='Ereignis', value_getter='event', align='left', width=80, min_width=40),
    ATLColumn(id='text', title='Text', value_getter='text', align='left', width=120, min_width=40),
    ATLColumn(id='gruppe', title='Gruppe', value_getter='gruppe', align='left', width=80, min_width=40),
    ATLColumn(id='melder', title='Melder', value_getter='melder', align='left', width=80, min_width=40),
    ATLColumn(id='relais', title='Relais', value_getter='relais', align='left', width=80, min_width=40),
    ATLColumn(id='leitung', title='Leitung', value_getter='leitung', align='left', width=80, min_width=40),
    ATLColumn(id='zentrale', title='Zentrale', value_getter='zentrale', align='left', width=80, min_width=40),
    ATLColumn(id='info', title='Info', value_getter='info', align='left', width=120, min_width=40),
    ATLColumn(id='kanal', title='Kanal', value_getter='kanal', align='left', width=80, min_width=40),
    ATLColumn(id='koppler', title='Koppler', value_getter='koppler', align='left', width=80, min_width=40),
    ATLColumn(id='netz', title='Netz', value_getter='netz', align='left', width=80, min_width=40),
    ATLColumn(id='sektor', title='Sektor', value_getter='sektor', align='left', width=80, min_width=40),
)
