# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os

import wx

from . import logger
from .cli import cli_args
from .metadata import __app__, __vendor__
from .utils import get_data_dir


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


class Config(dict):
    # TODO: add automatic save and load
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        fname = os.path.join(get_config_dir(), 'config')
        self.app_cfg = wx.FileConfig(
            appName=__app__,
            vendorName=__vendor__,
            localFilename=fname
        )
        # Param with higher priority than cli args
        data_dir = get_data_dir()
        def_pdf_dir = os.path.join(data_dir, 'Ereignisspeicher')
        self.read('PdfDir', def_pdf_dir)

        self.update(vars(cli_args))

        # Param with lower priority than cli args
        self.read_bool('CreatePdf', cli_args.CreatePdf)

    def __getattribute__(self, item):
        try:
            return self[item]
        except KeyError:
            return dict.__getattribute__(self, item)

    @logger.log_it
    def __setattr__(self, key, value):
        self[key] = value

    def read(self, key, default_value=None, path='/'):
        self.app_cfg.SetPath(path)
        value = self.app_cfg.Read(key, default_value)
        self[key] = value
        return value

    def read_bool(self, key, default_value=None, path='/'):
        self.app_cfg.SetPath(path)
        value = self.app_cfg.ReadBool(key, default_value)
        self[key] = value
        return value

    def read_int(self, key, default_value=None, path='/'):
        self.app_cfg.SetPath(path)
        value = self.app_cfg.ReadInt(key, default_value)
        self[key] = value
        return value

    def read_float(self, key, default_value=None, path='/'):
        self.app_cfg.SetPath(path)
        value = self.app_cfg.ReadFloat(key, default_value)
        self[key] = value
        return value

    def write(self, key, value, path='/'):
        self[key] = value
        self.app_cfg.SetPath(path)
        self.app_cfg.Write(key, value)
        self.app_cfg.Flush()

    def write_bool(self, key, value, path='/'):
        self[key] = value
        self.app_cfg.SetPath(path)
        self.app_cfg.WriteBool(key, value)
        self.app_cfg.Flush()

    def write_int(self, key, value, path='/'):
        self[key] = value
        self.app_cfg.SetPath(path)
        self.app_cfg.WriteInt(key, value)
        self.app_cfg.Flush()

    def write_float(self, key, value, path='/'):
        self[key] = value
        self.app_cfg.SetPath(path)
        self.app_cfg.WriteFloat(key, value)
        self.app_cfg.Flush()

