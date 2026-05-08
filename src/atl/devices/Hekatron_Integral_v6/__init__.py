# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

from ...gui.columns import ATLColumn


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
        r' datetime = \"(?P<wochentag>.*),'
        r' (?P<datum>(.{10})?), (?P<uhrzeit>.{8})\"'
        r' elementtype = \"(?P<element>.*?)\"'
        r' fun = \"(?P<func>.*?)\"'
        r' subtype = \"(?P<subtype>.*?)\"'
        r' enr = \"(?P<mg>\d*?)\"'
        r' ignr = \"(?P<em>\d*?)\"'
        r' state = \"(?P<event>.*?)\"'
        r' substate = \"(?P<substate>.*?)\"'
        r' level = \"(?P<level>.*?)\"'
        r' clientid = \"(?P<clientid>.*?)\"'
        r' nnrtransm = \"(?P<transm>.*?)\"'
        r' msgnr = \"(?P<msgnr>\d*?)\"'
        r' addinfo = \"(?P<addinfo>.*?)\"'
        r'\/>'
    ),
    Command=re.compile(
        r'<(?P<event>Command)'
        r' type = \"(?P<type>.*?)\"'
        r' datetime = \"(?P<wochentag>.*),'
        r' (?P<datum>(.{10})?), (?P<uhrzeit>.{8})\"'
        r' elementtype = \"(?P<element>.*?)\"'
        r' fun = \"(?P<func>.*?)\"'
        r' rangeinfo = \"(?P<rangeinfo>.*?)\"'
        r' start = \"(?P<start>.*?)\"'
        r' end = \"(?P<end>.*?)\"'
        r' nnrreceiv = \"(?P<nnrreceiv>.*?)\"'
        r' msgnr = \"(?P<msgnr>.*?)\"'
        r'\/>'
    ),
    InternalState=re.compile(
        r'<(?P<event>InternalState)'
        r' datetime = \"(?P<wochentag>.*),'
        r' (?P<datum>(.{10})?), (?P<uhrzeit>.{8})\"'
        r' state = \"(?P<substate>.*?)\"'
        r' msgnr = \"(?P<msgnr>.*?)\"'
        r'\/>'
    )
)

COLUMNS = (
    ATLColumn(id='msgnr', title=u'LogNr', value_getter='msgnr', align='left', width=80, min_width=40),
    ATLColumn(id='wochentag', title=u'Wochentag', value_getter='wochentag', align='left', width=80, min_width=40),
    ATLColumn(id='datum', title=u'Datum', value_getter='datum', align='left', width=80, min_width=40,
              string_converter="%d.%m.%Y"),
    ATLColumn(id='uhrzeit', title=u'Uhrzeit', value_getter='uhrzeit', align='left', width=80, min_width=40, string_converter="%X"),
    ATLColumn(id='element', title=u'Element', value_getter='element', align='left', width=160, min_width=40),
    ATLColumn(id='event', title=u'Ereignis', value_getter='event', align='left', width=120, min_width=40),
    ATLColumn(id='substate', title=u'Sub-Ereignis', value_getter='substate', align='left', width=130, min_width=40),
    ATLColumn(id='gruppe', title=u'Gruppe', value_getter='event', align='left', width=80, min_width=40),
    ATLColumn(id='melder', title=u'Melder', value_getter='event', align='left', width=80, min_width=40),
    # ColumnDefn(title=u'Level', value_getter='level', align='left', width=80, min_width=40),
    # ColumnDefn(title=u'ClientID', value_getter='clientid', align='left', width=80, min_width=40),
    # ColumnDefn(title=u'nnrtransm', value_getter='transm', align='left', width=80, min_width=40),
    # ColumnDefn(title=u'Type', value_getter='type', align='left', width=80, min_width=40),
    # ColumnDefn(title=u'Datum2', value_getter='datum2', align='left', width=80, min_width=40),
    # ColumnDefn(title=u'Uhrzeit2', value_getter='uhrzeit2', align='left', width=80, min_width=40),
    # ColumnDefn(title=u'Rangeinfo', value_getter='rangeinfo', align='left', width=80, min_width=40),
    # ColumnDefn(title=u'Von', value_getter='start', align='left', width=80, min_width=40),
    # ColumnDefn(title=u'Bis', value_getter='end', align='left', width=80, min_width=40),
    # ColumnDefn(title=u'addinfo', value_getter='addinfo', align='left', width=80, min_width=40),
    # ColumnDefn(title=u'Sub-Typ', value_getter='subtype', align='left', width=80, min_width=40),
    # ColumnDefn(title=u'Funktion', value_getter='func', align='left', width=80, min_width=40),
)
