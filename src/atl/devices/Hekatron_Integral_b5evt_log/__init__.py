# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from ...gui.ObjectListView2 import ColumnDefn


DEVICE_EVENTS = {
    u'Abgelaufen Ende': (u'Abgelaufen Ende',),
    u'Abgelaufen': (u'Abgelaufen',),
    u'Abschalten': (u'Abschalten',),
    u'Abschaltung Ende': (u'Abschaltung Ende',),
    u'Abschaltung': (u'Abschaltung',),
    u'Adresse übernehmen': (u'Adresse übernehmen',),
    u'Aktiv Ende': (u'Aktiv Ende',),
    u'Aktiv': (u'Aktiv',),
    u'Akustik abschalten': (u'Akustik abschalten',),
    u'Akustik einschalten': (u'Akustik einschalten',),
    u'Akustik rücksetzen': (u'Akustik rücksetzen',),
    u'Alarm Ende': (u'Alarm Ende',),
    u'Alarm simulieren': (u'Alarm simulieren',),
    u'Alarm': (u'Alarm',),
    u'Ansteuerung Ende': (u'Ansteuerung Ende',),
    u'Ansteuerung': (u'Ansteuerung',),
    u'auf Revision schalten': (u'auf Revision schalten',),
    u'Brandfallsteuerung abschalten': (u'Brandfallsteuerung abschalten',),
    u'Brandfallsteuerung einschalten': (u'Brandfallsteuerung einschalten',),
    u'Einschalten': (u'Einschalten',),
    u'Erkundung Ende': (u'Erkundung Ende',),
    u'Erkundung': (u'Erkundung',),
    u'Frei ... Ende': (u'Frei ... Ende',),
    u'Frei ...': (u'Frei ...',),
    u'Harter Alarm Ende': (u'Harter Alarm Ende',),
    u'Harter Alarm': (u'Harter Alarm',),
    u'Prüfen': (u'Prüfen',),
    u'Revision Ende': (u'Revision Ende',),
    u'Revision': (u'Revision',),
    u'Revisionsalarm Ende': (u'Revisionsalarm Ende',),
    u'Revisionsalarm': (u'Revisionsalarm',),
    u'Revisionsstörung': (u'Revisionsstörung',),
    u'Revisionsstörung Ende': (u'Revisionsstörung Ende',),
    u'Rücksetzen': (u'Rücksetzen',),
    u'Rücksetzung Ende': (u'Rücksetzung Ende',),
    u'Rücksetzung': (u'Rücksetzung',),
    u'Selektiv/Anlage rücksetzen': (u'Selektiv/Anlage rücksetzen',),
    u'Setzen (Kritische Elemente)': (u'Setzen (Kritische Elemente)',),
    u'Setzen': (u'Setzen',),
    u'Störung Ende': (u'Störung Ende',),
    u'Störung simulieren': (u'Störung simulieren',),
    u'Störung': (u'Störung',),
    u'Verschmutzung Ende': (u'Verschmutzung Ende',),
    u'Verschmutzung rücksetzen': (u'Verschmutzung rücksetzen',),
    u'Verschmutzung': (u'Verschmutzung',),
    u'Voraktiv Ende': (u'Voraktiv Ende',),
    u'Voraktiv': (u'Voraktiv',),
    u'Warnung Ende': (u'Warnung Ende',),
    u'Warnung': (u'Warnung',),
}

COLUMNS = [
    ColumnDefn(title=u'LogNr', value_getter='LogNr', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Datum', value_getter='datum', align='left', width=80, minimum_width=40, string_converter="%d.%m.%Y"),
    ColumnDefn(title=u'Uhrzeit', value_getter='uhrzeit', align='left', width=80, minimum_width=40, string_converter="%X"),
    ColumnDefn(title=u'Ereignis', value_getter='event', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Gruppe', value_getter='event', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Melder', value_getter='event', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Element', value_getter='Element', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Elementinfo', value_getter='Elementinfo', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Nummer', value_getter='Nummer', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Statusinfo', value_getter='Statusinfo', align='left', width=80, minimum_width=40),
    ColumnDefn(title=u'Bemerkung / Befehlsquelle', value_getter='Bemerkung', align='left', width=80, minimum_width=40),
]
