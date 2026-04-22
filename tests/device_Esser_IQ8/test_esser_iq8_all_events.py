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
        {       'Datum': '20.04.2026',
                'Ereignis': 'ABSCHALTUNG',
                'Kanal': '0',
                'Leitung': '100',
                'Uhrzeit': '20:00:00'}
    ),
    (
        'ABSCHALTUNG-ENDE',
        'Gruppe: 66',
        '',
        {       'Datum': '20.04.2026',
                'Ereignis': 'ABSCHALTUNG-ENDE',
                'Gruppe': '66',
                'Uhrzeit': '20:00:00',
                'event': '66'}
    ),
    (
        'ANSTEUERUNG',
        'Relais: 39',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'ANSTEUERUNG', 'Relais': '39', 'Uhrzeit': '20:00:00'}
    ),
    (
        'ANSTEUERUNG-ENDE',
        'Relais: 33',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'ANSTEUERUNG-ENDE', 'Relais': '33', 'Uhrzeit': '20:00:00'}
    ),
    (
        'Akustik abgeschaltet',
        'Zentrale: 4',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'Akustik abgeschaltet', 'Uhrzeit': '20:00:00', 'Zentrale': '4'}
    ),
    (
        'Akustik eingeschaltet',
        'Zentrale: 4',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'Akustik eingeschaltet', 'Uhrzeit': '20:00:00', 'Zentrale': '4'}
    ),
    (
        'BEDIENSTUFE geändert',
        'Zentrale: 1',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'BEDIENSTUFE geändert', 'Uhrzeit': '20:00:00', 'Zentrale': '1'}
    ),
    (
        'D A T U M  geändert',
        '',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'Datum geändert', 'Uhrzeit': '20:00:00'}
    ),
    (
        'DECKELKONTAKT geschl.',
        'Zentrale: 1',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'DECKELKONTAKT geschl.', 'Uhrzeit': '20:00:00', 'Zentrale': '1'}
    ),
    (
        'DECKELKONTAKT offen',
        'Zentrale: 1',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'DECKELKONTAKT offen', 'Uhrzeit': '20:00:00', 'Zentrale': '1'}
    ),
    (
        'EINSCHALTEN',
        'Leitung: 431',
        'Kanal: 0',
        {       'Datum': '20.04.2026',
                'Ereignis': 'EINSCHALTEN',
                'Kanal': '0',
                'Leitung': '431',
                'Uhrzeit': '20:00:00'}
    ),
    (
        'EINSCHALTEN-ENDE',
        'Leitung: 431',
        'Kanal: 0',
        {       'Datum': '20.04.2026',
                'Ereignis': 'EINSCHALTEN-ENDE',
                'Kanal': '0',
                'Leitung': '431',
                'Uhrzeit': '20:00:00'}
    ),
    (
        'FEUER',
        'Gruppe: 34',
        'Melder: 4',
        {       'Datum': '20.04.2026',
                'Ereignis': 'FEUER',
                'Gruppe': '34',
                'Melder': '4',
                'Uhrzeit': '20:00:00',
                'event': '4'}
    ),
    (
        'FEUER Ltg.',
        'Leitung: 432',
        'Kanal: 0',
        {       'Datum': '20.04.2026',
                'Ereignis': 'FEUER Ltg.',
                'Kanal': '0',
                'Leitung': '432',
                'Uhrzeit': '20:00:00'}
    ),
    (
        'FEUER Ltg.-ENDE',
        'Leitung: 432',
        'Kanal: 0',
        {       'Datum': '20.04.2026',
                'Ereignis': 'FEUER Ltg.-ENDE',
                'Kanal': '0',
                'Leitung': '432',
                'Uhrzeit': '20:00:00'}
    ),
    (
        'FEUER-ENDE',
        'Gruppe: 34',
        '',
        {       'Datum': '20.04.2026',
                'Ereignis': 'FEUER-ENDE',
                'Gruppe': '34',
                'Uhrzeit': '20:00:00',
                'event': '34'}
    ),
    (
        'LTG-STÖRUNG',
        'Leitung: 431',
        'Kanal: 0',
        {       'Datum': '20.04.2026',
                'Ereignis': 'LTG-STÖRUNG',
                'Kanal': '0',
                'Leitung': '431',
                'Uhrzeit': '20:00:00'}
    ),
    (
        'LTG-STÖRUNG-ENDE',
        'Leitung: 431',
        'Kanal: 0',
        {       'Datum': '20.04.2026',
                'Ereignis': 'LTG-STÖRUNG-ENDE',
                'Kanal': '0',
                'Leitung': '431',
                'Uhrzeit': '20:00:00'}
    ),
    (
        'MELDERTAUSCH',
        'Leitung: 331',
        'Kanal: 0',
        {       'Datum': '20.04.2026',
                'Ereignis': 'MELDERTAUSCH',
                'Kanal': '0',
                'Leitung': '331',
                'Uhrzeit': '20:00:00'}
    ),
    (
        'MELDERTAUSCH-ENDE',
        'Leitung: 331',
        'Kanal: 0',
        {       'Datum': '20.04.2026',
                'Ereignis': 'MELDERTAUSCH-ENDE',
                'Kanal': '0',
                'Leitung': '331',
                'Uhrzeit': '20:00:00'}
    ),
    (
        'REVISION gesetzt',
        'Zentrale: 1',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'REVISION gesetzt', 'Uhrzeit': '20:00:00', 'Zentrale': '1'}
    ),
    (
        'REVISION zurückges.',
        'Zentrale: 1',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'REVISION zurückges.', 'Uhrzeit': '20:00:00', 'Zentrale': '1'}
    ),
    (
        'STÖRUNG',
        'Gruppe: 437',
        '',
        {       'Datum': '20.04.2026',
                'Ereignis': 'STÖRUNG',
                'Gruppe': '437',
                'Uhrzeit': '20:00:00',
                'event': '437'}
    ),
    (
        'STÖRUNG-ENDE',
        'Gruppe: 437',
        '',
        {       'Datum': '20.04.2026',
                'Ereignis': 'STÖRUNG-ENDE',
                'Gruppe': '437',
                'Uhrzeit': '20:00:00',
                'event': '437'}
    ),
    (
        'SYST. STÖRUNG',
        'Zentrale: 2',
        'Netz',
        {       'Datum': '20.04.2026',
                'Ereignis': 'SYST. STÖRUNG',
                'Netz': 'Netz',
                'Uhrzeit': '20:00:00',
                'Zentrale': '2'}
    ),
    (
        'SYST. STÖRUNG-ENDE',
        'Zentrale: 2',
        'Netz',
        {       'Datum': '20.04.2026',
                'Ereignis': 'SYST. STÖRUNG-ENDE',
                'Netz': 'Netz',
                'Uhrzeit': '20:00:00',
                'Zentrale': '2'}
    ),
    (
        'Signalgeber zurückgesetzt',
        'Zentrale: 1',
        '',
        {       'Datum': '20.04.2026',
                'Ereignis': 'Signalgeber zurückgesetzt',
                'Uhrzeit': '20:00:00',
                'Zentrale': '1'}
    ),
    (
        'TAL',
        'Gruppe: 1006',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'TAL', 'Gruppe': '1006', 'Uhrzeit': '20:00:00', 'event': '1006'}
    ),
    (
        'TAL-ENDE',
        'Gruppe: 1006',
        '',
        {       'Datum': '20.04.2026',
                'Ereignis': 'TAL-ENDE',
                'Gruppe': '1006',
                'Uhrzeit': '20:00:00',
                'event': '1006'}
    ),
    (
        'TASTATUR frei',
        'Zentrale: 1',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'TASTATUR frei', 'Uhrzeit': '20:00:00', 'Zentrale': '1'}
    ),
    (
        'TASTATUR gesperrt',
        'Zentrale: 3',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'TASTATUR gesperrt', 'Uhrzeit': '20:00:00', 'Zentrale': '3'}
    ),
    (
        'TEST-ALARM',
        'Gruppe: 21',
        'Melder: 1',
        {       'Datum': '20.04.2026',
                'Ereignis': 'TEST-ALARM',
                'Gruppe': '21',
                'Melder': '1',
                'Uhrzeit': '20:00:00',
                'event': '1'}
    ),
    (
        'TEST-ALARM-ENDE',
        'Gruppe: 36',
        'Melder: 2',
        {       'Datum': '20.04.2026',
                'Ereignis': 'TEST-ALARM-ENDE',
                'Gruppe': '36',
                'Melder': '2',
                'Uhrzeit': '20:00:00',
                'event': '2'}
    ),
    (
        'TESTBETRIEB',
        'Gruppe: 42',
        '',
        {       'Datum': '20.04.2026',
                'Ereignis': 'TESTBETRIEB',
                'Gruppe': '42',
                'Uhrzeit': '20:00:00',
                'event': '42'}
    ),
    (
        'TESTBETRIEB-ENDE',
        'Gruppe: 42',
        '',
        {       'Datum': '20.04.2026',
                'Ereignis': 'TESTBETRIEB-ENDE',
                'Gruppe': '42',
                'Uhrzeit': '20:00:00',
                'event': '42'}
    ),
    (
        'VORALARM',
        'Gruppe: 60',
        '',
        {       'Datum': '20.04.2026',
                'Ereignis': 'VORALARM',
                'Gruppe': '60',
                'Uhrzeit': '20:00:00',
                'event': '60'}
    ),
    (
        'VORALARM-ENDE',
        'Gruppe: 60',
        '',
        {       'Datum': '20.04.2026',
                'Ereignis': 'VORALARM-ENDE',
                'Gruppe': '60',
                'Uhrzeit': '20:00:00',
                'event': '60'}
    ),
    (
        'Warten auf ÜE Rückmeldung',
        'Zentrale: 1',
        '',
        {       'Datum': '20.04.2026',
                'Ereignis': 'Warten auf ÜE Rückmeldung',
                'Uhrzeit': '20:00:00',
                'Zentrale': '1'}
    ),
    (
        'Z E I T  geändert',
        '',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'Uhrzeit geändert', 'Uhrzeit': '20:00:00'}
    ),
    (
        'Zentrale zurückges.',
        'Zentrale: 4',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'Zentrale zurückges.', 'Uhrzeit': '20:00:00', 'Zentrale': '4'}
    ),
    (
        'ÜE abgeschaltet',
        'Zentrale: 1',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'ÜE abgeschaltet', 'Uhrzeit': '20:00:00', 'Zentrale': '1'}
    ),
    (
        'ÜE eingeschaltet',
        'Zentrale: 1',
        '',
        {'Datum': '20.04.2026', 'Ereignis': 'ÜE eingeschaltet', 'Uhrzeit': '20:00:00', 'Zentrale': '1'}
    ),
    (
        'ÜE-Rückmeldung erkannt',
        'Zentrale: 1',
        '',
        {       'Datum': '20.04.2026',
                'Ereignis': 'ÜE-Rückmeldung erkannt',
                'Uhrzeit': '20:00:00',
                'Zentrale': '1'}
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
    assert entry['Parameter'] == 'Erdschluss'
    assert entry['Zentrale'] == '1'

def test_auto_event_1(parser):
    # Wenn 'event' (Gruppe/Melder) vorhanden aber leer ist
    line = "20.04.2026;20:00:00;FEUER;Gruppe: ;;;;;;;;;"
    parser.parse_list([HEADER, line])
    
    assert len(parser.posted_entries) == 1
    entry = parser.posted_entries[0]
    assert entry['Gruppe'] == ''
    assert entry['event'] == '1'

def test_unbekanntes_ereignis(parser, capsys):
    line = "20.04.2026;20:00:00;UNBEKANNT;Zentrale: 1;;;;;;;;;"
    parser.parse_list([HEADER, line])
    
    captured = capsys.readouterr()
    assert "Unbekanntes Ereignis 'UNBEKANNT'" in captured.out
    # Unbekannte Ereignisse werden nun trotzdem gepostet
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['Ereignis'] == 'UNBEKANNT'
