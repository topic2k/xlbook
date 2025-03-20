# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from ...gui.ObjectListView2 import ColumnDefn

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
    "D A T U M  geändert": ("Datum geändert", False),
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
    "Z E I T  geändert": ("Uhrzeit geändert", False),
    "Zentrale zurückges.": ("Zentrale zurückges.", False),
}

COLUMNS = (
    ColumnDefn(title='Datum', value_getter='Datum', align='left', width=80, minimum_width=40, string_converter="%d.%m.%Y"),
    ColumnDefn(title='Uhrzeit', value_getter='Uhrzeit', align='left', width=80, minimum_width=40, string_converter="%X"),
    ColumnDefn(title='Ereignis', value_getter='Ereignis', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Parameter', value_getter='Parameter', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Gruppe', value_getter='event', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Melder', value_getter='event', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Relais', value_getter='Relais', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Leitung', value_getter='Leitung', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Kanal', value_getter='Kanal', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Koppler', value_getter='Koppler', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Netz', value_getter='Netz', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Sektor', value_getter='Sektor', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Zentrale', value_getter='Zentrale', align='left', width=80, minimum_width=40),
)
