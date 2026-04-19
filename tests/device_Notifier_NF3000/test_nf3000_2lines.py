# -*- coding: utf-8 -*-
import pytest
from atl.devices.Notifier_NF3000.parser import Parser


class NotifierTestParser(Parser):
    def __init__(self):
        super().__init__(None, None)
        self.posted_entries = []
    
    def post_new_entry(self, entry):
        self.posted_entries.append(entry)

    def post_app_msg(self, app_msg, reset_parser=True):
        # In tests, we don't want to try sending to a pipe
        pass


@pytest.fixture
def parser():
    return NotifierTestParser()


@pytest.mark.parametrize("event_key, lines, expected_data, is_synthetic", [
    ('AE-Akustik: CPU Störung',
     [
         '65524: Die 16-Sep-14 00:00:04:',
         'AE-Akustik: CPU Störung'
     ],
     {
         'event': 'AE-Akustik: CPU Störung',
         'LogNr': '65524',
         'Wochentag': 'Die',
         'Datum': '16-Sep-14',
         'Uhrzeit': '00:00:04'
     }, False),
    ('Abschaltung: Brandfall-Steuerungen',
     [
         '65200: Mon 23-Mrz-15 16:02:14:',
         'ZENTRALE 1 Produktion LB 1:Abschaltung: Brandfall-Steuerungen'
     ],
     {
         'event': 'Abschaltung: Brandfall-Steuerungen',
         'LogNr': '65200',
         'Wochentag': 'Mon',
         'Datum': '23-Mrz-15',
         'Uhrzeit': '16:02:14',
         'Node': 'ZENTRALE',
         'NodeNr': '1',
         'NodeText': 'Produktion LB 1'
     }, False),
    ('Akustische Signale AB',
     [
         '09524: Mit 25-Mrz-09 15:29:00:',
         'HAUPTZENTRALE Hauptzentrale:Akustische Signale AB'
     ],
     {
         'event': 'Akustik ab',
         'LogNr': '09524',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '15:29:00',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale'
     }, False),
    ('Akustische Signale AN',
     [
         '09521: Mit 25-Mrz-09 15:28:52:',
         'HAUPTZENTRALE Hauptzentrale:Akustische Signale AN'
     ],
     {
         'event': 'Akustik an',
         'LogNr': '09521',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '15:28:52',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale'
     }, False),
    ('BMZ-Deckel entfernt',
     [
         '09113: Mit 25-Mrz-09 08:00:12:',
         'HAUPTZENTRALE Hauptzentrale:BMZ-Deckel entfernt'
     ],
     {
         'event': 'BMZ-Deckel entfernt',
         'LogNr': '09113',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '08:00:12',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale'
     }, False),
    ('BMZ-Deckel wieder vorhanden',
     [
         '09528: Mit 25-Mrz-09 15:31:50:',
         'HAUPTZENTRALE Hauptzentrale:BMZ-Deckel wieder vorhanden'
     ],
     {
         'event': 'BMZ-Deckel wieder vorhanden',
         'LogNr': '09528',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '15:31:50',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale'
     }, False),
    ('Doppelte Netzwerkgruppe',
     [
         '00557: Mit 29-Apr-15 13:49:10:',
         'ZENTRALE 2 BMZ Verwaltung, Halle 1+2:Doppelte Netzwerkgruppe'
     ],
     {
         'event': 'Doppelte Netzwerkgruppe',
         'LogNr': '00557',
         'Wochentag': 'Mit',
         'Datum': '29-Apr-15',
         'Uhrzeit': '13:49:10',
         'Node': 'ZENTRALE',
         'NodeNr': '2',
         'NodeText': 'BMZ Verwaltung, Halle 1+2'
     }, False),
    ('Drahtbruch: Akustik',
     [
         '64997: Mon 30-Okt-06 00:00:04:',
         'Drahtbruch: Akustik 2'
     ],
     {
         'event': 'Drahtbruch: Akustik 2',
         'LogNr': '64997',
         'Wochentag': 'Mon',
         'Datum': '30-Okt-06',
         'Uhrzeit': '00:00:04',
         'MG': 'intern',
         'EM': 'AE 2',
         'Typ': 'Akustik'
     }, False),
    ('Drahtbruch: ÜE-Ausgang 1',
     [
         '64996: Mon 30-Okt-06 00:00:04:',
         'Drahtbruch: ÜE-Ausgang 1'
     ],
     {
         'event': 'Drahtbruch: ÜE-Ausgang 1',
         'LogNr': '64996',
         'Wochentag': 'Mon',
         'Datum': '30-Okt-06',
         'Uhrzeit': '00:00:04'
     }, False),
    ('Drahtbruch: ÜE-Ausgang 2',
     [
         '65476: Fre 01-Jun-12 00:00:04:',
         'Drahtbruch: ÜE-Ausgang 2'
     ],
     {
         'event': 'Drahtbruch: ÜE-Ausgang 2',
         'LogNr': '65476',
         'Wochentag': 'Fre',
         'Datum': '01-Jun-12',
         'Uhrzeit': '00:00:04'
     }, False),
    ('Drahtbruch: ÜE-Ausgang 3',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Drahtbruch: ÜE-Ausgang 3'
     ],
     {
         'event': 'Drahtbruch: ÜE-Ausgang 3',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Drahtbruch: ÜE-Ausgang 4',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Drahtbruch: ÜE-Ausgang 4'
     ],
     {
         'event': 'Drahtbruch: ÜE-Ausgang 4',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Einschaltung: Brandfall-Steuerungen',
     [
         '65179: Mon 23-Mrz-15 16:01:22:',
         'ZENTRALE 1 Produktion LB 1:Einschaltung: Brandfall-Steuerungen'
     ],
     {
         'event': 'Einschaltung: Brandfall-Steuerungen',
         'LogNr': '65179',
         'Wochentag': 'Mon',
         'Datum': '23-Mrz-15',
         'Uhrzeit': '16:01:22',
         'Node': 'ZENTRALE',
         'NodeNr': '1',
         'NodeText': 'Produktion LB 1'
     }, False),
    ('Erdschluß',
     [
         '65247: Mon 30-Okt-06 00:01:04:',
         'Erdschluß'
     ],
     {
         'event': 'Erdschluß',
         'LogNr': '65247',
         'Wochentag': 'Mon',
         'Datum': '30-Okt-06',
         'Uhrzeit': '00:01:04'
     }, False),
    ('Gruppenzuweisung fehlerhaft',
     [
         '00076: Son 02-Feb-14 01:08:14:',
         'Gruppe 335 Gruppenzuweisung fehlerhaft'
     ],
     {
         'event': 'Gruppenzuweisung fehlerhaft',
         'LogNr': '00076',
         'Wochentag': 'Son',
         'Datum': '02-Feb-14',
         'Uhrzeit': '01:08:14',
         'MG': '335'
     }, False),
    ('HAUPTZENTRALE  AN',
     [
         '11262: Die 23-Jun-09 17:10:06:',
         'HAUPTZENTRALE  AN'
     ],
     {
         'event': 'HAUPTZENTRALE  AN',
         'LogNr': '11262',
         'Wochentag': 'Die',
         'Datum': '23-Jun-09',
         'Uhrzeit': '17:10:06'
     }, False),
    ('ID²net: Fehler Verbindung Kanal',
     [
         '00012: Die 31-Mrz-15 00:02:18:',
         'ZENTRALE 1 Produktion LB 1:ID²net: Fehler Verbindung Kanal 2'
     ],
     {
         'event': 'ID²net: Fehler Verbindung',
         'LogNr': '00012',
         'Wochentag': 'Die',
         'Datum': '31-Mrz-15',
         'Uhrzeit': '00:02:18',
         'Node': 'ZENTRALE',
         'NodeNr': '1',
         'NodeText': 'Produktion LB 1',
         'MG': 'Kanal 2',
         'EM': 'Node 1',
         'Typ': 'ID²net'
     }, False),
    ('ID²net: Laufzeitfehler',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'ID²net: Laufzeitfehler'
     ],
     {
         'event': 'ID²net: Laufzeitfehler',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('ID²net: Timeout Netzwerk-Überlastung',
     [
         '00638: Mit 29-Apr-15 15:11:26:',
         'ZENTRALE 2 BMZ Verwaltung, Halle 1+2:ID²net: Timeout Netzwerk-Überlastung'
     ],
     {
         'event': 'ID²net: Timeout Netzwerk-Überlastung',
         'LogNr': '00638',
         'Wochentag': 'Mit',
         'Datum': '29-Apr-15',
         'Uhrzeit': '15:11:26',
         'Node': 'ZENTRALE',
         'NodeNr': '2',
         'NodeText': 'BMZ Verwaltung, Halle 1+2'
     }, False),
    ('ID²net:doppelt.Netzwerkknoten',
     [
         '00666: Mit 29-Apr-15 15:24:26:',
         'ZENTRALE 2 BMZ Verwaltung, Halle 1+2:ID²net:doppelt.Netzwerkknoten 2'
     ],
     {
         'event': 'ID²net:doppelt.Netzwerkknoten',
         'LogNr': '00666',
         'Wochentag': 'Mit',
         'Datum': '29-Apr-15',
         'Uhrzeit': '15:24:26',
         'Node': 'ZENTRALE',
         'NodeNr': '2',
         'NodeText': 'BMZ Verwaltung, Halle 1+2'
     }, False),
    ('Konfig. erfordert Erweiterungkarte',
     [
         '64975: Don 26-Okt-06 00:10:22:',
         'Konfig. erfordert Erweiterungkarte'
     ],
     {
         'event': 'Konfig. erfordert Erweiterungkarte',
         'LogNr': '64975',
         'Wochentag': 'Don',
         'Datum': '26-Okt-06',
         'Uhrzeit': '00:10:22'
     }, False),
    ('Kurzschluß: Akustik 1',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Kurzschluß: Akustik 1'
     ],
     {
         'event': 'Kurzschluß: Akustik 1',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Kurzschluß: Akustik 2',
     [
         '65036: Fre 12-Dez-14 08:07:42:',
         'Kurzschluß: Akustik 2'
     ],
     {
         'event': 'Kurzschluß: Akustik 2',
         'LogNr': '65036',
         'Wochentag': 'Fre',
         'Datum': '12-Dez-14',
         'Uhrzeit': '08:07:42'
     }, False),
    ('Kurzschluß: Akustik 3',
     [
         '65037: Fre 12-Dez-14 08:07:42:',
         'Kurzschluß: Akustik 3'
     ],
     {
         'event': 'Kurzschluß: Akustik 3',
         'LogNr': '65037',
         'Wochentag': 'Fre',
         'Datum': '12-Dez-14',
         'Uhrzeit': '08:07:42'
     }, False),
    ('Kurzschluß: Akustik 4',
     [
         '65038: Fre 12-Dez-14 08:07:44:',
         'Kurzschluß: Akustik 4'
     ],
     {
         'event': 'Kurzschluß: Akustik 4',
         'LogNr': '65038',
         'Wochentag': 'Fre',
         'Datum': '12-Dez-14',
         'Uhrzeit': '08:07:44'
     }, False),
    ('Kurzschluß: ÜE-Ausgang 1',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Kurzschluß: ÜE-Ausgang 1'
     ],
     {
         'event': 'Kurzschluß: ÜE-Ausgang 1',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Kurzschluß: ÜE-Ausgang 2',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Kurzschluß: ÜE-Ausgang 2'
     ],
     {
         'event': 'Kurzschluß: ÜE-Ausgang 2',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Kurzschluß: ÜE-Ausgang 3',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Kurzschluß: ÜE-Ausgang 3'
     ],
     {
         'event': 'Kurzschluß: ÜE-Ausgang 3',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Kurzschluß: ÜE-Ausgang 4',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Kurzschluß: ÜE-Ausgang 4'
     ],
     {
         'event': 'Kurzschluß: ÜE-Ausgang 4',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Löschanlage ausgelöst',
     [
         '65332: Die 24-Mrz-15 14:15:52:   Löschanlage ausgelöst',
         'ZENTRALE 3 Materiallager LB 3:R1 Mod. 70 - Gruppe8003/01 AUX.'
     ],
     {
         'event': 'Löschanlage ausgelöst',
         'LogNr': '65332',
         'Wochentag': 'Die',
         'Datum': '24-Mrz-15',
         'Uhrzeit': '14:15:52',
         'Node': 'ZENTRALE',
         'NodeNr': '3',
         'NodeText': 'Materiallager LB 3',
         'Loop': '1',
         'HWTyp': 'Mod.',
         'Adr': '70',
         'MG': '8003',
         'EM': '01',
         'Typ': 'AUX.'
     }, False),
    ('Melderanzahl der Gruppe fehlerhaft',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Melderanzahl der Gruppe fehlerhaft'
     ],
     {
         'event': 'Melderanzahl einer Gruppe fehlerhaft',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Meldernummerzuweisung fehlerhaft',
     [
         '\x1ba\x1b`08126: Don 05-Mrz-09 15:21:10:',
         'ZENTRALE 3 BMZ NA-Gebäude:Meldernummerzuweisung fehlerhaft'
     ],
     {
         'event': 'Meldernummerzuweisung fehlerhaft',
         'LogNr': '08126',
         'Wochentag': 'Don',
         'Datum': '05-Mrz-09',
         'Uhrzeit': '15:21:10',
         'Node': 'ZENTRALE',
         'NodeNr': '3',
         'NodeText': 'BMZ NA-Gebäude'
     }, False),
    ('Niedrige Spannung Akku',
     [
         '64988: Don 26-Okt-06 18:38:14:',
         'Niedrige Spannung Akku'
     ],
     {
         'event': 'niedrige Akkuspannung',
         'LogNr': '64988',
         'Wochentag': 'Don',
         'Datum': '26-Okt-06',
         'Uhrzeit': '18:38:14'
     }, False),
    ('Niedrige Spannung externes Netzteil',
     [
         '65044: Mit 07-Jan-15 10:59:52:',
         'Niedrige Spannung externes Netzteil'
     ],
     {
         'event': 'Niedrige Spannung externes Netzteil',
         'LogNr': '65044',
         'Wochentag': 'Mit',
         'Datum': '07-Jan-15',
         'Uhrzeit': '10:59:52'
     }, False),
    ("OPAL STUCK RAL10's INTERRUPT",
     [
         '001: Mon 19-Apr-26 12:00:00:',
         "OPAL STUCK RAL10's INTERRUPT"
     ],
     {
         'event': "OPAL STUCK RAL10's INTERRUPT",
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('PASSWORT-MISSBRAUCH',
     [
         '06753: Die 12-Nov-13 11:25:04:',
         'ZENTRALE 1 BMZ Gate:PASSWORT-MISSBRAUCH'
     ],
     {
         'event': 'Passwort-Missbrauch',
         'LogNr': '06753',
         'Wochentag': 'Die',
         'Datum': '12-Nov-13',
         'Uhrzeit': '11:25:04',
         'Node': 'ZENTRALE',
         'NodeNr': '1',
         'NodeText': 'BMZ Gate'
     }, False),
    ('PROZESSOR-NEUSTART',
     [
         '09306: Mit 25-Mrz-09 13:12:08:',
         'FERNBEDIENFELD 2 Sozialtrakt Halle 8:PROZESSOR-NEUSTART'
     ],
     {
         'event': 'Prozessor-Neustart',
         'LogNr': '09306',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '13:12:08',
         'Node': 'FERNBEDIENFELD',
         'NodeNr': '2',
         'NodeText': 'Sozialtrakt Halle 8'
     }, False),
    ('QUITTUNG/SUMMER AUS',
     [
         '08995: Die 16-Jun-09 12:26:30:',
         'ZENTRALE 3 BMZ NA-Gebäude:QUITTUNG/SUMMER AUS'
     ],
     {
         'event': 'Summer aus',
         'LogNr': '08995',
         'Wochentag': 'Die',
         'Datum': '16-Jun-09',
         'Uhrzeit': '12:26:30',
         'Node': 'ZENTRALE',
         'NodeNr': '3',
         'NodeText': 'BMZ NA-Gebäude'
     }, False),
    ('Ring 1 Adresse #0 vorhanden',
     [
         '65450: Mit 03-Jun-09 00:00:20:',
         'Ring 1 Adresse #0 vorhanden'
     ],
     {
         'event': 'Ring 1 Adresse #0 vorhanden',
         'LogNr': '65450',
         'Wochentag': 'Mit',
         'Datum': '03-Jun-09',
         'Uhrzeit': '00:00:20'
     }, False),
    ('Ring 1 Kurzschluß',
     [
         '65326: Don 05-Mrz-09 21:45:22:',
         'Ring 1 Kurzschluß'
     ],
     {
         'event': 'Ring 1 Kurzschluß',
         'LogNr': '65326',
         'Wochentag': 'Don',
         'Datum': '05-Mrz-09',
         'Uhrzeit': '21:45:22'
     }, False),
    ('Ring 1 Ringelem. & LIB-Soft inkompatibel',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 1 Ringelem. & LIB-Soft inkompatibel'
     ],
     {
         'event': 'Ring 1 Ringelem. & LIB-Soft inkompatibel',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 1 Störung: Übertragungspegel',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 1 Störung: Übertragungspegel'
     ],
     {
         'event': 'Ring 1 Störung: Übertragungspegel',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 2 Adresse #0 vorhanden',
     [
         '65350: Die 13-Aug-13 12:59:12:',
         'Ring 2 Adresse #0 vorhanden'
     ],
     {
         'event': 'Ring 2 Adresse #0 vorhanden',
         'LogNr': '65350',
         'Wochentag': 'Die',
         'Datum': '13-Aug-13',
         'Uhrzeit': '12:59:12'
     }, False),
    ('Ring 2 Kurzschluß',
     [
         '65336: Mit 25-Mrz-15 23:21:20:',
         'ZENTRALE 2 Alkohollager LB 2:Ring 2 Kurzschluß'
     ],
     {
         'event': 'Ring 2 Kurzschluß',
         'LogNr': '65336',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-15',
         'Uhrzeit': '23:21:20',
         'Node': 'ZENTRALE',
         'NodeNr': '2',
         'NodeText': 'Alkohollager LB 2'
     }, False),
    ('Ring 2 Ringelem. & LIB-Soft inkompatibel',
     [
         '02824: Mit 12-Mrz-14 10:43:00:',
         'Ring 2 Ringelem. & LIB-Soft inkompatibel'
     ],
     {
         'event': 'Ring 2 Ringelem. & LIB-Soft inkompatibel',
         'LogNr': '02824',
         'Wochentag': 'Mit',
         'Datum': '12-Mrz-14',
         'Uhrzeit': '10:43:00'
     }, False),
    ('Ring 2 Störung: Übertragungspegel',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 2 Störung: Übertragungspegel'
     ],
     {
         'event': 'Ring 2 Störung: Übertragungspegel',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 3 Adresse #0 vorhanden',
     [
         '00683: Fre 15-Jan-10 17:03:24:',
         'Ring 3 Adresse #0 vorhanden'
     ],
     {
         'event': 'Ring 3 Adresse #0 vorhanden',
         'LogNr': '00683',
         'Wochentag': 'Fre',
         'Datum': '15-Jan-10',
         'Uhrzeit': '17:03:24'
     }, False),
    ('Ring 3 Kurzschluß',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 3 Kurzschluß'
     ],
     {
         'event': 'Ring 3 Kurzschluß',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 3 Ringelem. & LIB-Soft inkompatibel',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 3 Ringelem. & LIB-Soft inkompatibel'
     ],
     {
         'event': 'Ring 3 Ringelem. & LIB-Soft inkompatibel',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 3 Störung: Übertragungspegel',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 3 Störung: Übertragungspegel'
     ],
     {
         'event': 'Ring 3 Störung: Übertragungspegel',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 4 Adresse #0 vorhanden',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 4 Adresse #0 vorhanden'
     ],
     {
         'event': 'Ring 4 Adresse #0 vorhanden',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 4 Kurzschluß',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 4 Kurzschluß'
     ],
     {
         'event': 'Ring 4 Kurzschluß',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 4 Ringelem. & LIB-Soft inkompatibel',
     [
         '01644: Mit 08-Jan-14 05:43:00:',
         'Ring 4 Ringelem. & LIB-Soft inkompatibel'
     ],
     {
         'event': 'Ring 4 Ringelem. & LIB-Soft inkompatibel',
         'LogNr': '01644',
         'Wochentag': 'Mit',
         'Datum': '08-Jan-14',
         'Uhrzeit': '05:43:00'
     }, False),
    ('Ring 4 Störung: Übertragungspegel',
     [
         '03103: Don 09-Sep-10 15:25:40:',
         'Ring 4 Störung: Übertragungspegel'
     ],
     {
         'event': 'Ring 4 Störung: Übertragungspegel',
         'LogNr': '03103',
         'Wochentag': 'Don',
         'Datum': '09-Sep-10',
         'Uhrzeit': '15:25:40'
     }, False),
    ('Ring 5 Adresse #0 vorhanden',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 5 Adresse #0 vorhanden'
     ],
     {
         'event': 'Ring 5 Adresse #0 vorhanden',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 5 Kurzschluß',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 5 Kurzschluß'
     ],
     {
         'event': 'Ring 5 Kurzschluß',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 5 Ringelem. & LIB-Soft inkompatibel',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 5 Ringelem. & LIB-Soft inkompatibel'
     ],
     {
         'event': 'Ring 5 Ringelem. & LIB-Soft inkompatibel',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 5 Störung: Übertragungspegel',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 5 Störung: Übertragungspegel'
     ],
     {
         'event': 'Ring 5 Störung: Übertragungspegel',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 6 Adresse #0 vorhanden',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 6 Adresse #0 vorhanden'
     ],
     {
         'event': 'Ring 6 Adresse #0 vorhanden',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 6 Kurzschluß',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 6 Kurzschluß'
     ],
     {
         'event': 'Ring 6 Kurzschluß',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 6 Ringelem. & LIB-Soft inkompatibel',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 6 Ringelem. & LIB-Soft inkompatibel'
     ],
     {
         'event': 'Ring 6 Ringelem. & LIB-Soft inkompatibel',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 6 Störung: Übertragungspegel',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 6 Störung: Übertragungspegel'
     ],
     {
         'event': 'Ring 6 Störung: Übertragungspegel',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 7 Adresse #0 vorhanden',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 7 Adresse #0 vorhanden'
     ],
     {
         'event': 'Ring 7 Adresse #0 vorhanden',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 7 Kurzschluß',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 7 Kurzschluß'
     ],
     {
         'event': 'Ring 7 Kurzschluß',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 7 Ringelem. & LIB-Soft inkompatibel',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 7 Ringelem. & LIB-Soft inkompatibel'
     ],
     {
         'event': 'Ring 7 Ringelem. & LIB-Soft inkompatibel',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 7 Störung: Übertragungspegel',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 7 Störung: Übertragungspegel'
     ],
     {
         'event': 'Ring 7 Störung: Übertragungspegel',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 8 Adresse #0 vorhanden',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 8 Adresse #0 vorhanden'
     ],
     {
         'event': 'Ring 8 Adresse #0 vorhanden',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 8 Kurzschluß',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 8 Kurzschluß'
     ],
     {
         'event': 'Ring 8 Kurzschluß',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 8 Ringelem. & LIB-Soft inkompatibel',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 8 Ringelem. & LIB-Soft inkompatibel'
     ],
     {
         'event': 'Ring 8 Ringelem. & LIB-Soft inkompatibel',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Ring 8 Störung: Übertragungspegel',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Ring 8 Störung: Übertragungspegel'
     ],
     {
         'event': 'Ring 8 Störung: Übertragungspegel',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('STEUERMATRIX: EINTRAG AUFGEHOBEN',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'STEUERMATRIX: EINTRAG AUFGEHOBEN'
     ],
     {
         'event': 'Steuermatrix: Eintrag aufgehoben',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('STEUERMATRIX: EINTRAG HINZUGEFÜGT',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'STEUERMATRIX: EINTRAG HINZUGEFÜGT'
     ],
     {
         'event': 'Steuermatrix: Eintrag hinzugefügt',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('STÖRUNG AKKU',
     [
         '09096: Mit 25-Mrz-09 07:11:58:',
         'HAUPTZENTRALE Hauptzentrale:STÖRUNG AKKU'
     ],
     {
         'event': 'Akkustoerung',
         'LogNr': '09096',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '07:11:58',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale'
     }, False),
    ('STÖRUNG LADEGERÄT',
     [
         '09100: Mit 25-Mrz-09 07:12:30:',
         'HAUPTZENTRALE Hauptzentrale:STÖRUNG LADEGERÄT'
     ],
     {
         'event': 'Ladegeraetstoerung',
         'LogNr': '09100',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '07:12:30',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale'
     }, False),
    ('STÖRUNG NETZTEIL',
     [
         '09098: Mit 25-Mrz-09 07:12:12:',
         'HAUPTZENTRALE Hauptzentrale:STÖRUNG NETZTEIL'
     ],
     {
         'event': 'Netzteilstoerung',
         'LogNr': '09098',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '07:12:12',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale'
     }, False),
    ('SYSTEM-STÖRUNG LIB-CPU Ring 2',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'SYSTEM-STÖRUNG LIB-CPU Ring 2'
     ],
     {
         'event': 'System-Störung'
     }, True),
    ('SYSTEM-STÖRUNG LIB-CPU Ring 3',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'SYSTEM-STÖRUNG LIB-CPU Ring 3'
     ],
     {
         'event': 'System-Störung'
     }, True),
    ('SYSTEM-STÖRUNG LIB-CPU Ring 4',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'SYSTEM-STÖRUNG LIB-CPU Ring 4'
     ],
     {
         'event': 'System-Störung'
     }, True),
    ('SYSTEM-STÖRUNG LIB-CPU Ring 5',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'SYSTEM-STÖRUNG LIB-CPU Ring 5'
     ],
     {
         'event': 'System-Störung'
     }, True),
    ('SYSTEM-STÖRUNG LIB-CPU Ring 6',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'SYSTEM-STÖRUNG LIB-CPU Ring 6'
     ],
     {
         'event': 'System-Störung'
     }, True),
    ('SYSTEM-STÖRUNG LIB-CPU Ring 7',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'SYSTEM-STÖRUNG LIB-CPU Ring 7'
     ],
     {
         'event': 'System-Störung'
     }, True),
    ('SYSTEM-STÖRUNG LIB-CPU Ring 8',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'SYSTEM-STÖRUNG LIB-CPU Ring 8'
     ],
     {
         'event': 'System-Störung'
     }, True),
    ('Spannung Netzteil zu hoch',
     [
         '65042: Mit 07-Jan-15 10:59:44:',
         'Spannung Netzteil zu hoch'
     ],
     {
         'event': 'Spannung Netzteil zu hoch'
     }, False),
    ('Störung Akustik 1',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Störung Akustik 1'
     ],
     {
         'event': 'Störung: Akustik 1',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Störung Akustik 2',
     [
         '65005: Mon 30-Okt-06 00:00:26:',
         'Störung Akustik 2'
     ],
     {
         'event': 'Störung: Akustik 2',
         'LogNr': '65005',
         'Wochentag': 'Mon',
         'Datum': '30-Okt-06',
         'Uhrzeit': '00:00:26'
     }, False),
    ('Störung Akustik 3',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Störung Akustik 3'
     ],
     {
         'event': 'Störung: Akustik 3',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Störung Akustik 4',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Störung Akustik 4'
     ],
     {
         'event': 'Störung: Akustik 4',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Störung Leitung',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Störung Leitung'
     ],
     {
         'event': 'Störung Leitung',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Störung ÜE-Ausgang 1',
     [
         '64998: Mon 30-Okt-06 00:00:04:',
         'Störung ÜE-Ausgang 1'
     ],
     {
         'event': 'Störung: ÜE-Ausgang 1'
     }, False),
    ('Störung ÜE-Ausgang 2',
     [
         '65039: Fre 12-Dez-14 08:07:44:',
         'Störung ÜE-Ausgang 2'
     ],
     {
         'event': 'Störung: ÜE-Ausgang 2'
     }, False),
    ('Störung ÜE-Ausgang 3',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Störung ÜE-Ausgang 3'
     ],
     {
         'event': 'Störung: ÜE-Ausgang 3',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('Störung ÜE-Ausgang 4',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Störung ÜE-Ausgang 4'
     ],
     {
         'event': 'Störung: ÜE-Ausgang 4',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('System-Fehler',
     [
         '00001: Sam 23-Aug-14 07:11:58:',
         'ZENTRALE 1 Produktion LB 1:System-Fehler 36'
     ],
     {
         'event': 'System-Fehler'
     }, False),
    ('System-Störung',
     [
         '00004: Die 24-Mrz-15 13:46:04:',
         'ZENTRALE 2 Alkohollager LB 2:System-Störung 12'
     ],
     {
         'event': 'System-Störung'
     }, False),
    ('TAG-BETRIEB',
     [
         '09117: Mit 25-Mrz-09 08:00:52:',
         'HAUPTZENTRALE Hauptzentrale:TAG-BETRIEB'
     ],
     {
         'event': 'TAG-BETRIEB',
         'LogNr': '09117',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '08:00:52',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale'
     }, False),
    ('ÜBERTRAGUNGS-STÖRUNG',
     [
         '09307: Mit 25-Mrz-09 13:12:08:',
         'FERNBEDIENFELD 2 Sozialtrakt Halle 8:ÜBERTRAGUNGS-STÖRUNG'
     ],
     {
         'event': 'Übertragungsstörung'
     }, False),
    ('Verzögerung AB',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Verzögerung AB'
     ],
     {
         'event': 'Verzögerung AB',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True),
    ('ZENTRALE ZURÜCKSETZEN',
     [
         '09118: Mit 25-Mrz-09 08:00:54:',
         'HAUPTZENTRALE Hauptzentrale:ZENTRALE ZURÜCKSETZEN'
     ],
     {
         'event': 'Reset',
         'LogNr': '09118',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '08:00:54',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale'
     }, False),
    ('ZENTRALEN-TEST',
     [
         '09531: Mit 25-Mrz-09 15:32:46:',
         'HAUPTZENTRALE Hauptzentrale:ZENTRALEN-TEST'
     ],
     {
         'event': 'Zentralen-Test',
         'LogNr': '09531',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '15:32:46',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale'
     }, False),
    ('Zugriffsebene',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Zugriffsebene 2'
     ],
     {
         'event': 'Zugriffsebene',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00'
     }, True)
])
def test_event_parsing(parser, event_key, lines, expected_data, is_synthetic):
    for line in lines:
        parser.parse_line(line)

    assert len(parser.posted_entries) > 0, f"No entry posted for {event_key}"
    
    found = False
    last_entry = None
    for entry in parser.posted_entries:
        clean_entry = {k: v for k, v in entry.items() if v}
        match = True
        for k, v in expected_data.items():
            if str(clean_entry.get(k)) != str(v):
                match = False
                break
        if match:
            found = True
            break
        last_entry = clean_entry
            
    if not found:
        expected_event = expected_data.get('event')
        msg = f"Expected data for '{event_key}' (event: {expected_event}) not found.\n"
        msg += f"Expected: {expected_data}\n"
        msg += f"Last parsed entry was: {last_entry}\n"
        msg += f"All posted entries: {parser.posted_entries}"
        assert found, msg