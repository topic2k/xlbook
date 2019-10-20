# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

from ObjectListView2 import ColumnDefn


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
DEVICE_EVENTS = evt_element_state
DEVICE_EVENTS.update(evt_element_state_end)
DEVICE_EVENTS.update(evt_command)
DEVICE_EVENTS.update(evt_internal_state)
del evt_element_state_end
del evt_command
del evt_internal_state

PATTERN = dict(
    # Integral V6 ServiceAssistant (ServiceMonitor)
    ElementState=re.compile(
        r'<ElementState'
        r' datetime = \"(?P<Wochentag>.*),'
        r' (?P<Datum>(.{10})?), (?P<Uhrzeit>.{8})\"'
        r' elementtype = \"(?P<Element>.*?)\"'
        r' fun = \"(?P<func>.*?)\"'
        r' subtype = \"(?P<subtype>.*?)\"'
        r' enr = \"(?P<MG>\d*?)\"'
        r' ignr = \"(?P<EM>\d*?)\"'
        r' state = \"(?P<Event>.*?)\"'
        r' substate = \"(?P<substate>.*?)\"'
        r' level = \"(?P<level>.*?)\"'
        r' clientid = \"(?P<ClientID>.*?)\"'
        r' nnrtransm = \"(?P<transm>.*?)\"'
        r' msgnr = \"(?P<msgnr>\d*?)\"'
        r' addinfo = \"(?P<addinfo>.*?)\"'
        r'\/>'
    ),
    Command=re.compile(
        r'<(?P<Event>Command)'
        r' type = \"(?P<type>.*?)\"'
        r' datetime = \"(?P<Wochentag>.*),'
        r' (?P<Datum>(.{10})?), (?P<Uhrzeit>.{8})\"'
        r' elementtype = \"(?P<Element>.*?)\"'
        r' fun = \"(?P<func>.*?)\"'
        r' rangeinfo = \"(?P<rangeinfo>.*?)\"'
        r' start = \"(?P<start>.*?)\"'
        r' end = \"(?P<end>.*?)\"'
        r' nnrreceiv = \"(?P<nnrreceiv>.*?)\"'
        r' msgnr = \"(?P<msgnr>.*?)\"'
        r'\/>'
    ),
    InternalState=re.compile(
        r'<(?P<Event>InternalState)'
        r' datetime = \"(?P<Wochentag>.*),'
        r' (?P<Datum>(.{10})?), (?P<Uhrzeit>.{8})\"'
        r' state = \"(?P<substate>.*?)\"'
        r' msgnr = \"(?P<msgnr>.*?)\"'
        r'\/>'
    )
)

COLUMNS = (
    ColumnDefn(title=u'LogNr', valueGetter='msgnr', align='left', width=80, minimumWidth=40),
    ColumnDefn(title=u'Wochentag', valueGetter='Wochentag', align='left', width=80, minimumWidth=40),
    ColumnDefn(title=u'Datum', valueGetter='Datum', align='left', width=80, minimumWidth=40,
               stringConverter="%d.%m.%Y"),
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
)
