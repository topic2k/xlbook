# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os

import wx


def get_data_dir():
    paths = wx.StandardPaths.Get()
    cfg_dir = paths.GetUserLocalDataDir()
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
                cfg_dir = f'{paths.GetUserLocalDataDir()} ({nr:02})'
            os.makedirs(cfg_dir, exist_ok=True)
    return cfg_dir


def get_temp_dir():
    paths = wx.StandardPaths.Get()
    tmp_dir = os.path.join(paths.GetTempDir(), wx.GetApp().GetAppName())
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
                tmp_dir = f'{os.path.join(paths.GetTempDir(), wx.GetApp().GetAppName())} ({nr:02})'
            os.makedirs(tmp_dir, exist_ok=True)
    return tmp_dir
