# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import re

import wx
from ...gui.ObjectListView2 import ColumnDefn

KEYS_NONE = []
KEYS_VARIANT_01 = ['part1']
KEYS_VARIANT_02 = ['part1', 'part2']
KEYS_VARIANT_03 = ['allg_text1', 'allg_text2', 'user_text1', 'user_text2']
KEYS_VARIANT_04 = ['SB_text1', 'SB_text2', 'allg_text1', 'allg_text2', 'user_text1', 'user_text2']
KEYS_VARIANT_05 = ['part1', 'part2', 'allg_text1', 'user_text1', 'user_text2', 'code']
KEYS_VARIANT_06 = ['part1', 'part2', 'lbl_ipv4', 'ipv4_adr', 'lbl_gw', 'std_gw_adr']
KEYS_VARIANT_07 = ['part1', 'part2', 'lbl_ipv4', 'ipv4_adr', 'lbl_port', 'port_nr', 'lbl_socket', 'socket_nr']
KEYS_VARIANT_08 = ['part1', 'part2', 'SB_text1', 'SB_text2', 'AT_text1', 'AT_text2', 'allg_text1', 'allg_text2']
KEYS_VARIANT_09 = ['part1', 'part2', 'SB_text1', 'SB_text2', 'user_text1', 'user_text2', 'allg_text1']
KEYS_VARIANT_10 = ['part1', 'part2', 'SB_text1', 'SB_text2', 'AT_text1', 'AT_text2', 'allg_text1', 'allg_text2', 'user_text1', 'user_text2']

DEVICE_EVENTS = {
    "App-Freigabe:": ("App-Freigabe", KEYS_VARIANT_05),
    "DHCP-Zuweisung": ("DHCP-Zuweisung", KEYS_VARIANT_06),
    "Datum - Uhrzeit": ("Datum - Uhrzeit", KEYS_NONE),
    "Eingabe gesperrt": ("Eingabe gesperrt", KEYS_VARIANT_01),
    "Ethernet": ("Ethernet", KEYS_VARIANT_07),
    "Extern scharf": ("Extern scharf", KEYS_VARIANT_04),
    "Extern unscharf": ("Extern unscharf", KEYS_VARIANT_04),
    "Intern scharf": ("Intern scharf", KEYS_VARIANT_04),
    "Intern unscharf": ("Intern unscharf", KEYS_VARIANT_04),
    "Klarmeldung": ("Klarmeldung", KEYS_VARIANT_08),
    "Komm.Beend.Grund": ("Komm.Beend.Grund", KEYS_VARIANT_01),
    "KommunikAktionen": ("KommunikAktionen", KEYS_VARIANT_01),
    "Neustart BT": ("Neustart BT", KEYS_VARIANT_01),
    "Neustart Master": ("Neustart Master", KEYS_VARIANT_02),
    "Neustart NT": ("Neustart NT", KEYS_VARIANT_02),
    "Neustart SUBC": ("Neustart Subcontroller", KEYS_VARIANT_01),
    "Para. geaendert": ("Parametrierung geändert", KEYS_NONE),
    "Ruecksetzen": ("Rücksetzen", KEYS_VARIANT_09),
    "Servicefreigabe:": ("Servicefreigabe", KEYS_VARIANT_05),
    "[Einbruchalarm]": ("Einbruchalarm", KEYS_VARIANT_10),
    "[Sabotagealarm]": ("Sabotagealarm", KEYS_VARIANT_10),
    "[Stoerungsalarm]": ("Störungsalarm", KEYS_VARIANT_10),
    "[ueberfallalarm]": ("Überfallalarm", KEYS_VARIANT_10),
    "hipas PSP senden": ("hipas PSP senden", KEYS_NONE),
    "Zutritt": ("Zutritt", KEYS_VARIANT_03),
}


PATTERN = (
    # pattern 0: erste Zeile
    re.compile(
        r"""
        ^(?P<LogNr>[0-9]{4})\s
        (?P<uhrzeit>[0-9]{2}h[0-9]{2})\s
        (?P<Datum>[0-9]{2}.[0-9]{2})\s
        (?P<Event_Part1>.*)?$
        """,
        flags=re.IGNORECASE | re.UNICODE | re.VERBOSE
    ),
)


COLUMNS = (
    ColumnDefn(
        title='LogNr',
        value_getter='LogNr',
        width=80,
        minimum_width=40
    ),
    ColumnDefn(
        title='datum',
        value_getter='datum',
        width=50,
        minimum_width=40,
        string_converter='%d.%m.%Y'
    ),
    ColumnDefn(
        title='uhrzeit',
        value_getter='uhrzeit',
        width=50,
        minimum_width=40,
        string_converter='%X',
        # sortFunc=sortByTime
    ),
    ColumnDefn(
        title='Ereignis',
        value_getter='event',
        width=140,
        minimum_width=40
    ),
    # ColumnDefn(
    #     title='event',
    #     value_getter='event',
    #     width=40,
    #     minimum_width=40,
    #     align='center'
    # ),
    # ColumnDefn(
    #     title='event',
    #     value_getter='event',
    #     width=40,
    #     minimum_width=40,
    #     align='center'
    # ),
    ColumnDefn(
        title='Ereignis 2',
        value_getter='part1',
        width=140,
        minimum_width=40,
    ),
    ColumnDefn(
        title='Ereignis 3',
        value_getter='part2',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='SB Text 1',
        value_getter='SB_text1',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='SB Text 2',
        value_getter='SB_text2',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='AT Text 1',
        value_getter='AT_text1',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='AT Text 2',
        value_getter='AT_text2',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='Allg. Text 1',
        value_getter='allg_text1',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='Allg. Text 2',
        value_getter='allg_text2',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='Allg. Text 3',
        value_getter='allg_text3',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='Benutzer Text 1',
        value_getter='user_text1',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='Benutzer Text 2',
        value_getter='user_text2',
        width=140,
        minimum_width=40
    ),
    ColumnDefn(
        title='Code',
        value_getter='code',
        width=140,
        minimum_width=40
    ),
)
