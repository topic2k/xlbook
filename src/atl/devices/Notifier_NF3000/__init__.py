# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re
from ...gui.ObjectListView2 import ColumnDefn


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
    # ------------  Bekannte Meldungen  ------------
    'ÜE gelöscht': ('ÜE gelöscht', False),
    'ÜE-Auslösung': ('ÜE-Auslösung', False),
    'SYSTEM-STÖRUNG': ('System-Störung', False),
    'STÖRUNG ELEMENT': ('Störung Element', False),
    'STÖRUNG AKKU': ('Akkustoerung', False),
    'STÖRUNG LADEGERÄT': ('Ladegeraetstoerung', False),
    'STÖRUNG NETZTEIL': ('Netzteilstoerung', False),
    'ZENTRALEN-TEST': ('Zentralen-Test', False),
    'ÜBERTRAGUNGS-STÖRUNG': ('Übertragungsstörung', False),
    'Spannung Netzteil zu hoch': ('Spannung Netzteil zu hoch', False),
    'ZENTRALE ZURÜCKSETZEN': ('Reset', False),
    'System-Fehler': ('System-Fehler', False),
    'TAG-BETRIEB': ('TAG-BETRIEB', False),
    'Drahtbruch ÜE-Ausgang': ('Drahtbruch: ÜE-Ausgang', False),
    'Kurzschluß ÜE-Ausgang': ('Kurzschluß: ÜE-Ausgang', False),
    'Störung ÜE-Ausgang': ('Störung: ÜE-Ausgang', False),
    'Kurzschluß Akustik': ('Kurzschluß: Akustik', False),
    'Störung Akustik': ('Störung: Akustik', False),
    'Störung Übertragungspegel': ('Störung: Übertragungspegel', False),
    'ÜE gelöscht': ('ÜE gelöscht', False),
    'ÜE-Auslösung': ('ÜE-Auslösung', False),
    'SYSTEM-STÖRUNG': ('System-Störung', False),
    'STÖRUNG ELEMENT': ('Störung Element', False),
    'Drahtbruch: ÜE-Ausgang': ('Drahtbruch: ÜE-Ausgang', False),
    'Kurzschluß: ÜE-Ausgang': ('Kurzschluß: ÜE-Ausgang', False),
    'Störung: ÜE-Ausgang': ('Störung: ÜE-Ausgang', False),
    'Drahtbruch ÜE-Ausgang': ('Drahtbruch: ÜE-Ausgang', False),
    'Kurzschluß ÜE-Ausgang': ('Kurzschluß: ÜE-Ausgang', False),
    'Störung ÜE-Ausgang': ('Störung: ÜE-Ausgang', False),
    'Kurzschluß: Akustik': ('Kurzschluß: Akustik', False),
    'Störung: Akustik': ('Störung: Akustik', False),
    'Kurzschluß Akustik': ('Kurzschluß: Akustik', False),
    'Störung Akustik': ('Störung: Akustik', False),
    'Störung: Übertragungspegel': ('Störung: Übertragungspegel', False),
    'Störung Übertragungspegel': ('Störung: Übertragungspegel', False),
    'Adresse #0 vorhanden': ('Adresse #0 vorhanden', False),
    'Ringelem. & LIB-Soft inkompatibel': ('Ringelem. & LIB-Soft inkompatibel', False),
    'Kurzschluß': ('Kurzschluß', False),
    'STÖRUNG AKKU': ('Akkustoerung', False),
    'STÖRUNG LADEGERÄT': ('Ladegeraetstoerung', False),
    'STÖRUNG NETZTEIL': ('Netzteilstoerung', False),
    'ZENTRALEN-TEST': ('Zentralen-Test', False),
    'ÜBERTRAGUNGS-STÖRUNG': ('Übertragungsstörung', False),
    'Spannung Netzteil zu hoch': ('Spannung Netzteil zu hoch', False),
    'ZENTRALE ZURÜCKSETZEN': ('Reset', False),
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
    'AUSFALL RING': ('Ausfall Ring', False),
    'BMZ-Deckel entfernt': ('BMZ-Deckel entfernt', False),
    'BMZ-Deckel wieder vorhanden': ('BMZ-Deckel wieder vorhanden', False),
    'Doppelte Netzwerkgruppe': ('Doppelte Netzwerkgruppe', False),
    'Drahtbruch: Akustik': ('Drahtbruch: Akustik', False),
    'Drahtbruch: Akustik 1': ('Drahtbruch: Akustik 1', False),
    'Drahtbruch: Akustik 2': ('Drahtbruch: Akustik 2', False),
    'Drahtbruch: Akustik 3': ('Drahtbruch: Akustik 3', False),
    'Drahtbruch: Akustik 4': ('Drahtbruch: Akustik 4', False),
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
    'Modul Netzteil-Störung': ('Modul Netzteil-Störung', True, 'parsing_stage4'),
    'MODUL NICHT ABGESCHLOSSEN/STÖRUNG': ('Störung Element', True, 'parsing_stage4'),
    'Neues Ringelement ENTFERNT': ('Neues Ringelement entfernt', True, 'parsing_stage4'),
    'Neues Ringelement HINZUGEFÜGT': ('Neues Ringelement hinzugefügt', True, 'parsing_stage4'),
    'NEUSTART-AKUSTIK': ('Neustart Akustik', False),
    'Niedrige Spannung Akku': ('niedrige Akkuspannung', False),
    'Niedrige Spannung externes Netzteil': ('Niedrige Spannung externes Netzteil', False),
    'OPAL: Fehler Konfiguration Element': ('OPAL: Fehler Konfiguration Element', True, 'parsing_stage4'),
    "OPAL STUCK RAL10's INTERRUPT": ("OPAL STUCK RAL10's INTERRUPT", False),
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
    'Störung Leitung Löschanlage': ('Störung Leitung Löschanlage', False),
    'Störung Leitung': ('Störung Leitung', False),
    'Störung Löschanlage': ('Störung Löschanlage', False),
    'Störung Netzteil: AUX-Spannung zu hoch': ('Störung Netzteil: AUX-Spannung zu hoch', False),
    'Störung Ringleitungstreibermodul': ('Störung Ringleitungstreibermodul', True, 'parsing_stage4'),
    'Störung Steuer-Element': ('Störung Steuer-Element', True, 'parsing_stage4'),
    'Störung Übertragungsweg zum Netzteil': ('Störung Übertragungsweg zum Netzteil', False),
    'STÖRUNG, GRUPPE': ('Störung Gruppe', False),
    'Störung: Akustik 1': ('Störung: Akustik 1', False),
    'Störung: Akustik 2': ('Störung: Akustik 2', False),
    'Störung: Akustik 3': ('Störung: Akustik 3', False),
    'Störung: Akustik 4': ('Störung: Akustik 4', False),
    'Störung: Drucker': ('Störung Drucker', False),
    'STÖRUNG: FIBS': ('Störung FIBS', False),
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

PATTERN = (
    # pattern 0: erste Zeile
    re.compile(
        r'(?P<LogNr>[0-9]*?):\s*'
        r'(?P<Wochentag>...)\s*'
        r'(?P<Datum>[0-9]{2}-...-[0-9]{2})\s*'
        r'(?P<Uhrzeit>[0-9]{2}:[0-9]{2}:[0-9]{2}):\s*'
        r'(((?P<ValueEvent>[^0-9\n]*)\s+(?P<Value>\d+)%?)|(?P<event>.+))?'
    ),
    # pattern 1: 2.Zeile: MG/EM
    re.compile(
        r"""
        \s*(
        (?P<Node>\D*?)\s
        ((?P<NodeNr>\d*)\s)?
        (?P<NodeText>.*?):\s*)?((R
        (?P<Loop>\d*)\s*
        (?P<HWTyp>(Meld\.)|(Mod\.))\s*
        (?P<Adr>\d*)(
        (?P<sep>\s-\sGruppe)\s*
        (?P<MG>\d*).
        (?P<EM>\d*)?(\s*-\s)?)?\s*
        (?P<Typ>.*))|(
        (?P<Grp>Gruppe\s)?(?(Grp)
        (?P<MeG>\d*)|)\s*
        (?P<GrpEvent>.*?)(\s
        (?P<Object>\d+))?$))
        """,
        re.IGNORECASE | re.UNICODE | re.VERBOSE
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

COLUMNS = (
    ColumnDefn(
        name='LogNr',
        title='LogNr',
        value_getter='LogNr',
        width=80,
        minimum_width=40
    ),
    ColumnDefn(
        title='Wochentag',
        value_getter='Wochentag',
        width=40,
        minimum_width=40
    ),
    ColumnDefn(
        title='Datum',
        value_getter='Datum',
        width=50,
        minimum_width=40,
        string_converter='%d.%m.%Y',
    ),
    ColumnDefn(
        title='Uhrzeit',
        value_getter='Uhrzeit',
        width=50,
        minimum_width=40,
        string_converter='%X',
        # sortFunc=sortByTime
    ),
    ColumnDefn(
        title='Ereignis',
        value_getter='event',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='MG',
        value_getter='MG',
        width=40,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='EM',
        value_getter='EM',
        width=40,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='Typ',
        value_getter='Typ',
        width=50,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='HWTyp',
        value_getter='HWTyp',
        width=40,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='Ring',
        value_getter='Loop',
        width=40,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='Adresse',
        value_getter='Adr',
        width=40,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='Gruppentext',
        value_getter='MGText',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='Meldertext',
        value_getter='EMText',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='Meßwert',
        value_getter='MW',
        width=40,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='HZ/UZ',
        value_getter='Node',
        width=40,
        minimum_width=40
    ),
    ColumnDefn(
        'HZ/UZ-Nr',
        value_getter='NodeNr',
        width=40,
        minimum_width=40,
        align='center'
    ),
    ColumnDefn(
        title='HZ/UZ-Text',
        value_getter='NodeText',
        width=80,
        minimum_width=40
    ),
    ColumnDefn(
        title='zusätzliche Infos',
        value_getter='Info',
        width=100,
        minimum_width=40,
        # font=wx.SystemSettings_GetFont(wx.SYS_ANSI_FIXED_FONT)
    ),
)
