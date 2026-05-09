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
    ("AKKUS FEHLEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "AKKUS FEHLEN"], {"event": "Akkus fehlen", "mg": "1", "em": "5"}),
    ("AKKUSPANNUNG ZU NIEDRIG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "AKKUSPANNUNG ZU NIEDRIG"], {"event": "Akkuspannung zu niedrig", "mg": "1", "em": "5"}),
    ("AKUSTIK AB", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "AKUSTIK AB"], {"event": "Akustik abgeschaltet", "mg": "1", "em": "5"}),
    ("AKUSTIK AN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "AKUSTIK AN"], {"event": "Akustik eingeschaltet", "mg": "1", "em": "5"}),
    ("ALLE AE-AUSGÄNGE ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ALLE AE-AUSGÄNGE ABSCHALTEN"], {"event": "AE-Ausgänge abgeschaltet", "mg": "1", "em": "5"}),
    ("ALLE AE-AUSGÄNGE EINSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ALLE AE-AUSGÄNGE EINSCHALTEN"], {"event": "AE-Ausgänge eingeschaltet", "mg": "1", "em": "5"}),
    ("ALLE RELAISAUSGÄNGE ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ALLE RELAISAUSGÄNGE ABSCHALTEN"], {"event": "Alle Relaisausgänge abgeschaltet", "mg": "1", "em": "5"}),
    ("ALLE RELAISAUSGÄNGE EINSCHALT.", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ALLE RELAISAUSGÄNGE EINSCHALT."], {"event": "Alle Relaisausgänge eingeschaltet", "mg": "1", "em": "5"}),
    ("ANFANG TAGBETRIEB", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ANFANG TAGBETRIEB"], {"event": "Anfang Tagbetrieb", "mg": "1", "em": "5"}),
    ("Ausdruck Ereignisspeicher", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "Ausdruck Ereignisspeicher"], {"event": "Ausdruck Ereignisspeicher", "mg": "1", "em": "5"}),
    ("DOPPELTE ADRESSE", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "DOPPELTE ADRESSE", "TextMG              TextEM"], {"event": "Doppelte Adresse", "mg": "1", "em": "5", "mgtext": "TextMG", "emtext": "TextEM"}),
    ("DRAHTBRUCH AUSGANG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "DRAHTBRUCH AUSGANG"], {"event": "Drahtbruch Ausgang", "mg": "1", "em": "5"}),
    ("DRAHTBRUCH EINGANG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "DRAHTBRUCH EINGANG", "TextMG              TextEM"], {"event": "Drahtbruch Eingang", "mg": "1", "em": "5", "mgtext": "TextMG", "emtext": "TextEM"}),
    ("EBENE 1", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "EBENE 1"], {"event": "Ebene 1", "mg": "1", "em": "5"}),
    ("EBENE 2", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "EBENE 2"], {"event": "Ebene 2", "mg": "1", "em": "5"}),
    ("EBENE 3", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "EBENE 3"], {"event": "Ebene 3", "mg": "1", "em": "5"}),
    ("ELEMENT ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ELEMENT ABSCHALTEN", "TextMG              TextEM"], {"event": "Element abgeschaltet", "mg": "1", "em": "5", "mgtext": "TextMG", "emtext": "TextEM"}),
    ("ELEMENT EINSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ELEMENT EINSCHALTEN", "TextMG              TextEM"], {"event": "Element eingeschaltet", "mg": "1", "em": "5", "mgtext": "TextMG", "emtext": "TextEM"}),
    ("ELEMENT HINZUGEFÜGT", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ELEMENT HINZUGEFÜGT", "TextMG              TextEM"], {"event": "Element hinzugefügt", "mg": "1", "em": "5", "mgtext": "TextMG", "emtext": "TextEM"}),
    ("ELEMENT-TYP GEÄNDERT", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ELEMENT-TYP GEÄNDERT", "TextMG              TextEM"], {"event": "Element-Typ geändert", "mg": "1", "em": "5", "mgtext": "TextMG", "emtext": "TextEM"}),
    ("ENDE GRUPPENTEST", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ENDE GRUPPENTEST"], {"event": "Gruppentest Ende", "mg": "1", "em": "5"}),
    ("ENDE TAGBETRIEB", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ENDE TAGBETRIEB"], {"event": "Ende Tagbetrieb", "mg": "1", "em": "5"}),
    ("ERDSCHLUSS", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ERDSCHLUSS"], {"event": "Erdschluß", "mg": "1", "em": "5"}),
    ("FALSCHE ANTWORT RING-TREIBER", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "FALSCHE ANTWORT RING-TREIBER"], {"event": "Falsche Antw. Ringtreiber", "mg": "1", "em": "5"}),
    ("FEHLER CHECKSUMME KONFIG.", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "FEHLER CHECKSUMME KONFIG."], {"event": "Checksummenfehler Konfig.", "mg": "1", "em": "5"}),
    ("FEHLERHAFTE ANTWORT V. ELEMENT", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "FEHLERHAFTE ANTWORT V. ELEMENT"], {"event": "Fehlerhafte Antwort von Element", "mg": "1", "em": "5"}),
    ("FEUER", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "FEUER", "TextMG              TextEM"], {"event": "FEUER", "mg": "1", "em": "5", "mgtext": "TextMG", "emtext": "TextEM"}),
    ("FEUER IM TEST", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "FEUER IM TEST", "TextMG              TextEM"], {"event": "Feuer im Test", "mg": "1", "em": "5", "mgtext": "TextMG", "emtext": "TextEM"}),
    ("GRUPPE ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "GRUPPE ABSCHALTEN"], {"event": "Gruppe abgeschaltet", "mg": "1", "em": "5"}),
    ("GRUPPE EINSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "GRUPPE EINSCHALTEN"], {"event": "Gruppe eingeschaltet", "mg": "1", "em": "5"}),
    ("KEINE ANTWORT VON ELEMENT", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "KEINE ANTWORT VON ELEMENT", "TextMG              TextEM"], {"event": "Keine Antwort von Element", "mg": "1", "em": "5", "mgtext": "TextMG", "emtext": "TextEM"}),
    ("KURZSCHLUSS AUSGANG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "KURZSCHLUSS AUSGANG"], {"event": "Kurzschluß Ausgang", "mg": "1", "em": "5"}),
    ("KURZSCHLUSS RINGLEITUNG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "KURZSCHLUSS RINGLEITUNG"], {"event": "Kurzschluß Ringleitung", "mg": "1", "em": "5"}),
    ("MELDERADRESSE 0 VORHANDEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "MELDERADRESSE 0 VORHANDEN"], {"event": "Adresse 0 vorhanden (Melder)", "mg": "1", "em": "5"}),
    ("MODULADRESSE 0 VORHANDEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "MODULADRESSE 0 VORHANDEN"], {"event": "Adresse 0 vorhanden (Modul)", "mg": "1", "em": "5"}),
    ("NETZSPANNUNG FEHLT", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "NETZSPANNUNG FEHLT"], {"event": "Netzspannung fehlt", "mg": "1", "em": "5"}),
    ("NEUSTART CPU", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "NEUSTART CPU"], {"event": "Neustart CPU", "mg": "1", "em": "5"}),
    ("NON-PROGRAMMED DEVICE", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "NON-PROGRAMMED DEVICE"], {"event": "Nichtprogr. Element gefunden", "mg": "1", "em": "5"}),
    ("RÜCKSETZEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "RÜCKSETZEN"], {"event": "Rücksetzen", "mg": "1", "em": "5"}),
    ("RÜCKSETZEN GRUPPENTEST", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "RÜCKSETZEN GRUPPENTEST"], {"event": "Rücksetzen Gruppentest", "mg": "1", "em": "5"}),
    ("SST ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "SST ABSCHALTEN"], {"event": "SST abgeschaltet", "mg": "1", "em": "5"}),
    ("SST EINSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "SST EINSCHALTEN"], {"event": "SST eingeschaltet", "mg": "1", "em": "5"}),
    ("START GRUPPENTEST", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "START GRUPPENTEST"], {"event": "Gruppe in Test geschaltet", "mg": "1", "em": "5"}),
    ("STÖRUNG ELEMENT BEI WARTUNG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STÖRUNG ELEMENT BEI WARTUNG", "TextMG              TextEM"], {"event": "Störung Element bei Wartung", "mg": "1", "em": "5", "mgtext": "TextMG", "emtext": "TextEM"}),
    ("STÖRUNG MESSWERT ELEMENT", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STÖRUNG MESSWERT ELEMENT", "TextMG              TextEM"], {"event": "Störung Messwert", "mg": "1", "em": "5", "mgtext": "TextMG", "emtext": "TextEM"}),
    ("STöRUNG NETZ ODER NETZTEIL", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STöRUNG NETZ ODER NETZTEIL"], {"event": "Störung Netzteil", "mg": "1", "em": "5"}),
    ("STöRUNG VERBINDUNG PSU", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STöRUNG VERBINDUNG PSU"], {"event": "Störung Verbindung PSU", "mg": "1", "em": "5"}),
    ("STÖRUNG ZUSATZNETZTEIL", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STÖRUNG ZUSATZNETZTEIL"], {"event": "Störung Zusatznetzteil", "mg": "1", "em": "5"}),
    ("STÖRUNGSRELAIS ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STÖRUNGSRELAIS ABSCHALTEN"], {"event": "Störungsrelais abgeschaltet", "mg": "1", "em": "5"}),
    ("STÖRUNGSRELAIS EINSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "STÖRUNGSRELAIS EINSCHALTEN"], {"event": "Störungsrelais eingeschaltet", "mg": "1", "em": "5"}),
    ("SUMMER AUS", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "SUMMER AUS"], {"event": "Summer aus", "mg": "1", "em": "5"}),
    ("UNTERBRECHUNG RINGLEITUNG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "UNTERBRECHUNG RINGLEITUNG"], {"event": "Unterbrechung Ringleitung", "mg": "1", "em": "5"}),
    ("ÜE EINSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ÜE EINSCHALTEN"], {"event": "ÜE eingeschaltet", "mg": "1", "em": "5"}),
    ("ÜE ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "ÜE ABSCHALTEN"], {"event": "ÜE abgeschaltet", "mg": "1", "em": "5"}),
    ("VERZÖGERUNGEN ABSCHALTEN", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "VERZÖGERUNGEN ABSCHALTEN"], {"event": "Verzögerungen abgeschaltet", "mg": "1", "em": "5"}),
    ("WARTUNG", ["Mon 01/01/2026 12:00:00 G01 S05 Typ", "WARTUNG"], {"event": "Wartung", "mg": "1", "em": "5"}),
])
def test_event_parsing(parser, event_key, lines, expected_data):
    for line in lines:
        parser.parse_line(line)
    
    assert len(parser.posted_entries) == 1
    entry = parser.posted_entries[0]
    
    for key, value in expected_data.items():
        assert entry.get(key) == value


def test_parallel_csv_parse_preserves_event_order(monkeypatch):
    class ReversedResultExecutor:
        def __init__(self, max_workers=None):
            self.max_workers = max_workers

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            return False

        def map(self, func, chunks):
            return [func(chunk) for chunk in reversed(list(chunks))]

    parser = NotifierTestParser()
    monkeypatch.setattr(parser, '_can_parse_parallel', lambda total: True)
    monkeypatch.setattr(nf30_parser, 'PARALLEL_CHUNK_SIZE', 2)
    monkeypatch.setattr(nf30_parser, 'ProcessPoolExecutor', ReversedResultExecutor)

    lines = ["Index,Date/Time,Identity,Zone Text,Device Text,Event Description"]
    for i in range(6):
        lines.append(f"{i},Mon 01/01/2026 12:00:0{i},G{i + 1:02d} S05 Typ,MG {i},EM {i},FEUER")

    parser.parse_list(lines)

    assert [entry['uhrzeit'] for entry in parser.posted_entries] == [f"12:00:0{i}" for i in range(6)]
    assert [entry['mg'] for entry in parser.posted_entries] == [str(i + 1) for i in range(6)]


@pytest.mark.parametrize("cpu_count, chunk_count, expected_workers", [
    (1, 10, 1),
    (2, 10, 1),
    (4, 10, 3),
    (8, 10, 7),
    (32, 99, nf30_parser.PARALLEL_MAX_WORKERS_CAP),
    (8, 3, 3),
])
def test_parallel_worker_count_depends_on_cpu(monkeypatch, cpu_count, chunk_count, expected_workers):
    monkeypatch.setattr(nf30_parser.os, 'process_cpu_count', lambda: cpu_count)
    monkeypatch.setattr(nf30_parser.os, 'cpu_count', lambda: cpu_count)

    assert nf30_parser._get_parallel_worker_count(chunk_count) == expected_workers
