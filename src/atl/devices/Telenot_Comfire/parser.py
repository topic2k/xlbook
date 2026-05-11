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
        self.evententry = dict()
        self.parse = self.line1
        self.reset_parser()

    @logger.log_it
    def reset_parser(self, dummy=None):
        """
        Set some defaults for parsing.
        Needs to be called on start and when a new event begins
        """
        self.parse = self.line1
        self.evententry = dict()

    def parse_line(self, eventstring):
        """ Parse a received line. """
        eventstring = self.remove_control_chars(eventstring).strip()
        if not eventstring:
            return
        self.parse(eventstring)

    def line1(self, eventstring):
        """ Erste Zeile eines Ereignisses """
        mtch = PATTERN[0].match(eventstring)
        if mtch:
            # self.evententry = {}
            self.evententry.update(mtch.groupdict())
            self.parse = self.line2
        else:
            logger.debug(f'Telenot_Comfire: Pattern passt nicht (line1) >>> {eventstring!r}')
            self.reset_parser()

    def line2(self, eventstring):
        """ Zweite Zeile eines Ereignisses """
        mtch = PATTERN[1].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
            if mtch.group('aw') or mtch.group('s'):
                self.parse = self.line3
                return
            elif mtch.group('loop'):
                self.evententry['event'] = "Störung Ringleitung"
                if mtch.group('fault').upper() == 'DB':
                    self.evententry['event'] += " (Drahtbruch)"
                elif mtch.group('fault').upper() == 'KS':
                    self.evententry['event'] += " (Kurzschluss)"
            else:
                try:
                    self.evententry['event'] = DEVICE_EVENTS[mtch.group('event')][0]
                except KeyError:
                    logger.warning(f'Telenot_Comfire: Unbekannte Meldung (line2) >>> {eventstring!r}')
                    self.reset_parser()
                    return
            self.finalize_entry()
        elif eventstring in DEVICE_EVENTS:
            self.evententry['event'] = DEVICE_EVENTS[eventstring][0]
            self.finalize_entry()
        else:
            logger.debug(f'Telenot_Comfire: Pattern passt nicht (line2) >>> {eventstring!r}')
            self.reset_parser()

    def line3(self, eventstring):
        """ Dritte Zeile eines Ereignisses """
        mtch = PATTERN[2].match(eventstring)
        if mtch:
            mdic = mtch.groupdict()
            maw = mdic.pop('aw', None)
            self.evententry['aw'] = self.evententry.get('aw') or maw
            self.evententry.update(mdic)
            if mtch.group('aw'):
                self.evententry['event'] = "<unbekannte Meldung>"
                self.finalize_entry()
                return
            else:
                self.parse = self.line4
        else:
            logger.debug(f'Telenot_Comfire: Pattern passt nicht (line3) >>> {eventstring!r}')
            self.reset_parser()

    def line4(self, eventstring):
        """ Vierte Zeile eines Ereignisses """
        mtch = PATTERN[3].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
            try:
                self.evententry['event'] = DEVICE_EVENTS[mtch.group('event')][0]
            except KeyError:
                logger.warning(f"Telenot_Comfire: Unbekannte Meldung (line4) >>> {self.evententry.get('event')!r} <<< : {eventstring!r}")
                self.reset_parser()
                return
            else:
                self.finalize_entry()
        else:
            logger.debug(f'Telenot_Comfire: Pattern passt nicht (line4) >>> {eventstring!r}')
            self.reset_parser()

    def finalize_entry(self):
        # try:
        #     dt = wx.DateTime()
        #     dt.ParseFormat(self.evententry["Datum"], "%d-%m-%y")
        #     self.evententry["Datum"] = dt
        # except KeyError:
        #     print 'Kein Datum: %s' % repr(self.evententry)
        # else:
        #     y = dt.GetYear()
        #     cy = dt.GetCurrentYear()
        #     cy2 = int(str(cy)[2:4])
        #     if y > cy2:
        #         y += 1900
        #     else:
        #         y += 2000
        #     self.evententry["Datum"].SetYear(y)

        # try:
        #     dt = wx.DateTime()
        #     dt.ParseTime(self.evententry["Uhrzeit"])
        #     self.evententry["Uhrzeit"] = dt
        # except KeyError:
        #     self.evententry['uhrzeit'] = wx.DateTime()
        #     self.PostAppMsg('Keine Uhrzeit: %s' % repr(self.evententry))

        # for key in ['AW', 'event', 'event']:
        #     try:
        #         self.evententry[key] = int(self.evententry[key])
        #     except (ValueError, KeyError, TypeError):
        #         pass

        # 'Liste' informieren
        self.post_event()

    @logger.log_it
    def post_event(self):
        # self.prepare_evententry()
        self.post_new_entry(self.evententry)
        self.reset_parser()
