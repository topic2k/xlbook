# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2023 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2023 ALARM-TEC GmbH <info@alarm-tec.de>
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
    'TFCT': 'eK FCT',
}

DEVICE_EVENTS = {
    # False : Zweizeilige Ereignisse
    # True : Dreizeilige Ereignisse
    u"ÜE abgeschaltet": (u"ÜE abgeschaltet", False),
    u"ÜE eingeschaltet": (u"ÜE eingeschaltet", False),
    u"ÜE-Rückmeldung erkannt": (u"ÜE-Rückmeldung erkannt", False),
    u"ABSCHALTUNG": (u"ABSCHALTUNG", False),
    u"ABSCHALTUNG-ENDE": (u"ABSCHALTUNG-ENDE", False),
    u"Akustik abgeschaltet": (u"Akustik abgeschaltet", False),
    u"Akustik eingeschaltet": (u"Akustik eingeschaltet", False),
    u"ANSTEUERUNG": (u"ANSTEUERUNG", False),
    u"ANSTEUERUNG-ENDE": (u"ANSTEUERUNG-ENDE", False),
    u"BEDIENSTUFE geändert": (u"BEDIENSTUFE geändert", False),
    u"D A T U M  geändert": (u"Datum geändert", False),
    u"DECKELKONTAKT geschl.": (u"DECKELKONTAKT geschl.", False),
    u"DECKELKONTAKT offen": (u"DECKELKONTAKT offen", False),
    u"EINSCHALTEN": (u"EINSCHALTEN", False),
    u"EINSCHALTEN-ENDE": (u"EINSCHALTEN-ENDE", False),
    u"FEUER": (u"FEUER", False),
    u"FEUER Ltg.": (u"FEUER Ltg.", False),
    u"FEUER Ltg.-ENDE": (u"FEUER Ltg.-ENDE", False),
    u"FEUER-ENDE": (u"FEUER-ENDE", False),
    u"LTG-STÖRUNG": (u"LTG-STÖRUNG", False),
    u"LTG-STÖRUNG-ENDE": (u"LTG-STÖRUNG-ENDE", False),
    u"MELDERTAUSCH": (u"MELDERTAUSCH", False),
    u"MELDERTAUSCH-ENDE": (u"MELDERTAUSCH-ENDE", False),
    u"REVISION gesetzt": (u"REVISION gesetzt", False),
    u"REVISION zurückges.": (u"REVISION zurückges.", False),
    u"Signalgeber zurückgesetzt": (u"Signalgeber zurückgesetzt", False),
    u"STÖRUNG": (u"STÖRUNG", False),
    u"STÖRUNG-ENDE": (u"STÖRUNG-ENDE", False),
    u"SYST. STÖRUNG": (u"SYST. STÖRUNG", False),
    u"SYST. STÖRUNG-ENDE": (u"SYST. STÖRUNG-ENDE", False),
    u"TAL": (u"TAL", False),
    u"TAL-ENDE": (u"TAL-ENDE", False),
    u"TASTATUR frei": (u"TASTATUR frei", False),
    u"TASTATUR gesperrt": (u"TASTATUR gesperrt", False),
    u"TEST-ALARM": (u"TEST-ALARM", False),
    u"TEST-ALARM-ENDE": (u"TEST-ALARM-ENDE", False),
    u"TESTBETRIEB": (u"TESTBETRIEB", False),
    u"TESTBETRIEB-ENDE": (u"TESTBETRIEB-ENDE", False),
    u"VORALARM": (u"VORALARM", False),
    u"VORALARM-ENDE": (u"VORALARM-ENDE", False),
    u"Warten auf ÜE Rückmeldung": (u"Warten auf ÜE Rückmeldung", False),
    u"Z E I T  geändert": (u"Uhrzeit geändert", False),
    u"Zentrale zurückges.": (u"Zentrale zurückges.", False),
}

COLUMNS = (
    ColumnDefn(title=u'Datum', value_getter='Datum', align='left', width=80, minimum_width=40, string_converter="%d.%m.%Y"),
    ColumnDefn(title=u'Uhrzeit', value_getter='Uhrzeit', align='left', width=80, minimum_width=40, string_converter="%X"),
    ColumnDefn(title=u'Ereignis', value_getter='Ereignis', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Parameter', value_getter='Parameter', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Gruppe', value_getter='MG', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Melder', value_getter='EM', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Relais', value_getter='Relais', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Leitung', value_getter='Leitung', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Kanal', value_getter='Kanal', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Koppler', value_getter='Koppler', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Netz', value_getter='Netz', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Sektor', value_getter='Sektor', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Zentrale', value_getter='Zentrale', align='left', width=80, minimum_width=40),
)
