# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from ObjectListView import ObjectListView

from ..atlevents import EVT_NEW_ENTRY
from ..logger import get_logger

logger = get_logger()


class Loglist(ObjectListView):
    def __init__(self, parent):
        super().__init__(parent=parent, id=wx.ID_ANY, name='Loglist')
        logger.debug("loglist init")
        # parent.Bind(EVT_NEW_ENTRY, self.on_new_entry)

    def on_new_entry(self, event):
        evt = event.item['raw_event']
        for line in evt:
            self.append(line + '\n')
        event.Skip()
