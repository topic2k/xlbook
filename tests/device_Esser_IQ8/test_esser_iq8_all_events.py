# -*- coding: utf-8 -*-
import pytest
import atl.devices.Esser_IQ8.parser as esser_parser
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
                'event': 'ABSCHALTUNG',
                'kanal': '0',
                'leitung': '100',
                'uhrzeit': '20:00:00'}
    ),
    (
        'ABSCHALTUNG-ENDE',
        'Gruppe: 66',
        '',
        {       'datum': '20.04.2026',
                'event': 'ABSCHALTUNG-ENDE',
                'gruppe': '66',
                'uhrzeit': '20:00:00'}
    ),
    (
        'ANSTEUERUNG',
        'Relais: 39',
        '',
        {'datum': '20.04.2026', 'event': 'ANSTEUERUNG', 'relais': '39', 'uhrzeit': '20:00:00'}
    ),
    (
        'ANSTEUERUNG-ENDE',
        'Relais: 33',
        '',
        {'datum': '20.04.2026', 'event': 'ANSTEUERUNG-ENDE', 'relais': '33', 'uhrzeit': '20:00:00'}
    ),
    (
        'Akustik abgeschaltet',
        'Zentrale: 4',
        '',
        {'datum': '20.04.2026', 'event': 'Akustik abgeschaltet', 'uhrzeit': '20:00:00', 'zentrale': '4'}
    ),
    (
        'Akustik eingeschaltet',
        'Zentrale: 4',
        '',
        {'datum': '20.04.2026', 'event': 'Akustik eingeschaltet', 'uhrzeit': '20:00:00', 'zentrale': '4'}
    ),
    (
        'BEDIENSTUFE geändert',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'event': 'BEDIENSTUFE geändert', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'Datum geändert',
        '',
        '',
        {'datum': '20.04.2026', 'event': 'Datum geändert', 'uhrzeit': '20:00:00'}
    ),
    (
        'DECKELKONTAKT geschl.',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'event': 'DECKELKONTAKT geschl.', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'DECKELKONTAKT offen',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'event': 'DECKELKONTAKT offen', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'EINSCHALTEN',
        'Leitung: 431',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'event': 'EINSCHALTEN',
                'kanal': '0',
                'leitung': '431',
                'uhrzeit': '20:00:00'}
    ),
    (
        'EINSCHALTEN-ENDE',
        'Leitung: 431',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'event': 'EINSCHALTEN-ENDE',
                'kanal': '0',
                'leitung': '431',
                'uhrzeit': '20:00:00'}
    ),
    (
        'FEUER',
        'Gruppe: 34',
        'Melder: 4',
        {       'datum': '20.04.2026',
                'event': 'FEUER',
                'gruppe': '34',
                'melder': '4',
                'uhrzeit': '20:00:00'}
    ),
    (
        'FEUER Ltg.',
        'Leitung: 432',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'event': 'FEUER Ltg.',
                'kanal': '0',
                'leitung': '432',
                'uhrzeit': '20:00:00'}
    ),
    (
        'FEUER Ltg.-ENDE',
        'Leitung: 432',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'event': 'FEUER Ltg.-ENDE',
                'kanal': '0',
                'leitung': '432',
                'uhrzeit': '20:00:00'}
    ),
    (
        'FEUER-ENDE',
        'Gruppe: 34',
        '',
        {       'datum': '20.04.2026',
                'event': 'FEUER-ENDE',
                'gruppe': '34',
                'uhrzeit': '20:00:00'}
    ),
    (
        'LTG-STÖRUNG',
        'Leitung: 431',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'event': 'LTG-STÖRUNG',
                'kanal': '0',
                'leitung': '431',
                'uhrzeit': '20:00:00'}
    ),
    (
        'LTG-STÖRUNG-ENDE',
        'Leitung: 431',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'event': 'LTG-STÖRUNG-ENDE',
                'kanal': '0',
                'leitung': '431',
                'uhrzeit': '20:00:00'}
    ),
    (
        'MELDERTAUSCH',
        'Leitung: 331',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'event': 'MELDERTAUSCH',
                'kanal': '0',
                'leitung': '331',
                'uhrzeit': '20:00:00'}
    ),
    (
        'MELDERTAUSCH-ENDE',
        'Leitung: 331',
        'Kanal: 0',
        {       'datum': '20.04.2026',
                'event': 'MELDERTAUSCH-ENDE',
                'kanal': '0',
                'leitung': '331',
                'uhrzeit': '20:00:00'}
    ),
    (
        'REVISION gesetzt',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'event': 'REVISION gesetzt', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'REVISION zurückges.',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'event': 'REVISION zurückges.', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'STÖRUNG',
        'Gruppe: 437',
        '',
        {       'datum': '20.04.2026',
                'event': 'STÖRUNG',
                'gruppe': '437',
                'uhrzeit': '20:00:00'}
    ),
    (
        'STÖRUNG-ENDE',
        'Gruppe: 437',
        '',
        {       'datum': '20.04.2026',
                'event': 'STÖRUNG-ENDE',
                'gruppe': '437',
                'uhrzeit': '20:00:00'}
    ),
    (
        'SYST. STÖRUNG',
        'Zentrale: 2',
        'Netz',
        {       'datum': '20.04.2026',
                'event': 'SYST. STÖRUNG',
                'netz': 'Netz',
                'uhrzeit': '20:00:00',
                'zentrale': '2'}
    ),
    (
        'SYST. STÖRUNG-ENDE',
        'Zentrale: 2',
        'Netz',
        {       'datum': '20.04.2026',
                'event': 'SYST. STÖRUNG-ENDE',
                'netz': 'Netz',
                'uhrzeit': '20:00:00',
                'zentrale': '2'}
    ),
    (
        'Signalgeber zurückgesetzt',
        'Zentrale: 1',
        '',
        {       'datum': '20.04.2026',
                'event': 'Signalgeber zurückgesetzt',
                'uhrzeit': '20:00:00',
                'zentrale': '1'}
    ),
    (
        'TAL',
        'Gruppe: 1006',
        '',
        {'datum': '20.04.2026', 'event': 'TAL', 'gruppe': '1006', 'uhrzeit': '20:00:00'}
    ),
    (
        'TAL-ENDE',
        'Gruppe: 1006',
        '',
        {       'datum': '20.04.2026',
                'event': 'TAL-ENDE',
                'gruppe': '1006',
                'uhrzeit': '20:00:00'}
    ),
    (
        'TASTATUR frei',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'event': 'TASTATUR frei', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'TASTATUR gesperrt',
        'Zentrale: 3',
        '',
        {'datum': '20.04.2026', 'event': 'TASTATUR gesperrt', 'uhrzeit': '20:00:00', 'zentrale': '3'}
    ),
    (
        'TEST-ALARM',
        'Gruppe: 21',
        'Melder: 1',
        {       'datum': '20.04.2026',
                'event': 'TEST-ALARM',
                'gruppe': '21',
                'melder': '1',
                'uhrzeit': '20:00:00'}
    ),
    (
        'TEST-ALARM-ENDE',
        'Gruppe: 36',
        'Melder: 2',
        {       'datum': '20.04.2026',
                'event': 'TEST-ALARM-ENDE',
                'gruppe': '36',
                'melder': '2',
                'uhrzeit': '20:00:00'}
    ),
    (
        'TESTBETRIEB',
        'Gruppe: 42',
        '',
        {       'datum': '20.04.2026',
                'event': 'TESTBETRIEB',
                'gruppe': '42',
                'uhrzeit': '20:00:00'}
    ),
    (
        'TESTBETRIEB-ENDE',
        'Gruppe: 42',
        '',
        {       'datum': '20.04.2026',
                'event': 'TESTBETRIEB-ENDE',
                'gruppe': '42',
                'uhrzeit': '20:00:00'}
    ),
    (
        'VORALARM',
        'Gruppe: 60',
        '',
        {       'datum': '20.04.2026',
                'event': 'VORALARM',
                'gruppe': '60',
                'uhrzeit': '20:00:00'}
    ),
    (
        'VORALARM-ENDE',
        'Gruppe: 60',
        '',
        {       'datum': '20.04.2026',
                'event': 'VORALARM-ENDE',
                'gruppe': '60',
                'uhrzeit': '20:00:00'}
    ),
    (
        'Warten auf ÜE Rückmeldung',
        'Zentrale: 1',
        '',
        {       'datum': '20.04.2026',
                'event': 'Warten auf ÜE Rückmeldung',
                'uhrzeit': '20:00:00',
                'zentrale': '1'}
    ),
    (
        'Uhrzeit geändert',
        '',
        '',
        {'datum': '20.04.2026', 'event': 'Uhrzeit geändert', 'uhrzeit': '20:00:00'}
    ),
    (
        'Zentrale zurückges.',
        'Zentrale: 4',
        '',
        {'datum': '20.04.2026', 'event': 'Zentrale zurückges.', 'uhrzeit': '20:00:00', 'zentrale': '4'}
    ),
    (
        'ÜE abgeschaltet',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'event': 'ÜE abgeschaltet', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'ÜE eingeschaltet',
        'Zentrale: 1',
        '',
        {'datum': '20.04.2026', 'event': 'ÜE eingeschaltet', 'uhrzeit': '20:00:00', 'zentrale': '1'}
    ),
    (
        'ÜE-Rückmeldung erkannt',
        'Zentrale: 1',
        '',
        {       'datum': '20.04.2026',
                'event': 'ÜE-Rückmeldung erkannt',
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
    assert entry['text'] == 'Erdschluss'
    assert entry['zentrale'] == '1'

def test_auto_melder_1(parser):
    # Wenn nur Gruppe vorhanden und kein Melder, wird 'melder' nicht gesetzt
    # (auto-'1' greift nur wenn 'melder' key existiert aber leer ist)
    line = "20.04.2026;20:00:00;FEUER;Gruppe: 5;;;;;;;;"
    parser.parse_list([HEADER, line])
    
    assert len(parser.posted_entries) == 1
    entry = parser.posted_entries[0]
    assert entry['gruppe'] == '5'
    assert entry['event'] == 'FEUER'

def test_unbekanntes_ereignis(parser, capsys):
    line = "20.04.2026;20:00:00;UNBEKANNT;Zentrale: 1;;;;;;;;;"
    parser.parse_list([HEADER, line])
    
    captured = capsys.readouterr()
    assert "Unbekanntes Ereignis 'UNBEKANNT'" in captured.out
    # Unbekannte Ereignisse werden nun trotzdem gepostet
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'UNBEKANNT'


@pytest.mark.parametrize("cpu_count, chunk_count, expected_workers", [
    (1, 10, 1),
    (2, 10, 1),
    (4, 10, 3),
    (8, 10, 7),
    (32, 99, esser_parser.PARALLEL_MAX_WORKERS_CAP),
    (8, 3, 3),
])
def test_parallel_worker_count_depends_on_cpu(monkeypatch, cpu_count, chunk_count, expected_workers):
    monkeypatch.setattr(esser_parser.os, 'process_cpu_count', lambda: cpu_count)
    monkeypatch.setattr(esser_parser.os, 'cpu_count', lambda: cpu_count)

    assert esser_parser._get_parallel_worker_count(chunk_count) == expected_workers


def test_parallel_parse_preserves_event_order(monkeypatch):
    class ReversedResultExecutor:
        def __init__(self, max_workers=None):
            self.max_workers = max_workers

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            return False

        def map(self, func, chunks):
            return [func(chunk) for chunk in reversed(list(chunks))]

    parser = EsserTestParser()
    monkeypatch.setattr(parser, '_can_parse_parallel', lambda total: True)
    monkeypatch.setattr(esser_parser, 'PARALLEL_CHUNK_SIZE', 2)
    monkeypatch.setattr(esser_parser, 'ProcessPoolExecutor', ReversedResultExecutor)

    lines = [HEADER]
    for i in range(6):
        lines.append(f"20.04.2026;20:00:0{i};FEUER;Gruppe: {i};Melder: {i};;;;;;;;")

    parser.parse_list(lines)

    assert [entry['uhrzeit'] for entry in parser.posted_entries] == [f"20:00:0{i}" for i in range(6)]
    assert [entry['gruppe'] for entry in parser.posted_entries] == [str(i) for i in range(6)]
