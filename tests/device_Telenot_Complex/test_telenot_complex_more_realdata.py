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
    assert len(parser.posted_entries) == 1, f"Unerwartete Anzahl Einträge: {len(parser.posted_entries)} -> {parser.posted_entries}"
    return parser.posted_entries[0]


# =============================================================
# Zweizeiler (Akkus/Netz)
# =============================================================

@pytest.mark.parametrize("line1,line2,expected_event,exp_lognr,exp_time,exp_date", [
    ("1576 11h36 18.06 Akku ok", "GMA complex 400", "Akkustörung aufgehoben", "1576", "11:36", "18.06"),
    ("1577 11h36 18.06 Akku ok", "comslave 400 #01", "Akkustörung aufgehoben", "1577", "11:36", "18.06"),
])
def test_akku_ok(parser, line1, line2, expected_event, exp_lognr, exp_time, exp_date):
    entry = _parse_and_get_single(parser, [line1, line2])
    assert entry.get('event') == expected_event
    assert entry.get('lognr') == exp_lognr
    assert entry.get('uhrzeit') == exp_time
    assert entry.get('datum') == exp_date


@pytest.mark.parametrize("line1,line2,expected_event,exp_lognr", [
    ("1573 11h33 18.06 Akkustoerung", "GMA complex 400", "Akkustörung", "1573"),
    ("1574 11h33 18.06 Akkustoerung", "comslave 400 #01", "Akkustörung", "1574"),
])
def test_akkustoerung(parser, line1, line2, expected_event, exp_lognr):
    entry = _parse_and_get_single(parser, [line1, line2])
    assert entry.get('event') == expected_event
    assert entry.get('lognr') == exp_lognr


def test_netzstoerung(parser):
    entry = _parse_and_get_single(parser, [
        "0643 11h28 16.05 Netzstoerung",
        "GMA complex 400",
    ])
    assert entry.get('event') == 'Netzstörung'
    assert entry.get('lognr') == '0643'


def test_netz_ok(parser):
    entry = _parse_and_get_single(parser, [
        "0648 11h29 16.05 Netz ok",
        "GMA complex 400",
    ])
    assert entry.get('event') == 'Netz ok'
    assert entry.get('lognr') == '0648'


# =============================================================
# Einzeiler (Fernbedienung/Fern PSP/ESP/Neustart/Gehtest)
# =============================================================

def test_fern_psp_empf(parser):
    entry = _parse_and_get_single(parser, [
        "0352 09h46 03.07 Fern PSP empf.",
    ])
    assert entry.get('event') == 'Fern PSP empf.'
    assert entry.get('lognr') == '0352'


def test_fern_esp_empf(parser):
    entry = _parse_and_get_single(parser, [
        "0353 09h47 03.07 Fern ESP empf.",
    ])
    assert entry.get('event') == 'Fern ESP empf.'
    assert entry.get('lognr') == '0353'


def test_neustart(parser):
    # Realdatenquelle: Wartung 04.03.2010.log, Zeile 1
    entry = _parse_and_get_single(parser, [
        "0706 07h28 04.03 Neustart",
    ])
    assert entry.get('event') == 'Neustart'
    assert entry.get('lognr') == '0706'
    assert entry.get('uhrzeit') == '07:28'
    assert entry.get('datum') == '04.03'


def test_fernbedien_ein_errichter(parser):
    entry = _parse_and_get_single(parser, [
        "0658 11h33 16.05 Fernbedien.  einErrichter",
    ])
    # Wird auf 'Fernbedien.  ein' gemappt
    assert entry.get('event') == 'Fernbedien.  ein'
    assert entry.get('lognr') == '0658'


def test_fernbedien_aus_errichter(parser):
    entry = _parse_and_get_single(parser, [
        "0655 11h31 16.05 Fernbedien.  ausErrichter",
    ])
    # Wird auf 'Fernbedien.  aus' gemappt
    assert entry.get('event') == 'Fernbedien.  aus'
    assert entry.get('lognr') == '0655'


def test_gehtest_ein(parser):
    entry = _parse_and_get_single(parser, [
        "1516 10h41 18.06 Gehtest ein",
    ])
    assert entry.get('event') == 'Gehtest ein'
    assert entry.get('lognr') == '1516'


def test_neustart_master(parser):
    entry = _parse_and_get_single(parser, [
        "0657 11h32 16.05 Neustart Master",
    ])
    assert entry.get('event') == 'Neustart Master'
    assert entry.get('lognr') == '0657'


def test_fern_psp_senden_errichter(parser):
    entry = _parse_and_get_single(parser, [
        "0656 11h32 16.05 Fern PSP senden Errichter",
    ])
    # Gemappt auf 'Fern PSP senden'
    assert entry.get('event') == 'Fern PSP senden'
    assert entry.get('lognr') == '0656'


# =============================================================
# Dreizeiler (Ruecksetzen / Sabo ruecksetzen / int.scharf / Codes / MB gesperrt|entsperrt / Service ein)
# =============================================================

def test_sabo_ruecksetzen(parser):
    entry = _parse_and_get_single(parser, [
        "0653 11h31 16.05 Sabo ruecksetzen",
        "Service-Bedient.",
        "Bereiche1------8",
    ])
    assert entry.get('event') == 'Sabotage zurückgesetzt'
    assert entry.get('lognr') == '0653'


def test_int_scharf_dreizeiler(parser):
    entry = _parse_and_get_single(parser, [
        "0636 11h26 16.05 int.scharf Ber.1",
        "Service-Bedient.",
        "Bedienteil 00",
    ])
    assert entry.get('event') == 'int.scharf'
    assert entry.get('lognr') == '0636'


def test_code_geaendert(parser):
    entry = _parse_and_get_single(parser, [
        "0278 12h19 31.05 Code geaendert",
        "Name 3",
        "BT400 Adr. 01",
    ])
    assert entry.get('event') == 'Code geändert'
    assert entry.get('lognr') == '0278'


@pytest.mark.parametrize("line1_mid,line2_mid,line3_mid,expected_event,exp_lognr", [
    ("0283 12h20 31.05 Code gesperrt", "Name 1", "BT400 Adr. 01", "Code gesperrt", "0283"),
    ("0285 12h20 31.05 Code gesperrt", "Berechtigung 001", "BT400 Adr. 01", "Code gesperrt", "0285"),
])
def test_code_gesperrt(parser, line1_mid, line2_mid, line3_mid, expected_event, exp_lognr):
    entry = _parse_and_get_single(parser, [line1_mid, line2_mid, line3_mid])
    assert entry.get('event') == expected_event
    assert entry.get('lognr') == exp_lognr


@pytest.mark.parametrize("line1_mid,line2_mid,line3_mid,expected_event,exp_lognr", [
    ("0284 12h20 31.05 Code entsperrt", "Name 1", "BT400 Adr. 01", "Code entsperrt", "0284"),
    ("0286 12h20 31.05 Code entsperrt", "Berechtigung 001", "BT400 Adr. 01", "Code entsperrt", "0286"),
])
def test_code_entsperrt(parser, line1_mid, line2_mid, line3_mid, expected_event, exp_lognr):
    entry = _parse_and_get_single(parser, [line1_mid, line2_mid, line3_mid])
    assert entry.get('event') == expected_event
    assert entry.get('lognr') == exp_lognr


def test_mb_gesperrt(parser):
    entry = _parse_and_get_single(parser, [
        "0639 11h27 16.05 MB 001 gesperrt",
        "Service-Bedient.",
        "BT400 Adr. 00",
    ])
    assert entry.get('event') == 'MB gesperrt'
    assert entry.get('lognr') == '0639'


def test_mb_entsperrt(parser):
    entry = _parse_and_get_single(parser, [
        "0640 11h27 16.05 MB 001 entsperrt",
        "Service-Bedient.",
        "BT400 Adr. 00",
    ])
    assert entry.get('event') == 'MB entsperrt'
    assert entry.get('lognr') == '0640'


# Realdaten aus "Wartung 04.03.2010.log" für die bisher fehlenden Service-Tests
def test_service_ein_bt01(parser):
    # Quelle: Wartung 04.03.2010.log, Zeilen 17–22
    entry = _parse_and_get_single(parser, [
        "0708 07h34 04.03 Service ein",
        "Hauptgebaeude",
        "BT400 Adr. 01",
    ])
    assert entry.get('event') == 'Service ein'
    assert entry.get('lognr') == '0708'
    # Zeit/Datum werden in diesem Pfad nicht normalisiert ("07h34" etc.)
    # => hier keine strikte Prüfung auf Format


def test_service_ein_bt02(parser):
    # Quelle: Wartung 04.03.2010.log, Zeilen 1681–1686
    entry = _parse_and_get_single(parser, [
        "0866 10h17 04.03 Service ein",
        "Hauptgebaeude",
        "BT400 Adr. 02",
    ])
    assert entry.get('event') == 'Service ein'
    assert entry.get('lognr') == '0866'
    # Zeit/Datum in diesem Dreizeiler-Pfad nicht strikt prüfen


# =============================================================
# Fünfzeiler (DK-Slave / Einmannrevision / Scharf-Versuch M / Klarmeldung)
# =============================================================

def test_dk_slave_sabotage_alarm(parser):
    # DK-Slave -> AT01: Sabotage -> Alarm -> MA -DK -> Bereich(e)
    entry = _parse_and_get_single(parser, [
        "1572 11h17 18.06 DK-Slave",
        "AT01: Sabotage",
        "Alarm",
        "MA -DK",
        "Bereiche12------",
    ])
    # End-Event ist Alarm
    assert entry.get('event') == 'Alarm'
    assert entry.get('lognr') == '1572'
    assert entry.get('hwtyp') == 'DK'


def test_einmannrevision_chain(parser):
    entry = _parse_and_get_single(parser, [
        "1517 10h41 18.06 Beweggsm.EMZ",
        "AT02: Einbruch",
        "Einmannrevision",
        "MA -Mbus1/01",
        "Bereich 1",
    ])
    assert entry.get('event') == 'Einmannrevision'
    assert entry.get('lognr') == '1517'


def test_scharf_versuch_m_chain(parser):
    entry = _parse_and_get_single(parser, [
        "0844 09h45 04.03 oeffng Haupteingg",
        "AT02: Einbruch",
        "Scharf-Versuch M",
        "MA -MG03",
        "Bereich 1",
    ])
    assert entry.get('event') == 'Scharf-Versuch'
    assert entry.get('lognr') == '0844'


def test_klarmeldung_chain(parser):
    entry = _parse_and_get_single(parser, [
        "0663 11h34 16.05 Bedient. Adr.01",
        "AT04: Ueberfall",
        "Klarmeldung",
        "BT-Adr.01 Taste",
        "Bereiche1------8",
    ])
    assert entry.get('event') == 'Klarmeldung'
    assert entry.get('lognr') == '0663'
