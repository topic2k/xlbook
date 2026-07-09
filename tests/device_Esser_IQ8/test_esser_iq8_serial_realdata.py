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


# ---------------------------------------------------------------------------
# Wedel-Datei: Saubere Zeilen, kompaktes + gesperrtes Format
# ---------------------------------------------------------------------------

class TestWedelFormat:
    """Tests basierend auf Lüchau Wedel Ereignisspeicher Ausdruck RS485.txt"""

    def test_compact_event_einschalten_beendet(self, parser):
        """Kompaktes Format: 'EINSCHALTEN  beendet     15:26:08 20.03.'"""
        lines = [
            "EINSCHALTEN  beendet     15:26:08 20.03.",
            "    Leitung: 0132                       ",
            "    Primär-Ltg 132",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e['uhrzeit'] == '15:26:08'
        assert 'EINSCHALTEN' in e.get('event', '')
        assert e.get('leitung') == '132'

    def test_spaced_event_abschaltung(self, parser):
        """Gesperrtes Format: 'A B S C H A L T U N G    15:26:23 20.03.'"""
        lines = [
            "A B S C H A L T U N G    15:26:23 20.03.",
            "    Relais : 0011                       ",
            "    Sammelstörung",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e['uhrzeit'] == '15:26:23'
        assert e.get('relais') == '11'
        assert e.get('text') == 'Sammelstörung'

    def test_compact_abschaltung_aufgehoben(self, parser):
        """'ABSCHALTUNG  aufgehoben  15:26:40 20.03.'"""
        lines = [
            "ABSCHALTUNG  aufgehoben  15:26:40 20.03.",
            "    Gruppe : 0001                       ",
            "    Baustoffe/Profimarkt",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('gruppe') == '1'
        assert e.get('text') == 'Baustoffe/Profimarkt'

    def test_gruppe_with_melder(self, parser):
        """'Gruppe : 0001  Melder :02' auf einer Zeile"""
        lines = [
            "A B S C H A L T U N G    15:26:57 20.03.",
            "    Gruppe : 0001  Melder :02           ",
            "    Türenausstellung",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('gruppe') == '1'
        assert e.get('melder') == '2'

    def test_bedienstufe(self, parser):
        """'BEDIENSTUFE geändert     15:27:24 20.03.'"""
        lines = [
            "BEDIENSTUFE geändert     15:27:24 20.03.",
            "    Zentr. : 01            ERRICHTER    ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('zentrale') == '01'
        assert e.get('text') == 'ERRICHTER'

    def test_deckelkontakt(self, parser):
        lines = [
            "DECKELKONTAKT offen      15:25:14 20.03.",
            "    Zentr. : 01                         ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('zentrale') == '01'

    def test_tastatur_frei(self, parser):
        lines = [
            "TASTATUR frei            15:24:57 20.03.",
            "    Zentr. : 01                         ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert 'TASTATUR' in e.get('event', '')

    def test_leitung_with_parameter(self, parser):
        """'Leitung: 0100              Deckelk.'"""
        lines = [
            "A B S C H A L T U N G    15:25:14 20.03.",
            "    Leitung: 0100              Deckelk. ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('leitung') == '100'
        assert 'Deckelk' in e.get('text', '')

    def test_multiple_events_sequence(self, parser):
        """Mehrere Events hintereinander"""
        lines = [
            "DECKELKONTAKT offen      15:25:14 20.03.",
            "    Zentr. : 01                         ",
            "",
            "A B S C H A L T U N G    15:25:13 20.03.",
            "    Leitung: 0100              Tastatur ",
            "",
            "E I N S C H A L T E N    15:25:10 20.03.",
            "    Leitung: 0132                       ",
            "    Primär-Ltg 132",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 3
        assert parser.posted_entries[0].get('zentrale') == '01'
        assert parser.posted_entries[1].get('leitung') == '100'
        assert parser.posted_entries[2].get('leitung') == '132'


# ---------------------------------------------------------------------------
# Spar-Datei: Ähnlich wie Wedel, mit STÖRUNG-Events
# ---------------------------------------------------------------------------

class TestSparFormat:
    """Tests basierend auf spar uet - iq8 rs485.txt"""

    def test_stoerung_with_gruppe_and_text(self, parser):
        """'S T Ö R U N G' mit Gruppe und Kom-Stör"""
        lines = [
            "S T Ö R U N G            18:57:18 27.09.",
            "    Gruppe : 0010              Kom-Stör ",
            "    FSK Sabotage",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('gruppe') == '10'

    def test_zeit_geaendert(self, parser):
        lines = [
            "Z E I T  geändert        19:30:00 27.09.",
            "    akt. Zeit:    14:43                 ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert 'akt. Zeit' in e.get('text', '')

    def test_datum_geaendert(self, parser):
        lines = [
            "D A T U M  geändert      19:30:00 27.09.",
            "    akt. Datum:   23.06.                ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1

    def test_revision_gesetzt(self, parser):
        lines = [
            "REVISION gesetzt         19:26:09 27.09.",
            "    Zentr. : 01                         ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('zentrale') == '01'

    def test_akustik_abgeschaltet(self, parser):
        lines = [
            "Akustik abgeschaltet     19:28:37 27.09.",
            "    Zentr. : 01                         ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1


# ---------------------------------------------------------------------------
# Lüchau RS485: Fragmentierte Zeilen (Pufferbreite)
# ---------------------------------------------------------------------------

class TestLuechauFragmented:
    """Tests basierend auf Lüchau RS485.txt.log (fragmentierte Zeilen)"""

    def test_fragmented_testbetrieb(self, parser):
        """Fragmentierte Zeilen: 'T E\\n S T B E T R I E B     9:36:59 30.04.'"""
        lines = [
            "    ",
            "T E",
            " S T B E T R I E B     9:36:59 30.04.",
            "    Gru",
            "ppe : 2093                       ",
            "    Störung",
            " MRA",
            "",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('gruppe') == '2093'
        assert 'Störung' in e.get('text', '') or 'MRA' in e.get('text', '')

    def test_fragmented_gruppe_intact(self, parser):
        """Gruppe-Zeile nicht fragmentiert"""
        lines = [
            "    ",
            "T E S T B E ",
            "T R I E B     9:36:59 30.04.",
            "    Gruppe : 0103                       ",
            "    m",
            "anuelle Auslösung MRA",
            "",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('gruppe') == '103'

    def test_fragmented_text_line(self, parser):
        """Text-Zeile fragmentiert: 'EG Aussen-W\\nC'"""
        lines = [
            "    ",
            "T E S ",
            "T B E T R I E B     9:36:59 30.04.",
            "    Gruppe",
            " : 0060                       ",
            "    EG Aussen-W",
            "C",
            "",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('gruppe') == '60'

    def test_multiple_fragmented_events(self, parser):
        """Mehrere fragmentierte Events hintereinander"""
        lines = [
            "    ",
            "T E",
            " S T B E T R I E B     9:36:59 30.04.",
            "    Gru",
            "ppe : 2093                       ",
            "    Störung",
            " MRA",
            "",
            "    ",
            "T E S T B E ",
            "T R I E B     9:36:59 30.04.",
            "    Gruppe : 0103                       ",
            "    m",
            "anuelle Auslösung MRA",
            "",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 2
        assert parser.posted_entries[0].get('gruppe') == '2093'
        assert parser.posted_entries[1].get('gruppe') == '103'

    def test_single_digit_hour(self, parser):
        """Einstellige Stunde: '9:36:59' statt '09:36:59'"""
        lines = [
            "T E S T B E T R I E B     9:36:59 30.04.",
            "    Gruppe : 0040                       ",
            "    2.OG DKM",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e['uhrzeit'] == '9:36:59'
        assert e.get('gruppe') == '40'


# ---------------------------------------------------------------------------
# ODS-Realdaten: Events aus "! serielle Ereignisse geparsed.ods"
# ---------------------------------------------------------------------------

class TestOdsRealdata:
    """Tests basierend auf den Realdaten aus '! serielle Ereignisse geparsed.ods'"""

    def test_akustik_eingeschaltet(self, parser):
        """'Akustik eingeschaltet     9:13:57 30.04.'"""
        lines = [
            "Akustik eingeschaltet     9:13:57 30.04.",
            "    Zentr. : 01                         ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'Akustik eingeschaltet'
        assert e.get('uhrzeit') == '9:13:57'
        assert e.get('zentrale') == '01'

    def test_ltg_stoerung(self, parser):
        """'L T G - S T Ö R U N G    15:44:04 27.09.' mit Leitung und Seriennummer"""
        lines = [
            "L T G - S T Ö R U N G    15:44:04 27.09.",
            "    Leitung: 0132              SerienNr  ",
            "    Ring-2 OG bis Staffelg.",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'LTG-STÖRUNG'
        assert e.get('leitung') == '132'
        assert e.get('text') == 'Ring-2 OG bis Staffelg.'

    def test_ltg_stoerung_aufgehoben(self, parser):
        """'LTG-STÖRUNG  aufgehoben  15:44:20 27.09.'"""
        lines = [
            "LTG-STÖRUNG  aufgehoben  15:44:20 27.09.",
            "    Leitung: 0132              SerienNr  ",
            "    Ring-2 OG bis Staffelg.",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'LTG-STÖRUNG-ENDE'
        assert e.get('leitung') == '132'

    def test_stoerung_aufgehoben(self, parser):
        """'STÖRUNG  aufgehoben      15:12:51 20.03.'"""
        lines = [
            "STÖRUNG  aufgehoben      15:12:51 20.03.",
            "    Gruppe : 2096              Kurz/Unt  ",
            "    Störung ext.NT RAS MG 9",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'STÖRUNG-ENDE'
        assert e.get('gruppe') == '2096'

    def test_syst_stoerung_erkannt_netzausfall(self, parser):
        """'SYST. STÖRUNG erkannt    13:15:00 20.03.' mit Netzstörung (kurz als Parameter)"""
        lines = [
            "SYST. STÖRUNG erkannt    13:15:00 20.03.",
            "    Zentr. : 01                kurz     ",
            "    Netzstörung",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        # Parser flusht nach Zentr.-Zeile (kurz = Parameter), Netzstörung wird ignoriert
        assert len(parser.posted_entries) >= 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'SYST. STÖRUNG'
        assert e.get('zentrale') == '01'
        assert e.get('text') == 'kurz'

    def test_syst_stoerung_erkannt_erdschluss(self, parser):
        """'SYST. STÖRUNG erkannt     9:07:44 30.04.' mit Erdschluss"""
        lines = [
            "SYST. STÖRUNG erkannt     9:07:44 30.04.",
            "    Zentr. : 01                         ",
            "    Erdschluss",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'SYST. STÖRUNG'
        assert e.get('text') == 'Erdschluss'

    def test_syst_stoerung_beendet(self, parser):
        """'SYST. STÖRUNG  beendet   13:41:13 20.03.'"""
        lines = [
            "SYST. STÖRUNG  beendet   13:41:13 20.03.",
            "    Zentr. : 01                kurz     ",
            "    Netzstörung",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'SYST. STÖRUNG-ENDE'

    def test_test_alarm_mit_melder(self, parser):
        """'T E S T - A L A R M      14:03:17 20.03.' mit Gruppe und Melder"""
        lines = [
            "T E S T - A L A R M      14:03:17 20.03.",
            "    Gruppe : 0083  Melder :01           ",
            "    DKM Krnskmp Freilgr.vorne",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'TEST-ALARM'
        assert e.get('gruppe') == '83'
        assert e.get('melder') == '1'
        assert e.get('text') == 'DKM Krnskmp Freilgr.vorne'

    def test_test_alarm_zurueckgesetzt(self, parser):
        """'TEST-ALARM zurückgesetzt 14:03:43 20.03.'"""
        lines = [
            "TEST-ALARM zurückgesetzt 14:03:43 20.03.",
            "    Gruppe : 0083              00000000  ",
            "    DKM Baustoffhalle Krnskmp",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'TEST-ALARM-ENDE'
        assert e.get('gruppe') == '83'

    def test_testbetrieb_beendet(self, parser):
        """'TESTBETRIEB  beendet     15:13:02 20.03.'"""
        lines = [
            "TESTBETRIEB  beendet     15:13:02 20.03.",
            "    Gruppe : 0035                       ",
            "    DKM Eingang Profimarkt",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'TESTBETRIEB-ENDE'
        assert e.get('gruppe') == '35'

    def test_ue_abgeschaltet(self, parser):
        """'ÜE abgeschaltet           9:07:44 30.04.'"""
        lines = [
            "ÜE abgeschaltet           9:07:44 30.04.",
            "    Zentr. : 01                         ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'ÜE abgeschaltet'
        assert e.get('zentrale') == '01'

    def test_deckelkontakt_geschlossen(self, parser):
        """'DECKELKONTAKT geschlossen  8:14:25 24.06.' → DECKELKONTAKT geschl."""
        lines = [
            "DECKELKONTAKT geschlossen  8:14:25 24.06.",
            "    Zentr. : 01                         ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'DECKELKONTAKT geschl.'
        assert e.get('zentrale') == '01'

    def test_angesteuert(self, parser):
        """'A N G E S T E U E R T    12:48:18 24.06.' → ANSTEUERUNG"""
        lines = [
            "A N G E S T E U E R T    12:48:18 24.06.",
            "    Relais : 0011                       ",
            "    Sammelstörung ÜG",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'ANSTEUERUNG'
        assert e.get('relais') == '11'
        assert e.get('text') == 'Sammelstörung ÜG'

    def test_ansteuerung_beendet(self, parser):
        """'ANSTEUERUNG  beendet     12:48:52 24.06.' → ANSTEUERUNG-ENDE"""
        lines = [
            "ANSTEUERUNG  beendet     12:48:52 24.06.",
            "    Relais : 0011                       ",
            "    Sammelstörung ÜG",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'ANSTEUERUNG-ENDE'
        assert e.get('relais') == '11'

    def test_revision_zurueckgesetzt(self, parser):
        """'REVISION zurückgesetzt    9:34:31 30.04.' → REVISION zurückges."""
        lines = [
            "REVISION zurückgesetzt    9:34:31 30.04.",
            "    Zentr. : 01                         ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'REVISION zurückges.'
        assert e.get('zentrale') == '01'

    def test_abschaltung_leitung_tastatur(self, parser):
        """'A B S C H A L T U N G    15:25:13 20.03.' mit Leitung Tastatur"""
        lines = [
            "A B S C H A L T U N G    15:25:13 20.03.",
            "    Leitung: 0100              Tastatur  ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'ABSCHALTUNG'
        assert e.get('leitung') == '100'
        assert 'Tastatur' in e.get('text', '')

    def test_abschaltung_ende_leitung_tastatur(self, parser):
        """'ABSCHALTUNG  aufgehoben  13:14:26 20.03.' mit Leitung Tastatur"""
        lines = [
            "ABSCHALTUNG  aufgehoben  13:14:26 20.03.",
            "    Leitung: 0100              Tastatur  ",
        ]
        for line in lines:
            parser.parse_line(line)
        parser.finalize_pending()
        parser.flush_line_buffer()

        assert len(parser.posted_entries) == 1
        e = parser.posted_entries[0]
        assert e.get('event') == 'ABSCHALTUNG-ENDE'
        assert e.get('leitung') == '100'
