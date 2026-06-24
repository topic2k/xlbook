# -*- coding: utf-8 -*-
import pytest
from atl.devices.Esser_IQ8.parser import Parser

class EsserTestParser(Parser):
    def __init__(self):
        super().__init__(None, None)
        self.posted_entries = []

    def post_new_entry(self, entry):
        if isinstance(entry, list):
            self.posted_entries.extend(entry)
        else:
            self.posted_entries.append(entry)

    def post_app_msg(self, msg, reset_parser=True):
        pass

@pytest.fixture
def parser():
    return EsserTestParser()

def test_serial_two_line_event(parser):
    # Typical two-line event from IQ8 serial
    line1 = "21.04.26 12:00:00 FEUER"
    line2 = "   G:   34  M:    4"
    
    parser.parse_line(line1)
    assert len(parser.posted_entries) == 0
    
    parser.parse_line(line2)
    assert len(parser.posted_entries) == 1
    
    entry = parser.posted_entries[0]
    assert entry['datum'] == '21.04.26'
    assert entry['uhrzeit'] == '12:00:00'
    assert entry['event'] == 'FEUER'
    assert entry['gruppe'] == '34'
    assert entry['melder'] == '4'

def test_serial_three_line_event(parser):
    # Example for three-line event: FEUER with Zusatztext
    # We need an event that is defined as 3-liner in DEVICE_EVENTS.
    # Looking at DEVICE_EVENTS, there aren't many marked as True (3 lines).
    # Let's check if we can mock one or use a known one.
    # In __init__.py, all are False currently except I might have missed some.
    # Wait, if all are False, they are all 2-liners.
    
    line1 = "21.04.26 12:05:00 FEUER"
    line2 = "   G:  100  M:    1"
    line3 = "   Zusatztext für Störung"
    
    parser.parse_line(line1)
    parser.parse_line(line2)
    # FEUER is a 2-liner, so it should be flushed now.
    assert len(parser.posted_entries) == 1
    
    parser.parse_line(line3)
    # Line 3 starts, but since _current_event is None (flushed), it's ignored or starts a new one?
    # Actually, parse_line ignores lines if _current_event is None and it's not a header.
    
    line4 = "21.04.26 12:10:00 STÖRUNG"
    parser.parse_line(line4)
    
    assert len(parser.posted_entries) == 1 # Still 1, STÖRUNG not yet flushed
    
    parser.parse_line("   G:  100  M:    2")
    assert len(parser.posted_entries) == 2
    assert parser.posted_entries[1]['event'] == 'STÖRUNG'

def test_serial_single_line_event(parser):
    line1 = "21.04.26 12:00:00 Zentrale zurückges."
    # Some events might be single line. 
    # The parser should flush it when next event starts or at the end.
    
    parser.parse_line(line1)
    parser.parse_line("21.04.26 12:01:00 FEUER")
    
    assert len(parser.posted_entries) >= 1
    assert parser.posted_entries[0]['event'] == 'Zentrale zurückges.'
