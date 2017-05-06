# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os

import wx

# from metadata import __app__
__app__ = 'ATLogger'


def get_config_dir():
    paths = wx.StandardPaths.Get()
    cfg_dir = paths.GetConfigDir()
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
                cfg_dir = f'{paths.GetUserConfigDir()} ({nr:02})'
            os.makedirs(cfg_dir, exist_ok=True)
    return cfg_dir


def get_data_dir():
    CSIDL_COMMON_DOCUMENTS = 0x002e  # All Users\Documents
    data_dir = wx.StandardPaths.Get().MSWGetShellDir(CSIDL_COMMON_DOCUMENTS)
    data_dir = ddir = os.path.join(data_dir, __app__)
    if (
        not os.path.exists(data_dir)
        or os.path.isfile(data_dir)
    ):
        try:
            os.makedirs(data_dir, exist_ok=True)
        except FileExistsError:
            nr = 0
            while os.path.exists(data_dir):
                nr += 1
                data_dir = f'{ddir} ({nr:02})'
            os.makedirs(data_dir, exist_ok=True)
    return data_dir
