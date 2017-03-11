# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging

import wx
from ObjectListView import ObjectListView


logger = logging.getLogger("atl.loglist")


class Loglist(ObjectListView):
    def __init__(self, parent):
        super().__init__(parent=parent, id=wx.ID_ANY, name='Loglist')
        logger.debug("loglist init")
