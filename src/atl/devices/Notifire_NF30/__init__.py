# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

from ...gui.ObjectListView2 import ColumnDefn


DEVICE_EVENTS = {
    # False : Zweizeilige Ereignisse
    # True : Dreizeilige Ereignisse
    "AKKUS FEHLEN": ("Akkus fehlen", False),
    "AKKUSPANNUNG ZU NIEDRIG": ("Akkuspannung zu niedrig", False),
    "AKUSTIK AB": ("Akustik abgeschaltet", False),
    "AKUSTIK AN": ("Akustik eingeschaltet", False),
    "ALLE AE-AUSGÄNGE ABSCHALTEN": ("AE-Ausgänge abgeschaltet", False),
    "ALLE AE-AUSGÄNGE EINSCHALTEN": ("AE-Ausgänge eingeschaltet", False),
    "ALLE RELAISAUSGÄNGE ABSCHALTEN": ("Alle Relaisausgänge abgeschaltet", False),
    "ALLE RELAISAUSGÄNGE EINSCHALT.": ("Alle Relaisausgänge eingeschaltet", False),
    "ANFANG TAGBETRIEB": ("Anfang Tagbetrieb", False),
    "Ausdruck Ereignisspeicher": ("Ausdruck Ereignisspeicher", False),
    "DOPPELTE ADRESSE": ("Doppelte Adresse", True),
    "DRAHTBRUCH AUSGANG": ("Drahtbruch Ausgang", False),
    "DRAHTBRUCH EINGANG": ("Drahtbruch Eingang", True),
    "EBENE 1": ("Ebene 1", False),
    "EBENE 2": ("Ebene 2", False),
    "EBENE 3": ("Ebene 3", False),
    "ELEMENT ABSCHALTEN": ("Element abgeschaltet", True),
    "ELEMENT EINSCHALTEN": ("Element eingeschaltet", True),
    "ELEMENT HINZUGEFÜGT": ("Element hinzugefügt", True),
    "ELEMENT-TYP GEÄNDERT": ("Element-Typ geändert", True),
    "ENDE GRUPPENTEST": ("Gruppentest Ende", False),
    "ENDE TAGBETRIEB": ("Ende Tagbetrieb", False),
    "ERDSCHLUSS": ("Erdschluß", False),
    "FALSCHE ANTWORT RING-TREIBER": ("Falsche Antw. Ringtreiber", False),
    "FEHLER CHECKSUMME KONFIG.": ("Checksummenfehler Konfig.", False),
    "FEHLERHAFTE ANTWORT V. ELEMENT": ("Fehlerhafte Antwort von Element", False),
    "FEUER": ("FEUER", True),
    "FEUER IM TEST": ("Feuer im Test", True),
    "GRUPPE ABSCHALTEN": ("Gruppe abgeschaltet", False),
    "GRUPPE EINSCHALTEN": ("Gruppe eingeschaltet", False),
    "KEINE ANTWORT VON ELEMENT": ("Keine Antwort von Element", True),
    "KURZSCHLUSS AUSGANG": ("Kurzschluß Ausgang", False),
    "KURZSCHLUSS RINGLEITUNG": ("Kurzschluß Ringleitung", False),
    "MELDERADRESSE 0 VORHANDEN": ("Adresse 0 vorhanden (Melder)", False),
    "MODULADRESSE 0 VORHANDEN": ("Adresse 0 vorhanden (Modul)", False),
    "NETZSPANNUNG FEHLT": ("Netzspannung fehlt", False),
    "NEUSTART CPU": ("Neustart CPU", False),
    "NON-PROGRAMMED DEVICE": ("Nichtprogr. Element gefunden", False),
    "RÜCKSETZEN": ("Rücksetzen", False),
    "RÜCKSETZEN GRUPPENTEST": ("Rücksetzen Gruppentest", False),
    "SST ABSCHALTEN": ("SST abgeschaltet", False),
    "SST EINSCHALTEN": ("SST eingeschaltet", False),
    "START GRUPPENTEST": ("Gruppe in Test geschaltet", False),
    "STÖRUNG ELEMENT BEI WARTUNG": ("Störung Element bei Wartung", True),
    "STÖRUNG MESSWERT ELEMENT": ("Störung Messwert", True),
    "STöRUNG NETZ ODER NETZTEIL": ("Störung Netzteil", False),
    "STöRUNG VERBINDUNG PSU": ("Störung Verbindung PSU", False),
    "STÖRUNG ZUSATZNETZTEIL": ("Störung Zusatznetzteil", False),
    "STÖRUNGSRELAIS ABSCHALTEN": ("Störungsrelais abgeschaltet", False),
    "STÖRUNGSRELAIS EINSCHALTEN": ("Störungsrelais eingeschaltet", False),
    "SUMMER AUS": ("Summer aus", False),
    "UNTERBRECHUNG RINGLEITUNG": ("Unterbrechung Ringleitung", False),
    "ÜE EINSCHALTEN": ("ÜE eingeschaltet", False),
    "ÜE ABSCHALTEN": ("ÜE abgeschaltet", False),
    "VERZÖGERUNGEN ABSCHALTEN": ("Verzögerungen abgeschaltet", False),
    "WARTUNG": ("Wartung", False),
    }
    
PATTERN = (
    #
    re.compile(
        r"(?P<MGText>.{20})"
        r"(?P<EMText>.*)"
    ),
    # 1.Zeile von Zentrale / Logdatei
    re.compile(
        r"(?P<Wochentag>...)\s*"
        r"(?P<Datum>[0-9]{2}/[0-9]{2}/[0-9]{4})\s*"
        r"(?P<uhrzeit>[0-9]{2}:[0-9]{2}:[0-9]{2})(\s*(B"
        r"(?P<B>\d*)|(G(?P<MG>\d{2})(\s"
        r"(?P<HWTyp>.)"
        r"(?P<Adr>\d{2})\s"
        r"(?P<Typ>.*))?)|"
        r"(?P<Ausgang>...)\s*"
        r"(?P<AusgTyp>.*)))?"
    ),
    # 1.Zeile aus CSV-Datei
    re.compile(
        r'(?P<Index>\d*),"'
        r'(?P<Wochentag>...) '
        r'(?P<Datum>[0-9]{2}/[0-9]{2}/[0-9]{4}) '
        r'(?P<uhrzeit>[0-9]{2}:[0-9]{2}:[0-9]{2})","'
        r'(?P<Identity>.*?)","'
        r'(?P<MGText>.*?)","'
        r'(?P<EMText>.*?)","'
        r'(?P<event>.*?)"'
    ),
    #
    re.compile(
        r'G(?P<MG>\d*)(\s*?'
        r'(?P<HWTyp>[MS])'
        r'(?P<Adr>\d*)\s*?'
        r'(?P<Typ>.*))?'
    ),
)

COLUMNS = (
    ColumnDefn(title='Wochentag', value_getter='Wochentag', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Datum', value_getter='datum', align='left', width=80, minimum_width=40, string_converter='%d.%m.%Y'),
    ColumnDefn(title='Uhrzeit', value_getter='uhrzeit', align='left', width=80, minimum_width=40, string_converter='%X'),
    ColumnDefn(title='Ereignis', value_getter='event', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Gruppe', value_getter='event', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Adr', value_getter='Adr', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Typ', value_getter='Typ', align='left', width=80, minimum_width=40),
    ColumnDefn(title='HWTyp', value_getter='HWTyp', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Gruppentext', value_getter='MGText', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Meldertext', value_getter='EMText', align='left', width=80, minimum_width=40),
    ColumnDefn(title='Ausgang', value_getter='Ausgang', align='left', width=80, minimum_width=40),
    ColumnDefn(title='AusgTyp', value_getter='AusgTyp', align='left', width=80, minimum_width=40),
    ColumnDefn(title='B', value_getter='B', align='left', width=80, minimum_width=40),
)
