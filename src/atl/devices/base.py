# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import locale
import os
import re

import wx

from .. import logger


# all_chars = (chr(i) for i in range(sys.maxunicode))
# ctrl_chars = ''.join(c for c in all_chars if unicodedata.category(c) == 'Cc')
lst = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12]
lst.extend(range(14, 32))
lst.extend(range(127, 160))
ctrl_chars = ''.join(map(chr, lst))
control_char_re = re.compile('[%s]' % re.escape(ctrl_chars))


def isnumeric(s):
    """ returns True if string s is numeric """
    return all(c in "0123456789.+-" for c in s) and any(c in "0123456789" for c in s)


class BaseDevice:
    long_name = 'Base Device (unknown device)'
    short_name = 'BaseDevice'
    columns = None
    events = None
    extra_info_items = dict(
        # key in event dict = label in UI
    )
    codepage = 'cp850'
    openlog_codepage = ('utf-8', 'latin_1', 'cp850', 'cp1252', 'utf16')
    relativ_to_date = wx.Now()
    column_for_event_filter = 0
    wildcard = "Alle Dateien (*.*)|*.*"

    def __init__(self, serial_queue, raw_queue, config):
        super().__init__()
        self.config = config
        self.serial_queue = serial_queue
        self.raw_queue = raw_queue

    def __str__(self):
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
        relativ_to_date = wx.DateTime().FromTimeT(stat.st_mtime)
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
    def mg_em_from_entry(entry):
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
        prev_mg, _ = self.mg_em_from_entry(dict(MG=prev_row_mg, EM=prev_row_em))
        this_mg, _ = self.mg_em_from_entry(dict(MG=this_row_mg, EM=this_row_em))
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

    def create_servicefile(self, gui_xlbook):
        return False

    def create_mg_list(self, gui_xlbook):
        return False

    def create_statistic(self, gui_xlbook):
        return False


class CommonBase:
    @logger.log_it
    def __init__(self, cmd_pipe, event_queue):
        self.event_queue = event_queue
        self.cmd_pipe = cmd_pipe
        self.codepage = 'cp850'

    @staticmethod
    def remove_control_chars(text):
        # print(type(text), repr(text))
        if text.startswith('\ufeff'):
            text = text[1:]
        # text = text.replace('\x05', '')
        # text = text.replace('\x1ba', '')
        # text = text.replace('\x1b`', '')
        return control_char_re.sub('', text)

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
            line = item.strip()
            if line:
                self.parse_line(line)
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


    @staticmethod
    def show_error():
        dlg = wx.MessageDialog(
            parent=None,
            message='Fehler beim lesen der Datei.',
            caption='Fehler',
            style=wx.OK | wx.ICON_ERROR
        )
        rc = dlg.ShowModal()
        dlg.Destroy()
        return rc

    # def create_service_file(self):
    #     raise NotImplementedError
    #
    #
    # def ReviewerReport(self, gridxl, dat1, logbook):
    #     self.parent.gui_StatusBar.start_pulse()
    #     self.parent.NewStatusText(u"Der Prüfbericht wird erstellt...")
    #     gridxl.Freeze()
    #     self.parent.gui_StatusBar.set_gauge_range(len(logbook))
    #     gauge_size = 0
    #     check_list = OrderedDict()
    #     for entry in logbook:
    #         gauge_size += 1
    #         self.parent.gui_StatusBar.set_gauge_value(gauge_size)
    #         if entry["Event"] in self.serviceFilter:
    #             dat = entry["Datum"]
    #             if dat.IsSameDate(dat1):
    #                 mg, em = self.mg_em_from_entry(entry)
    #                 mg = str(mg)
    #                 em = str(em)
    #                 key = mg + '-' + em
    #                 if key in check_list:
    #                     # cnt = check_list[key]['count'] + 1
    #                     # first = check_list[key]['first']
    #                     check_list.update({
    #                         key: {
    #                             'mg': mg,  # entry['MG'],
    #                             'em': em,  # entry['EM'],
    #                             'type': entry["Typ"] if 'Typ' in entry else '',
    #                             'count': check_list[key]['count'] + 1,  # cnt,
    #                             'first': check_list[key]['first'],  # first,
    #                             'last': entry["Uhrzeit"].FormatTime(),
    #                             'mgtext': entry["MGText"] if 'MGText' in entry else '',
    #                             'emtext': entry["EMText"] if 'EMText' in entry else '',
    #                         }
    #                     })
    #                 else:
    #                     check_list.update({
    #                         key: {
    #                             'mg': mg,  # entry['MG'],
    #                             'em': em,  # entry['EM'],
    #                             'type': entry["Typ"] if 'Typ' in entry else '',
    #                             'count': 1,
    #                             'first': entry["Uhrzeit"].FormatTime(),
    #                             'last': '',
    #                             'mgtext': entry["MGText"] if 'MGText' in entry else '',
    #                             'emtext': entry["EMText"] if 'EMText' in entry else '',
    #                         }
    #                     })
    #     gridxl.add_sheet(u'Prüfbericht ' + dat1.Format("%d.%m.%Y"), 0, 8)
    #     gridxl.SetDefaultCellAlignment(wx.ALIGN_CENTER_HORIZONTAL, wx.ALIGN_CENTER_VERTICAL)
    #     excel.write_row(gridxl, 0, ['Meldergruppe', 'Melder', 'Typ', u'erste Auslösung',
    #                                u'letzte Auslösung', u'Anzahl Auslösungen', u'Gruppentext', u'Meldertext'])
    #     for row, item in enumerate(check_list.itervalues()):
    #         line = [
    #             item['mg'],
    #             item['em'],
    #             item['type'],
    #             item['first'],
    #             item['last'],
    #             str(item['count']),
    #             item['mgtext'],
    #             item['emtext']
    #         ]
    #         excel.write_row(gridxl, row + 1, line)
    #     gridxl.AutoSizeColumns()
    #
    #     gridxl.Thaw()
    #     self.parent.gui_StatusBar.stop_pulse()
    #     self.parent.NewStatusText("Fertig.")
    #     dlg = wx.MessageDialog(
    #         self.parent, u"Prüfliste vom %s wurde erstellt.\n"
    #               u"Geprüfte Melder     : % 5d\n" %
    #         (str(dat1)[0:10], len(check_list)),
    #         u"Fertig",
    #         wx.OK
    #     )
    #     dlg.ShowModal()
    #     dlg.Destroy()

    def get_options_panel(self, parent, config=None):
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
