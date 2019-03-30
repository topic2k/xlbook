# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import collections
import locale
import os
import re

import adodbapi
import wx
from ObjectListView import ColumnDefn
from wx.lib.agw import aui
from wx.lib.agw.ultimatelistctrl import ULC_FORMAT_CENTER, ULC_FORMAT_LEFT

from .base_device import DeviceBase, ParserBase
from .. import ids
from .. import logger
from ..gui.dialogs import UltimateCheckListDialog
from ..gui.dlg_printout import MGListDialog
from ..gui.xlgrid import XlEmNotFound, XlMgNotFound
from ..images import get_bitmap
from ..metadata import __app__
from ..utils import get_data_dir

COLUMNS = [
    ColumnDefn(
        title='LogNr',
        valueGetter='LogNr',
        width=80,
        minimumWidth=40
    ),
    ColumnDefn(
        title='Wochentag',
        valueGetter='Wochentag',
        width=40,
        minimumWidth=40
    ),
    ColumnDefn(
        title='Datum',
        valueGetter='Datum',
        width=50,
        minimumWidth=40,
        stringConverter=wx.DateTime.FormatDate
    ),
    ColumnDefn(
        title='Uhrzeit',
        valueGetter='Uhrzeit',
        width=50,
        minimumWidth=40,
        stringConverter=wx.DateTime.FormatTime,
        # sortFunc=sortByTime
    ),
    ColumnDefn(
        title='Ereignis',
        valueGetter='Event',
        width=140,
        minimumWidth=40
    ),
    ColumnDefn(
        title='MG',
        valueGetter='MG',
        width=40,
        minimumWidth=40,
        align='center'
    ),
    ColumnDefn(
        title='EM',
        valueGetter='EM',
        width=40,
        minimumWidth=40,
        align='center'
    ),
    ColumnDefn(
        title='Typ',
        valueGetter='Typ',
        width=50,
        minimumWidth=40,
        align='center'
    ),
    ColumnDefn(
        title='HWTyp',
        valueGetter='HWTyp',
        width=40,
        minimumWidth=40,
        align='center'
    ),
    ColumnDefn(
        title='Ring',
        valueGetter='Loop',
        width=40,
        minimumWidth=40,
        align='center'
    ),
    ColumnDefn(
        title='Adresse',
        valueGetter='Adr',
        width=40,
        minimumWidth=40,
        align='center'
    ),
    ColumnDefn(
        title='Gruppentext',
        valueGetter='MGText',
        width=140,
        minimumWidth=40
    ),
    ColumnDefn(
        title='Meldertext',
        valueGetter='EMText',
        width=140,
        minimumWidth=40
    ),
    ColumnDefn(
        title='Meßwert',
        valueGetter='MW',
        width=40,
        minimumWidth=40,
        align='center'
    ),
    ColumnDefn(
        title='HZ/UZ',
        valueGetter='Node',
        width=40,
        minimumWidth=40
    ),
    ColumnDefn(
        'HZ/UZ-Nr',
        valueGetter='NodeNr',
        width=40,
        minimumWidth=40,
        align='center'
    ),
    ColumnDefn(
        title='HZ/UZ-Text',
        valueGetter='NodeText',
        width=80,
        minimumWidth=40
    ),
    ColumnDefn(
        title='zusätzliche Infos',
        valueGetter='Info',
        width=100,
        minimumWidth=40,
        # font=wx.SystemSettings_GetFont(wx.SYS_ANSI_FIXED_FONT)
    ),
]

DEVICE_EVENTS = {
    # vvvv  'mögliche weitere Meldungen Variante 2 (nicht getestet)?:'
    #     Alarm von Backup-Modul
    #     Alarmverzögerung verändert
    #     Empfindlichkeit/Typ verändert
    #     Gestörte Messwerte
    #     Inkomp. für synchronisierten Puls
    #     Modul Netzteil-Störung
    #     Name Ringelement geändert
    #     Neue Gruppenzuweisung
    #     Technischer Alarm
    #     TEST de-aktiviert
    # ^^^^  'mögliche weitere Meldungen Variante 2 (nicht getestet)?:'

    # vvvv  'mögliche weitere Meldungen Variante 1 (nicht getestet)?:'
    # '* ALARM *  Virtueller Eingang' : ('* ALARM *  Virtueller Eingang', False),
    # 'Abschalten Virtueller Ausgang' : ('Abschalten Virtueller Ausgang', False),
    # 'Abschalten Virtueller Eingang' : ('Abschalten Virtueller Eingang', False),
    # 'ALLGEMEINE STÖRUNGEN' : ('ALLGEMEINE STÖRUNGEN', False),
    # 'ANDERE EREIGNISSE' : ('ANDERE EREIGNISSE', False),
    # 'AUX Virt. Eingang setzten' : ('AUX Virt. Eingang setzten', False),
    # 'BEDINGT AKUSTIK AUS' : ('BEDINGT AKUSTIK AUS', False),
    # 'BEDINGT QUITTUNG/SUMMER AUS' : ('BEDINGT QUITTUNG/SUMMER AUS', False),
    # 'BEDINGTES RÜCKSETZEN' : ('BEDINGTES RÜCKSETZEN', False),
    # 'Einschalten Virtueller Ausgang' : ('Einschalten Virtueller Ausgang', False),
    # 'Einschalten Virtueller Eingang' : ('Einschalten Virtueller Eingang', False),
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
    # 'NOTREDUNDANZ-SAMMELALARM AKTIVIERT' : ('NOTREDUNDANZ-SAMMELALARM AKTIVIERT', False),
    # 'PROGRAMMIERUNG NETZWERK: GEÄNDERT' : ('PROGRAMMIERUNG NETZWERK: GEÄNDERT', False),
    # 'RS232 KOMMUNIKATION UNTERBROCHEN' : ('RS232 KOMMUNIKATION UNTERBROCHEN', False),
    # 'RS232 KOMMUNIKATION WIEDERAUFGENOMMEN' : ('RS232 KOMMUNIKATION WIEDERAUFGENOMMEN', False),
    # 'Schreibfehler FLASH-Speicher E-LIB' : ('Schreibfehler FLASH-Speicher E-LIB', False),
    # 'Signalgeber auf "SOFORT" gesetzt' : ('Signalgeber auf "SOFORT" gesetzt', False),
    # 'Signalgeber auf "VERZÖGERT" gesetzt' : ('Signalgeber auf "VERZÖGERT" gesetzt', False),
    # 'START/ENDE TEST' : ('START/ENDE TEST', False),
    # 'Störung CPU-ROM' : ('Störung CPU-ROM', False),
    # 'Störung Datenübertragung zur E-LIB' : ('Störung Datenübertragung zur E-LIB', False),
    # 'Störung Spannung ID²net Node' : ('Störung Spannung ID²net Node', False),
    # 'STÖRUNG, Virtueller Eingang' : ('STÖRUNG, Virtueller Eingang', False),
    # 'Störung: AKUSTIK-RELAIS' : ('Störung: AKUSTIK-RELAIS', False),
    # 'Störung: ALARM-RELAIS' : ('Störung: ALARM-RELAIS', False),
    # 'Störung: CPU.Watchdog war aktiv (COP)' : ('Störung: CPU.Watchdog war aktiv (COP)', False),
    # 'STÖRUNG: RINGENDE (B)' : ('STÖRUNG: RINGENDE (B)', False),
    # 'Störung: RS232-Fremd' : ('Störung: RS232-Fremd', False),
    # 'Störung: STÖRUNGS-RELAIS' : ('Störung: STÖRUNGS-RELAIS', False),
    # 'Störung: Watchdog-Timer' : ('Störung: Watchdog-Timer', False),
    # 'STÖRUNGEN KATEGORIE 2' : ('STÖRUNGEN KATEGORIE 2', False),
    # 'TEST Aktivierung Virtueller Ausgang' : ('TEST Aktivierung Virtueller Ausgang', False),
    # 'TEST de-aktiviert: AE-Akustik' : ('TEST de-aktiviert: AE-Akustik', False),
    # 'TEST de-aktiviert: Relais' : ('TEST de-aktiviert: Relais', False),
    # 'TEST de-aktiviert: ÜE' : ('TEST de-aktiviert: ÜE', False),
    # 'TEST Deaktivierung Virtueller Ausg.' : ('TEST Deaktivierung Virtueller Ausg.', False),
    # 'TEST DURCH ANDERE ZENTR.,GRUPPE' : ('TEST DURCH ANDERE ZENTR.,GRUPPE', False),
    # 'Uhr eingestellt nach dem Jahr 2099' : ('Uhr eingestellt nach dem Jahr 2099', False),
    # 'VAP Anst. gestört, Virt. Ausg.' : ('VAP Anst. gestört, Virt. Ausg.', False),
    # 'VAP Störung, Virtueller Ausg.' : ('VAP Störung, Virtueller Ausg.', False),
    # 'VORALARM, Virt. Eingang' : ('VORALARM, Virt. Eingang', False),
    # 'Watchdog fehlerhaft' : ('Watchdog fehlerhaft', False),
    # 'Wieder unter Alarm Virtueller Eing.' : ('Wieder unter Alarm Virtueller Eing.', False),
    # 'Wieder über Störung, Virtueller Eing.' : ('Wieder über Störung, Virtueller Eing.', False),
    # 'ZENTRALE NOCH NICHT KONFIGURIERT **' : ('ZENTRALE NOCH NICHT KONFIGURIERT **', False),
    # 'ÜE-Rückmeldung gestört' : ('ÜE-Rückmeldung gestört', False),
    # ^^^^  'mögliche weitere Meldungen Variante 1 (nicht getestet)?'

    # ------------  Bekannte Meldungen  ------------
    # vvvv Auskommentierte sind überflüssig
    # 'Drahtbruch: Akustik 1' : ('Drahtbruch: Akustik 1', False),
    # 'Drahtbruch: Akustik 2' : ('Drahtbruch: Akustik 2', False),
    # 'Drahtbruch: Akustik 3' : ('Drahtbruch: Akustik 3', False),
    # 'Drahtbruch: Akustik 4' : ('Drahtbruch: Akustik 4', False),
    # "Alle Melder 'VIEW' ersetzt auf Ring 1" : ("Alle Melder 'VIEW' ersetzt auf Ring 1", False),
    # "Alle Melder 'VIEW' ersetzt auf Ring 2" : ("Alle Melder 'VIEW' ersetzt auf Ring 2", False),
    # "Alle Melder 'VIEW' ersetzt auf Ring 3" : ("Alle Melder 'VIEW' ersetzt auf Ring 3", False),
    # "Alle Melder 'VIEW' ersetzt auf Ring 4" : ("Alle Melder 'VIEW' ersetzt auf Ring 4", False),
    # "Alle Melder 'VIEW' ersetzt auf Ring 5" : ("Alle Melder 'VIEW' ersetzt auf Ring 5", False),
    # "Alle Melder 'VIEW' ersetzt auf Ring 6" : ("Alle Melder 'VIEW' ersetzt auf Ring 6", False),
    # "Alle Melder 'VIEW' ersetzt auf Ring 7" : ("Alle Melder 'VIEW' ersetzt auf Ring 7", False),
    # "Alle Melder 'VIEW' ersetzt auf Ring 8" : ("Alle Melder 'VIEW' ersetzt auf Ring 8", False),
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
    '* FEUERALARM *': ('FEUER', True, 'parsing_stage4'),
    '* THERMO-ALARM *': ('THERMO-ALARM', True, 'parsing_stage4'),
    'ABGESCH.MELDER: FEUERALARM': ('FEUER abgeschalteter Melder', True, 'parsing_stage4'),
    'absch.Element/Test: MELDER/MODUL FEHLT': ('Abgeschaltetes Element fehlt', True, 'parsing_stage4'),
    'absch.Element/Test: STÖRUNG': ('Störung abgeschaltetes Element', True, 'parsing_stage4'),
    'absch.Element/Test: VORALARM': ('Voralarm abgeschalteter Melder', True, 'parsing_stage4'),
    'absch.Element/Test: WARTUNG': ('Wartung abgeschalteter Melder', True, 'parsing_stage4'),
    'absch.Element/Test:Übertragungsfehler': ('Übertragungsfehler Melder', True, 'parsing_stage4'),
    'ABSCHALTUNG GRUPPE': ('Gruppe abgeschaltet', False),
    'Abschaltung: AE-Akustik': ('Abschaltung: AE-Akustik', False),
    'Abschaltung: Brandfall-Steuerungen': ('Abschaltung: Brandfall-Steuerungen', False),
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
    'Alle Melder \'VIEW\' ersetzt auf Ring': ("Alle Melder 'VIEW' ersetzt auf Ring", False),
    'Alle Module Typ CTRL abgeschaltet': ('Alle Module Typ CTRL abgeschaltet', False),
    'Alle Module Typ CTRL abgeschaltet, GRUPPE': ('Alle Module Typ CTRL aus Gruppe abgeschaltet', False),
    'Alle Module Typ CTRL eingeschaltet': ('Alle Module Typ CTRL eingeschaltet', False),
    'Alle Module Typ CTRL eingeschaltet, GRUPPE': ('Alle Module Typ CTRL aus Gruppe eingeschaltet', False),
    'AUSDRUCK NETZWERK-KONFIGURATION': ('Ausdruck: Netzwerk-Konfig', True, 'parsing_printout', False),
    'AUSDRUCK: ALLE ABGESCHALTETE MELDER': ('Ausdruck: Melderdaten (abgeschaltete MG)', True, 'parsing_printout', True),
    'AUSDRUCK: ALLE MELDER  Messwert über': ('Ausdruck: Meßwerte über x%', True, 'parsing_printout', True),
    'AUSDRUCK: ALLE MELDER erfordert Wartung': ('Ausdruck: Wartung erforderlich', True, 'parsing_printout', True),
    'AUSDRUCK: ALLE MELDER': ('Ausdruck: Melderdaten', True, 'parsing_printout', True),
    'AUSDRUCK: ALLE MODULE': ('Ausdruck: Moduldaten', True, 'parsing_printout', True),
    'AUSDRUCK: STEUERVERKNÜPFUNGEN': ('Ausdruck: Steuerverknüpfungen', True, 'parsing_printout', False),
    'AUSFALL RING': ('Ausfall Ring', False),
    'BMZ-Deckel entfernt': ('BMZ-Deckel entfernt', False),
    'BMZ-Deckel wieder vorhanden': ('BMZ-Deckel wieder vorhanden', False),
    'Doppelte Netzwerkgruppe': ('Doppelte Netzwerkgruppe', False),
    'Drahtbruch: Akustik': ('Drahtbruch Akustik', False),
    'Drahtbruch: ÜE-Ausgang 1': ('Drahtbruch: ÜE-Ausgang 1', False),
    'Drahtbruch: ÜE-Ausgang 2': ('Drahtbruch: ÜE-Ausgang 2', False),
    'Drahtbruch: ÜE-Ausgang 3': ('Drahtbruch: ÜE-Ausgang 3', False),
    'Drahtbruch: ÜE-Ausgang 4': ('Drahtbruch: ÜE-Ausgang 4', False),
    'EINSCHALTUNG GRUPPE': ('Gruppe eingeschaltet', False),
    'Einschaltung: AE-Akustik': ('Einschaltung: AE-Akustik', False),
    'Einschaltung: Brandfall-Steuerungen': ('Einschaltung: Brandfall-Steuerungen', False),
    'Einschaltung: Relais': ('Einschaltung: Relais', False),
    'Einschaltung: ÜE': ('Einschaltung ÜE', False),
    'Element wieder unter ALARMWERT': ('Element wieder unter ALARMWERT', True, 'parsing_stage4'),
    'Element wieder über Störungswert': ('Element wieder über Störungswert', True, 'parsing_stage4'),
    'Element/Test: Event-Test': ('Element/Test: Event-Test', True, 'parsing_stage4'),
    'Erdschluß': ('Erdschluß', False),
    'Erkundung': ('Erkundung', False),
    'Erstes fehlendes Element': ('Erstes fehlendes Element', True, 'parsing_stage4'),
    'Erweiterungsdeckel entfernt': ('Erweiterungsdeckel entfernt', False),
    'Erweiterungsdeckel wieder vorhanden': ('Erweiterungsdeckel wieder vorhanden', False),
    'FALSCHER MELDERTYP': ('Falscher Meldertyp', True, 'parsing_stage4'),
    'FEHLER: ADRESSE DOPPELT VERGEBEN': ('Doppelte Adresse', True, 'parsing_stage4'),
    'GRUPPENTEST BEENDEN': ('Gruppentest beendet', False),
    'Gruppenzuweisung fehlerhaft': ('Gruppenzuweisung fehlerhaft', False),
    'HARDWARESTÖRUNG MELDER': ('Hardware Störung', True, 'parsing_stage4'),
    'HAUPTZENTRALE  AN': ('HAUPTZENTRALE  AN', False),
    'ID²net: Fehler Verbindung Kanal': ('ID²net: Fehler Verbindung', False),
    'ID²net: Laufzeitfehler': ('ID²net: Laufzeitfehler', False),
    'ID²net: Timeout Netzwerk-Überlastung': ('ID²net: Timeout Netzwerk-Überlastung', False),
    'ID²net:doppelt.Netzwerkknoten': ('ID²net:doppelt.Netzwerkknoten', False),
    'Inkompatibler oder fehlerhafter Melder': ('Inkompatibler oder fehlerhafter Melder', True, 'parsing_stage4'),
    'KEINE ANTWORT/ELEMENT FEHLT': ('Element fehlt', True, 'parsing_stage4'),
    'KEINE FUNKTION': ('Keine Funktion', False),
    'Konfig. erfordert Erweiterungkarte': ('Konfig. erfordert Erweiterungkarte', False),
    'KURZSCHLUSS Modul': ('Kurzschluss Modul', True, 'parsing_stage4'),
    'KURZSCHLUß Modul': ('Kurzschluß Modul', True, 'parsing_stage4'),
    'Kurzschluß: Akustik 1': ('Kurzschluß: Akustik 1', False),
    'Kurzschluß: Akustik 2': ('Kurzschluß: Akustik 2', False),
    'Kurzschluß: Akustik 3': ('Kurzschluß: Akustik 3', False),
    'Kurzschluß: Akustik 4': ('Kurzschluß: Akustik 4', False),
    'Kurzschluß: ÜE-Ausgang 1': ('Kurzschluß: ÜE-Ausgang 1', False),
    'Kurzschluß: ÜE-Ausgang 2': ('Kurzschluß: ÜE-Ausgang 2', False),
    'Kurzschluß: ÜE-Ausgang 3': ('Kurzschluß: ÜE-Ausgang 3', False),
    'Kurzschluß: ÜE-Ausgang 4': ('Kurzschluß: ÜE-Ausgang 4', False),
    'Löschanlage ausgelöst': ('Löschanlage ausgelöst', True, 'parsing_stage5'),
    'Melder ABGESCHALTET': ('Melder abgeschaltet', True, 'parsing_stage4'),
    'Melder ersetzt': ('Melder ersetzt', True, 'parsing_stage4'),
    'Melder wieder EINGESCHALTET': ('Melder eingeschaltet', True, 'parsing_stage4'),
    'Melderanzahl der Gruppe fehlerhaft': ('Melderanzahl einer Gruppe fehlerhaft', False),
    'Meldernummerzuweisung fehlerhaft': ('Meldernummerzuweisung fehlerhaft', False),
    'Meldertest über Zentrale: FEHLER': ('Meldertest Fehler', True, 'parsing_stage4'),
    'MODUL NICHT ABGESCHLOSSEN/STÖRUNG': ('Störung Element', True, 'parsing_stage4'),
    'Neues Ringelement ENTFERNT': ('Neues Ringelement entfernt', True, 'parsing_stage4'),
    'Neues Ringelement HINZUGEFÜGT': ('Neues Ringelement hinzugefügt', True, 'parsing_stage4'),
    'NEUSTART-AKUSTIK': ('Neustart Akustik', False),
    'Niedrige Spannung Akku': ('niedrige Akkuspannung', False),
    'Niedrige Spannung externes Netzteil': ('Niedrige Spannung externes Netzteil', False),
    'PASSWORT-MISSBRAUCH': ('Passwort-Missbrauch', False),
    'PROZESSOR-NEUSTART': ('Prozessor-Neustart', False),
    'QUITTUNG/SUMMER AUS': ('Summer aus', False),
    'Ring 1 Adresse #0 vorhanden': ('Ring 1 Adresse #0 vorhanden', False),
    'Ring 1 Kurzschluß': ('Ring 1 Kurzschluß', False),
    'Ring 1 Ringelem. & LIB-Soft inkompatibel': ('Ring 1 Ringelem. & LIB-Soft inkompatibel', False),
    'Ring 1 Störung: Übertragungspegel': ('Ring 1 Störung: Übertragungspegel', False),
    'Ring 2 Adresse #0 vorhanden': ('Ring 2 Adresse #0 vorhanden', False),
    'Ring 2 Kurzschluß': ('Ring 2 Kurzschluß', False),
    'Ring 2 Ringelem. & LIB-Soft inkompatibel': ('Ring 2 Ringelem. & LIB-Soft inkompatibel', False),
    'Ring 2 Störung: Übertragungspegel': ('Ring 2 Störung: Übertragungspegel', False),
    'Ring 3 Adresse #0 vorhanden': ('Ring 3 Adresse #0 vorhanden', False),
    'Ring 3 Kurzschluß': ('Ring 3 Kurzschluß', False),
    'Ring 3 Ringelem. & LIB-Soft inkompatibel': ('Ring 3 Ringelem. & LIB-Soft inkompatibel', False),
    'Ring 3 Störung: Übertragungspegel': ('Ring 3 Störung: Übertragungspegel', False),
    'Ring 4 Adresse #0 vorhanden': ('Ring 4 Adresse #0 vorhanden', False),
    'Ring 4 Kurzschluß': ('Ring 4 Kurzschluß', False),
    'Ring 4 Ringelem. & LIB-Soft inkompatibel': ('Ring 4 Ringelem. & LIB-Soft inkompatibel', False),
    'Ring 4 Störung: Übertragungspegel': ('Ring 4 Störung: Übertragungspegel', False),
    'Ring 5 Adresse #0 vorhanden': ('Ring 5 Adresse #0 vorhanden', False),
    'Ring 5 Kurzschluß': ('Ring 5 Kurzschluß', False),
    'Ring 5 Ringelem. & LIB-Soft inkompatibel': ('Ring 5 Ringelem. & LIB-Soft inkompatibel', False),
    'Ring 5 Störung: Übertragungspegel': ('Ring 5 Störung: Übertragungspegel', False),
    'Ring 6 Adresse #0 vorhanden': ('Ring 6 Adresse #0 vorhanden', False),
    'Ring 6 Kurzschluß': ('Ring 6 Kurzschluß', False),
    'Ring 6 Ringelem. & LIB-Soft inkompatibel': ('Ring 6 Ringelem. & LIB-Soft inkompatibel', False),
    'Ring 6 Störung: Übertragungspegel': ('Ring 6 Störung: Übertragungspegel', False),
    'Ring 7 Adresse #0 vorhanden': ('Ring 7 Adresse #0 vorhanden', False),
    'Ring 7 Kurzschluß': ('Ring 7 Kurzschluß', False),
    'Ring 7 Ringelem. & LIB-Soft inkompatibel': ('Ring 7 Ringelem. & LIB-Soft inkompatibel', False),
    'Ring 7 Störung: Übertragungspegel': ('Ring 7 Störung: Übertragungspegel', False),
    'Ring 8 Adresse #0 vorhanden': ('Ring 8 Adresse #0 vorhanden', False),
    'Ring 8 Kurzschluß': ('Ring 8 Kurzschluß', False),
    'Ring 8 Ringelem. & LIB-Soft inkompatibel': ('Ring 8 Ringelem. & LIB-Soft inkompatibel', False),
    'Ring 8 Störung: Übertragungspegel': ('Ring 8 Störung: Übertragungspegel', False),
    'Ringelem. & LIB-Soft inkompatibel': ('Ringelem. & LIB-Soft inkompatibel', False),
    'Sammelfeuerrelais abgeschaltet': ('Sammelfeuerrelais abgeschaltet', False),
    'Sammelfeuerrelais eingeschaltet': ('Sammelfeuerrelais eingeschaltet', False),
    'Sammelstörungsrelais abgeschaltet': ('Sammelstörungsrelais abgeschaltet', False),
    'Sammelstörungsrelais eingeschaltet': ('Sammelstörungsrelais eingeschaltet', False),
    'Schnittst.-Platine entfernt im Betrieb': ('Schnittst.-Platine entfernt im Betrieb', False),
    'Schnittstelle Löschen AB': ('Schnittstelle Löschen AB', False),
    'Schnittstelle Löschen AN': ('Schnittstelle Löschen AN', False),
    'STEUERMATRIX: EINTRAG AUFGEHOBEN': ('Steuermatrix: Eintrag aufgehoben', False),
    'STEUERMATRIX: EINTRAG HINZUGEFÜGT': ('Steuermatrix: Eintrag hinzugefügt', False),
    'STEUERVERKNÜPFUNG: GRUPPE AUFGEHOBEN': ('Steuerverknüpfung: Gruppe aufgehoben', False),
    'STEUERVERKNÜPFUNG: GRUPPE HINZUGEFÜGT': ('Steuerverknüpfung: Gruppe hinzugefügt', False),
    'Störung Akku': ('Akkustoerung', False),
    'Störung Ausgang Aux. 1': ('Störung Ausgang Aux. 1', False),
    'Störung Ausgang Aux. 2': ('Störung Ausgang Aux. 2', False),
    'Störung Leitung Löschanlage' : ('Störung Leitung Löschanlage', False),
    'Störung Leitung': ('Störung Leitung', False),
    'Störung Löschanlage': ('Störung Löschanlage', False),
    'Störung Netzteil: AUX-Spannung zu hoch': ('Störung Netzteil: AUX-Spannung zu hoch', False),
    'Störung Ringleitungstreibermodul': ('Störung Ringleitungstreibermodul', True, 'parsing_stage4'),
    'Störung Steuer-Element': ('Störung Steuer-Element', True, 'parsing_stage4'),
    'Störung Übertragungsweg zum Netzteil': ('Störung Übertragungsweg zum Netzteil', False),
    'STÖRUNG, GRUPPE': ('Störung Gruppe', False),
    'Störung: Akustik 1': ('Störung Akustik 1', False),
    'Störung: Akustik 2': ('Störung Akustik 2', False),
    'Störung: Akustik 3': ('Störung Akustik 3', False),
    'Störung: Akustik 4': ('Störung Akustik 4', False),
    'Störung: Drucker': ('Störung Drucker', False),
    'Störung: Hardware Baseboard/Expansion': ('Störung Hardware Baseboard/Expansion', False),
    'Störung: Hardware CPU/Display': ('Störung Hardware CPU/Display', False),
    'Störung: Netzversorgung/PSU': ('Störung Netzversorgung/PSU', False),
    'Störung: Notstromversorgung': ('Störung Notstromversorgung', False),
    'Störung: ÜE-Ausgang 1': ('Störung: ÜE-Ausgang 1', False),
    'Störung: ÜE-Ausgang 2': ('Störung: ÜE-Ausgang 2', False),
    'Störung: ÜE-Ausgang 3': ('Störung: ÜE-Ausgang 3', False),
    'Störung: ÜE-Ausgang 4': ('Störung: ÜE-Ausgang 4', False),
    'Störungssteuerung Element': ('Störungssteuerung Element', True, 'parsing_stage4'),
    'System im Nacht-Betrieb': ('System im Nacht-Betrieb', False),
    'System im Tag-Betrieb': ('System im Tag-Betrieb', False),
    'SYSTEM-STÖRUNG 1 - Ring 1 LIB-CPU Störung': ('System-Störung 1: Ring 1 LIB-CPU Störung', False),
    'SYSTEM-STÖRUNG 1 - Ring 2 LIB-CPU Störung': ('System-Störung 1: Ring 2 LIB-CPU Störung', False),
    'SYSTEM-STÖRUNG 1 - Ring 3 LIB-CPU Störung': ('System-Störung 1: Ring 3 LIB-CPU Störung', False),
    'SYSTEM-STÖRUNG 1 - Ring 4 LIB-CPU Störung': ('System-Störung 1: Ring 4 LIB-CPU Störung', False),
    'SYSTEM-STÖRUNG 1 - Ring 5 LIB-CPU Störung': ('System-Störung 1: Ring 5 LIB-CPU Störung', False),
    'SYSTEM-STÖRUNG 1 - Ring 6 LIB-CPU Störung': ('System-Störung 1: Ring 6 LIB-CPU Störung', False),
    'SYSTEM-STÖRUNG 1 - Ring 7 LIB-CPU Störung': ('System-Störung 1: Ring 7 LIB-CPU Störung', False),
    'SYSTEM-STÖRUNG 1 - Ring 8 LIB-CPU Störung': ('System-Störung 1: Ring 8 LIB-CPU Störung', False),
    'SYSTEM-STÖRUNG 40 - Störung: CPU.Watchdog war aktiv': ('System-Störung 40: Störung: CPU.Watchdog war aktiv', False),
    'SYSTEM-STÖRUNG 46 - Fehler: Software': ('System-Störung 46: Fehler Software', False),
    'SYSTEM-STÖRUNG 66 - Störung Überwachung Prozessortakt': ('System-Störung 66: Überwachung Prozessortakt', False),
    'SYSTEM-STÖRUNG 79 - Ring 3/4 Störung E-LIB oder nicht vorhanden': ('System--STÖRUNG 79 - Ring 3/4 Störung E-LIB oder nicht vorhanden', False),
    'SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler': ('System-Störung 105: ID²net Laufzeitfehler', False),
    'SYSTEM-UHR EINGESTELLT': ('Uhr gestellt', False),
    'TA-AN': ('TA an', True, 'parsing_stage4'),
    'TA-AUS': ('TA aus', True, 'parsing_stage4'),
    'Taste blockiert': ('Taste blockiert', False),
    'TEILAUSFALL RING': ('Teilausfall Ring', False),
    'TEST aktiviert: AE-Akustik': ('Test aktiviert: Akustik', False),
    'TEST aktiviert: Modul': ('Test aktiviert: Modul', True, 'parsing_stage4'),
    'TEST aktiviert: Relais': ('Test aktiviert: Relais', False),
    'TEST aktiviert: ÜE': ('Test aktiviert: ÜE', False),
    'Test gesamte Alarmgeber, Ring': ('Test gesamte Alarmgeber Ring', False),
    'TEST: FEUERALARM': ('Test: Feuer', True, 'parsing_stage4'),
    'TEST: GRUPPE': ('Test: Gruppe', False),
    'Tiefentladeschutz aktiviert': ('Tiefentladeschutz aktiviert', False),
    'UNTERBRECHUNG: RING': ('Unterbrechung Ring', False),
    'Verzögerung AB': ('Verzögerung AB', False),
    'VORALARM': ('VORALARM', True, 'parsing_stage4'),
    'WARTUNG': ('Wartung Melder', True, 'parsing_stage4'),
    'Wieder Vorhanden': ('Element wieder vorhanden', True, 'parsing_stage4'),
    'ZENTRALE ZURÜCKSETZEN (FBF)': ('Reset (FBF)', False),
    'ZENTRALE ZURÜCKSETZEN': ('Reset', False),
    'Zugriffsebene': ('Zugriffsebene', False),
    'ÄNDERUNGEN GESPEICHERT': ('Änderungen gespeichert', False),
    'ÄNDERUNGEN VERWORFEN': ('Änderungen verworfen', False),
    'Übertragungsfehler: Ring-Element': ('Übertragungsfehler', True, 'parsing_stage4'),
    'ÜBERTRAGUNGSSTÖRUNG': ('Fernbedienfeld Übertragungsstörung', False),
    'ÜE AB (FBF)': ('ÜE ab (FBF)', False),
    'ÜE AB': ('ÜE ab', False),
    'ÜE AN (FBF)': ('ÜE an (FBF)', False),
    'ÜE AN': ('ÜE an', False),
    'ÜE ausgelöst beendet': ('ÜE ausgelöst beendet', False),
    'ÜE ausgelöst': ('ÜE ausgelöst', False),
    'ÜE Prüfen (FBF)': ('ÜE Prüfen (FBF)', False),
}

SEPARATOR = (
    '---------------------------------------'
    '---------------------------------------'
)

NW_TYPE_SINGLE = 0
NW_TYPE_HZUZ = 1
NW_TYPE_ID2 = 2
NETWORK_TYPES = {
    NW_TYPE_SINGLE: 'Einzelzentrale',
    NW_TYPE_HZUZ: 'HZ/UZ-Netzwerk',
    NW_TYPE_ID2: 'ID²-Netzwerk'
}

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

PATTERN = (
    # pattern 0: erste Zeile
    re.compile(
        r'(?P<LogNr>[0-9]*?):\s*(?P<Wochentag>...)\s*'
        r'(?P<Datum>[0-9]{2}-...-[0-9]{2})\s*'
        r'(?P<Uhrzeit>[0-9]{2}:[0-9]{2}:[0-9]{2}):\s*'
        r'(((?P<ValueEvent>\D*) (?P<Value>\d+)%?)|(?P<Event>\D*))?'
    ),
    # pattern 1: 2.Zeile: MG/EM
    re.compile(
        r'\s*((?P<Node>\D*?)\s((?P<NodeNr>\d*)\s)?(?P<NodeText>.*?):\s*)'
        r'?('
        r'('
        r'R(?P<Loop>\d*)\s*(?P<HWTyp>(Meld\.)|(Mod\.))\s*(?P<Adr>\d*)'
        r'((?P<sep> - Gruppe)\s*(?P<MG>\d*).(?P<EM>\d*)(.-.)?)?\s*(?P<Typ>.*))'
        r'|((?P<Grp>Gruppe )?(?(Grp)'
        r'(?P<MeG>\d*)|'
        r')\s*(?P<GrpEvent>.*?)(\s(?P<Object>\d+))?$))',
        re.IGNORECASE
    ),
    # pattern 2: 3.Zeile: Gruppentext
    re.compile(r'Grup.:(?P<MGText>.*)\s*'),
    # pattern 3: 3. o. 4. Zeile: Gruppentext oder Meldertext & Messwert
    re.compile(
        r'(?P<Ort>Ort: )?(?(Ort)(?P<EMText>.*)(?= Messw\.:|(?<!%)$))'
        r'((?P<MW>(\A| )Messw\.:\s*)(?P<MW2>\d*)%)?'
    ),
    # pattern 4: MG, EM etc aus Ausdruck extrahieren
    re.compile(
        r'.*R(?P<Ring>.*) M.* (?P<Adr>\d*) - Gruppe (?P<MG>\d*)/(?P<EM>\d*)'
        r' - (?P<Typ>\S*)\s*(Ort:\s*(?P<EMText>.*?)\s*)?'
        r'MW.:\s*(?P<MW>[0-9]*)%.*$'
    ),
    # pattern 5: MG, EM etc aus Ausdruck extrahieren
    re.compile(
        r'.*R(?P<Ring>.*) M.* (?P<Adr>\d*) - Gruppe '
        r'(?P<MG>\d*)/(?P<EM>\d*) - (?P<Typ>\S*)\s*'
    ),
    # pattern 6: MW bei Ausdruck in zweiter Kopfzeile
    re.compile(r'Messwert.*?\s*(?P<MW>\d*)%'),
)


# def wxTime2String(wxtime):
#     return ("{0:02}:{1:02}:{2:02}.{3:03}".format(
#         wxtime.GetHour(),
#         wxtime.GetMinute(),
#         wxtime.GetSecond(),
#         wxtime.GetMillisecond()
#     ))


# def sortByTime(value1, value2):
#     a = wxTime2String(value1)
#     b = wxTime2String(value2)
#     return (a > b) - (a < b)


class Common:
    def __str__(self):
        return 'NF 300-5000'

    def __repr__(self):
        return 'Notifier NF300 - NF5000'


class Parser(Common, ParserBase):
    @logger.log_it
    def __init__(self, event_queue, cmd_pipe):
        ParserBase.__init__(self, event_queue, cmd_pipe)
        self.buffer = ''
        self.evententry = None
        self.printout_items = []
        self.parse = self.parsing_stage1
        self.printout_mw = None
        self.special = False
        self.specialend = False
        self.reset_parser()

        self.addinfo = {
            '%': '',
            'X': 'Keine Antwort vom Element',
            'A': 'Element ist abgeschaltet'
        }

    @logger.log_it
    def reset_parser(self, dummy=None):
        """
        Set some defaults for parsing.
        Needs to be called on start and when a new event begins
        """
        self.evententry = dict(raw_event=list())
        self.parse = self.parsing_stage1

    @logger.log_it
    def parse_line(self, eventstring):
        """
        Parse a received line. Depending of the stage of parsing,
        the corresponding method will be called (stored in self.parse)
        """
        eventstring = eventstring.strip()
        eventstring = self.remove_control_chars(eventstring)
        if not eventstring:
            self.post_new_entry(dict(raw_event=('',)))
            return
        logger.debug(f'self.parse = {self.parse.__name__}')
        self.evententry['raw_event'].append(eventstring)
        self.parse(eventstring.strip())

    @logger.log_it
    def parsing_stage1(self, inputstr):
        if inputstr.startswith('***    VDU-'):
            self.parse = self.vdu_menu
        elif inputstr.startswith('->'):
            self.parse = self.parsing_stage1
            if inputstr[2:].strip():
                self.parsing_stage1(inputstr[2:].strip())
        elif (
            inputstr.startswith('NOTIFIER NF3000          Version')
            or inputstr.startswith('3 = Ringelement:')
            or inputstr.startswith('7 = Zugriff auf Systemebene')
        ):
            self.reset_parser()
            return
        else:
            mtch = PATTERN[0].match(inputstr)
            if mtch:
                logger.debug(
                    f'parsing_stage1: match pattern 0: '
                    f'{repr(mtch.groupdict())}'
                )
                self.evententry.update(mtch.groupdict())
                self.parsing_stage2(inputstr)
            else:
                self.post_app_msg(
                    f'parsing_stage1: RegEx pattern 0 passt nicht: '
                    f'{repr(inputstr)}'
                )
                self.reset_parser()
                return

    @logger.log_it
    def parsing_stage2(self, inputstr):
        event = self.evententry['Event'] or self.evententry['ValueEvent']
        if event:
            try:
                self.evententry['Event'] = DEVICE_EVENTS[event][0]
            except KeyError:
                self.post_app_msg(
                    f'Unbekannte Meldung: {repr(event)} ||| {repr(inputstr)}'
                )
            else:
                if self.evententry['ValueEvent']:
                    if event.startswith('AUSDRUCK:'):
                        self.evententry['MW'] = self.printout_mw = \
                            self.evententry['Value']
                        self.evententry['ValueEvent'] = \
                            f'Ausdruck: Meßwerte über ' \
                            f'{self.evententry["Value"]}%%'
                    elif event.startswith('TEST aktiviert: AE-Akustik'):
                        self.evententry['MG'] = 'intern'
                        self.evententry['EM'] = \
                            f'AE {self.evententry.pop("Value")}'
                        self.evententry['Typ'] = 'Akustik'
                    else:
                        self.evententry['MG'] = self.evententry.pop('Value')
                else:
                    self.evententry.pop('ValueEvent')

                if DEVICE_EVENTS[event][1]:
                    self.parse = self.next_stage(event)
                else:
                    self.post_event()
        else:
            self.evententry.pop('ValueEvent')
            self.parse = self.parsing_stage3

    @logger.log_it
    def parsing_stage3(self, inputstr):
        try:
            self.evententry['Event'] = DEVICE_EVENTS[inputstr][0]
        except KeyError:
            self.parsing_stage4(inputstr)
        else:
            if DEVICE_EVENTS[inputstr][1]:
                self.parse = self.next_stage(inputstr)
            else:
                self.post_event()

    @logger.log_it
    def parsing_stage4(self, inputstr):
        # TODO: Wenn in der zweiten Zeile nicht das erwartete ist,
        #       nochmal auf Zeile 1 prüfen.
        mtch = PATTERN[1].match(inputstr)
        if mtch:
            logger.debug(
                f'parsing_stage4: match pattern 1: {repr(mtch.groupdict())}'
            )
            self.evententry.update(mtch.groupdict())
            event = self.evententry['GrpEvent']
            if event:
                try:
                    self.evententry['Event'] = DEVICE_EVENTS[event][0]
                except KeyError:
                    if inputstr:
                        self.parsing_stage1(inputstr)
                else:
                    if self.evententry['MeG']:
                        self.evententry['MG'] = self.evententry['MeG']

                    if self.evententry['Object']:
                        if 'Akustik' in event:
                            self.evententry['MG'] = 'intern'
                            self.evententry['EM'] =\
                                f'AE {self.evententry.pop("Object")}'
                            self.evententry['Typ'] = 'Akustik'
                        elif 'Kanal' in event:
                            self.evententry['MG'] = \
                                f'Kanal {self.evententry.pop("Object")}'
                            self.evententry['Typ'] = 'ID²net'
                            if self.evententry['NodeNr']:
                                self.evententry['EM'] = \
                                    f'Node {self.evententry["NodeNr"]}'

                    if DEVICE_EVENTS[event][1]:
                        self.parse = self.next_stage(event)
                    else:
                        self.post_event()
            else:
                self.parse = self.parsing_stage6
        else:
            self.post_app_msg(
                f'parsing_stage4: RegEx pattern 1 passt nicht: '
                f'{repr(inputstr)}'
            )

    @logger.log_it
    def parsing_stage5(self, inputstr):
        mtch = PATTERN[1].match(inputstr)
        if mtch:
            logger.debug(
                f'parsing_stage5: match pattern 1: '
                f'{repr(mtch.groupdict())}'
            )
            self.evententry.update(mtch.groupdict())
        else:
            self.post_app_msg(
                f'parsing_stage5: RegEx pattern 1 passt nicht: '
                f'{repr(inputstr)}'
            )
        self.post_event()

    @logger.log_it
    def parsing_stage6(self, inputstr):
        mtch = PATTERN[0].match(inputstr)
        if mtch:
            logger.debug(
                'parsing_stage6: match pattern 0: {repr(mtch.groupdict())}'
            )
            self.evententry.update(mtch.groupdict())
            self.post_event()
            if inputstr:
                self.parsing_stage1(inputstr)
            return

        mtch = PATTERN[2].match(inputstr)
        if mtch:
            logger.debug(
                f'parsing_stage6: match pattern 2: {repr(mtch.groupdict())}'
            )
            self.evententry.update(mtch.groupdict())
            self.parse = self.parsing_stage7
        else:
            self.parsing_stage7(inputstr)

    @logger.log_it
    def parsing_stage7(self, inputstr):
        mtch = PATTERN[3].match(inputstr)
        if mtch:
            logger.debug(
                'parsing_stage7: match pattern 3: {repr(mtch.groupdict())}'
            )
            self.evententry.update(mtch.groupdict())
            if 'MW2' in self.evententry:
                self.evententry['MW'] = self.evententry.pop('MW2')
            self.post_event()
        else:
            self.post_app_msg(
                f'parsing_stage7: RegEx pattern 3 passt nicht: '
                f'{repr(inputstr)}'
            )

    @logger.log_it
    def parsing_printout(self, inputstr):
        if inputstr != SEPARATOR:
            self.parse = self.parsing_printout
            mtch = PATTERN[6].match(inputstr)
            if mtch:
                self.printout_mw = mtch.group('MW')
                self.evententry['MW'] = self.printout_mw
            return
        self.parse = self.parse_printout
        self.special = True
        self.specialend = False
        self.buffer = ''
        self.printout_items = []
        self.post_printout_event('** Ausdruck begonnen **')

    @logger.log_it
    def clear_printout_entry(self):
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
        self.evententry['MW'] = self.printout_mw
        self.printout_mw = None

    @logger.log_it
    def parse_printout(self, inputstr):
        if inputstr in (
            '** AUSDRUCK: ABGEBROCHEN **', '** Ausdruck abgebrochen **'
        ):
            self.clear_printout_entry()
            self.post_printout_event('AUSDRUCK ABGEBROCHEN')
        elif inputstr[:11] in ["Achtung: 'X", "Gespeichert"]:
            pass
        elif inputstr == SEPARATOR and self.special:
            logger.info(f'AusdruckAuswertung Ende: {repr(self.evententry)}')
            self.clear_printout_entry()
            self.post_printout_event('** Ausdruck beendet **')
            if self.printout_items:
                self.cmd_pipe.send(
                    ('do_device_cmd', 'on_printout', self.printout_items)
                )
            self.reset_parser()
        else:
            if (
                'Steuerverknüpfungen' in self.evententry.get('Event', '')
                or 'Netzwerk-Konfig' in self.evententry.get('Event', '')
            ):
                self.post_printout_event(inputstr)
            else:
                self.extract_printout_infos(inputstr)

    @logger.log_it
    def extract_printout_infos(self, inputstr):
        if inputstr.strip()[-1] not in ['%', 'A', 'X']:
            logger.debug('AusdruckAuswertung: Zeile nicht vollständig')
            self.buffer = inputstr
        else:
            if self.buffer:
                inputstr = self.buffer + inputstr
                self.buffer = ''
            # MG, EM etc aus Ausdruck extrahieren
            logger.debug(
                f'AusdruckAuswertung: MG/EM extract from: {repr(inputstr)}'
            )
            mtch = PATTERN[4].match(inputstr)
            if mtch:
                logger.debug(
                    f'AusdruckAuswertung: MG/EM: {repr(mtch.groupdict())}'
                )
                item = mtch.groupdict()
                for k, v in item.items():
                    if v is None:
                        item[k] = ''
                self.printout_items.append(item)

                self.evententry.update(mtch.groupdict())
                self.post_printout_event(self.addinfo[inputstr[-1]])

    @logger.log_it
    def post_printout_event(self, info=''):
        if not self.evententry.get('MG', None):
            return
        self.prepare_evententry()

        # TODO: Zeit anpassen für Ausdruck (jeder + 1ms)
        # t = wx.DateTime(self.evententry['Uhrzeit'])
        # t.SetMillisecond(t.GetMillisecond() + 1)
        # self.evententry['Uhrzeit'] = t

        new_entry = self.evententry.copy()
        new_entry['Info'] = info
        self.post_new_entry(new_entry)
        self.evententry['raw_event'] = list()

    @logger.log_it
    def vdu_menu(self, inputstr):
        logger.debug(f'VDU_Menu({repr(inputstr)})')
        # VDU-Menü... <- folgende Zeilen überspringen
        if inputstr.startswith('->'):
            self.reset_parser()
            if inputstr[2:].strip():
                self.parsing_stage1(inputstr[2:].strip())

    @logger.log_it
    def post_event(self):
        self.prepare_evententry()
        self.post_new_entry(self.evententry)
        self.reset_parser()

    @logger.log_it
    def prepare_evententry(self):
        try:
            self.evententry['MG'] = self.evententry.get('MG').lstrip('0')
        except AttributeError:
            self.evententry['MG'] = ''

        for k, v in self.evententry.items():
            if v is None:
                self.evententry[k] = ''

        # Datums-Anzeigeformat anpassen
        # TODO: move str to wxDateTime converting to main (on_new_entry)
        # if isinstance(self.evententry['Datum'], str):
        #     self.datestring_to_wx_date()
        # if isinstance(self.evententry['Uhrzeit'], str):
        #     self.timestring_to_wx_date()

    @logger.log_it_with_return
    def next_stage(self, event):
        return getattr(self, DEVICE_EVENTS[event][2], self.reset_parser)


class Device(Common, DeviceBase):
    def post_init(self):
        self.has_fill_service = True
        # self.has_reviewer_report = True
        # self.has_seriell_support = True
        # self.can_create_servicefile = True
        self.options_panel = OptionsPanel
        self.parser = Parser

        # Daten die aus dem Ereignisspeicher ausgelesen werden können
        # TODO: default Zuordnungen
        self.extra_info_items = collections.OrderedDict({
            # Spaltenkey: Bezeichnung
            'Typ': 'Meldertyp',
            'EMText': 'Meldertext',
            'MGText': 'Meldergruppentext',
        })

        # Liste der Spalten
        self.columns = COLUMNS

        # self.loglistEventFilterColumn = 4

        # TODO: default_service_filter
        # self.default_service_filter = [
        #     'FEUER abgeschalteter Melder',
        #     'FEUER',
        #     'Test-Feuer',
        #     'THERMO-ALARM',
        #     'Voralarm abgeschalteter Melder',
        #     'VORALARM',
        # ]

        self.event_list = sorted(
            [v[0] for v in DEVICE_EVENTS.values()],
            key=locale.strxfrm
        )

    # def enable(self):
    #     super().enable()
    #     btn = wx.FindWindowById(id=ids.ID_NEW_SHEET)

    @staticmethod
    def get_new_sheet_popup(tb):
        bmp = get_bitmap('empty.png')
        return [
            tb.AddSeparator(),
            tb.AddSimpleTool(
                tool_id=ids.ID_NEW_SHEET_DEVICE,
                label='Neue Tabelle/Blatt von Anlage',
                bitmap=bmp,
                short_help_string='Neue Tabelle/Blatt von Anlage',
                kind=aui.ITEM_NORMAL
            )
        ]

    def do_new_sheet_popup(self, rc):
        if rc == ids.ID_NEW_SHEET_DEVICE:
            wx.CallAfter(self.do_new_sheet)

    @logger.log_it_with_return
    def get_device_menu(self):
        mnu = wx.Menu()
        mnu.Append(
            id=ids.ID_NEW_SHEET_DEVICE,
            item='Wartungstabelle aus Anlagenprogrammierung erstellen'
        )
        mnu.Bind(wx.EVT_MENU, self.on_new_sheet, id=ids.ID_NEW_SHEET_DEVICE)
        mnu.Append(
            id=wx.ID_ANY,
            item='Gruppenübersicht aus Anlagenprogrammierung erstellen'
        )
        mnu.Append(
            id=wx.ID_ANY,
            item='Statistik aus Anlagenprogrammierung erstellen'
        )
        return mnu

    def on_new_sheet(self, event):
        event.Skip()
        wx.CallAfter(self.do_new_sheet)

    def do_new_sheet(self):
        xl = self.xlbook
        new = not xl.IsLoaded()
        if new:
            self.config.last_servicefile = ''
            xl.CreateBook()
        done = self.create_servicefile()
        if new and not done:
            xl.CloseBook()
        xl.Refresh()
        if done:
            xl.find_and_set_default_sheet()

    def create_servicefile(self):
        xl = self.xlbook
        wildcard = "NF300-5000 Konfiguration (*.mdb)|*.mdb"
        dlg = wx.FileDialog(
            parent=None,
            message="NF-Konfigurationsdatei auswählen...",
            wildcard=wildcard,
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
        )
        if dlg.ShowModal() != wx.ID_OK:
            if xl.IsFrozen():
                xl.Thaw()
            return False
        database = dlg.GetPath()
        dlg.Destroy()

        xl.Freeze()
        sheets = self._db_get_elements(database)
        if not sheets or sheets == wx.ID_CANCEL:
            if xl.IsFrozen():
                xl.Thaw()
            return False
        elif sheets == wx.NOT_FOUND:
            dlg = wx.MessageDialog(
                parent=None,
                message='Die Datei enthält keine Anlagendaten '
                        'oder ist defekt.',
                caption='Fehler',
                style=wx.OK | wx.ICON_EXCLAMATION
            )
            dlg.ShowModal()
            if xl.IsFrozen():
                xl.Thaw()
            return False
        self.fill_servicefile_from_db(sheets)
        if xl.IsFrozen():
            xl.Thaw()
        return True

    def fill_servicefile_from_db(self, sheets):
        xl = self.xlbook
        for label in sheets:
            sheet = sheets[label]
            xl.AddSheet(label, len(sheet[0]) + 1, 15)
            row = 1
            year = wx.DateTime.GetCurrentYear()
            xl.SetCellValueAs(0, 0, 'MG')
            xl.SetCellValueAs(0, 1, 'EM')
            xl.SetCellValueAs(0, 2, 'Untergruppe')
            xl.SetCellValueAs(0, 3, 'Typ')
            xl.SetCellValueAs(0, 4, 'Ring')
            xl.SetCellValueAs(0, 5, 'Adresse')
            xl.SetCellValueAs(0, 6, 'Gruppentext')
            xl.SetCellValueAs(0, 7, 'Meldertext')
            xl.SetCellValueAs(0, 8, '1.Q %d' % year)
            xl.SetCellValueAs(0, 9, '2.Q %d' % year)
            xl.SetCellValueAs(0, 10, '3.Q %d' % year)
            xl.SetCellValueAs(0, 11, '4.Q %d' % year)
            xl.SetColAlignment(0, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            xl.SetColAlignment(1, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            xl.SetColAlignment(2, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            xl.SetColAlignment(3, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            xl.SetColAlignment(4, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            xl.SetColAlignment(5, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            xl.SetColAlignment(8, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            xl.SetColAlignment(9, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            xl.SetColAlignment(10, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            xl.SetColAlignment(11, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            for item in sheet[0]:
                xl.SetCellValueAs(row, 0, item[0])  # MG
                xl.SetCellValueAs(row, 1, item[1])  # EM
                xl.SetCellValueAs(row, 2, item[2])  # Untergruppe
                xl.SetCellValueAs(row, 3, item[3])  # Typ
                xl.SetCellValueAs(row, 4, item[4])  # Ring
                xl.SetCellValueAs(row, 5, item[5])  # Adresse
                try:
                    xl.SetCellValueAs(row, 6, sheet[1][item[0]])  # Gruppentext
                except KeyError:
                    # kein Gruppentext
                    pass
                try:
                    xl.SetCellValueAs(row, 7, item[6])  # Meldertext
                except KeyError:
                    # kein Meldertext
                    pass
                row += 1
            xl.AutoSizeColumns()

    def prepare_for_loglist(self, item):
        if 'Datum' in item:
            item['Datum'] = self.datestring_to_wx_date(item['Datum'])
        if 'Uhrzeit' in item:
            item['Uhrzeit'] = self.timestring_to_wx_date(item['Uhrzeit'])
        return item

    def _db_get_elements(self, database):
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
                f'Keine Versionsinfo in Programmierdatei {repr(database)}'
            )
        else:
            dbver = tbl_panel_header.fetchone()
            if dbver.DbVersion != '1.1':
                dlg = wx.MessageDialog(
                    parent=None,
                    message='Die Funktion wurde mit dieser Version der '
                            'Datenbank nicht geprüft. Es könnte zu '
                            'Fehlfunktionen kommen.\n'
                            'Dennoch fortfahren?',
                    style=wx.OK | wx.CANCEL | wx.ICON_INFORMATION
                )
                rc = dlg.ShowModal()
                if rc == wx.ID_CANCEL:
                    return rc

        # Informationen über Anlagen holen
        sql = 'SELECT PanelId, Description, NetworkType, ' \
              'UseNetworkZones FROM tblPanelHeader'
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
            panels, one_sheet = self._db_panel_multiple_choice_dialog(
                conn, panel_headers)

            if panels == wx.ID_CANCEL or not panels:
                # close the cursor and connection
                tbl_panel_header.close()
                conn.close()
                del conn
                return wx.ID_CANCEL

            sheet_label = panels[0]['Bezeichnung']
            for panel in panels:
                elements, zones = self._db_get_elements_from_panel(
                    tbl_panel_header,
                    panel['PanelId'],
                    panel['NetworkType'],
                    panel['UseNetworkZones']
                )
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
            elements, zones = self._db_get_elements_from_panel(
                tbl_panel_header,
                panel_headers.PanelId,
                panel_headers.NetworkType,
                panel_headers.UseNetworkZones
            )
            sheets.update({panel_headers.Description: [elements, zones]})

        # close the cursor and connection
        tbl_panel_header.close()
        conn.close()
        del conn
        logger.debug('All elements read.')
        return sheets

    @staticmethod
    def _db_get_elements_from_panel(cur, panel_nr, nwType, network_zones):
        # Melder/-gruppen auslesen
        if network_zones:
            sql = 'SELECT * FROM tblDevices WHERE PanelId=%d ' \
                  'AND NetworkType=%d ORDER BY NetworkZoneNum, ' \
                  'ZoneRefNum' % (panel_nr, nwType)
        else:
            sql = 'SELECT * FROM tblDevices WHERE PanelId=%d ' \
                  'AND NetworkType=%d ORDER BY InternalZoneNum, ' \
                  'DeviceID' % (panel_nr, nwType)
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
            elements.append(
                (
                    mg, em, dev.CellNumber,
                    dev.PhysicalDevType, ring,
                    adr, dev.Description
                )
            )

        if network_zones:
            sql = 'SELECT Description, NetworkZoneID FROM ' \
                  'tblZoneReference WHERE PanelId=%d AND NetworkType=%d ' \
                  'ORDER BY NetworkZoneId' % (panel_nr, nwType)
        else:
            sql = 'SELECT Description, LocalZoneID FROM ' \
                  'tblZoneReference WHERE PanelId=%d AND NetworkType=%d ' \
                  'ORDER BY LocalZoneID' % (panel_nr, nwType)

        cur.execute(sql)
        all_mg = cur.fetchall()
        zones = {}
        for mg in all_mg:
            txt = mg.Description if mg.Description else ''
            nr = mg.NetworkZoneID if network_zones else mg.LocalZoneID
            # MG: Gruppentext
            zones.update({nr: txt})

        return elements, zones

    @staticmethod
    def _db_panel_multiple_choice_dialog(conn, panel_headers):
        tbl_net_settings = conn.cursor()
        panels = []
        for panel in panel_headers:
            sql = 'SELECT StationName, Address FROM ' \
                  'tblNetworkSetting WHERE PanelId=%d AND ' \
                  'NetworkType=%d' % (panel.PanelId, panel.NetworkType)
            tbl_net_settings.execute(sql)
            net_settings = tbl_net_settings.fetchall()
            if tbl_net_settings.rowcount > 1 and panel.NetworkType == 1:
                sql = 'SELECT StationName, Address FROM tblNetworkSetting ' \
                      'WHERE PanelId=%d AND NetworkType=%d ' \
                      'AND Address=0' % (panel.PanelId, panel.NetworkType)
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
            ['Bezeichnung', ULC_FORMAT_LEFT],
            ['Netzwerk-Typ', ULC_FORMAT_LEFT],
            ['Bezeichnung im Netzwerk', ULC_FORMAT_LEFT],
            ['Adresse', ULC_FORMAT_CENTER],
            ['PanelId', ULC_FORMAT_CENTER],
        ]
        dlg = PanelsDialog(
            None,
            columns,
            panels,
            title='ATLogger',
            message='In der Datenbank sind mehrere Anlagen vorhanden.'
                    '\nWählen sie eine oder mehrere aus.'
        )
        rc = dlg.ShowModal()
        if rc == wx.ID_OK:
            return dlg.get_checked(), dlg.get_value()
        else:
            return wx.ID_CANCEL, False

    @staticmethod
    def timestring_to_wx_date(timestr):
        t = wx.DateTime()
        try:
            t.ParseTime(timestr)
        except TypeError:
            pass
        return t

    def datestring_to_wx_date(self, datestr):
        try:
            d, m, y = datestr.split('-')
        except (KeyError, ValueError):
            return wx.DateTime()
        else:
            y = int(y)
            cy = wx.DateTime.GetCurrentYear()
            cy2 = int(str(cy)[2:4])
            if y > cy2:
                y += 1900
            else:
                y += 2000
            return wx.DateTime.FromDMY(int(d), self.monthnames.index(m), y)

    def on_printout(self, items):
        if not self.config.device_cfg[self.__str__()].get(
            'extract_from_printout', False
        ):
            return
        if len(items) == 0:
            return
        # aname = wx.GetApp().GetAppName()
        dlg = MGListDialog(
            None,
            'Sollen die ausgedruckten Melder in die Tabelle übernommen'
            ' werden?\n(Ist keine Tabelle geladen, wird eine erstellt.)',
            f'{__app__} {wx.Now()}',
            msg2=items,
        )
        dlg.items = items
        dlg.Bind(wx.EVT_BUTTON, self.add_items_from_printout)
        dlg.Show()

    def add_items_from_printout(self, event):
        dlg = event.GetEventObject().GetTopLevelParent()
        items = dlg.items[:]
        wxid = event.GetId()
        dlg.Destroy()
        if wxid == wx.ID_CANCEL:
            return

        sb = self.toplevel.GetStatusBar()
        sb.PushStatusText("Wartungstabelle ergänzen...")

        xlgrid = self.toplevel.FindWindowById(ids.ID_XLBOOK)
        if not xlgrid.IsLoaded():
            xlgrid.new_service_file(
                os.path.join(get_data_dir(), 'Template.xls')
            )
            xlgrid.find_and_set_default_service_sheet()
        sheetxl = xlgrid.get_default_page()
        if not sheetxl:
            xlgrid.ImportSheet(
                os.path.join(get_data_dir(), 'Template.xls')
            )
            xlgrid.find_and_set_default_service_sheet()
        sheetxl = xlgrid.get_default_page()

        extra_items = self.get_extra_items(xlgrid)
        xlgrid.Freeze()
        for entry in items:
            mg, em = self.mg_em_from_entry(entry)
            try:
                xlgrid.find_cell(mg, em)
            except (XlMgNotFound, XlEmNotFound):
                row = xlgrid.find_best_row(mg, em)
                sheetxl.InsertRows(row, 1)
                xlgrid.update_item(row, mg, em, None, entry, extra_items)
        xlgrid.Thaw()
        sb.PopStatusText()


class OptionsPanel(wx.Panel):
    def __init__(self, parent, config):
        super().__init__(parent)

        self.chk = wx.CheckBox(
            parent=self,
            label='Daten von Ausdruck benutzen, um Tabelle zu '
                  'erstellen/ergänzen'
        )
        self.chk.SetValue(config.get('extract_from_printout', False))
        szr = wx.BoxSizer(wx.HORIZONTAL)
        szr.Add(self.chk, 0, wx.ALL, 15)
        self.SetSizer(szr)

    def get_config(self):
        return dict(extract_from_printout=self.chk.IsChecked())


class PanelsDialog(UltimateCheckListDialog):
    def __init__(
        self,
        parent,
        columns,
        choices,
        id=wx.ID_ANY,
        message='',
        title='',
        pos=wx.DefaultPosition,
        size=wx.DefaultSize,
        style=wx.DEFAULT_DIALOG_STYLE,
        name=wx.DialogNameStr
    ):
        super().__init__(
            parent=parent,
            columns=columns,
            choices=choices,
            id=id,
            message=message,
            title=title,
            pos=pos,
            size=size,
            style=style | wx.RESIZE_BORDER,
            name=name
        )
        self.btn_one = None
        self.create_gui(
            message=message,
            choices=self._init_choices,
            columns=self._init_columns
        )
        self.expand_gui()
        self.check_nw_type_panels(2)

    def expand_gui(self):
        szr_main = self.GetSizer()

        szr = wx.BoxSizer(wx.HORIZONTAL)
        btn = wx.Button(self, wx.ID_ANY, NETWORK_TYPES[0])
        btn.Bind(wx.EVT_BUTTON, self.check_single_panels)
        szr.Add(btn, 0, wx.ALL, 5)
        btn = wx.Button(self, wx.ID_ANY, NETWORK_TYPES[2])
        btn.Bind(wx.EVT_BUTTON, self.check_id2_net_panels)
        szr.Add(btn, 0, wx.ALL, 5)
        btn = wx.Button(self, wx.ID_ANY, NETWORK_TYPES[1])
        btn.Bind(wx.EVT_BUTTON, self.check_hzuz_panels)
        szr.Add(btn, 0, wx.ALL, 5)
        szr_main.Insert(2, szr, 0, wx.ALIGN_CENTER)

        szr = wx.BoxSizer(wx.VERTICAL)
        btn = wx.RadioButton(
            parent=self,
            id=wx.ID_ANY,
            label='Pro Anlage eine Tabelle erstellen.'
        )
        szr.Add(btn, 0, wx.ALL, 5)
        self.btn_one = wx.RadioButton(
            parent=self,
            id=wx.ID_ANY,
            label='Alle Anlagen in einer Tabelle zusammenfassen.'
        )
        self.btn_one.SetValue(True)
        szr.Add(self.btn_one, 0, wx.ALL, 5)
        szr_main.Insert(3, szr, 0, wx.ALIGN_CENTER)
        self.Fit()

    def check_id2_net_panels(self, event):
        event.Skip()
        self.check_nw_type_panels(NW_TYPE_ID2)

    def check_single_panels(self, event):
        event.Skip()
        self.check_nw_type_panels(NW_TYPE_SINGLE)

    def check_hzuz_panels(self, event):
        event.Skip()
        self.check_nw_type_panels(NW_TYPE_HZUZ)

    def check_nw_type_panels(self, nwtype):
        for idx in range(self.checklist.GetItemCount()):
            item = self.checklist.GetItem(
                idx, self.checklist.columns.index('Netzwerk-Typ')
            )
            self.checklist._mainWin.CheckItem(
                self.checklist.GetItem(idx),
                item.GetText() == NETWORK_TYPES[nwtype]
            )
        self.checklist.Refresh()

    def get_value(self):
        return self.btn_one.GetValue()

