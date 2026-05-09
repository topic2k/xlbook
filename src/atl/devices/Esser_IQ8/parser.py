# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import csv
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor

from . import DEVICE_EVENTS
from ..base import ParserBase


PARALLEL_PARSE_THRESHOLD = 2000
PARALLEL_CHUNK_SIZE = 250
PARALLEL_MAX_WORKERS_CAP = 16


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
        entry['ereignis'] = DEVICE_EVENTS[entry['ereignis']][0]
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
                    if len(cache) >= 500:
                        self.event_queue.put(cache)
                        cache = []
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
