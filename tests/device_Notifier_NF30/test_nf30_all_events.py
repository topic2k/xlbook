# -*- coding: utf-8 -*-
import pytest
from atl.devices.Notifier_NF30 import DEVICE_EVENTS, parser as nf30_parser


class NotifierTestParser(nf30_parser.Parser):
    def __init__(self):
        super().__init__(None, None)
        self.posted_entries = []

    def post_new_entry(self, entry):
        if isinstance(entry, list):
            self.posted_entries.extend(entry)
        else:
            self.posted_entries.append(entry)


@pytest.fixture
def parser():
    return NotifierTestParser()


@pytest.mark.parametrize("event_key, lines, expected_data", [
    ("AKKUS FEHLEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "AKKUS FEHLEN"], {"event": "Akkus fehlen", "MG": "1", "EM": "5"}),
    ("AKKUSPANNUNG ZU NIEDRIG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "AKKUSPANNUNG ZU NIEDRIG"], {"event": "Akkuspannung zu niedrig", "MG": "1", "EM": "5"}),
    ("AKUSTIK AB", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "AKUSTIK AB"], {"event": "Akustik abgeschaltet", "MG": "1", "EM": "5"}),
    ("AKUSTIK AN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "AKUSTIK AN"], {"event": "Akustik eingeschaltet", "MG": "1", "EM": "5"}),
    ("ALLE AE-AUSGÄNGE ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ALLE AE-AUSGÄNGE ABSCHALTEN"], {"event": "AE-Ausgänge abgeschaltet", "MG": "1", "EM": "5"}),
    ("ALLE AE-AUSGÄNGE EINSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ALLE AE-AUSGÄNGE EINSCHALTEN"], {"event": "AE-Ausgänge eingeschaltet", "MG": "1", "EM": "5"}),
    ("ALLE RELAISAUSGÄNGE ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ALLE RELAISAUSGÄNGE ABSCHALTEN"], {"event": "Alle Relaisausgänge abgeschaltet", "MG": "1", "EM": "5"}),
    ("ALLE RELAISAUSGÄNGE EINSCHALT.", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ALLE RELAISAUSGÄNGE EINSCHALT."], {"event": "Alle Relaisausgänge eingeschaltet", "MG": "1", "EM": "5"}),
    ("ANFANG TAGBETRIEB", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ANFANG TAGBETRIEB"], {"event": "Anfang Tagbetrieb", "MG": "1", "EM": "5"}),
    ("Ausdruck Ereignisspeicher", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "Ausdruck Ereignisspeicher"], {"event": "Ausdruck Ereignisspeicher", "MG": "1", "EM": "5"}),
    ("DOPPELTE ADRESSE", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "DOPPELTE ADRESSE", "TextMG              TextEM"], {"event": "Doppelte Adresse", "MG": "1", "EM": "5", "MGText": "TextMG", "EMText": "TextEM"}),
    ("DRAHTBRUCH AUSGANG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "DRAHTBRUCH AUSGANG"], {"event": "Drahtbruch Ausgang", "MG": "1", "EM": "5"}),
    ("DRAHTBRUCH EINGANG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "DRAHTBRUCH EINGANG", "TextMG              TextEM"], {"event": "Drahtbruch Eingang", "MG": "1", "EM": "5", "MGText": "TextMG", "EMText": "TextEM"}),
    ("EBENE 1", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "EBENE 1"], {"event": "Ebene 1", "MG": "1", "EM": "5"}),
    ("EBENE 2", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "EBENE 2"], {"event": "Ebene 2", "MG": "1", "EM": "5"}),
    ("EBENE 3", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "EBENE 3"], {"event": "Ebene 3", "MG": "1", "EM": "5"}),
    ("ELEMENT ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ELEMENT ABSCHALTEN", "TextMG              TextEM"], {"event": "Element abgeschaltet", "MG": "1", "EM": "5", "MGText": "TextMG", "EMText": "TextEM"}),
    ("ELEMENT EINSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ELEMENT EINSCHALTEN", "TextMG              TextEM"], {"event": "Element eingeschaltet", "MG": "1", "EM": "5", "MGText": "TextMG", "EMText": "TextEM"}),
    ("ELEMENT HINZUGEFÜGT", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ELEMENT HINZUGEFÜGT", "TextMG              TextEM"], {"event": "Element hinzugefügt", "MG": "1", "EM": "5", "MGText": "TextMG", "EMText": "TextEM"}),
    ("ELEMENT-TYP GEÄNDERT", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ELEMENT-TYP GEÄNDERT", "TextMG              TextEM"], {"event": "Element-Typ geändert", "MG": "1", "EM": "5", "MGText": "TextMG", "EMText": "TextEM"}),
    ("ENDE GRUPPENTEST", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ENDE GRUPPENTEST"], {"event": "Gruppentest Ende", "MG": "1", "EM": "5"}),
    ("ENDE TAGBETRIEB", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ENDE TAGBETRIEB"], {"event": "Ende Tagbetrieb", "MG": "1", "EM": "5"}),
    ("ERDSCHLUSS", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ERDSCHLUSS"], {"event": "Erdschluß", "MG": "1", "EM": "5"}),
    ("FALSCHE ANTWORT RING-TREIBER", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "FALSCHE ANTWORT RING-TREIBER"], {"event": "Falsche Antw. Ringtreiber", "MG": "1", "EM": "5"}),
    ("FEHLER CHECKSUMME KONFIG.", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "FEHLER CHECKSUMME KONFIG."], {"event": "Checksummenfehler Konfig.", "MG": "1", "EM": "5"}),
    ("FEHLERHAFTE ANTWORT V. ELEMENT", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "FEHLERHAFTE ANTWORT V. ELEMENT"], {"event": "Fehlerhafte Antwort von Element", "MG": "1", "EM": "5"}),
    ("FEUER", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "FEUER", "TextMG              TextEM"], {"event": "FEUER", "MG": "1", "EM": "5", "MGText": "TextMG", "EMText": "TextEM"}),
    ("FEUER IM TEST", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "FEUER IM TEST", "TextMG              TextEM"], {"event": "Feuer im Test", "MG": "1", "EM": "5", "MGText": "TextMG", "EMText": "TextEM"}),
    ("GRUPPE ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "GRUPPE ABSCHALTEN"], {"event": "Gruppe abgeschaltet", "MG": "1", "EM": "5"}),
    ("GRUPPE EINSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "GRUPPE EINSCHALTEN"], {"event": "Gruppe eingeschaltet", "MG": "1", "EM": "5"}),
    ("KEINE ANTWORT VON ELEMENT", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "KEINE ANTWORT VON ELEMENT", "TextMG              TextEM"], {"event": "Keine Antwort von Element", "MG": "1", "EM": "5", "MGText": "TextMG", "EMText": "TextEM"}),
    ("KURZSCHLUSS AUSGANG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "KURZSCHLUSS AUSGANG"], {"event": "Kurzschluß Ausgang", "MG": "1", "EM": "5"}),
    ("KURZSCHLUSS RINGLEITUNG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "KURZSCHLUSS RINGLEITUNG"], {"event": "Kurzschluß Ringleitung", "MG": "1", "EM": "5"}),
    ("MELDERADRESSE 0 VORHANDEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "MELDERADRESSE 0 VORHANDEN"], {"event": "Adresse 0 vorhanden (Melder)", "MG": "1", "EM": "5"}),
    ("MODULADRESSE 0 VORHANDEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "MODULADRESSE 0 VORHANDEN"], {"event": "Adresse 0 vorhanden (Modul)", "MG": "1", "EM": "5"}),
    ("NETZSPANNUNG FEHLT", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "NETZSPANNUNG FEHLT"], {"event": "Netzspannung fehlt", "MG": "1", "EM": "5"}),
    ("NEUSTART CPU", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "NEUSTART CPU"], {"event": "Neustart CPU", "MG": "1", "EM": "5"}),
    ("NON-PROGRAMMED DEVICE", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "NON-PROGRAMMED DEVICE"], {"event": "Nichtprogr. Element gefunden", "MG": "1", "EM": "5"}),
    ("RÜCKSETZEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "RÜCKSETZEN"], {"event": "Rücksetzen", "MG": "1", "EM": "5"}),
    ("RÜCKSETZEN GRUPPENTEST", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "RÜCKSETZEN GRUPPENTEST"], {"event": "Rücksetzen Gruppentest", "MG": "1", "EM": "5"}),
    ("SST ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "SST ABSCHALTEN"], {"event": "SST abgeschaltet", "MG": "1", "EM": "5"}),
    ("SST EINSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "SST EINSCHALTEN"], {"event": "SST eingeschaltet", "MG": "1", "EM": "5"}),
    ("START GRUPPENTEST", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "START GRUPPENTEST"], {"event": "Gruppe in Test geschaltet", "MG": "1", "EM": "5"}),
    ("STÖRUNG ELEMENT BEI WARTUNG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STÖRUNG ELEMENT BEI WARTUNG", "TextMG              TextEM"], {"event": "Störung Element bei Wartung", "MG": "1", "EM": "5", "MGText": "TextMG", "EMText": "TextEM"}),
    ("STÖRUNG MESSWERT ELEMENT", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STÖRUNG MESSWERT ELEMENT", "TextMG              TextEM"], {"event": "Störung Messwert", "MG": "1", "EM": "5", "MGText": "TextMG", "EMText": "TextEM"}),
    ("STöRUNG NETZ ODER NETZTEIL", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STöRUNG NETZ ODER NETZTEIL"], {"event": "Störung Netzteil", "MG": "1", "EM": "5"}),
    ("STöRUNG VERBINDUNG PSU", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STöRUNG VERBINDUNG PSU"], {"event": "Störung Verbindung PSU", "MG": "1", "EM": "5"}),
    ("STÖRUNG ZUSATZNETZTEIL", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STÖRUNG ZUSATZNETZTEIL"], {"event": "Störung Zusatznetzteil", "MG": "1", "EM": "5"}),
    ("STÖRUNGSRELAIS ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STÖRUNGSRELAIS ABSCHALTEN"], {"event": "Störungsrelais abgeschaltet", "MG": "1", "EM": "5"}),
    ("STÖRUNGSRELAIS EINSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STÖRUNGSRELAIS EINSCHALTEN"], {"event": "Störungsrelais eingeschaltet", "MG": "1", "EM": "5"}),
    ("SUMMER AUS", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "SUMMER AUS"], {"event": "Summer aus", "MG": "1", "EM": "5"}),
    ("UNTERBRECHUNG RINGLEITUNG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "UNTERBRECHUNG RINGLEITUNG"], {"event": "Unterbrechung Ringleitung", "MG": "1", "EM": "5"}),
    ("ÜE EINSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ÜE EINSCHALTEN"], {"event": "ÜE eingeschaltet", "MG": "1", "EM": "5"}),
    ("ÜE ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ÜE ABSCHALTEN"], {"event": "ÜE abgeschaltet", "MG": "1", "EM": "5"}),
    ("VERZÖGERUNGEN ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "VERZÖGERUNGEN ABSCHALTEN"], {"event": "Verzögerungen abgeschaltet", "MG": "1", "EM": "5"}),
    ("WARTUNG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "WARTUNG"], {"event": "Wartung", "MG": "1", "EM": "5"}),
])
def test_event_parsing(parser, event_key, lines, expected_data):
    for line in lines:
        parser.parse_line(line)
    
    assert len(parser.posted_entries) == 1
    entry = parser.posted_entries[0]
    
    for key, value in expected_data.items():
        assert entry.get(key) == value
