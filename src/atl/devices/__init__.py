# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import importlib
import locale
import typing
from multiprocessing import Queue

import wx

from .base import BaseDevice
from .. import logger
from ..ids import ID_NEW_SHEET_DEVICE


DeviceList = typing.List[BaseDevice]


class Devices(DeviceList):
    def __init__(self, serial_queue, raw_queue, config):
        super().__init__()
        self.serial_queue: Queue = serial_queue
        self.raw_queue: Queue = raw_queue
        device_packages: list = [
            'ABI',
            'Esser_IQ8',
            'Hekatron_Integral_b5evt_log',
            'Hekatron_Integral_revi',
            'Hekatron_Integral_v6',
            'Morley_IAS',
            'Notifire_NF30',
            'Notifire_NF3000',
            'Telenot_Comfire',
            'Telenot_Complex',
            'Telenot_hiplex',
        ]
        for device in device_packages:
            device_module = importlib.import_module(f'.{device}.device', 'atl.devices')
            self.append(device_module.Device(serial_queue, raw_queue, config))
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
