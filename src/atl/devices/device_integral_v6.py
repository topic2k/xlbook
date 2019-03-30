# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import logging
import re

import wx

from ObjectListView import ColumnDefn
from .base_device import DeviceBase, ParserBase


logger = logging.getLogger(__name__)
logger.debug('import %s' % __file__)


class Common:
    def __str__(self):
        return 'Integral (ServiceAssistant v6 XML)'

    def __repr__(self):
        return 'Integral (ServiceAssistant v6 XML)'

    columns = [
        ColumnDefn(title=u'LogNr', valueGetter='msgnr', align='left', width=80, minimumWidth=40),
        ColumnDefn(title=u'Wochentag', valueGetter='Wochentag', align='left', width=80, minimumWidth=40),
        ColumnDefn(title=u'Datum', valueGetter='Datum', align='left', width=80, minimumWidth=40, stringConverter="%d.%m.%Y"),
        ColumnDefn(title=u'Uhrzeit', valueGetter='Uhrzeit', align='left', width=80, minimumWidth=40, stringConverter="%X"),
        ColumnDefn(title=u'Element', valueGetter='Element', align='left', width=160, minimumWidth=40),
        ColumnDefn(title=u'Ereignis', valueGetter='Event', align='left', width=120, minimumWidth=40),
        ColumnDefn(title=u'Sub-Ereignis', valueGetter='substate', align='left', width=130, minimumWidth=40),
        ColumnDefn(title=u'Gruppe', valueGetter='MG', align='left', width=80, minimumWidth=40),
        ColumnDefn(title=u'Melder', valueGetter='EM', align='left', width=80, minimumWidth=40),
        # ColumnDefn(title=u'Level', valueGetter='level', align='left', width=80, minimumWidth=40),
        # ColumnDefn(title=u'ClientID', valueGetter='ClientID', align='left', width=80, minimumWidth=40),
        # ColumnDefn(title=u'nnrtransm', valueGetter='transm', align='left', width=80, minimumWidth=40),
        # ColumnDefn(title=u'Type', valueGetter='Type', align='left', width=80, minimumWidth=40),
        # ColumnDefn(title=u'Datum2', valueGetter='Datum2', align='left', width=80, minimumWidth=40),
        # ColumnDefn(title=u'Uhrzeit2', valueGetter='Uhrzeit2', align='left', width=80, minimumWidth=40),
        # ColumnDefn(title=u'Rangeinfo', valueGetter='rangeinfo', align='left', width=80, minimumWidth=40),
        # ColumnDefn(title=u'Von', valueGetter='start', align='left', width=80, minimumWidth=40),
        # ColumnDefn(title=u'Bis', valueGetter='end', align='left', width=80, minimumWidth=40),
        # ColumnDefn(title=u'addinfo', valueGetter='addinfo', align='left', width=80, minimumWidth=40),
        # ColumnDefn(title=u'Sub-Typ', valueGetter='subtype', align='left', width=80, minimumWidth=40),
        # ColumnDefn(title=u'Funktion', valueGetter='func', align='left', width=80, minimumWidth=40),
    ]
    evt_element_state = {
        u'Abschaltung': (u'Abschaltung', None),
        u'Aktiv': (u'Aktiv', None),
        u'Alarm': (u'Alarm', None),
        u'Ansteuerung': (u'Ansteuerung', None),
        u'Batterie schwach': (u'Batterie schwach', None),
        u'Frei ...': (u'Frei ...', None),
        u'Harter Alarm': (u'Harter Alarm', None),
        u'Revision': (u'Revision', None),
        u'Revisionsalarm': (u'Revisionsalarm', None),
        u'Revisionsstoerung': (u'Revisionsstörung', None),
        u'Ruecksetzung': (u'Rücksetzung', None),
        u'Stoerung': (u'Störung', None),
    }
    evt_element_state_end = {
        k + ' Ende': (v[0] + ' Ende', v[1]) for
        k, v in evt_element_state.items()
    }
    evt_command = {
        # u'Command': (u'Command', None),
        u'Command0': (u'Abschalten', None),
        u'Command1': (u'Einschalten', None),
        u'Command2': (u'Setzen', None),
        u'Command3': (u'Rücksetzen', None),
        u'Command4': (u'Alarm rücksetzen', None),
        u'Command5': (u'Akustik rücksetzen', None),
        u'Command7': (u'auf Revision schalten', None),
        u'Command8': (u'Testen', None),
        u'Command9': (u'Alarm simulieren', None),
        u'Command25': (u'Akustik abschalten', None),
        u'Command26': (u'Akustik einschalten', None),
        u'Command27': (u'Adressen übernehmen', None),
        u'Command32': (u'Überwachter Hochlauf Automode', None),
    }
    evt_internal_state = {
        # u'InternalState': (u'InternalState', None),
        u'InternalState1': (u'Bufferüberlauf', None),
    }
    events = evt_element_state
    events.update(evt_element_state_end)
    events.update(evt_command)
    events.update(evt_internal_state)
    del evt_element_state_end
    del evt_command
    del evt_internal_state


class Parser(Common, ParserBase):
    def __init__(self, event_queue, cmd_pipe):
        ParserBase.__init__(self, event_queue, cmd_pipe)

        self.post_msg = ''
        self.pattern = dict(
            # Integral V6 ServiceAssistant (ServiceMonitor)
            ElementState=re.compile(
                r'<ElementState'
                ' datetime = \"(?P<Wochentag>.*),'
                ' (?P<Datum>(.{10})?), (?P<Uhrzeit>.{8})\"'
                ' elementtype = \"(?P<Element>.*?)\"'
                ' fun = \"(?P<func>.*?)\"'
                ' subtype = \"(?P<subtype>.*?)\"'
                ' enr = \"(?P<MG>\d*?)\"'
                ' ignr = \"(?P<EM>\d*?)\"'
                ' state = \"(?P<Event>.*?)\"'
                ' substate = \"(?P<substate>.*?)\"'
                ' level = \"(?P<level>.*?)\"'
                ' clientid = \"(?P<ClientID>.*?)\"'
                ' nnrtransm = \"(?P<transm>.*?)\"'
                ' msgnr = \"(?P<msgnr>\d*?)\"'
                ' addinfo = \"(?P<addinfo>.*?)\"'
                '\/>'
            ),
            Command=re.compile(
                r'<(?P<Event>Command)'
                ' type = \"(?P<type>.*?)\"'
                ' datetime = \"(?P<Wochentag>.*),'
                ' (?P<Datum>(.{10})?), (?P<Uhrzeit>.{8})\"'
                ' elementtype = \"(?P<Element>.*?)\"'
                ' fun = \"(?P<func>.*?)\"'
                ' rangeinfo = \"(?P<rangeinfo>.*?)\"'
                ' start = \"(?P<start>.*?)\"'
                ' end = \"(?P<end>.*?)\"'
                ' nnrreceiv = \"(?P<nnrreceiv>.*?)\"'
                ' msgnr = \"(?P<msgnr>.*?)\"'
                '\/>'
            ),
            InternalState=re.compile(
                r'<(?P<Event>InternalState)'
                ' datetime = \"(?P<Wochentag>.*),'
                ' (?P<Datum>(.{10})?), (?P<Uhrzeit>.{8})\"'
                ' state = \"(?P<substate>.*?)\"'
                ' msgnr = \"(?P<msgnr>.*?)\"'
                '\/>'
            )
        )

    def parse_line(self, eventstring):
        self.post_msg = ''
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
        self.finalize_entry()
        if self.post_msg != '':
            self.post_app_msg(self.post_msg)

    def element_state(self, eventstring):
        mtch = self.pattern['ElementState'].match(eventstring)
        evt = self.evententry = mtch.groupdict()
        if evt['addinfo'] in ('1', '129'):
            evt['Event'] += ' Ende'
        elif evt['addinfo'] not in ('0', '128'):
            evt['substate'] += ' <addinfo %s>' % evt['addinfo']
        if evt['level'] == '0':
            evt['substate'] += ' Wertigkeit 1 1'
        mg = evt.get('MG', None)
        if mg:
            evt['MG'] = int(mg)
        em = evt['EM']
        if em:
            evt['EM'] = int(em) if em != '255' else ''
        if evt['func']:
            evt['Element'] += '/' + evt['func']
        if evt['subtype']:
            evt['Element'] += ' (' + evt['subtype'] + ')'

    def command(self, eventstring):
        mtch = self.pattern['Command'].match(eventstring)
        evt = self.evententry = mtch.groupdict()
        evt['Event'] += evt['type']
        if evt['rangeinfo'] == '0':
            evt['MG'] = int(evt['start'])
        else:
            evt['MG'] = '%s-%s' % (
                str(int(evt['start'])),
                str(int(evt['end'])),
            )

    def internal_state(self, eventstring):
        mtch = self.pattern['InternalState'].match(eventstring)
        self.evententry = mtch.groupdict()
        self.evententry['Event'] += self.evententry['substate']
        self.evententry['substate'] = ''

    def finalize_entry(self):
        # Datum anpassen
        try:
            dt = wx.DateTime()
            if not self.evententry.get('Datum'):
                self.evententry['Datum'] = '01.01.1900'
            dt.ParseFormat(date=self.evententry["Datum"], format='%d.%m.%Y')
            self.evententry["Datum"] = dt
        except KeyError:
            self.evententry['Datum'] = wx.DateTime.Now()
            self.post_msg += 'Kein Datum: %s\n' % repr(self.evententry)

        # Uhrzeit anpassen
        try:
            dt = wx.DateTime()
            if not self.evententry.get('Uhrzeit'):
                self.evententry['Uhrzeit'] = '00:00:00'
            dt.ParseTime(self.evententry['Uhrzeit'])
            self.evententry['Uhrzeit'] = dt
        except KeyError:
            self.evententry['Uhrzeit'] = wx.DateTime.Now()
            self.post_msg += 'Keine Uhrzeit: %s\n' % repr(self.evententry)

        for col in self.columns:
            try:
                if col.valueGetter not in self.evententry:
                    self.evententry[col.valueGetter] = ''
            except KeyError:
                self.post_msg += 'KeyError(%s): %s' % (
                    repr(col.valueGetter),
                    repr(self.evententry)
                )

        # Unbekannte Ereignisse melden
        try:
            self.evententry["Event"] = self.events[
                self.evententry['Event']][0]
        except KeyError:
            # Ist Event nicht in der Liste der bekannten, dann mitteilen
            self.post_msg += u'Unbekanntes Ereignis: %s (%s)\n' % (
                repr(self.evententry["Event"]),
                repr(self.evententry)
            )

        # 'Liste' informieren
        self.post_new_entry(self.evententry)

    def OnBeforeReadLogFile(self, filename):
        """search xml declaration for encoding attribute"""
        with open(filename, 'r') as fp:
            # ## the following code is a copy from:
            # ## https://code.activestate.com/recipes/363841-detect-
            # ##                           character-encoding-in-an-xml-file/

            # assume xml declaration fits into the first 2 KB (*cough*)
            fp.seek(0)
            buf = fp.read(2048)

            # set up regular expression
            xml_decl_pattern = r"""
            ^<\?xml     # w/o BOM, xmldecl starts with <?xml at the first byte
            .+?         # some chars (version info), matched minimal
            encoding=   # encoding attribute begins
            ["']        # attribute start delimiter
            (?P<encstr> # what's matched in the brackets will be named encstr
             [^"']+     # every character not delimiter (not overly exact!)
            )           # closes the brackets pair for the named group
            ["']        # attribute end delimiter
            .*?         # some chars optionally (standalone decl or whitespace)
            \?>         # xmldecl end
            """

            xml_decl_r_e = re.compile(xml_decl_pattern, re.VERBOSE)

            # search and extract encoding string
            match = xml_decl_r_e.search(buf)
            if match:
                self.codepage = match.group("encstr")


class Device(Common, DeviceBase):
    def post_init(self):
        # self.has_fill_service = True
        # self.has_reviewer_report = True
        # self.has_seriell_support = True
        # self.can_create_servicefile = True
        # self.options_panel = OptionsPanel
        self.parser = Parser

        # Daten die aus dem Ereignisspeicher ausgelesen werden können
        # TODO: default Zuordnungen
        # self.extra_info_items = collections.OrderedDict({
        #     # Spaltenkey: Bezeichnung
        #     'Typ': 'Meldertyp',
        #     'EMText': 'Meldertext',
        #     'MGText': 'Meldergruppentext',
        # })

        # Liste der Spalten
        # self.columns = COLUMNS

        # self.loglistEventFilterColumn = 4

        # TODO: default_service_filter
        # self.default_service_filter = [
        #     'FEUER abgeschalteter Melder',
        #     'FEUER',
        #     'Test-Feuer',
        #     'THERMO-ALARM',
        #     'Voralarm abgeschalteter Melder',
        #     'VORALARM',
        # ]

        # self.event_list = sorted(
        #     [v[0] for v in DEVICE_EVENTS.values()],
        #     key=locale.strxfrm
        # )
