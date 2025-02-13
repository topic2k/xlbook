# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import re

from . import DEVICE_EVENTS, PATTERN
from ..base import ParserBase
from ... import logger


SEPARATOR = (
    '---------------------------------------'
    '---------------------------------------'
)


class Parser(ParserBase):
    def __init__(self, mcp_cmd_pipe, event_queue):
        super().__init__(mcp_cmd_pipe, event_queue)
        self.buffer = ''
        self.evententry = None
        self.printout_items = []
        self.parse = self.parsing_stage1
        self.printout_mw = None
        self.special = False
        self.specialend = False
        self.reset_parser()

        self.addinfo = {
            '%': '',
            'X': 'Keine Antwort vom Element',
            'A': 'Element ist abgeschaltet'
        }

    @logger.log_it
    def reset_parser(self, dummy=None):
        """
        Set some defaults for parsing.
        Needs to be called on start and when a new event begins
        """
        self.evententry = dict()
        self.parse = self.parsing_stage1

    @logger.log_it
    def parse_line(self, eventstring):
        """
        Parse a received line. Depending on the stage of parsing,
        the corresponding method will be called (stored in self.parse)
        """
        eventstring = self.remove_control_chars(eventstring).strip()
        if not eventstring:
            return
        self.parse(eventstring)

    @logger.log_it
    def parsing_stage1(self, inputstr: str):
        mtch = PATTERN[0].match(inputstr)
        if mtch:
            logger.debug(
                f'parsing_stage1: match pattern 0: '
                f'{repr(mtch.groupdict())}'
            )
            self.evententry.update(mtch.groupdict())
            self.parsing_stage2(inputstr)
        elif inputstr.startswith('***    VDU-'):
            self.parse = self.vdu_menu
        elif inputstr.startswith('->'):
            self.parse = self.parsing_stage1
            if inputstr[2:].strip():
                self.parsing_stage1(inputstr[2:].strip())
        elif (
            inputstr.startswith('NOTIFIER NF3000          Version')
            or inputstr.startswith('3 = Ringelement:')
            or inputstr.startswith('7 = Zugriff auf Systemebene')
            ):
            self.reset_parser()
        elif inputstr.endswith("OPAL STUCK RAL10's INTERRUPT"):
            self.evententry['event'] = "OPAL STUCK RAL10's INTERRUPT"
            m = re.match(r"Ring (?P<Loop>\d*).*", inputstr)
            if m:
                self.evententry['Loop'] = m['Loop']
                self.post_event()
        elif inputstr.endswith("HAUPTZENTRALE"):
            # HAUPTZENTRALE Hauptzentrale:Störung: RS232-Fremd
            m = re.match(r"(?P<Node>.*) (?P<NodeText>.*?):(?P<event>.*)", inputstr)
            if m:
                self.evententry['event'] = m['event']
                self.evententry['Node'] = m['Node']
                self.evententry['NodeTxt'] = m['NodeTxt']
                self.post_event()
            else:
                self.post_app_msg(
                    f'parsing_stage1: RegEx pattern HAUPTZENTRALE passt nicht: '
                    f'{repr(inputstr)}'
                )
                self.reset_parser()
        else:
            self.post_app_msg(
                f'parsing_stage1: RegEx pattern 0 passt nicht: '
                f'{repr(inputstr)}'
            )
            self.reset_parser()

    @logger.log_it
    def parsing_stage2(self, inputstr):
        event = self.evententry['event'] or self.evententry['ValueEvent']
        if event:
            try:
                self.evententry['event'] = DEVICE_EVENTS[event][0]
            except KeyError:
                self.post_app_msg(
                    f'Unbekannte Meldung: {repr(event)} ||| {repr(inputstr)}'
                )
            else:
                if self.evententry['ValueEvent']:
                    if event.startswith('AUSDRUCK:'):
                        self.evententry['MW'] = self.printout_mw = \
                            self.evententry['Value']
                        self.evententry['ValueEvent'] = \
                            f'Ausdruck: Meßwerte über ' \
                            f'{self.evententry["Value"]}%%'
                    elif event.startswith('TEST aktiviert: AE-Akustik'):
                        self.evententry['MG'] = 'intern'
                        self.evententry['EM'] = f'AE {self.evententry.pop("Value")}'
                        self.evententry['Typ'] = 'Akustik'
                    else:
                        self.evententry['MG'] = self.evententry.pop('Value')
                else:
                    self.evententry.pop('ValueEvent')

                if DEVICE_EVENTS[event][1]:
                    self.parse = self.next_stage(event)
                else:
                    self.post_event()
        else:
            self.evententry.pop('ValueEvent')
            self.parse = self.parsing_stage3

    @logger.log_it
    def parsing_stage3(self, inputstr):
        try:
            self.evententry['event'] = DEVICE_EVENTS[inputstr][0]
        except KeyError:
            self.parsing_stage4(inputstr)
        else:
            if DEVICE_EVENTS[inputstr][1]:
                self.parse = self.next_stage(inputstr)
            else:
                self.post_event()

    @logger.log_it
    def parsing_stage4(self, inputstr):
        # TODO: Wenn in der zweiten Zeile nicht das erwartete ist,
        #       nochmal auf Zeile 1 prüfen.
        mtch = PATTERN[1].match(inputstr)
        if mtch:
            logger.debug(
                f'parsing_stage4: match pattern 1: {repr(mtch.groupdict())}'
            )
            self.evententry.update(mtch.groupdict())
            event = self.evententry['GrpEvent']
            if event and not self.evententry['event']:
                try:
                    self.evententry['event'] = DEVICE_EVENTS[event][0]
                except KeyError:
                    if inputstr:
                        self.parsing_stage1(inputstr)
                else:
                    if self.evententry['MeG']:
                        self.evententry['MG'] = self.evententry['MeG']

                    if self.evententry['Object']:
                        if 'Akustik' in event:
                            self.evententry['MG'] = 'intern'
                            self.evententry['EM'] = f'AE {self.evententry.pop("Object")}'
                            self.evententry['Typ'] = 'Akustik'
                        elif 'Kanal' in event:
                            self.evententry['MG'] = f'Kanal {self.evententry.pop("Object")}'
                            self.evententry['Typ'] = 'ID²net'
                            if self.evententry['NodeNr']:
                                self.evententry['EM'] = f'Node {self.evententry["NodeNr"]}'

                    if DEVICE_EVENTS[event][1]:
                        self.parse = self.next_stage(event)
                    else:
                        self.post_event()
            elif not event and not self.evententry.get('event'):
                # print("A:", self.evententry)
                self.post_event()
            elif not event and self.evententry['event'] and not self.evententry['MG']:
                self.post_event()
            else:
                # print('B:', self.evententry)
                self.parse = self.parsing_stage6
        else:
            self.post_app_msg(
                f'parsing_stage4: RegEx pattern 1 passt nicht: '
                f'{repr(inputstr)}'
            )

    @logger.log_it
    def parsing_stage5(self, inputstr):
        mtch = PATTERN[1].match(inputstr)
        if mtch:
            logger.debug(
                f'parsing_stage5: match pattern 1: '
                f'{repr(mtch.groupdict())}'
            )
            self.evententry.update(mtch.groupdict())
        else:
            self.post_app_msg(
                f'parsing_stage5: RegEx pattern 1 passt nicht: '
                f'{repr(inputstr)}'
            )
        self.post_event()

    @logger.log_it
    def parsing_stage6(self, inputstr):
        mtch = PATTERN[0].match(inputstr)
        if mtch:
            logger.debug(
                'parsing_stage6: match pattern 0: {repr(mtch.groupdict())}'
            )
            self.evententry.update(mtch.groupdict())
            self.post_event()
            if inputstr:
                self.parsing_stage1(inputstr)
            return

        mtch = PATTERN[2].match(inputstr)
        if mtch:
            logger.debug(
                f'parsing_stage6: match pattern 2: {repr(mtch.groupdict())}'
            )
            self.evententry.update(mtch.groupdict())
            self.parse = self.parsing_stage7
        else:
            self.parsing_stage7(inputstr)

    @logger.log_it
    def parsing_stage7(self, inputstr):
        mtch = PATTERN[3].match(inputstr)
        if mtch:
            logger.debug(
                f'parsing_stage7: match pattern 3: {repr(mtch.groupdict())}'
            )
            self.evententry.update(mtch.groupdict())
            if 'MW2' in self.evententry:
                self.evententry['MW'] = self.evententry.pop('MW2')
            self.post_event()
        else:
            self.post_app_msg(
                f'parsing_stage7: RegEx pattern 3 passt nicht: '
                f'{repr(inputstr)}'
            )

    def parsing_printout(self, inputstr):
        if inputstr != SEPARATOR:
            self.parse = self.parsing_printout
            mtch = PATTERN[6].match(inputstr)
            if mtch:
                self.printout_mw = mtch.group('MW')
                self.evententry['MW'] = self.printout_mw
            return
        self.parse = self.parse_printout
        self.special = True
        self.specialend = False
        self.buffer = ''
        self.printout_items = []
        self.post_printout_event('** Ausdruck begonnen **')

    def clear_printout_entry(self):
        self.evententry['MG'] = ''
        self.evententry['EM'] = ''
        self.evententry['Typ'] = ''
        self.evententry['Loop'] = ''
        self.evententry['Adr'] = ''
        self.evententry['MGText'] = ''
        self.evententry['EMText'] = ''
        self.evententry['Node'] = ''
        self.evententry['NodeNr'] = ''
        self.evententry['NodeText'] = ''
        self.evententry['MW'] = self.printout_mw
        self.printout_mw = ''

    def parse_printout(self, inputstr):
        if inputstr in (
            '** AUSDRUCK: ABGEBROCHEN **', '** Ausdruck abgebrochen **'
        ):
            self.clear_printout_entry()
            self.post_printout_event('AUSDRUCK ABGEBROCHEN')
        elif inputstr[:11] in ["Achtung: 'X", "Gespeichert"]:
            pass
        elif inputstr == SEPARATOR and self.special:
            logger.info(f'AusdruckAuswertung Ende: {repr(self.evententry)}')
            self.clear_printout_entry()
            self.post_printout_event('** Ausdruck beendet **')
            if self.printout_items:
                self.cmd_pipe.send(
                    ('do_device_cmd', 'on_printout', self.printout_items)
                )
            self.reset_parser()
        else:
            if (
                'Steuerverknüpfungen' in self.evententry.get('event', '')
                or 'Netzwerk-Konfig' in self.evententry.get('event', '')
            ):
                self.post_printout_event(inputstr)
            else:
                self.extract_printout_infos(inputstr)

    def extract_printout_infos(self, inputstr):
        if inputstr.strip()[-1] not in ['%', 'A', 'X']:
            logger.debug('AusdruckAuswertung: Zeile nicht vollständig')
            self.buffer = inputstr
        else:
            if self.buffer:
                inputstr = self.buffer + inputstr
                self.buffer = ''
            # MG, EM etc aus Ausdruck extrahieren
            logger.debug(
                f'AusdruckAuswertung: MG/EM extract from: {repr(inputstr)}'
            )
            mtch = PATTERN[4].match(inputstr)
            if mtch:
                logger.debug(
                    f'AusdruckAuswertung: MG/EM: {repr(mtch.groupdict())}'
                )
                item = mtch.groupdict()
                for k, v in item.items():
                    if v is None:
                        item[k] = ''
                self.printout_items.append(item)

                self.evententry.update(mtch.groupdict())
                self.post_printout_event(self.addinfo[inputstr[-1]])

    def post_printout_event(self, info=''):
        if not self.evententry.get('event', ''):
            return
        self.prepare_evententry()

        # TODO: Zeit anpassen für Ausdruck (jeder + 1ms)
        # t = wx.DateTime(self.evententry['Uhrzeit'])
        # t.SetMillisecond(t.GetMillisecond() + 1)
        # self.evententry['Uhrzeit'] = t

        new_entry = self.evententry.copy()
        new_entry['Info'] = info
        self.post_new_entry(new_entry)

    def vdu_menu(self, inputstr):
        logger.debug(f'VDU_Menu({repr(inputstr)})')
        # VDU-Menü... <- folgende Zeilen überspringen
        if inputstr.startswith('->'):
            self.reset_parser()
            if inputstr[2:].strip():
                self.parsing_stage1(inputstr[2:].strip())

    def post_event(self):
        self.prepare_evententry()
        self.post_new_entry(self.evententry)
        self.reset_parser()

    # def prepare_evententry(self):
    #     if self.evententry.get('event', '').startswith('0'):
    #         print(self.evententry.get('event'))
        # try:
        #     self.evententry['event'] = self.evententry.get('event').lstrip('0')
        # except AttributeError:
        #     self.evententry['event'] = ''

    def next_stage(self, event):
        return getattr(self, DEVICE_EVENTS[event][2], self.reset_parser)
