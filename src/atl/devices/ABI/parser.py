# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import csv

from . import DEVICE_EVENTS
from ..base import ParserBase


class Parser(ParserBase):
    def parse_list(self, eventlist):
        reader = csv.DictReader(eventlist, dialect='excel', delimiter=';')
        events = []
        for item in reader:
            entry = dict(item)
            if entry["Meldungsart"] not in DEVICE_EVENTS:
                if entry["Meldungsart"][0:3] == "IMT":
                    evnt, imt_nr, imt_name = entry["Meldungsart"].split(' ', 2)
                    entry.update({
                        'Meldungsart': 'IMT',
                        'IMT-Nr': imt_nr,
                        'Besitzer': imt_name
                    })
                else:
                    if entry['Meldungsart'].strip():
                        print(f"Unbekanntes Ereignis: {entry['Meldungsart']}")
            events.append(entry)
        self.post_new_entry(events)
