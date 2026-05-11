# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from . import DEVICE_EVENTS, PATTERN
from ..base import ParserBase
from ... import logger


class StopProcessing(StopIteration):
    pass


class Parser(ParserBase):
    next_key = None
    next_key_iter = None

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
        self.next_key = None
        self.next_key_iter = None

    def parse_line(self, eventstring):
        """ Parse a received line. """
        eventstring = self.remove_control_chars(eventstring).strip()
        if not eventstring:
            return
        try:
            self.do_parse(eventstring)
        except StopProcessing:
            pass

    @logger.log_it
    def do_parse(self, inputstr):
        mtch = PATTERN[0].match(inputstr)
        if mtch and self.next_key:
            self.post_event()
        if mtch:
            # logger.debug(
            #     f' match pattern 0: '
            #     f'{repr(mtch.groupdict())}'
            # )
            self.evententry.update(mtch.groupdict())
            evt = self.evententry.get('Event_Part1')
            try:
                self.evententry['event'] = DEVICE_EVENTS[evt][0]
            except KeyError:
                logger.warning(f'Telenot_hiplex: Unbekanntes Ereignis: {evt!r} ({inputstr!r})')
                self.reset_parser()
                return
            else:
                try:
                    self.next_key_iter = iter(DEVICE_EVENTS[evt][1])
                except IndexError:
                    self.post_event()
                    return
                else:
                    self.get_next_key()
        else:
            if self.next_key:

                self.process_item_before(self.evententry, inputstr)
                self.evententry[self.next_key] = inputstr
                self.process_item_after(self.evententry, inputstr)

                self.get_next_key()
            else:
                logger.warning(f'Telenot_hiplex: Unbekanntes Teil: {inputstr!r}')
                self.reset_parser()

    def get_next_key(self):
        try:
            self.next_key = next(self.next_key_iter)
        except StopIteration:
            self.post_event()
            raise StopProcessing

    def process_item_before(self, entry, inputstr):
        if entry['event'] in ["Sabotagealarm", "Überfallalarm", "Einbruchalarm", "Störungsalarm"]:
            if self.next_key == 'AT_text2' and inputstr in ["hiplex-Platine", "Leser", "Bedienteil"]:
                self.get_next_key()
            elif self.next_key == 'allg_text2' and inputstr == "--":
                self.get_next_key()
                self.get_next_key()
            # elif self.next_key == 'part2' and inputstr.startswith("In ") or inputstr == "230V Netz fehlt":
            #     self.get_next_key()

        elif entry['event'] == "Klarmeldung" and self.next_key == 'AT_text2' and inputstr in ["hiplex-Platine", "Bedienteil"]:
            self.get_next_key()
        elif self.next_key == 'allg_text1' and inputstr in ["hiplex-Platine", "Leser", "Bedienteil"]:
            self.get_next_key()

    EVENTGROUP_01 = ["Rücksetzen", "App-Freigabe", "Servicefreigabe", "Intern scharf", "Intern unscharf",
                 "Extern scharf", "Extern unscharf", "Sabotagealarm", "Überfallalarm"]

    def process_item_after(self, entry, inputstr):
        if entry['event'] in ["Sabotagealarm", "Überfallalarm", "Einbruchalarm", "Störungsalarm", "Klarmeldung"]:
            if self.next_key == "part1" and inputstr.startswith("In ") or inputstr == "230V Netz fehlt":
                # hat eine Zeile weniger
                _ = next(self.next_key_iter)
        elif entry['event'] == "Klarmeldung":
            if self.next_key == 'allg_text1' and inputstr in ["hiplex-Platine", "Leser", "Bedienteil"]:  # and entry['allg_text1'] in ["Einbruch", "Sabotage"]:
                _ = next(self.next_key_iter)
        elif self.next_key == 'user_text1' and inputstr == "--":  # entry['event'] in self.EVENTGROUP_01 and
            _ = next(self.next_key_iter)

    @logger.log_it
    def post_event(self):
        self.prepare_evententry()
        logger.debug(f'Telenot_hiplex: evententry: {self.evententry!r}')
        self.post_new_entry(self.evententry)
        self.reset_parser()

    @logger.log_it
    def prepare_evententry(self):
        try:
            self.evententry['event'] = self.evententry.get('event').lstrip('0')
        except AttributeError:
            self.evententry['event'] = ''

        try:
            self.evententry['event'] = self.evententry.get('event').lstrip('0')
        except AttributeError:
            self.evententry['event'] = ''
