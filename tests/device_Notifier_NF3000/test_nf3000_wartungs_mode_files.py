# -*- coding: utf-8 -*-
import csv
from pathlib import Path

import pytest

from atl.devices.Notifier_NF3000.parser import Parser


class DummyCommandPipe:
    def __init__(self):
        self.sent = []

    def send(self, message):
        self.sent.append(message)


class NotifierMaintenanceTestParser(Parser):
    def __init__(self):
        super().__init__(DummyCommandPipe(), None)
        self.posted_entries = []
        self.app_messages = []

    def post_new_entry(self, entry):
        self.posted_entries.append(dict(entry))

    def post_app_msg(self, app_msg, reset_parser=True):
        self.app_messages.append(app_msg)


WARTUNGS_MODE_DIR = Path(r"V:\ATLogger4\.Sammler\Wartungs-Mode")
WARTUNGS_MODE_FILES = tuple(
    WARTUNGS_MODE_DIR / f"Ereignisse_Wartung_2026_Q{quarter}.txt"
    for quarter in range(1, 5)
)
MELDER_TYPES = {"MULTI", "OPT", "OPTISCH", "TH", "THERMO"}
FIRE_TYPES = MELDER_TYPES | {"DKM"}
NORMALIZED_PRINTOUT_TYPES = {
    "MULTI": "MULTI",
    "OPTISCH": "OPT",
    "OPT": "OPT",
    "THERMO": "TH",
    "TH": "TH",
}


@pytest.mark.parametrize("path", WARTUNGS_MODE_FILES)
def test_wartungs_mode_files_have_no_unknown_nf3000_events(path):
    parser = NotifierMaintenanceTestParser()

    for line in path.read_text(encoding="cp1252").splitlines():
        parser.parse_line(line)

    unknown_messages = [
        msg for msg in parser.app_messages
        if "Unbekanntes Ereignis" in msg
    ]
    assert unknown_messages == []


def test_wartungs_mode_files_contain_all_printout_entries_once():
    expected = set()
    with (WARTUNGS_MODE_DIR / "Melderliste.csv").open(encoding="cp1252", newline="") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            expected.add((row["MG"].zfill(4), row["EM"].zfill(2)))

    seen = []
    for path in WARTUNGS_MODE_FILES:
        for line in path.read_text(encoding="cp1252").splitlines():
            if " - Gruppe " not in line or "MW.:" not in line:
                continue
            group_part = line.split(" - Gruppe ", 1)[1].split(" - ", 1)[0]
            mg, em = group_part.split("/", 1)
            seen.append((mg, em))

    assert set(seen) == expected
    assert len(seen) == len(expected) == 698


def test_wartungs_mode_printout_entries_are_posted_to_loglist():
    expected = set()
    with (WARTUNGS_MODE_DIR / "Melderliste.csv").open(encoding="cp1252", newline="") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            expected.add((row["MG"].zfill(4), row["EM"].zfill(2)))

    seen = set()
    for path in WARTUNGS_MODE_FILES:
        parser = NotifierMaintenanceTestParser()
        for line in path.read_text(encoding="cp1252").splitlines():
            parser.parse_line(line)
        for entry in parser.posted_entries:
            if entry.get("event") in {"Ausdruck: Melderdaten", "Ausdruck: Moduldaten"}:
                if entry.get("mg") and entry.get("em"):
                    seen.add((entry["mg"].zfill(4), entry["em"].zfill(2)))

    assert seen == expected


def test_wartungs_mode_printout_entries_use_realistic_measurement_values():
    values = []
    for path in WARTUNGS_MODE_FILES:
        for line in path.read_text(encoding="cp1252").splitlines():
            if " - Gruppe " not in line or "MW.:" not in line:
                continue
            value_part = line.split("MW.:", 1)[1].strip()
            assert value_part.endswith("%A")
            values.append(int(value_part[:-2].strip()))

    assert values
    assert all(20 <= value <= 90 for value in values)
    assert len(set(values)) > 10


def test_wartungs_mode_printout_entries_use_nf3000_type_names():
    expected_types = {}
    with (WARTUNGS_MODE_DIR / "Melderliste.csv").open(encoding="cp1252", newline="") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            source_type = row["Typ"].upper()
            expected_types[(row["MG"].zfill(4), row["EM"].zfill(2))] = (
                NORMALIZED_PRINTOUT_TYPES.get(source_type, row["Typ"])
            )

    seen_types = {}
    for path in WARTUNGS_MODE_FILES:
        for line in path.read_text(encoding="cp1252").splitlines():
            if " - Gruppe " not in line or "MW.:" not in line:
                continue
            group_part = line.split(" - Gruppe ", 1)[1].split(" - ", 1)[0]
            mg, em = group_part.split("/", 1)
            type_part = line.split(" - ", 2)[2].split(" Ort:", 1)[0].strip()
            seen_types[(mg, em)] = type_part

    assert seen_types == expected_types
    assert "Optisch" not in seen_types.values()
    assert "THERMO" not in seen_types.values()


def test_wartungs_mode_files_contain_fire_event_for_every_detector_and_dkm_module():
    expected = set()
    with (WARTUNGS_MODE_DIR / "Melderliste.csv").open(encoding="cp1252", newline="") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            if row["Typ"].upper() in FIRE_TYPES:
                expected.add((row["MG"].zfill(4), row["EM"].zfill(2)))

    seen = set()
    for path in WARTUNGS_MODE_FILES:
        parser = NotifierMaintenanceTestParser()
        for line in path.read_text(encoding="cp1252").splitlines():
            parser.parse_line(line)
        for entry in parser.posted_entries:
            if entry.get("event") in {"FEUER", "FEUER abgeschalteter Melder"}:
                seen.add((entry.get("mg", ""), entry.get("em", "")))

    assert seen == expected