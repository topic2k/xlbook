# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2023 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2023 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import locale
import os
import re
from multiprocessing import Queue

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
    openlog_codepage = ('utf-8', 'latin_1', 'cp850', 'cp1252', 'utf16')
    relativ_to_date = wx.DateTime().Now()
    column_for_event_filter = 0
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
        return sorted([self.events[evt][0] for evt in self.events], key=locale.strxfrm)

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
            # self.post_app_msg(f'Decodierfehler: {repr(text)}')
            print(f'Decodierfehler: {repr(text)}')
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
    def get_file_info(self, filename: str) -> (wx.DateTime, int):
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
        logger.info(f'relativ_to_date: {repr(relativ_to_date)}')
        size = stat.st_size
        return relativ_to_date, size

    @logger.log_it
    def open_logfile(self, logfile):
        relativ_to_date, _ = self.get_file_info(logfile)
        self.relativ_to_date = relativ_to_date
        bffr = ''
        for cp in self.openlog_codepage:
            try:
                fh = open(logfile, 'rt', encoding=cp, buffering=1)
                bffr = fh.readlines()
                fh.close()
            except (UnicodeError, UnicodeDecodeError):
                continue
            else:
                break
        if not bffr:
            raise BufferError

        self.serial_queue.put_nowait(bffr)
        self.raw_queue.put_nowait(bffr)

    def get_extra_items(self):
        return self.extra_info_items

    @staticmethod
    def get_mg_em_from_entry(entry):
        if 'MG' in entry:
            mg = entry.get('MG', None)
            if mg and isinstance(mg, str):
                if isnumeric(mg):
                    mg = int(float(mg))
            if 'EM' in entry:
                em = entry["EM"]
                if em and isinstance(em, str):
                    if isnumeric(em):
                        em = int(float(em))
            else:
                em = None  # keine Meldernummer vorhanden
        else:
            mg = em = None
        return mg, em

    def is_same_group(self, prev_row_mg, prev_row_em, this_row_mg, this_row_em) -> bool:
        prev_mg, _ = self.get_mg_em_from_entry(dict(MG=prev_row_mg, EM=prev_row_em))
        this_mg, _ = self.get_mg_em_from_entry(dict(MG=this_row_mg, EM=this_row_em))
        result = prev_mg == this_mg
        return result

    @staticmethod
    def timestring_to_wx_date(timestr):
        t = wx.DateTime()
        try:
            t.ParseTime(timestr)
        except TypeError:
            pass
        return t

    @staticmethod
    def datestring_to_wx_date(datestr):
        t = wx.DateTime()
        try:
            t.ParseDate(datestr)
        except TypeError:
            pass
        return t

    def create_mg_list(self, gui_xlbook: Book):
        return False

    def create_servicefile(self, gui_xlbook: Book):
        return False

    def create_statistic(self, gui_xlbook: Book):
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
    @logger.log_it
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

    @logger.log_it
    def post_app_msg(self, app_msg):
        self.cmd_pipe.send(('on_app_message', app_msg))
        self.reset_parser()

    @logger.log_it
    def reset_parser(self):
        pass


class ParserBase(CommonBase):
    @logger.log_it
    def __init__(self, mcp_cmd_pipe, event_queue):
        super().__init__(mcp_cmd_pipe, event_queue)
        self.event_queue = event_queue
        self.evententry = dict()
        self.parse = None
        self._cache = []
        self.use_cache = False

    def post_init(self, cmd_pipe, event_queue):
        pass

    def parse_list(self, eventlist):
        """ This will be called by the parser process for a list of events. """
        self._cache = []
        self.use_cache = True
        for item in eventlist:
            # TODO: worker pool ?
            self.parse_line(item)
        self.use_cache = False
        self.post_new_entry(self._cache)
        self._cache = []

    def parse_line(self, eventstring):
        """ This will be called by the parser process for single events. """
        return

    @logger.log_it
    def post_new_entry(self, new_entry):
        if self.use_cache:
            self._cache.append(new_entry)
        else:
            self.event_queue.put_nowait(new_entry)

    @logger.log_it
    def prepare_evententry(self):
        for k, v in self.evententry.items():
            if v is None:
                self.evententry[k] = ''


class OldDeviceBase(CommonBase):
    def __str__(self):
        return 'Base Device'

    def __repr__(self):
        return 'Base Device'

    @logger.log_it
    def __init__(self, parent, event_queue, cmd_pipe):
        super().__init__(cmd_pipe, event_queue)

        self.parent = parent
        self.toplevel = parent.GetTopLevelParent()
        self.cmd_pipe = cmd_pipe
        self.device_menu = None
        self.relativ_to_date = wx.DateTime().Today()
        self.options_panel = OptionsPanel
        self.has_fill_service = False
        self.has_seriell_support = False
        self.has_reviewer_report = False
        self.can_create_servicefile = False
        self.can_get_elements = False

        # Spalten die mit Daten aus dem Ereignisspeicher gefüllt werden können
        self.extra_info_items = {}


    def get_options_panel(self, parent, config=None):
        """ Liefert ein wx.Panel() mit zusätzlichen Einstellungen für eine Anlage. """
        return self.options_panel(parent, config)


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
