# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import csv
import multiprocessing
import os
import re
from concurrent.futures import ProcessPoolExecutor

from . import DEVICE_EVENTS
from ..base import ParserBase

# Zuordnung serieller Raw-Event-Namen → kanonische Event-Namen.
# Diese Umbenennung geschieht ausschließlich beim seriellen Parsen,
# nicht über DEVICE_EVENTS (das nur für CSV-Events zuständig ist).
SERIAL_EVENT_MAP = {
    "ABSCHALTUNG aufgehoben": "ABSCHALTUNG-ENDE",
    "D A T U M  geändert": "Datum geändert",
    "EINSCHALTEN beendet": "EINSCHALTEN-ENDE",
    "LTG-STÖRUNG aufgehoben": "LTG-STÖRUNG-ENDE",
    "REVISION zurückgesetzt": "REVISION zurückges.",
    "STÖRUNG aufgehoben": "STÖRUNG-ENDE",
    "SYST. STÖRUNG erkannt": "SYST. STÖRUNG",
    "SYST. STÖRUNG beendet": "SYST. STÖRUNG-ENDE",
    "SYST. STÖRUNG  beendet": "SYST. STÖRUNG-ENDE",
    "TEST-ALARM zurückgesetzt": "TEST-ALARM-ENDE",
    "TESTBETRIEB beendet": "TESTBETRIEB-ENDE",
    "Z E I T  geändert": "Uhrzeit geändert",
    "DECKELKONTAKT geschlossen": "DECKELKONTAKT geschl.",
}

PARALLEL_PARSE_THRESHOLD = 50
PARALLEL_CHUNK_SIZE = 25
PARALLEL_MAX_WORKERS_CAP = 10

# Regex for serial output lines
# Example: 21.04.26 12:00:00 FEUER
RE_SERIAL_HEADER = re.compile(r'.*?(\d{2}\.\d{2}\.\d{2,4})\s+(\d{1,2}:\d{2}:\d{2})\s+(.*)$')
# Example:    G:   34  M:    4
RE_SERIAL_DETAILS = re.compile(r'.*?G:\s*(\d+)\s*M:\s*(\d+).*$')
# Example:    Z:    1
RE_SERIAL_ZENTRALE = re.compile(r'.*?Z:\s*(\d+).*$', re.IGNORECASE)

# Weitere serielle Formate
# Example: Melder: 10/1
RE_SERIAL_MELDER_ALT = re.compile(r'.*?Melder:\s*(\d+)/(\d+).*$', re.IGNORECASE)
# Beispiel (druckbreites IQ8-Format): "A B S C H A L T U N G    15:06:55 23.06."
RE_SERIAL_HEADER_EVT_FIRST = re.compile(r'^\s*([A-ZÄÖÜẞa-zäöü](?:\s+[A-ZÄÖÜẞa-zäöü])+?)\s+(\d{1,2}:\d{2}:\d{2})\s+(\d{2}\.\d{2})\.?\s*$')
# Kompaktes Event-first Format: "EINSCHALTEN  beendet     15:26:08 20.03."
# oder "ABSCHALTUNG  aufgehoben  15:26:40 20.03."
RE_SERIAL_HEADER_COMPACT = re.compile(r'^\s*(.+?)\s+(\d{1,2}:\d{2}:\d{2})\s+(\d{2}\.\d{2})\.?\s*$')
RE_SERIAL_GRUPPE = re.compile(r'.*?Gruppe\s*:\s*(\d+)\s*(.*?)\s*$', re.IGNORECASE)
# Gruppe + Melder auf einer Zeile: "Gruppe : 0001  Melder :02  00000000"
RE_SERIAL_GRUPPE_MELDER = re.compile(r'.*?Gruppe\s*:\s*(\d+).*?Melder\s*:?\s*(\d+)\s*(.*?)\s*$', re.IGNORECASE)
# Relais : 0011              Sammelstörung
RE_SERIAL_RELAIS = re.compile(r'.*?Relais\s*:\s*(\d+)\s*(.*?)\s*$', re.IGNORECASE)
# Leitung: 0100              Deckelk.
RE_SERIAL_LEITUNG = re.compile(r'.*?Leitung\s*:\s*(\d+)\s*(.*?)\s*$', re.IGNORECASE)
# Zentr. : 01            ERRICHTER
RE_SERIAL_ZENTRALE_EXT = re.compile(r'.*?Zentr\.?\s*:\s*(\d+)\s*(.*?)\s*$', re.IGNORECASE)
# SYST. STÖRUNG Detail: "Netzstörung    Zentr. :01  kurz"
RE_SERIAL_SYST_DETAIL = re.compile(r'^\s*(\S+(?:\s+\S+)?)\s+Zentr\.?\s*:?\s*(\d+)\s*(.*?)\s*$', re.IGNORECASE)


def _normalize_event_name(s):
    if not s:
        return ''
    s = s.replace('Ö', 'O').replace('Ü', 'U').replace('Ä', 'A').replace('ö', 'o').replace('ü', 'u').replace('ä', 'a').replace('ß', 'ss').replace('ẞ', 'SS')
    s = "".join(c for c in s if c.isalnum())
    return s.upper()


def _esser_iq8_event_message(entry, missing_events):
    event_name = entry.get('ereignis', '')
    if not event_name:
        return None

    is_unknown = event_name not in DEVICE_EVENTS
    is_missing = False
    if not is_unknown:
        norm_key = _normalize_event_name(event_name)
        is_missing = norm_key in missing_events

    if not is_unknown and not is_missing:
        return None

    status = "Unbekanntes" if is_unknown else "Ungetestetes"
    columns = ['nr.', 'datum', 'uhrzeit', 'ereignis', 'objekt 1', 'objekt 2', 'parameter']
    present_cols = [c for c in columns if c in entry]
    realdaten = ";".join([str(entry.get(c, '')) for c in present_cols])

    return (
        f"HINWEIS: {status} Ereignis '{event_name}' aufgetreten.\n"
        f"Bitte senden Sie folgende Daten an den Entwickler (Hilfe-Menu -> Support-Email):\n"
        f"Ereignis-Bezeichnung: {event_name}\n"
        f"Realdaten:\n{realdaten}\n"
    )


def _esser_iq8_parse_entry(entry):
    # Bei serieller Übertragung kann 'ereignis' bereits bereinigt sein
    # oder noch das Original enthalten.
    
    # MG-EM extrahieren (CSV-Format: 'objekt 1' / 'objekt 2')
    obj1 = entry.get('objekt 1')
    if obj1:
        a, b, c = obj1.partition(': ')
        if a:
            entry[a.lower()] = c
            if a.lower() == 'gruppe':
                entry['event'] = c

    obj2 = entry.get('objekt 2')
    if obj2:
        a, b, c = obj2.partition(': ')
        if a:
            # Sonderfälle
            if not c:
                if a.lower() == 'erdschluss':
                    entry['text'] = 'Erdschluss'
                else:
                    entry[a.lower()] = a
            else:
                entry[a.lower()] = c
                if a.lower() == 'melder':
                    entry['event'] = c

    # CSV-Feld 'parameter' → 'text' (Spaltenumbenennung)
    if 'parameter' in entry and 'text' not in entry:
        val = entry.pop('parameter')
        if val:
            entry['text'] = val

    try:
        raw_evt = entry['ereignis']
        if raw_evt in DEVICE_EVENTS:
            entry['ereignis'] = DEVICE_EVENTS[raw_evt][0]
        else:
            # Versuche normalisierten Vergleich
            norm_raw = _normalize_event_name(raw_evt)
            for k, v in DEVICE_EVENTS.items():
                if _normalize_event_name(k) == norm_raw:
                    entry['ereignis'] = v[0]
                    break
    except KeyError:
        # Ist Event nicht in der Liste der bekannten, dann mitteilen
        pass

    # Bei MG von Kopplern gibt es keine EM, deshalb
    # Automatisch auf '1' setzen (für Wartungstabelle ausfüllen).
    # TODO: Automatisch '1' per Voreinstellung de-/aktivieren
    if 'event' in entry and not entry.get('event'):
        entry['event'] = '1'

    return entry


def _esser_iq8_parse_chunk(args):
    chunk_index, rows, missing_events = args
    entries = []
    messages = []
    for row_index, item in rows:
        entry = {k.lower(): v for k, v in item.items()}
        msg = _esser_iq8_event_message(entry, missing_events)
        if msg:
            messages.append((row_index, msg))
        entries.append((row_index, _esser_iq8_parse_entry(entry)))
    return chunk_index, entries, messages


def _get_parallel_worker_count(chunk_count=None):
    cpu_count = os.process_cpu_count() or os.cpu_count() or 1
    if cpu_count <= 2:
        return 1

    worker_count = cpu_count - 1
    worker_count = min(worker_count, PARALLEL_MAX_WORKERS_CAP)
    if chunk_count is not None:
        worker_count = min(worker_count, chunk_count)
    return max(1, worker_count)


class Parser(ParserBase):
    _missing_events = None

    @staticmethod
    def _normalize(s):
        return _normalize_event_name(s)

    @classmethod
    def _load_missing_events(cls):
        if cls._missing_events is not None:
            return
        cls._missing_events = set()
        report_file = os.path.join(os.path.dirname(__file__), 'event_coverage_report.txt')
        if os.path.exists(report_file):
            try:
                with open(report_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        if ': Fehlt' in line:
                            event_key = line.split(':')[0].strip()
                            cls._missing_events.add(cls._normalize(event_key))
            except Exception:
                pass

    def __init__(self, mcp_cmd_pipe, event_queue):
        super().__init__(mcp_cmd_pipe, event_queue)
        self._load_missing_events()
        self.fieldnames = None
        self._current_event = None
        self._line_buffer = ''

    def _flush_fragment_block(self):
        """Verarbeitet den gesammelten Fragment-Block.

        Setzt die Fragmente zu logischen Zeilen zusammen und gibt sie
        an _parse_complete_line weiter.
        """
        if not self._line_buffer:
            return
        block = self._line_buffer
        self._line_buffer = ''

        # Versuche den Block in logische Zeilen aufzuteilen:
        # 1. Header-Zeile (enthält HH:MM:SS DD.MM.)
        # 2. Detail-Zeile (Gruppe/Relais/Leitung/Zentr./G:/Z:)
        # 3. Text-Zeile (Rest)
        # Trenne am Zeitformat-Muster
        parts = re.split(r'(\d{1,2}:\d{2}:\d{2}\s+\d{2}\.\d{2}\.)', block)
        if len(parts) >= 3:
            # parts[0] = Event-Text vor Zeit, parts[1] = Zeit+Datum, parts[2] = Rest
            header = parts[0] + parts[1]
            rest = ''.join(parts[2:]).strip()
            self._parse_complete_line(header.strip())
            # Rest kann Detail + Text enthalten
            if rest:
                # Versuche Detail-Keywords zu finden
                detail_match = re.match(
                    r'((?:Gruppe|Relais|Leitung|Zentr\.?|G:|Z:)\s*:?\s*\d+(?:\s+Melder\s*:?\s*\d+)?(?:\s+\S+)*?)'
                    r'(?:\s{3,}(.+))?$',
                    rest, re.IGNORECASE
                )
                if detail_match:
                    self._parse_complete_line(detail_match.group(1).strip())
                    if detail_match.group(2):
                        self._parse_complete_line(detail_match.group(2).strip())
                else:
                    # Kein Detail-Keyword -> alles als eine Zeile
                    self._parse_complete_line(rest)
        else:
            # Kein Zeitformat gefunden -> als einzelne Zeile verarbeiten
            self._parse_complete_line(block.strip())

    def _is_recognizable(self, buf):
        """Prüft ob der Puffer als Header oder Detail erkannt wird."""
        # Compact-Header darf keine Detail-Keywords enthalten
        compact = RE_SERIAL_HEADER_COMPACT.match(buf)
        if compact:
            evt = compact.group(1).strip()
            if re.match(r'^(Gruppe|Relais|Leitung|Zentr|Melder|G:|Z:|akt\.)', evt, re.IGNORECASE):
                compact = None
        return bool(
            RE_SERIAL_HEADER.match(buf) or
            RE_SERIAL_HEADER_EVT_FIRST.match(buf) or
            compact or
            RE_SERIAL_DETAILS.match(buf) or
            RE_SERIAL_GRUPPE_MELDER.match(buf) or
            RE_SERIAL_SYST_DETAIL.match(buf) or
            RE_SERIAL_GRUPPE.match(buf) or
            RE_SERIAL_RELAIS.match(buf) or
            RE_SERIAL_LEITUNG.match(buf) or
            RE_SERIAL_ZENTRALE_EXT.match(buf) or
            RE_SERIAL_ZENTRALE.match(buf) or
            RE_SERIAL_MELDER_ALT.match(buf)
        )

    def parse_line(self, line: str):
        line = line.strip('\r\n')

        # Leerzeile / nur Whitespace -> Fragment-Block flushen
        if not line.strip():
            self._flush_fragment_block()
            return

        # An den Puffer anhängen (für fragmentierte RS485-Daten)
        if self._line_buffer:
            self._line_buffer += line.strip()
        else:
            self._line_buffer = line.strip()

        buf = self._line_buffer

        if self._is_recognizable(buf):
            # Vollständige Header- oder Detail-Zeile erkannt -> sofort verarbeiten
            self._line_buffer = ''
            self._parse_complete_line(buf)
        # Sonst: im Puffer belassen, wird bei Leerzeile oder nächstem
        # erkannten Header/Detail geflusht

    def flush_line_buffer(self):
        """Flusht den Zeilenpuffer am Ende der Datei."""
        self._flush_fragment_block()

    def _parse_complete_line(self, line: str):
        line = line.strip()
        if not line:
            return

        from ... import logger
        log = logger.get_logger()
        log.info(f"IQ8 Parser: _parse_complete_line({repr(line)})")

        # Variante 1: Klassisches Format (Datum zuerst)
        header_match = RE_SERIAL_HEADER.match(line)
        if header_match:
            log.info("IQ8 Parser: Header match (date-first)!")
            self.finalize_pending()

            datum, uhrzeit, ereignis_raw = header_match.groups()
            ereignis_raw = ereignis_raw.strip()
            self._current_event = {
                'datum': datum,
                'uhrzeit': uhrzeit,
                'ereignis': ereignis_raw,
                '_line_count': 1
            }
            return

        # Variante 2: Druckbreites Format (Event zuerst: "A B S C H A L T U N G    15:06:55 23.06.")
        evt_first = RE_SERIAL_HEADER_EVT_FIRST.match(line)
        if evt_first:
            log.info("IQ8 Parser: Header match (event-first spaced)!")
            self.finalize_pending()
            ev_spaced, uhrzeit, ddmm = evt_first.groups()
            ereignis_raw = ev_spaced.replace(' ', '')
            try:
                from datetime import datetime
                yy = datetime.now().strftime('%y')
            except Exception:
                yy = '00'
            datum = f"{ddmm}.{yy}"
            self._current_event = {
                'datum': datum,
                'uhrzeit': uhrzeit,
                'ereignis': ereignis_raw,
                '_line_count': 1,
                '_evt_first': True,
                '_saw_detail': False,
            }
            return

        # Variante 3: Kompaktes Event-first Format
        # "EINSCHALTEN  beendet     15:26:08 20.03."
        # "ABSCHALTUNG  aufgehoben  15:26:40 20.03."
        # "BEDIENSTUFE geändert     15:27:24 20.03."
        compact_match = RE_SERIAL_HEADER_COMPACT.match(line)
        if compact_match:
            ereignis_raw, uhrzeit, ddmm = compact_match.groups()
            ereignis_raw = ereignis_raw.strip()
            # Nur akzeptieren wenn der Event-Teil keine reinen Zahlen/Detail-Keywords enthält
            if not re.match(r'^(Gruppe|Relais|Leitung|Zentr|Melder|G:|Z:|akt\.)', ereignis_raw, re.IGNORECASE):
                log.info(f"IQ8 Parser: Header match (compact event-first): {repr(ereignis_raw)}")
                self.finalize_pending()
                try:
                    from datetime import datetime
                    yy = datetime.now().strftime('%y')
                except Exception:
                    yy = '00'
                datum = f"{ddmm}.{yy}"
                self._current_event = {
                    'datum': datum,
                    'uhrzeit': uhrzeit,
                    'ereignis': ereignis_raw,
                    '_line_count': 1,
                    '_evt_first': True,
                    '_saw_detail': False,
                }
                return

        if self._current_event:
            self._current_event['_line_count'] += 1
            if self._parse_detail_line(line):
                pass  # Detail wurde geparst
            elif line.strip():
                log.info("IQ8 Parser: Zusatztext match!")
                if 'text' in self._current_event:
                    self._current_event['text'] += " " + line.strip()
                else:
                    self._current_event['text'] = line.strip()

            # Auto-flush logic
            self._auto_flush()
        else:
            log.info("IQ8 Parser: Line ignored (no current event and no header match)")

    def _parse_detail_line(self, line: str) -> bool:
        """Parst eine Detailzeile und gibt True zurück wenn erkannt."""
        from ... import logger
        log = logger.get_logger()

        # G:   34  M:    4
        details_match = RE_SERIAL_DETAILS.match(line)
        if details_match:
            log.info("IQ8 Parser: Details match (G/M)!")
            self._current_event['gruppe'] = details_match.group(1)
            self._current_event['melder'] = details_match.group(2)
            self._current_event['event'] = details_match.group(2)
            self._current_event['_saw_detail'] = True
            return True

        # Gruppe : 0001  Melder :02  00000000
        gruppe_melder = RE_SERIAL_GRUPPE_MELDER.match(line)
        if gruppe_melder:
            g = gruppe_melder.group(1).lstrip('0') or '0'
            m = gruppe_melder.group(2).lstrip('0') or '0'
            self._current_event['gruppe'] = g
            self._current_event['melder'] = m
            self._current_event['event'] = m
            self._current_event['_saw_detail'] = True
            rest = gruppe_melder.group(3).strip()
            if rest:
                self._current_event['info'] = rest
            log.info(f"IQ8 Parser: Gruppe+Melder erkannt -> G:{g} M:{m}")
            return True

        # SYST. STÖRUNG Detail: "Netzstörung    Zentr. :01  kurz"
        syst_detail = RE_SERIAL_SYST_DETAIL.match(line)
        if syst_detail:
            text_val = syst_detail.group(1).strip()
            z = syst_detail.group(2).strip()
            info_val = syst_detail.group(3).strip()
            self._current_event['text'] = text_val
            self._current_event['zentrale'] = z
            if info_val:
                self._current_event['info'] = info_val
            self._current_event['_saw_detail'] = True
            log.info(f"IQ8 Parser: SYST.Detail erkannt -> text:{text_val} Z:{z} info:{info_val}")
            return True

        # Gruppe : 0012              Kurz/Unt
        gruppe_match = RE_SERIAL_GRUPPE.match(line)
        if gruppe_match:
            g = gruppe_match.group(1).lstrip('0') or '0'
            self._current_event['gruppe'] = g
            self._current_event['_saw_detail'] = True
            rest = gruppe_match.group(2).strip()
            if rest:
                self._current_event['info'] = rest
            log.info(f"IQ8 Parser: Gruppe erkannt -> {g}")
            return True

        # Relais : 0011              Sammelstörung
        relais_match = RE_SERIAL_RELAIS.match(line)
        if relais_match:
            r = relais_match.group(1).lstrip('0') or '0'
            self._current_event['relais'] = r
            self._current_event['_saw_detail'] = True
            rest = relais_match.group(2).strip()
            if rest:
                self._current_event['_detail_rest'] = rest
            log.info(f"IQ8 Parser: Relais erkannt -> {r}")
            return True

        # Leitung: 0100              Deckelk.
        leitung_match = RE_SERIAL_LEITUNG.match(line)
        if leitung_match:
            l = leitung_match.group(1).lstrip('0') or '0'
            self._current_event['leitung'] = l
            self._current_event['_saw_detail'] = True
            rest = leitung_match.group(2).strip()
            if rest:
                self._current_event['_detail_rest'] = rest
            log.info(f"IQ8 Parser: Leitung erkannt -> {l}")
            return True

        # Zentr. : 01            ERRICHTER
        zentrale_ext = RE_SERIAL_ZENTRALE_EXT.match(line)
        if zentrale_ext:
            self._current_event['zentrale'] = zentrale_ext.group(1)
            self._current_event['_saw_detail'] = True
            rest = zentrale_ext.group(2).strip()
            if rest:
                self._current_event['text'] = rest
            log.info(f"IQ8 Parser: Zentrale erkannt -> {zentrale_ext.group(1)}")
            return True

        # Z:    1
        zentrale_match = RE_SERIAL_ZENTRALE.match(line)
        if zentrale_match:
            log.info("IQ8 Parser: Zentrale match!")
            self._current_event['zentrale'] = zentrale_match.group(1)
            self._current_event['_saw_detail'] = True
            return True

        # Melder: 10/1
        melder_alt_match = RE_SERIAL_MELDER_ALT.match(line)
        if melder_alt_match:
            log.info("IQ8 Parser: Melder alt match!")
            self._current_event['gruppe'] = melder_alt_match.group(1)
            self._current_event['melder'] = melder_alt_match.group(2)
            self._current_event['event'] = melder_alt_match.group(2)
            self._current_event['_saw_detail'] = True
            return True

        return False

    def _auto_flush(self):
        """Auto-flush Logik für serielle Events."""
        if not self._current_event:
            return

        # Nicht auto-flushen wenn noch Text im Puffer wartet
        if self._line_buffer.strip():
            return

        from ... import logger
        log = logger.get_logger()

        ev_info = DEVICE_EVENTS.get(self._current_event['ereignis'])
        if ev_info:
            # Serielle Events haben typischerweise 3 Zeilen (Header + Detail + Text),
            # auch wenn DEVICE_EVENTS sie als 2-Zeiler markiert (CSV-Format).
            # Bei Event-first Formaten immer auf mindestens 3 Zeilen warten.
            if self._current_event.get('_evt_first'):
                expected = 3
            else:
                expected = 3 if ev_info[1] else 2
            if self._current_event['_line_count'] >= expected:
                log.info(f"IQ8 Parser: Auto-flush (expected {expected} lines reached)")
                self.finalize_pending()
        else:
            # Unbekannte Events: nach Detail + Text oder max 3 Zeilen flushen
            lc = self._current_event['_line_count']
            has_detail = self._current_event.get('_saw_detail', False)
            has_text = 'text' in self._current_event

            if has_detail and has_text:
                log.info("IQ8 Parser: Auto-flush (detail + parameter found)")
                self.finalize_pending()
            elif lc >= 3 and has_detail:
                log.info("IQ8 Parser: Auto-flush (detail found, max 3 lines)")
                self.finalize_pending()
            elif lc >= 2 and not has_detail:
                # 2 Zeilen ohne Detail -> wahrscheinlich nur Text
                log.info("IQ8 Parser: Auto-flush (no detail, >=2 lines)")
                self.finalize_pending()
            elif lc >= 3:
                log.info("IQ8 Parser: Auto-flush (max 3 lines reached)")
                self.finalize_pending()

    def finalize_pending(self):
        # Zuerst den Zeilenpuffer verarbeiten (könnte noch Text/Parameter enthalten)
        if self._line_buffer.strip() and self._current_event:
            buf = self._line_buffer
            self._line_buffer = ''
            self._parse_complete_line(buf)
        if self._current_event:
            from ... import logger
            log = logger.get_logger()
            log.info(f"IQ8 Parser: finalize_pending() for event {repr(self._current_event.get('ereignis'))}")
            # Resolve _detail_rest: if 'text' already set (from 3rd line), rest → info; else rest → text
            detail_rest = self._current_event.pop('_detail_rest', None)
            if detail_rest:
                if 'text' in self._current_event:
                    self._current_event.setdefault('info', detail_rest)
                else:
                    self._current_event['text'] = detail_rest
            # Clean up internal helper fields before posting
            for key in list(self._current_event):
                if key.startswith('_'):
                    del self._current_event[key]
            # Serielle Raw-Events umbenennen (eigene Zuordnungsliste)
            raw_evt = self._current_event.get('ereignis', '')
            if raw_evt in SERIAL_EVENT_MAP:
                self._current_event['ereignis'] = SERIAL_EVENT_MAP[raw_evt]
            else:
                # Normalisierte Suche (mehrfache Leerzeichen → einfach)
                norm = ' '.join(raw_evt.split())
                if norm in SERIAL_EVENT_MAP:
                    self._current_event['ereignis'] = SERIAL_EVENT_MAP[norm]
            entry = self.parse_entry(self._current_event)
            self.check_and_notify_event(entry)
            self.post_new_entry(entry)
            self._current_event = None

    def parse_list(self, eventlist, total=None, start_index=0):
        if start_index == 0 or not self.fieldnames:
            eventlist[0] = self.remove_control_chars(eventlist[0])
            # Prüfen ob die Daten CSV-Format haben (Semikolon-getrennt mit 'Ereignis'-Spalte)
            # Bei seriellen Logdateien (.log, .txt) ist das nicht der Fall
            if ';' not in eventlist[0]:
                # Kein CSV-Format -> als serielle Logdatei zeilenweise parsen
                super().parse_list(eventlist, total=total, start_index=start_index)
                return
            reader = csv.DictReader(eventlist, dialect='excel', delimiter=';', restval='')
            self.fieldnames = reader.fieldnames
            # Validierung: Prüfen ob wichtige Header vorhanden sind (nur bei CSV)
            if self.fieldnames and 'Ereignis' not in self.fieldnames:
                self.post_app_msg(
                    "FEHLER: Das Dateiformat scheint ungültig zu sein.\n"
                    "Die Spalte 'Ereignis' wurde nicht gefunden.\n"
                    "Bitte prüfen Sie, ob Sie das richtige Gerät ausgewählt haben.",
                    reset_parser=False
                )
                return
        else:
            reader = csv.DictReader(eventlist, fieldnames=self.fieldnames, dialect='excel', delimiter=';', restval='')

        if total is None:
            total = len(eventlist) - (1 if start_index == 0 else 0)

        if self._can_parse_parallel(total):
            self._parse_reader_parallel(reader, total=total, start_index=start_index)
        else:
            self._parse_reader_serial(reader, total=total, start_index=start_index)

    def _can_parse_parallel(self, total):
        if total < PARALLEL_PARSE_THRESHOLD:
            return False
        if multiprocessing.current_process().daemon:
            return False
        return _get_parallel_worker_count() > 1

    def _parse_reader_serial(self, reader, total, start_index):
        def callback(item):
            entry = {k.lower(): v for k, v in item.items()}
            self.check_and_notify_event(entry)
            entry = self.parse_entry(entry)
            self.post_new_entry(entry)

        self.process_iterable(reader, callback, total=total, start_index=start_index)

    def _parse_reader_parallel(self, reader, total, start_index):
        if self.cmd_pipe:
            self.cmd_pipe.send('start_gauge')

        try:
            rows = list(enumerate(reader, start=start_index))
            chunks = [
                (chunk_index, rows[pos:pos + PARALLEL_CHUNK_SIZE], self._missing_events)
                for chunk_index, pos in enumerate(range(0, len(rows), PARALLEL_CHUNK_SIZE))
            ]
            max_workers = _get_parallel_worker_count(len(chunks))
            try:
                with ProcessPoolExecutor(max_workers=max_workers) as executor:
                    results = sorted(executor.map(_esser_iq8_parse_chunk, chunks), key=lambda item: item[0])
            except Exception:
                results = [_esser_iq8_parse_chunk((0, rows, self._missing_events))]

            cache = []
            for _, entries, messages in results:
                msg_by_row = dict(messages)
                for row_index, entry in entries:
                    msg = msg_by_row.get(row_index)
                    if msg:
                        self.post_app_msg(msg, reset_parser=False)
                    cache.append(entry)
            if cache:
                self.post_new_entry(cache)
        finally:
            if self.cmd_pipe:
                self.cmd_pipe.send('stop_gauge')

    def check_and_notify_event(self, entry):
        msg = _esser_iq8_event_message(entry, self._missing_events)
        if msg:
            self.post_app_msg(msg, reset_parser=False)

    def parse_entry(self, entry: dict) -> dict:
        return _esser_iq8_parse_entry(entry)
