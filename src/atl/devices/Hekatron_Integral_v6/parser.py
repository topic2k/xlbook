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
        self.evententry = None
        self.post_msg = ''
        self.reset_parser()

    @logger.log_it
    def reset_parser(self, dummy=None):
        """
        Set some defaults for parsing.
        Needs to be called on start and when a new event begins
        """
        self.evententry = dict()
        self.post_msg = ''

    def parse_list(self, eventlist):
        """ This will be called by the parser process for a list of events. """
        self._cache = []
        self.use_cache = True
        for item in eventlist:
            line = item.strip()
            if line:
                self.parse_line(line)
        self.use_cache = False
        self._cache.reverse()
        self.post_new_entry(self._cache)
        self._cache = []

    def parse_line(self, eventstring):
        """ Parse a received line. """
        eventstring = self.remove_control_chars(eventstring).strip()
        eventstring = eventstring.strip()
        if (
            not eventstring
            or eventstring.startswith('<?xml')
            or eventstring.startswith('<SMRepeatBufferList')
            or eventstring.startswith('</SMRepeatBufferList')
        ):
            return
        elif eventstring.startswith('<ElementState'):
            self.element_state(eventstring)
        elif eventstring.startswith('<Command'):
            self.command(eventstring)
        elif eventstring.startswith('<InternalState'):
            self.internal_state(eventstring)
        else:
            self.post_app_msg(u'Kein passender regex: %s' % repr(eventstring))

        try:
            self.evententry['event'] = DEVICE_EVENTS[
                self.evententry['event']][0]
        except KeyError:
            self.post_msg += u'Unbekanntes Ereignis: %s\n' % repr(eventstring)
        else:
            self.post_event()
        if self.post_msg != '':
            self.post_app_msg(self.post_msg)

    def element_state(self, eventstring):
        mtch = PATTERN['ElementState'].match(eventstring)
        if not mtch:
            self.post_msg += u'Unbekanntes Ereignis: %s\n' % repr(eventstring)
            return
        evt = self.evententry = mtch.groupdict()
        if evt['addinfo'] in ('1', '129'):
            evt['event'] += ' Ende'
        elif evt['addinfo'] not in ('0', '128'):
            evt['substate'] += ' <addinfo %s>' % evt['addinfo']
        if evt['level'] == '0':
            evt['substate'] += ' Wertigkeit 1 1'
        mg = evt.get('event', None)
        if mg:
            evt['event'] = int(mg)
        em = evt['event']
        if em:
            evt['event'] = int(em) if em != '255' else ''
        if evt['func']:
            evt['Element'] += '/' + evt['func']
        if evt['subtype']:
            evt['Element'] += ' (' + evt['subtype'] + ')'

    def command(self, eventstring):
        mtch = PATTERN['Command'].match(eventstring)
        if not mtch:
            self.post_msg += u'Unbekanntes Ereignis: %s\n' % repr(eventstring)
            return
        evt = self.evententry = mtch.groupdict()
        evt['event'] += evt['type']
        if evt['rangeinfo'] == '0':
            evt['event'] = int(evt['start'])
        else:
            evt['event'] = '%s-%s' % (
                str(int(evt['start'])),
                str(int(evt['end'])),
            )

    def internal_state(self, eventstring):
        mtch = PATTERN['InternalState'].match(eventstring)
        if not mtch:
            self.post_msg += u'Unbekanntes Ereignis: %s\n' % repr(eventstring)
            return
        self.evententry = mtch.groupdict()
        self.evententry['event'] += self.evententry['substate']
        self.evententry['substate'] = ''

    @logger.log_it
    def post_event(self):
        self.prepare_evententry()
        self.post_new_entry(self.evententry)
        self.reset_parser()

    @logger.log_it
    def prepare_evententry(self):
        if not self.evententry.get('datum'):
            self.post_msg += 'Kein Datum: %s\n' % repr(self.evententry)
            self.evententry['datum'] = '01.01.1900'

        if not self.evententry.get('uhrzeit'):
            self.post_msg += 'Keine Uhrzeit: %s\n' % repr(self.evententry)
            self.evententry['uhrzeit'] = '00:00:00'

        for k, v in self.evententry.items():
            if v is None:
                self.evententry[k] = ''
