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

from . import DEVICE_EVENTS, PATTERN
from ..base import ParserBase
from ... import logger


HWTyp = {
    None: u'',
    'S': u'Sensor',
    'M': u'Modul'
}

PARALLEL_PARSE_THRESHOLD = 500
PARALLEL_CHUNK_SIZE = 100
PARALLEL_MAX_WORKERS_CAP = 16


def _get_parallel_worker_count(chunk_count=None):
    cpu_count = os.process_cpu_count() or os.cpu_count() or 1
    if cpu_count <= 2:
        return 1

    worker_count = min(cpu_count - 1, PARALLEL_MAX_WORKERS_CAP)
    if chunk_count is not None:
        worker_count = min(worker_count, chunk_count)
    return max(1, worker_count)


def _finalize_nf30_entry(entry: dict) -> dict:
    # MG ohne führende Nullen
    try:
        entry['mg'] = entry.get('mg', '').lstrip('0')
    except AttributeError:
        entry['mg'] = ''

    # NF 30 hat keine Einzelmeldernummer,
    # deshalb EM auf Element-Adresse setzen
    if 'adr' in entry:
        if entry['adr']:
            em = str(int(entry['adr']))
            entry.update({
                'em': em,
                'adr': em
            })

    if 'hwtyp' in entry:
        entry['hwtyp'] = HWTyp.get(entry['hwtyp'], entry['hwtyp'])

    return entry


def _parse_nf30_csv_row(item, fieldnames):
    evnt = item[fieldnames[5]]
    if evnt not in DEVICE_EVENTS:
        if item.get(fieldnames[5], ''):
            return None, f"Unbekanntes Ereignis: {evnt} ({item})"
        return None, None
    entry = {
        'event': DEVICE_EVENTS[item[fieldnames[5]]][0],
        'mgtext': item[fieldnames[3]],
        'emtext': item[fieldnames[4]],
        'wochentag': item[fieldnames[1]].split()[0],
        'datum': item[fieldnames[1]].split()[1],
        'uhrzeit': item[fieldnames[1]].split()[2]
    }
    mtch = PATTERN[3].match(item[fieldnames[2]])
    if mtch:
        entry.update(mtch.groupdict())

    return _finalize_nf30_entry(entry), None


def _parse_nf30_csv_chunk(args):
    chunk_index, rows, fieldnames = args
    entries = []
    warnings = []
    for row_index, item in rows:
        entry, warning = _parse_nf30_csv_row(item, fieldnames)
        if warning:
            warnings.append((row_index, warning))
        if entry is not None:
            entries.append((row_index, entry))
    return chunk_index, entries, warnings

'''
csv head
    Variante 1:
        Index,Date/Time,Identity,Zone Text,Device Text,Event Description
     
    Variante 2
        Index, Datum/Uhrzeit, Typ, Gruppentext,Elementtext, Beschreibung
'''


class Parser(ParserBase):
    @logger.log_it
    def __init__(self, mcp_cmd_pipe, event_queue):
        super().__init__(mcp_cmd_pipe, event_queue)
        self.evententry = None
        self.reset_parser()
        self.do_eval = self.line1
        self.fieldnames = None

    @logger.log_it
    def reset_parser(self, dummy=None):
        """
        Set some defaults for parsing.
        Needs to be called on start and when a new event begins
        """
        self.evententry = dict()
        self.do_eval = self.line1

    def parse_list(self, eventlist: list, total=None, start_index=0):
        if start_index == 0 or not self.fieldnames:
            eventlist[0] = self.remove_control_chars(eventlist[0]).strip()
            reader = csv.DictReader(eventlist, dialect='excel', restval='')
            self.fieldnames = reader.fieldnames
        else:
            reader = csv.DictReader(eventlist, fieldnames=self.fieldnames, dialect='excel', restval='')

        if self.fieldnames and len(self.fieldnames) == 6 and 'Index' in self.fieldnames:
            if total is None:
                total = len(eventlist) - (1 if start_index == 0 else 0)

            if self._can_parse_parallel(total):
                self._parse_csv_reader_parallel(reader, start_index=start_index)
            else:
                self._parse_csv_reader_serial(reader, total=total, start_index=start_index)
        else:
            # probably not a .csv file. Try parsing is as direct input
            self.fieldnames = None
            super().parse_list(eventlist, total=total, start_index=start_index)

    def _can_parse_parallel(self, total):
        if total < PARALLEL_PARSE_THRESHOLD:
            return False
        if multiprocessing.current_process().daemon:
            return False
        return _get_parallel_worker_count() > 1

    def _parse_csv_reader_serial(self, reader, total, start_index):
        def callback(item):
            entry, warning = _parse_nf30_csv_row(item, self.fieldnames)
            if warning:
                print(warning)
                return
            if entry is not None:
                self.post_new_entry(entry)

        self.process_iterable(reader, callback, total=total, start_index=start_index)

    def _parse_csv_reader_parallel(self, reader, start_index):
        if self.cmd_pipe:
            self.cmd_pipe.send('start_gauge')

        try:
            rows = list(enumerate(reader, start=start_index))
            chunks = [
                (chunk_index, rows[pos:pos + PARALLEL_CHUNK_SIZE], self.fieldnames)
                for chunk_index, pos in enumerate(range(0, len(rows), PARALLEL_CHUNK_SIZE))
            ]
            try:
                with ProcessPoolExecutor(max_workers=_get_parallel_worker_count(len(chunks))) as executor:
                    results = sorted(executor.map(_parse_nf30_csv_chunk, chunks), key=lambda item: item[0])
            except Exception:
                results = [_parse_nf30_csv_chunk((0, rows, self.fieldnames))]

            cache = []
            for _, entries, warnings in results:
                for _, warning in warnings:
                    print(warning)
                for _, entry in entries:
                    cache.append(entry)
                    if len(cache) >= 500:
                        self.event_queue.put(cache)
                        cache = []
            if cache:
                self.post_new_entry(cache)
        finally:
            if self.cmd_pipe:
                self.cmd_pipe.send('stop_gauge')

    def parse_line(self, eventstring):
        """ Parse a received line. """
        eventstring = self.remove_control_chars(eventstring).strip()
        eventstring = eventstring.strip()
        if not eventstring:
            return
        self.do_eval(eventstring)

    def line1(self, eventstring):
        mtch = PATTERN[1].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
            self.do_eval = self.line2

    def line2(self, eventstring):
        # if eventstring match("01/01/2000 -> 31/12/2063") : Ausdruck-Ereignis
        # else:
        try:
            self.evententry['event'] = DEVICE_EVENTS[eventstring][0]
        except KeyError:
            print(f'line2 >>> unknown event: > {eventstring}')
            self.evententry['event'] = eventstring
            self.do_eval = self.line1
        else:
            if DEVICE_EVENTS[eventstring][1]:
                self.do_eval = self.line3
            else:
                self.post_event()

    def line3(self, eventstring):
        mtch = PATTERN[0].match(eventstring)
        if mtch:
            data = {k: v.strip() for k, v in mtch.groupdict().items()}
            self.evententry.update(data)
        self.post_event()

    @logger.log_it
    def post_event(self):
        self.post_new_entry(
            self.finalize_entry(self.evententry)
        )
        self.reset_parser()

    @staticmethod
    def finalize_entry(entry: dict) -> dict:
        return _finalize_nf30_entry(entry)
