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
         'lognr': '09329',
         'wochentag': 'Mit',
         'datum': '25-Mrz-09',
         'uhrzeit': '13:53:50',
         'mg': '201'
     }, False),
    ('AKUSTIK AUS',
     [
         '65235: Sam 29-Aug-09 18:30:04:   AKUSTIK AUS'
     ],
     {
         'event': 'Akustik aus',
         'lognr': '65235',
         'wochentag': 'Sam',
         'datum': '29-Aug-09',
         'uhrzeit': '18:30:04'
     }, False),
    ("Alle Melder 'VIEW' ersetzt auf Ring",
     [
         "65193: Fre 28-Aug-09 11:36:12:   Alle Melder 'VIEW' ersetzt auf Ring 1"
     ],
     {
         'event': "Alle Melder 'VIEW' ersetzt auf Ring",
         'lognr': '65193',
         'wochentag': 'Fre',
         'datum': '28-Aug-09',
         'uhrzeit': '11:36:12',
         'mg': '1'
     }, False),
    ('AUSFALL RING',
     [
         '65021: Mon 30-Okt-06 00:00:28:   AUSFALL RING 2'
     ],
     {
         'event': 'Ausfall Ring',
         'lognr': '65021',
         'wochentag': 'Mon',
         'datum': '30-Okt-06',
         'uhrzeit': '00:00:28',
         'mg': '2'
     }, False),
    ('Abschaltung: AE-Akustik',
     [
         '65053: Mon 30-Okt-06 00:04:16:   Abschaltung: AE-Akustik 2'
     ],
     {
         'event': 'Abschaltung: AE-Akustik',
         'lognr': '65053',
         'wochentag': 'Mon',
         'datum': '30-Okt-06',
         'uhrzeit': '00:04:16',
         'mg': '2'
     }, False),
    ('Abschaltung: Relais',
     [
         '06311: Fre 20-Sep-13 10:12:00:   Abschaltung: Relais 4'
     ],
     {
         'event': 'Abschaltung: Relais',
         'lognr': '06311',
         'wochentag': 'Fre',
         'datum': '20-Sep-13',
         'uhrzeit': '10:12:00',
         'mg': '4'
     }, False),
    ('Abschaltung: ÜE',
     [
         '02618: Don 12-Aug-10 07:34:18:   Abschaltung: ÜE 1'
     ],
     {
         'event': 'Abschaltung ÜE',
         'lognr': '02618',
         'wochentag': 'Don',
         'datum': '12-Aug-10',
         'uhrzeit': '07:34:18',
         'mg': '1'
     }, False),
    ('Access Level',
     [
         '00019: Die 16-Sep-14 00:22:38:   Access Level 2'
     ],
     {
         'event': 'Bedienebene geändert',
         'lognr': '00019',
         'wochentag': 'Die',
         'datum': '16-Sep-14',
         'uhrzeit': '00:22:38',
         'mg': '2'
     }, False),
    ('Akustische Signale AB (FBF)',
     [
         '64969: Don 26-Okt-06 00:09:26:   Akustische Signale AB (FBF)'
     ],
     {
         'event': 'Akustik ab (FBF)',
         'lognr': '64969',
         'wochentag': 'Don',
         'datum': '26-Okt-06',
         'uhrzeit': '00:09:26'
     }, False),
    ('Akustische Signale AB, GRUPPE',
     [
         '\x1ba\x1b`08202: Don 12-Mrz-09 14:15:40:   Akustische Signale AB, GRUPPE 17'
     ],
     {
         'event': 'Akustik ab Gruppe',
         'lognr': '08202',
         'wochentag': 'Don',
         'datum': '12-Mrz-09',
         'uhrzeit': '14:15:40',
         'mg': '17'
     }, False),
    ('Akustische Signale AN (FBF)',
     [
         '65220: Sam 29-Aug-09 18:24:22:   Akustische Signale AN (FBF)'
     ],
     {
         'event': 'Akustik an (FBF)',
         'lognr': '65220',
         'wochentag': 'Sam',
         'datum': '29-Aug-09',
         'uhrzeit': '18:24:22'
     }, False),
    ('Akustische Signale AN, GRUPPE',
     [
         '00514: Don 26-Mrz-09 09:36:58:   Akustische Signale AN, GRUPPE 17'
     ],
     {
         'event': 'Akustik an Gruppe',
         'lognr': '00514',
         'wochentag': 'Don',
         'datum': '26-Mrz-09',
         'uhrzeit': '09:36:58',
         'mg': '17'
     }, False),
    ("Alle Melder 'VIEW' ersetzt auf Ring",
     [
         "65184: Fre 28-Aug-09 11:31:28:   Alle Melder 'VIEW' ersetzt auf Ring 1"
     ],
     {
         'event': "Alle Melder 'VIEW' ersetzt auf Ring",
         'lognr': '65184',
         'wochentag': 'Fre',
         'datum': '28-Aug-09',
         'uhrzeit': '11:31:28',
         'mg': '1'
     }, False),
    ('Alle Module Typ CTRL abgeschaltet',
     [
         '65386: Fre 06-Mrz-09 06:51:40:   Alle Module Typ CTRL abgeschaltet'
     ],
     {
         'event': 'Alle Module Typ CTRL abgeschaltet',
         'lognr': '65386',
         'wochentag': 'Fre',
         'datum': '06-Mrz-09',
         'uhrzeit': '06:51:40'
     }, False),
    ('Alle Module Typ CTRL abgeschaltet, GRUPPE',
     [
         '09160: Die 23-Jun-09 16:56:58:   Alle Module Typ CTRL abgeschaltet, GRUPPE 62'
     ],
     {
         'event': 'Alle Module Typ CTRL aus Gruppe abgeschaltet',
         'lognr': '09160',
         'wochentag': 'Die',
         'datum': '23-Jun-09',
         'uhrzeit': '16:56:58',
         'mg': '62'
     }, False),
    ('Alle Module Typ CTRL eingeschaltet',
     [
         '65387: Fre 06-Mrz-09 06:51:46:   Alle Module Typ CTRL eingeschaltet'
     ],
     {
         'event': 'Alle Module Typ CTRL eingeschaltet',
         'lognr': '65387',
         'wochentag': 'Fre',
         'datum': '06-Mrz-09',
         'uhrzeit': '06:51:46'
     }, False),
    ('Alle Module Typ CTRL eingeschaltet, GRUPPE',
     [
         '09125: Die 16-Jun-09 16:45:28:   Alle Module Typ CTRL eingeschaltet, GRUPPE 192'
     ],
     {
         'event': 'Alle Module Typ CTRL aus Gruppe eingeschaltet',
         'lognr': '09125',
         'wochentag': 'Die',
         'datum': '16-Jun-09',
         'uhrzeit': '16:45:28',
         'mg': '192'
     }, False),
    ('EINSCHALTUNG GRUPPE',
     [
         '09378: Mit 25-Mrz-09 15:20:56:   EINSCHALTUNG GRUPPE 1'
     ],
     {
         'event': 'Gruppe eingeschaltet',
         'lognr': '09378',
         'wochentag': 'Mit',
         'datum': '25-Mrz-09',
         'uhrzeit': '15:20:56',
         'mg': '1'
     }, False),
    ('Einschaltung: AE-Akustik',
     [
         '65391: Fre 06-Mrz-09 06:52:24:   Einschaltung: AE-Akustik 2'
     ],
     {
         'event': 'Einschaltung: AE-Akustik',
         'lognr': '65391',
         'wochentag': 'Fre',
         'datum': '06-Mrz-09',
         'uhrzeit': '06:52:24',
         'mg': '2'
     }, False),
    ('Einschaltung: Relais',
     [
         '06334: Fre 20-Sep-13 13:07:42:   Einschaltung: Relais 4'
     ],
     {
         'event': 'Einschaltung: Relais',
         'lognr': '06334',
         'wochentag': 'Fre',
         'datum': '20-Sep-13',
         'uhrzeit': '13:07:42',
         'mg': '4'
     }, False),
    ('Einschaltung: ÜE',
     [
         '06333: Fre 20-Sep-13 13:07:38:   Einschaltung: ÜE 1'
     ],
     {
         'event': 'Einschaltung ÜE',
         'lognr': '06333',
         'wochentag': 'Fre',
         'datum': '20-Sep-13',
         'uhrzeit': '13:07:38',
         'mg': '1'
     }, False),
    ('Erkundung',
     [
         '02501: Don 14-Nov-13 21:19:10:   Erkundung'
     ],
     {
         'event': 'Erkundung',
         'lognr': '02501',
         'wochentag': 'Don',
         'datum': '14-Nov-13',
         'uhrzeit': '21:19:10'
     }, False),
    ('Erweiterungsdeckel entfernt',
     [
         '65045: Fre 12-Dez-14 08:07:56:   Erweiterungsdeckel entfernt'
     ],
     {
         'event': 'Erweiterungsdeckel entfernt',
         'lognr': '65045',
         'wochentag': 'Fre',
         'datum': '12-Dez-14',
         'uhrzeit': '08:07:56'
     }, False),
    ('Erweiterungsdeckel wieder vorhanden',
     [
         '65020: Mon 20-Okt-14 00:00:00:   Erweiterungsdeckel wieder vorhanden'
     ],
     {
         'event': 'Erweiterungsdeckel wieder vorhanden',
         'lognr': '65020',
         'wochentag': 'Mon',
         'datum': '20-Okt-14',
         'uhrzeit': '00:00:00'
     }, False),
    ('GRUPPENTEST BEENDEN',
     [
         '65375: Fre 06-Mrz-09 06:50:34:   GRUPPENTEST BEENDEN'
     ],
     {
         'event': 'Gruppentest beendet',
         'lognr': '65375',
         'wochentag': 'Fre',
         'datum': '06-Mrz-09',
         'uhrzeit': '06:50:34'
     }, False),
    ('KEINE FUNKTION',
     [
         '02297: Don 01-Aug-13 16:33:32:   KEINE FUNKTION'
     ],
     {
         'event': 'Keine Funktion',
         'lognr': '02297',
         'wochentag': 'Don',
         'datum': '01-Aug-13',
         'uhrzeit': '16:33:32'
     }, False),
    ('NEUSTART-AKUSTIK',
     [
         '65238: Sam 29-Aug-09 18:30:04:   NEUSTART-AKUSTIK'
     ],
     {
         'event': 'Neustart Akustik',
         'lognr': '65238',
         'wochentag': 'Sam',
         'datum': '29-Aug-09',
         'uhrzeit': '18:30:04'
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
         'lognr': '64968',
         'wochentag': 'Don',
         'datum': '26-Okt-06',
         'uhrzeit': '00:09:24'
     }, False),
    ('ÜE AN',
     [
         '64990: Mon 30-Okt-06 11:52:44:   ÜE AN'
     ],
     {
         'event': 'ÜE an',
         'lognr': '64990',
         'wochentag': 'Mon',
         'datum': '30-Okt-06',
         'uhrzeit': '11:52:44'
     }, False),
    ('SYSTEM-UHR EINGESTELLT',
     [
         '64987: Don 26-Okt-06 14:39:14:   SYSTEM-UHR EINGESTELLT'
     ],
     {
         'event': 'Uhr gestellt',
         'lognr': '64987',
         'wochentag': 'Don',
         'datum': '26-Okt-06',
         'uhrzeit': '14:39:14'
     }, False),
    ('ÄNDERUNGEN GESPEICHERT',
     [
         '65043: Mon 30-Okt-06 00:03:38:   ÄNDERUNGEN GESPEICHERT'
     ],
     {
         'event': 'Änderungen gespeichert',
         'lognr': '65043',
         'wochentag': 'Mon',
         'datum': '30-Okt-06',
         'uhrzeit': '00:03:38'
     }, False),
    ('UNTERBRECHUNG: RING 1',
     [
         '65001: Mon 30-Okt-06 00:00:24:   UNTERBRECHUNG: RING 1'
     ],
     {
         'event': 'Unterbrechung Ring',
         'lognr': '65001',
         'wochentag': 'Mon',
         'datum': '30-Okt-06',
         'uhrzeit': '00:00:24',
         'mg': '1'
     }, False),
    ('TEILAUSFALL RING 1',
     [
         '65340: Don 05-Mrz-09 00:11:40:   TEILAUSFALL RING 1'
     ],
     {
         'event': 'Teilausfall Ring',
         'lognr': '65340',
         'wochentag': 'Don',
         'datum': '05-Mrz-09',
         'uhrzeit': '00:11:40',
         'mg': '1'
     }, False),
    ('TEST: GRUPPE 1',
     [
         '65372: Fre 06-Mrz-09 06:50:16:   TEST: GRUPPE 1'
     ],
     {
         'event': 'Test: Gruppe',
         'lognr': '65372',
         'wochentag': 'Fre',
         'datum': '06-Mrz-09',
         'uhrzeit': '06:50:16',
         'mg': '1'
     }, False),
    ('STÖRUNG, GRUPPE 56',
     [
         '11222: Die 23-Jun-09 14:35:30:   STÖRUNG, GRUPPE 56'
     ],
     {
         'event': 'Störung Gruppe',
         'lognr': '11222',
         'wochentag': 'Die',
         'datum': '23-Jun-09',
         'uhrzeit': '14:35:30',
         'mg': '56'
     }, False),
    ('ÜE ausgelöst',
     [
         '09531: Mit 25-Mrz-09 15:32:38:   ÜE ausgelöst'
     ],
     {
         'event': 'ÜE ausgelöst',
         'lognr': '09531',
         'wochentag': 'Mit',
         'datum': '25-Mrz-09',
         'uhrzeit': '15:32:38'
     }, False),
    ('Sammelfeuerrelais abgeschaltet',
     [
         '00142: Mit 18-Jun-14 11:09:18:   Sammelfeuerrelais abgeschaltet'
     ],
     {
         'event': 'Sammelfeuerrelais abgeschaltet',
         'lognr': '00142',
         'wochentag': 'Mit',
         'datum': '18-Jun-14',
         'uhrzeit': '11:09:18'
     }, False),
    ('Sammelfeuerrelais eingeschaltet',
     [
         '00535: Mit 18-Jun-14 15:01:08:   Sammelfeuerrelais eingeschaltet'
     ],
     {
         'event': 'Sammelfeuerrelais eingeschaltet',
         'lognr': '00535',
         'wochentag': 'Mit',
         'datum': '18-Jun-14',
         'uhrzeit': '15:01:08'
     }, False),
    ('Sammelstörungsrelais abgeschaltet',
     [
         '65388: Fre 06-Mrz-09 06:52:00:   Sammelstörungsrelais abgeschaltet'
     ],
     {
         'event': 'Sammelstörungsrelais abgeschaltet',
         'lognr': '65388',
         'wochentag': 'Fre',
         'datum': '06-Mrz-09',
         'uhrzeit': '06:52:00'
     }, False),
    ('Sammelstörungsrelais eingeschaltet',
     [
         '65389: Fre 06-Mrz-09 06:52:06:   Sammelstörungsrelais eingeschaltet'
     ],
     {
         'event': 'Sammelstörungsrelais eingeschaltet',
         'lognr': '65389',
         'wochentag': 'Fre',
         'datum': '06-Mrz-09',
         'uhrzeit': '06:52:06'
     }, False),
    ('STEUERVERKNÜPFUNG: GRUPPE HINZUGEFÜGT',
     [
         '00031: Mit 24-Jun-09 15:41:24:   STEUERVERKNÜPFUNG: GRUPPE HINZUGEFÜGT'
     ],
     {
         'event': 'Steuerverknüpfung: Gruppe hinzugefügt',
         'lognr': '00031',
         'wochentag': 'Mit',
         'datum': '24-Jun-09',
         'uhrzeit': '15:41:24'
     }, False),
    ('STEUERVERKNÜPFUNG: GRUPPE AUFGEHOBEN',
     [
         '00034: Mit 24-Jun-09 15:46:16:   STEUERVERKNÜPFUNG: GRUPPE AUFGEHOBEN'
     ],
     {
         'event': 'Steuerverknüpfung: Gruppe aufgehoben',
         'lognr': '00034',
         'wochentag': 'Mit',
         'datum': '24-Jun-09',
         'uhrzeit': '15:46:16'
     }, False),
    ('System im Nacht-Betrieb',
     [
         '00833: Mit 03-Feb-10 15:16:54:   System im Nacht-Betrieb'
     ],
     {
         'event': 'System im Nacht-Betrieb',
         'lognr': '00833',
         'wochentag': 'Mit',
         'datum': '03-Feb-10',
         'uhrzeit': '15:16:54'
     }, False),
    ('Test gesamte Alarmgeber, Ring',
     [
         '00186: Mon 29-Sep-14 08:12:06:   Test gesamte Alarmgeber, Ring 1'
     ],
     {
         'event': 'Test gesamte Alarmgeber Ring',
         'lognr': '00186',
         'wochentag': 'Mon',
         'datum': '29-Sep-14',
         'uhrzeit': '08:12:06',
         'mg': '1'
     }, False),
    ('ÜE Prüfen (FBF)'.replace('Ü','Ü'),
     [
         '01157: Fre 26-Apr-13 12:35:10:   ÜE Prüfen (FBF)'
     ],
     {
         'event': 'ÜE Prüfen (FBF)',
         'lognr': '01157',
         'wochentag': 'Fre',
         'datum': '26-Apr-13',
         'uhrzeit': '12:35:10'
     }, False),
    ('ÜE ausgelöst beendet',
     [
         '00334: Fre 06-Sep-13 13:31:44:   ÜE ausgelöst beendet'
     ],
     {
         'event': 'ÜE ausgelöst beendet',
         'lognr': '00334',
         'wochentag': 'Fre',
         'datum': '06-Sep-13',
         'uhrzeit': '13:31:44'
     }, False),
    ('TEST aktiviert: Relais',
     [
         '00003: Don 02-Aug-12 00:06:56:   TEST aktiviert: Relais 4'
     ],
     {
         'event': 'Test aktiviert: Relais',
         'lognr': '00003',
         'wochentag': 'Don',
         'datum': '02-Aug-12',
         'uhrzeit': '00:06:56',
         'mg': '4'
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