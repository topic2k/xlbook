# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import csv
import os

from . import DEVICE_EVENTS
from ..base import ParserBase


class Parser(ParserBase):
    _missing_events = None

    @staticmethod
    def _normalize(s):
        if not s:
            return ''
        s = s.replace('Ö', 'O').replace('Ü', 'U').replace('Ä', 'A').replace('ö', 'o').replace('ü', 'u').replace('ä', 'a').replace('ß', 'ss').replace('ẞ', 'SS')
        s = "".join(c for c in s if c.isalnum())
        return s.upper()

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

        def callback(item):
            entry = {k.lower(): v for k, v in item.items()}
            self.check_and_notify_event(entry)
            entry = self.parse_entry(entry)
            self.post_new_entry(entry)

        if total is None:
            total = len(eventlist) - (1 if start_index == 0 else 0)

        self.process_iterable(reader, callback, total=total, start_index=start_index)

    def check_and_notify_event(self, entry):
        event_name = entry.get('ereignis', '')
        if not event_name:
            return

        is_unknown = event_name not in DEVICE_EVENTS
        is_missing = False
        if not is_unknown:
            norm_key = self._normalize(event_name)
            is_missing = norm_key in self._missing_events

        if is_unknown or is_missing:
            status = "Unbekanntes" if is_unknown else "Ungetestetes"
            columns = ['nr.', 'datum', 'uhrzeit', 'ereignis', 'objekt 1', 'objekt 2', 'parameter']
            present_cols = [c for c in columns if c in entry]
            realdaten = ";".join([str(entry.get(c, '')) for c in present_cols])

            msg = (
                f"HINWEIS: {status} Ereignis '{event_name}' aufgetreten.\n"
                f"Bitte senden Sie folgende Daten an den Entwickler (Hilfe-Menu -> Support-Email):\n"
                f"Ereignis-Bezeichnung: {event_name}\n"
                f"Realdaten:\n{realdaten}\n"
            )
            self.post_app_msg(msg, reset_parser=False)

    def parse_entry(self, entry: dict) -> dict:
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
