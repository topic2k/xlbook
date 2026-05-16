# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from . import DEVICE_EVENTS, PATTERN
import re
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
        # Kennzeichnet, ob das aktuelle (angefangene) Ereignis bei Input-Ende
        # minimal vollständig ist und daher finalisiert werden darf.
        self._can_finalize_minimal = False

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
                    # Standard-Fall: noch nicht finalisierbar
                    self._can_finalize_minimal = False
                except KeyError:
                    # Spezialfall: abgekürzte Events wie "ext.sch." bzw. "unsch." mit Bereichsrange (z. B. "1------8")
                    abbr = re.match(
                        r"^(?P<lognr>\d{4}) (?P<uhrzeit>\d{2}h\d{2}) (?P<datum>\d{2}\.\d{2})\s+"
                        r"(?P<prefix>(?:ext\.sch\.|int\.sch\.|unsch\.))\s*(?P<bereich>[0-9\- ]+)$",
                        eventstring,
                    )
                    if abbr:
                        self.evententry.update(abbr.groupdict())
                        pref = abbr.group('prefix')
                        bereich = (abbr.group('bereich') or '').strip()
                        # Normalisiere Bereich minimal (Leerzeichen raus), Dashes belassen (Infoverlust vermeiden)
                        bereich = bereich.replace(' ', '')
                        # Mappe abgekürzten Eventnamen auf Standard-Event für die Stufenauswahl
                        if pref.startswith('ext.sch'):
                            self.event = 'ext.scharf'
                        elif pref.startswith('int.sch'):
                            self.event = 'int.scharf'
                        else:
                            self.event = 'unscharf'
                        try:
                            self.evententry['event'] = DEVICE_EVENTS[self.event][0]
                            # Bereich aus der ersten Zeile übernehmen
                            self.evententry['bereich'] = bereich
                            self.parse = self.next_stage[DEVICE_EVENTS[self.event][1]]
                            self.parse(eventstring)
                            # Abkürzungs-Einzeiler können am Input-Ende finalisiert werden
                            self._can_finalize_minimal = True
                            return
                        except KeyError:
                            # Sollte nicht passieren, aber zur Sicherheit in generischen Pfad fallen
                            pass
                    # TODO: try Event + Nr
                    if self.event and 'lognr' in self.evententry:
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
                                # Wenn Bereich schon in Zeile 1 enthalten ist und das Event
                                # zu den 3‑Zeilern (Bereichsereignisse) gehört, können wir am
                                # Ende der Eingabe finalisieren.
                                if self.event in ('ext.scharf', 'int.scharf', 'unscharf') and (
                                        self.evententry.get('bereich') not in (None, '')
                                ):
                                    self._can_finalize_minimal = True
                            except KeyError:
                                # Fallback to generic multi-line parsing
                                self.evententry['event'] = self.event  # ensure key exists
                                self.parse = self.parsing_7
                                self.parse(eventstring)
                                self._can_finalize_minimal = False
                        else:
                            self.post_app_msg(f'Unbekannte Meldung (2) >>> {self.event} <<< {eventstring}')
                            self.evententry['event'] = self.event  # ensure key exists
                            self.parse = self.parsing_7
                            self.parse(eventstring)
                            self._can_finalize_minimal = False
                    else:
                        # Wurde das Event nicht erkannt und es liegt keine LogNr vor,
                        # gilt die Zeile als Fortsetzungsblock. Dabei MUSS eine
                        # Nicht-parse_line-Stufe gesetzt werden, sonst kommt es bei
                        # more=True zur Rekursion.
                        self.post_app_msg(f'Unbekannte Meldung (3) >>> {self.event} <<< {eventstring}')
                        self.more = True
                        # Ensure 'event' is available for following stages
                        if 'event' not in self.evententry:
                            self.evententry['event'] = self.event
                        self.parse = self.parsing_7
                        self.parse(eventstring)
                        self._can_finalize_minimal = False
            else:
                self.post_app_msg(f'Zeile 1: Pattern passt nicht >>>{eventstring}<<<')
        elif eventstring and self.more:
            # print "woider gehts:",eventstring
            # wenn weitere Zeilen folgen, diese auswerten und
            # gegebenenfalls self.more wieder auf True setzen bzw. lassen
            # Schutz vor Rekursion: Falls parse versehentlich noch auf parse_line zeigt,
            # auf eine sichere Folgestufe (parsing_7) umstellen.
            if self.parse is self.parse_line:
                self.parse = self.parsing_7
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
            t = self.evententry['bereich']
        except KeyError:
            t = None
        logger.debug('parsing_6: try pattern[5] ...')
        mtch = PATTERN[5].match(eventstring)
        if mtch:
            tmp = mtch.groupdict()
            # Regex-Gruppen liefern Kleinbuchstaben ("bereich"), nicht "Bereich"
            if tmp.get('bereich') is None:
                # Fallback auf vorher bekannten Bereich; auch in diesem Pfad Dashes entfernen
                tmp['bereich'] = (t or '')
                tmp['bereich'] = (tmp['bereich'] or '').strip('-')
            else:
                tmp['bereich'] = (tmp['bereich'] or '').strip('-')
            self.evententry.update(tmp)
        else:
            self.post_app_msg(f'parsing_6 >>> {eventstring}')
        self.post_event()

    def parsing_7(self, eventstring):
        # Use the mapped event text if present, otherwise the raw event string
        self.evententry['meldebereich'] = self.evententry.get('event', self.event)
        self.more = True
        self.parse = self.parsing_8

    def parsing_8(self, eventstring):
        mtch = PATTERN[1].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
            self.parse = self.parsing_9
        else:
            self.evententry['meldebereich'] += f' {eventstring}'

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
            if self.evententry['bereich'] is not None:
                self.evententry['bereich'] = self.evententry['bereich'].strip('-')
        self.post_event()

    def post_event(self):
        self.prepare_evententry()
        self.post_new_entry(self.evententry)
        self.reset_parser()

    # Wird am Ende eines Inputs von ParserBase.process_iterable aufgerufen.
    # Postet minimal vollständige Einträge (Einzeiler mit Bereich) für bestimmte Events,
    # die normalerweise 3 Zeilen erwarten, wenn weitere Zeilen fehlen.
    def finalize_pending(self):
        try:
            if not self._can_finalize_minimal:
                return
            ev_key = self.event
            if ev_key in ('ext.scharf', 'int.scharf', 'unscharf') and self.evententry.get('bereich') not in (None, ''):
                # Bereich-Dashes bei Finalisierung analog parsing_6 entfernen
                self.evententry['bereich'] = (self.evententry.get('bereich') or '').strip('-')
                self.post_event()
        finally:
            # Rücksetzen, damit bei nachfolgenden Aufrufen nichts doppelt gepostet wird
            self._can_finalize_minimal = False

    @logger.log_it_with_return
    def next_stage(self, event):
        return getattr(self, DEVICE_EVENTS[event][2], self.reset_parser)
