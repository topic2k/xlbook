# -*- coding: utf-8 -*-
import pytest

from atl.devices.Morley_IAS import DEVICE_EVENTS
from atl.devices.Morley_IAS.parser import Parser


class MorleyTestParser(Parser):
    def __init__(self):
        super().__init__(None, None)
        self.posted_entries = []
        self.app_messages = []

    def post_new_entry(self, entry):
        self.check_and_notify_missing_event_coverage(entry)
        if isinstance(entry, list):
            self.posted_entries.extend(entry)
        else:
            self.posted_entries.append(entry)

    def post_app_msg(self, msg, reset_parser=True):
        self.app_messages.append(msg)


REALDATA_EVENTS = {
    'BEDIENUNG',
    'FAULT: L1 A007',
    'FAULT: L3 Change Passcode',
    'FAULT: NO MAINS SUPPLY',
    'START GRUPPENTEST',
    'STÖRUNG',
    'STÖRUNG: DOPPELTE ADRESSE',
    'STÖRUNG: ELEMENT K. ANTWORT',
    'TEST FEUERALARM',
}

MISSING_REALDATA_EVENTS = [
    'ABGESCHALTET',
    'ABSCH. LOKALE EING.',
    'ABSCH. STÖR RELAIS',
    'AKUSTIK ABSCHALTEN',
    'ALARM',
    'Element abgeschaltet',
    'ELEMENT K. ANTWORT',
    'EVAKUIERUNG',
    'FAULT',
    'GRUPPE ABSCHALTEN',
    'GRUPPENTEST',
    'KURZSCHLUSS RING',
    'L3 Change Passcode',
    'STRG. ABSCHALTEN',
    'STÖRUNG: AKKUS FEHLEN',
    'STÖRUNG: EXT. NT NEU',
    'STÖRUNG: KURZSCHLUSS RING',
    'STÖRUNG: NETZAUSFALL',
    'STÖRUNG: NEUSTART CPU',
    'STÖRUNG: UNTERBRECHUNG RING',
    'UNTERBRECHUNG RING',
]


@pytest.fixture
def parser():
    return MorleyTestParser()


@pytest.mark.parametrize("event_key, lines, expected_data", [
    (
        'STÖRUNG',
        [
            'STÖRUNG        25/58   G001   -    08:22',
            '                             R1 A121',
        ],
        {'event': 'STÖRUNG', 'mg': '1', 'mg_text': '', 'loop': '1', 'adr': '121'},
    ),
    (
        'STÖRUNG: DOPPELTE ADRESSE',
        [
            'STÖRUNG        03/04  D001/1  NAM  11:08',
            'DOPPELTE ADRESSE    UG Flur            ',
        ],
        {'event': 'STÖRUNG: DOPPELTE ADRESSE', 'mg': '1', 'em': '1', 'device_type': 'NAM', 'em_text': 'UG Flur'},
    ),
    (
        'STÖRUNG: ELEMENT K. ANTWORT',
        [
            'STÖRUNG        01/01  D024/1  OPT  10:25',
            'ELEMENT K. ANTWORT  EG BMZ Umschrank    ',
        ],
        {'event': 'STÖRUNG: ELEMENT K. ANTWORT', 'mg': '24', 'em': '1', 'device_type': 'OPT', 'em_text': 'EG BMZ Umschrank'},
    ),
    (
        'BEDIENUNG',
        [
            'BEDIENUNG                          10:19',
            'EVAKUIERUNG                            ',
        ],
        {'event': 'BEDIENUNG'},
    ),
    (
        'FAULT: L3 Change Passcode',
        [
            'FAULT                              10:26',
            'L3 Change Passcode                      ',
        ],
        {'event': 'FAULT: L3 Change Passcode', 'mg': ''},
    ),
    (
        'FAULT: L1 A007',
        [
            'FAULT          07/80   Z001   -    08:22',
            '                             L1 A007    ',
        ],
        {'event': 'FAULT: L1 A007', 'mg': '1', 'mg_text': '', 'loop': '1', 'adr': '007'},
    ),
    (
        'FAULT: NO MAINS SUPPLY',
        [
            'FAULT                              11:09',
            'NO MAINS SUPPLY                         ',
        ],
        {'event': 'FAULT: NO MAINS SUPPLY', 'mg': ''},
    ),
    (
        'START GRUPPENTEST',
        [
            'GRUPPENTEST        G000            10:34',
            'START GRUPPENTEST                       ',
        ],
        {'event': 'START GRUPPENTEST', 'mg': ' - None'},
    ),
    (
        'TEST FEUERALARM',
        [
            'GRUPPENTEST    01/01  D022/1  OPT  10:35',
            'TEST FEUERALARM     EG Büro             ',
        ],
        {'event': 'TEST FEUERALARM', 'mg': '22', 'em': '1', 'device_type': 'OPT', 'em_text': 'EG Büro'},
    ),
])
def test_realdata_event_parsing(parser, event_key, lines, expected_data):
    for line in lines:
        parser.parse_line(line)

    assert len(parser.posted_entries) == 1, event_key
    assert not parser.app_messages

    entry = parser.posted_entries[0]
    for key, value in expected_data.items():
        assert entry.get(key) == value


def test_realdata_event_overview_is_current():
    assert set(REALDATA_EVENTS) == {
        'BEDIENUNG',
        'FAULT: L1 A007',
        'FAULT: L3 Change Passcode',
        'FAULT: NO MAINS SUPPLY',
        'START GRUPPENTEST',
        'STÖRUNG',
        'STÖRUNG: DOPPELTE ADRESSE',
        'STÖRUNG: ELEMENT K. ANTWORT',
        'TEST FEUERALARM',
    }


def test_missing_realdata_event_overview_is_current():
    missing = [
        event_key for event_key, event_data in DEVICE_EVENTS.items()
        if event_key not in REALDATA_EVENTS and event_data[0] not in REALDATA_EVENTS
    ]

    assert missing == MISSING_REALDATA_EVENTS


def test_missing_realdata_event_posts_app_message(parser):
    lines = [
        'STÖRUNG                R2          10:25',
        'KURZSCHLUSS RING                       ',
    ]

    for line in lines:
        parser.parse_line(line)

    assert len(parser.posted_entries) == 1
    assert len(parser.app_messages) == 1
    assert "Ungetestetes Ereignis 'STÖRUNG: KURZSCHLUSS RING'" in parser.app_messages[0]
    assert 'Realdaten:' in parser.app_messages[0]
    assert lines[0] in parser.app_messages[0]
    assert lines[1].strip() in parser.app_messages[0]