# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import logging

import wx
from wx.lib.agw import aui


logger = logging.getLogger("atl.mainbook")


class Mainbook(aui.AuiNotebook):
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=wx.ID_ANY,
            agwStyle=aui.AUI_NB_TOP
            | aui.AUI_NB_TAB_SPLIT
            | aui.AUI_NB_TAB_MOVE
            | aui.AUI_NB_SMART_TABS
            | aui.AUI_NB_TAB_FLOAT,
            name='Mainbook'
        )
        logger.debug("mainbook init")
