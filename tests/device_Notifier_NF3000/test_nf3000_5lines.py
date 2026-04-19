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
    ('Meldertest über Zentrale: FEHLER',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Meldertest über Zentrale: FEHLER',
         'R1 Meld. 001 - Gruppe 001.01 - Rauchmelder',
         'Grup.: Erdgeschoss',
         'Ort: Flur Messw.: 10%'
     ],
     {
         'event': 'Meldertest Fehler',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00',
         'Loop': '1',
         'HWTyp': 'Meld.',
         'Adr': '001',
         'MG': '001',
         'EM': '01',
         'Typ': 'Rauchmelder',
         'MGText': ' Erdgeschoss',
         'EMText': 'Flur',
         'MW': '10'
     }, True),
    ('Modul Netzteil-Störung',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Modul Netzteil-Störung',
         'R1 Meld. 001 - Gruppe 001.01 - Rauchmelder',
         'Grup.: Erdgeschoss',
         'Ort: Flur Messw.: 10%'
     ],
     {
         'event': 'Modul Netzteil-Störung',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00',
         'Loop': '1',
         'HWTyp': 'Meld.',
         'Adr': '001',
         'MG': '001',
         'EM': '01',
         'Typ': 'Rauchmelder',
         'MGText': ' Erdgeschoss',
         'EMText': 'Flur',
         'MW': '10'
     }, True),
    ('Neues Ringelement ENTFERNT',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Neues Ringelement ENTFERNT',
         'R1 Meld. 001 - Gruppe 001.01 - Rauchmelder',
         'Grup.: Erdgeschoss',
         'Ort: Flur Messw.: 10%'
     ],
     {
         'event': 'Neues Ringelement entfernt',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00',
         'Loop': '1',
         'HWTyp': 'Meld.',
         'Adr': '001',
         'MG': '001',
         'EM': '01',
         'Typ': 'Rauchmelder',
         'MGText': ' Erdgeschoss',
         'EMText': 'Flur',
         'MW': '10'
     }, True),
    ('OPAL: Fehler Konfiguration Element',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'OPAL: Fehler Konfiguration Element',
         'R1 Meld. 001 - Gruppe 001.01 - Rauchmelder',
         'Grup.: Erdgeschoss',
         'Ort: Flur Messw.: 10%'
     ],
     {
         'event': 'OPAL: Fehler Konfiguration Element',
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00',
         'Loop': '1',
         'HWTyp': 'Meld.',
         'Adr': '001',
         'MG': '001',
         'EM': '01',
         'Typ': 'Rauchmelder',
         'MGText': ' Erdgeschoss',
         'EMText': 'Flur',
         'MW': '10'
     }, True),
    ('Unbekanntes Ringelement',
     [
         '001: Mon 19-Apr-26 12:00:00:',
         'Unbekanntes Ringelement',
         'R1 Meld. 001 - Gruppe 001.01 - Rauchmelder',
         'Grup.: Erdgeschoss',
         'Ort: Flur Messw.: 10%'
     ],
     {
         'LogNr': '001',
         'Wochentag': 'Mon',
         'Datum': '19-Apr-26',
         'Uhrzeit': '12:00:00',
         'Loop': '1',
         'HWTyp': 'Meld.',
         'Adr': '001',
         'MG': '001',
         'EM': '01',
         'Typ': 'Rauchmelder'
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