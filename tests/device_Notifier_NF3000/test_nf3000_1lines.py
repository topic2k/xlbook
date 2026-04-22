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
    ('ABSCHALTUNG GRUPPE',
     [
         '09329: Mit 25-Mrz-09 13:53:50:   ABSCHALTUNG GRUPPE 201'
     ],
     {
         'event': 'Gruppe abgeschaltet',
         'LogNr': '09329',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '13:53:50',
         'MG': '201'
     }, False),
    ('AKUSTIK AUS',
     [
         '65235: Sam 29-Aug-09 18:30:04:   AKUSTIK AUS'
     ],
     {
         'event': 'Akustik aus',
         'LogNr': '65235',
         'Wochentag': 'Sam',
         'Datum': '29-Aug-09',
         'Uhrzeit': '18:30:04'
     }, False),
    ("Alle Melder 'VIEW' ersetzt auf Ring",
     [
         "65193: Fre 28-Aug-09 11:36:12:   Alle Melder 'VIEW' ersetzt auf Ring 1"
     ],
     {
         'event': "Alle Melder 'VIEW' ersetzt auf Ring",
         'LogNr': '65193',
         'Wochentag': 'Fre',
         'Datum': '28-Aug-09',
         'Uhrzeit': '11:36:12',
         'MG': '1'
     }, False),
    ('AUSFALL RING',
     [
         '65021: Mon 30-Okt-06 00:00:28:   AUSFALL RING 2'
     ],
     {
         'event': 'Ausfall Ring',
         'LogNr': '65021',
         'Wochentag': 'Mon',
         'Datum': '30-Okt-06',
         'Uhrzeit': '00:00:28',
         'MG': '2'
     }, False),
    ('Abschaltung: AE-Akustik',
     [
         '65053: Mon 30-Okt-06 00:04:16:   Abschaltung: AE-Akustik 2'
     ],
     {
         'event': 'Abschaltung: AE-Akustik',
         'LogNr': '65053',
         'Wochentag': 'Mon',
         'Datum': '30-Okt-06',
         'Uhrzeit': '00:04:16',
         'MG': '2'
     }, False),
    ('Abschaltung: Relais',
     [
         '06311: Fre 20-Sep-13 10:12:00:   Abschaltung: Relais 4'
     ],
     {
         'event': 'Abschaltung: Relais',
         'LogNr': '06311',
         'Wochentag': 'Fre',
         'Datum': '20-Sep-13',
         'Uhrzeit': '10:12:00',
         'MG': '4'
     }, False),
    ('Abschaltung: ÜE',
     [
         '02618: Don 12-Aug-10 07:34:18:   Abschaltung: ÜE 1'
     ],
     {
         'event': 'Abschaltung ÜE',
         'LogNr': '02618',
         'Wochentag': 'Don',
         'Datum': '12-Aug-10',
         'Uhrzeit': '07:34:18',
         'MG': '1'
     }, False),
    ('Access Level',
     [
         '00019: Die 16-Sep-14 00:22:38:   Access Level 2'
     ],
     {
         'event': 'Bedienebene geändert',
         'LogNr': '00019',
         'Wochentag': 'Die',
         'Datum': '16-Sep-14',
         'Uhrzeit': '00:22:38',
         'MG': '2'
     }, False),
    ('Akustische Signale AB (FBF)',
     [
         '64969: Don 26-Okt-06 00:09:26:   Akustische Signale AB (FBF)'
     ],
     {
         'event': 'Akustik ab (FBF)',
         'LogNr': '64969',
         'Wochentag': 'Don',
         'Datum': '26-Okt-06',
         'Uhrzeit': '00:09:26'
     }, False),
    ('Akustische Signale AB, GRUPPE',
     [
         '\x1ba\x1b`08202: Don 12-Mrz-09 14:15:40:   Akustische Signale AB, GRUPPE 17'
     ],
     {
         'event': 'Akustik ab Gruppe',
         'LogNr': '08202',
         'Wochentag': 'Don',
         'Datum': '12-Mrz-09',
         'Uhrzeit': '14:15:40',
         'MG': '17'
     }, False),
    ('Akustische Signale AN (FBF)',
     [
         '65220: Sam 29-Aug-09 18:24:22:   Akustische Signale AN (FBF)'
     ],
     {
         'event': 'Akustik an (FBF)',
         'LogNr': '65220',
         'Wochentag': 'Sam',
         'Datum': '29-Aug-09',
         'Uhrzeit': '18:24:22'
     }, False),
    ('Akustische Signale AN, GRUPPE',
     [
         '00514: Don 26-Mrz-09 09:36:58:   Akustische Signale AN, GRUPPE 17'
     ],
     {
         'event': 'Akustik an Gruppe',
         'LogNr': '00514',
         'Wochentag': 'Don',
         'Datum': '26-Mrz-09',
         'Uhrzeit': '09:36:58',
         'MG': '17'
     }, False),
    ("Alle Melder 'VIEW' ersetzt auf Ring",
     [
         "65184: Fre 28-Aug-09 11:31:28:   Alle Melder 'VIEW' ersetzt auf Ring 1"
     ],
     {
         'event': "Alle Melder 'VIEW' ersetzt auf Ring",
         'LogNr': '65184',
         'Wochentag': 'Fre',
         'Datum': '28-Aug-09',
         'Uhrzeit': '11:31:28',
         'MG': '1'
     }, False),
    ('Alle Module Typ CTRL abgeschaltet',
     [
         '65386: Fre 06-Mrz-09 06:51:40:   Alle Module Typ CTRL abgeschaltet'
     ],
     {
         'event': 'Alle Module Typ CTRL abgeschaltet',
         'LogNr': '65386',
         'Wochentag': 'Fre',
         'Datum': '06-Mrz-09',
         'Uhrzeit': '06:51:40'
     }, False),
    ('Alle Module Typ CTRL abgeschaltet, GRUPPE',
     [
         '09160: Die 23-Jun-09 16:56:58:   Alle Module Typ CTRL abgeschaltet, GRUPPE 62'
     ],
     {
         'event': 'Alle Module Typ CTRL aus Gruppe abgeschaltet',
         'LogNr': '09160',
         'Wochentag': 'Die',
         'Datum': '23-Jun-09',
         'Uhrzeit': '16:56:58',
         'MG': '62'
     }, False),
    ('Alle Module Typ CTRL eingeschaltet',
     [
         '65387: Fre 06-Mrz-09 06:51:46:   Alle Module Typ CTRL eingeschaltet'
     ],
     {
         'event': 'Alle Module Typ CTRL eingeschaltet',
         'LogNr': '65387',
         'Wochentag': 'Fre',
         'Datum': '06-Mrz-09',
         'Uhrzeit': '06:51:46'
     }, False),
    ('Alle Module Typ CTRL eingeschaltet, GRUPPE',
     [
         '09125: Die 16-Jun-09 16:45:28:   Alle Module Typ CTRL eingeschaltet, GRUPPE 192'
     ],
     {
         'event': 'Alle Module Typ CTRL aus Gruppe eingeschaltet',
         'LogNr': '09125',
         'Wochentag': 'Die',
         'Datum': '16-Jun-09',
         'Uhrzeit': '16:45:28',
         'MG': '192'
     }, False),
    ('EINSCHALTUNG GRUPPE',
     [
         '09378: Mit 25-Mrz-09 15:20:56:   EINSCHALTUNG GRUPPE 1'
     ],
     {
         'event': 'Gruppe eingeschaltet',
         'LogNr': '09378',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '15:20:56',
         'MG': '1'
     }, False),
    ('Einschaltung: AE-Akustik',
     [
         '65391: Fre 06-Mrz-09 06:52:24:   Einschaltung: AE-Akustik 2'
     ],
     {
         'event': 'Einschaltung: AE-Akustik',
         'LogNr': '65391',
         'Wochentag': 'Fre',
         'Datum': '06-Mrz-09',
         'Uhrzeit': '06:52:24',
         'MG': '2'
     }, False),
    ('Einschaltung: Relais',
     [
         '06334: Fre 20-Sep-13 13:07:42:   Einschaltung: Relais 4'
     ],
     {
         'event': 'Einschaltung: Relais',
         'LogNr': '06334',
         'Wochentag': 'Fre',
         'Datum': '20-Sep-13',
         'Uhrzeit': '13:07:42',
         'MG': '4'
     }, False),
    ('Einschaltung: ÜE',
     [
         '06333: Fre 20-Sep-13 13:07:38:   Einschaltung: ÜE 1'
     ],
     {
         'event': 'Einschaltung ÜE',
         'LogNr': '06333',
         'Wochentag': 'Fre',
         'Datum': '20-Sep-13',
         'Uhrzeit': '13:07:38',
         'MG': '1'
     }, False),
    ('Erkundung',
     [
         '02501: Don 14-Nov-13 21:19:10:   Erkundung'
     ],
     {
         'event': 'Erkundung',
         'LogNr': '02501',
         'Wochentag': 'Don',
         'Datum': '14-Nov-13',
         'Uhrzeit': '21:19:10'
     }, False),
    ('Erweiterungsdeckel entfernt',
     [
         '65045: Fre 12-Dez-14 08:07:56:   Erweiterungsdeckel entfernt'
     ],
     {
         'event': 'Erweiterungsdeckel entfernt',
         'LogNr': '65045',
         'Wochentag': 'Fre',
         'Datum': '12-Dez-14',
         'Uhrzeit': '08:07:56'
     }, False),
    ('Erweiterungsdeckel wieder vorhanden',
     [
         '65020: Mon 20-Okt-14 00:00:00:   Erweiterungsdeckel wieder vorhanden'
     ],
     {
         'event': 'Erweiterungsdeckel wieder vorhanden',
         'LogNr': '65020',
         'Wochentag': 'Mon',
         'Datum': '20-Okt-14',
         'Uhrzeit': '00:00:00'
     }, False),
    ('GRUPPENTEST BEENDEN',
     [
         '65375: Fre 06-Mrz-09 06:50:34:   GRUPPENTEST BEENDEN'
     ],
     {
         'event': 'Gruppentest beendet',
         'LogNr': '65375',
         'Wochentag': 'Fre',
         'Datum': '06-Mrz-09',
         'Uhrzeit': '06:50:34'
     }, False),
    ('KEINE FUNKTION',
     [
         '02297: Don 01-Aug-13 16:33:32:   KEINE FUNKTION'
     ],
     {
         'event': 'Keine Funktion',
         'LogNr': '02297',
         'Wochentag': 'Don',
         'Datum': '01-Aug-13',
         'Uhrzeit': '16:33:32'
     }, False),
    ('NEUSTART-AKUSTIK',
     [
         '65238: Sam 29-Aug-09 18:30:04:   NEUSTART-AKUSTIK'
     ],
     {
         'event': 'Neustart Akustik',
         'LogNr': '65238',
         'Wochentag': 'Sam',
         'Datum': '29-Aug-09',
         'Uhrzeit': '18:30:04'
     }, False),
    ('SYSTEM-STÖRUNG LIB-CPU Ring 1',
     [
         '00201: Sam 15-Sep-12 11:23:44:   SYSTEM-STÖRUNG LIB-CPU Ring 1'
     ],
     {
         'event': 'System-Störung'
     }, False),
    ('ÜE GELÖSCHT',
     [
         '02506: Don 14-Nov-13 21:20:00:   ÜE GELÖSCHT'
     ],
     {
         'event': 'ÜE gelöscht'
     }, False),
    ('ÜE-AUSLÖSUNG',
     [
         '02504: Don 14-Nov-13 21:19:28:   ÜE-AUSLÖSUNG'
     ],
     {
         'event': 'ÜE-Auslösung'
     }, False),
    ('ÜE AB',
     [
         '64968: Don 26-Okt-06 00:09:24:   ÜE AB'
     ],
     {
         'event': 'ÜE ab',
         'LogNr': '64968',
         'Wochentag': 'Don',
         'Datum': '26-Okt-06',
         'Uhrzeit': '00:09:24'
     }, False),
    ('ÜE AN',
     [
         '64990: Mon 30-Okt-06 11:52:44:   ÜE AN'
     ],
     {
         'event': 'ÜE an',
         'LogNr': '64990',
         'Wochentag': 'Mon',
         'Datum': '30-Okt-06',
         'Uhrzeit': '11:52:44'
     }, False),
    ('SYSTEM-UHR EINGESTELLT',
     [
         '64987: Don 26-Okt-06 14:39:14:   SYSTEM-UHR EINGESTELLT'
     ],
     {
         'event': 'Uhr gestellt',
         'LogNr': '64987',
         'Wochentag': 'Don',
         'Datum': '26-Okt-06',
         'Uhrzeit': '14:39:14'
     }, False),
    ('ÄNDERUNGEN GESPEICHERT',
     [
         '65043: Mon 30-Okt-06 00:03:38:   ÄNDERUNGEN GESPEICHERT'
     ],
     {
         'event': 'Änderungen gespeichert',
         'LogNr': '65043',
         'Wochentag': 'Mon',
         'Datum': '30-Okt-06',
         'Uhrzeit': '00:03:38'
     }, False),
    ('UNTERBRECHUNG: RING 1',
     [
         '65001: Mon 30-Okt-06 00:00:24:   UNTERBRECHUNG: RING 1'
     ],
     {
         'event': 'Unterbrechung Ring',
         'LogNr': '65001',
         'Wochentag': 'Mon',
         'Datum': '30-Okt-06',
         'Uhrzeit': '00:00:24',
         'MG': '1'
     }, False),
    ('TEILAUSFALL RING 1',
     [
         '65340: Don 05-Mrz-09 00:11:40:   TEILAUSFALL RING 1'
     ],
     {
         'event': 'Teilausfall Ring',
         'LogNr': '65340',
         'Wochentag': 'Don',
         'Datum': '05-Mrz-09',
         'Uhrzeit': '00:11:40',
         'MG': '1'
     }, False),
    ('TEST: GRUPPE 1',
     [
         '65372: Fre 06-Mrz-09 06:50:16:   TEST: GRUPPE 1'
     ],
     {
         'event': 'Test: Gruppe',
         'LogNr': '65372',
         'Wochentag': 'Fre',
         'Datum': '06-Mrz-09',
         'Uhrzeit': '06:50:16',
         'MG': '1'
     }, False),
    ('STÖRUNG, GRUPPE 56',
     [
         '11222: Die 23-Jun-09 14:35:30:   STÖRUNG, GRUPPE 56'
     ],
     {
         'event': 'Störung Gruppe',
         'LogNr': '11222',
         'Wochentag': 'Die',
         'Datum': '23-Jun-09',
         'Uhrzeit': '14:35:30',
         'MG': '56'
     }, False),
    ('ÜE ausgelöst',
     [
         '09531: Mit 25-Mrz-09 15:32:38:   ÜE ausgelöst'
     ],
     {
         'event': 'ÜE ausgelöst',
         'LogNr': '09531',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '15:32:38'
     }, False),
    ('Sammelfeuerrelais abgeschaltet',
     [
         '00142: Mit 18-Jun-14 11:09:18:   Sammelfeuerrelais abgeschaltet'
     ],
     {
         'event': 'Sammelfeuerrelais abgeschaltet',
         'LogNr': '00142',
         'Wochentag': 'Mit',
         'Datum': '18-Jun-14',
         'Uhrzeit': '11:09:18'
     }, False),
    ('Sammelfeuerrelais eingeschaltet',
     [
         '00535: Mit 18-Jun-14 15:01:08:   Sammelfeuerrelais eingeschaltet'
     ],
     {
         'event': 'Sammelfeuerrelais eingeschaltet',
         'LogNr': '00535',
         'Wochentag': 'Mit',
         'Datum': '18-Jun-14',
         'Uhrzeit': '15:01:08'
     }, False),
    ('Sammelstörungsrelais abgeschaltet',
     [
         '65388: Fre 06-Mrz-09 06:52:00:   Sammelstörungsrelais abgeschaltet'
     ],
     {
         'event': 'Sammelstörungsrelais abgeschaltet',
         'LogNr': '65388',
         'Wochentag': 'Fre',
         'Datum': '06-Mrz-09',
         'Uhrzeit': '06:52:00'
     }, False),
    ('Sammelstörungsrelais eingeschaltet',
     [
         '65389: Fre 06-Mrz-09 06:52:06:   Sammelstörungsrelais eingeschaltet'
     ],
     {
         'event': 'Sammelstörungsrelais eingeschaltet',
         'LogNr': '65389',
         'Wochentag': 'Fre',
         'Datum': '06-Mrz-09',
         'Uhrzeit': '06:52:06'
     }, False),
    ('STEUERVERKNÜPFUNG: GRUPPE HINZUGEFÜGT',
     [
         '00031: Mit 24-Jun-09 15:41:24:   STEUERVERKNÜPFUNG: GRUPPE HINZUGEFÜGT'
     ],
     {
         'event': 'Steuerverknüpfung: Gruppe hinzugefügt',
         'LogNr': '00031',
         'Wochentag': 'Mit',
         'Datum': '24-Jun-09',
         'Uhrzeit': '15:41:24'
     }, False),
    ('STEUERVERKNÜPFUNG: GRUPPE AUFGEHOBEN',
     [
         '00034: Mit 24-Jun-09 15:46:16:   STEUERVERKNÜPFUNG: GRUPPE AUFGEHOBEN'
     ],
     {
         'event': 'Steuerverknüpfung: Gruppe aufgehoben',
         'LogNr': '00034',
         'Wochentag': 'Mit',
         'Datum': '24-Jun-09',
         'Uhrzeit': '15:46:16'
     }, False),
    ('System im Nacht-Betrieb',
     [
         '00833: Mit 03-Feb-10 15:16:54:   System im Nacht-Betrieb'
     ],
     {
         'event': 'System im Nacht-Betrieb',
         'LogNr': '00833',
         'Wochentag': 'Mit',
         'Datum': '03-Feb-10',
         'Uhrzeit': '15:16:54'
     }, False),
    ('Test gesamte Alarmgeber, Ring',
     [
         '00186: Mon 29-Sep-14 08:12:06:   Test gesamte Alarmgeber, Ring 1'
     ],
     {
         'event': 'Test gesamte Alarmgeber Ring',
         'LogNr': '00186',
         'Wochentag': 'Mon',
         'Datum': '29-Sep-14',
         'Uhrzeit': '08:12:06',
         'MG': '1'
     }, False),
    ('ÜE Prüfen (FBF)'.replace('Ü','Ü'),
     [
         '01157: Fre 26-Apr-13 12:35:10:   ÜE Prüfen (FBF)'
     ],
     {
         'event': 'ÜE Prüfen (FBF)',
         'LogNr': '01157',
         'Wochentag': 'Fre',
         'Datum': '26-Apr-13',
         'Uhrzeit': '12:35:10'
     }, False),
    ('ÜE ausgelöst beendet',
     [
         '00334: Fre 06-Sep-13 13:31:44:   ÜE ausgelöst beendet'
     ],
     {
         'event': 'ÜE ausgelöst beendet',
         'LogNr': '00334',
         'Wochentag': 'Fre',
         'Datum': '06-Sep-13',
         'Uhrzeit': '13:31:44'
     }, False),
    ('TEST aktiviert: Relais',
     [
         '00003: Don 02-Aug-12 00:06:56:   TEST aktiviert: Relais 4'
     ],
     {
         'event': 'Test aktiviert: Relais',
         'LogNr': '00003',
         'Wochentag': 'Don',
         'Datum': '02-Aug-12',
         'Uhrzeit': '00:06:56',
         'MG': '4'
     }, False),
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