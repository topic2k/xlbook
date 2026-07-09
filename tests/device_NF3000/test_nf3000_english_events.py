# -*- coding: utf-8 -*-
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

    def post_app_msg(self, msg, reset_parser=True):
        pass  # Unterdrücken im Test


@pytest.fixture
def parser():
    return NF3000TestParser()


def test_disable_entire_zone(parser):
    lines = [
        '01322: Thu 02-Oct-25 08:46:10:   DISABLE ENTIRE ZONE 71',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'Gruppe abgeschaltet'
    assert e['mg'] == '71'


def test_enable_entire_zone(parser):
    lines = [
        '65042: Wed 03-Sep-25 09:08:50:   ENABLE ENTIRE ZONE 71',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'Gruppe eingeschaltet'
    assert e['mg'] == '71'


def test_device_disabled_with_panel(parser):
    lines = [
        '01329: Thu 02-Oct-25 09:13:12:   Device DISABLED',
        '     PANEL 4 BMZ Betriebsgebäude:L1 Mod. 37 - Zone0171/01 CTRL',
        '     Zone: GSM-ÜG, Feuer Gate,Werkstatt',
        '     Loc: Feuer Gate,KV,Verwltg.,Werkstt.',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'Melder abgeschaltet'
    assert e['mg'] == '171'
    assert e['em'] == '01'


def test_device_enabled_with_panel(parser):
    lines = [
        '65043: Wed 03-Sep-25 09:08:52:   Device ENABLED',
        '     PANEL 1 BMZ Gate:L1 Mod. 21 - Zone0061/01 CTRL',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'Melder eingeschaltet'
    assert e['mg'] == '61'
    assert e['em'] == '01'


def test_disabled_fire_with_panel(parser):
    lines = [
        '65037: Wed 03-Sep-25 08:58:58:   (DISABLED) FIRE',
        '     PANEL 1 BMZ Gate:L1 Sens.11 - Zone0011/02 OPT ',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'FEUER abgeschalteter Melder'
    assert e['mg'] == '11'
    assert e['em'] == '02'


def test_control_outputs_disabled(parser):
    lines = [
        '01326: Thu 02-Oct-25 09:12:02:   Control Outputs Disabled, ZONE 61',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'Alle Module Typ CTRL aus Gruppe abgeschaltet'


def test_control_outputs_enabled(parser):
    lines = [
        '65044: Wed 03-Sep-25 09:08:52:   Control Outputs Enabled, ZONE 61',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'Alle Module Typ CTRL aus Gruppe eingeschaltet'


def test_sounders_disabled(parser):
    lines = [
        '01340: Thu 02-Oct-25 09:16:34:   Sounders Disabled',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'Akustik ab'


def test_remote_fire_output_disabled(parser):
    lines = [
        '01325: Thu 02-Oct-25 08:46:14:   ',
        '     PANEL 1 BMZ Gate:Remote Fire Output Disabled',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'Abschaltung: Brandfall-Steuerungen'


def test_remote_fire_output_enabled(parser):
    lines = [
        '65041: Wed 03-Sep-25 09:03:48:   ',
        '     PANEL 1 BMZ Gate:Remote Fire Output Enabled',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'Einschaltung: Brandfall-Steuerungen'


def test_fault_relay_disabled(parser):
    lines = [
        '01339: Thu 02-Oct-25 09:16:14:   ',
        '     PANEL 1 BMZ Gate:Fault Relay Disabled',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'Sammelstörungsrelais abgeschaltet'


def test_system_reset(parser):
    lines = [
        '65001: Wed 03-Sep-25 08:00:00:   ',
        '     PANEL 1 BMZ Gate:SYSTEM RESET',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'Zentrale zurückgesetzt'


def test_mute_internal_buzzer(parser):
    lines = [
        '65002: Wed 03-Sep-25 08:00:01:   ',
        '     PANEL 4 BMZ Betriebsgebäude:MUTE INTERNAL BUZZER',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'Summer aus'


def test_silence_sounders(parser):
    lines = [
        '65003: Wed 03-Sep-25 08:00:02:   ',
        '     PANEL 4 BMZ Betriebsgebäude:SILENCE SOUNDERS',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'Akustik aus'


def test_power_restart(parser):
    lines = [
        '65004: Wed 03-Sep-25 08:00:03:   ',
        '     PANEL 5 BMZ e-house:POWER RESTART',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'Prozessor-NEUSTART'


def test_access_level_with_panel(parser):
    lines = [
        '01320: Thu 02-Oct-25 08:25:24:   ',
        '     PANEL 5 BMZ e-house:Access Level 1',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'Bedienebene geändert'


def test_edited_changes_confirmed(parser):
    lines = [
        '65005: Wed 03-Sep-25 08:00:04:   ',
        '     PANEL 5 BMZ e-house:EDITED CHANGES CONFIRMED',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'Änderungen gespeichert'


def test_sounders_enabled(parser):
    lines = [
        '65167: Wed 03-Sep-25 13:47:32:   Sounders Enabled',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'Akustik an'


def test_remote_fire_output_activated(parser):
    lines = [
        '65207: Wed 03-Sep-25 14:04:02:   ',
        '     PANEL 1 BMZ Gate:Remote Fire Output Activated',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['event'] == 'ÜE ausgelöst'


def test_disabled_test_fault_with_panel(parser):
    lines = [
        '65110: Wed 03-Sep-25 13:44:36:   (disabled/test) FAULT',
        '     PANEL 2 BMZ Schalthaus Ost:L1 Mod. 23 - Zone3718/01 MON',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'STÖRUNG abgeschalteter/Test-Melder'
    assert e['mg'] == '3718'
    assert e['em'] == '01'


def test_fire_with_panel(parser):
    lines = [
        '65205: Wed 03-Sep-25 14:03:44:   ** FIRE **',
        '     PANEL 3 BMZ NA-Gebäude:L1 Mod. 14 - Zone0902/01 MCP',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'FEUERALARM'
    assert e['mg'] == '902'
    assert e['em'] == '01'


def test_return_from_fire(parser):
    lines = [
        '65206: Wed 03-Sep-25 14:03:56:   return from FIRE',
        '     PANEL 3 BMZ NA-Gebäude:L1 Mod. 14 - Zone0902/01 MCP',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'Rückmeldung: FEUER beendet'
    assert e['mg'] == '902'


def test_module_open_circuit(parser):
    lines = [
        '65289: Thu 04-Sep-25 09:31:54:   MODULE OPEN CIRCUIT',
        '     PANEL 5 BMZ e-house:L2 Mod.  17 - Zone 0280/01 - MON',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'Modul-Leitungsunterbrechung'
    assert e['mg'] == '280'
    assert e['em'] == '01'


def test_module_load_short_cct(parser):
    lines = [
        '65354: Sat 20-Sep-25 11:34:44:   Module Load SHORT CCT.',
        '     PANEL 2 BMZ Schalthaus Ost:L1 Mod. 20 - Zone3717/02 MON',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'Kurzschluss Modul-Last'
    assert e['mg'] == '3717'


def test_return_from_fault(parser):
    lines = [
        '65292: Thu 04-Sep-25 09:50:02:   return from FAULT',
        '     PANEL 5 BMZ e-house:L2 Mod.  17 - Zone 0280/01 - MON',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'Rückmeldung: STÖRUNG beendet'
    assert e['mg'] == '280'


def test_no_reply_missing(parser):
    lines = [
        '65356: Sat 20-Sep-25 12:23:18:   NO REPLY/MISSING',
        '     PANEL 4 BMZ Betriebsgebäude:L1 Mod. 78 - Zone0398/01 BELL',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'KEINE ANTWORT/ELEMENT FEHLT'
    assert e['mg'] == '398'
    assert e['em'] == '01'


def test_restored_after_missing(parser):
    lines = [
        '65309: Sat 06-Sep-25 10:47:36:   restored after MISSING',
        '     PANEL 4 BMZ Betriebsgebäude:L1 Mod. 78 - Zone0398/01 BELL',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'Wieder Vorhanden'
    assert e['mg'] == '398'


def test_duplicate_address(parser):
    lines = [
        '65356: Sat 20-Sep-25 12:23:18:   NO REPLY/MISSING',
        '     PANEL 4 BMZ Betriebsgebäude:L1 Mod. 78 - Zone0398/01 BELL',
        '65357: Sat 20-Sep-25 12:23:20:   DUPLICATE Address',
        '     PANEL 4 BMZ Betriebsgebäude:L1 Mod. 88 - Zone0199/04 BELL',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 2
    e = parser.posted_entries[1]
    assert e['event'] == 'FEHLER: ADRESSE DOPPELT VERGEBEN'
    assert e['mg'] == '199'


def test_test_activation(parser):
    lines = [
        '00033: Thu 02-Oct-25 09:37:06:   TEST activation',
        '     PANEL 5 BMZ e-house:L1 Mod.  43 - Zone 4001/01 - CTRL',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'TEST aktiviert: Modul'
    assert e['mg'] == '4001'
    assert e['em'] == '01'


def test_removed_under_test_disablement(parser):
    lines = [
        '00042: Thu 02-Oct-25 10:13:32:   REMOVED under test/disablement',
        '     PANEL 5 BMZ e-house:L2 Sens.  6 - Zone 0232/02 - MULT',
    ]
    parser.parse_list(lines)
    assert len(parser.posted_entries) == 1
    e = parser.posted_entries[0]
    assert e['event'] == 'Melder ABGESCHALTET'
    assert e['mg'] == '232'
    assert e['em'] == '02'
