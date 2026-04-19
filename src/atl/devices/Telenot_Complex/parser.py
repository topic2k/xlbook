# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from . import DEVICE_EVENTS, PATTERN
from ..base import ParserBase
from ... import logger


class Parser(ParserBase):
    @logger.log_it
    def __init__(self, mcp_cmd_pipe, event_queue):
        super().__init__(mcp_cmd_pipe, event_queue)
        self.buffer = ''
        self.event = ''
        self.evententry = dict()
        self.more = False
        self.printout_items = []
        self.parse = self.parse_line
        self.printout_mw = None
        self.special = False
        self.specialend = False
        self.reset_parser()
        self.next_stage = (
            self.parse_line,
            self.parsing_1,
            self.parsing_2,
            self.parsing_4,
            self.parsing_7,
        )

    def reset_parser(self, dummy=None):
        """
        Set some defaults for parsing.
        Needs to be called on start and when a new event begins
        """
        self.event = ''
        self.evententry = dict()
        self.more = False
        self.parse = self.parse_line

    def parse_line(self, eventstring):
        """
        Parse a received line. Depending of the stage of parsing,
        the corresponding method will be called (stored in self.parse)
        """
        eventstring = self.remove_control_chars(eventstring).strip()
        if not eventstring:
            return
        if eventstring and not self.more:
            logger.debug('parse_line: try pattern[0] ...')
            mtch = PATTERN[0].match(eventstring)  # Erste Zeile eines Ereignisses?
            if mtch:
                # self.evententry = {}
                self.evententry.update(mtch.groupdict())
                self.evententry['uhrzeit'] = self.evententry['uhrzeit']
                self.event = mtch.group('event').strip()
                try:
                    self.evententry['event'] = DEVICE_EVENTS[self.event][0]
                    self.parse = self.next_stage[DEVICE_EVENTS[self.event][1]]
                    self.parse(eventstring)
                except KeyError:
                    # TODO: try Event + Nr
                    if self.event and 'LogNr' in self.evententry:
                        logger.debug('parse_line: try pattern[6] ...')
                        mtch2 = PATTERN[6].match(eventstring)
                        if mtch2:
                            self.evententry.update(mtch2.groupdict())
                            self.evententry['uhrzeit'] = self.evententry['uhrzeit']
                            self.event = mtch2.group('event').strip()
                            try:
                                self.evententry['event'] = DEVICE_EVENTS[self.event][0]
                                self.parse = self.next_stage[DEVICE_EVENTS[self.event][1]]
                                self.parse(eventstring)
                            except KeyError:
                                self.parse = self.parsing_7
                                self.parse(eventstring)
                        else:
                            self.post_app_msg(f'Unbekannte Meldung (2) >>> {self.event} <<< {eventstring}')
                            self.parse = self.parsing_7
                            self.parse(eventstring)
                    else:
                        self.post_app_msg(f'Unbekannte Meldung (3) >>> {self.event} <<< {eventstring}')
                        self.more = True
            else:
                self.post_app_msg(f'Zeile 1: Pattern passt nicht >>>{eventstring}<<<')
        elif eventstring and self.more:
            # print "woider gehts:",eventstring
            # wenn weitere Zeilen folgen, diese auswerten und
            # gegebenenfalls self.more wieder auf True setzen bzw. lassen
            self.parse(eventstring)

    def parsing_1(self, eventstring):
        self.post_event()

    def parsing_2(self, eventstring):
        self.more = True
        self.parse = self.parsing_3

    def parsing_3(self, eventstring):
        mtch = PATTERN[4].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
        else:
            self.post_app_msg(f'parsing_3 >>> {eventstring}')
        self.post_event()

    def parsing_4(self, eventstring):
        self.parse = self.parsing_5
        self.more = True

    def parsing_5(self, eventstring):
        mtch = PATTERN[4].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
        else:
            self.post_app_msg(f'parsing_5 >>> {eventstring}')
        self.parse = self.parsing_6

    def parsing_6(self, eventstring):
        try:
            t = self.evententry['Bereich']
        except KeyError:
            t = None
        logger.debug('parsing_6: try pattern[5] ...')
        mtch = PATTERN[5].match(eventstring)
        if mtch:
            tmp = mtch.groupdict()
            if tmp['Bereich'] is None:
                tmp['Bereich'] = t
            else:
                tmp['Bereich'] = tmp['Bereich'].strip('-')
            self.evententry.update(tmp)
        else:
            self.post_app_msg(f'parsing_6 >>> {eventstring}')
        self.post_event()

    def parsing_7(self, eventstring):
        self.evententry['Meldebereich'] = self.evententry['event']
        self.more = True
        self.parse = self.parsing_8

    def parsing_8(self, eventstring):
        mtch = PATTERN[1].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
            self.parse = self.parsing_9
        else:
            self.evententry['Meldebereich'] += f' {eventstring}'

    def parsing_9(self, eventstring):
        mtch = PATTERN[2].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
            self.event = mtch.group('event').strip()
            try:
                self.evententry['event'] = DEVICE_EVENTS[self.event][0]
            except KeyError:
                self.post_app_msg(f'parsing_9 >>> {eventstring}')
        self.parse = self.parsing_10

    def parsing_10(self, eventstring):
        mtch = PATTERN[3].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
        self.parse = self.parsing_11

    def parsing_11(self, eventstring):
        mtch = PATTERN[5].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
            if self.evententry['Bereich'] is not None:
                self.evententry['Bereich'] = self.evententry['Bereich'].strip('-')
        self.post_event()

    def post_event(self):
        self.prepare_evententry()
        self.post_new_entry(self.evententry)
        self.reset_parser()

    @logger.log_it_with_return
    def next_stage(self, event):
        return getattr(self, DEVICE_EVENTS[event][2], self.reset_parser)
