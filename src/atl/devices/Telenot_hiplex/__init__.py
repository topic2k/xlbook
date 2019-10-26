# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

import wx
from ObjectListView2 import ColumnDefn


KEYS_VARIANT_01 = ['part1']
KEYS_VARIANT_02 = ['part1', 'part2']
KEYS_VARIANT_03 = ['SB_text1', 'SB_text2', 'allg_text1', 'user_text1', 'user_text2']
KEYS_VARIANT_04 = ['part1', 'part2', 'allg_text1', 'user_text1', 'user_text2', 'code']
KEYS_VARIANT_05 = ['part1', 'part2', 'lbl_ipv4', 'ipv4_adr', 'lbl_gw', 'std_gw_adr']
KEYS_VARIANT_06 = ['part1', 'part2', 'lbl_ipv4', 'ipv4_adr', 'lbl_port', 'port_nr', 'lbl_socket', 'socket_nr']
KEYS_VARIANT_07 = ['part1', 'part2', 'SB_text1', 'SB_text2', 'AT_text1', 'AT_text2', 'allg_text1', 'allg_text2']
KEYS_VARIANT_08 = ['part1', 'part2', 'SB_text1', 'SB_text2', 'user_text1', 'user_text2', 'allg_text1']
KEYS_VARIANT_09 = ['part1', 'part2', 'SB_text1', 'SB_text2', 'AT_text1', 'AT_text2', 'allg_text1', 'allg_text2', 'user_text1', 'user_text2']

DEVICE_EVENTS = {
    "App-Freigabe:": ("App-Freigabe", KEYS_VARIANT_04),
    "DHCP-Zuweisung": ("DHCP-Zuweisung", KEYS_VARIANT_05),
    "Datum - Uhrzeit": ("Datum - Uhrzeit",),
    "Eingabe gesperrt": ("Eingabe gesperrt", KEYS_VARIANT_01),
    "Ethernet": ("Ethernet", KEYS_VARIANT_06),
    "Extern scharf": ("Extern scharf", KEYS_VARIANT_03),
    "Extern unscharf": ("Extern unscharf", KEYS_VARIANT_03),
    "Intern scharf": ("Intern scharf", KEYS_VARIANT_03),
    "Intern unscharf": ("Intern unscharf", KEYS_VARIANT_03),
    "Klarmeldung": ("Klarmeldung", KEYS_VARIANT_07),
    "Komm.Beend.Grund": ("Komm.Beend.Grund", KEYS_VARIANT_01),
    "KommunikAktionen": ("KommunikAktionen", KEYS_VARIANT_01),
    "Neustart BT": ("Neustart BT", KEYS_VARIANT_01),
    "Neustart Master": ("Neustart Master", KEYS_VARIANT_02),
    "Neustart NT": ("Neustart NT", KEYS_VARIANT_02),
    "Neustart SUBC": ("Neustart Subcontroller", KEYS_VARIANT_01),
    "Para. geaendert": ("Parametrierung geändert",),
    "Ruecksetzen": ("Rücksetzen", KEYS_VARIANT_08),
    "Servicefreigabe:": ("Servicefreigabe", KEYS_VARIANT_04),
    "[Einbruchalarm]": ("Einbruchalarm", KEYS_VARIANT_09),
    "[Sabotagealarm]": ("Sabotagealarm", KEYS_VARIANT_09),
    "[Stoerungsalarm]": ("Störungsalarm", KEYS_VARIANT_09),
    "[ueberfallalarm]": ("Überfallalarm", KEYS_VARIANT_09),
    "hipas PSP senden": ("hipas PSP senden",),
}


PATTERN = (
    # pattern 0: erste Zeile
    re.compile(
        r"""
        ^(?P<LogNr>[0-9]{4})\s
        (?P<Uhrzeit>[0-9]{2}h[0-9]{2})\s
        (?P<Datum>[0-9]{2}.[0-9]{2})\s
        (?P<Event_Part1>.*)?$
        """,
        flags=re.IGNORECASE | re.UNICODE | re.VERBOSE
    ),
)


COLUMNS = (
    ColumnDefn(
        title='LogNr',
        valueGetter='LogNr',
        width=80,
        minimumWidth=40
    ),
    ColumnDefn(
        title='Datum',
        valueGetter='Datum',
        width=50,
        minimumWidth=40,
        stringConverter=wx.DateTime.FormatDate
    ),
    ColumnDefn(
        title='Uhrzeit',
        valueGetter='Uhrzeit',
        width=50,
        minimumWidth=40,
        stringConverter=wx.DateTime.FormatTime,
        # sortFunc=sortByTime
    ),
    ColumnDefn(
        title='Ereignis',
        valueGetter='Event',
        width=140,
        minimumWidth=40
    ),
    # ColumnDefn(
    #     title='MG',
    #     valueGetter='MG',
    #     width=40,
    #     minimumWidth=40,
    #     align='center'
    # ),
    # ColumnDefn(
    #     title='EM',
    #     valueGetter='EM',
    #     width=40,
    #     minimumWidth=40,
    #     align='center'
    # ),
    ColumnDefn(
        title='Ereignis 2',
        valueGetter='part1',
        width=140,
        minimumWidth=40,
    ),
    ColumnDefn(
        title='Ereignis 3',
        valueGetter='part2',
        width=140,
        minimumWidth=40
    ),
    ColumnDefn(
        title='SB Text 1',
        valueGetter='SB_text1',
        width=140,
        minimumWidth=40
    ),
    ColumnDefn(
        title='SB Text 2',
        valueGetter='SB_text2',
        width=140,
        minimumWidth=40
    ),
    ColumnDefn(
        title='AT Text 1',
        valueGetter='AT_text1',
        width=140,
        minimumWidth=40
    ),
    ColumnDefn(
        title='AT Text 2',
        valueGetter='AT_text2',
        width=140,
        minimumWidth=40
    ),
    ColumnDefn(
        title='Allg. Text 1',
        valueGetter='allg_text1',
        width=140,
        minimumWidth=40
    ),
    ColumnDefn(
        title='Allg. Text 2',
        valueGetter='allg_text2',
        width=140,
        minimumWidth=40
    ),
    ColumnDefn(
        title='Allg. Text 3',
        valueGetter='allg_text3',
        width=140,
        minimumWidth=40
    ),
    ColumnDefn(
        title='Benutzer Text 1',
        valueGetter='user_text1',
        width=140,
        minimumWidth=40
    ),
    ColumnDefn(
        title='Benutzer Text 2',
        valueGetter='user_text2',
        width=140,
        minimumWidth=40
    ),
    ColumnDefn(
        title='Code',
        valueGetter='code',
        width=140,
        minimumWidth=40
    ),
)
