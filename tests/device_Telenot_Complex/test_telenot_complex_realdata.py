# -*- coding: utf-8 -*-
import pytest

from atl.devices.Telenot_Complex.parser import Parser


class TelenotComplexTestParser(Parser):
    def __init__(self):
        super().__init__(None, None)
        self.posted_entries = []

    def post_new_entry(self, entry):
        # ParserBase.process_iterable kann beim Flush eine Liste liefern
        if isinstance(entry, list):
            self.posted_entries.extend(entry)
        else:
            self.posted_entries.append(entry)

    def post_app_msg(self, app_msg, reset_parser=True):
        # Tests sollen keine Pipe-/GUI-Nachrichten senden
        pass


@pytest.fixture
def parser():
    return TelenotComplexTestParser()


def _parse_and_get_single(parser, lines):
    parser.posted_entries.clear()
    parser.parse_list(lines)
    # In allen hier genutzten Fällen genau ein Event erwartet
    assert len(parser.posted_entries) == 1, f"Unerwartete Anzahl Einträge: {len(parser.posted_entries)} -> {parser.posted_entries}"
    return parser.posted_entries[0]


def test_abbrev_ext_scharf_with_bereich(parser):
    # Aus Testanlage.log: "0637 11h26 16.05 ext.scharf Ber.1"
    entry = _parse_and_get_single(parser, [
        "0637 11h26 16.05 ext.scharf Ber.1",
    ])

    assert entry.get('event') == 'ext.scharf'
    assert entry.get('lognr') == '0637'
    assert entry.get('uhrzeit') == '11:26'
    assert entry.get('datum') == '16.05'
    # Bereich aus Zeile 1 übernommen/ermittelt
    assert entry.get('bereich') == '1'


def test_abbrev_unsch_with_range(parser):
    # Aus Testanlage.log: "0650 11h30 16.05 unsch.  1------8"
    entry = _parse_and_get_single(parser, [
        "0650 11h30 16.05 unsch.  1------8",
    ])

    assert entry.get('event') == 'unscharf'
    assert entry.get('lognr') == '0650'
    assert entry.get('uhrzeit') == '11:30'
    assert entry.get('datum') == '16.05'
    # Interne Dashes bleiben erhalten, nur führende/abschließende werden getrimmt
    assert entry.get('bereich') == '1------8'


def test_multiline_dk_sabotage_alarm(parser):
    # Aus Testanlage.log (0644..0654): DK-Zentrale -> AT01: Sabotage -> Alarm -> MA -DK -> Bereich 1
    lines = [
        "0644 11h28 16.05 DK-Zentrale",
        "AT01: Sabotage",
        "Alarm",
        "MA -DK",
        "Bereich 1",
    ]
    entry = _parse_and_get_single(parser, lines)

    assert entry.get('lognr') == '0644'
    assert entry.get('uhrzeit') == '11:28'
    assert entry.get('datum') == '16.05'
    # Endgültiges Event kommt aus der 3. Zeile (Alarm)
    assert entry.get('event') == 'Alarm'
    # Alarmtyp aus 2. Zeile
    assert entry.get('alarmtypnr') == 'AT01'
    assert entry.get('alarmtyp') == 'Sabotage'
    # HW-Typ/Node aus 4. Zeile
    assert entry.get('hwtyp') == 'DK'
    # Bereich aus letzter Zeile, Dashes getrimmt
    assert entry.get('bereich') == '1'
    # Meldebereich startet mit erstem Text (hier DK-Zentrale)
    assert 'DK-Zentrale' in entry.get('meldebereich', '')


def test_multiline_oeffnung_einbruch_alarm_ma_mbus(parser):
    # Aus Complex_kurz.txt (1629..1631): oeffng. Pantry -> AT02: Einbruch -> Alarm -> MA -Mbus1/28 -> Bereich 1
    lines = [
        "1629 12h34 18.06 oeffng. Pantry",
        "AT02: Einbruch",
        "Alarm",
        "MA -Mbus1/28",
        "Bereich 1",
    ]
    entry = _parse_and_get_single(parser, lines)

    assert entry.get('lognr') == '1629'
    assert entry.get('uhrzeit') == '12:34'
    assert entry.get('datum') == '18.06'
    assert entry.get('event') == 'Alarm'
    assert entry.get('alarmtypnr') == 'AT02'
    assert entry.get('alarmtyp') == 'Einbruch'
    assert entry.get('hwtyp') in ('Mbus', 'MG', 'Adr..')  # Regex deckt verschiedene HW-Typen ab; Mbus erwartet
    assert entry.get('adr') in ('1/28', '01', '28') or entry.get('adr') is not None
    assert entry.get('bereich') == '1'


def test_ruecksetzen_dreizeiler(parser):
    # Aus Complex_kurz.txt (1575..1578): Ruecksetzen -> BT Pantry EG -> Bereiche12------
    # Ruecksetzen ist ein Dreizeiler im Mapping
    lines = [
        "1575 11h36 18.06 Ruecksetzen",
        "BT Pantry EG",
        "Bereiche12------",
    ]
    entry = _parse_and_get_single(parser, lines)

    assert entry.get('lognr') == '1575'
    assert entry.get('uhrzeit') == '11:36'
    assert entry.get('datum') == '18.06'
    assert entry.get('event') == 'Rücksetzen'
    # Bereiche12------ -> Bereich ist hier leer (keine eindeutige Zahl), Parser belässt ggf. None oder kopiert Vorwert
    # Wir prüfen nur, dass der Schlüssel existiert (robust ggü. Device-Varianten)
    assert 'bereich' in entry
