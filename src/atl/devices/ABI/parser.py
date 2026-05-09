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
from ... import logger


PARALLEL_PARSE_THRESHOLD = 2000
PARALLEL_CHUNK_SIZE = 1000
PARALLEL_MAX_WORKERS_CAP = 16


def _get_parallel_worker_count(chunk_count=None):
    cpu_count = os.process_cpu_count() or os.cpu_count() or 1
    if cpu_count <= 2:
        return 1

    worker_count = min(cpu_count - 1, PARALLEL_MAX_WORKERS_CAP)
    if chunk_count is not None:
        worker_count = min(worker_count, chunk_count)
    return max(1, worker_count)


def _parse_abi_row(item):
    entry = {k.lower(): v for k, v in item.items()}
    warning = None
    if (
            entry.get("ereignis", "").strip() == "Kein Ereignis"
            or entry.get("meldungskennung", "").strip() == "Kein Ereignis"
    ) and not entry.get("meldungsart", "").strip():
        return None, None
    if entry.get("meldungsart") not in DEVICE_EVENTS:
        meldungsart = entry.get("meldungsart", "")
        if meldungsart and meldungsart[0:3] == "IMT":
            evnt, imt_nr, imt_name = meldungsart.split(' ', 2)
            entry.update({
                'meldungsart': 'IMT',
                'imt-nr': imt_nr,
                'besitzer': imt_name
            })
        else:
            if meldungsart.strip():
                warning = f'ABI: Unbekanntes Ereignis: {meldungsart!r}'
    return entry, warning


def _parse_abi_chunk(args):
    chunk_index, rows = args
    entries = []
    warnings = []
    for row_index, item in rows:
        entry, warning = _parse_abi_row(item)
        if warning:
            warnings.append((row_index, warning))
        if entry is not None:
            entries.append((row_index, entry))
    return chunk_index, entries, warnings


class Parser(ParserBase):
    def __init__(self, mcp_cmd_pipe, event_queue):
        super().__init__(mcp_cmd_pipe, event_queue)
        self.fieldnames = None

    def parse_list(self, eventlist, total=None, start_index=0):
        if start_index == 0 or not self.fieldnames:
            reader = csv.DictReader(eventlist, dialect='excel', delimiter=';', restval='')
            self.fieldnames = reader.fieldnames
        else:
            reader = csv.DictReader(eventlist, fieldnames=self.fieldnames, dialect='excel', delimiter=';', restval='')
        
        if total is None:
            total = len(eventlist) - (1 if start_index == 0 else 0)

        if self._can_parse_parallel(total):
            self._parse_reader_parallel(reader, start_index=start_index)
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
            entry, warning = _parse_abi_row(item)
            if warning:
                logger.warning(warning)
            if entry is not None:
                self.post_new_entry(entry)

        self.process_iterable(reader, callback, total=total, start_index=start_index)

    def _parse_reader_parallel(self, reader, start_index):
        if self.cmd_pipe:
            self.cmd_pipe.send('start_gauge')

        try:
            rows = list(enumerate(reader, start=start_index))
            chunks = [
                (chunk_index, rows[pos:pos + PARALLEL_CHUNK_SIZE])
                for chunk_index, pos in enumerate(range(0, len(rows), PARALLEL_CHUNK_SIZE))
            ]
            try:
                with ProcessPoolExecutor(max_workers=_get_parallel_worker_count(len(chunks))) as executor:
                    results = sorted(executor.map(_parse_abi_chunk, chunks), key=lambda item: item[0])
            except Exception:
                results = [_parse_abi_chunk((0, rows))]

            cache = []
            for _, entries, warnings in results:
                warning_by_row = dict(warnings)
                for row_index, entry in entries:
                    warning = warning_by_row.get(row_index)
                    if warning:
                        logger.warning(warning)
                    cache.append(entry)
                    if len(cache) >= 500:
                        self.event_queue.put(cache)
                        cache = []
            if cache:
                self.post_new_entry(cache)
        finally:
            if self.cmd_pipe:
                self.cmd_pipe.send('stop_gauge')
