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

PARALLEL_PARSE_THRESHOLD = 50
PARALLEL_CHUNK_SIZE = 25
PARALLEL_MAX_WORKERS_CAP = 10

# Regex for serial output lines
# Example: 21.04.26 12:00:00 FEUER
RE_SERIAL_HEADER = re.compile(r'.*?(\d{2}\.\d{2}\.\d{2,4})\s+(\d{2}:\d{2}:\d{2})\s+(.*)$')
# Example:    G:   34  M:    4
RE_SERIAL_DETAILS = re.compile(r'.*?G:\s*(\d+)\s*M:\s*(\d+).*$')
# Example:    Z:    1
RE_SERIAL_ZENTRALE = re.compile(r'.*?Z:\s*(\d+).*$', re.IGNORECASE)

# Weitere serielle Formate
# Example: Melder: 10/1
RE_SERIAL_MELDER_ALT = re.compile(r'.*?Melder:\s*(\d+)/(\d+).*$', re.IGNORECASE)
# Beispiel (druckbreites IQ8-Format): EVENT  HH:MM:SS  DD.MM.
RE_SERIAL_HEADER_EVT_FIRST = re.compile(r'^\s*([A-ZÄÖÜẞ](?:\s+[A-ZÄÖÜẞ])+?)\s+(\d{2}:\d{2}:\d{2})\s+(\d{2}\.\d{2})\.?\s*$')
RE_SERIAL_GRUPPE = re.compile(r'.*?Gruppe\s*:\s*(\d+)\b', re.IGNORECASE)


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
    
    # MG-EM extrahieren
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
                    entry['parameter'] = 'Erdschluss'
                else:
                    entry[a.lower()] = a
            else:
                entry[a.lower()] = c
                if a.lower() == 'melder':
                    entry['event'] = c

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

    def parse_line(self, line: str):
        line = line.strip('\r\n')
        if not line.strip():
            return

        from ... import logger
        log = logger.get_logger()
        log.info(f"IQ8 Parser: parse_line({repr(line)})")

        # Variante 1: Klassisches Format (Datum zuerst)
        header_match = RE_SERIAL_HEADER.match(line)
        if header_match:
            log.info("IQ8 Parser: Header match (date-first)!")
            # New event starts, flush previous one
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
            log.info("IQ8 Parser: Header match (event-first)!")
            self.finalize_pending()
            ev_spaced, uhrzeit, ddmm = evt_first.groups()
            # Event-Text ohne Leerzeichen zwischen Großbuchstaben wiederherstellen
            ereignis_raw = ev_spaced.replace(' ', '')
            # Jahr ergänzen (zweistellig), z. B. 23.06 -> 23.06.26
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
                '_saw_gruppe': False,
            }
            return

        if self._current_event:
            self._current_event['_line_count'] += 1
            details_match = RE_SERIAL_DETAILS.match(line)
            if details_match:
                log.info("IQ8 Parser: Details match (G/M)!")
                self._current_event['gruppe'] = details_match.group(1)
                self._current_event['melder'] = details_match.group(2)
                self._current_event['event'] = details_match.group(2)
            else:
                # IQ8 druckbreites Format: "Gruppe : 0012"
                gruppe_alt = RE_SERIAL_GRUPPE.match(line)
                if gruppe_alt:
                    g = gruppe_alt.group(1).lstrip('0') or '0'
                    self._current_event['gruppe'] = g
                    self._current_event['_saw_gruppe'] = True
                    log.info(f"IQ8 Parser: Gruppe erkannt -> {g}")
                else:
                    zentrale_match = RE_SERIAL_ZENTRALE.match(line)
                    if zentrale_match:
                        log.info("IQ8 Parser: Zentrale match!")
                        self._current_event['zentrale'] = zentrale_match.group(1)
                    else:
                        melder_alt_match = RE_SERIAL_MELDER_ALT.match(line)
                        if melder_alt_match:
                            log.info("IQ8 Parser: Melder alt match!")
                            self._current_event['gruppe'] = melder_alt_match.group(1)
                            self._current_event['melder'] = melder_alt_match.group(2)
                            self._current_event['event'] = melder_alt_match.group(2)
                        elif line.strip():
                            log.info("IQ8 Parser: Zusatztext match!")
                            if 'parameter' in self._current_event:
                                self._current_event['parameter'] += " " + line.strip()
                            else:
                                self._current_event['parameter'] = line.strip()

            # Auto-flush logic
            ev_info = DEVICE_EVENTS.get(self._current_event['ereignis'])
            if ev_info:
                # False -> 2 lines, True -> 3 lines
                expected = 3 if ev_info[1] else 2
                if self._current_event['_line_count'] >= expected:
                    log.info(f"IQ8 Parser: Auto-flush (expected {expected} lines reached)")
                    self.finalize_pending()
            else:
                # Unbekannte/abweichende Formate
                if self._current_event.get('_evt_first'):
                    # Nach "Gruppe"-Zeile die nächste Textzeile als Parameter aufnehmen und dann flushen
                    if self._current_event.get('_saw_gruppe') and 'parameter' in self._current_event:
                        log.info("IQ8 Parser: Auto-flush (event-first with Gruppe + Text)")
                        self.finalize_pending()
                    elif self._current_event['_line_count'] >= 3 and self._current_event.get('_saw_gruppe'):
                        log.info("IQ8 Parser: Auto-flush (event-first, Gruppe erkannt, max 3 Zeilen)")
                        self.finalize_pending()
                    elif self._current_event['_line_count'] >= 2 and not self._current_event.get('_saw_gruppe'):
                        # Sicherheit: nach 2 Zeilen ohne Gruppe flushen
                        log.info("IQ8 Parser: Auto-flush (event-first, keine Gruppe, >=2 Zeilen)")
                        self.finalize_pending()
                elif self._current_event['_line_count'] >= 2:
                    if 'gruppe' in self._current_event or 'zentrale' in self._current_event:
                        log.info("IQ8 Parser: Auto-flush unknown event (G/M/Z found)")
                        self.finalize_pending()
                    elif self._current_event['_line_count'] >= 3:
                        log.info("IQ8 Parser: Auto-flush unknown event (max 3 lines reached)")
                        self.finalize_pending()
        else:
            log.info("IQ8 Parser: Line ignored (no current event and no header match)")

    def finalize_pending(self):
        if self._current_event:
            from ... import logger
            log = logger.get_logger()
            log.info(f"IQ8 Parser: finalize_pending() for event {repr(self._current_event.get('ereignis'))}")
            # Clean up internal helper fields before posting
            self._current_event.pop('_line_count', None)
            entry = self.parse_entry(self._current_event)
            self.check_and_notify_event(entry)
            self.post_new_entry(entry)
            self._current_event = None

    def parse_list(self, eventlist, total=None, start_index=0):
        if start_index == 0 or not self.fieldnames:
            eventlist[0] = self.remove_control_chars(eventlist[0])
            reader = csv.DictReader(eventlist, dialect='excel', delimiter=';', restval='')
            self.fieldnames = reader.fieldnames
            # Validierung: Prüfen ob wichtige Header vorhanden sind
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
