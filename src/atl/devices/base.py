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
from ..gui.dialogs import LCD_ALLOW_NONE, LinkColumnsDialog


# all_chars = (chr(i) for i in range(sys.maxunicode))
# ctrl_chars = ''.join(c for c in all_chars if unicodedata.category(c) == 'Cc')
lst = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12]
lst.extend(range(14, 32))
lst.extend(range(127, 160))
ctrl_chars = ''.join(map(chr, lst))
control_char_re = re.compile('[%s]' % re.escape(ctrl_chars))


class BaseDevice:
    long_name = 'Base Device (unknown device)'
    short_name = 'BaseDevice'
    columns = None
    events = None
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

    def get_extra_items(self, gridxl):
        link_items = self.extra_info_items
        if not link_items:
            return {}
        free_col_idx = {i: (-1, '') for i in link_items.keys()}
        colidx = gridxl.col_idx
        headers = gridxl.get_headers(gridxl.get_default_page())
        for key in colidx:
            headers.pop(colidx[key][0], None)
        dlg = LinkColumnsDialog(
            self.parent,
            # wx.GetApp().AppDisplayName,
            info='Zuordnung weiterer Tabellenspalten möglich',
            headers=headers,
            colidx=free_col_idx,
            labels=link_items,
            flags=LCD_ALLOW_NONE
        )
        dlg.ShowModal()
        extra_items = dlg.get_header_values()
        extra_items.pop(-1, None)
        dlg.Destroy()
        return extra_items

    @logger.log_it_with_return
    def mg_em_from_entry(self, entry):
        if 'MG' in entry:
            mg = entry.get('MG', None)
            if mg and isinstance(mg, str):
                if mg.isdigit():
                    mg = int(mg)
            if 'EM' in entry:
                em = entry["EM"]
                if em and isinstance(em, str):
                    if em.isdigit():
                        em = int(em)
            else:
                em = None  # keine Meldernummer vorhanden
        else:
            mg = em = None
        return mg, em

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


class DeviceBase(CommonBase):
    def __str__(self):
        return 'Base Device'

    def __repr__(self):
        return 'Base Device'

    @logger.log_it
    def __init__(self, parent, event_queue, raw_queue, serial_queue, cmd_pipe):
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

    @logger.log_it
    def disable(self):
        logger.info('Disable Device')
        if self.device_menu:
            mb = self.parent.GetMenuBar()
            mn = mb.Remove(mb.GetMenuCount()-2)
            mn.Destroy()

    @logger.log_it
    def enable(self):
        logger.info('Enable Device')
        self.device_menu = self.get_device_menu()
        if self.device_menu:
            mb = self.parent.GetMenuBar()
            mb.Insert(
                pos=mb.GetMenuCount() - 1,
                menu=self.get_device_menu(),
                title='Anla&ge'
            )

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
    # def FillServiceFile(self, loglist, gridxl, dat1, dat2):
    #     self.parent.gui_StatusBar.start_pulse()
    #     self.parent.NewStatusText(u"Die Wartungs-Tabelle wird ausgefüllt...")
    #     found = {}
    #     dnf_mg = {}
    #     dnf_em = {}
    #     checked = 0
    #     logbook = loglist.GetObjects()
    #     gridxl.Freeze()
    #     self.parent.gui_StatusBar.set_gauge_range(len(logbook))
    #     gauge_size = 0
    #     for entry in logbook:
    #         gauge_size += 1
    #         self.parent.gui_StatusBar.set_gauge_value(gauge_size)
    #         if entry["Event"] in self.serviceFilter:
    #             mg, em = self.mg_em_from_entry(entry)
    #             if mg != None:
    #                 try:
    #                     rc = entry["Datum"].IsBetween(dat1, dat2)
    #                 except AssertionError:
    #                     rc = False
    #                 if rc:
    #                     checked += 1
    #                     try:
    #                         excel.set_checked(gridxl, mg, em, entry["Datum"])
    #                     except excel.XlMgNotFound as err:
    #                         if type(mg) == int:
    #                             ky = "%04d-%02d" % (err.MG, err.EM)
    #                         else:
    #                             ky = "%s-%s" % (err.MG, err.EM)
    #                         try:
    #                             dnf_mg[ky].append(entry)
    #                         except KeyError:
    #                             dnf_mg.update({ky: [entry, ]})
    #                     except excel.XlEmNotFound as err:
    #                         if type(mg) == int:
    #                             if err.EM:
    #                                 ky = "%s-%s" % (unicode(err.MG), unicode(err.EM))
    #                             else:
    #                                 ky = "%04d" % err.MG
    #                         else:
    #                             ky = "%s-%s" % (err.MG, err.EM)
    #                         try:
    #                             dnf_em[ky].append(entry)
    #                         except KeyError:
    #                             dnf_em.update({ky: [entry, ]})
    #                     else:
    #                         if type(mg) == int:
    #                             if em:
    #                                 ky = "%04d-%02d" % (mg, em)
    #                             else:
    #                                 ky = "%04d" % mg
    #                         else:
    #                             ky = "%s-%s" % (mg, em)
    #                         found.update({ky: None})
    #                         # else:
    #                         # print "-----------------------"
    #                         # print "nicht im Bereich"
    #                         # print 'dat1:',dat1
    #                         # print 'dat:', entry["Datum"]
    #                         # print 'dat2:',dat2
    #                         # else:
    #                         # print 'keine MG-EM.'
    #
    #     gridxl.Thaw()
    #     self.parent.gui_StatusBar.stop_pulse()
    #     dat = wx.DateTime()
    #     dat.SetToCurrent()
    #     daystr = dat.Format()  # '%d.%m.%Y')
    #
    #     dlg = wx.MessageDialog(self.parent, u"Prüfungsergebnis vom %s\n"
    #                                  u"-------------------------------\n"
    #                                  u"Meldungen bearbeitet: % 5d\n"
    #                                  u"Geprüfte Melder     : % 5d\n"
    #                                  u"eingetragene Melder : % 5d\n"
    #                                  u"nicht gefundene MG  : % 5d\n"
    #                                  u"nicht gefundene EM  : % 5d\n" %
    #                            (daystr, checked, len(found) + len(dnf_mg) + len(dnf_em),
    #                             len(found), len(dnf_mg), len(dnf_em)),
    #                            u"Wartungs-Tabelle ausfüllen beendet", wx.OK)
    #     dlg.ShowModal()
    #     dlg.Destroy()
    #
    #     notfound = dnf_mg
    #     notfound_keys = notfound.keys()
    #     for key in dnf_em:
    #         if key in notfound_keys:
    #             notfound[key].append(dnf_em[key])
    #         else:
    #             notfound.update({key: dnf_em[key]})
    #
    #     if len(notfound) > 0:
    #         keylst = notfound.keys()
    #         dlg = gui.ItemsPickerDialog(self.parent, u"Für die faulen :-)", u"Fehlende Melder in die Liste eintragen?", keylst,
    #                                 keylst)
    #         if dlg.ShowModal() == wx.ID_OK:
    #             selections = dlg.GetSelections()
    #             gauge_size = 0
    #             self.parent.gui_StatusBar.set_gauge_range(len(selections))
    #             self.parent.NewStatusText(u"Wartungstabelle ergänzen...")
    #
    #             gridxl.Freeze()
    #             extra_items = self.get_extra_items(gridxl)
    #             for key in selections:
    #                 gauge_size += 1
    #                 self.parent.gui_StatusBar.set_gauge_value(gauge_size)
    #                 entry = notfound[key][0]
    #                 mg, em = self.mg_em_from_entry(entry)
    #                 excel.add_and_set_checked(gridxl, mg, em, entry["Datum"],
    #                                        entry, extra_items)
    #                 for idx in range(1, len(notfound[key])):
    #                     entry = notfound[key][idx]
    #                     mg, em = self.mg_em_from_entry(entry)
    #                     try:
    #                         excel.set_checked(gridxl, mg, em, entry["Datum"])
    #                     except:
    #                         pass
    #             gridxl.Thaw()
    #             self.parent.gui_StatusBar.stop_pulse()
    #         dlg.Destroy()
    #     self.parent.NewStatusText("Fertig.")
    #
    def get_extra_items(self, gridxl):
        link_items = self.extra_info_items
        if not link_items:
            return {}
        free_col_idx = {i: (-1, '') for i in link_items.keys()}
        colidx = gridxl.col_idx
        headers = gridxl.get_headers(gridxl.get_default_page())
        for key in colidx:
            headers.pop(colidx[key][0], None)
        dlg = LinkColumnsDialog(
            self.parent,
            # wx.GetApp().AppDisplayName,
            info='Zuordnung weiterer Tabellenspalten möglich',
            headers=headers,
            colidx=free_col_idx,
            labels=link_items,
            flags=LCD_ALLOW_NONE
        )
        dlg.ShowModal()
        extra_items = dlg.get_header_values()
        extra_items.pop(-1, None)
        dlg.Destroy()
        return extra_items

    @logger.log_it_with_return
    def mg_em_from_entry(self, entry):
        if 'MG' in entry:
            mg = entry.get('MG', None)
            if mg and isinstance(mg, str):
                if mg.isdigit():
                    mg = int(mg)
            if 'EM' in entry:
                em = entry["EM"]
                if em and isinstance(em, str):
                    if em.isdigit():
                        em = int(em)
            else:
                em = None  # keine Meldernummer vorhanden
        else:
            mg = em = None
        return mg, em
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
