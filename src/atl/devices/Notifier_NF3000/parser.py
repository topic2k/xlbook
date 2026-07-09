# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import os
import re
import sys

from . import DEVICE_EVENTS, PATTERN
from ..base import ParserBase
from ... import logger


SEPARATOR = (
    '---------------------------------------'
    '---------------------------------------'
)


class Parser(ParserBase):
    _missing_events = None

    @staticmethod
    def _normalize(s):
        if not s:
            return ''
        s = s.replace('Ö', 'O').replace('Ü', 'U').replace('Ä', 'A').replace('ö', 'o').replace('ü', 'u').replace('ä', 'a').replace('ß', 'ss').replace('ẞ', 'SS')
        # Satzzeichen und Sonderzeichen entfernen für robusten Vergleich
        # Wir entfernen alle Nicht-Alphanumerischen Zeichen
        s = "".join(c for c in s if c.isalnum())
        return s.upper()

    @classmethod
    def _load_missing_events(cls):
        if cls._missing_events is not None:
            return
        cls._missing_events = set()
        # Datei liegt im gleichen Verzeichnis wie dieses Skript
        report_file = os.path.join(os.path.dirname(__file__), 'event_coverage_report.txt')
        if os.path.exists(report_file):
            try:
                with open(report_file, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                    # Header überspringen (erste 5 Zeilen)
                    for line in lines[5:]:
                        if '| Fehlt' in line:
                            parts = line.split('|')
                            if len(parts) >= 2:
                                event_key = parts[0].strip()
                                # Wir nutzen die gleiche Normalisierung wie der Parser
                                norm_key = cls._normalize(event_key)
                                cls._missing_events.add(norm_key)
            except Exception as e:
                logger.error(f"Fehler beim Laden von event_coverage_report.txt: {e}")

    def __init__(self, mcp_cmd_pipe, event_queue):
        super().__init__(mcp_cmd_pipe, event_queue)
        self._load_missing_events()
        self.buffer = ''
        self.evententry = None
        self.raw_lines = []
        self.printout_items = []
        self.parse = self.parsing_stage1
        self.printout_mw = None
        self.special = False
        self.specialend = False
        self.reset_parser()
        self._normalized_events = None

        self.addinfo = {
            '%': '',
            'X': 'Keine Antwort vom Element',
            'A': 'Element ist abgeschaltet'
        }

    def _prepare_normalized_events(self):
        self._normalized_events = {self._normalize(k): k for k in DEVICE_EVENTS.keys()}

    def find_device_event(self, event_name):
        if not event_name:
            return None, None
        
        event_name_orig = event_name.strip()
        if event_name_orig in DEVICE_EVENTS:
            return event_name_orig, DEVICE_EVENTS[event_name_orig]

        # Normalisierung (Umlaute-Problematik + Case-Insensitivity + Satzzeichen)
        if self._normalized_events is None:
            self._prepare_normalized_events()

        norm_name = self._normalize(event_name_orig)
        if norm_name in self._normalized_events:
            key = self._normalized_events[norm_name]
            return key, DEVICE_EVENTS[key]

        # Fallback: Manche Zeichen fehlen komplett (z.B. 'STRUNG' statt 'STÖRUNG')
        fuzzy_name = event_name_orig.replace('STRUNG', 'STÖRUNG').replace('Strung', 'Störung')
        if 'ber' in fuzzy_name and 'über' not in fuzzy_name:
            fuzzy_name = fuzzy_name.replace('ber', 'über')

        if fuzzy_name in DEVICE_EVENTS:
            return fuzzy_name, DEVICE_EVENTS[fuzzy_name]

        norm_fuzzy = self._normalize(fuzzy_name)
        if norm_fuzzy in self._normalized_events:
            key = self._normalized_events[norm_fuzzy]
            return key, DEVICE_EVENTS[key]
            
        # Starts-with Check für längere Meldungen
        # Wir suchen den längsten Match
        best_match = None
        best_match_len = 0
        
        for norm_key, orig_key in self._normalized_events.items():
            if norm_name.startswith(norm_key):
                if len(norm_key) > best_match_len:
                    best_match = orig_key
                    best_match_len = len(norm_key)
        
        if best_match:
            return best_match, DEVICE_EVENTS[best_match]

        return None, None

    # @logger.log_it
    def reset_parser(self, dummy=None):
        """
        Set some defaults for parsing.
        Needs to be called on start and when a new event begins
        """
        self.evententry = {
            'event': None,
            'event_key': None,
            'valueevent': None,
        }
        self.raw_lines = []
        self.parse = self.parsing_stage1

    # @logger.log_it
    def parse_line(self, eventstring):
        """
        Parse a received line. Depending on the stage of parsing,
        the corresponding method will be called (stored in self.parse)
        """
        raw_string = eventstring
        eventstring = self.remove_control_chars(eventstring).strip()
        # Remove potential BOM at start of line
        if eventstring and eventstring[0] == '\ufeff':
            eventstring = eventstring.lstrip('\ufeff')
        if not eventstring:
            return

        # Prefilter: ignore obvious header/garbage lines sometimes present in exported logs
        # These can break GUI formatting (e.g. 'Datum' or '%d.%m.%Y') if they slip through as values.
        if re.match(r'^%[a-zA-Z](\.%[a-zA-Z])*$', eventstring):
            return

        garbage_tokens = {
            'datum', 'uhrzeit', 'ereignis', 'meldungsart', 'lognr', 'wochentag',
            'mg', 'em', 'hwtyp', 'ring', 'adresse', 'gruppentext', 'meldertext',
            'meßwert', 'hz/uz', 'hz/uz-nr', 'hz/uz-text', 'zusätzliche infos'
        }
        if eventstring.lower() in garbage_tokens:
            return

        self.raw_lines.append(raw_string)

        # Check if this line starts a new event (timestamp match)
        m0 = PATTERN[0].match(eventstring)
        if m0:
            if self.parse != self.parsing_stage1:
                # Flush pending event before starting a new one
                if self.evententry.get('event') or self.evententry.get('datum'):
                    self.post_event()
                else:
                    self.reset_parser()
                self.raw_lines.append(raw_string)
            self.parsing_stage1(eventstring)
        else:
            # Continuation of current event
            self.parse(eventstring)

    #@logger.log_it
    def parsing_stage1(self, inputstr: str):
        mtch = PATTERN[0].match(inputstr)
        if mtch:
            logger.debug(f'parsing_stage1: match pattern 0: {mtch.groupdict()!r}')
            self.evententry.update(mtch.groupdict())
            # If we already have an event or value event on this line, process it.
            # Otherwise, wait for next line which should be processed starting from stage 2.
            if self.evententry.get('event') or self.evententry.get('valueevent'):
                self.parsing_stage2(inputstr)
            else:
                self.parse = self.parsing_stage2
        elif inputstr.startswith('***    VDU-'):
            self.parse = self.vdu_menu
        elif inputstr.startswith('->'):
            # Just stay in stage1
            pass
        elif (
            inputstr.startswith('NOTIFIER NF3000          Version')
            or inputstr.startswith('3 = Ringelement:')
            or inputstr.startswith('7 = Zugriff auf Systemebene')
            ):
            self.reset_parser()
        elif inputstr.endswith("OPAL STUCK RAL10's INTERRUPT"):
            self.evententry['event'] = "OPAL STUCK RAL10's INTERRUPT"
            m = re.match(r"Ring (?P<loop>\d*).*", inputstr)
            if m:
                self.evententry['loop'] = m['loop']
                self.post_event()
        else:
            self.parsing_stage2(inputstr)

    # @logger.log_it
    def parsing_stage2(self, inputstr):
        event = self.evententry.get('event') or self.evententry.get('valueevent') or inputstr

        # Check if the event string itself contains node information (e.g. "HZ 1:EVENT")
        if event and ':' in event:
            if any(event.strip().startswith(x) for x in ['ZENTRALE', 'HAUPTZENTRALE', 'UNTERZENTRALE', 'FERNBEDIENFELD', 'HZ', 'UZ', 'PANEL']):
                mtch = PATTERN[1].match(event)
                if mtch:
                    # Update evententry with extracted node info
                    node_data = {k: v for k, v in mtch.groupdict().items() if v}
                    self.evententry.update(node_data)
                    # Use the event part (GrpEvent) for further matching
                    if node_data.get('grpevent'):
                        event = node_data['grpevent']
                    elif node_data.get('typ') and node_data.get('hwtyp'):
                        # Match for hardware type if Node match found but GrpEvent is empty
                        # and we have hardware indicators like R1 Meld.
                        event = node_data['typ']

        event_key, event_data = self.find_device_event(event)
        if event_data:
            self.evententry['event'] = event_data[0]
            self.evententry['event_key'] = event_key
            if self.evententry.get('valueevent'):
                if event_key.startswith('AUSDRUCK:'):
                    self.evententry['mw'] = self.printout_mw = \
                        self.evententry['value']
                    self.evententry['valueevent'] = \
                        f'Ausdruck: Meßwerte über ' \
                        f'{self.evententry["value"]}%%'
                elif event_key.startswith('TEST aktiviert: AE-Akustik'):
                    self.evententry['mg'] = 'intern'
                    self.evententry['em'] = f'AE {self.evententry.pop("value")}'
                    self.evententry['typ'] = 'Akustik'
                else:
                    self.evententry['mg'] = self.evententry.pop('value', None)
            else:
                self.evententry.pop('valueevent', None)

            # If the event is meant for a later stage, delegate now
            # Defensive guard: event_data may have only 2 elements (legacy entries without stage)
            target_stage = event_data[2] if len(event_data) > 2 else 'parsing_stage2'
            if target_stage != 'parsing_stage2':
                self.parse = getattr(self, target_stage, self.parsing_stage4)
                return

            if event_data[1]:
                self.parse = self.next_stage(event_key)
            else:
                self.post_event()
        else:
            self.evententry.pop('valueevent', None)
            self.parse = self.parsing_stage4
            self.parsing_stage4(inputstr)

    #@logger.log_it
    def parsing_stage3(self, inputstr):
        event_key, event_data = self.find_device_event(inputstr)
        if event_data:
            self.evententry['event'] = event_data[0]
            self.evententry['event_key'] = event_key
            if event_data[1]:
                self.parse = self.next_stage(event_key)
            else:
                self.post_event()
        else:
            self.parse = self.parsing_stage4
            self.parsing_stage4(inputstr)

    #@logger.log_it
    def parsing_stage4(self, inputstr):
        mtch = PATTERN[1].match(inputstr)
        if mtch:
            self.evententry.update(mtch.groupdict())
            # Englische Variante: Zone0171/01 -> zonenr='0171', mg leer -> mg=int(zonenr)
            if not self.evententry.get('mg') and self.evententry.get('zonenr'):
                self.evententry['mg'] = str(int(self.evententry['zonenr']))
            event = self.evententry['grpevent']

            # Special case: Node is 'Ring', mapping it to 'Loop'
            if self.evententry['node'] == 'Ring' and self.evententry['nodenr']:
                self.evententry['loop'] = self.evententry['nodenr']
                # If NodeText is 'Störung', we might want to prefix it to event
                if self.evententry['nodetext'] == 'Störung':
                    event = f"Störung: {event}"

                # Check if there is a more specific event including the Ring info
                ring_event = f"Ring {self.evententry['loop']} {event}".strip()
                ek, ed = self.find_device_event(ring_event)
                if ed and len(ek) > len(event):
                    event = ring_event

            # Check if GrpEvent + Object forms a more specific known event
            if self.evententry.get('object'):
                full_event = f"{event} {self.evententry['object']}".strip()
                ek, ed = self.find_device_event(full_event)
                _, ed_base = self.find_device_event(event)
                if ed and (not ed_base or ed[0] != ed_base[0] or len(ek) > len(event)):
                    event = full_event

            event_key, event_data = self.find_device_event(event)
            if event_data:
                self.evententry['event'] = event_data[0]
                self.evententry['event_key'] = event_key

                if self.evententry['meg']:
                    self.evententry['mg'] = self.evententry['meg']

                if event_data[1]:
                    self.parse = self.next_stage(event_key)
                else:
                    self.post_event()
            elif not event_data and event and not self.evententry.get('event'):
                # Second attempt: Maybe the event id is in inputstr itself
                event_key, event_data = self.find_device_event(inputstr)
                if event_data:
                    self.evententry['event'] = event_data[0]
                    # ... MG/EM etc are already in evententry from mtch
                    if event_data[1]:
                        self.parse = self.next_stage(event_key)
                    else:
                        self.post_event()
            elif not event and not self.evententry.get('event'):
                self.post_event()
            elif not event and self.evententry['event'] and not self.evententry['mg']:
                self.post_event()
            elif not event and self.evententry.get('event') and self.evententry.get('zonenr'):
                # Englische Variante: Zone-Nummer bereits extrahiert, kein weiterer Text erwartet
                self.post_event()
            else:
                self.parse = self.parsing_stage6
        else:
            # Fallback: Maybe this line IS an event itself?
            event_key, event_data = self.find_device_event(inputstr)
            if event_data:
                self.evententry['event'] = event_data[0]
                self.evententry['event_key'] = event_key
                if event_data[1]:
                    self.parse = self.next_stage(event_key)
                else:
                    self.post_event()

    # @logger.log_it
    def parsing_stage5(self, inputstr):
        mtch = PATTERN[1].match(inputstr)
        if mtch:
            logger.debug(f'parsing_stage5: match pattern 1: {mtch.groupdict()!r}')
            self.evententry.update(mtch.groupdict())
        else:
            self.post_app_msg(
                f'parsing_stage5: RegEx pattern 1 passt nicht: '
                f'{repr(inputstr)}\n'
            )
        self.post_event()

    # @logger.log_it
    def parsing_stage6(self, inputstr):
        mtch = PATTERN[0].match(inputstr)
        if mtch:
            logger.debug(f'parsing_stage6: match pattern 0: {mtch.groupdict()!r}')
            self.evententry.update(mtch.groupdict())
            self.post_event()
            if inputstr:
                self.parsing_stage1(inputstr)
            return

        mtch = PATTERN[2].match(inputstr)
        if mtch:
            logger.debug(f'parsing_stage6: match pattern 2: {mtch.groupdict()!r}')
            self.evententry.update(mtch.groupdict())
            self.parse = self.parsing_stage7
        else:
            self.parsing_stage7(inputstr)

    # @logger.log_it
    def parsing_stage7(self, inputstr):
        mtch = PATTERN[3].match(inputstr)
        if mtch:
            logger.debug(f'parsing_stage7: match pattern 3: {mtch.groupdict()!r}')
            self.evententry.update(mtch.groupdict())
            if self.evententry.get('mw2'):
                self.evententry['mw'] = self.evententry.pop('mw2')
            elif self.evententry.get('mw') and not self.evententry['mw'].strip().isdigit():
                self.evententry.pop('mw', None)
            self.post_event()
        else:
            self.post_app_msg(
                f'parsing_stage7: RegEx pattern 3 passt nicht: '
                f'{repr(inputstr)}\n'
            )

    def parsing_printout(self, inputstr):
        if inputstr != SEPARATOR:
            self.parse = self.parsing_printout
            mtch = PATTERN[6].match(inputstr)
            if mtch:
                self.printout_mw = mtch.group('mw')
                self.evententry['mw'] = self.printout_mw
            return
        self.parse = self.parse_printout
        self.special = True
        self.specialend = False
        self.buffer = ''
        self.printout_items = []
        self.post_printout_event('** Ausdruck begonnen **')

    def clear_printout_entry(self):
        self.evententry['mg'] = ''
        self.evententry['em'] = ''
        self.evententry['typ'] = ''
        self.evententry['loop'] = ''
        self.evententry['adr'] = ''
        self.evententry['mgtext'] = ''
        self.evententry['emtext'] = ''
        self.evententry['node'] = ''
        self.evententry['nodenr'] = ''
        self.evententry['nodetext'] = ''
        self.evententry['mw'] = self.printout_mw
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
            logger.debug(f'AusdruckAuswertung Ende: {repr(self.evententry)}')
            self.check_and_notify_missing_event()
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
        # t = wx.DateTime(self.evententry['uhrzeit'])
        # t.SetMillisecond(t.GetMillisecond() + 1)
        # self.evententry['uhrzeit'] = t

        new_entry = self.evententry.copy()
        new_entry['info'] = info
        self.post_new_entry(new_entry)

    def vdu_menu(self, inputstr):
        logger.debug(f'VDU_Menu({repr(inputstr)})')
        # VDU-Menü... <- folgende Zeilen überspringen
        if inputstr.startswith('->'):
            self.reset_parser()
            if inputstr[2:].strip():
                self.parsing_stage1(inputstr[2:].strip())

    def check_and_notify_missing_event(self):
        event_key = self.evententry.get('event_key')
        realdaten = "\n".join(self.raw_lines).strip()

        # Ignoriere leere oder rein dekorative Zeilen
        if not realdaten or all(line.strip() == SEPARATOR or not line.strip() for line in self.raw_lines):
            return

        if event_key:
            # Normalisierung für den Vergleich mit dem Report
            norm_key = self._normalize(event_key)
            if norm_key in self._missing_events:
                msg = (
                    f"HINWEIS: Ungetestetes Ereignis '{event_key}' aufgetreten.\n"
                    f"Bitte senden Sie folgende Daten an den Entwickler (Hilfe-Menu -> Support-Email):\n"
                    f"Ereignis-Bezeichnung: {event_key}\n"
                    f"Realdaten:\n{realdaten}\n"
                )
                self.post_app_msg(msg, reset_parser=False)
        else:
            # Kein event_key gefunden -> Unbekanntes Ereignis
            # Wir prüfen, ob wir inhaltliche Daten haben, die nicht erkannt wurden
            unbekannt = self.evententry.get('event') or self.evententry.get('valueevent') or \
                        self.evententry.get('grpevent') or self.evententry.get('value')

            # Falls gar kein Feld gematcht hat, aber wir raw_lines haben
            if not unbekannt and len(self.raw_lines) >= 1:
                # Wir nehmen den inhaltlichen Teil der ersten Zeile oder die zweite Zeile
                if len(self.raw_lines) > 1:
                    unbekannt = self.raw_lines[1].strip()
                else:
                    # Aus der ersten Zeile den Teil nach dem Timestamp extrahieren
                    line = self.raw_lines[0].strip()
                    if ':' in line:
                        parts = line.split(':', 4)
                        if len(parts) >= 5:
                            unbekannt = parts[4].strip()

            if unbekannt:
                # Filter für bekannte nicht-Ereignis-Zeilen, die im Buffer landen könnten
                # (Zusätzlich zu den Filtern in stage1)
                if any(x in unbekannt for x in [
                    'NOTIFIER NF3000', 'Version', 'Zugriff auf Systemebene', 'VDU-',
                    'Ringelement:', 'Bedienfeld', 'ZENTRALE', 'HAUPTZENTRALE'
                ]):
                    return

                msg = (
                    f"HINWEIS: Unbekanntes Ereignis '{unbekannt}' aufgetreten.\n"
                    f"Bitte senden Sie folgende Daten an den Entwickler (Hilfe-Menu -> Support-Email):\n"
                    f"Ereignis-Bezeichnung: {unbekannt}\n"
                    f"Realdaten:\n{realdaten}\n"
                )
                self.post_app_msg(msg, reset_parser=False)

    def post_event(self):
        self.prepare_evententry()
        self.check_and_notify_missing_event()
        # pop event_key, because it is not a standard field in the log entry
        self.evententry.pop('event_key', None)
        # remove redundant info for missing/unknown events
        if self.evententry.get('event') and self.evententry.get('grpevent') == self.evententry.get('event'):
             self.evententry['grpevent'] = ''
        
        # Security: only post if at least Datum/Uhrzeit or an event description is present
        # to avoid posting garbage lines that bypassed the filter.
        if (self.evententry.get('datum') and self.evententry.get('uhrzeit')) or \
           (self.evententry.get('event') and not self.evententry['event'].lower() in ['datum', 'uhrzeit']):
            self.post_new_entry(self.evententry)
        
        self.reset_parser()

    def prepare_evententry(self):
        event = self.evententry.get('event', '')
        event_key = self.evententry.get('event_key', '')
        obj = self.evententry.get('object')

        if not event:
            return

        if obj:
            if 'Akustik' in event_key:
                self.evententry.pop('object')
                self.evententry['mg'] = 'intern'
                self.evententry['em'] = f'AE {obj}'
                self.evententry['typ'] = 'Akustik'
            elif 'Kanal' in event_key or event_key == 'ID²net: Fehler Verbindung Kanal':
                self.evententry.pop('object')
                self.evententry['mg'] = f'Kanal {obj}'
                self.evententry['typ'] = 'ID²net'
                node_nr = self.evententry.get('nodenr')
                if node_nr:
                    self.evententry['em'] = f'Node {node_nr}'
            elif 'ÜE-Ausgang' in event_key:
                self.evententry.pop('object')
                self.evententry['mg'] = 'intern'
                self.evententry['em'] = f'ÜE {obj}'
                self.evententry['typ'] = 'Übertragung'
        else:
            # Check if event id itself has a number at the end (for specific events)
            if isinstance(event, str):
                m = re.search(r'(\d+)$', event)
                if m:
                    num = m.group(1)
                    if 'Akustik' in event_key:
                        self.evententry['mg'] = 'intern'
                        self.evententry['em'] = f'AE {num}'
                        self.evententry['typ'] = 'Akustik'
                    elif 'Relais' in event_key:
                        self.evententry['mg'] = num
                    elif 'ÜE-Ausgang' in event_key:
                        self.evententry['mg'] = 'intern'
                        self.evententry['em'] = f'ÜE {num}'
                        self.evententry['typ'] = 'Übertragung'

    def next_stage(self, event):
        return getattr(self, DEVICE_EVENTS[event][2], self.reset_parser)
