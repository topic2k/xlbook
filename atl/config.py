# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os
from os.path import exists
from collections import defaultdict

import wx
from serial import Serial
from serial.tools.list_ports import comports as list_ports

from . import logger
from .metadata import __version__
from .utils import get_data_dir

port_list = list_ports()
def_port = None if not port_list else port_list[0].device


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


class Section:
    def __init__(self, defaults=None):
        if defaults:
            for key, value in defaults.__dict__.iteritems():
                if isinstance(value, type):
                    setattr(self, key, Section(value))
                elif not hasattr(self, key):
                    setattr(self, key, value)

    def set_default(self, key, default):
        if key not in self.__dict__:
            setattr(self, key, Section(default))
        else:
            section = self.__dict__[key]
            for key2, value in default.__dict__.iteritems():
                if not hasattr(section, key2):
                    setattr(section, key2, value)
        return getattr(self, key)


class Config(Section):

    create_pdf = False
    device_cfg = defaultdict(dict)
    dialog_show_again = defaultdict(lambda: [True, None])
    last_device = None
    pdf_dir = ''
    last_servicefile = ''
    serialcfg = Serial().get_settings()
    serialcfg['port'] = def_port
    version = __version__
    event_filter = defaultdict(list)
    user_filter_active = list()
    user_filter_inactive = list()

    def __init__(self):
        Section.__init__(self)
        config_dir = get_config_dir()
        self._config_file_path = os.path.join(config_dir, "config.py")
        self.pdf_dir = get_data_dir()
        self.load()

    def load(self):
        if exists(self._config_file_path):
            try:
                with open(self._config_file_path) as f:
                    code = f.read()
                exec(
                    compile(code, self._config_file_path, 'exec'),
                    {
                        "__metaclass__": make_section_meta_class,
                        "defaultdict": defaultdict
                    },
                    self.__dict__
                )
            except:
                raise
        else:
            logger.info(f'File "{self._config_file_path}" does not exist.')

    def save(self):
        self.version = __version__
        with open(self._config_file_path, 'w+') as f:
            recursive_py_save(self, f.write)

    def get(self, attr, default=None):
        if hasattr(self, attr):
            val = getattr(self, attr)
            return val or default
        return default


# noinspection PyUnusedLocal
def make_section_meta_class(dummy_name, dummy_bases, dct):
    section = Section()
    section.__dict__ = dct
    return section


def recursive_py_save(obj, file_writer, indent=""):
    obj_dict = dict()
    if not isinstance(obj, type):
        obj_dict.update(dict(obj.__class__.__dict__))
    obj_dict.update(dict(obj.__dict__))
    keys = list(obj_dict.keys())
    keys.sort()
    class_keys = []
    for key in keys:
        if key.startswith("_") or callable(key):
            continue
        value = obj_dict[key]
        if isinstance(value, defaultdict):
            line = (
                indent + key + " = defaultdict(\n" +
                indent + "    dict,\n" +
                indent + "    " +
                pprintdict(dict(value.items()), indent + "    ") +
                ")\n"
            )
            file_writer(line)
        elif isinstance(value, type):
            class_keys.append(key)
        elif callable(value):
            continue
        else:
            line = indent + key + " = " + repr(value) + "\n"
            file_writer(line)

    # for key in class_keys:
    #     value = obj_dict[key]
    #     file_writer(indent + "class " + key + ":\n")
    #     recursive_py_save(value, file_writer, indent + "    ")


def pprintdict(dictionary, indent=''):
    def prt(d, ind):
        line = ''
        for key, value in d.items():
            line += ind + repr(key) + ':'
            if isinstance(value, dict):
                line += ' {\n'
                line += prt(value, ind + '    ')
                line += ind + '},\n'
            else:
                line += ' ' + repr(value) + ',\n'
        return line

    result = '{\n'
    result += prt(dictionary, indent + '    ')
    result += indent + '}\n'
    return result
