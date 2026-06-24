# -*- coding: utf-8 -*-
"""Tests basierend auf den manuell ausgewerteten Beispielen aus
'! serielle Ereignisse geparsed.ods'.

Jede Zeile der ODS-Tabelle definiert ein erwartetes Parsing-Ergebnis.
"""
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


def _parse_block(parser, block_text):
    """Hilfsfunktion: parst einen mehrzeiligen Block."""
    for line in block_text.split('\n'):
        parser.parse_line(line)
    parser.finalize_pending()
    parser.flush_line_buffer()
    return parser.posted_entries


# ---- Row 1: ABSCHALTUNG mit Relais ----
def test_abschaltung_relais(parser):
    """A B S C H A L T U N G + Relais : 0011 + Sammelstörung"""
    entries = _parse_block(parser,
        "A B S C H A L T U N G    15:26:23 20.03.\n"
        "    Relais : 0011                           \n"
        "    Sammelstörung\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e['datum'] == '20.03.26'
    assert e['uhrzeit'] == '15:26:23'
    assert e.get('relais') == '11'
    assert e.get('text') == 'Sammelstörung'
    assert e['ereignis'] == 'ABSCHALTUNG'


# ---- Row 2: ABSCHALTUNG mit Gruppe ----
def test_abschaltung_gruppe(parser):
    """A B S C H A L T U N G + Gruppe : 0001 + Baustoffe/Profimarkt"""
    entries = _parse_block(parser,
        "A B S C H A L T U N G    15:26:33 20.03.\n"
        "    Gruppe : 0001                           \n"
        "    Baustoffe/Profimarkt\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e['datum'] == '20.03.26'
    assert e['uhrzeit'] == '15:26:33'
    assert e.get('gruppe') == '1'
    assert e.get('text') == 'Baustoffe/Profimarkt'


# ---- Row 3: ABSCHALTUNG mit Gruppe + Melder ----
def test_abschaltung_gruppe_melder(parser):
    """A B S C H A L T U N G + Gruppe : 0001  Melder :02 + Türenausstellung"""
    entries = _parse_block(parser,
        "A B S C H A L T U N G    15:26:57 20.03.\n"
        "    Gruppe : 0001  Melder :02               \n"
        "    Türenausstellung\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e['uhrzeit'] == '15:26:57'
    assert e.get('gruppe') == '1'
    assert e.get('melder') == '2'
    assert e.get('text') == 'Türenausstellung'


# ---- Row 4: ABSCHALTUNG mit Leitung ----
def test_abschaltung_leitung_deckelk(parser):
    """A B S C H A L T U N G + Leitung: 0100 + Deckelk."""
    entries = _parse_block(parser,
        "A B S C H A L T U N G    15:25:14 20.03.\n"
        "    Leitung: 0100              Deckelk. \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('leitung') == '100'
    assert e.get('text') == 'Deckelk.'


# ---- Row 5: ABSCHALTUNG mit Leitung Tastatur ----
def test_abschaltung_leitung_tastatur(parser):
    entries = _parse_block(parser,
        "A B S C H A L T U N G    15:25:13 20.03.\n"
        "    Leitung: 0100              Tastatur \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('leitung') == '100'
    assert e.get('text') == 'Tastatur'


# ---- Row 6: ABSCHALTUNG aufgehoben mit Gruppe ----
def test_abschaltung_aufgehoben_gruppe(parser):
    entries = _parse_block(parser,
        "ABSCHALTUNG  aufgehoben  15:26:40 20.03.\n"
        "    Gruppe : 0001                           \n"
        "    Baustoffe/Profimarkt\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e['uhrzeit'] == '15:26:40'
    assert e.get('gruppe') == '1'
    assert e.get('text') == 'Baustoffe/Profimarkt'
    assert e['ereignis'] == 'ABSCHALTUNG-ENDE'


# ---- Row 7: ABSCHALTUNG aufgehoben mit Leitung ----
def test_abschaltung_aufgehoben_leitung(parser):
    entries = _parse_block(parser,
        "ABSCHALTUNG  aufgehoben  13:14:26 20.03.\n"
        "    Leitung: 0100              Tastatur \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('leitung') == '100'
    assert e.get('text') == 'Tastatur'
    assert e['ereignis'] == 'ABSCHALTUNG-ENDE'


# ---- Row 8: Akustik abgeschaltet ----
def test_akustik_abgeschaltet(parser):
    entries = _parse_block(parser,
        "Akustik abgeschaltet      9:15:02 30.04.\n"
        "    Zentr. : 01                         \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e['uhrzeit'] == '9:15:02'
    assert e.get('zentrale') == '01'


# ---- Row 9: Akustik eingeschaltet ----
def test_akustik_eingeschaltet(parser):
    entries = _parse_block(parser,
        "Akustik eingeschaltet     9:13:57 30.04.\n"
        "    Zentr. : 01     \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('zentrale') == '01'


# ---- Row 10: BEDIENSTUFE geändert ----
def test_bedienstufe_geaendert(parser):
    entries = _parse_block(parser,
        "BEDIENSTUFE geändert     15:27:24 20.03.\n"
        "    Zentr. : 01            ERRICHTER    \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('zentrale') == '01'
    assert e.get('text') == 'ERRICHTER'


# ---- Row 11: DECKELKONTAKT offen ----
def test_deckelkontakt_offen(parser):
    entries = _parse_block(parser,
        "DECKELKONTAKT offen      15:25:14 20.03.\n"
        "    Zentr. : 01     \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('zentrale') == '01'


# ---- Row 12: EINSCHALTEN mit Leitung ----
def test_einschalten_leitung(parser):
    entries = _parse_block(parser,
        "E I N S C H A L T E N    15:25:10 20.03.\n"
        "    Leitung: 0132                           \n"
        "    Primär-Ltg 132\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('leitung') == '132'
    assert e.get('text') == 'Primär-Ltg 132'


# ---- Row 13: EINSCHALTEN beendet mit Leitung ----
def test_einschalten_beendet_leitung(parser):
    entries = _parse_block(parser,
        "EINSCHALTEN  beendet     15:26:08 20.03.\n"
        "    Leitung: 0132                           \n"
        "    Primär-Ltg 132\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('leitung') == '132'
    assert e.get('text') == 'Primär-Ltg 132'
    assert e['ereignis'] == 'EINSCHALTEN-ENDE'


# ---- Row 14: REVISION gesetzt ----
def test_revision_gesetzt(parser):
    entries = _parse_block(parser,
        "REVISION gesetzt         15:28:24 20.03.\n"
        "    Zentr. : 01                         \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('zentrale') == '01'


# ---- Row 15: REVISION zurückgesetzt ----
def test_revision_zurueckgesetzt(parser):
    entries = _parse_block(parser,
        "REVISION zurückgesetzt    9:34:31 30.04.\n"
        "    Zentr. : 01                            \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('zentrale') == '01'


# ---- Row 16: STÖRUNG mit Gruppe + info + text ----
def test_stoerung_gruppe_info_text(parser):
    """S T Ö R U N G + Gruppe : 2096  Kurz/Unt + Störung ext.NT RAS MG 9"""
    entries = _parse_block(parser,
        "S T Ö R U N G            12:35:05 20.03.\n"
        "    Gruppe : 2096              Kurz/Unt \n"
        "    Störung ext.NT RAS MG 9\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e['uhrzeit'] == '12:35:05'
    assert e.get('gruppe') == '2096'
    assert e.get('info') == 'Kurz/Unt'
    assert e.get('text') == 'Störung ext.NT RAS MG 9'


# ---- Row 17: STÖRUNG Kom-Stör ----
def test_stoerung_kom_stoer(parser):
    entries = _parse_block(parser,
        "S T Ö R U N G             9:05:02 30.04.\n"
        "    Gruppe : 0019              Kom-Stör \n"
        "    Container Warenwirtschaft\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('gruppe') == '19'
    assert e.get('info') == 'Kom-Stör'
    assert e.get('text') == 'Container Warenwirtschaft'


# ---- Row 18: STÖRUNG aufgehoben ----
def test_stoerung_aufgehoben(parser):
    entries = _parse_block(parser,
        "STÖRUNG  aufgehoben      15:12:51 20.03.\n"
        "    Gruppe : 2096              Kurz/Unt \n"
        "    Störung ext.NT RAS MG 9\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('gruppe') == '2096'
    assert e.get('info') == 'Kurz/Unt'
    assert e.get('text') == 'Störung ext.NT RAS MG 9'
    assert e['ereignis'] == 'STÖRUNG-ENDE'


# ---- Row 19: SYST. STÖRUNG erkannt mit Netzstörung ----
def test_syst_stoerung_netzstoerung(parser):
    """SYST. STÖRUNG erkannt + Netzstörung    Zentr. :01  kurz"""
    entries = _parse_block(parser,
        "SYST. STÖRUNG erkannt    13:15:00 20.03.\n"
        "    Netzstörung    Zentr. :01  kurz    \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e['uhrzeit'] == '13:15:00'
    assert e.get('text') == 'Netzstörung'
    assert e.get('zentrale') == '01'
    assert e.get('info') == 'kurz'
    assert e['ereignis'] == 'SYST. STÖRUNG'


# ---- Row 20: SYST. STÖRUNG erkannt mit Erdschluss ----
def test_syst_stoerung_erdschluss(parser):
    entries = _parse_block(parser,
        "SYST. STÖRUNG erkannt     9:07:44 30.04.\n"
        "    Erdschluss     Zentr. :01  \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('text') == 'Erdschluss'
    assert e.get('zentrale') == '01'


# ---- Row 21: SYST. STÖRUNG beendet Netzstörung ----
def test_syst_stoerung_beendet_netz(parser):
    entries = _parse_block(parser,
        "SYST. STÖRUNG  beendet   13:41:13 20.03.\n"
        "    Netzstörung    Zentr. :01  kurz     \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('text') == 'Netzstörung'
    assert e.get('zentrale') == '01'
    assert e.get('info') == 'kurz'
    assert e['ereignis'] == 'SYST. STÖRUNG-ENDE'


# ---- Row 22: SYST. STÖRUNG beendet Erdschluss ----
def test_syst_stoerung_beendet_erdschluss(parser):
    entries = _parse_block(parser,
        "SYST. STÖRUNG  beendet    9:08:16 30.04.\n"
        "    Erdschluss     Zentr. :01           \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('text') == 'Erdschluss'
    assert e.get('zentrale') == '01'
    assert e['ereignis'] == 'SYST. STÖRUNG-ENDE'


# ---- Row 23: TESTBETRIEB mit Gruppe ----
def test_testbetrieb_gruppe(parser):
    entries = _parse_block(parser,
        "T E S T B E T R I E B     9:36:59 30.04.\n"
        "    Gruppe : 2093                           \n"
        "    Störung MRA\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('gruppe') == '2093'
    assert e.get('text') == 'Störung MRA'


# ---- Row 24: TASTATUR frei ----
def test_tastatur_frei(parser):
    entries = _parse_block(parser,
        "TASTATUR frei            15:24:57 20.03.\n"
        "    Zentr. : 01  \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('zentrale') == '01'


# ---- Row 25: TEST-ALARM mit Gruppe + Melder + info ----
def test_test_alarm_gruppe_melder_info(parser):
    """T E S T - A L A R M + Gruppe : 0083  Melder :01  00000000 + text"""
    entries = _parse_block(parser,
        "T E S T - A L A R M      14:03:17 20.03.\n"
        "    Gruppe : 0083  Melder :01  00000000 \n"
        "    DKM Krnskmp Freilgr.vorne\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('gruppe') == '83'
    assert e.get('melder') == '1'
    assert e.get('info') == '00000000'
    assert e.get('text') == 'DKM Krnskmp Freilgr.vorne'


# ---- Row 26: TEST-ALARM ohne Melder ----
def test_test_alarm_ohne_melder(parser):
    entries = _parse_block(parser,
        "T E S T - A L A R M      12:52:40 20.03.\n"
        "    Gruppe : 0008              00000000 \n"
        "    RAS Werkzeug/Leuchtmittel\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('gruppe') == '8'
    assert e.get('info') == '00000000'
    assert e.get('text') == 'RAS Werkzeug/Leuchtmittel'


# ---- Row 27: TEST-ALARM zurückgesetzt ----
def test_test_alarm_zurueckgesetzt(parser):
    entries = _parse_block(parser,
        "TEST-ALARM zurückgesetzt 14:03:43 20.03.\n"
        "    Gruppe : 0083              00000000 \n"
        "    DKM Baustoffhalle Krnskmp\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('gruppe') == '83'
    assert e.get('info') == '00000000'
    assert e.get('text') == 'DKM Baustoffhalle Krnskmp'
    assert e['ereignis'] == 'TEST-ALARM-ENDE'


# ---- Row 28: TESTBETRIEB beendet ----
def test_testbetrieb_beendet(parser):
    entries = _parse_block(parser,
        "TESTBETRIEB  beendet     15:13:02 20.03.\n"
        "    Gruppe : 0035                           \n"
        "    DKM Eingang Profimarkt\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('gruppe') == '35'
    assert e.get('text') == 'DKM Eingang Profimarkt'
    assert e['ereignis'] == 'TESTBETRIEB-ENDE'


# ---- Row 29: ÜE abgeschaltet ----
def test_ue_abgeschaltet(parser):
    entries = _parse_block(parser,
        "ÜE abgeschaltet           9:07:44 30.04.\n"
        "    Zentr. : 01     \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e.get('zentrale') == '01'


# ---- Row 30: ZEIT geändert ----
def test_zeit_geaendert(parser):
    entries = _parse_block(parser,
        "Z E I T  geändert        19:30:00 27.09.\n"
        "    akt. Zeit:    14:43     \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e['uhrzeit'] == '19:30:00'
    assert 'akt. Zeit' in e.get('text', '')
    assert e['ereignis'] == 'Uhrzeit geändert'


# ---- Row 11 (ODS): D A T U M geändert ----
def test_datum_geaendert(parser):
    entries = _parse_block(parser,
        "D A T U M  geändert      19:30:00 27.09.\n"
        "    akt. Datum:   23.06.                \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e['uhrzeit'] == '19:30:00'
    assert e['ereignis'] == 'Datum geändert'
    assert 'akt. Datum' in e.get('text', '') or 'akt. Datum' in e.get('info', '')


# ---- Row 15 (ODS): LTG-STÖRUNG mit Leitung + SerienNr ----
def test_ltg_stoerung_leitung_seriennr(parser):
    entries = _parse_block(parser,
        "L T G - S T Ö R U N G    15:44:04 27.09.\n"
        "    Leitung: 0132              SerienNr \n"
        "    Ring-2 OG bis Staffelg.\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e['ereignis'] == 'LTG-STÖRUNG'
    assert e.get('leitung') == '132'
    assert e.get('text') == 'Ring-2 OG bis Staffelg.'
    assert e.get('info') == 'SerienNr'


# ---- Row 16 (ODS): LTG-STÖRUNG aufgehoben mit Leitung + SerienNr ----
def test_ltg_stoerung_aufgehoben_leitung_seriennr(parser):
    entries = _parse_block(parser,
        "LTG-STÖRUNG  aufgehoben  15:44:20 27.09.\n"
        "    Leitung: 0132              SerienNr \n"
        "    Ring-2 OG bis Staffelg.\n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e['ereignis'] == 'LTG-STÖRUNG-ENDE'
    assert e.get('leitung') == '132'
    assert e.get('text') == 'Ring-2 OG bis Staffelg.'
    assert e.get('info') == 'SerienNr'


# ---- Row 33 (ODS): DECKELKONTAKT geschlossen ----
def test_deckelkontakt_geschlossen(parser):
    entries = _parse_block(parser,
        "DECKELKONTAKT geschlossen 8:14:25 24.06.\n"
        "    Zentr. : 01                         \n"
    )
    assert len(entries) == 1
    e = entries[0]
    assert e['uhrzeit'] == '8:14:25'
    assert e.get('zentrale') == '01'
    assert e['ereignis'] == 'DECKELKONTAKT geschl.'
