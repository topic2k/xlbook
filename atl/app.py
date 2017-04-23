# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from wx.lib.mixins.inspection import InspectableApp

from .gui import MainFrame
from .logger import get_logger

__all__ = ['ATLogger', 'MainFrame']
logger = get_logger()


class ATLogger(InspectableApp):
    def __init__(self, args=None):
        self.parser_thread = None
        self.serial_proc = None
        self.serial_queue = None
        self.args = args
        super().__init__(redirect=None, filename=None)
        self.locale = wx.Locale(wx.LANGUAGE_GERMAN)
