# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

# TODO: allow only x items, remove oldest

import wx
from ObjectListView import ObjectListView

from ..atlevents import EVT_NEW_ENTRY
from ..logger import get_logger

logger = get_logger()


class Loglist(ObjectListView):
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=wx.ID_ANY,
            name='Loglist',
            style=wx.LC_REPORT
        )
        logger.debug("loglist init")
        parent.Bind(EVT_NEW_ENTRY, self.on_new_entry)

    def on_new_entry(self, event):
        event.Skip()
        if 'Event' in event.item:
            self.AddObject(event.item)
