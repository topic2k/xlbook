# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

from ...gui.columns import ATLColumn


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
        r"(?P<mgtext>.{20})"
        r"(?P<emtext>.*)"
    ),
    # 1.Zeile von Zentrale / Logdatei
    re.compile(
        r"(?P<wochentag>...)\s*"
        r"(?P<datum>[0-9]{2}/[0-9]{2}/[0-9]{4})\s*"
        r"(?P<uhrzeit>[0-9]{2}:[0-9]{2}:[0-9]{2})(\s*(B"
        r"(?P<b>\d*)|(G(?P<mg>\d{2})(\s"
        r"(?P<hwtyp>.)"
        r"(?P<adr>\d{2})\s"
        r"(?P<typ>.*))?)|"
        r"(?P<ausgang>...)\s*"
        r"(?P<ausgtyp>.*)))?"
    ),
    # 1.Zeile aus CSV-Datei
    re.compile(
        r'(?P<index>\d*),"'
        r'(?P<wochentag>...) '
        r'(?P<datum>[0-9]{2}/[0-9]{2}/[0-9]{4}) '
        r'(?P<uhrzeit>[0-9]{2}:[0-9]{2}:[0-9]{2})","'
        r'(?P<identity>.*?)","'
        r'(?P<mgtext>.*?)","'
        r'(?P<emtext>.*?)","'
        r'(?P<event>.*?)"'
    ),
    #
    re.compile(
        r'G(?P<mg>\d*)(\s*?'
        r'(?P<hwtyp>[MS])'
        r'(?P<adr>\d*)\s*?'
        r'(?P<typ>.*))?'
    ),
)

COLUMNS = (
    ATLColumn(id='wochentag', title='Wochentag', value_getter='wochentag', align='left', width=80, min_width=40),
    ATLColumn(id='datum', title='Datum', value_getter='datum', align='left', width=80, min_width=40, string_converter='%d.%m.%Y'),
    ATLColumn(id='uhrzeit', title='Uhrzeit', value_getter='uhrzeit', align='left', width=80, min_width=40, string_converter='%X'),
    ATLColumn(id='event', title='Ereignis', value_getter='event', align='left', width=140, min_width=40),
    ATLColumn(id='mg', title='Gruppe', value_getter='mg', align='left', width=80, min_width=40),
    ATLColumn(id='adr', title='Adr', value_getter='adr', align='left', width=80, min_width=40),
    ATLColumn(id='typ', title='Typ', value_getter='typ', align='left', width=80, min_width=40),
    ATLColumn(id='hwtyp', title='HWTyp', value_getter='hwtyp', align='left', width=80, min_width=40),
    ATLColumn(id='mgtext', title='Gruppentext', value_getter='mgtext', align='left', width=80, min_width=40),
    ATLColumn(id='emtext', title='Meldertext', value_getter='emtext', align='left', width=80, min_width=40),
    ATLColumn(id='ausgang', title='Ausgang', value_getter='ausgang', align='left', width=80, min_width=40),
    ATLColumn(id='ausgtyp', title='AusgTyp', value_getter='ausgtyp', align='left', width=80, min_width=40),
    ATLColumn(id='b', title='B', value_getter='b', align='left', width=80, min_width=40),
)
