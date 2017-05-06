# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os

import wx
from wx.lib.mixins.inspection import InspectableApp

from .utils import get_config_dir
from .metadata import __app__, __copyright__, __vendor__, __vendor_full__


class ATLogger(InspectableApp):
    def __init__(self):
        super().__init__(redirect=False)
        from .cli import cli_args
        self.cli_args = cli_args
        self.parser_thread = None
        self.serial_proc = None
        self.serial_queue = None
        self.locale = wx.Locale(wx.LANGUAGE_GERMAN)

        self.SetAppDisplayName(__app__ + "  " + __copyright__)
        self.SetAppName(__app__)
        self.SetVendorName(__vendor__)
        self.SetVendorDisplayName(__vendor_full__)
        self.app_cfg_dir = get_config_dir()
        self.app_cfg_name = os.path.join(self.app_cfg_dir, 'config')
        self.app_cfg = wx.FileConfig(
            appName=__app__,
            vendorName=__vendor__,
            localFilename=self.app_cfg_name
        )
