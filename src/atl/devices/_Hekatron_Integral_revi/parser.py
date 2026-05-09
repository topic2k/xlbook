# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import multiprocessing
import os
import xml.etree.ElementTree as ElementTree
from concurrent.futures import ProcessPoolExecutor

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


def _parse_revi_item(item):
    entry = dict()
    warning = None
    if item.tag in ['Revision', 'ArrRevisionEntry']:
        return None, warning
    if item.tag == 'RevisionEntry':
        if item.attrib['Typ'] not in ['Meldergruppe', 'Eingang']:
            warning = f'Hekatron revi: Unbekannte Art: {item!r}'
            return None, warning
        entry.update(
            {
                'topadresse': item.attrib['TopAdresse'],
                'mg': item.attrib['ElementNumber'],
                'em': item.attrib['IndicatorNumber'],
                'typ': item.attrib['Slave'],
                'event': item.attrib['State'],
            }
        )
        if item.attrib['State'].endswith('Geprüft'):
            entry.update(
                {
                    'datum': item.attrib['Start'],
                    'uhrzeit': item.attrib['Start'],
                }
            )
        else:
            entry.update(
                {
                    'datum': '01.01.1900 00:00:00',
                    'uhrzeit': '01.01.1900 00:00:00',
                }
            )
    else:
        warning = f'Hekatron revi: Unbekannte Art: {item!r}'
        return None, warning

    return entry, warning


def _parse_revi_chunk(args):
    chunk_index, items = args
    entries = []
    warnings = []
    for row_index, item in items:
        entry, warning = _parse_revi_item(item)
        if warning:
            warnings.append((row_index, warning))
        if entry:
            entries.append((row_index, entry))
    return chunk_index, entries, warnings


class Parser(ParserBase):
    def parse_list(self, eventlist, total=None, start_index=0):
        tree = ElementTree.fromstringlist(eventlist)

        items = list(tree.iter())
        
        if total is None:
            total = len(items)

        if self._can_parse_parallel(total):
            self._parse_items_parallel(items, start_index=start_index)
        else:
            self._parse_items_serial(items, total=total, start_index=start_index)

    def _can_parse_parallel(self, total):
        if total < PARALLEL_PARSE_THRESHOLD:
            return False
        if multiprocessing.current_process().daemon:
            return False
        return _get_parallel_worker_count() > 1

    def _parse_items_serial(self, items, total, start_index):
        def callback(item):
            entry, warning = _parse_revi_item(item)
            if warning:
                logger.warning(warning)
            if entry:
                self.post_new_entry(entry)

        self.process_iterable(items, callback, total=total, start_index=start_index)

    def _parse_items_parallel(self, items, start_index):
        if self.cmd_pipe:
            self.cmd_pipe.send('start_gauge')

        try:
            rows = list(enumerate(items, start=start_index))
            chunks = [
                (chunk_index, rows[pos:pos + PARALLEL_CHUNK_SIZE])
                for chunk_index, pos in enumerate(range(0, len(rows), PARALLEL_CHUNK_SIZE))
            ]
            try:
                with ProcessPoolExecutor(max_workers=_get_parallel_worker_count(len(chunks))) as executor:
                    results = sorted(executor.map(_parse_revi_chunk, chunks), key=lambda item: item[0])
            except Exception:
                results = [_parse_revi_chunk((0, rows))]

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
