# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from ...gui.columns import ATLColumn


DEVICE_EVENTS = {
    "Abstellen": (u"Abstellen", None),
    "Extern Alarm Einbruch": (u"Extern Alarm Einbruch", None),
    "Extern Alarm Sabotage": (u"Extern Alarm Sabotage", None),
    "Extern Alarm Überfall": (u"Extern Alarm Überfall", None),
    "Extern Scharf": (u"Extern Scharf", None),
    "Gehtest Aus": (u"Gehtest Aus", None),
    "Gehtest Ein": (u"Gehtest Ein", None),
    "Ident-Nr 1": (u"Ident-Nr 1", None),
    "IMT": (u"IMT", None),
    "Meldelinie Aus": (u"Meldelinie Aus", None),
    "Meldelinie Ein": (u"Meldelinie Ein", None),
    "Meldergruppe Aus": (u"Meldergruppe Aus", None),
    "Meldergruppe Auslösung": (u"Meldergruppe Auslösung", None),
    "Meldergruppe Ein": (u"Meldergruppe Ein", None),
    "Meldergruppe Nicht Bereit": (u"Meldergruppe Nicht Bereit", None),
    "Meldergruppe Offen": (u"Meldergruppe Offen", None),
    "Meldergruppe Ruhe": (u"Meldergruppe Ruhe", None),
    "Meldergruppe Rückstellung": (u"Meldergruppe Rückstellung", None),
    "Meldergruppe Sabotage Auslösung": (
        "Meldergruppe Sabotage Auslösung", None),
    "Meldergruppe Service Auslösung": (
        "Meldergruppe Service Auslösung", None),
    "Negativquittung Ein": (u"Negativquittung Ein", None),
    "Neustart": (u"Neustart", None),
    "Parameter Geändert": (u"Parameter Geändert", None),
    "Parametrierung Aus": (u"Parametrierung Aus", None),
    "Parametrierung Ein": (u"Parametrierung Ein", None),
    "Revision Beginn": (u"Revision Beginn", None),
    "Revision Ende": (u"Revision Ende", None),
    "Routinemeldung Ein": (u"Routinemeldung Ein", None),
    "Rückstellen (exklusive nicht rückstellbarer Meldungen )": (
        "Rückstellen (exklusive nicht rückstellbarer Meldungen )",
        None
    ),
    "Rückstellen (inklusive nicht rückstellbarer Meldungen )": (
        "Rückstellen (inklusive nicht rückstellbarer Meldungen )",
        None
    ),
    "Sabotage Auslösung": (u"Sabotage Auslösung", None),
    "Sabotage Offen": (u"Sabotage Offen", None),
    "Sabotage Ruhe": (u"Sabotage Ruhe", None),
    "Sabotage Rückstellung": (u"Sabotage Rückstellung", None),
    "Schaltfunktion Aus": (u"Schaltfunktion Aus", None),
    "Schaltfunktion Ein": (u"Schaltfunktion Ein", None),
    "Schaltversuch": (u"Schaltversuch", None),
    "Schaltzeit": (u"Schaltzeit", None),
    "Service Beginn": (u"Service Beginn", None),
    "Service Ende": (u"Service Ende", None),
    "Sicherungsbereich Nicht Bereit": (
        "Sicherungsbereich Nicht Bereit", None),
    "Störung Aus": (u"Störung Aus", None),
    "Störung Auslösung": (u"Störung Auslösung", None),
    "Störung Ein": (u"Störung Ein", None),
    "Störung Rückstellung": (u"Störung Rückstellung", None),
    "Tageswechsel": (u"Tageswechsel", None),
    "Transponder ungültig": (u"Transponder ungültig", None),
    "Uhr gestellt": (u"Uhr gestellt", None),
    "Unscharf": (u"Unscharf", None),
}

COLUMNS = (
    ATLColumn(id='datum', title=u'Datum', value_getter='datum', align='left', width=80, min_width=40, string_converter='%d.%m.%Y'),
    ATLColumn(id='zeit', title=u'Uhrzeit', value_getter='zeit', align='left', width=80, min_width=40, string_converter='%X'),
    ATLColumn(id='meldungsart', title=u'Ereignis', value_getter='meldungsart', align='left', width=80, min_width=40),
    ATLColumn(id='meldungskennung', title=u'Meldungskennung', value_getter='meldungskennung', align='left', width=80, min_width=40),
    ATLColumn(id='meldungsnummer', title=u'Meldungsnummer', value_getter='meldungsnummer', align='left', width=80, min_width=40),
    ATLColumn(id='sicherungsbereich', title=u'Sicherungsbereich', value_getter='sicherungsbereich', align='left', width=80, min_width=40),
    ATLColumn(id='imt-nr', title=u'IMT-Nr', value_getter='imt-nr', align='left', width=80, min_width=40),
    ATLColumn(id='besitzer', title=u'Besitzer', value_getter='besitzer', align='left', width=80, min_width=40),
)
