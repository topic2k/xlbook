# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from ObjectListView2 import ColumnDefn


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
    ColumnDefn(title=u'Datum', valueGetter='Datum', align='left', width=80, minimumWidth=40, stringConverter="%d.%m.%Y"),
    ColumnDefn(title=u'Uhrzeit', valueGetter='Uhrzeit', align='left', width=80, minimumWidth=40, stringConverter="%X"),
    ColumnDefn(title=u'Ereignis', valueGetter='Ereignis', align='left', width=80, minimumWidth=40),
    ColumnDefn(title=u'Parameter', valueGetter='Parameter', align='left', width=80, minimumWidth=40),
    ColumnDefn(title=u'Gruppe', valueGetter='MG', align='left', width=80, minimumWidth=40),
    ColumnDefn(title=u'Melder', valueGetter='MG', align='left', width=80, minimumWidth=40),
    ColumnDefn(title=u'Relais', valueGetter='Relais', align='left', width=80, minimumWidth=40),
    ColumnDefn(title=u'Leitung', valueGetter='Leitung', align='left', width=80, minimumWidth=40),
    ColumnDefn(title=u'Kanal', valueGetter='Kanal', align='left', width=80, minimumWidth=40),
    ColumnDefn(title=u'Koppler', valueGetter='Koppler', align='left', width=80, minimumWidth=40),
    ColumnDefn(title=u'Netz', valueGetter='Netz', align='left', width=80, minimumWidth=40),
    ColumnDefn(title=u'Sektor', valueGetter='Sektor', align='left', width=80, minimumWidth=40),
    ColumnDefn(title=u'Zentrale', valueGetter='Zentrale', align='left', width=80, minimumWidth=40),
)
