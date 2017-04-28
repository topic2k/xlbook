# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from wx.lib.mixins.inspection import InspectableApp

from .logger import get_logger

log = get_logger()


class ATLogger(InspectableApp):
    def __init__(self):
        log.info("App init")
        super().__init__(redirect=None, filename=None)
        from .cli import cli_args
        self.cli_args = cli_args
        self.parser_thread = None
        self.serial_proc = None
        self.serial_queue = None
        self.locale = wx.Locale(wx.LANGUAGE_GERMAN)
