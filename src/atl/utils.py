# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os
import sys

import wx

from atl import __app__, __version__


def get_prog_dir():
    return os.path.dirname(os.path.abspath(sys.argv[0]))


def get_data_dir():
    stdpaths = wx.StandardPaths.Get()
    cfg_dir = stdpaths.GetUserLocalDataDir()
    if (
        not os.path.exists(cfg_dir)
        or os.path.isfile(cfg_dir)
    ):
        try:
            os.makedirs(cfg_dir, exist_ok=True)
        except FileExistsError:
            nr = 0
            while os.path.exists(cfg_dir):
                nr += 1
                cfg_dir = f'{stdpaths.GetUserLocalDataDir()} ({nr:02})'
            os.makedirs(cfg_dir, exist_ok=True)
    return cfg_dir


def get_user_data_dir(create=False):
    """ Verzeichnis für Daten per User. """
    stdpaths = wx.StandardPaths.Get()
    usr_data_dir = stdpaths.GetUserDataDir()
    usr_data_dir = os.path.join(usr_data_dir, 'Version %s' % '.'.join(__version__.split('.')[:2]))
    if create:
        if not os.path.exists(usr_data_dir):
            os.makedirs(usr_data_dir)
    return usr_data_dir


def get_temp_dir():
    stdpaths = wx.StandardPaths.Get()
    tmp_dir = os.path.join(stdpaths.GetTempDir(), wx.GetApp().GetAppName())
    if (
        not os.path.exists(tmp_dir)
        or os.path.isfile(tmp_dir)
    ):
        try:
            os.makedirs(tmp_dir, exist_ok=True)
        except FileExistsError:
            nr = 0
            while os.path.exists(tmp_dir):
                nr += 1
                tmp_dir = f'{os.path.join(stdpaths.GetTempDir(), wx.GetApp().GetAppName())} ({nr:02})'
            os.makedirs(tmp_dir, exist_ok=True)
    return tmp_dir


def get_user_documents_dir(create=False):
    """ Verzeichnis für Daten per User. """
    stdpaths = wx.StandardPaths.Get()
    usr_docs_dir = os.path.join(stdpaths.GetDocumentsDir(), __app__)
    if create:
        if not os.path.exists(usr_docs_dir):
            os.makedirs(usr_docs_dir)
    return usr_docs_dir

