# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os

import wx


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

