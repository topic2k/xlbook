# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re
import wx
import collections


from . import atlevents
# import atl.gui as gui
# import atl.gui.dialogs as dialogs
# import atl.excel as excel
from .base_device import GenericDeviceBase
import adodbapi
import wx.lib.agw.ultimatelistctrl as ulc
from .logger import get_logger

from ObjectListView import ColumnDefn


logger = get_logger()

def wxTime2String(wxtime):
    return ("{0:02}:{1:02}:{2:02}.{3:03}".format(
        wxtime.GetHour(),
        wxtime.GetMinute(),
        wxtime.GetSecond(),
        wxtime.GetMillisecond()
    ))


def sortByTime(value1, value2):
    a = wxTime2String(value1)
    b = wxTime2String(value2)
    return (a > b) - (a < b)


SEPARATOR = (
    '---------------------------------------'
    '---------------------------------------'
)
NETWORK_TYPES = {
    0: 'Einzelzentrale',
    1: 'HZ/UZ-Netzwerk',
    2: 'ID²-Netzwerk'
}


class NF3000Base(GenericDeviceBase):
    pass


class NF3000UI():
    pass


class Device(GenericDeviceBase):
    def __str__(self):
        return 'NF 300-5000'

    def __repr__(self):
        return 'Notifier NF300 - NF5000'

    def __init__(self, parent, event_queue):
        super().__init__(parent, event_queue)
        self.has_fill_service = True
        self.has_reviewer_report = True
        self.has_seriell_support = True
        self.can_create_servicefile = True
        self.printoutMW = None

        self.monthnames = (
            'Jan',
            'Feb',
            'Mrz',
            'Apr',
            'Mai',
            'Jun',
            'Jul',
            'Aug',
            'Sep',
            'Okt',
            'Nov',
            'Dez'
        )

        # Daten die aus dem Ereignisspeicher ausgelesen werden können
        self.extrainfoItems = collections.OrderedDict({
            'Typ': 'Meldertyp',
            'EMText': 'Meldertext',
            'MGText': 'Meldergruppentext',
        })

        # Liste der Spalten
        self.columns = [
            ColumnDefn('LogNr', valueGetter='LogNr', width=80,
                       minimumWidth=40),
            ColumnDefn('Wochentag', valueGetter='Wochentag', width=40,
                       minimumWidth=40),
            ColumnDefn('Datum', valueGetter='Datum', width=50,
                       minimumWidth=40, stringConverter="%x"),
            ColumnDefn('Uhrzeit', valueGetter='Uhrzeit', width=50,
                       minimumWidth=40, stringConverter=wxTime2String,
                       # sortFunc=sortByTime
                       ),
            ColumnDefn('Ereignis', valueGetter='Event', width=140,
                       minimumWidth=40),
            ColumnDefn('MG', valueGetter='MG', width=40, minimumWidth=40,
                       align='center'),
            ColumnDefn('EM', valueGetter='EM', width=40, minimumWidth=40,
                       align='center'),
            ColumnDefn('Typ', valueGetter='Typ', width=50, minimumWidth=40,
                       align='center'),
            ColumnDefn('HWTyp', valueGetter='HWTyp', width=40,
                       minimumWidth=40, align='center'),
            ColumnDefn('Ring', valueGetter='Loop', width=40, minimumWidth=40,
                       align='center'),
            ColumnDefn('Adresse', valueGetter='Adr', width=40,
                       minimumWidth=40, align='center'),
            ColumnDefn('Gruppentext', valueGetter='MGText', width=140,
                       minimumWidth=40),
            ColumnDefn('Meldertext', valueGetter='EMText', width=140,
                       minimumWidth=40),
            ColumnDefn('Meßwert', valueGetter='MW', width=40, minimumWidth=40,
                       align='center'),
            ColumnDefn('HZ/UZ', valueGetter='Node', width=40,
                       minimumWidth=40),
            ColumnDefn('HZ/UZ-Nr', valueGetter='NodeNr', width=40,
                       minimumWidth=40, align='center'),
            ColumnDefn('HZ/UZ-Text', valueGetter='NodeText', width=80,
                       minimumWidth=40),
            ColumnDefn('zusätzliche Infos', valueGetter='Info', width=100,
                       minimumWidth=40,
                       #font=wx.SystemSettings_GetFont(wx.SYS_ANSI_FIXED_FONT)
            ),
        ]
        self.loglistEventFilterColumn = 4

        '''
        === Variante 1.1 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":" Ereignis
        =======================================================================


        === Variante 1.2 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":"
        Ereignis
        =======================================================================


        === Variante 1.3 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":"
        "ZENTRALE" ZentralenNr ZentralenText ":" Ereignis
        =======================================================================


        === Variante 1.4 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":"
        "HAUPTZENTRALE" ZentralenText ":" Ereignis
        =======================================================================


        === Variante 1.5 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":"
        "UNTERZENTRALE" ZentralenNr ZentralenText ":" Ereignis
        =======================================================================


        === Variante 1.6 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":"
        "FERNBEDIENFELD" BedienfeldNr BedienfeldText ":" Ereignis
        =======================================================================


        === Variante 1.7 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":" Ereignis
        "ZENTRALE" ZentralenNr ZentralenText ":R"RingNr HWTyp Adr Typ
        =======================================================================


        === Variante 2.1 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":" Ereignis
        "R"RingNr HWTyp Adr" - Gruppe "MG"/"EM" - "Typ
        "Grup:" Meldertext
        "Ort:" Gruppentext "Messw.:" Messwert"%"
        =======================================================================


        === Variante 2.2 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":" Ereignis
        "R"RingNr HWTyp Adr" - Gruppe "MG"/"EM" - "Typ
        "Messw.:" Messwert"%"
        =======================================================================


        === Variante 2.3 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":" Ereignis
        "R"RingNr HWTyp Adr" - Gruppe "MG"/"EM" - "Typ
        "Ort:" Gruppentext "Messw.:" Messwert"%"
        =======================================================================


        === Variante 2.4 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":" Ereignis
        "ZENTRALE" ZentralenNr ZentralenText ":R"RingNr HWTyp Adr" - Gruppe"MG"/"EM Typ
        "Grup.:" Gruppentext
        "Ort:" Meldertext
        =======================================================================


        === Variante 2.5 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":" Ereignis
        "HAUPTZENTRALE" ZentralenText ":R"RingNr HWTyp Adr" - Gruppe"MG"/"EM "-" Typ
        "Grup.:" Gruppentext
        "Ort:" Meldertext
        =======================================================================


        === Variante 2.6 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":" Ereignis
        "UNTERZENTRALE" ZentralenNr ZentralenText ":R"RingNr HWTyp Adr" - Gruppe"MG"/"EM "-" Typ
        "Grup.:" Gruppentext
        "Ort:" Meldertext
        =======================================================================


        === Variante 3.1 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":" Ereignis
        "------------------------------------------------------------------------------"

        "------------------------------------------------------------------------------"
        =======================================================================


        === Variante 3.2 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":" Ereignis
        Ereignis (Fortsetzung)
        "------------------------------------------------------------------------------"

        "------------------------------------------------------------------------------"
        =======================================================================


        === Variante 3.3 ======================================================
        LogNr":" Wochentag Datum Uhrzeit":"
        Ereignis
        "------------------------------------------------------------------------------"

        "------------------------------------------------------------------------------"
        =======================================================================


        '''
        self.serviceFilter = [
            'FEUER abgeschalteter Melder',
            'FEUER',
            'Test-Feuer',
            'THERMO-ALARM',
            'Voralarm abgeschalteter Melder',
            'VORALARM',
        ]

        self.events = {
            # ---  'mögliche weitere Meldungen Variante 2 (nicht getestet)?:'
            #     Alarm von Backup-Modul
            #     Alarmverzögerung verändert
            #     Empfindlichkeit/Typ verändert
            #     Erstes fehlendes Element
            #     Gestörte Messwerte
            #     Inkomp. für synchronisierten Puls
            #     Inkompatibler oder fehlerhafter Melder
            #     Melder ersetzt
            #     Modul Netzteil-Störung
            #     Name Ringelement geändert
            #     Neue Gruppenzuweisung
            #     Neues Ringelement ENTFERNT
            #     Neues Ringelement HINZUGEFÜGT
            #     Störung Leitung
            #     Störung Löschanlage
            #     SYSTEM-STÖRUNG
            #     Technischer Alarm
            #     TEST de-aktiviert
            # ---  'mögliche weitere Meldungen Variante 2 (nicht getestet)?:'

            #
            # ---  'mögliche weitere Meldungen Variante 1 (nicht getestet)?:'
            # '* ALARM *  Virtueller Eingang' : ('* ALARM *  Virtueller Eingang', False),
            # 'Abschalten Virtueller Ausgang' : ('Abschalten Virtueller Ausgang', False),
            # 'Abschalten Virtueller Eingang' : ('Abschalten Virtueller Eingang', False),
            # 'Abschaltung: Brandfall-Steuerungen' : ('Abschaltung: Brandfall-Steuerungen', False),
            # 'ALLGEMEINE STÖRUNGEN' : ('ALLGEMEINE STÖRUNGEN', False),
            # 'ANDERE EREIGNISSE' : ('ANDERE EREIGNISSE', False),
            # 'AUX Virt. Eingang setzten' : ('AUX Virt. Eingang setzten', False),
            # 'BEDINGT AKUSTIK AUS' : ('BEDINGT AKUSTIK AUS', False),
            # 'BEDINGT QUITTUNG/SUMMER AUS' : ('BEDINGT QUITTUNG/SUMMER AUS', False),
            # 'BEDINGTES RÜCKSETZEN' : ('BEDINGTES RÜCKSETZEN', False),
            # 'Einschalten Virtueller Ausgang' : ('Einschalten Virtueller Ausgang', False),
            # 'Einschalten Virtueller Eingang' : ('Einschalten Virtueller Eingang', False),
            # 'Einschaltung: Brandfall-Steuerungen' : ('Einschaltung: Brandfall-Steuerungen', False),
            # 'EVAKUIERUNG' : ('EVAKUIERUNG', False),
            # 'Fehler Sektorzuweisung, Zentrale' : ('Fehler Sektorzuweisung, Zentrale', False),
            # 'Fehlerhafter CPU-Befehl' : ('Fehlerhafter CPU-Befehl', False),
            # 'GENERELL AKUSTIK AUS' : ('GENERELL AKUSTIK AUS', False),
            # 'GENERELLE QUITTUNG/SUMMER AUS' : ('GENERELLE QUITTUNG/SUMMER AUS', False),
            # 'GENERELLES RÜCKSETZEN' : ('GENERELLES RÜCKSETZEN', False),
            # 'ID²net Ein- und Ausgang vertauscht' : ('ID²net Ein- und Ausgang vertauscht', False),
            # 'ID²net Falsche Polarität' : ('ID²net Falsche Polarität', False),
            # 'ID²net Fehler Primäre CP' : ('ID²net Fehler Primäre CP', False),
            # 'ID²net Fehler Sekundäre CP' : ('ID²net Fehler Sekundäre CP', False),
            # 'ID²net Störung Unterbrechung/Kurzschluss' : ('ID²net Störung Unterbrechung/Kurzschluss', False),
            # 'ID²net: Fehler beim Start des Netzwerks' : ('ID²net: Fehler beim Start des Netzwerks', False),
            # 'ID²net: FEHLER FLASH Checksumme' : ('ID²net: FEHLER FLASH Checksumme', False),
            # 'ID²net: Fehler Verbindung Kanal 2' : ('ID²net: Fehler Verbindung Kanal 2', False),
            # 'ID²net: Netzwerkplatine nicht vorhanden' : ('ID²net: Netzwerkplatine nicht vorhanden', False),
            # 'Inkomp.Zentralen/Netzwerkgr.-Kombination' : ('Inkomp.Zentralen/Netzwerkgr.-Kombination', False),
            # 'Inkompatibele LIB-Platine eingebaut' : ('Inkompatibele LIB-Platine eingebaut', False),
            # 'Konfiguration erfordert RS232-Karte' : ('Konfiguration erfordert RS232-Karte', False),
            # 'Konfiguration erfordert RS485-Karte' : ('Konfiguration erfordert RS485-Karte', False),
            # 'KONFIGURATION ZERSTÖRT **' : ('KONFIGURATION ZERSTÖRT **', False),
            # 'LIB Hardware-Störung' : ('LIB Hardware-Störung', False),
            # 'LIB-Platine nicht vorhanden' : ('LIB-Platine nicht vorhanden', False),
            # 'NAME GEÄNDERT' : ('NAME GEÄNDERT', False),
            # 'NETZWERKFUNKTION AUFGEHOBEN' : ('NETZWERKFUNKTION AUFGEHOBEN', False),
            # 'NEUSTART-AKUSTIK' : ('NEUSTART-AKUSTIK', False),
            # 'NOTREDUNDANZ-SAMMELALARM AKTIVIERT' : ('NOTREDUNDANZ-SAMMELALARM AKTIVIERT', False),
            # 'PROGRAMMIERUNG NETZWERK: GEÄNDERT' : ('PROGRAMMIERUNG NETZWERK: GEÄNDERT', False),
            # 'RS232 KOMMUNIKATION UNTERBROCHEN' : ('RS232 KOMMUNIKATION UNTERBROCHEN', False),
            # 'RS232 KOMMUNIKATION WIEDERAUFGENOMMEN' : ('RS232 KOMMUNIKATION WIEDERAUFGENOMMEN', False),
            # 'Schnittstelle Löschen AB' : ('Schnittstelle Löschen AB', False),
            # 'Schnittstelle Löschen AN' : ('Schnittstelle Löschen AN', False),
            # 'Schreibfehler FLASH-Speicher E-LIB' : ('Schreibfehler FLASH-Speicher E-LIB', False),
            # 'Signalgeber auf "SOFORT" gesetzt' : ('Signalgeber auf "SOFORT" gesetzt', False),
            # 'Signalgeber auf "VERZÖGERT" gesetzt' : ('Signalgeber auf "VERZÖGERT" gesetzt', False),
            # 'START/ENDE TEST' : ('START/ENDE TEST', False),
            # 'STEUERMATRIX: EINTRAG AUFGEHOBEN' : ('STEUERMATRIX: EINTRAG AUFGEHOBEN', False),
            # 'Störung CPU-ROM' : ('Störung CPU-ROM', False),
            # 'Störung Datenbertragung zur E-LIB' : ('Störung Datenübertragung zur E-LIB', False),
            # 'Störung Spannung ID²net Node' : ('Störung Spannung ID²net Node', False),
            # 'Störung Übertragungsweg zum Netzteil' : ('Störung Übertragungsweg zum Netzteil', False),
            # 'STÖRUNG, Virtueller Eingang' : ('STÖRUNG, Virtueller Eingang', False),
            # 'Störung: AKUSTIK-RELAIS' : ('Störung: AKUSTIK-RELAIS', False),
            # 'Störung: ALARM-RELAIS' : ('Störung: ALARM-RELAIS', False),
            # 'Störung: CPU.Watchdog war aktiv (COP)' : ('Störung: CPU.Watchdog war aktiv (COP)', False),
            # 'Störung: CPU.Watchdog war aktiv' : ('Störung: CPU.Watchdog war aktiv', False),
            # 'Störung: Notstromversorgung' : ('Störung: Notstromversorgung', False),
            # 'STÖRUNG: RINGENDE (B)' : ('STÖRUNG: RINGENDE (B)', False),
            # 'Störung: RS232-Fremd' : ('Störung: RS232-Fremd', False),
            # 'Störung: STÖRUNGS-RELAIS' : ('Störung: STÖRUNGS-RELAIS', False),
            # 'Störung: Watchdog-Timer' : ('Störung: Watchdog-Timer', False),
            # 'Störung: Übertragungspegel' : ('Störung: Übertragungspegel', False),
            # 'STÖRUNGEN KATEGORIE 2' : ('STÖRUNGEN KATEGORIE 2', False),
            # 'Taste blockiert' : ('Taste blockiert', False),
            # 'TEST Aktivierung Virtueller Ausgang' : ('TEST Aktivierung Virtueller Ausgang', False),
            # 'TEST de-aktiviert: AE-Akustik' : ('TEST de-aktiviert: AE-Akustik', False),
            # 'TEST de-aktiviert: Relais' : ('TEST de-aktiviert: Relais', False),
            # 'TEST de-aktiviert: ÜE' : ('TEST de-aktiviert: ÜE', False),
            # 'TEST Deaktivierung Virtueller Ausg.' : ('TEST Deaktivierung Virtueller Ausg.', False),
            # 'TEST DURCH ANDERE ZENTR.,GRUPPE' : ('TEST DURCH ANDERE ZENTR.,GRUPPE', False),
            # 'Test gesamte Alarmgeber, Ring' : ('Test gesamte Alarmgeber, Ring', False),
            # 'Uhr eingestellt nach dem Jahr 2099' : ('Uhr eingestellt nach dem Jahr 2099', False),
            # 'VAP Anst. gestört, Virt. Ausg.' : ('VAP Anst. gestört, Virt. Ausg.', False),
            # 'VAP Störung, Virtueller Ausg.' : ('VAP Störung, Virtueller Ausg.', False),
            # 'VORALARM, Virt. Eingang' : ('VORALARM, Virt. Eingang', False),
            # 'Watchdog fehlerhaft' : ('Watchdog fehlerhaft', False),
            # 'Wieder unter Alarm Virtueller Eing.' : ('Wieder unter Alarm Virtueller Eing.', False),
            # 'Wieder über Störung, Virtueller Eing.' : ('Wieder über Störung, Virtueller Eing.', False),
            # 'ZENTRALE NOCH NICHT KONFIGURIERT **' : ('ZENTRALE NOCH NICHT KONFIGURIERT **', False),
            # 'ÜE-Rückmeldung gestört' : ('ÜE-Rückmeldung gestört', False),
            # ---  'mögliche weitere Meldungen Variante 1 (nicht getestet)?'

            # ------------  Bekannte Meldungen  ------------
            # --- Auskommentierte sind überflüssig
            # 'Drahtbruch: Akustik 1' : ('Drahtbruch: Akustik 1', False),
            # 'Drahtbruch: Akustik 2' : ('Drahtbruch: Akustik 2', False),
            # 'Drahtbruch: Akustik 3' : ('Drahtbruch: Akustik 3', False),
            # 'Drahtbruch: Akustik 4' : ('Drahtbruch: Akustik 4', False),
            # u"Alle Melder 'VIEW' ersetzt auf Ring 1" : (u"Alle Melder 'VIEW' ersetzt auf Ring 1", False),
            # u"Alle Melder 'VIEW' ersetzt auf Ring 2" : (u"Alle Melder 'VIEW' ersetzt auf Ring 2", False),
            # u"Alle Melder 'VIEW' ersetzt auf Ring 3" : (u"Alle Melder 'VIEW' ersetzt auf Ring 3", False),
            # u"Alle Melder 'VIEW' ersetzt auf Ring 4" : (u"Alle Melder 'VIEW' ersetzt auf Ring 4", False),
            # u"Alle Melder 'VIEW' ersetzt auf Ring 5" : (u"Alle Melder 'VIEW' ersetzt auf Ring 5", False),
            # u"Alle Melder 'VIEW' ersetzt auf Ring 6" : (u"Alle Melder 'VIEW' ersetzt auf Ring 6", False),
            # u"Alle Melder 'VIEW' ersetzt auf Ring 7" : (u"Alle Melder 'VIEW' ersetzt auf Ring 7", False),
            # u"Alle Melder 'VIEW' ersetzt auf Ring 8" : (u"Alle Melder 'VIEW' ersetzt auf Ring 8", False),
            # 'Access Level 2' : ('Bedienebene geändert (Stufe 2)', False),
            # 'Access Level 3' : ('Bedienebene geändert (Stufe 3)', False),
            # 'TEILAUSFALL RING 1' : ('Teilausfall Ring 1', False),
            # 'TEILAUSFALL RING 2' : ('Teilausfall Ring 2', False),
            # 'TEILAUSFALL RING 3' : ('Teilausfall Ring 3', False),
            # 'TEILAUSFALL RING 4' : ('Teilausfall Ring 4', False),
            # 'TEILAUSFALL RING 5' : ('Teilausfall Ring 5', False),
            # 'TEILAUSFALL RING 6' : ('Teilausfall Ring 6', False),
            # 'TEILAUSFALL RING 7' : ('Teilausfall Ring 7', False),
            # 'TEILAUSFALL RING 8' : ('Teilausfall Ring 8', False),
            # 'TEST aktiviert: AE-Akustik 1' : ('Test Akustik 1', False),
            # 'TEST aktiviert: AE-Akustik 2' : ('Test Akustik 2', False),
            # 'TEST aktiviert: AE-Akustik 3' : ('Test Akustik 3', False),
            # 'TEST aktiviert: AE-Akustik 4' : ('Test Akustik 4', False),
            # 'UNTERBRECHUNG: RING 1' : ('Unterbrechung Ring 1', False),
            # 'UNTERBRECHUNG: RING 2' : ('Unterbrechung Ring 2', False),
            # 'UNTERBRECHUNG: RING 3' : ('Unterbrechung Ring 3', False),
            # 'UNTERBRECHUNG: RING 4' : ('Unterbrechung Ring 4', False),
            # 'UNTERBRECHUNG: RING 5' : ('Unterbrechung Ring 5', False),
            # 'UNTERBRECHUNG: RING 6' : ('Unterbrechung Ring 6', False),
            # 'UNTERBRECHUNG: RING 7' : ('Unterbrechung Ring 7', False),
            # 'UNTERBRECHUNG: RING 8' : ('Unterbrechung Ring 8', False),
            '* FEUERALARM *': ('FEUER', True, self.Zeile2),
            '* THERMO-ALARM *': ('THERMO-ALARM', True, self.Zeile2),
            'ABGESCH.MELDER: FEUERALARM': (
                'FEUER abgeschalteter Melder', True, self.Zeile2),
            'absch.Element/Test: MELDER/MODUL FEHLT': (
                'abgeschaltetes Element fehlt', True, self.Zeile2),
            'absch.Element/Test: STÖRUNG': (
                'Störung abgeschaltetes Element', True, self.Zeile2),
            'absch.Element/Test: VORALARM': (
                'Voralarm abgeschalteter Melder', True, self.Zeile2),
            'absch.Element/Test: WARTUNG': (
                'Wartung abgeschalteter Melder', True, self.Zeile2),
            'absch.Element/Test:Übertragungsfehler': (
                'Übertragungsfehler Melder', True, self.Zeile2),
            'ABSCHALTUNG GRUPPE': ('Gruppe abgeschaltet', False),
            'Abschaltung: AE-Akustik': ('Abschaltung: AE-Akustik', False),
            'Abschaltung: Brandfall-Steuerungen': (
                'Abschaltung: Brandfall-Steuerungen', False),
            'Abschaltung: Relais': ('Abschaltung: Relais', False),
            'Abschaltung: ÜE': ('Abschaltung ÜE', False),
            'Access Level': ('Bedienebene geändert', False),
            'AE-Akustik: CPU Störung': ('AE-Akustik: CPU Störung', False),
            'AKUSTIK AUS': ('Akustik aus', False),
            'Akustische Signale AB (FBF)': ('Akustik ab (FBF)', False),
            'Akustische Signale AB': ('Akustik ab', False),
            'Akustische Signale AB, GRUPPE': ('Akustik ab Gruppe', False),
            'Akustische Signale AN (FBF)': ('Akustik an (FBF)', False),
            'Akustische Signale AN': ('Akustik an', False),
            'Akustische Signale AN, GRUPPE': ('Akustik an Gruppe', False),
            'Alle Melder \'VIEW\' ersetzt auf Ring': (
                u"Alle Melder 'VIEW' ersetzt auf Ring", False),
            'Alle Module Typ CTRL abgeschaltet': (
                'Alle Module Typ CTRL abgeschaltet', False),
            'Alle Module Typ CTRL abgeschaltet, GRUPPE': (
                'Alle Module Typ CTRL aus Gruppe abgeschaltet', False),
            'Alle Module Typ CTRL eingeschaltet': (
                'Alle Module Typ CTRL eingeschaltet', False),
            'Alle Module Typ CTRL eingeschaltet, GRUPPE': (
                'Alle Module Typ CTRL aus Gruppe eingeschaltet', False),
            'AUSDRUCK NETZWERK-KONFIGURATION': (
                'Ausdruck: Netzwerk-Konfig', True, self.Ausdruck, False),
            'AUSDRUCK: ALLE ABGESCHALTETE MELDER': (
                'Ausdruck: Melderdaten (abgeschaltete MG)', True,
                self.Ausdruck,
                True),
            'AUSDRUCK: ALLE MELDER  Messwert über': (
                'Ausdruck: Meßwerte über x%', True, self.Ausdruck, True),
            'AUSDRUCK: ALLE MELDER erfordert Wartung': (
                'Ausdruck: Wartung erforderlich', True, self.Ausdruck, True),
            'AUSDRUCK: ALLE MELDER': (
                'Ausdruck: Melderdaten', True, self.Ausdruck, True),
            'AUSDRUCK: ALLE MODULE': (
                'Ausdruck: Moduldaten', True, self.Ausdruck, True),
            'AUSDRUCK: STEUERVERKNÜPFUNGEN': (
                'Ausdruck: Steuerverknüpfungen', True, self.Ausdruck, False),
            'AUSFALL RING': ('Ausfall Ring', False),
            'BMZ-Deckel entfernt': ('BMZ-Deckel entfernt', False),
            'BMZ-Deckel wieder vorhanden': (
                'BMZ-Deckel wieder vorhanden', False),
            'Doppelte Netzwerkgruppe': ('Doppelte Netzwerkgruppe', False),
            'Drahtbruch: Akustik': ('Drahtbruch Akustik', False),
            'Drahtbruch: ÜE-Ausgang 1': ('Drahtbruch: ÜE-Ausgang 1', False),
            'Drahtbruch: ÜE-Ausgang 2': ('Drahtbruch: ÜE-Ausgang 2', False),
            'Drahtbruch: ÜE-Ausgang 3': ('Drahtbruch: ÜE-Ausgang 3', False),
            'Drahtbruch: ÜE-Ausgang 4': ('Drahtbruch: ÜE-Ausgang 4', False),
            'EINSCHALTUNG GRUPPE': ('Gruppe eingeschaltet', False),
            'Einschaltung: AE-Akustik': ('Einschaltung: AE-Akustik', False),
            'Einschaltung: Brandfall-Steuerungen': (
                'Einschaltung: Brandfall-Steuerungen', False),
            'Einschaltung: Relais': ('Einschaltung: Relais', False),
            'Einschaltung: ÜE': ('Einschaltung ÜE', False),
            'Element wieder unter ALARMWERT': (
                'Element wieder unter ALARMWERT', True, self.Zeile2),
            'Element wieder über Störungswert': (
                'Element wieder über Störungswert', True, self.Zeile2),
            'Erdschluß': ('Erdschluß', False),
            'Erkundung': ('Erkundung', False),
            'Erstes fehlendes Element': (
                'Erstes fehlendes Element', True, self.Zeile2),
            'Erweiterungsdeckel entfernt': (
                'Erweiterungsdeckel entfernt', False),
            'Erweiterungsdeckel wieder vorhanden': (
                'Erweiterungsdeckel wieder vorhanden', False),
            'FALSCHER MELDERTYP': ('Falscher Meldertyp', True, self.Zeile2),
            'FEHLER: ADRESSE DOPPELT VERGEBEN': (
                'Doppelte Adresse', True, self.Zeile2),
            'GRUPPENTEST BEENDEN': ('Gruppentest beendet', False),
            'Gruppenzuweisung fehlerhaft': (
                'Gruppenzuweisung fehlerhaft', False),
            'HARDWARESTÖRUNG MELDER': (
                'Hardware Störung', True, self.Zeile2),
            'HAUPTZENTRALE  AN': ('HAUPTZENTRALE  AN', False),
            'ID²net: Fehler Verbindung Kanal': (
                'ID²net: Fehler Verbindung', False),
            'ID²net: Laufzeitfehler': ('ID²net: Laufzeitfehler', False),
            'ID²net: Timeout Netzwerk-Überlastung': (
                'ID²net: Timeout Netzwerk-Überlastung', False),
            'ID²net:doppelt.Netzwerkknoten': (
                'ID²net:doppelt.Netzwerkknoten', False),
            'Inkompatibler oder fehlerhafter Melder': (
                'Inkompatibler oder fehlerhafter Melder', True, self.Zeile2),
            'KEINE ANTWORT/ELEMENT FEHLT': (
                'Element fehlt', True, self.Zeile2),
            'KEINE FUNKTION': ('Keine Funktion', False),
            'Konfig. erfordert Erweiterungkarte': (
                'Konfig. erfordert Erweiterungkarte', False),
            'KURZSCHLUSS Modul': ('Kurzschluss Modul', True, self.Zeile2),
            'KURZSCHLUß Modul': ('Kurzschluß Modul', True, self.Zeile2),
            'Kurzschluß: Akustik 1': ('Kurzschluß: Akustik 1', False),
            'Kurzschluß: Akustik 2': ('Kurzschluß: Akustik 2', False),
            'Kurzschluß: Akustik 3': ('Kurzschluß: Akustik 3', False),
            'Kurzschluß: Akustik 4': ('Kurzschluß: Akustik 4', False),
            'Kurzschluß: ÜE-Ausgang 1': ('Kurzschluß: ÜE-Ausgang 1', False),
            'Kurzschluß: ÜE-Ausgang 2': ('Kurzschluß: ÜE-Ausgang 2', False),
            'Kurzschluß: ÜE-Ausgang 3': ('Kurzschluß: ÜE-Ausgang 3', False),
            'Kurzschluß: ÜE-Ausgang 4': ('Kurzschluß: ÜE-Ausgang 4', False),
            'Löschanlage ausgelöst': (
                'Löschanlage ausgelöst', True, self.Zeile2b),
            'Melder ABGESCHALTET': (
                'Melder abgeschaltet', True, self.Zeile2),
            'Melder wieder EINGESCHALTET': (
                'Melder eingeschaltet', True, self.Zeile2),
            'Melderanzahl der Gruppe fehlerhaft': (
                'Melderanzahl einer Gruppe fehlerhaft', False),
            'Meldernummerzuweisung fehlerhaft': (
                'Meldernummerzuweisung fehlerhaft', False),
            'Meldertest über Zentrale: FEHLER': (
                'Meldertest Fehler', True, self.Zeile2),
            'MODUL NICHT ABGESCHLOSSEN/STÖRUNG': (
                'Störung Element', True, self.Zeile2),
            'Neues Ringelement HINZUGEFÜGT': (
                'Neues Ringelement hinzugefügt', False),
            'NEUSTART-AKUSTIK': ('Neustart Akustik', False),
            'Niedrige Spannung Akk': ('niedrige Akkuspannung', False),
            'Niedrige Spannung externes Netzteil': (
                'Niedrige Spannung externes Netzteil', False),
            'PASSWORT-MISSBRAUCH': ('Passwort-Missbrauch', False),
            'PROZESSOR-NEUSTART': ('Prozessor-Neustart', False),
            'QUITTUNG/SUMMER AUS': ('Summer aus', False),
            'Ring 1 Adresse #0 vorhanden': (
                'Ring 1 Adresse #0 vorhanden', False),
            'Ring 1 Kurzschluß': ('Ring 1 Kurzschluß', False),
            'Ring 1 Ringelem. & LIB-Soft inkompatibel': (
                'Ring 1 Ringelem. & LIB-Soft inkompatibel', False),
            'Ring 1 Störung: Übertragungspegel': (
                'Ring 1 Störung: Übertragungspegel', False),
            'Ring 2 Adresse #0 vorhanden': (
                'Ring 2 Adresse #0 vorhanden', False),
            'Ring 2 Kurzschluß': ('Ring 2 Kurzschluß', False),
            'Ring 2 Ringelem. & LIB-Soft inkompatibel': (
                'Ring 2 Ringelem. & LIB-Soft inkompatibel', False),
            'Ring 2 Störung: Übertragungspegel': (
                'Ring 2 Störung: Übertragungspegel', False),
            'Ring 3 Adresse #0 vorhanden': (
                'Ring 3 Adresse #0 vorhanden', False),
            'Ring 3 Kurzschluß': ('Ring 3 Kurzschluß', False),
            'Ring 3 Ringelem. & LIB-Soft inkompatibel': (
                'Ring 3 Ringelem. & LIB-Soft inkompatibel', False),
            'Ring 3 Störung: Übertragungspegel': (
                'Ring 3 Störung: Übertragungspegel', False),
            'Ring 4 Adresse #0 vorhanden': (
                'Ring 4 Adresse #0 vorhanden', False),
            'Ring 4 Kurzschluß': ('Ring 4 Kurzschluß', False),
            'Ring 4 Ringelem. & LIB-Soft inkompatibel': (
                'Ring 4 Ringelem. & LIB-Soft inkompatibel', False),
            'Ring 4 Störung: Übertragungspegel': (
                'Ring 4 Störung: Übertragungspegel', False),
            'Ring 5 Adresse #0 vorhanden': (
                'Ring 5 Adresse #0 vorhanden', False),
            'Ring 5 Kurzschluß': ('Ring 5 Kurzschluß', False),
            'Ring 5 Ringelem. & LIB-Soft inkompatibel': (
                'Ring 5 Ringelem. & LIB-Soft inkompatibel', False),
            'Ring 5 Störung: Übertragungspegel': (
                'Ring 5 Störung: Übertragungspegel', False),
            'Ring 6 Adresse #0 vorhanden': (
                'Ring 6 Adresse #0 vorhanden', False),
            'Ring 6 Kurzschluß': ('Ring 6 Kurzschluß', False),
            'Ring 6 Ringelem. & LIB-Soft inkompatibel': (
                'Ring 6 Ringelem. & LIB-Soft inkompatibel', False),
            'Ring 6 Störung: Übertragungspegel': (
                'Ring 6 Störung: Übertragungspegel', False),
            'Ring 7 Adresse #0 vorhanden': (
                'Ring 7 Adresse #0 vorhanden', False),
            'Ring 7 Kurzschluß': ('Ring 7 Kurzschluß', False),
            'Ring 7 Ringelem. & LIB-Soft inkompatibel': (
                'Ring 7 Ringelem. & LIB-Soft inkompatibel', False),
            'Ring 7 Störung: Übertragungspegel': (
                'Ring 7 Störung: Übertragungspegel', False),
            'Ring 8 Adresse #0 vorhanden': (
                'Ring 8 Adresse #0 vorhanden', False),
            'Ring 8 Kurzschluß': ('Ring 8 Kurzschluß', False),
            'Ring 8 Ringelem. & LIB-Soft inkompatibel': (
                'Ring 8 Ringelem. & LIB-Soft inkompatibel', False),
            'Ring 8 Störung: Übertragungspegel': (
                'Ring 8 Störung: Übertragungspegel', False),
            'Ringelem. & LIB-Soft inkompatibel': (
                'Ringelem. & LIB-Soft inkompatibel', False),
            'Sammelfeuerrelais abgeschaltet': (
                'Sammelfeuerrelais abgeschaltet', False),
            'Sammelfeuerrelais eingeschaltet': (
                'Sammelfeuerrelais eingeschaltet', False),
            'Sammelstörungsrelais abgeschaltet': (
                'Sammelstörungsrelais abgeschaltet', False),
            'Sammelstörungsrelais eingeschaltet': (
                'Sammelstörungsrelais eingeschaltet', False),
            'Schnittst.-Platine entfernt im Betrieb': (
                'Schnittst.-Platine entfernt im Betrieb', False),
            'Schnittstelle Löschen AB': ('Schnittstelle Löschen AB', False),
            'Schnittstelle Löschen AN': ('Schnittstelle Löschen AN', False),
            'STEUERMATRIX: EINTRAG HINZUGEFÜGT': (
                'Steuermatrix: Eintrag hinzugefügt', False),
            'STEUERVERKNÜPFUNG: GRUPPE AUFGEHOBEN': (
                'Steuerverknüpfung: Gruppe aufgehoben', False),
            'STEUERVERKNÜPFUNG: GRUPPE HINZUGEFÜGT': (
                'Steuerverknüpfung: Gruppe hinzugefügt', False),
            'Störung Akk': ('Akkustoerung', False),
            'Störung Ausgang Aux. 1': ('Störung Ausgang Aux. 1', False),
            'Störung Ausgang Aux. 2': ('Störung Ausgang Aux. 2', False),
            'Störung Leitung Löschanlage': (
                'Störung Leitung Löschanlage', False),
            'Störung Löschanlage': ('Störung Löschanlage', False),
            'Störung Netzteil: AUX-Spannung zu hoch': (
                'Störung Netzteil: AUX-Spannung zu hoch', False),
            'Störung Ringleitungstreibermodul': (
                'Störung Ringleitungstreibermodul', True, self.Zeile2),
            'Störung Steuer-Element': (
                'Störung Steuer-Element', True, self.Zeile2),
            'Störung Übertragungsweg zum Netzteil': (
                'Störung Übertragungsweg zum Netzteil', False),
            'STÖRUNG, GRUPPE': ('Störung Gruppe', False),
            'Störung: Akustik 1': ('Störung Akustik 1', False),
            'Störung: Akustik 2': ('Störung Akustik 2', False),
            'Störung: Akustik 3': ('Störung Akustik 3', False),
            'Störung: Akustik 4': ('Störung Akustik 4', False),
            'Störung: Drucker': ('Störung Drucker', False),
            'Störung: Hardware Baseboard/Expansion': (
                'Störung Hardware Baseboard/Expansion', False),
            'Störung: Hardware CPU/Display': (
                'Störung Hardware CPU/Display', False),
            'Störung: Netzversorgung/PS': (
                'Störung Netzversorgung/PS', False),
            'Störung: Notstromversorgung': (
                'Störung Notstromversorgung', False),
            'Störung: ÜE-Ausgang 1': ('Störung: ÜE-Ausgang 1', False),
            'Störung: ÜE-Ausgang 2': ('Störung: ÜE-Ausgang 2', False),
            'Störung: ÜE-Ausgang 3': ('Störung: ÜE-Ausgang 3', False),
            'Störung: ÜE-Ausgang 4': ('Störung: ÜE-Ausgang 4', False),
            'Störungssteuerung Element': (
                'Störungssteuerung Element', True, self.Zeile2),
            'System im Nacht-Betrieb': ('System im Nacht-Betrieb', False),
            'System im Tag-Betrieb': ('System im Tag-Betrieb', False),
            'SYSTEM-STÖRUNG 1 - Ring 1 LIB-CPU Störung': (
                'System-Störung 1: Ring 1 LIB-CPU Störung', False),
            'SYSTEM-STÖRUNG 1 - Ring 2 LIB-CPU Störung': (
                'System-Störung 1: Ring 2 LIB-CPU Störung', False),
            'SYSTEM-STÖRUNG 1 - Ring 3 LIB-CPU Störung': (
                'System-Störung 1: Ring 3 LIB-CPU Störung', False),
            'SYSTEM-STÖRUNG 1 - Ring 4 LIB-CPU Störung': (
                'System-Störung 1: Ring 4 LIB-CPU Störung', False),
            'SYSTEM-STÖRUNG 1 - Ring 5 LIB-CPU Störung': (
                'System-Störung 1: Ring 5 LIB-CPU Störung', False),
            'SYSTEM-STÖRUNG 1 - Ring 6 LIB-CPU Störung': (
                'System-Störung 1: Ring 6 LIB-CPU Störung', False),
            'SYSTEM-STÖRUNG 1 - Ring 7 LIB-CPU Störung': (
                'System-Störung 1: Ring 7 LIB-CPU Störung', False),
            'SYSTEM-STÖRUNG 1 - Ring 8 LIB-CPU Störung': (
                'System-Störung 1: Ring 8 LIB-CPU Störung', False),
            'SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler': (
                'System-Störung 105: ID²net Laufzeitfehler', False),
            'SYSTEM-STÖRUNG 40 - Störung: CPU.Watchdog war aktiv': (
                'System-Störung 40: Störung: CPU.Watchdog war aktiv', False),
            'SYSTEM-STÖRUNG 46 - Fehler: Software': (
                'System-Störung 46: Fehler Software', False),
            'SYSTEM-STÖRUNG 66 - Störung Überwachung Prozessortakt': (
                'System-Störung 66: Überwachung Prozessortakt', False),
            'SYSTEM-STÖRUNG 79 - Ring 3/4 Störung E-LIB oder nicht vorhanden': (
                'System--STÖRUNG 79 - Ring 3/4 Störung E-LIB oder nicht vorhanden',
                False),
            'SYSTEM-UHR EINGESTELLT': ('Uhr gestellt', False),
            'TA-AN': ('TA an', True, self.Zeile2),
            'TA-AUS': ('TA aus', True, self.Zeile2),
            'Taste blockiert': ('Taste blockiert', False),
            'TEILAUSFALL RING': ('Teilausfall Ring', False),
            'TEST aktiviert: AE-Akustik': ('Test aktiviert: Akustik', False),
            'TEST aktiviert: Modul': (
                'Test aktiviert: Modul', True, self.Zeile2),
            'TEST aktiviert: Relais': ('Test aktiviert: Relais', False),
            'TEST aktiviert: ÜE': ('Test aktiviert: ÜE', False),
            'Test gesamte Alarmgeber, Ring': (
                'Test gesamte Alarmgeber Ring', False),
            'TEST: FEUERALARM': ('Test: Feuer', True, self.Zeile2),
            'TEST: GRUPPE': ('Test: Gruppe', False),
            'Tiefentladeschutz aktiviert': (
                'Tiefentladeschutz aktiviert', False),
            'UNTERBRECHUNG: RING': ('Unterbrechung Ring', False),
            'Verzögerung AB': ('Verzögerung AB', False),
            'VORALARM': ('VORALARM', True, self.Zeile2),
            'WARTUNG': ('Wartung Melder', True, self.Zeile2),
            'Wieder Vorhanden': (
                'Element wieder vorhanden', True, self.Zeile2),
            'ZENTRALE ZURÜCKSETZEN (FBF)': ('Reset (FBF)', False),
            'ZENTRALE ZURÜCKSETZEN': ('Reset', False),
            'ÄNDERUNGEN GESPEICHERT': ('Änderungen gespeichert', False),
            'ÄNDERUNGEN VERWORFEN': ('Änderungen verworfen', False),
            'Übertragungsfehler: Ring-Element': (
                'Übertragungsfehler', True, self.Zeile2),
            'ÜBERTRAGUNGSSTÖRUNG': (
                'Fernbedienfeld Übertragungsstörung', False),
            'ÜE AB (FBF)': ('ÜE ab (FBF)', False),
            'ÜE AB': ('ÜE ab', False),
            'ÜE AN (FBF)': ('ÜE an (FBF)', False),
            'ÜE AN': ('ÜE an', False),
            'ÜE ausgelöst beendet': ('ÜE ausgelöst beendet', False),
            'ÜE ausgelöst': ('ÜE ausgelöst', False),
            'ÜE Prüfen (FBF)': ('ÜE Prüfen (FBF)', False),
        }

        self.pattern = (
            # pattern 0: erste Zeile
            re.compile(
                r'(?P<LogNr>[0-9]*?):\s*(?P<Wochentag>...)\s*(?P<Datum>[0-9]{2}-...-[0-9]{2})\s*(?P<Uhrzeit>[0-9]{2}:[0-9]{2}:[0-9]{2}):\s*(((?P<ValueEvent>\D*) (?P<Value>\d+)%?)|(?P<Event>\D*))?'),

            # pattern 1: 2.Zeile: MG/EM
            re.compile(
                r'\s*((?P<Node>\D*?)\s((?P<NodeNr>\d*)\s)?(?P<NodeText>.*?):\s*)?((R(?P<Loop>\d*)\s*(?P<HWTyp>(Meld\.)|(Mod\.))\s*(?P<Adr>\d*)((?P<sep> - Gruppe)\s*(?P<MG>\d*).(?P<EM>\d*)(.-.)?)?\s*(?P<Typ>.*))|((?P<Grp>Gruppe )?(?(Grp)(?P<MeG>\d*)|)\s*(?P<GrpEvent>.*?)(\s(?P<Object>\d+))?$))',
                re.IGNORECASE),

            # pattern 2: 3.Zeile: Gruppentext
            re.compile(r'Grup.:(?P<MGText>.*)\s*'),

            # pattern 3: 3. o. 4. Zeile: Gruppentext oder Meldertext & Messwert
            re.compile(
                r'(?P<Ort>Ort: )?(?(Ort)(?P<EMText>.*)(?= Messw\.:|(?<!%)$))((?P<MW>(\A| )Messw\.:\s*)(?P<MW2>\d*)%)?'),

            # pattern 4: MG, EM etc aus Ausdruck extrahieren
            re.compile(
                r'.*R(?P<Ring>.*) M.* (?P<Adr>\d*) - Gruppe (?P<MG>\d*)/(?P<EM>\d*) - (?P<Typ>\S*)\s*(Ort:\s*(?P<EMText>.*?)\s*)?MW.:\s*(?P<MW>[0-9]*)%.*$'),

            # pattern 5: MG, EM etc aus Ausdruck extrahieren
            re.compile(
                r'.*R(?P<Ring>.*) M.* (?P<Adr>\d*) - Gruppe (?P<MG>\d*)/(?P<EM>\d*) - (?P<Typ>\S*)\s*'),

            # pattern 6: MW bei Ausdruck in zweiter Kopfzeile
            re.compile(r'Messwert.*?\s*(?P<MW>\d*)%'),
        )

        self.addinfo = {
            '%': '',
            'X': 'Keine Antwort vom Element',
            'A': 'Element ist abgeschaltet'
        }

    def Enable(self, deviceMenu=None):
        super().Enable(deviceMenu)
        #self.Bind(atlevents.EVT_MG_FROM_PRINT, self.OnMGFromPrint)

    def Disable(self):
        super().Disable()
        #self.Unbind(atlevents.EVT_MG_FROM_PRINT)

    def SetupDeviceMenu(self):
        mnu = self.deviceMenu
        mi = mnu.Append(ID_NEW_SHEET_DEVICE,
                        'Wartungstabelle aus Anlagenprogrammierung erstellen')
        mi = mnu.Append(wx.ID_ANY,
                        'Gruppenübersicht aus Anlagenprogrammierung erstellen')
        mi = mnu.Append(wx.ID_ANY,
                        'Statistik aus Anlagenprogrammierung erstellen')
        # mnu.AppendSeparator()

    def Evaluate(self, eventstring):
        if not eventstring:
            return
        logger.debug('do_eval = %s' % repr(self.do_eval))
        self.evententry['raw_event'].append(eventstring)
        self.do_eval(eventstring)

    def event_start(self, inputstr):
        logger.debug('Zeile1(%s)' % inputstr)
        if inputstr.startswith('***    VDU-'):
            self.do_eval = self.VDU_Menu
        elif inputstr.startswith('->'):
            self.do_eval = self.event_start
            self.event_start(inputstr[2:].strip())
        elif (
            inputstr.startswith('NOTIFIER NF3000          Version')
            or inputstr.startswith('3 = Ringelement:')
            or inputstr.startswith('7 = Zugriff auf Systemebene')
        ):
            self.Reset()
            return
        else:
            mtch = self.pattern[0].match(inputstr)
            if mtch:
                logger.debug(
                    'Zeile 1: match pattern 0: %s' % repr(mtch.groupdict()))
                self.evententry.update(mtch.groupdict())
                self.Zeile1b(inputstr)
            else:
                text = 'Zeile 1: RegEx pattern 0 passt nicht: %s' % repr(
                    inputstr)
                self.PostAppMsg(text)
                self.Reset()
                return

    def Zeile1b(self, inputstr):
        logger.debug('Zeile1b(%s)' % inputstr)
        event = self.evententry['Event'] or self.evententry['ValueEvent']
        if event:
            try:
                self.evententry['Event'] = self.events[event][0]
            except KeyError:
                text = 'Unbekannte Meldung: ' + event + ' ||| ' + inputstr
                self.PostAppMsg(text)
            else:
                if self.evententry['ValueEvent']:
                    if event.startswith('AUSDRUCK:'):
                        self.printoutMW = self.evententry['Value']
                        self.evententry['MW'] = self.printoutMW
                        self.evententry[
                            'ValueEvent'] = 'Ausdruck: Meßwerte über %s%%' % \
                                            self.evententry['Value']
                    elif event.startswith('TEST aktiviert: AE-Akustik'):
                        self.evententry['MG'] = 'intern'
                        self.evententry['EM'] = 'AE %s' % self.evententry.pop(
                            'Value')
                        self.evententry['Typ'] = 'Akustik'
                    else:
                        # self.evententry.pop('ValueEvent')
                        self.evententry['MG'] = self.evententry.pop('Value')
                else:
                    self.evententry.pop('ValueEvent')

                if self.events[event][1]:
                    #self.raw_event.append(inputstr)
                    self.do_eval = self.events[event][2]
                else:
                    self.FinalizeEntry()
        else:
            self.evententry.pop('ValueEvent')
            #self.raw_event.append(inputstr)
            self.do_eval = self.Zeile1c

    def Zeile1c(self, inputstr):
        logger.debug('Zeile1c(%s)' % inputstr)
        try:
            self.evententry['Event'] = self.events[inputstr][0]
        except KeyError:
            self.Zeile2(inputstr)
        else:
            if self.events[inputstr][1]:
                #self.raw_event.append(inputstr)
                self.do_eval = self.events[inputstr][2]
            else:
                self.FinalizeEntry()

    def Zeile2(self, inputstr):
        logger.debug('Zeile2(%s)' % inputstr)
        # TODO: Wenn in der zweiten Zeile nicht das erwartete ist, nochmal auf Zeile 1 prüfen.
        mtch = self.pattern[1].match(inputstr)
        if mtch:
            logger.debug(
                'Zeile 2: match pattern 1: %s' % repr(mtch.groupdict()))
            self.evententry.update(mtch.groupdict())
            event = self.evententry['GrpEvent']
            if event:
                try:
                    self.evententry['Event'] = self.events[event][0]
                except KeyError:
                    self.event_start(inputstr)
                else:
                    if self.evententry['MeG']:
                        self.evententry['MG'] = self.evententry['MeG']

                    if self.evententry['Object']:
                        if 'Akustik' in event:
                            self.evententry['MG'] = 'intern'
                            self.evententry[
                                'EM'] = 'AE %s' % self.evententry.pop(
                                'Object')
                            self.evententry['Typ'] = 'Akustik'
                        elif 'Kanal' in event:
                            self.evententry[
                                'MG'] = 'Kanal %s' % self.evententry.pop(
                                'Object')
                            self.evententry['Typ'] = 'ID²net'
                            if self.evententry['NodeNr']:
                                self.evententry['EM'] = 'Node %s' % \
                                                        self.evententry[
                                                            'NodeNr']

                    if self.events[event][1]:
                        #self.raw_event.append(inputstr)
                        self.do_eval = self.events[event][2]
                    else:
                        self.FinalizeEntry()
            else:
                #self.raw_event.append(inputstr)
                self.do_eval = self.Zeile3
        else:
            self.PostAppMsg(
                'Zeile 2: RegEx pattern 1 passt nicht: %s' % repr(inputstr))

    def Zeile2b(self, inputstr):
        logger.debug('Zeile2(%s)' % inputstr)
        mtch = self.pattern[1].match(inputstr)
        if mtch:
            logger.debug(
                'Zeile 2b: match pattern 1: %s' % repr(mtch.groupdict()))
            self.evententry.update(mtch.groupdict())
        self.FinalizeEntry()

    def Zeile3(self, inputstr):
        logger.debug('Zeile3(%s)' % inputstr)

        mtch = self.pattern[0].match(inputstr)
        if mtch:
            logger.debug(
                'Zeile 3: match pattern 0: %s' % repr(mtch.groupdict()))
            self.evententry.update(mtch.groupdict())
            # self.evententry.pop('ValueEvent')
            self.FinalizeEntry()
            self.event_start(inputstr)
            return
        mtch = self.pattern[2].match(inputstr)
        if mtch:
            logger.debug(
                'Zeile 3: match pattern 2: %s' % repr(mtch.groupdict()))
            self.evententry.update(mtch.groupdict())
            #self.raw_event.append(inputstr)
            self.do_eval = self.Zeile4
        else:
            self.Zeile4(inputstr)

    def Zeile4(self, inputstr):
        logger.debug('Zeile4(%s) called' % inputstr)
        mtch = self.pattern[3].match(inputstr)
        if mtch:
            logger.debug(
                'Zeile 4: match pattern 3: %s' % repr(mtch.groupdict()))
            self.evententry.update(mtch.groupdict())
            if 'MW2' in self.evententry:
                self.evententry['MW'] = self.evententry.pop('MW2')
            self.FinalizeEntry()
        else:
            self.PostAppMsg(
                'Zeile 4: RegEx pattern 3 passt nicht: %s' % repr(inputstr))

    def Ausdruck(self, inputstr):
        logger.debug('Ausdruck(%s) called' % (inputstr))
        logger.info('Ausdruck Header: %s' % inputstr)
        # self._PrepareEntry()
        if inputstr != SEPARATOR:
            #self.raw_event.append(inputstr)
            self.do_eval = self.Ausdruck
            mtch = self.pattern[6].match(inputstr)
            if mtch:
                self.printoutMW = mtch.group('MW')
                self.evententry['MW'] = self.printoutMW
            return
        #self.raw_event.append(inputstr)
        self.do_eval = self.AusdruckAuswertung
        self.special = True
        self.specialend = False
        self.buffer = ''
        self.items = []
        self.PostPrintoutEntry('** Ausdruck begonnen **')

    def PostPrintoutEntry(self, info=''):
        logger.debug('PostPrintoutEntry() called')
        self._PrepareEntry()
        t = wx.DateTime(self.evententry['Uhrzeit'])
        t.SetMillisecond(t.GetMillisecond() + 1)
        self.evententry['Uhrzeit'] = t
        new_entry = self.evententry.copy()
        new_entry['Info'] = info
        wx.PostEvent(self.parent, atlevents.NewEntryEvent(item=new_entry))

    def ClearLastPrintoutEntry(self):
        self.evententry['MG'] = None
        self.evententry['EM'] = None
        self.evententry['Typ'] = None
        self.evententry['Loop'] = None
        self.evententry['Adr'] = None
        self.evententry['MGText'] = None
        self.evententry['EMText'] = None
        self.evententry['Node'] = None
        self.evententry['NodeNr'] = None
        self.evententry['NodeText'] = None
        self.evententry['MW'] = self.printoutMW
        self.printoutMW = None

    def AusdruckAuswertung(self, inputstr):
        logger.debug('AusdruckAuswertung(%s) called' % (inputstr))
        if inputstr == '** Ausdruck abgebrochen **':
            self.ClearLastPrintoutEntry()
            self.PostPrintoutEntry('AUSDRUCK ABGEBROCHEN')
        elif inputstr[:11] in [u"Achtung: 'X", u"Gespeichert"]:
            pass
        elif inputstr == SEPARATOR and self.special:
            logger.debug('self.special = False')
            logger.info('AusdruckAuswertung Ende: %s' % repr(self.evententry))
            self.ClearLastPrintoutEntry()
            self.PostPrintoutEntry('** Ausdruck beendet **')
            if self.items:
                wx.PostEvent(self, atlevents.MGFromPrint(items=self.items))
            self.Reset()
        else:
            logger.debug('AusdruckAuswertung else')
            if 'Steuerverknüpfungen' in self.evententry['Event'] or \
                            'Netzwerk-Konfig' in self.evententry['Event']:
                self.PostPrintoutEntry(inputstr)
            else:
                self.ExtractPrintoutInfos(inputstr)

    def ExtractPrintoutInfos(self, inputstr):
        logger.debug('ExtractPrintoutInfos(%s) called' % (inputstr))
        if inputstr.strip()[-1] not in ['%', 'A', 'X']:
            logger.debug('AusdruckAuswertung: Zeile nicht vollständig')
            self.buffer = inputstr
        else:
            if self.buffer:
                inputstr = self.buffer + inputstr
                self.buffer = ''
            # MG, EM etc aus Ausdruck extrahieren
            logger.debug(
                'AusdruckAuswertung: MG/EM extract from: %s' % inputstr)
            mtch = self.pattern[4].match(inputstr)
            if mtch:
                logger.debug(
                    'AusdruckAuswertung: MG/EM: %s' % repr(mtch.groupdict()))
                self.items.append(mtch.groupdict())
                self.evententry.update(mtch.groupdict())
                self.PostPrintoutEntry(self.addinfo[inputstr[-1]])

    def VDU_Menu(self, inputstr):
        logger.debug('VDU_Menu(%s)' % (inputstr))
        # VDU-Menü... <- folgende Zeilen überspringen
        if inputstr.startswith('->'):
            self.Reset()
            self.event_start(inputstr[2:].strip())

    def Reset(self):
        self.special = False
        self.specialend = True
        self.evententry = dict(raw_event=list())
        self.do_eval = self.event_start

    def FinalizeEntry(self):
        logger.debug('FinalizeEntry()')
        self._PrepareEntry()
        self.PostNewEntry(self.evententry)

    def _PrepareEntry(self):
        logger.debug('_PrepareEntry() called')
        # MG ohne führende Nullen
        # try:
        #     self.evententry['MG'] = str(int(self.evententry['MG']))
        # except (TypeError, ValueError):
        #     pass
        # except KeyError:
        #     self.evententry['MG'] = None
        try:
            self.evententry['MG'] = self.evententry.get('MG').strip('0')
        except AttributeError:
            self.evententry['MG'] = None

        # Datums-Anzeigeformat anpassen
        # TODO: move str to wxDateTime converting to main (on_new_entry)
        # if isinstance(self.evententry['Datum'], str):
        #     self.Datestring2wxDate()
        # if isinstance(self.evententry['Uhrzeit'], str):
        #     self.Timestring2wxDate()

    def Timestring2wxDate(self):
        try:
            t = wx.DateTime()
            t.ParseTime(self.evententry['Uhrzeit'])
            self.evententry['Uhrzeit'] = t
        except:
            self.evententry['Uhrzeit'] = wx.DateTime()

    def Datestring2wxDate(self):
        try:
            d, m, y = self.evententry['Datum'].split('-')
        except (KeyError, ValueError):
            self.evententry['Datum'] = wx.DateTime()
        else:
            y = int(y)
            cy = wx.DateTime.GetCurrentYear()
            cy2 = int(str(cy)[2:4])
            if y > cy2:
                y += 1900
            else:
                y += 2000
            self.evententry['Datum'] = wx.DateTime.FromDMY(
                int(d), self.monthnames.index(m), y)

    def _GetElements(self, database):
        # connect to the database
        constr = 'Provider=Microsoft.Jet.OLEDB.4.0; Data Source=%s' % database
        conn = adodbapi.connect(constr)

        # create a cursor
        tbl_panel_header = conn.cursor()

        # Datenbank version prüfen
        sql = 'SELECT DbVersion FROM tblDbVersion'
        try:
            tbl_panel_header.execute(sql)
        except adodbapi.DatabaseError:
            logger.info(
                "Keine Versionsinfo in Programmierdatei %s" % repr(database))
            pass
        else:
            dbver = tbl_panel_header.fetchone()
            if dbver.DbVersion != '1.1':
                dlg = wx.MessageDialog(self.parent,
                                       'Die Funktion wurde mit dieser Version der Datenbank'
                                       ' nicht geprüft. Es könnte zu Fehlfunktionen kommen.',
                                       style=wx.OK | wx.CANCEL | wx.ICON_INFORMATION)
                rc = dlg.ShowModal()
                if rc == wx.ID_CANCEL:
                    return rc

        # Informationen über Anlagen holen
        sql = 'SELECT PanelId, Description, NetworkType, UseNetworkZones FROM tblPanelHeader'
        tbl_panel_header.execute(sql)

        sheets = {}
        if tbl_panel_header.rowcount == 0:
            # Keine Anlagendaten vorhanden !?
            # close the cursor and connection
            tbl_panel_header.close()
            conn.close()
            del conn
            return wx.NOT_FOUND
        elif tbl_panel_header.rowcount > 1:
            # Mehr als eine Anlage, also abfragen welche Anlagendaten und ob
            # eine Tabelle oder eine per Anlage erstellt werden soll.
            panel_headers = tbl_panel_header.fetchall()
            panels, one_sheet = self._PanelMultipleChoiceDialog(conn,
                                                                panel_headers)

            if panels == wx.ID_CANCEL or not panels:
                # close the cursor and connection
                tbl_panel_header.close()
                conn.close()
                del conn
                return wx.ID_CANCEL

            sheet_label = panels[0]['Bezeichnung']
            for panel in panels:
                elements, zones = self._GetElementsFromPanel(tbl_panel_header,
                                                             panel['PanelId'],
                                                             panel[
                                                                 'NetworkType'],
                                                             panel[
                                                                 'UseNetworkZones'])
                if one_sheet:
                    v = sheets.get(sheet_label)
                    if v:
                        all_elements = v[0]
                        all_elements.extend(elements)
                        all_elements.sort()
                        all_zones = v[1]
                        all_zones.update(zones)
                        sheets.update({sheet_label: [all_elements, all_zones]})
                    else:
                        sheets.update({sheet_label: [elements, zones]})
                else:
                    sheets.update({panel['Bezeichnung']: [elements, zones]})
        else:
            # Nur eine Anlage in der Datei vorhanden
            panel_headers = tbl_panel_header.fetchone()
            elements, zones = self._GetElementsFromPanel(tbl_panel_header,
                                                         panel_headers.PanelId,
                                                         panel_headers.NetworkType,
                                                         panel_headers.UseNetworkZones)
            sheets.update({panel_headers.Description: [elements, zones]})

        # close the cursor and connection
        tbl_panel_header.close()
        conn.close()
        del conn
        logger.debug('All elements read.')
        return sheets

    def _GetElementsFromPanel(self, cur, panel_nr, nwType, network_zones):
        # Melder/-gruppen auslesen
        if network_zones:
            sql = 'SELECT * FROM tblDevices WHERE PanelId=%d AND NetworkType=%d ORDER BY NetworkZoneNum, ZoneRefNum' % (
                panel_nr, nwType)
        else:
            sql = 'SELECT * FROM tblDevices WHERE PanelId=%d AND NetworkType=%d ORDER BY InternalZoneNum, DeviceID' % (
                panel_nr, nwType)
        cur.execute(sql)
        if cur.rowcount == 0:
            # Keine Ringelemente vorhanden in der Anlage
            return [], {}
        devs = cur.fetchall()
        elements = []
        for dev in devs:
            ring = dev.DeviceID / 100 + 1
            adr = dev.DeviceID % 100
            mg = dev.NetworkZoneNum if network_zones else dev.InternalZoneNum
            em = dev.ZoneRefNum if network_zones else adr
            # MG, EM, UMG, Typ, Ring, Adr, Meldertext
            elements.append((mg, em, dev.CellNumber, dev.PhysicalDevType, ring,
                             adr, dev.Description))

        if network_zones:
            sql = 'SELECT Description, NetworkZoneID FROM tblZoneReference WHERE PanelId=%d AND NetworkType=%d ORDER BY NetworkZoneId' % (
                panel_nr, nwType)
        else:
            sql = 'SELECT Description, LocalZoneID FROM tblZoneReference WHERE PanelId=%d AND NetworkType=%d ORDER BY LocalZoneID' % (
                panel_nr, nwType)

        cur.execute(sql)
        all_mg = cur.fetchall()
        zones = {}
        for mg in all_mg:
            txt = mg.Description if mg.Description else ''
            nr = mg.NetworkZoneID if network_zones else mg.LocalZoneID
            # MG: Gruppentext
            zones.update({nr: txt})

        return elements, zones

    def _PanelMultipleChoiceDialog(self, conn, panel_headers):
        tbl_net_settings = conn.cursor()
        panels = []
        for panel in panel_headers:
            sql = 'SELECT StationName, Address FROM tblNetworkSetting WHERE PanelId=%d AND NetworkType=%d' % (
                panel.PanelId, panel.NetworkType)
            tbl_net_settings.execute(sql)
            net_settings = tbl_net_settings.fetchall()
            if tbl_net_settings.rowcount > 1 and panel.NetworkType == 1:
                sql = 'SELECT StationName, Address FROM tblNetworkSetting WHERE PanelId=%d AND NetworkType=%d AND Address=0' % (
                    panel.PanelId, panel.NetworkType)
                tbl_net_settings.execute(sql)
                net_settings = tbl_net_settings.fetchall()
            if tbl_net_settings.rowcount > 0:
                nwname = net_settings[0].StationName
                nwaddress = str(net_settings[0].Address)
            else:
                nwname = nwaddress = ''

            panels.append({
                'PanelId': panel.PanelId,
                'Bezeichnung': panel.Description,
                'NetworkType': panel.NetworkType,
                'Netzwerk-Typ': NETWORK_TYPES[panel.NetworkType],
                'UseNetworkZones': bool(panel.UseNetworkZones),
                'Bezeichnung im Netzwerk': nwname,
                'Adresse': nwaddress,
            })
        tbl_net_settings.close()

        columns = [
            ['Bezeichnung', ulc.ULC_FORMAT_LEFT],
            ['Netzwerk-Typ', ulc.ULC_FORMAT_LEFT],
            ['Bezeichnung im Netzwerk', ulc.ULC_FORMAT_LEFT],
            ['Adresse', ulc.ULC_FORMAT_CENTER],
            ['PanelId', ulc.ULC_FORMAT_CENTER],
        ]
        dlg = PanelsDialog(None, columns, panels, title='ATLogger',
                           message='In der Datenbank sind mehrere Anlagen vorhanden.'
                                   '\nWählen sie eine oder mehrere aus.')
        rc = dlg.ShowModal()
        if rc == wx.ID_OK:
            return dlg.GetChecked(), dlg.GetValue()
        else:
            return wx.ID_CANCEL, False

    def CreateServiceFile(self, gridxl, gauge=None):
        wildcard = "NF300-5000 Konfiguration (*.mdb)|*.mdb"
        dlg = wx.FileDialog(self.parent,
                            message=u"NF-Konfigurationsdatei auswählen...",
                            wildcard=wildcard,
                            style=wx.OPEN | wx.FD_FILE_MUST_EXIST)
        if dlg.ShowModal() != wx.ID_OK:
            if gauge:
                gauge.StopPulse()
            if gridxl.IsFrozen():
                gridxl.Thaw()
            return False
        database = dlg.GetPath()
        dlg.Destroy()

        gridxl.Freeze()
        sheets = self._GetElements(database)
        if not sheets or sheets == wx.ID_CANCEL:
            if gauge:
                gauge.StopPulse()
            if gridxl.IsFrozen():
                gridxl.Thaw()
            return False
        elif sheets == wx.NOT_FOUND:
            dlg = wx.MessageDialog(gridxl,
                                   'Die Datei enthält keine Anlagendaten oder ist defekt.',
                                   'Fehler',
                                   style=wx.OK | wx.ICON_EXCLAMATION)
            dlg.ShowModal()
            if gauge:
                gauge.StopPulse()
            if gridxl.IsFrozen():
                gridxl.Thaw()
            return False
        for label in sheets:
            sheet = sheets[label]
            gridxl.AddSheet(label, len(sheet[0]) + 1, 15)
            row = 1
            year = wx.DateTime.GetCurrentYear()
            gridxl.SetCellValueAs(0, 0, 'MG')
            gridxl.SetCellValueAs(0, 1, 'EM')
            gridxl.SetCellValueAs(0, 2, 'Untergruppe')
            gridxl.SetCellValueAs(0, 3, 'Typ')
            gridxl.SetCellValueAs(0, 4, 'Ring')
            gridxl.SetCellValueAs(0, 5, 'Adresse')
            gridxl.SetCellValueAs(0, 6, 'Gruppentext')
            gridxl.SetCellValueAs(0, 7, 'Meldertext')
            gridxl.SetCellValueAs(0, 8, '1.Q %d' % year)
            gridxl.SetCellValueAs(0, 9, '2.Q %d' % year)
            gridxl.SetCellValueAs(0, 10, '3.Q %d' % year)
            gridxl.SetCellValueAs(0, 11, '4.Q %d' % year)
            gridxl.SetColAlignment(0, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gridxl.SetColAlignment(1, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gridxl.SetColAlignment(2, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gridxl.SetColAlignment(3, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gridxl.SetColAlignment(4, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gridxl.SetColAlignment(5, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gridxl.SetColAlignment(8, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gridxl.SetColAlignment(9, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gridxl.SetColAlignment(10, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gridxl.SetColAlignment(11, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            for item in sheet[0]:
                gridxl.SetCellValueAs(row, 0, item[0])  # MG
                gridxl.SetCellValueAs(row, 1, item[1])  # EM
                gridxl.SetCellValueAs(row, 2, item[2])  # Untergruppe
                gridxl.SetCellValueAs(row, 3, item[3])  # Typ
                gridxl.SetCellValueAs(row, 4, item[4])  # Ring
                gridxl.SetCellValueAs(row, 5, item[5])  # Adresse
                try:
                    gridxl.SetCellValueAs(row, 6,
                                          sheet[1][item[0]])  # Gruppentext
                except KeyError:
                    # kein Gruppentext
                    pass
                try:
                    gridxl.SetCellValueAs(row, 7, item[6])  # Meldertext
                except KeyError:
                    # kein Meldertext
                    pass
                row += 1
            gridxl.AutoSizeColumns()
        if gauge:
            gauge.StopPulse()
        if gridxl.IsFrozen():
            gridxl.Thaw()
        return True

    def OnMGFromPrint(self, event):
        items = event.items
        if len(items) == 0:
            return
        aname = wx.GetApp().GetAppName()
        dlg = gui.MGListDialog(self.parent,
                               'Sollen die ausgedruckten Melder in die Tabelle übernommen'
                               ' werden?\n(Ist keine Tabelle geladen, wird eine erstellt.)',
                               aname + ' ' + wx.Now(), msg2=items,
                               style=wx.OK | wx.CANCEL | wx.ICON_NONE,
                               icon=None)
        dlg.items = items
        dlg.Bind(wx.EVT_BUTTON, self.MGFromPrint)
        dlg.Show()

    def MGFromPrint(self, event):
        btn = event.GetEventObject()
        dlg = btn.GetTopLevelParent()
        id = event.GetId()
        items = dlg.items[:]
        dlg.Destroy()
        if id == wx.ID_CANCEL:
            return
        gauge_size = 0
        self.parent.gui_StatusBar.SetGaugeRange(len(items))
        self.parent.NewStatusText(u"Wartungstabelle ergänzen...")
        gridxl = self.parent.gui_gridxl
        if not gridxl.IsLoaded():
            self.parent.NewServiceFile(self.parent.GetFile('Template.xls'))  #
            excel.FindAndSetDefaultSheet(gridxl)

        sheetxl = excel.GetDefaultPage(gridxl)
        if not sheetxl:
            self.parent.ImportTemplate()
            sheetxl = excel.GetDefaultPage(gridxl)
        extra_items = self.GetExtraItems(self.parent.gui_gridxl)
        gridxl.Freeze()
        for entry in items:
            gauge_size += 1
            self.parent.gui_StatusBar.SetGaugeValue(gauge_size)
            mg, em = self.MG_EM_From_Entry(entry)
            try:
                row = excel.FindCell(gridxl, mg, em)
            except (excel.XlMgNotFound, excel.XlEmNotFound):
                row = excel.FindBestRow(gridxl, mg, em)
                sheetxl.InsertRows(row, 1)
            excel.Update(gridxl, row, mg, em, None, entry, extra_items)
        gridxl.Thaw()
        self.parent.gui_StatusBar.StopPulse()
        self.parent.NewStatusText("Fertig.")


# class PanelsDialog(dialogs.UltimateCheckListDialog):
#     def __init__(self, parent, columns, choices, id=wx.ID_ANY, message='',
#                  title='', pos=wx.DefaultPosition,
#                  size=wx.DefaultSize, style=wx.DEFAULT_DIALOG_STYLE,
#                  name=wx.DialogNameStr):
#         dialogs.UltimateCheckListDialog.__init__(self, parent, columns,
#                                                  choices, id=id,
#                                                  message=message, title=title,
#                                                  pos=pos, size=size,
#                                                  style=style | wx.RESIZE_BORDER,
#                                                  name=name)
#
#         self.CreateGUI(message)
#         self.CheckNWTypePanels(2)
#
#     def CreateGUI(self, message):
#         dialogs.UltimateCheckListDialog.CreateGUI(self, message,
#                                                   self._init_choices,
#                                                   self._init_columns)
#         szr_main = self.GetSizer()
#
#         szr = wx.BoxSizer(wx.HORIZONTAL)
#         btn = wx.Button(self, wx.ID_ANY, NETWORK_TYPES[0])
#         btn.Bind(wx.EVT_BUTTON, self.CheckSinglePanels)
#         szr.Add(btn, 0, wx.ALL, 5)
#         btn = wx.Button(self, wx.ID_ANY, NETWORK_TYPES[2])
#         btn.Bind(wx.EVT_BUTTON, self.CheckId2NetPanels)
#         szr.Add(btn, 0, wx.ALL, 5)
#         btn = wx.Button(self, wx.ID_ANY, NETWORK_TYPES[1])
#         btn.Bind(wx.EVT_BUTTON, self.CheckHZUZPanels)
#         szr.Add(btn, 0, wx.ALL, 5)
#         szr_main.Insert(2, szr, 0, wx.ALIGN_CENTER)
#
#         szr = wx.BoxSizer(wx.VERTICAL)
#         btn = wx.RadioButton(self, wx.ID_ANY,
#                              u"Pro Anlage eine Tabelle erstellen.")
#         szr.Add(btn, 0, wx.ALL, 5)
#         self.btn_one = wx.RadioButton(self, wx.ID_ANY,
#                                       u"Alle Anlagen in einer Tabelle zusammenfassen.")
#         self.btn_one.SetValue(True)
#         szr.Add(self.btn_one, 0, wx.ALL, 5)
#         szr_main.Insert(3, szr, 0, wx.ALIGN_CENTER)
#         self.Fit()
#
#     def CheckId2NetPanels(self, event):
#         self.CheckNWTypePanels(2)
#
#     def CheckSinglePanels(self, event):
#         self.CheckNWTypePanels(0)
#
#     def CheckHZUZPanels(self, event):
#         self.CheckNWTypePanels(1)
#
#     def CheckNWTypePanels(self, nwtype):
#         for idx in range(self.checklist.GetItemCount()):
#             item = self.checklist.GetItem(idx, self.checklist.columns.index(
#                 'Netzwerk-Typ'))
#             if item.GetText() == NETWORK_TYPES[nwtype]:
#                 self.checklist._mainWin.CheckItem(self.checklist.GetItem(idx),
#                                                   True)
#             else:
#                 self.checklist._mainWin.CheckItem(self.checklist.GetItem(idx),
#                                                   False)
#         self.checklist.Refresh()
#
#     def GetValue(self):
#         return self.btn_one.GetValue()

# EOF
