# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re
from datetime import date, datetime, time as dt_time

from . import pat_variante_1_zeile_1
from . import pat_variante_2_zeile_1
from . import pat_variante_3_zeile_1
from . import pat_variante_3_zeile_2
from . import pat_variante_4_zeile_1
from ..base import ParserBase
from ... import logger


class Parser(ParserBase):
    @logger.log_it
    def __init__(self, mcp_cmd_pipe, event_queue):
        super().__init__(mcp_cmd_pipe, event_queue)
        self.event_dict = dict()
        self.entries = list()
        self.evententry = dict()
        self.zeile1 = None
        self.zeile2 = None
        self.parse = self.parse_line1

    @logger.log_it
    def reset_parser(self, _=None):
        """
        Set some defaults for parsing.
        Needs to be called on start and when a new event begins
        """
        self.event_dict = dict()
        self.evententry = dict()
        self.zeile1 = None
        self.zeile2 = None
        self.parse = self.parse_line1

    def parse_line(self, eventstring):
        """ Parse a received line. """
        eventstring = self.remove_control_chars(eventstring).strip()
        if not eventstring:
            return
        # if self.parse == self.parse_line1:
        #     self.parse_line1(eventstring)
        # else:
        #     self.parse_line2(eventstring)
        self.parse(eventstring)

    @logger.log_it
    def parse_line1(self, inputstr):
        self.zeile1 = inputstr
        matcher = re.match(pat_variante_1_zeile_1, inputstr)
        if matcher:
            self.parse = self.reset_parser
            return

        matcher = re.match(pat_variante_2_zeile_1, inputstr)
        if not matcher:
            matcher = re.match(pat_variante_3_zeile_1, inputstr)
            if not matcher:
                matcher = re.match(pat_variante_4_zeile_1, inputstr)
                if not matcher:
                    self.post_app_msg(
                        f"Kein passendes Pattern vorhanden für:\n"
                        f"   '{inputstr}'\n"
                    )
                    self.reset_parser()
                    return

        self.event_dict = matcher.groupdict()
        self.parse = self.parse_line2

    # def skip_line2(self, _):
    #     self.reset_parser()
    #     return

    def parse_line2(self, inputstr: str):
        self.zeile2 = inputstr
        zeile_2a = inputstr[:20].strip()
        zeile_2b = inputstr[20:].strip()

        # if "Alle Elemente in den Spezifiationen" in inputstr:
        #     self.reset_parser()
        #     return

        if 'event' not in self.event_dict:
            self.post_app_msg(f"missing event: {self.event_dict}\n", False)
            self.post_app_msg("------------------------------------", False)
            self.post_app_msg(repr(self.event_dict.get('event', "key 'event' not in self.event_dict")), False)
            self.post_app_msg(f"{self.zeile1=}", False)
            self.post_app_msg(f"{self.zeile2=}", False)
            self.post_app_msg("------------------------------------", False)
            self.reset_parser()
            return

        try:
            evt_time = dt_time.fromisoformat(self.event_dict['evt_time'])
        except TypeError:
            logger.warning(f"TypeError Morley parse_line2 evt_time: {type(self.event_dict['evt_time'])}")
            evt_time = dt_time(23, 59, 59)
        except ValueError:
            logger.warning(f"ValueError Morley parse_line2 evt_time: {self.event_dict['evt_time']}")
            evt_time = dt_time(23, 59, 59)

        self.evententry.update({
            'evt_time': datetime.combine(date.today(), evt_time),
            'datum': date.today()
        })

        if not self.event_dict:
            self.post_app_msg(
                f"Zeile 2 ohne evententry:\n"
                f"   '{self.zeile1}'\n"
                f"   '{self.zeile2}'\n"
            )
            self.reset_parser()
            return

        match self.event_dict['event']:
            case 'STÖRUNG':
                match zeile_2a:
                    case 'KURZSCHLUSS RING' | 'UNTERBRECHUNG RING':
                        self.evententry.update({
                            'event': f"{self.event_dict['event']}: {zeile_2a}",
                            'loop': self.event_dict['loop'],
                        })
                    # case 'ELEMENT K. ANTWORT':
                    #     self.evententry.update({
                    #         'event': f"{self.event_dict['event']}: {zeile_2a}",
                    #         'mg': self.event_dict.get('mg', '0'),
                    #         'em': self.event_dict.get('em', '0'),
                    #         'em_text': zeile_2b,
                    #         'loop': self.event_dict.get('loop'),
                    #         'adr': self.event_dict.get('adr')
                    #     })
                    case _:
                        mtch2 = re.match(pat_variante_3_zeile_2, inputstr)
                        if mtch2:
                            self.evententry.update({
                                'event': f"{self.event_dict.get('event')}",
                                'mg': self.event_dict.get('mg'),
                                'mg_text': mtch2.groupdict().get('mg_text'),
                                'loop': mtch2.groupdict().get('loop'),
                                'adr': mtch2.groupdict().get('adr'),
                            })
                        else:
                            if 'em' in self.event_dict:
                                self.evententry.update({
                                    'event': f"{self.event_dict['event']}: {zeile_2a}",
                                    'em': self.event_dict['em'],
                                    'device_type': self.event_dict['device_type'],
                                    'em_text': zeile_2b
                                })
                                if 'mg' in self.event_dict:
                                    self.evententry.update({'mg': self.event_dict['mg']})
                                if 'loop' in self.evententry:
                                    self.evententry.update({'loop': self.event_dict['loop']})
                            else:
                                self.evententry.update({
                                    'event': f"{self.event_dict['event']}",
                                    'mg': self.event_dict['mg'],
                                    'mg_text': zeile_2a,
                                    'em_text': zeile_2b
                                })

            case 'ALARM':
                self.evententry.update({
                    'event': self.event_dict['event'],
                    'mg': self.event_dict['mg'],
                    'em': self.event_dict['em'],
                    'device_type': self.event_dict['device_type'],
                    'mg_text': zeile_2a,
                    'em_text': zeile_2b
                })
            case 'GRUPPENTEST':
                match zeile_2a:
                    case 'TEST FEUERALARM':
                        self.evententry.update({
                            'event': 'TEST FEUERALARM',
                            'mg': self.event_dict['mg'],
                            'em': self.event_dict['em'],
                            'device_type': self.event_dict['device_type'],
                            'em_text': zeile_2b
                        })
                    case 'START GRUPPENTEST':
                        self.evententry.update({
                            'event': 'START GRUPPENTEST',
                            'mg': f"{self.event_dict['mg']} - {self.event_dict['mg2']}",
                        })
                    case _:
                        self.post_app_msg(
                            f"Unbekanntes Gruppentest-Event: {zeile_2a}\n"
                            f"   '{self.zeile1}'\n"
                            f"   '{self.zeile2}'\n"
                        )
                        self.reset_parser()
                        return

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
                            'mg': self.event_dict['mg'],
                        })
                    case _:
                        self.evententry.update({
                            'event': "Element abgeschaltet",
                            'mg': self.event_dict.get('mg'),
                            'em': self.event_dict.get('em'),
                            'device_type': self.event_dict.get('device_type'),
                            'mg_text': zeile_2a,
                            'em_text': zeile_2b
                        })
            case "BEDIENUNG":
                self.evententry.update({
                    'event': self.event_dict.get('event'),
                })
            case "FAULT":
                mtch2 = re.match(pat_variante_3_zeile_2, inputstr)
                self.evententry.update({
                    'event': f"{self.event_dict.get('event')}: {zeile_2a}" if zeile_2a else self.event_dict.get('event'),
                    'mg': self.event_dict.get('mg'),
                })
                if mtch2:
                    self.evententry.update({
                        'mg_text': mtch2.groupdict().get('mg_text'),
                        'loop': mtch2.groupdict().get('loop'),
                        'adr': mtch2.groupdict().get('adr'),
                    })
            case _:
                self.post_app_msg(
                    f"Unbekanntes event: {self.event_dict.get('event', "key 'event' not in self.event_dict")}\n",
                    False
                )
                self.post_app_msg(f"{self.zeile1=}", False)
                self.post_app_msg(f"{self.zeile2=}", False)
                self.post_app_msg(f"{zeile_2a=}", False)
                self.post_app_msg(f"{zeile_2b=}", False)
                self.post_app_msg("------------------------------------", False)
                self.reset_parser()
                return

        logger.debug(f'Morley_IAS: evententry: {self.evententry!r}')
        self.post_event()

    @logger.log_it
    def post_event(self):
        self.prepare_evententry()
        if self.evententry not in self.entries:
            self.entries.append(self.evententry)
            self.post_new_entry(self.evententry)
        self.reset_parser()

    def clear_log(self):
        before = len(self.entries)
        self.entries = list()
        logger.debug(f'Morley_IAS: clear_log: before={before}, after={len(self.entries)}')

    @logger.log_it
    def prepare_evententry(self):
        try:
            self.evententry['mg'] = self.evententry.get('mg').lstrip('0')
        except AttributeError:
            try:
                self.evententry['mg'] = ''
            except TypeError:
                pass

        for k, v in self.evententry.items():
            if v is None:
                self.evententry[k] = ''
