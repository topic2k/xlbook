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
        eventlist[0] = self.remove_control_chars(eventlist[0])
        reader = csv.DictReader(eventlist, dialect='excel', delimiter=';')
        events = []
        for item in reader:
            entry = dict(item)
            if entry['Ereignis'] not in DEVICE_EVENTS:
                if entry.get('Ereignis', ''):
                    print(f"Unbekanntes Ereignis: {entry['Ereignis']}")
                    continue
            else:
                entry = self.parse_entry(entry)
            events.append(entry)
        self.post_new_entry(events)

    @staticmethod
    def parse_entry(entry: dict) -> dict:
        # MG-EM extrahieren
        a, b, c = entry['Objekt 1'].partition(': ')
        if a:
            entry[a] = c
            if a == 'Gruppe':
                entry['event'] = c

        a, b, c = entry['Objekt 2'].partition(': ')
        if a:
            # Sonderfälle
            if not c:
                if a == 'Erdschluss':
                    entry['Parameter'] = 'Erdschluss'
                else:
                    entry[a] = a
            else:
                entry[a] = c
                if a == 'Melder':
                    entry['event'] = c

        try:
            entry['Ereignis'] = DEVICE_EVENTS[entry['Ereignis']][0]
        except KeyError:
            # Ist Event nicht in der Liste der bekannten, dann mitteilen
            print(f"Unbekanntes Ereignis: {entry['Ereignis']}")

        # Bei MG von Kopplern gibt es keine EM, deshalb
        # Automatisch auf '1' setzen (für Wartungstabelle ausfüllen).
        # TODO: Automatisch '1' per Voreinstellung de-/aktivieren
        if entry.get('event', False) and not entry.get('event', ''):
            entry['event'] = '1'

        return entry
