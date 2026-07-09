# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re
from ...gui.columns import ATLColumn


"""
=== Variante 1.1 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":" Ereignis
=======================================================================================================================


=== Variante 1.2 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":"
Ereignis
=======================================================================================================================


=== Variante 1.3 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":"
"ZENTRALE" ZentralenNr ZentralenText ":" Ereignis
=======================================================================================================================


=== Variante 1.4 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":"
"HAUPTZENTRALE" ZentralenText ":" Ereignis
=======================================================================================================================


=== Variante 1.5 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":"
"UNTERZENTRALE" ZentralenNr ZentralenText ":" Ereignis
=======================================================================================================================


=== Variante 1.6 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":"
"FERNBEDIENFELD" BedienfeldNr BedienfeldText ":" Ereignis
=======================================================================================================================


=== Variante 1.7 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":" Ereignis
"ZENTRALE" ZentralenNr ZentralenText ":R"RingNr HWTyp Adr Typ
=======================================================================================================================


=== Variante 2.1 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":" Ereignis
"R"RingNr HWTyp Adr" - Gruppe "MG"/"EM" - "Typ
"Grup:" Meldertext
"Ort:" Gruppentext "Messw.:" Messwert"%"
=======================================================================================================================


=== Variante 2.2 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":" Ereignis
"R"RingNr HWTyp Adr" - Gruppe "MG"/"EM" - "Typ
"Messw.:" Messwert"%"
=======================================================================================================================


=== Variante 2.3 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":" Ereignis
"R"RingNr HWTyp Adr" - Gruppe "MG"/"EM" - "Typ
"Ort:" Gruppentext "Messw.:" Messwert"%"
=======================================================================================================================


=== Variante 2.4 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":" Ereignis
"ZENTRALE" ZentralenNr ZentralenText ":R"RingNr HWTyp Adr" - Gruppe"MG"/"EM Typ
"Grup.:" Gruppentext
"Ort:" Meldertext
=======================================================================================================================


=== Variante 2.5 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":" Ereignis
"HAUPTZENTRALE" ZentralenText ":R"RingNr HWTyp Adr" - Gruppe"MG"/"EM "-" Typ
"Grup.:" Gruppentext
"Ort:" Meldertext
=======================================================================================================================


=== Variante 2.6 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":" Ereignis
"UNTERZENTRALE" ZentralenNr ZentralenText ":R"RingNr HWTyp Adr" - Gruppe"MG"/"EM "-" Typ
"Grup.:" Gruppentext
"Ort:" Meldertext
=======================================================================================================================


=== Variante 3.1 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":" Ereignis
"------------------------------------------------------------------------------"

"------------------------------------------------------------------------------"
=======================================================================================================================


=== Variante 3.2 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":" Ereignis
Ereignis (Fortsetzung)
"------------------------------------------------------------------------------"

"------------------------------------------------------------------------------"
=======================================================================================================================


=== Variante 3.3 ======================================================================================================
LogNr":" Wochentag Datum Uhrzeit":"
Ereignis
"------------------------------------------------------------------------------"

"------------------------------------------------------------------------------"
=======================================================================================================================

"""

DEVICE_EVENTS = {
    # vvvv  'mögliche weitere Meldungen Variante 2 (nicht getestet)?:'
    #     Alarm von Backup-Modul
    #     Alarmverzögerung verändert
    #     Empfindlichkeit/Typ verändert
    #     Gestörte Messwerte
    #     Inkomp. für synchronisierten Puls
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

    '* FEUERALARM *': ('FEUER', True, 'parsing_stage4'),
    '* THERMO-ALARM *': ('THERMO-ALARM', True, 'parsing_stage4'),
    'ABGESCH.MELDER: FEUERALARM': ('FEUER abgeschalteter Melder', True, 'parsing_stage4'),
    'absch.Element/Test: MELDER/MODUL FEHLT': ('Abgeschaltetes Element fehlt', True, 'parsing_stage4'),
    'absch.Element/Test: STÖRUNG': ('Störung abgeschaltetes Element', True, 'parsing_stage4'),
    'absch.Element/Test: VORALARM': ('Voralarm abgeschalteter Melder', True, 'parsing_stage4'),
    'absch.Element/Test: WARTUNG': ('Wartung abgeschalteter Melder', True, 'parsing_stage4'),
    'absch.Element/Test:Übertragungsfehler': ('Übertragungsfehler Melder', True, 'parsing_stage4'),
    'ABSCHALTUNG GRUPPE': ('Gruppe abgeschaltet', False, 'parsing_stage2'),
    'Abschaltung: AE-Akustik': ('Abschaltung: AE-Akustik', False, 'parsing_stage2'),
    'Abschaltung: Brandfall-Steuerungen': ('Abschaltung: Brandfall-Steuerungen', False, 'parsing_stage2'),
    'Abschaltung: Relais': ('Abschaltung: Relais', False, 'parsing_stage2'),
    'Abschaltung: ÜE': ('Abschaltung ÜE', False, 'parsing_stage2'),
    'Access Level': ('Bedienebene geändert', False, 'parsing_stage2'),
    'AE-Akustik: CPU Störung': ('AE-Akustik: CPU Störung', False, 'parsing_stage2'),
    'AKUSTIK AUS': ('Akustik aus', False, 'parsing_stage2'),
    'Akustische Signale AB (FBF)': ('Akustik ab (FBF)', False, 'parsing_stage2'),
    'Akustische Signale AB': ('Akustik ab', False, 'parsing_stage2'),
    'Akustische Signale AB, GRUPPE': ('Akustik ab Gruppe', False, 'parsing_stage2'),
    'Akustische Signale AN (FBF)': ('Akustik an (FBF)', False, 'parsing_stage2'),
    'Akustische Signale AN': ('Akustik an', False, 'parsing_stage2'),
    'Akustische Signale AN, GRUPPE': ('Akustik an Gruppe', False, 'parsing_stage2'),
    'Alle Melder \'VIEW\' ersetzt auf Ring': ("Alle Melder 'VIEW' ersetzt auf Ring", False, 'parsing_stage2'),
    'Alle Module Typ CTRL abgeschaltet': ('Alle Module Typ CTRL abgeschaltet', False, 'parsing_stage2'),
    'Alle Module Typ CTRL abgeschaltet, GRUPPE': ('Alle Module Typ CTRL aus Gruppe abgeschaltet', False, 'parsing_stage2'),
    'Alle Module Typ CTRL eingeschaltet': ('Alle Module Typ CTRL eingeschaltet', False, 'parsing_stage2'),
    'Alle Module Typ CTRL eingeschaltet, GRUPPE': ('Alle Module Typ CTRL aus Gruppe eingeschaltet', False, 'parsing_stage2'),
    'AUSDRUCK NETZWERK-KONFIGURATION': ('Ausdruck: Netzwerk-Konfig', True, 'parsing_printout', False),
    'AUSDRUCK: ALLE ABGESCHALTETE MELDER': ('Ausdruck: Melderdaten (abgeschaltete MG)', True, 'parsing_printout', True),
    'PRINTOUT OF ALL DISABLED SENSORS': ('Ausdruck: Melderdaten (abgeschaltete MG)', True, 'parsing_printout', True),
    'AUSDRUCK: ALLE ABGESCHALTETE MODULE': ('Ausdruck: Moduldaten (abgeschaltete MG)', True, 'parsing_printout', True),
    'PRINTOUT OF ALL DISABLED MODULES': ('Ausdruck: Moduldaten (abgeschaltete MG)', True, 'parsing_printout', True),
    'AUSDRUCK: ALLE MELDER  Messwert über': ('Ausdruck: Meßwerte über x%', True, 'parsing_printout', True),
    'AUSDRUCK: ALLE MELDER erfordert Wartung': ('Ausdruck: Wartung erforderlich', True, 'parsing_printout', True),
    'AUSDRUCK: ALLE MELDER': ('Ausdruck: Melderdaten', True, 'parsing_printout', True),
    'PRINTOUT OF ALL SENSORS': ('Ausdruck: Melderdaten', True, 'parsing_printout', True),
    'AUSDRUCK: ALLE MODULE': ('Ausdruck: Moduldaten', True, 'parsing_printout', True),
    'PRINTOUT OF ALL MODULES': ('Ausdruck: Moduldaten', True, 'parsing_printout', True),
    'AUSDRUCK: STEUERVERKNÜPFUNGEN': ('Ausdruck: Steuerverknüpfungen', True, 'parsing_printout', False),
    'AUSFALL RING': ('Ausfall Ring', False, 'parsing_stage2'),
    'BMZ-Deckel entfernt': ('BMZ-Deckel entfernt', False, 'parsing_stage2'),
    'BMZ-Deckel wieder vorhanden': ('BMZ-Deckel wieder vorhanden', False, 'parsing_stage2'),
    'Doppelte Netzwerkgruppe': ('Doppelte Netzwerkgruppe', False, 'parsing_stage2'),
    'Drahtbruch: Akustik 1': ('Drahtbruch: Akustik 1', False, 'parsing_stage2'),
    'Drahtbruch: Akustik 2': ('Drahtbruch: Akustik 2', False, 'parsing_stage2'),
    'Drahtbruch: Akustik 3': ('Drahtbruch: Akustik 3', False, 'parsing_stage2'),
    'Drahtbruch: Akustik 4': ('Drahtbruch: Akustik 4', False, 'parsing_stage2'),
    'Drahtbruch: Akustik': ('Drahtbruch: Akustik', False, 'parsing_stage2'),
    'Drahtbruch: ÜE-Ausgang 1': ('Drahtbruch: ÜE-Ausgang 1', False, 'parsing_stage2'),
    'Drahtbruch: ÜE-Ausgang 2': ('Drahtbruch: ÜE-Ausgang 2', False, 'parsing_stage2'),
    'Drahtbruch: ÜE-Ausgang 3': ('Drahtbruch: ÜE-Ausgang 3', False, 'parsing_stage2'),
    'Drahtbruch: ÜE-Ausgang 4': ('Drahtbruch: ÜE-Ausgang 4', False, 'parsing_stage2'),
    'EINSCHALTUNG GRUPPE': ('Gruppe eingeschaltet', False, 'parsing_stage2'),
    'Einschaltung: AE-Akustik': ('Einschaltung: AE-Akustik', False, 'parsing_stage2'),
    'Einschaltung: Brandfall-Steuerungen': ('Einschaltung: Brandfall-Steuerungen', False, 'parsing_stage2'),
    'Einschaltung: Relais': ('Einschaltung: Relais', False, 'parsing_stage2'),
    'Einschaltung: ÜE': ('Einschaltung ÜE', False, 'parsing_stage2'),
    'Element wieder unter ALARMWERT': ('Element wieder unter ALARMWERT', True, 'parsing_stage4'),
    'Element wieder über Störungswert': ('Element wieder über Störungswert', True, 'parsing_stage4'),
    'Element/Test: Event-Test': ('Element/Test: Event-Test', True, 'parsing_stage4'),
    'Erdschluß': ('Erdschluß', False, 'parsing_stage2'),
    'Erkundung': ('Erkundung', False, 'parsing_stage2'),
    'Erstes fehlendes Element': ('Erstes fehlendes Element', True, 'parsing_stage4'),
    'Erweiterungsdeckel entfernt': ('Erweiterungsdeckel entfernt', False, 'parsing_stage2'),
    'Erweiterungsdeckel wieder vorhanden': ('Erweiterungsdeckel wieder vorhanden', False, 'parsing_stage2'),
    'FALSCHER MELDERTYP': ('Falscher Meldertyp', True, 'parsing_stage4'),
    'FEHLER: ADRESSE DOPPELT VERGEBEN': ('Doppelte Adresse', True, 'parsing_stage4'),
    'GRUPPENTEST BEENDEN': ('Gruppentest beendet', False, 'parsing_stage2'),
    'Gruppenzuweisung fehlerhaft': ('Gruppenzuweisung fehlerhaft', False, 'parsing_stage2'),
    'HARDWARESTÖRUNG MELDER': ('Hardware Störung', True, 'parsing_stage4'),
    'HAUPTZENTRALE  AN': ('HAUPTZENTRALE  AN', False, 'parsing_stage2'),
    'ID²net: Fehler Verbindung Kanal': ('ID²net: Fehler Verbindung', False, 'parsing_stage2'),
    'ID²net: Laufzeitfehler': ('ID²net: Laufzeitfehler', False, 'parsing_stage2'),
    'ID²net: Timeout Netzwerk-Überlastung': ('ID²net: Timeout Netzwerk-Überlastung', False, 'parsing_stage2'),
    'ID²net:doppelt.Netzwerkknoten': ('ID²net:doppelt.Netzwerkknoten', False, 'parsing_stage2'),
    'Inkompatibler oder fehlerhafter Melder': ('Inkompatibler oder fehlerhafter Melder', True, 'parsing_stage4'),
    'KEINE ANTWORT/ELEMENT FEHLT': ('Element fehlt', True, 'parsing_stage4'),
    'KEINE FUNKTION': ('Keine Funktion', False, 'parsing_stage2'),
    'Konfig. erfordert Erweiterungkarte': ('Konfig. erfordert Erweiterungkarte', False, 'parsing_stage2'),
    'KURZSCHLUSS Modul': ('Kurzschluss Modul', True, 'parsing_stage4'),
    'KURZSCHLUß Modul': ('Kurzschluß Modul', True, 'parsing_stage4'),
    'Kurzschluß: Akustik 1': ('Kurzschluß: Akustik 1', False, 'parsing_stage2'),
    'Kurzschluß: Akustik 2': ('Kurzschluß: Akustik 2', False, 'parsing_stage2'),
    'Kurzschluß: Akustik 3': ('Kurzschluß: Akustik 3', False, 'parsing_stage2'),
    'Kurzschluß: Akustik 4': ('Kurzschluß: Akustik 4', False, 'parsing_stage2'),
    'Kurzschluß: Akustik': ('Kurzschluß: Akustik', False, 'parsing_stage2'),
    'Kurzschluß: ÜE-Ausgang 1': ('Kurzschluß: ÜE-Ausgang 1', False, 'parsing_stage2'),
    'Kurzschluß: ÜE-Ausgang 2': ('Kurzschluß: ÜE-Ausgang 2', False, 'parsing_stage2'),
    'Kurzschluß: ÜE-Ausgang 3': ('Kurzschluß: ÜE-Ausgang 3', False, 'parsing_stage2'),
    'Kurzschluß: ÜE-Ausgang 4': ('Kurzschluß: ÜE-Ausgang 4', False, 'parsing_stage2'),
    'Löschanlage ausgelöst': ('Löschanlage ausgelöst', True, 'parsing_stage5'),
    'Melder ABGESCHALTET': ('Melder abgeschaltet', True, 'parsing_stage4'),
    'Melder ersetzt': ('Melder ersetzt', True, 'parsing_stage4'),
    'Melder wieder EINGESCHALTET': ('Melder eingeschaltet', True, 'parsing_stage4'),
    'Melderanzahl der Gruppe fehlerhaft': ('Melderanzahl einer Gruppe fehlerhaft', False, 'parsing_stage2'),
    'Meldernummerzuweisung fehlerhaft': ('Meldernummerzuweisung fehlerhaft', False, 'parsing_stage2'),
    'Meldertest über Zentrale: FEHLER': ('Meldertest Fehler', True, 'parsing_stage4'),
    'Modul Netzteil-Störung': ('Modul Netzteil-Störung', True, 'parsing_stage4'),
    'MODUL NICHT ABGESCHLOSSEN/STÖRUNG': ('Störung Element', True, 'parsing_stage4'),
    'Neues Ringelement ENTFERNT': ('Neues Ringelement entfernt', True, 'parsing_stage4'),
    'Neues Ringelement HINZUGEFÜGT': ('Neues Ringelement hinzugefügt', True, 'parsing_stage4'),
    'NEUSTART-AKUSTIK': ('Neustart Akustik', False, 'parsing_stage2'),
    'Niedrige Spannung Akku': ('niedrige Akkuspannung', False, 'parsing_stage2'),
    'Niedrige Spannung externes Netzteil': ('Niedrige Spannung externes Netzteil', False, 'parsing_stage2'),
    'OPAL: Fehler Konfiguration Element': ('OPAL: Fehler Konfiguration Element', True, 'parsing_stage4'),
    "OPAL STUCK RAL10's INTERRUPT": ("OPAL STUCK RAL10's INTERRUPT", False, 'parsing_stage2'),
    'PASSWORT-MISSBRAUCH': ('Passwort-Missbrauch', False, 'parsing_stage2'),
    'PROZESSOR-NEUSTART': ('Prozessor-NEUSTART', False, 'parsing_stage2'),
    'QUITTUNG/SUMMER AUS': ('Summer aus', False, 'parsing_stage2'),
    'Ring 1 Adresse #0 vorhanden': ('Ring 1 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Ring 1 Kurzschluß': ('Ring 1 Kurzschluß', False, 'parsing_stage2'),
    'Ring 1 Ringelem. & LIB-Soft inkompatibel': ('Ring 1 Ringelem. & LIB-Soft inkompatibel', False, 'parsing_stage2'),
    'Ring 1 Störung: Übertragungspegel': ('Ring 1 Störung: Übertragungspegel', False, 'parsing_stage2'),
    'Ring 2 Adresse #0 vorhanden': ('Ring 2 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Ring 2 Kurzschluß': ('Ring 2 Kurzschluß', False, 'parsing_stage2'),
    'Ring 2 Ringelem. & LIB-Soft inkompatibel': ('Ring 2 Ringelem. & LIB-Soft inkompatibel', False, 'parsing_stage2'),
    'Ring 2 Störung: Übertragungspegel': ('Ring 2 Störung: Übertragungspegel', False, 'parsing_stage2'),
    'Ring 3 Adresse #0 vorhanden': ('Ring 3 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Ring 3 Kurzschluß': ('Ring 3 Kurzschluß', False, 'parsing_stage2'),
    'Ring 3 Ringelem. & LIB-Soft inkompatibel': ('Ring 3 Ringelem. & LIB-Soft inkompatibel', False, 'parsing_stage2'),
    'Ring 3 Störung: Übertragungspegel': ('Ring 3 Störung: Übertragungspegel', False, 'parsing_stage2'),
    'Ring 4 Adresse #0 vorhanden': ('Ring 4 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Ring 4 Kurzschluß': ('Ring 4 Kurzschluß', False, 'parsing_stage2'),
    'Ring 4 Ringelem. & LIB-Soft inkompatibel': ('Ring 4 Ringelem. & LIB-Soft inkompatibel', False, 'parsing_stage2'),
    'Ring 4 Störung: Übertragungspegel': ('Ring 4 Störung: Übertragungspegel', False, 'parsing_stage2'),
    'Ring 5 Adresse #0 vorhanden': ('Ring 5 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Ring 5 Kurzschluß': ('Ring 5 Kurzschluß', False, 'parsing_stage2'),
    'Ring 5 Ringelem. & LIB-Soft inkompatibel': ('Ring 5 Ringelem. & LIB-Soft inkompatibel', False, 'parsing_stage2'),
    'Ring 5 Störung: Übertragungspegel': ('Ring 5 Störung: Übertragungspegel', False, 'parsing_stage2'),
    'Ring 6 Adresse #0 vorhanden': ('Ring 6 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Ring 6 Kurzschluß': ('Ring 6 Kurzschluß', False, 'parsing_stage2'),
    'Ring 6 Ringelem. & LIB-Soft inkompatibel': ('Ring 6 Ringelem. & LIB-Soft inkompatibel', False, 'parsing_stage2'),
    'Ring 6 Störung: Übertragungspegel': ('Ring 6 Störung: Übertragungspegel', False, 'parsing_stage2'),
    'Ring 7 Adresse #0 vorhanden': ('Ring 7 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Ring 7 Kurzschluß': ('Ring 7 Kurzschluß', False, 'parsing_stage2'),
    'Ring 7 Ringelem. & LIB-Soft inkompatibel': ('Ring 7 Ringelem. & LIB-Soft inkompatibel', False, 'parsing_stage2'),
    'Ring 7 Störung: Übertragungspegel': ('Ring 7 Störung: Übertragungspegel', False, 'parsing_stage2'),
    'Ring 8 Adresse #0 vorhanden': ('Ring 8 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Ring 8 Kurzschluß': ('Ring 8 Kurzschluß', False, 'parsing_stage2'),
    'Ring 8 Ringelem. & LIB-Soft inkompatibel': ('Ring 8 Ringelem. & LIB-Soft inkompatibel', False, 'parsing_stage2'),
    'Ring 8 Störung: Übertragungspegel': ('Ring 8 Störung: Übertragungspegel', False, 'parsing_stage2'),
    'Ringelem. & LIB-Soft inkompatibel': ('Ringelem. & LIB-Soft inkompatibel', False, 'parsing_stage2'),
    'Sammelfeuerrelais abgeschaltet': ('Sammelfeuerrelais abgeschaltet', False, 'parsing_stage2'),
    'Sammelfeuerrelais eingeschaltet': ('Sammelfeuerrelais eingeschaltet', False, 'parsing_stage2'),
    'Sammelstörungsrelais abgeschaltet': ('Sammelstörungsrelais abgeschaltet', False, 'parsing_stage2'),
    'Sammelstörungsrelais eingeschaltet': ('Sammelstörungsrelais eingeschaltet', False, 'parsing_stage2'),
    'Schnittst.-Platine entfernt im Betrieb': ('Schnittst.-Platine entfernt im Betrieb', False, 'parsing_stage2'),
    'Schnittstelle Löschen AB': ('Schnittstelle Löschen AB', False, 'parsing_stage2'),
    'Schnittstelle Löschen AN': ('Schnittstelle Löschen AN', False, 'parsing_stage2'),
    'STEUERMATRIX: EINTRAG AUFGEHOBEN': ('Steuermatrix: Eintrag aufgehoben', False, 'parsing_stage2'),
    'STEUERMATRIX: EINTRAG HINZUGEFÜGT': ('Steuermatrix: Eintrag hinzugefügt', False, 'parsing_stage2'),
    'STEUERVERKNÜPFUNG: GRUPPE AUFGEHOBEN': ('Steuerverknüpfung: Gruppe aufgehoben', False, 'parsing_stage2'),
    'STEUERVERKNÜPFUNG: GRUPPE HINZUGEFÜGT': ('Steuerverknüpfung: Gruppe hinzugefügt', False, 'parsing_stage2'),
    'Störung Akku': ('Akkustörung', False, 'parsing_stage2'),
    'Störung Ausgang Aux. 1': ('Störung Ausgang Aux. 1', False, 'parsing_stage2'),
    'Störung Ausgang Aux. 2': ('Störung Ausgang Aux. 2', False, 'parsing_stage2'),
    'Störung Leitung Löschanlage': ('Störung Leitung Löschanlage', False, 'parsing_stage2'),
    'Störung Leitung': ('Störung Leitung', False, 'parsing_stage2'),
    'Störung Löschanlage': ('Störung Löschanlage', False, 'parsing_stage2'),
    'Störung Netzteil: AUX-Spannung zu hoch': ('Störung Netzteil: AUX-Spannung zu hoch', False, 'parsing_stage2'),
    'Störung Ringleitungstreibermodul': ('Störung Ringleitungstreibermodul', True, 'parsing_stage4'),
    'Störung Steuer-Element': ('Störung Steuer-Element', True, 'parsing_stage4'),
    'Störung Übertragungsweg zum Netzteil': ('Störung Übertragungsweg zum Netzteil', False, 'parsing_stage2'),
    'STÖRUNG, GRUPPE': ('Störung Gruppe', False, 'parsing_stage2'),
    'Störung: Akustik 1': ('Störung: Akustik 1', False, 'parsing_stage2'),
    'Störung: Akustik 2': ('Störung: Akustik 2', False, 'parsing_stage2'),
    'Störung: Akustik 3': ('Störung: Akustik 3', False, 'parsing_stage2'),
    'Störung: Akustik 4': ('Störung: Akustik 4', False, 'parsing_stage2'),
    'Störung: Drucker': ('Störung Drucker', False, 'parsing_stage2'),
    'Störung: RS232-Fremd': ('Störung: RS232-Fremd', False, 'parsing_stage2'),
    'STÖRUNG: FIBS': ('Störung FIBS', False, 'parsing_stage2'),
    'Störung: Hardware Baseboard/Expansion': ('Störung Hardware Baseboard/Expansion', False, 'parsing_stage2'),
    'Störung: Hardware CPU/Display': ('Störung Hardware CPU/Display', False, 'parsing_stage2'),
    'Störung: Netzversorgung/PSU': ('Störung Netzversorgung/PSU', False, 'parsing_stage2'),
    'Störung: Notstromversorgung': ('Störung Notstromversorgung', False, 'parsing_stage2'),
    'Störung: ÜE-Ausgang 1': ('Störung: ÜE-Ausgang 1', False, 'parsing_stage2'),
    'Störung: ÜE-Ausgang 2': ('Störung: ÜE-Ausgang 2', False, 'parsing_stage2'),
    'Störung: ÜE-Ausgang 3': ('Störung: ÜE-Ausgang 3', False, 'parsing_stage2'),
    'Störung: ÜE-Ausgang 4': ('Störung: ÜE-Ausgang 4', False, 'parsing_stage2'),
    'Störungssteuerung Element': ('Störungssteuerung Element', True, 'parsing_stage4'),
    'System im Nacht-Betrieb': ('System im Nacht-Betrieb', False, 'parsing_stage2'),
    'System im Tag-Betrieb': ('System im Tag-Betrieb', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG 1 - Ring 1 LIB-CPU Störung': ('System-Störung 1: Ring 1 LIB-CPU Störung', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG 1 - Ring 2 LIB-CPU Störung': ('System-Störung 1: Ring 2 LIB-CPU Störung', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG 1 - Ring 3 LIB-CPU Störung': ('System-Störung 1: Ring 3 LIB-CPU Störung', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG 1 - Ring 4 LIB-CPU Störung': ('System-Störung 1: Ring 4 LIB-CPU Störung', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG 1 - Ring 5 LIB-CPU Störung': ('System-Störung 1: Ring 5 LIB-CPU Störung', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG 1 - Ring 6 LIB-CPU Störung': ('System-Störung 1: Ring 6 LIB-CPU Störung', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG 1 - Ring 7 LIB-CPU Störung': ('System-Störung 1: Ring 7 LIB-CPU Störung', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG 1 - Ring 8 LIB-CPU Störung': ('System-Störung 1: Ring 8 LIB-CPU Störung', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG 40 - Störung: CPU.Watchdog war aktiv': ('System-Störung 40: Störung: CPU.Watchdog war aktiv', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG 46 - Fehler: Software': ('System-Störung 46: Fehler Software', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG 66 - Störung Überwachung Prozessortakt': ('System-Störung 66: Überwachung Prozessortakt', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG 79 - Ring 3/4 Störung E-LIB oder nicht vorhanden': ('System--STÖRUNG 79 - Ring 3/4 Störung E-LIB oder nicht vorhanden', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler': ('System-Störung 105: ID²net Laufzeitfehler', False, 'parsing_stage2'),
    'SYSTEM-UHR EINGESTELLT': ('Uhr gestellt', False, 'parsing_stage2'),
    'TA-AN': ('TA an', True, 'parsing_stage4'),
    'TA-AUS': ('TA aus', True, 'parsing_stage4'),
    'Taste blockiert': ('Taste blockiert', False, 'parsing_stage2'),
    'TEILAUSFALL RING': ('Teilausfall Ring', False, 'parsing_stage2'),
    'TEST aktiviert: AE-Akustik': ('Test aktiviert: Akustik', False, 'parsing_stage2'),
    'TEST aktiviert: Modul': ('Test aktiviert: Modul', True, 'parsing_stage4'),
    'TEST aktiviert: Relais': ('Test aktiviert: Relais', False, 'parsing_stage2'),
    'TEST aktiviert: ÜE': ('Test aktiviert: ÜE', False, 'parsing_stage2'),
    'Test gesamte Alarmgeber, Ring': ('Test gesamte Alarmgeber Ring', False, 'parsing_stage2'),
    'TEST: FEUERALARM': ('Test: Feuer', True, 'parsing_stage4'),
    'TEST: GRUPPE': ('Test: Gruppe', False, 'parsing_stage2'),
    'Tiefentladeschutz aktiviert': ('Tiefentladeschutz aktiviert', False, 'parsing_stage2'),
    'UNTERBRECHUNG: RING': ('Unterbrechung Ring', False, 'parsing_stage2'),
    'Verzögerung AB': ('Verzögerung AB', False, 'parsing_stage2'),
    'VORALARM': ('VORALARM', True, 'parsing_stage4'),
    'WARTUNG': ('Wartung Melder', True, 'parsing_stage4'),
    'Wieder Vorhanden': ('Element wieder vorhanden', True, 'parsing_stage4'),
    'ZENTRALE ZURÜCKSETZEN': ('Zentrale zurückgesetzt', False, 'parsing_stage2'),
    'ZENTRALE ZURÜCKSETZEN (FBF)': ('Reset (FBF)', False, 'parsing_stage2'),
    'Zugriffsebene': ('Zugriffsebene', False, 'parsing_stage2'),
    'ÄNDERUNGEN GESPEICHERT': ('Änderungen gespeichert', False, 'parsing_stage2'),
    'ÄNDERUNGEN VERWORFEN': ('Änderungen verworfen', False, 'parsing_stage2'),
    'Übertragungsfehler: Ring-Element': ('Übertragungsfehler', True, 'parsing_stage4'),
    'ÜBERTRAGUNGSSTÖRUNG': ('Fernbedienfeld Übertragungsstörung', False, 'parsing_stage2'),
    'ÜE AB (FBF)': ('ÜE ab (FBF)', False, 'parsing_stage2'),
    'ÜE AB': ('ÜE ab', False, 'parsing_stage2'),
    'ÜE AN (FBF)': ('ÜE an (FBF)', False, 'parsing_stage2'),
    'ÜE AN': ('ÜE an', False, 'parsing_stage2'),
    'ÜE ausgelöst beendet': ('ÜE ausgelöst beendet', False, 'parsing_stage2'),
    'ÜE ausgelöst': ('ÜE ausgelöst', False, 'parsing_stage2'),
    'ÜE Prüfen (FBF)': ('ÜE Prüfen (FBF)', False, 'parsing_stage2'),
    'ÜBERTRAGUNGS-STÖRUNG': ('Übertragungsstörung', False, 'parsing_stage2'),
    'STÖRUNG AKKU': ('Akkustoerung', False, 'parsing_stage2'),
    'STÖRUNG LADEGERÄT': ('Ladegeraetstoerung', False, 'parsing_stage2'),
    'STÖRUNG NETZTEIL': ('Netzteilstoerung', False, 'parsing_stage2'),
    'STÖRUNG ELEMENT': ('Störung Element', False, 'parsing_stage2'),
    'ÜE gelöscht': ('ÜE gelöscht', False, 'parsing_stage2'),
    'ÜE-Auslösung': ('ÜE-Auslösung', False, 'parsing_stage2'),
    'ÜE-Rückmeldung gestört': ('ÜE-Rückmeldung gestört', False, 'parsing_stage2'),
    'SYSTEM-STÖRUNG': ('System-Störung', False, 'parsing_stage2'),
    'TAG-BETRIEB': ('TAG-BETRIEB', False, 'parsing_stage2'),
    'ZENTRALEN-TEST': ('Zentralen-Test', False, 'parsing_stage2'),
    'Spannung Netzteil zu hoch': ('Spannung Netzteil zu hoch', False, 'parsing_stage2'),
    'System-Fehler': ('System-Fehler', False, 'parsing_stage2'),

    # === Englische Ereignisse (EN-Sprachvariante NF3000) ===
    'DISABLE ENTIRE ZONE': ('Gruppe abgeschaltet', False, 'parsing_stage2'),
    'ENABLE ENTIRE ZONE': ('Gruppe eingeschaltet', False, 'parsing_stage2'),
    'Device DISABLED': ('Melder abgeschaltet', True, 'parsing_stage4'),
    'Device ENABLED': ('Melder eingeschaltet', True, 'parsing_stage4'),
    'Control Outputs Disabled, ZONE': ('Alle Module Typ CTRL aus Gruppe abgeschaltet', False, 'parsing_stage2'),
    'Control Outputs Enabled, ZONE': ('Alle Module Typ CTRL aus Gruppe eingeschaltet', False, 'parsing_stage2'),
    'Sounders Disabled': ('Akustik ab', False, 'parsing_stage2'),
    'Sounders Enabled': ('Akustik an', False, 'parsing_stage2'),
    '(DISABLED) FIRE': ('FEUER abgeschalteter Melder', True, 'parsing_stage4'),
    'Remote Fire Output Disabled': ('Abschaltung: Brandfall-Steuerungen', False, 'parsing_stage2'),
    'Remote Fire Output Enabled': ('Einschaltung: Brandfall-Steuerungen', False, 'parsing_stage2'),
    'Remote Fire Output Activated': ('ÜE ausgelöst', False, 'parsing_stage2'),
    'Fault Relay Disabled': ('Sammelstörungsrelais abgeschaltet', False, 'parsing_stage2'),
    'Fault Relay Enabled': ('Sammelstörungsrelais eingeschaltet', False, 'parsing_stage2'),
    'SYSTEM RESET': ('Zentrale zurückgesetzt', False, 'parsing_stage2'),
    'MUTE INTERNAL BUZZER': ('Summer aus', False, 'parsing_stage2'),
    'SILENCE SOUNDERS': ('Akustik aus', False, 'parsing_stage2'),
    'POWER RESTART': ('Prozessor-NEUSTART', False, 'parsing_stage2'),
    'CONTROL MATRIX ENTRY CREATED': ('Steuermatrix: Eintrag hinzugefügt', False, 'parsing_stage2'),
    'EDITED CHANGES CONFIRMED': ('Änderungen gespeichert', False, 'parsing_stage2'),
    'Loop 1 Dev#0 Present': ('Ring 1 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Loop 2 Dev#0 Present': ('Ring 2 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Loop 3 Dev#0 Present': ('Ring 3 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Loop 4 Dev#0 Present': ('Ring 4 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Loop 5 Dev#0 Present': ('Ring 5 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Loop 6 Dev#0 Present': ('Ring 6 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Loop 7 Dev#0 Present': ('Ring 7 Adresse #0 vorhanden', False, 'parsing_stage2'),
    'Loop 8 Dev#0 Present': ('Ring 8 Adresse #0 vorhanden', False, 'parsing_stage2'),
    '(disabled/test) FAULT': ('STÖRUNG abgeschalteter/Test-Melder', True, 'parsing_stage4'),
    '** FIRE **': ('FEUERALARM', True, 'parsing_stage4'),
    'return from FIRE': ('Rückmeldung: FEUER beendet', True, 'parsing_stage4'),
    'return from FAULT': ('Rückmeldung: STÖRUNG beendet', True, 'parsing_stage4'),
    'MODULE OPEN CIRCUIT': ('Modul-Leitungsunterbrechung', True, 'parsing_stage4'),
    'Module Load SHORT CCT.': ('Kurzschluss Modul-Last', True, 'parsing_stage4'),
    'NO REPLY/MISSING': ('KEINE ANTWORT/ELEMENT FEHLT', True, 'parsing_stage4'),
    'restored after MISSING': ('Wieder Vorhanden', True, 'parsing_stage4'),
    'DUPLICATE Address': ('FEHLER: ADRESSE DOPPELT VERGEBEN', True, 'parsing_stage4'),
    'TEST activation': ('TEST aktiviert: Modul', True, 'parsing_stage4'),
    'REMOVED under test/disablement': ('Melder ABGESCHALTET', True, 'parsing_stage4'),
}

PATTERN = (
    # pattern 0: erste Zeile
    re.compile(
        r'(?P<lognr>[0-9]*?):\s*'
        r'(?P<wochentag>...)\s*'
        r'(?P<datum>[0-9]{2}-...-[0-9]{2})\s*'
        r'(?P<uhrzeit>[0-9]{2}:[0-9]{2}:[0-9]{2}):\s*'
        r'(((?P<valueevent>[^0-9\n]*)\s+(?P<value>\d+)%?)|(?P<event>.+))?'
    ),
    # pattern 1: 2.Zeile: MG/EM (deutsch und englisch)
    re.compile(
        r"""
        \s*(
        (?P<node>\D*?)\s
        ((?P<nodenr>\d*)\s)?
        (?P<nodetext>.*?):\s*)?(((?:R|L)
        (?P<loop>\d*)\s*
        (?P<hwtyp>(Meld\.)|(Mod\.)|(Mod)|(Sens\.)|(Sens))\ *
        (?P<adr>\d*)(
        (?P<sep>\s-\s(?:Gruppe|Zone\s*(?P<zonenr>\d*)))\s*
        (?P<mg>\d*).
        (?P<em>\d*)?(\s*-\s)?)?\s*
        (?P<typ>.*))|(
        (?P<grp>Gruppe\s)?(?(grp)
        (?P<meg>\d*)|)\s*
        (?P<grpevent>.*?)(\s
        (?P<object>\d+))?$))
        """,
        re.IGNORECASE | re.UNICODE | re.VERBOSE
    ),
    # pattern 2: 3.Zeile: Gruppentext
    re.compile(r'Grup.:(?P<mgtext>.*)\s*'),
    # pattern 3: 3. o. 4. Zeile: Gruppentext oder Meldertext & Messwert
    re.compile(
        r'(?P<ort>Ort: )?(?(ort)(?P<emtext>.*)(?= Messw\.:|(?<!%)$))'
        r'((?P<mw>(\A| )Messw\.:\s*)(?P<mw2>\d*)%)?'
    ),
    # pattern 4: MG, EM etc aus Ausdruck extrahieren
    re.compile(
        r'.*R(?P<loop>.*) M.* (?P<adr>\d*) - Gruppe (?P<mg>\d*)/(?P<em>\d*)'
        r' - (?P<typ>\S*)\s*(Ort:\s*(?P<emtext>.*?)\s*)?'
        r'MW.:\s*(?P<mw>[0-9]*)%.*$'
    ),
    # pattern 5: MG, EM etc aus Ausdruck extrahieren
    re.compile(
        r'.*R(?P<loop>.*) M.* (?P<adr>\d*) - Gruppe '
        r'(?P<mg>\d*)/(?P<em>\d*) - (?P<typ>\S*)\s*'
    ),
    # pattern 6: MW bei Ausdruck in zweiter Kopfzeile
    re.compile(r'Messwert.*?\s*(?P<mw>\d*)%'),
)

COLUMNS = (
    ATLColumn(
        id='lognr',
        title='LogNr',
        value_getter='lognr',
        width=80,
        min_width=40
    ),
    ATLColumn(
        id='wochentag',
        title='Wochentag',
        value_getter='wochentag',
        width=40,
        min_width=40,
        align='center'
),
    ATLColumn(
        id='datum',
        title='Datum',
        value_getter='datum',
        width=50,
        min_width=40,
        string_converter='%d.%m.%Y',
        align='center'
    ),
    ATLColumn(
        id='uhrzeit',
        title='Uhrzeit',
        value_getter='uhrzeit',
        width=50,
        min_width=40,
        string_converter='%X',
        align='center'
        # sortFunc=sortByTime
    ),
    ATLColumn(
        id='event',
        title='Ereignis',
        value_getter='event',
        width=140,
        min_width=40
    ),
    ATLColumn(
        id='mg',
        title='MG',
        value_getter='mg',
        width=40,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        id='em',
        title='EM',
        value_getter='em',
        width=40,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        id='typ',
        title='Typ',
        value_getter='typ',
        width=50,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        id='hwtyp',
        title='HWTyp',
        value_getter='hwtyp',
        width=40,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        id='ring',
        title='Ring',
        value_getter='loop',
        width=40,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        id='adresse',
        title='Adresse',
        value_getter='adr',
        width=40,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        id='gruppentext',
        title='Gruppentext',
        value_getter='mgtext',
        width=140,
        min_width=40
    ),
    ATLColumn(
        id='meldertext',
        title='Meldertext',
        value_getter='emtext',
        width=140,
        min_width=40
    ),
    ATLColumn(
        id='meßwert',
        title='Meßwert',
        value_getter='mw',
        width=40,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        id='hz/uz',
        title='HZ/UZ',
        value_getter='node',
        width=40,
        min_width=40,
    ),
    ATLColumn(
        id='hz/uz-nr',
        title='HZ/UZ-Nr',
        value_getter='nodenr',
        width=40,
        min_width=40,
        align='center'
    ),
    ATLColumn(
        id='hz/uz-text',
        title='HZ/UZ-Text',
        value_getter='nodetext',
        width=80,
        min_width=40
    ),
    ATLColumn(
        id='zusätzliche infos',
        title='zusätzliche Infos',
        value_getter='info',
        width=100,
        min_width=40,
        # font=wx.SystemSettings_GetFont(wx.SYS_ANSI_FIXED_FONT)
    ),
)
