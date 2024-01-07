# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

from dateutil.parser import parse as dtparser

from . import DEVICE_EVENTS, pat_zeile_1_variante_1, pat_zeile_1_variante_2, pat_zeile_1_variante_3, \
    pat_zeile_1_variante_4, pat_zeile_2_variante_3
from ..base import ParserBase
from ... import logger


class Parser(ParserBase):
    @logger.log_it
    def __init__(self, mcp_cmd_pipe, event_queue):
        super().__init__(mcp_cmd_pipe, event_queue)
        self.evententry = None
        self.zeile1 = None
        self.zeile2 = None
        self.parse = self.parse_line1

    @logger.log_it
    def reset_parser(self, dummy=None):
        """
        Set some defaults for parsing.
        Needs to be called on start and when a new event begins
        """
        self.evententry = None
        self.zeile1 = None
        self.zeile2 = None
        self.parse = self.parse_line1

    def parse_line(self, eventstring):
        """ Parse a received line. """
        eventstring = self.remove_control_chars(eventstring).strip()
        if not eventstring:
            return
        self.parse(eventstring)

    @logger.log_it
    def parse_line1(self, inputstr):
        self.zeile1 = inputstr
        matcher = re.match(pat_zeile_1_variante_1, inputstr)
        if not matcher:
            matcher = re.match(pat_zeile_1_variante_2, inputstr)
            if not matcher:
                matcher = re.match(pat_zeile_1_variante_3, inputstr)
                if not matcher:
                    matcher = re.match(pat_zeile_1_variante_4, inputstr)
                    # if matcher:
                    #     print("Variante 4")
                    #     dt = dtparser(matcher['evt_time'], fuzzy=True)
                    #     print(f"{matcher['event']} ({zeile_2.strip()}) um {dt}")
                # else:
                #     print("Variante 3")
                #     dt = dtparser(matcher['evt_time'], fuzzy=True)
                #     print(f"{matcher['event']} um {dt}")
            # else:
            #     print("Variante 2")
        else:
            # systemzeit = dtparser(matcher['system_time'], fuzzy=True)
            # print(f"Uhrzeit von der BMZ: {systemzeit}")
            matcher = None

        if not matcher:
            if "Alle Elemente in den Spezifiationen" not in inputstr:
                print(f"Kein passendes Pattern vorhanden für: {repr(inputstr)}")
        else:
            self.evententry = matcher.groupdict()
            self.parse = self.parse_line2

    def parse_line2(self, inputstr: str):
        self.zeile2 = inputstr
        zeile_2a = inputstr[:20].strip()
        zeile_2b = inputstr[20:].strip()
        event = {}
        if not self.evententry:
            print(f"Zeile 2 ohne evententry: Zeile 1={repr(self.zeile1)}, Zeile 2={repr(self.zeile2)}")

        match self.evententry['event']:
            case 'STÖRUNG':
                match zeile_2a:
                    case 'KURZSCHLUSS RING' | 'UNTERBRECHUNG RING':
                        self.evententry.update({
                            'event': f"{self.evententry['event']}: {zeile_2a}",
                            'loop': self.evententry['loop'],
                        })
                    case 'ELEMENT K. ANTWORT':
                        self.evententry.update({
                            'event': f"{self.evententry['event']}: {zeile_2a}",
                            'mg': self.evententry['mg'],
                            'em': self.evententry['em'],
                            'em_text': zeile_2b,
                        })
                    case _:
                        mtch2 = re.match(pat_zeile_2_variante_3, inputstr)
                        if mtch2:
                            self.evententry.update({
                                'event': f"{self.evententry['event']}",
                                'mg': self.evententry['mg'],
                                'mg_text': mtch2['mg_text'],
                                'loop': mtch2['loop'],
                                'adr': mtch2['adr'],
                            })
                        else:
                            if 'em' in self.evententry.keys():
                                self.evententry.update({
                                    'event': f"{self.evententry['event']}: {zeile_2a}",
                                    'em': self.evententry['em'],
                                    'device_type': self.evententry['device_type'],
                                    'evt_time': dtparser(self.evententry['evt_time'], fuzzy=True),
                                    'em_text': zeile_2b
                                })
                                if 'mg' in self.evententry.keys():
                                    self.evententry.update({'mg': self.evententry['mg']})
                                if 'loop' in self.evententry.keys():
                                    self.evententry.update({'loop': self.evententry['loop']})
                            else:
                                self.evententry.update({
                                    'event': f"{self.evententry['event']}: {zeile_2a}",
                                    'mg': self.evententry['mg'],
                                    'evt_time': dtparser(self.evententry['evt_time'], fuzzy=True),
                                    'em_text': zeile_2b
                                })

            case 'ALARM':
                self.evententry.update({
                    'event': self.evententry['event'],
                    'mg': self.evententry['mg'],
                    'em': self.evententry['em'],
                    'device_type': self.evententry['device_type'],
                    'evt_time': dtparser(self.evententry['evt_time'], fuzzy=True),
                    'mg_text': zeile_2a,
                    'em_text': zeile_2b
                })
            case 'GRUPPENTEST':
                match zeile_2a:
                    case 'TEST FEUERALARM':
                        self.evententry.update({
                            'event': 'ALARM in Test',
                            'mg': self.evententry['mg'],
                            'em': self.evententry['em'],
                            'device_type': self.evententry['device_type'],
                            'evt_time': dtparser(self.evententry['evt_time'], fuzzy=True),
                            'mg_text': zeile_2a,
                            'em_text': zeile_2b
                        })
                    case _:
                        print("unbekannter Gruppentest")
            case 'ABGESCHALTET':
                match zeile_2a:
                    case 'AKUSTIK ABSCHALTEN':
                        self.evententry.update({
                            'event': "Akustik abgeschaltet",
                        })
                    case 'ABSCH. STÖR RELAIS':
                        self.evententry.update({
                            'event': "Störungsrelais abgeschaltet",
                        })
                    case 'STRG. ABSCHALTEN':
                        self.evententry.update({
                            'event': "Steuerungen abgeschaltet",
                        })
                    case 'ABSCH. LOKALE EING.':
                        self.evententry.update({
                            'event': "Lokale Eingänge abgeschaltet",
                        })
                    case 'GRUPPE ABSCHALTEN':
                        self.evententry.update({
                            'event': "Gruppe abgeschaltet",
                            'mg': self.evententry['mg'],
                        })
                    case _:
                        self.evententry.update({
                            'event': "Element abgeschaltet",
                            'mg': self.evententry['mg'],
                            'em': self.evententry['em'],
                            'device_type': self.evententry['device_type'],
                            'evt_time': dtparser(self.evententry['evt_time'], fuzzy=True),
                            'mg_text': zeile_2a,
                            'em_text': zeile_2b
                        })
            case _:
                print("unbekanntes event")

        print("Event:", self.evententry)
        self.post_event()

    @logger.log_it
    def post_event(self):
        self.prepare_evententry()
        self.post_new_entry(self.evententry)
        self.reset_parser()

    @logger.log_it
    def prepare_evententry(self):
        try:
            self.evententry['MG'] = self.evententry.get('MG').lstrip('0')
        except AttributeError:
            self.evententry['MG'] = ''

        for k, v in self.evententry.items():
            if v is None:
                self.evententry[k] = ''
