# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

"""
This file defines some constants with unique numbers. The numbers
begin with wx.ID_HIGHEST+1 and then increment.

To add a new constant, just add it to the `all_ids`-list. A unique
number will then automatically be assigned on module import.
"""

from wx import NewIdRef  # ID_HIGHEST,
import sys


_all_ = [
    'DLG_ABOUT',
    'DLG_ASK_SAVE_LOGBOOK',
    'DLG_ASK_SAVE_SERVICEFILE',
    'DLG_LINK_COLUMNS',
    'DLG_PRINTOUT',
    'DLG_SINGLECHOICE',
    'DLG_TEST',
    'ID_ABOUT',
    'ID_ACCUCALC',
    'ID_ALIGN_BOTTOM',
    'ID_ALIGN_HCENTER',
    'ID_ALIGN_LEFT',
    'ID_ALIGN_RIGHT',
    'ID_ALIGN_TOP',
    'ID_ALIGN_VCENTER',
    'ID_APP_LOG',
    'ID_APPUPDATE',
    'ID_BG_COLOUR',
    'ID_BOLD',
    'ID_REVIEW',
    'ID_CLEAR_LOG',
    'ID_CLOSE_SERVICE',
    'ID_COLOURIZE_MG',
    'ID_COMPORT',
    'ID_CONFIG',
    'ID_DEVICE',
    'ID_EMAIL_APP_MSG',
    'ID_EMAIL_LOG_FILE',
    'ID_FILL_SERVICE',
    'ID_FILTER_DATE',
    'ID_FILTER_DATE_FROM',
    'ID_FILTER_DATE_TO',
    'ID_FILTER_TIME',
    'ID_FILTER_TIME_FROM',
    'ID_FILTER_TIME_TO',
    'ID_FONT',
    'ID_HISTORY',
    'ID_ITALIC',
    'ID_LOGCTRL',
    'ID_LOGGING_ON_OFF',
    'ID_LOGLIST',
    'ID_COPY_MARKED',
    'ID_LOGLIST_COLUMNS',
    'ID_LOGLIST_PANEL',
    'ID_MAINTENANCE_ADMIN_PAGE',
    'ID_MG_COLOUR',
    'ID_NEW_SHEET_DEVICE',        # +
    'ID_MG_LIST_FROM_CONFIG',     # |
    'ID_STATISTIC',               # }- In Reihenfolge belassen für EVT_MENU
    'ID_COMPARE_SERVICEFILES',    # +
    'ID_COMPARE_SERVICE_TABLES',
    'ID_MN_CONFIG',
    'ID_MN_PDF',
    'ID_NEW_BOOK_DEVICE',
    'ID_NEW_BOOK_EMPTY',
    'ID_NEW_BOOK_TEMPLATE',
    'ID_NEW_SHEET',
    'ID_NEW_SHEET_EMPTY',
    'ID_NEW_SHEET_TEMPLATE',
    'ID_NTFY_ON_OFF',
    'ID_NTFY_QR',
    'ID_NTFY_CHAT',
    'ID_SYNOCHAT_ON_OFF',
    'ID_OPEN_LOG',
    'ID_OPEN_SERVICE',
    'ID_PDF',
    'ID_PYCRUST',
    'ID_RESET_LAYOUT',
    'ID_RESET_CONFIG',
    'ID_SAVE_LOG',
    'ID_SAVE_LOG_AS',
    'ID_SAVE_LOGLIST_AS',
    'ID_SAVE_SERVICE',
    'ID_SAVE_SERVICE_AS',
    'ID_SAVE_TIMER',
    'ID_SEARCH_DLG',
    'ID_SEARCH_NEXT',
    'ID_SEARCH_PREV',
    'ID_SEARCH_STRING',
    'ID_SERVICE_BOOK',
    'ID_SERVICE_COLUMNS',
    'ID_REVIEW_DATE',
    'ID_STATUSBAR',
    'ID_STRIKETHROUGH',
    'ID_TB_COMPORT',
    'ID_TB_DEBUG',
    'ID_TB_DEVICE',
    'ID_TB_EDITXL_ALIGN',
    'ID_TB_EDITXL_FONT',
    'ID_TB_LOGBOOK',
    'ID_TB_NTFY',
    'ID_TB_SEARCH',
    'ID_TB_SERVICE',
    'ID_TB_TOOLS',
    'ID_TEST',
    'ID_TXT_COLOUR',
    'ID_UNDERLINE',
    'ID_TOGGLE_EDITXL_TB',
    'ID_BORDER_TOP',
    'ID_BORDER_BOTTOM',
    'ID_BORDER_LEFT',
    'ID_BORDER_RIGHT',
    'ID_BORDER_HORIZONTAL',
    'ID_LINE_STYLE',
    'ID_LINE_WIDTH',
    'ID_WIT',
    'ID_XLBOOK',
]

thismodule = sys.modules[__name__]

for label in _all_:
    setattr(thismodule, label, NewIdRef())

__all__ = _all_


# def enum(*sequential, **named):
#     enums = dict(
#         zip(
#             sequential,
#             range(
#                 ID_HIGHEST + 1,
#                 ID_HIGHEST + 1 + len(sequential),
#                 1
#             )
#         ),
#         **named
#     )
#     return type('Enum', (), enums)
#
# ids = enum(*all_ids)


# class IdBase:
#     # Field numbers in StatusBar
#     SB_HELP = 0
#     SB_LOGLIST_COUNTER = 1
#     SB_LOGFILE = 2
#     SB_GAUGE = 3
#
#     def get_id_name(self, attr, default=''):
#         for k, v in self.__dict__.items():
#             if v == attr:
#                 break
#         else:
#             return default
#         return k
#
#
# def class_factory(name):
#     enums = dict(
#         zip(
#             all_ids,
#             range(
#                 ID_HIGHEST + 1,
#                 ID_HIGHEST + 1 + len(all_ids),
#                 1
#             )
#         ),
#     )
#     newclass = type(name, (IdBase,), enums)
#     return newclass
#
# ids = class_factory("ids")
