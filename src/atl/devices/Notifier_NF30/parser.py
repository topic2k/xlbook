# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import csv

from . import DEVICE_EVENTS, PATTERN
from ..base import ParserBase
from ... import logger


HWTyp = {
    None: u'',
    'S': u'Sensor',
    'M': u'Modul'
}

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

            def callback(item):
                evnt = item[self.fieldnames[5]]
                if evnt not in DEVICE_EVENTS:
                    if item.get(self.fieldnames[5], ''):
                        print(f"Unbekanntes Ereignis: {evnt} ({item})")
                        return
                entry = {
                    'event': DEVICE_EVENTS[item[self.fieldnames[5]]][0],
                    'MGText': item[self.fieldnames[3]],
                    'EMText': item[self.fieldnames[4]],
                    'Wochentag': item[self.fieldnames[1]].split()[0],
                    'datum': item[self.fieldnames[1]].split()[1],
                    'uhrzeit': item[self.fieldnames[1]].split()[2]
                }
                mtch = PATTERN[3].match(item[self.fieldnames[2]])
                if mtch:
                    entry.update(mtch.groupdict())

                entry = self.finalize_entry(entry)
                self.post_new_entry(entry)

            self.process_iterable(reader, callback, total=total, start_index=start_index)
        else:
            # probably not a .csv file. Try parsing is as direct input
            self.fieldnames = None
            super().parse_list(eventlist, total=total, start_index=start_index)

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
        # Datum Feld korrigieren (aus Regex 'Datum' wird 'datum')
        if 'Datum' in entry:
            entry['datum'] = entry.pop('Datum')

        # MG ohne führende Nullen
        try:
            entry['MG'] = entry.get('MG', '').lstrip('0')
        except AttributeError:
            entry['MG'] = ''

        # NF 30 hat keine Einzelmeldernummer,
        # deshalb EM auf Element-Adresse setzen
        if 'Adr' in entry:
            if entry['Adr']:
                em = str(int(entry['Adr']))
                entry.update({
                    'EM': em,
                    'Adr': em
                })

        if 'HWTyp' in entry:
            entry['HWTyp'] = HWTyp.get(entry['HWTyp'], entry['HWTyp'])

        return entry
