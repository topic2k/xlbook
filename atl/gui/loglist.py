# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

# TODO: allow only x items, remove oldest

import wx
from ObjectListView import ObjectListView

from ..atlevents import EVT_NEW_ENTRY, NBPageChanged, NBPageUnchanged
from ..ids import ids
from .. import logger


class Loglist(ObjectListView):
    @logger.log_it
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=ids.ID_LOGLIST,
            name='Loglist',
            style=wx.LC_REPORT
        )
        logger.info(f"LOGLIST = {ids.ID_LOGLIST}")

        self.toplevel = parent.GetTopLevelParent()
        self.toplevel.Bind(EVT_NEW_ENTRY, self.on_new_entry)
        self.toplevel.Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)

    @logger.log_it
    def on_clear(self, event):
        event.Skip()
        self.DeleteAllItems()
        wx.PostEvent(self.toplevel, NBPageUnchanged(page=self))

    def on_new_entry(self, event):
        event.Skip()
        if 'Event' in event.item:
            self.AddObject(event.item)
            wx.PostEvent(self.toplevel, NBPageChanged(page=self))
