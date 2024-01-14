# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from . import DEVICE_EVENTS, PATTERN
from ..base import ParserBase
from ... import logger


class Parser(ParserBase):
    @logger.log_it
    def __init__(self, mcp_cmd_pipe, event_queue):
        super().__init__(mcp_cmd_pipe, event_queue)
        self.evententry = None
        self.reset_parser()

    @logger.log_it
    def reset_parser(self, dummy=None):
        """
        Set some defaults for parsing.
        Needs to be called on start and when a new event begins
        """
        self.evententry = dict()

    def parse_line(self, eventstring):
        """ Parse a received line. """
        eventstring = self.remove_control_chars(eventstring).strip()
        if not eventstring:
            return
        self.parse(eventstring)

    @logger.log_it
    def parse(self, inputstr):
        mtch = PATTERN[0].match(inputstr)
        if mtch:
            logger.debug(
                f' match pattern 0: '
                f'{repr(mtch.groupdict())}'
            )
            self.evententry.update(mtch.groupdict())
            self.stage2()
        else:
            self.post_app_msg(
                f'RegEx pattern 0 passt nicht: '
                f'{repr(inputstr)}'
            )
            self.reset_parser(inputstr)

    @logger.log_it
    def stage2(self, inputstr):
        event = self.evententry['event']
        if event:
            try:
                self.evententry['event'] = DEVICE_EVENTS[event][0]
            except KeyError:
                self.post_app_msg(f'Unbekannte Meldung: {repr(event)} ||| {repr(inputstr)}')
            self.post_event()
        else:
            self.parse = self.stage3    @logger.log_it

    @logger.log_it
    def stage3(self, inputstr):
        # whatever needs to be done now
        pass

    @logger.log_it
    def post_event(self):
        self.prepare_evententry()
        self.post_new_entry(self.evententry)
        self.reset_parser()

    @logger.log_it
    def prepare_evententry(self):
        try:
            self.evententry['event'] = self.evententry.get('event').lstrip('0')
        except AttributeError:
            self.evententry['event'] = ''

        for k, v in self.evententry.items():
            if v is None:
                self.evententry[k] = ''
