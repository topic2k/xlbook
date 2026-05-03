import pytest
from atl.devices.Esser_IQ8.parser import Parser

class EsserTestParser(Parser):
    def __init__(self):
        super().__init__(None, None)
        self.posted_entries = []

    def post_new_entry(self, entries):
        self.posted_entries.extend(entries)

    def post_app_msg(self, msg, reset_parser=True):
        print(msg)

@pytest.fixture
def parser():
    return EsserTestParser()

HEADER = "Datum;Uhrzeit;Ereignis;Objekt 1;Objekt 2;Parameter;Relais;Leitung;Kanal;Koppler;Netz;Sektor;Zentrale"

@pytest.mark.parametrize("event_key, object1, object2, expected_data", [
    (
        'ABSCHALTUNG',
        'Leitung: 100',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'ereignis': 'ABSCHALTUNG',
                'kanal': '0',
                'leitung': '100',
                'uhrzeit': '20:00:00'}
    ),
    (
        'ABSCHALTUNG-ENDE',
        'Gruppe: 66',
        '',
        {       'datum': '20.04.2026',
                'ereignis': 'ABSCHALTUNG-ENDE',
                'gruppe': '66',
                'uhrzeit': '20:00:00',
                'event': '66'}
    ),
    (
        'ANSTEUERUNG',
        'Relais: 39',
        '',
        {'datum': '20.04.2026', 'ereignis': 'ANSTEUERUNG', 'relais': '39', 'uhrzeit': '20:00:00'}
    ),
    (
        'ANSTEUERUNG-ENDE',
        'Relais: 33',
        '',
        {'datum': '20.04.2026', 'ereignis': 'ANSTEUERUNG-ENDE', 'relais': '33', 'uhrzeit': '20:00:00'}
    ),
    (
        'Akustik abgeschaltet',
        'Zentrale: 4',
        '',
        {'datum': '20.04.2026', 'ereignis': 'Akustik abgeschaltet', 'uhrzeit': '20:00:00', 'zentrale': '4'}
    ),
    (
        'Akustik eingeschaltet',
        'Zentrale: 4',
        '',
        {'datum': '20.04.2026', 'ereignis': 'Akustik eingeschaltet', 'uhrzeit': '20:00:00', 'zentrale': '4'}
    ),
    (
        'BEDIENSTUFE geändert',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'ereignis': 'BEDIENSTUFE geändert', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'D A T U M  geändert',
        '',
        '',
        {'datum': '20.04.2026', 'ereignis': 'Datum geändert', 'uhrzeit': '20:00:00'}
    ),
    (
        'DECKELKONTAKT geschl.',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'ereignis': 'DECKELKONTAKT geschl.', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'DECKELKONTAKT offen',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'ereignis': 'DECKELKONTAKT offen', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'EINSCHALTEN',
        'Leitung: 431',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'ereignis': 'EINSCHALTEN',
                'kanal': '0',
                'leitung': '431',
                'uhrzeit': '20:00:00'}
    ),
    (
        'EINSCHALTEN-ENDE',
        'Leitung: 431',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'ereignis': 'EINSCHALTEN-ENDE',
                'kanal': '0',
                'leitung': '431',
                'uhrzeit': '20:00:00'}
    ),
    (
        'FEUER',
        'Gruppe: 34',
        'Melder: 4',
        {       'datum': '20.04.2026',
                'ereignis': 'FEUER',
                'gruppe': '34',
                'melder': '4',
                'uhrzeit': '20:00:00',
                'event': '4'}
    ),
    (
        'FEUER Ltg.',
        'Leitung: 432',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'ereignis': 'FEUER Ltg.',
                'kanal': '0',
                'leitung': '432',
                'uhrzeit': '20:00:00'}
    ),
    (
        'FEUER Ltg.-ENDE',
        'Leitung: 432',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'ereignis': 'FEUER Ltg.-ENDE',
                'kanal': '0',
                'leitung': '432',
                'uhrzeit': '20:00:00'}
    ),
    (
        'FEUER-ENDE',
        'Gruppe: 34',
        '',
        {       'datum': '20.04.2026',
                'ereignis': 'FEUER-ENDE',
                'gruppe': '34',
                'uhrzeit': '20:00:00',
                'event': '34'}
    ),
    (
        'LTG-STÖRUNG',
        'Leitung: 431',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'ereignis': 'LTG-STÖRUNG',
                'kanal': '0',
                'leitung': '431',
                'uhrzeit': '20:00:00'}
    ),
    (
        'LTG-STÖRUNG-ENDE',
        'Leitung: 431',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'ereignis': 'LTG-STÖRUNG-ENDE',
                'kanal': '0',
                'leitung': '431',
                'uhrzeit': '20:00:00'}
    ),
    (
        'MELDERTAUSCH',
        'Leitung: 331',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'ereignis': 'MELDERTAUSCH',
                'kanal': '0',
                'leitung': '331',
                'uhrzeit': '20:00:00'}
    ),
    (
        'MELDERTAUSCH-ENDE',
        'Leitung: 331',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'ereignis': 'MELDERTAUSCH-ENDE',
                'kanal': '0',
                'leitung': '331',
                'uhrzeit': '20:00:00'}
    ),
    (
        'REVISION gesetzt',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'ereignis': 'REVISION gesetzt', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'REVISION zurückges.',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'ereignis': 'REVISION zurückges.', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'STÖRUNG',
        'Gruppe: 437',
        '',
        {       'datum': '20.04.2026',
                'ereignis': 'STÖRUNG',
                'gruppe': '437',
                'uhrzeit': '20:00:00',
                'event': '437'}
    ),
    (
        'STÖRUNG-ENDE',
        'Gruppe: 437',
        '',
        {       'datum': '20.04.2026',
                'ereignis': 'STÖRUNG-ENDE',
                'gruppe': '437',
                'uhrzeit': '20:00:00',
                'event': '437'}
    ),
    (
        'SYST. STÖRUNG',
        'Zentrale: 2',
        'Netz',
        {       'datum': '20.04.2026',
                'ereignis': 'SYST. STÖRUNG',
                'netz': 'Netz',
                'uhrzeit': '20:00:00',
                'zentrale': '2'}
    ),
    (
        'SYST. STÖRUNG-ENDE',
        'Zentrale: 2',
        'Netz',
        {       'datum': '20.04.2026',
                'ereignis': 'SYST. STÖRUNG-ENDE',
                'netz': 'Netz',
                'uhrzeit': '20:00:00',
                'zentrale': '2'}
    ),
    (
        'Signalgeber zurückgesetzt',
        'Zentrale: 1',
        '',
        {       'datum': '20.04.2026',
                'ereignis': 'Signalgeber zurückgesetzt',
                'uhrzeit': '20:00:00',
                'zentrale': '1'}
    ),
    (
        'TAL',
        'Gruppe: 1006',
        '',
        {'datum': '20.04.2026', 'ereignis': 'TAL', 'gruppe': '1006', 'uhrzeit': '20:00:00', 'event': '1006'}
    ),
    (
        'TAL-ENDE',
        'Gruppe: 1006',
        '',
        {       'datum': '20.04.2026',
                'ereignis': 'TAL-ENDE',
                'gruppe': '1006',
                'uhrzeit': '20:00:00',
                'event': '1006'}
    ),
    (
        'TASTATUR frei',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'ereignis': 'TASTATUR frei', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'TASTATUR gesperrt',
        'Zentrale: 3',
        '',
        {'datum': '20.04.2026', 'ereignis': 'TASTATUR gesperrt', 'uhrzeit': '20:00:00', 'zentrale': '3'}
    ),
    (
        'TEST-ALARM',
        'Gruppe: 21',
        'Melder: 1',
        {       'datum': '20.04.2026',
                'ereignis': 'TEST-ALARM',
                'gruppe': '21',
                'melder': '1',
                'uhrzeit': '20:00:00',
                'event': '1'}
    ),
    (
        'TEST-ALARM-ENDE',
        'Gruppe: 36',
        'Melder: 2',
        {       'datum': '20.04.2026',
                'ereignis': 'TEST-ALARM-ENDE',
                'gruppe': '36',
                'melder': '2',
                'uhrzeit': '20:00:00',
                'event': '2'}
    ),
    (
        'TESTBETRIEB',
        'Gruppe: 42',
        '',
        {       'datum': '20.04.2026',
                'ereignis': 'TESTBETRIEB',
                'gruppe': '42',
                'uhrzeit': '20:00:00',
                'event': '42'}
    ),
    (
        'TESTBETRIEB-ENDE',
        'Gruppe: 42',
        '',
        {       'datum': '20.04.2026',
                'ereignis': 'TESTBETRIEB-ENDE',
                'gruppe': '42',
                'uhrzeit': '20:00:00',
                'event': '42'}
    ),
    (
        'VORALARM',
        'Gruppe: 60',
        '',
        {       'datum': '20.04.2026',
                'ereignis': 'VORALARM',
                'gruppe': '60',
                'uhrzeit': '20:00:00',
                'event': '60'}
    ),
    (
        'VORALARM-ENDE',
        'Gruppe: 60',
        '',
        {       'datum': '20.04.2026',
                'ereignis': 'VORALARM-ENDE',
                'gruppe': '60',
                'uhrzeit': '20:00:00',
                'event': '60'}
    ),
    (
        'Warten auf ÜE Rückmeldung',
        'Zentrale: 1',
        '',
        {       'datum': '20.04.2026',
                'ereignis': 'Warten auf ÜE Rückmeldung',
                'uhrzeit': '20:00:00',
                'zentrale': '1'}
    ),
    (
        'Z E I T  geändert',
        '',
        '',
        {'datum': '20.04.2026', 'ereignis': 'Uhrzeit geändert', 'uhrzeit': '20:00:00'}
    ),
    (
        'Zentrale zurückges.',
        'Zentrale: 4',
        '',
        {'datum': '20.04.2026', 'ereignis': 'Zentrale zurückges.', 'uhrzeit': '20:00:00', 'zentrale': '4'}
    ),
    (
        'ÜE abgeschaltet',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'ereignis': 'ÜE abgeschaltet', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'ÜE eingeschaltet',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'ereignis': 'ÜE eingeschaltet', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'ÜE-Rückmeldung erkannt',
        'Zentrale: 1',
        '',
        {       'datum': '20.04.2026',
                'ereignis': 'ÜE-Rückmeldung erkannt',
                'uhrzeit': '20:00:00',
                'zentrale': '1'}
    ),
])
def test_all_events(parser, event_key, object1, object2, expected_data):
    line = f"20.04.2026;20:00:00;{event_key};{object1};{object2};;;;;;;;"
    parser.parse_list([HEADER, line])
    
    assert len(parser.posted_entries) == 1
    entry = parser.posted_entries[0]
    # Check all expected keys
    for key, value in expected_data.items():
        assert entry.get(key) == value, f"Key {key} mismatch for {event_key}"
    # Check that no extra keys are present that shouldn't be (optional but good)

def test_erdschluss_param(parser):
    line = "20.04.2026;20:00:00;STÖRUNG;Zentrale: 1;Erdschluss;;;;;;;;"
    parser.parse_list([HEADER, line])
    
    assert len(parser.posted_entries) == 1
    entry = parser.posted_entries[0]
    assert entry['parameter'] == 'Erdschluss'
    assert entry['zentrale'] == '1'

def test_auto_event_1(parser):
    # Wenn 'event' (Gruppe/Melder) vorhanden aber leer ist
    line = "20.04.2026;20:00:00;FEUER;Gruppe: ;;;;;;;;;"
    parser.parse_list([HEADER, line])
    
    assert len(parser.posted_entries) == 1
    entry = parser.posted_entries[0]
    assert entry['gruppe'] == ''
    assert entry['event'] == '1'

def test_unbekanntes_ereignis(parser, capsys):
    line = "20.04.2026;20:00:00;UNBEKANNT;Zentrale: 1;;;;;;;;;"
    parser.parse_list([HEADER, line])
    
    captured = capsys.readouterr()
    assert "Unbekanntes Ereignis 'UNBEKANNT'" in captured.out
    # Unbekannte Ereignisse werden nun trotzdem gepostet
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['ereignis'] == 'UNBEKANNT'
