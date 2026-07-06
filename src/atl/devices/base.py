# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import locale
import os
import re
import sys
from multiprocessing import Queue
from typing import Tuple

import wx
from xlbook import Book

from .. import logger
from ..config import Config

# import sys
# import unicodedata
# it's to SLOOOOW
# all_chars = tuple(chr(i) for i in range(sys.maxunicode))
# remove_category = ['Cc', 'Cf', 'Cs', 'Co', 'Cn']
# ctrl_chars = ''.join(c for c in all_chars if unicodedata.category(c) in remove_category)

lst = list(range(13))
lst.extend(range(14, 32))
lst.extend(range(127, 160))
lst.extend([96, 65279])
ctrl_chars = ''.join(map(chr, lst))
translation_map = str.maketrans('', '', ctrl_chars)
control_char_re = re.compile('[%s]' % re.escape(ctrl_chars))


def isnumeric(s):
    """ returns True if string s is numeric """
    return all(c in "0123456789.+-" for c in s) and any(c in "0123456789" for c in s)


class BaseDevice:
    long_name: str = 'Base Device (unknown device)'
    short_name: str = 'BaseDevice'
    columns = None
    events = None
    extra_info_items: dict = dict(
        # key in event dict = label in UI
    )
    codepage = 'cp850'
    # Codepage für die serielle Verbindung. Fällt auf `codepage` zurück, wenn None.
    # Manche Zentralen (z.B. Esser IQ8) liefern seriell eine andere Kodierung
    # (CP850/DOS) als beim Datei-Export (CP1252).
    serial_codepage = None
    openlog_codepage = ('utf-8', 'latin_1', 'cp850', 'cp1252', 'utf16')
    relativ_to_date = wx.DateTime().Now()
    column_for_event_filter = 0
    # Per Device überschreiben, um die Wartungstabellen-Auswahl beim Erststart vorzubelegen.
    default_service_filter = None
    wildcard = "Alle Dateien (*.*)|*.*"
    _can_fill_service: bool = False
    _can_create_mg_list: bool = False
    _can_create_reviewer_report: bool = False
    _can_create_statistic: bool = False
    _can_read_serial: bool = False

    def __init__(self, serial_queue: Queue, raw_queue: Queue, config: Config) -> None:
        super().__init__()
        self.config: Config = config
        self.serial_queue: Queue = serial_queue
        self.raw_queue: Queue = raw_queue

    def __str__(self) -> str:
        return self.long_name

    @property
    def active(self):
        return self.long_name

    @staticmethod
    def get_device_menu():
        return None

    @staticmethod
    def get_new_sheet_popup(popup_menu):
        """
        Add device specific menu items for new sheet popup.
        """
        return []

    def get_wildcard(self) -> str:
        return self.wildcard

    def get_columns(self):
        return self.columns

    def get_list_of_events(self):
        return sorted(dict.fromkeys(self.events[evt][0] for evt in self.events), key=locale.strxfrm)

    def get_column_for_event_filter(self) -> int:
        return self.column_for_event_filter

    def get_options_panel(self, parent, config):
        """ Liefert ein wx.Panel() mit zusätzlichen Einstellungen für eine Anlage. """
        pnl = OptionsPanel(parent, config)
        return pnl

    def decode_text(self, text):
        try:
            return text.decode(self.codepage)
        except UnicodeDecodeError:
            logger.warning(f'Decodierfehler: {repr(text)}')
            return repr(text)
        except AttributeError:
            return text

    @staticmethod
    def prepare_for_loglist(item: dict) -> dict:
        """
        Convert date and time for current locale.

        :param item: Dictionary of elements of the event
        :type item: dict

        :return:  Dictionary of elements of the event with date/time converted
        :rtype: dict
        """
        return item

    @logger.log_it_with_return
    def get_file_info(self, filename: str) -> Tuple[wx.DateTime, int]:
        """
        Wird aufgerufen bevor ein Ereignisspeicher aus einer Datei
        geladen wird. Z.b. um das Jahr zu ermitteln, in dem die Datei
        gespeichert wurde und damit das Jahr für die Ereignisse festzulegen.

        :return: wx.DateTime, int
        :rtype: wx.DateTime, int
        :type filename: str
        """

        # get self.relativ_to_date from file (or eventually from User?)
        # self.relativ_to_date = wx.DateTimeFromTimeT(os.path.getctime(fname))
        stat = os.stat(filename)
        relativ_to_date = wx.DateTime().FromTimeT(round(stat.st_mtime))
        logger.debug(f'relativ_to_date: {repr(relativ_to_date)}')
        size = stat.st_size
        return relativ_to_date, size

    @logger.log_it
    def open_logfile(self, logfile):
        import threading

        if self.parent:
            wx.CallAfter(self.parent.set_timed_status_text, f'Lade Datei: {os.path.basename(logfile)}')

        def _thread_target():
            relativ_to_date, _ = self.get_file_info(logfile)
            self.relativ_to_date = relativ_to_date
            bffr = []
            for cp in self.openlog_codepage:
                try:
                    with open(logfile, 'rt', encoding=cp) as fh:
                        bffr = fh.readlines()
                        if bffr:
                            logger.debug(f'open_logfile: Codepage {cp!r} erfolgreich für {os.path.basename(logfile)!r}')
                            break
                        elif os.path.getsize(logfile) == 0:
                            break
                except (UnicodeError, UnicodeDecodeError):
                    bffr = []
                    continue
            if not bffr:
                logger.warning(f'Datei ist leer: {logfile}')
                if self.parent:
                    wx.CallAfter(self.parent.set_timed_status_text, f'Datei ist leer: {os.path.basename(logfile)}')
            
            self.serial_queue.put(bffr)
            self.raw_queue.put(bffr)
            if self.parent:
                wx.CallAfter(self.parent.set_timed_status_text, f'Datei geladen: {os.path.basename(logfile)}')
        
        thread = threading.Thread(target=_thread_target, daemon=True)
        thread.start()

    def get_extra_items(self):
        return self.extra_info_items

    @staticmethod
    def get_mg_em_from_entry(entry):
        if 'event' in entry:
            mg = entry.get('MG', None)
            if mg and isinstance(mg, str):
                if isnumeric(mg):
                    mg = int(float(mg))
            em = entry.get('em', None)
            if em and isinstance(em, str):
                if isnumeric(em):
                    em = int(float(em))
        else:
            mg = em = None
        return mg, em

    def is_same_group(self, prev_row_mg, prev_row_em, this_row_mg, this_row_em) -> bool:
        def _normalize(val):
            if isinstance(val, str) and isnumeric(val):
                return int(float(val))
            return val
        return _normalize(prev_row_mg) == _normalize(this_row_mg)

    @staticmethod
    def timestring_to_wx_date(timestr):
        t = wx.DateTime()
        if not timestr:
            return t
        try:
            t.ParseTime(str(timestr))
        except (TypeError, ValueError, wx.wxAssertionError):
            pass
        return t

    @staticmethod
    def datestring_to_wx_date(datestr):
        t = wx.DateTime()
        if not datestr:
            return t
        try:
            res = t.ParseDate(str(datestr))
            if res == -1:
                # Fallback für andere Formate
                try:
                    t = wx.DateTime(str(datestr))
                except (TypeError, ValueError, wx.wxAssertionError):
                    t = wx.DateTime()
        except (TypeError, ValueError, wx.wxAssertionError):
            t = wx.DateTime()
        return t

    def create_mg_list(self, gui_xlbook: Book):
        return False

    def create_servicefile(self, gui_xlbook: Book):
        return False

    def create_statistic(self, gui_xlbook: Book):
        return False

    def compare_servicefiles(self, gui_xlbook: Book):
        return False

    def can_fill_service(self) -> bool:
        return self._can_fill_service

    def can_create_mg_list(self) -> bool:
        return self._can_create_mg_list

    def can_create_reviewer_report(self) -> bool:
        return self._can_create_reviewer_report

    def can_create_statistic(self) -> bool:
        return self._can_create_statistic

    def can_read_serial(self) -> bool:
        return self._can_read_serial


class CommonBase:
    # @logger.log_it
    def __init__(self, cmd_pipe, event_queue):
        self.event_queue = event_queue
        self.cmd_pipe = cmd_pipe
        self.codepage = 'cp850'

    @staticmethod
    def remove_control_chars(text: str):
        if text.startswith('a`'):
            text = text.replace('a`', '')
        return text.translate(translation_map)
        # return control_char_re.sub('', text)

    def decode_text(self, text):
        try:
            return text.decode(self.codepage)
        except UnicodeDecodeError:
            self.post_app_msg(f'Decodierfehler: {repr(text)}')
            return repr(text)
        except AttributeError:
            return text

    # @logger.log_it
    def post_app_msg(self, app_msg, reset_parser=True):
        if self.cmd_pipe:
            self.cmd_pipe.send(('on_app_message', app_msg))
        if reset_parser:
            self.reset_parser()

    # @logger.log_it
    def reset_parser(self):
        pass


class ParserBase(CommonBase):
    _missing_events = None
    # @logger.log_it
    def __init__(self, mcp_cmd_pipe, event_queue):
        super().__init__(mcp_cmd_pipe, event_queue)
        self.event_queue = event_queue
        self.evententry = dict()
        self.parse = None
        self._cache = []
        self._ntfy_config = None
        self._synochat_config = None

    def set_ntfy_config(self, config) -> None:
        """Übergibt die ATLogger-Config für ntfy-Benachrichtigungen."""
        self._ntfy_config = config

    def set_synochat_config(self, config) -> None:
        """Übergibt die ATLogger-Config für Synology Chat-Benachrichtigungen."""
        self._synochat_config = config

    def post_init(self, cmd_pipe, event_queue):
        pass

    def parse_list(self, eventlist, total=None, start_index=0):
        """ This will be called by the parser process for a list of events. """
        self.process_iterable(eventlist, self.parse_line, total=total, start_index=start_index)

    def process_iterable(self, iterable, callback, total=None, start_index=0, stop_at_end=True):
        """ Processes an iterable in chunks, updating progress and flushing cache. """
        self._cache = []
        original_post = self.post_new_entry
        self.post_new_entry = self._internal_cache_post

        if total is None:
            try:
                total = len(iterable)
            except (TypeError, AttributeError):
                total = 0
        
        if self.cmd_pipe:
            self.cmd_pipe.send('start_gauge')

        completed = False
        try:
            for item in iterable:
                callback(item)
            completed = True
        finally:
            self.post_new_entry = original_post
            try:
                # Ermöglicht Parsern, ein begonnenes, aber nicht abgeschlossenes
                # Ereignis am Ende des Inputs noch zu finalisieren (z. B. bei
                # Einzeilern mit bereits vollständigen Informationen wie
                # „ext.scharf Ber.1“).
                try:
                    finalize = getattr(self, 'finalize_pending', None)
                    if completed and callable(finalize):
                        finalize()
                except Exception:
                    # Finalisierung ist optional – Fehler hier dürfen den Flush nicht verhindern.
                    pass
                if completed and self._cache:
                    self.post_new_entry(self._cache)
            finally:
                self._cache = []
                if stop_at_end and self.cmd_pipe:
                    self.cmd_pipe.send('stop_gauge')

    def _internal_cache_post(self, new_entry):
        self._cache.append(new_entry)

    @staticmethod
    def _normalize_event_name(event_name):
        if not event_name:
            return ''
        event_name = event_name.replace('Ö', 'O').replace('Ü', 'U').replace('Ä', 'A')
        event_name = event_name.replace('ö', 'o').replace('ü', 'u').replace('ä', 'a')
        event_name = event_name.replace('ß', 'ss').replace('ẞ', 'SS')
        return ''.join(c for c in event_name if c.isalnum()).upper()

    @classmethod
    def _load_missing_events(cls):
        if '_missing_events' in cls.__dict__ and cls._missing_events is not None:
            return

        cls._missing_events = set()
        report_file = None
        for parser_cls in cls.__mro__:
            module = sys.modules.get(parser_cls.__module__)
            module_file = getattr(module, '__file__', None)
            if not module_file:
                continue
            candidate = os.path.join(os.path.dirname(module_file), 'event_coverage_report.txt')
            if os.path.exists(candidate):
                report_file = candidate
                break

        if report_file is None:
            return

        try:
            with open(report_file, 'r', encoding='utf-8') as f:
                for line in f:
                    parts = [part.strip() for part in line.split('|')]
                    if len(parts) >= 2 and parts[1] == 'Fehlt':
                        cls._missing_events.add(cls._normalize_event_name(parts[0]))
        except Exception as e:
            logger.error(f"Fehler beim Laden von event_coverage_report.txt: {e}")

    def _get_event_coverage_realdaten(self):
        raw_lines = getattr(self, 'raw_lines', None)
        if raw_lines:
            return '\n'.join(str(line) for line in raw_lines if str(line).strip()).strip()

        lines = []
        for attr in ('zeile1', 'zeile2'):
            line = getattr(self, attr, None)
            if line:
                lines.append(str(line))
        return '\n'.join(lines).strip()

    def check_and_notify_missing_event_coverage(self, entry=None):
        if 'check_and_notify_missing_event' in type(self).__dict__:
            return

        self._load_missing_events()
        if not self._missing_events:
            return

        entries = entry if isinstance(entry, list) else [entry]
        realdaten = self._get_event_coverage_realdaten()

        for item in entries:
            if not isinstance(item, dict):
                continue

            event_name = (
                    item.get('event_key')
                    or item.get('event')
                    or item.get('valueevent')
                    or item.get('ereignis')
                    or item.get('meldungsart')
            )
            if not event_name:
                continue

            norm_key = self._normalize_event_name(str(event_name))
            if norm_key not in self._missing_events:
                continue

            msg = (
                f"HINWEIS: Ungetestetes Ereignis '{event_name}' aufgetreten.\n"
                f"Bitte senden Sie folgende Daten an den Entwickler (Hilfe-Menu -> Support-Email):\n"
                f"Ereignis-Bezeichnung: {event_name}\n"
                f"Realdaten:\n{realdaten}\n"
            )
            self.post_app_msg(msg, reset_parser=False)

    def parse_line(self, eventstring):
        """ This will be called by the parser process for single events. """
        return

    # @logger.log_it
    def post_new_entry(self, new_entry):
        from .. import logger
        logger.get_logger().info(f"ParserBase: post_new_entry({repr(new_entry)})")
        self.check_and_notify_missing_event_coverage(new_entry)
        self.event_queue.put(new_entry)
        if self._ntfy_config is not None:
            entries = new_entry if isinstance(new_entry, list) else [new_entry]
            try:
                from ..ntfy import notify_event
                for entry in entries:
                    if isinstance(entry, dict):
                        notify_event(self._ntfy_config, entry)
            except Exception as e:
                logger.warning(f'ntfy: Fehler in post_new_entry: {e}')
        if self._synochat_config is not None:
            entries = new_entry if isinstance(new_entry, list) else [new_entry]
            try:
                from ..synochat import notify_event as synochat_notify_event
                for entry in entries:
                    if isinstance(entry, dict):
                        synochat_notify_event(self._synochat_config, entry)
            except Exception as e:
                logger.warning(f'synochat: Fehler in post_new_entry: {e}')

    # @logger.log_it
    def prepare_evententry(self):
        # Felder auf leere Strings setzen, wenn None
        for k, v in self.evententry.items():
            if v is None:
                self.evententry[k] = ''

        # Uhrzeit nach Bedarf normalisieren
        ut = self.evententry.get('uhrzeit')
        if isinstance(ut, str) and len(ut) == 5 and ut[2] == 'h' and ut[:2].isdigit() and ut[3:].isdigit():
            # „11h36“ -> „11:36“ (Tests erwarten ohne Sekunden)
            self.evententry['uhrzeit'] = f"{ut[:2]}:{ut[3:]}"

    def clear_log(self):
        pass


class OptionsPanel(wx.Panel):
    def __init__(self, parent, config):
        super().__init__(parent)

        self.config = config
        lbl = wx.StaticText(
            parent=self,
            label='Keine zusätzlichen Einstellungen vorhanden.'
        )
        szr = wx.BoxSizer()
        szr.Add(lbl, 0, wx.ALL, 15)
        self.SetSizer(szr)

    @staticmethod
    def get_config() -> dict:
        return dict()
