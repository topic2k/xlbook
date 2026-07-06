# -*- coding: utf-8 -*-
"""
Regression test for IndexError: tuple index out of range in parsing_stage2.
'GRUPPENTEST BEENDEN' and 'Gruppenzuweisung fehlerhaft' had only 2-element tuples
in DEVICE_EVENTS (missing stage parameter), causing event_data[2] to crash.
"""
import pytest
from atl.devices.Notifier_NF3000.parser import Parser


class NF3000TestParser(Parser):
    def __init__(self):
        super().__init__(None, None)
        self.posted_entries = []

    def post_new_entry(self, entry):
        if isinstance(entry, list):
            self.posted_entries.extend(entry)
        else:
            self.posted_entries.append(entry)

    def post_app_msg(self, app_msg, reset_parser=True):
        pass


@pytest.fixture
def parser():
    return NF3000TestParser()


def test_gruppentest_beenden_no_crash(parser):
    """GRUPPENTEST BEENDEN hatte ein 2-Element-Tupel -> IndexError in parsing_stage2."""
    line = '12345: Mon 01-Jan-24 10:00:00:   GRUPPENTEST BEENDEN'
    parser.parse_list([line])
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'Gruppentest beendet'


def test_gruppenzuweisung_fehlerhaft_no_crash(parser):
    """Gruppenzuweisung fehlerhaft hatte ein 2-Element-Tupel -> IndexError in parsing_stage2."""
    line = '12346: Die 02-Jan-24 11:00:00:   Gruppenzuweisung fehlerhaft'
    parser.parse_list([line])
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'Gruppenzuweisung fehlerhaft'


def test_event_data_all_entries_have_stage():
    """Alle aktiven DEVICE_EVENTS-Eintraege muessen mindestens 3 Elemente haben."""
    from atl.devices.Notifier_NF3000 import DEVICE_EVENTS
    short = [(k, v) for k, v in DEVICE_EVENTS.items() if len(v) < 3]
    assert short == [], (
        f"Folgende DEVICE_EVENTS-Eintraege haben weniger als 3 Elemente (fehlender Stage-Parameter):\n"
        + "\n".join(f"  {k!r}: {v!r}" for k, v in short)
    )
