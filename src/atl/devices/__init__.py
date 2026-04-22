# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import importlib
import importlib.util
import locale
import pkgutil
import typing
from multiprocessing import Queue

import wx

from .base import BaseDevice
from .. import logger
from ..ids import ID_NEW_SHEET_DEVICE


DeviceList = typing.List[BaseDevice]


def _discover_device_packages() -> list[str]:
    """Return sorted names of all device sub-packages that contain a device module.

    Uses pkgutil.iter_modules so this works both in a normal Python environment
    and inside a frozen PyInstaller bundle.
    """
    from . import __path__ as _pkg_path
    packages = []
    for _importer, modname, ispkg in pkgutil.iter_modules(_pkg_path):
        if ispkg and not modname.startswith('_'):
            if importlib.util.find_spec(f'atl.devices.{modname}.device') is not None:
                packages.append(modname)
    return sorted(packages)


class Devices(DeviceList):
    def __init__(self, serial_queue, raw_queue, config, parent=None):
        super().__init__()
        self.serial_queue: Queue = serial_queue
        self.raw_queue: Queue = raw_queue
        self.parent = parent
        for device in _discover_device_packages():
            device_module = importlib.import_module(f'.{device}.device', 'atl.devices')
            dev_inst = device_module.Device(serial_queue, raw_queue, config)
            dev_inst.parent = parent
            self.append(dev_inst)
        self.current: typing.Type[BaseDevice] | None = None

    def __getitem__(self, item):
        if isinstance(item, str):
            for d in self:
                if item == d.long_name:
                    return d
        else:
            return super().__getitem__(item)

    def __str__(self) -> str:
        return self.current.long_name

    def __getattr__(self, item) -> None:
        return getattr(self.current, item)

    def do_cmd(self, cmd, args) -> None:
        func = getattr(self.current, cmd)
        func(args)

    def do_new_sheet_popup(self, rc):
        if rc == ID_NEW_SHEET_DEVICE:
            wx.CallAfter(self.do_new_sheet)

    def get_name(self) -> str | None:
        """ Return the long name of the current device or None if no current device. """
        if self.current:
            return self.current.long_name
        return None

    def get_names(self) -> list:
        """ Return a list with long descriptional names for the devices. """
        return sorted([d.long_name for d in self], key=locale.strxfrm)

    @logger.log_it
    def set_device(self, device: str) -> None:
        """ Set `device` as the current device to which methods will be forwarded. """
        for d in self:
            if device == d.long_name:
                self.current = d
                break
        else:
            self.current = None
            raise KeyError(f'config-Fehler: device-name unbekannt: {device}')
