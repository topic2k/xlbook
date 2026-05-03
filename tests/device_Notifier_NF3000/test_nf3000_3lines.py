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
    ('AUSDRUCK NETZWERK-KONFIGURATION',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'AUSDRUCK NETZWERK-KONFIGURATION',
         '------------------------------------------------------------------------------'
     ],
     {
         'event': 'Ausdruck: Netzwerk-Konfig',
         'lognr': '001',
         'wochentag': 'Mon',
         'datum': '19-Apr-26',
         'uhrzeit': '12:00:00',
         'info': '** Ausdruck begonnen **'
     }, True),
    ('AUSDRUCK: ALLE ABGESCHALTETE MELDER',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'AUSDRUCK: ALLE ABGESCHALTETE MELDER',
         '------------------------------------------------------------------------------'
     ],
     {
         'event': 'Ausdruck: Melderdaten (abgeschaltete MG)',
         'lognr': '001',
         'wochentag': 'Mon',
         'datum': '19-Apr-26',
         'uhrzeit': '12:00:00',
         'info': '** Ausdruck begonnen **'
     }, True),
    ('AUSDRUCK: ALLE ABGESCHALTETE MODULE',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'AUSDRUCK: ALLE ABGESCHALTETE MODULE',
         '------------------------------------------------------------------------------'
     ],
     {
         'event': 'Ausdruck: Moduldaten (abgeschaltete MG)',
         'lognr': '001',
         'wochentag': 'Mon',
         'datum': '19-Apr-26',
         'uhrzeit': '12:00:00',
         'info': '** Ausdruck begonnen **'
     }, True),
    ('AUSDRUCK: ALLE MELDER',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'AUSDRUCK: ALLE MELDER',
         '------------------------------------------------------------------------------'
     ],
     {
         'event': 'Ausdruck: Melderdaten',
         'lognr': '001',
         'wochentag': 'Mon',
         'datum': '19-Apr-26',
         'uhrzeit': '12:00:00',
         'info': '** Ausdruck begonnen **'
     }, True),
    ('AUSDRUCK: ALLE MELDER  Messwert über',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'AUSDRUCK: ALLE MELDER  Messwert über',
         '------------------------------------------------------------------------------'
     ],
     {
         'event': 'Ausdruck: Meßwerte über x%',
         'lognr': '001',
         'wochentag': 'Mon',
         'datum': '19-Apr-26',
         'uhrzeit': '12:00:00',
         'info': '** Ausdruck begonnen **'
     }, True),
    ('AUSDRUCK: ALLE MELDER erfordert Wartung',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'AUSDRUCK: ALLE MELDER erfordert Wartung',
         '------------------------------------------------------------------------------'
     ],
     {
         'event': 'Ausdruck: Wartung erforderlich',
         'lognr': '001',
         'wochentag': 'Mon',
         'datum': '19-Apr-26',
         'uhrzeit': '12:00:00',
         'info': '** Ausdruck begonnen **'
     }, True),
    ('AUSDRUCK: ALLE MODULE',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'AUSDRUCK: ALLE MODULE',
         '------------------------------------------------------------------------------'
     ],
     {
         'event': 'Ausdruck: Moduldaten',
         'lognr': '001',
         'wochentag': 'Mon',
         'datum': '19-Apr-26',
         'uhrzeit': '12:00:00',
         'info': '** Ausdruck begonnen **'
     }, True),
    ('AUSDRUCK: STEUERVERKNÜPFUNGEN',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'AUSDRUCK: STEUERVERKNÜPFUNGEN',
         '------------------------------------------------------------------------------'
     ],
     {
         'event': 'Ausdruck: Steuerverknüpfungen',
         'lognr': '001',
         'wochentag': 'Mon',
         'datum': '19-Apr-26',
         'uhrzeit': '12:00:00',
         'info': '** Ausdruck begonnen **'
     }, True),
    ('KEINE ANTWORT/ELEMENT FEHLT',
     [
         '65003: Mon 30-Okt-06 00:00:26:   KEINE ANTWORT/ELEMENT FEHLT',
         'R1 Meld.  1 - Gruppe 0001/01 - ????',
         'Messw.:  0%'
     ],
     {
         'event': 'Element fehlt',
         'lognr': '65003',
         'wochentag': 'Mon',
         'datum': '30-Okt-06',
         'uhrzeit': '00:00:26',
         'loop': '1',
         'hwtyp': 'Meld.',
         'adr': '1',
         'mg': '0001',
         'em': '01',
         'typ': '????',
         'mw': '0'
     }, False),
    ('MODUL NICHT ABGESCHLOSSEN/STÖRUNG',
     [
         '65405: Fre 06-Mrz-09 06:54:26:   MODUL NICHT ABGESCHLOSSEN/STÖRUNG',
         'R1 Mod.  23 - Gruppe 0002/02 - ÜBW',
         'Messw.:  0%'
     ],
     {
         'event': 'Störung Element',
         'lognr': '65405',
         'wochentag': 'Fre',
         'datum': '06-Mrz-09',
         'uhrzeit': '06:54:26',
         'loop': '1',
         'hwtyp': 'Mod.',
         'adr': '23',
         'mg': '0002',
         'em': '02',
         'typ': 'ÜBW',
         'mw': '0'
     }, False),
    ('Melder ABGESCHALTET',
     [
         '65392: Fre 06-Mrz-09 06:52:32:   Melder ABGESCHALTET',
         'R1 Mod.  24 - Gruppe 0002/03 - CTRL',
         'Ort: Modulausgang Messw.:  3%'
     ],
     {
         'event': 'Melder abgeschaltet',
         'lognr': '65392',
         'wochentag': 'Fre',
         'datum': '06-Mrz-09',
         'uhrzeit': '06:52:32',
         'loop': '1',
         'hwtyp': 'Mod.',
         'adr': '24',
         'mg': '0002',
         'em': '03',
         'typ': 'CTRL',
         'emtext': 'Modulausgang',
         'mw': '3'
     }, False),
    ('Melder wieder EINGESCHALTET',
     [
         '65393: Fre 06-Mrz-09 06:52:38:   Melder wieder EINGESCHALTET',
         'R1 Mod.  24 - Gruppe 0002/03 - CTRL',
         'Ort: Modulausgang Messw.:  3%'
     ],
     {
         'event': 'Melder eingeschaltet',
         'lognr': '65393',
         'wochentag': 'Fre',
         'datum': '06-Mrz-09',
         'uhrzeit': '06:52:38',
         'loop': '1',
         'hwtyp': 'Mod.',
         'adr': '24',
         'mg': '0002',
         'em': '03',
         'typ': 'CTRL',
         'emtext': 'Modulausgang',
         'mw': '3'
     }, False),
    ('Neues Ringelement HINZUGEFÜGT',
     [
         '65443: Don 22-Jan-15 01:01:34:   Neues Ringelement HINZUGEFÜGT',
         '65444: Don 22-Jan-15 01:01:54:',
         'FERNBEDIENFELD 3 Halle 3 :Access Level 2'
     ],
     {
         'event': 'Bedienebene geändert',
         'lognr': '65444',
         'wochentag': 'Don',
         'datum': '22-Jan-15',
         'uhrzeit': '01:01:54'
     }, False),
    ('PRINTOUT OF ALL DISABLED MODULES',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'PRINTOUT OF ALL DISABLED MODULES',
         '------------------------------------------------------------------------------'
     ],
     {
         'event': 'Ausdruck: Moduldaten (abgeschaltete MG)',
         'lognr': '001',
         'wochentag': 'Mon',
         'datum': '19-Apr-26',
         'uhrzeit': '12:00:00',
         'info': '** Ausdruck begonnen **'
     }, True),
    ('PRINTOUT OF ALL DISABLED SENSORS',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'PRINTOUT OF ALL DISABLED SENSORS',
         '------------------------------------------------------------------------------'
     ],
     {
         'event': 'Ausdruck: Melderdaten (abgeschaltete MG)',
         'lognr': '001',
         'wochentag': 'Mon',
         'datum': '19-Apr-26',
         'uhrzeit': '12:00:00',
         'info': '** Ausdruck begonnen **'
     }, True),
    ('PRINTOUT OF ALL MODULES',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'PRINTOUT OF ALL MODULES',
         '------------------------------------------------------------------------------'
     ],
     {
         'event': 'Ausdruck: Moduldaten',
         'lognr': '001',
         'wochentag': 'Mon',
         'datum': '19-Apr-26',
         'uhrzeit': '12:00:00',
         'info': '** Ausdruck begonnen **'
     }, True),
    ('PRINTOUT OF ALL SENSORS',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'PRINTOUT OF ALL SENSORS',
         '------------------------------------------------------------------------------'
     ],
     {
         'event': 'Ausdruck: Melderdaten',
         'lognr': '001',
         'wochentag': 'Mon',
         'datum': '19-Apr-26',
         'uhrzeit': '12:00:00',
         'info': '** Ausdruck begonnen **'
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