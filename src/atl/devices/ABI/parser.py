# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import csv

from . import DEVICE_EVENTS
from ..base import ParserBase
from ... import logger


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
        
        def callback(item):
            entry = {k.lower(): v for k, v in item.items()}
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
                        logger.warning(f'ABI: Unbekanntes Ereignis: {meldungsart!r}')
            self.post_new_entry(entry)

        if total is None:
            total = len(eventlist) - (1 if start_index == 0 else 0)

        self.process_iterable(reader, callback, total=total, start_index=start_index)
