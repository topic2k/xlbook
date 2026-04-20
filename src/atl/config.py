# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os
from collections import defaultdict
from os.path import exists
from typing import Any, Union, Dict, DefaultDict

import wx
from serial import Serial
from serial.tools.list_ports import comports as list_ports

from . import __version__, __app__
from . import logger
from .utils import get_data_dir, get_temp_dir


port_list = list_ports()
def_port = None if not port_list else port_list[0].device
DEFAULT_TIMEOUT = 1.2


class Section:
    def __init__(self, defaults=None):
        if defaults:
            for key, value in defaults.__dict__.items():
                if isinstance(value, type):
                    setattr(self, key, Section(value))
                elif not hasattr(self, key):
                    setattr(self, key, value)

    def set_default(self, key, default):
        if key not in self.__dict__:
            setattr(self, key, Section(default))
        else:
            section = self.__dict__[key]
            for key2, value in default.__dict__.items():
                if not hasattr(section, key2):
                    setattr(section, key2, value)
        return getattr(self, key)


class Config(Section):

    autoscroll = True
    debug = False
    verbose = False
    create_pdf = False
    device_cfg = defaultdict(dict)
    dialog_show_again = defaultdict(lambda: [True, None])
    last_device = ''
    last_servicefile = ''
    last_path = ''
    serialcfg = Serial().get_settings()
    serialcfg['port'] = def_port
    serialcfg['timeout'] = DEFAULT_TIMEOUT
    version = __version__
    event_filter = defaultdict(list)
    service_filter = defaultdict(list)
    update_check = True
    update_interval = 'Täglich'
    update_channel = 'Stable'
    last_update_check = ''
    ignored_versions = list()
    update_url = 'https://atlogger.de/upd-repo'
    user_filter_active = list()
    user_filter_inactive = list()

    def __init__(self):
        Section.__init__(self)
        self.config_file_path = os.path.join(get_data_dir(), "config4.py")
        self.pdf_dir = get_data_dir()
        self.temp_dir = get_temp_dir()
        os.makedirs(self.temp_dir, exist_ok=True)

    def load(self):
        if exists(self.config_file_path):
            cfg = wx.FileConfig(
                appName=__app__,
                vendorName='',
                localFilename=self.config_file_path,
                globalFilename='',
                style=wx.CONFIG_USE_LOCAL_FILE  # | CONFIG_USE_GLOBAL_FILE
            )
            new_dict = self._recursive_load(self, cfg)
            self.__dict__.update(new_dict)
        else:
            logger.info(
                f'File "{self.config_file_path}" does not exist.\n'
                f'Creating new config file.'
            )
            self.save()

    def _recursive_load(self, obj: Any, cfg: wx.FileConfig):
        obj_dict = dict(obj.__class__.__dict__)
        obj_dict.update(obj.__dict__)
        new_dict = self._recursive_load_dict(obj_dict, cfg)
        return new_dict

    def _recursive_load_dict(self, obj_dict: Union[Dict, DefaultDict], cfg: wx.FileConfig) -> Union[Dict, DefaultDict]:
        new_dict = defaultdict(obj_dict.default_factory) if isinstance(obj_dict, defaultdict) else dict()
        for key in obj_dict.keys():
            if key.startswith("_") or callable(key) or callable(obj_dict[key]):
                continue
            value = self._load_kv(key, obj_dict[key], cfg)
            if value is not None:
                new_dict[key] = value
        return new_dict

    def _load_kv(self, key: str, value: Any, cfg: wx.FileConfig) -> Any:
        class_keys = []
        if isinstance(value, defaultdict):
            if cfg.HasGroup(key):
                cfg.SetPath(key)

                more, val, idx = cfg.GetFirstEntry()
                if val:
                    new_val = self._load_kv(val, value[val], cfg)
                    value[val] = new_val
                while more:
                    more, val, idx = cfg.GetNextEntry(idx)
                    if val:
                        new_val = self._load_kv(val, value[val], cfg)
                        value[val] = new_val

                more, val, idx = cfg.GetFirstGroup()
                if val:
                    value[val] = value.default_factory()
                while more:
                    more, val, idx = cfg.GetNextGroup(idx)
                    if val:
                        value[val] = value.default_factory()
                new_dict = self._recursive_load_dict(value, cfg)

                cfg.SetPath('..')
                return new_dict
            return value
        elif isinstance(value, dict):
            if cfg.HasGroup(key):
                cfg.SetPath(key)
                new_dict = self._recursive_load_dict(value, cfg)
                cfg.SetPath('..')
                return new_dict
            return value
        elif isinstance(value, (list, tuple)):
            if cfg.HasGroup(key):
                cfg.SetPath(key)
                for idx in range(cfg.GetNumberOfEntries()):
                    item = self._load_kv(str(idx), '', cfg)
                    value.append(item)
                cfg.SetPath('..')
            return value
        elif isinstance(value, type):
            class_keys.append(key)
        elif isinstance(value, str):
            return cfg.Read(key, value)
        elif isinstance(value, bool):
            return cfg.ReadBool(key, value)
        elif isinstance(value, int):
            return cfg.ReadInt(key, value)
        elif isinstance(value, float):
            return cfg.ReadFloat(key, value)
        elif callable(value):
            raise TypeError
        elif value is None:
            if not cfg.HasEntry(key):
                return None
            typ = cfg.GetEntryType(key)
            if typ in [wx.ConfigBase.Type_Unknown, wx.ConfigBase.Type_String]:
                return cfg.Read(key)
            elif typ == wx.ConfigBase.Type_Boolean:
                return cfg.ReadBool(key)
            elif typ == wx.ConfigBase.Type_Integer:
                return cfg.ReadInt(key)
            elif typ == wx.ConfigBase.Type_Float:
                return cfg.ReadFloat(key)
            return None
        else:
            raise TypeError

    def save(self):
        self.version = __version__
        cfg = wx.FileConfig(
            appName=__app__,
            vendorName='',
            localFilename=self.config_file_path,
            globalFilename='',
            style=wx.CONFIG_USE_LOCAL_FILE  # | CONFIG_USE_GLOBAL_FILE
        )
        self._recursive_write(self, cfg)
        cfg.Flush()

    def _recursive_write(self, obj: Any, cfg: wx.FileConfig) -> None:
        obj_dict = dict()
        if not isinstance(obj, type):
            obj_dict.update(dict(obj.__class__.__dict__))
        obj_dict.update(dict(obj.__dict__))
        self._recursive_write_dict(obj_dict, cfg)

    def _recursive_write_dict(self, obj_dict: dict, cfg: wx.FileConfig) -> None:
        for key in obj_dict.keys():
            if key.startswith("_") or callable(key):
                continue
            value = obj_dict[key]
            self._write_kv(key, value, cfg)

    def _write_kv(self, key: str, value: Any, cfg: wx.FileConfig) -> None:
        class_keys = []
        if value is None:
            return
        if isinstance(value, (defaultdict, dict)):
            cfg.SetPath(key)
            # TODO: dialog_show_again Speicherung kontrollieren
            self._recursive_write_dict(value, cfg)
            cfg.SetPath('..')
        elif isinstance(value, (list, tuple)):
            cfg.SetPath(key)
            for idx, item in enumerate(value):
                self._write_kv(str(idx), item, cfg)
            cfg.SetPath('..')
        elif isinstance(value, type):
            class_keys.append(key)
        elif isinstance(value, str):
            cfg.Write(key, value)
        elif isinstance(value, bool):
            cfg.WriteBool(key, value)
        elif isinstance(value, int):
            cfg.WriteInt(key, value)
        elif isinstance(value, float):
            cfg.WriteFloat(key, value)
        elif callable(value):
            pass
        else:
            cfg.Write(key, repr(value))

    def get(self, attr: str, default: Any = None) -> Any:
        if hasattr(self, attr):
            val = getattr(self, attr)
            return val or default
        return default


# noinspection PyUnusedLocal
def make_section_meta_class(dummy_name, dummy_bases, dct):
    section = Section()
    section.__dict__ = dct
    return section
