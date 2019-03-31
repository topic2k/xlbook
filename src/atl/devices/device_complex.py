# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import collections
import locale
import re
import wx

from ObjectListView import ColumnDefn

from .base_device import DeviceBase, ParserBase
from .. import logger


COLUMNS = (
    ColumnDefn(title='LogNr', valueGetter='LogNr', align='left', width=80, minimumWidth=40),
    ColumnDefn(title='Datum', valueGetter='Datum', align='center', width=80, minimumWidth=40, stringConverter='%x'),  # "%d.%m.%Y"),
    ColumnDefn(title='Uhrzeit', valueGetter='Uhrzeit', align='center', width=80, minimumWidth=40, stringConverter='%X'),
    ColumnDefn(title='Ereignis', valueGetter='Event', align='left', width=80, minimumWidth=40),
    ColumnDefn(title='AlarmTypNr', valueGetter='AlarmTypNr', align='center', width=80, minimumWidth=40),
    ColumnDefn(title='AlarmTyp', valueGetter='AlarmTyp', align='left', width=80, minimumWidth=40),
    ColumnDefn(title='Node', valueGetter='Node', align='left', width=80, minimumWidth=40),
    ColumnDefn(title='HWTyp', valueGetter='HWTyp', align='left', width=80, minimumWidth=40),
    ColumnDefn(title='Adr', valueGetter='Adr', align='left', width=80, minimumWidth=40),
    ColumnDefn(title='Ort', valueGetter='Ort', align='left', width=80, minimumWidth=40),
    ColumnDefn(title='Key', valueGetter='Key', align='left', width=80, minimumWidth=40),
    ColumnDefn(title='Bereich', valueGetter='Bereich', align='left', width=80, minimumWidth=40),
    ColumnDefn(title='Meldebereich', valueGetter='Meldebereich', align='left', width=80, minimumWidth=40),
)

PATTERN = (
    # re.compile(
    #     r"(?P<LogNr>[0-9]{4}) (?P<Uhrzeit>[0-9]{2}h[0-9]{2}) "
    #     r"(?P<Datum>[0-9]{2}.[0-9]{2}) (?P<Event>.{,16})(?P<Ort>.{,16})"
    # ),
    re.compile(
        r"^(?P<LogNr>[0-9]{4}) (?P<Uhrzeit>[0-9]{2}h[0-9]{2}) "
        r"(?P<Datum>[0-9]{2}.[0-9]{2}) (?P<Event>.+?)(?P<NR>[0-9]*?)\s*?$"
    ),
    re.compile(r"(?P<AlarmTypNr>.*): (?P<AlarmTyp>.*)"),
    re.compile(r"(?P<Event>.*)"),
    re.compile(r"\s*(?P<Node>.*?)\s*-(?P<HWTyp>(Mbus|MG|DK|Adr...))\s*(?P<Adr>\S*)\s*"),
    re.compile(r"(\s*Key\s*(?P<Key>.*))?(?(Key)|(?P<Ort>.*))"),
    re.compile(r"(\s*Bereich.?\s*(?P<Bereich>.*))?(?(Bereich)|(?P<Ort>.*))"),
    re.compile(
        r"(?P<LogNr>[0-9]{4}) (?P<Uhrzeit>[0-9]{2}h[0-9]{2}) "
        r"(?P<Datum>[0-9]{2}.[0-9]{2})\s*(?P<d1>MB)?(?(d1)\s*(?P<Meldebereich>\d*)\s*)"
        r"(?P<Event>.*?(?= Ber\.|$))(?P<Ber>\s*Ber\.)?(?(Ber)\s*(?P<Bereich>.*))"
    ),
)

DEVICE_EVENTS = {
    # 0: self.parse_line
    # 1: self.parsing_1 = Einzeiler
    # 2: self.parsing_2 = Zweizeiler
    # 3: self.parsing_4 = Dreizeiler
    # 4: self.parsing_7 = Fünfzeiler
    'Akku ok': ('Akkustörung aufgehoben', 2),
    'Akkustoerung': ('Akkustörung', 2),
    'Alarm': ('Alarm', 4),
    'Code entsperrt': ('Code entsperrt', 3),
    'Code geaendert': ('Code geändert', 3),
    'Code gesperrt': ('Code gesperrt', 3),
    'DK-Slave': ('DK-Slave', 4),
    'Einmannrevision': ('Einmannrevision', 4),
    'entsperrt': ('MB entsperrt', 3),
    'ext.scharf': ('ext.scharf', 3),
    'Fern ESP empf.': ('Fern ESP empf.', 1),
    'Fern PSP empf.': ('Fern PSP empf.', 1),
    'Fernbedien.  ein': ('Fernbedien.  ein', 1),
    'Fernbedien.  aus': ('Fernbedien.  aus', 1),
    'Gehtest ein': ('Gehtest ein', 1),
    'gesperrt': ('MB gesperrt', 3),
    'int.scharf': ('int.scharf', 3),
    'Klarmeldung': ('Klarmeldung', 0),
    'Netz ok': ('Netz ok', 2),
    'Netzstoerung': ('Netzstörung', 2),
    'Neustart': ('Neustart', 1),
    'Neustart Master': ('Neustart Master', 1),
    'Ruecksetzen': ('Rücksetzen', 3),
    'Sabo ruecksetzen': ('Sabotage zurückgesetzt', 3),
    'Schaltfunkt.': ('Schaltfunktion', 3),
    'Scharf-Versuch M': ('Scharf-Versuch', 4),
    'Service ein': ('Service ein', 3),
    'unbekannt': ('unbekannt (Einmannrevesion PC?)', 1),
    'unscharf': ('unscharf', 3),
}


class Common:
    def __str__(self):
        return 'Complex'

    def __repr__(self):
        return 'Telenot Complex 400(H)'


class Parser(Common, ParserBase):
    @logger.log_it
    def __init__(self, event_queue, cmd_pipe):
        ParserBase.__init__(self, event_queue, cmd_pipe)
        self.buffer = ''
        self.event = ''
        self.evententry = dict(raw_event=list())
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

    def reset_parser(self, dummy=None):
        """
        Set some defaults for parsing.
        Needs to be called on start and when a new event begins
        """
        self.event = ''
        self.evententry = dict(raw_event=list())
        self.more = False
        self.parse = self.parse_line

    @logger.log_it
    def parse_line(self, eventstring):
        """
        Parse a received line. Depending of the stage of parsing,
        the corresponding method will be called (stored in self.parse)
        """
        if eventstring and not self.more:
            logger.debug('parse_line: try pattern[0] ...')
            mtch = PATTERN[0].match(eventstring)  # Erste Zeile eines Ereignisses?
            if mtch:
                # self.evententry = {}
                self.evententry.update(mtch.groupdict())
                self.evententry['Uhrzeit'] = self.evententry['Uhrzeit'].replace('h', ':')
                self.event = mtch.group('Event').strip()
                try:
                    self.evententry['Event'] = DEVICE_EVENTS[self.event][0]
                    self.parse = self.next_stage[DEVICE_EVENTS[self.event][1]]
                    self.parse(eventstring)
                except KeyError:
                    # TODO: try Event + Nr
                    if self.event and 'LogNr' in self.evententry:
                        logger.debug('parse_line: try pattern[6] ...')
                        mtch2 = PATTERN[6].match(eventstring)
                        if mtch2:
                            self.evententry.update(mtch2.groupdict())
                            self.evententry['Uhrzeit'] = self.evententry['Uhrzeit'].replace('h', ':')
                            self.event = mtch2.group('Event').strip()
                            try:
                                self.evententry['Event'] = DEVICE_EVENTS[self.event][0]
                                self.parse = self.next_stage[DEVICE_EVENTS[self.event][1]]
                                self.parse(eventstring)
                            except KeyError:
                                self.parse = self.parsing_7
                                self.parse(eventstring)
                        else:
                            self.post_app_msg(f'Unbekannte Meldung (2) >>> {self.event} <<< {eventstring}')
                            self.parse = self.parsing_7
                            self.parse(eventstring)
                    else:
                        self.post_app_msg(f'Unbekannte Meldung (3) >>> {self.event} <<< {eventstring}')
                        self.more = True
            else:
                self.post_app_msg(f'Zeile 1: Pattern passt nicht >>>{eventstring}<<<')
        elif eventstring and self.more:
            # print "woider gehts:",eventstring
            # wenn weitere Zeilen folgen, diese auswerten und
            # gegebenenfalls self.more wieder auf True setzen bzw. lassen
            self.parse(eventstring)

    def parsing_1(self, eventstring):
        self.evententry['raw_event'].append(eventstring)
        self.post_event()

    def parsing_2(self, eventstring):
        self.evententry['raw_event'].append(eventstring)
        self.more = True
        self.parse = self.parsing_3

    def parsing_3(self, eventstring):
        mtch = PATTERN[4].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
        else:
            self.post_app_msg(f'parsing_3 >>> {eventstring}')
        self.evententry['raw_event'].append(eventstring)
        self.post_event()

    def parsing_4(self, eventstring):
        self.evententry['raw_event'].append(eventstring)
        self.parse = self.parsing_5
        self.more = True

    def parsing_5(self, eventstring):
        mtch = PATTERN[4].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
        else:
            self.post_app_msg(f'parsing_5 >>> {eventstring}')
        self.evententry['raw_event'].append(eventstring)
        self.parse = self.parsing_6

    def parsing_6(self, eventstring):
        try:
            t = self.evententry['Bereich']
        except KeyError:
            t = None
        logger.debug('parsing_6: try pattern[5] ...')
        mtch = PATTERN[5].match(eventstring)
        if mtch:
            tmp = mtch.groupdict()
            if tmp['Bereich'] is None:
                tmp['Bereich'] = t
            else:
                tmp['Bereich'] = tmp['Bereich'].strip('-')
            self.evententry.update(tmp)
        else:
            self.post_app_msg(f'parsing_6 >>> {eventstring}')
        self.evententry['raw_event'].append(eventstring)
        self.post_event()

    def parsing_7(self, eventstring):
        self.evententry['Meldebereich'] = self.evententry['Event']
        self.evententry['raw_event'].append(eventstring)
        self.more = True
        self.parse = self.parsing_8

    def parsing_8(self, eventstring):
        mtch = PATTERN[1].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
            self.parse = self.parsing_9
        else:
            self.evententry['Meldebereich'] += f' {eventstring}'
        self.evententry['raw_event'].append(eventstring)

    def parsing_9(self, eventstring):
        mtch = PATTERN[2].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
            self.event = mtch.group('Event').strip()
            try:
                self.evententry['Event'] = DEVICE_EVENTS[self.event][0]
            except KeyError:
                self.post_app_msg(f'parsing_9 >>> {eventstring}')
        self.evententry['raw_event'].append(eventstring)
        self.parse = self.parsing_10

    def parsing_10(self, eventstring):
        mtch = PATTERN[3].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
        self.evententry['raw_event'].append(eventstring)
        self.parse = self.parsing_11

    def parsing_11(self, eventstring):
        mtch = PATTERN[5].match(eventstring)
        if mtch:
            self.evententry.update(mtch.groupdict())
            if self.evententry['Bereich'] is not None:
                self.evententry['Bereich'] = self.evententry['Bereich'].strip('-')
        self.evententry['raw_event'].append(eventstring)
        self.post_event()

    def post_event(self):
        self.prepare_evententry()
        self.post_new_entry(self.evententry)
        self.reset_parser()

    # @logger.log_it
    # def prepare_evententry(self):


    @logger.log_it_with_return
    def next_stage(self, event):
        return getattr(self, DEVICE_EVENTS[event][2], self.reset_parser)


class Device(Common, DeviceBase):
    def post_init(self):
        # self.has_fill_service = True
        # self.has_reviewer_report = True
        # self.has_seriell_support = True
        # self.can_create_servicefile = True
        self.parser = Parser

        # Daten die aus dem Ereignisspeicher ausgelesen werden können
        # TODO: default Zuordnungen
        self.extra_info_items = collections.OrderedDict({
            # Spaltenkey: Bezeichnung
            "Ort": "Ort",
            "Bereich": "Bereich",
            "Meldebereich": "Meldebereich"
        })

        # Liste der Spalten
        self.columns = COLUMNS

        # self.loglistEventFilterColumn = 3

        # TODO: default_service_filter
        # self.default_service_filter = [
        #     'Alarm',
        #     'FEUER',
        #     'Test-Feuer',
        #     'THERMO-ALARM',
        #     'Voralarm abgeschalteter Melder',
        #     'VORALARM',
        # ]

        self.event_list = sorted(
            [v[0] for v in DEVICE_EVENTS.values()],
            key=locale.strxfrm
        )

    # def create_servicefile(self):
    #     xl = self.xlbook
    #     wildcard = "NF300-5000 Konfiguration (*.mdb)|*.mdb"
    #     dlg = wx.FileDialog(
    #         parent=None,
    #         message="NF-Konfigurationsdatei auswählen...",
    #         wildcard=wildcard,
    #         style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
    #     )
    #     if dlg.ShowModal() != wx.ID_OK:
    #         if xl.IsFrozen():
    #             xl.Thaw()
    #         return False
    #     database = dlg.GetPath()
    #     dlg.Destroy()
    # 
    #     xl.Freeze()
    #     sheets = self._db_get_elements(database)
    #     if not sheets or sheets == wx.ID_CANCEL:
    #         if xl.IsFrozen():
    #             xl.Thaw()
    #         return False
    #     elif sheets == wx.NOT_FOUND:
    #         dlg = wx.MessageDialog(
    #             parent=None,
    #             message='Die Datei enthält keine Anlagendaten '
    #                     'oder ist defekt.',
    #             caption='Fehler',
    #             style=wx.OK | wx.ICON_EXCLAMATION
    #         )
    #         dlg.ShowModal()
    #         if xl.IsFrozen():
    #             xl.Thaw()
    #         return False
    #     self.fill_servicefile_from_db(sheets)
    #     if xl.IsFrozen():
    #         xl.Thaw()
    #     return True
    # 
    # def fill_servicefile_from_db(self, sheets):
    #     xl = self.xlbook
    #     for label in sheets:
    #         sheet = sheets[label]
    #         xl.AddSheet(label, len(sheet[0]) + 1, 15)
    #         row = 1
    #         year = wx.DateTime.GetCurrentYear()
    #         xl.SetCellValueAs(0, 0, 'MG')
    #         xl.SetCellValueAs(0, 1, 'EM')
    #         xl.SetCellValueAs(0, 2, 'Untergruppe')
    #         xl.SetCellValueAs(0, 3, 'Typ')
    #         xl.SetCellValueAs(0, 4, 'Ring')
    #         xl.SetCellValueAs(0, 5, 'Adresse')
    #         xl.SetCellValueAs(0, 6, 'Gruppentext')
    #         xl.SetCellValueAs(0, 7, 'Meldertext')
    #         xl.SetCellValueAs(0, 8, '1.Q %d' % year)
    #         xl.SetCellValueAs(0, 9, '2.Q %d' % year)
    #         xl.SetCellValueAs(0, 10, '3.Q %d' % year)
    #         xl.SetCellValueAs(0, 11, '4.Q %d' % year)
    #         xl.SetColAlignment(0, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
    #         xl.SetColAlignment(1, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
    #         xl.SetColAlignment(2, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
    #         xl.SetColAlignment(3, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
    #         xl.SetColAlignment(4, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
    #         xl.SetColAlignment(5, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
    #         xl.SetColAlignment(8, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
    #         xl.SetColAlignment(9, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
    #         xl.SetColAlignment(10, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
    #         xl.SetColAlignment(11, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
    #         for item in sheet[0]:
    #             xl.SetCellValueAs(row, 0, item[0])  # MG
    #             xl.SetCellValueAs(row, 1, item[1])  # EM
    #             xl.SetCellValueAs(row, 2, item[2])  # Untergruppe
    #             xl.SetCellValueAs(row, 3, item[3])  # Typ
    #             xl.SetCellValueAs(row, 4, item[4])  # Ring
    #             xl.SetCellValueAs(row, 5, item[5])  # Adresse
    #             try:
    #                 xl.SetCellValueAs(row, 6, sheet[1][item[0]])  # Gruppentext
    #             except KeyError:
    #                 # kein Gruppentext
    #                 pass
    #             try:
    #                 xl.SetCellValueAs(row, 7, item[6])  # Meldertext
    #             except KeyError:
    #                 # kein Meldertext
    #                 pass
    #             row += 1
    #         xl.AutoSizeColumns()
    # 
    # def prepare_for_loglist(self, item):
    #     if 'Datum' in item:
    #         item['Datum'] = self.datestring_to_wx_date(item['Datum'])
    #     if 'Uhrzeit' in item:
    #         item['Uhrzeit'] = self.timestring_to_wx_date(item['Uhrzeit'])
    #     return item
    # 
    # @staticmethod
    # def _db_panel_multiple_choice_dialog(conn, panel_headers):
    #     tbl_net_settings = conn.cursor()
    #     panels = []
    #     for panel in panel_headers:
    #         sql = 'SELECT StationName, Address FROM ' \
    #               'tblNetworkSetting WHERE PanelId=%d AND ' \
    #               'NetworkType=%d' % (panel.PanelId, panel.NetworkType)
    #         tbl_net_settings.execute(sql)
    #         net_settings = tbl_net_settings.fetchall()
    #         if tbl_net_settings.rowcount > 1 and panel.NetworkType == 1:
    #             sql = 'SELECT StationName, Address FROM tblNetworkSetting ' \
    #                   'WHERE PanelId=%d AND NetworkType=%d ' \
    #                   'AND Address=0' % (panel.PanelId, panel.NetworkType)
    #             tbl_net_settings.execute(sql)
    #             net_settings = tbl_net_settings.fetchall()
    #         if tbl_net_settings.rowcount > 0:
    #             nwname = net_settings[0].StationName
    #             nwaddress = str(net_settings[0].Address)
    #         else:
    #             nwname = nwaddress = ''
    # 
    #         panels.append({
    #             'PanelId': panel.PanelId,
    #             'Bezeichnung': panel.Description,
    #             'NetworkType': panel.NetworkType,
    #             'Netzwerk-Typ': NETWORK_TYPES[panel.NetworkType],
    #             'UseNetworkZones': bool(panel.UseNetworkZones),
    #             'Bezeichnung im Netzwerk': nwname,
    #             'Adresse': nwaddress,
    #         })
    #     tbl_net_settings.close()
    # 
    #     columns = [
    #         ['Bezeichnung', ULC_FORMAT_LEFT],
    #         ['Netzwerk-Typ', ULC_FORMAT_LEFT],
    #         ['Bezeichnung im Netzwerk', ULC_FORMAT_LEFT],
    #         ['Adresse', ULC_FORMAT_CENTER],
    #         ['PanelId', ULC_FORMAT_CENTER],
    #     ]
    #     dlg = PanelsDialog(
    #         None,
    #         columns,
    #         panels,
    #         title='ATLogger',
    #         message='In der Datenbank sind mehrere Anlagen vorhanden.'
    #                 '\nWählen sie eine oder mehrere aus.'
    #     )
    #     rc = dlg.ShowModal()
    #     if rc == wx.ID_OK:
    #         return dlg.get_checked(), dlg.get_value()
    #     else:
    #         return wx.ID_CANCEL, False
    # 
    # @staticmethod
    # def timestring_to_wx_date(timestr):
    #     t = wx.DateTime()
    #     try:
    #         t.ParseTime(timestr)
    #     except TypeError:
    #         pass
    #     return t
    # 
    # def datestring_to_wx_date(self, datestr):
    #     try:
    #         d, m, y = datestr.split('-')
    #     except (KeyError, ValueError):
    #         return wx.DateTime()
    #     else:
    #         y = int(y)
    #         cy = wx.DateTime.GetCurrentYear()
    #         cy2 = int(str(cy)[2:4])
    #         if y > cy2:
    #             y += 1900
    #         else:
    #             y += 2000
    #         return wx.DateTime.FromDMY(int(d), self.monthnames.index(m), y)


# ###  OLD CODE  ###

class DeviceOld:
    def __str__(self):
        return 'Complex 400'

    def __repr__(self):
        return 'Complex 400'

    def __init__(self, parent):
        super(DeviceOld, self).__init__(parent)

        self.has_fill_service = True
        self.has_reviewer_report = True
        self.has_seriell_support = True

        self.loglistEventFilterColumn = 3
