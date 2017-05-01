# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from ObjectListView import ObjectListView

from ..atlevents import EVT_NEW_ENTRY, NBPageChanged, NBPageUnchanged
from ..ids import ids
from .. import logger

# TODO: make MAX_COUNT configurable (respecting os max length)
MAX_COUNT = 10000  # Maximum number printout_items in list before oldest will be removed


class Loglist(ObjectListView):
    @logger.log_it
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=ids.ID_LOGLIST,
            name='Loglist',
            style=wx.LC_REPORT
        )
        self.dirty = False
        self.toplevel = parent.GetTopLevelParent()
        self.Bind(wx.EVT_IDLE, self.on_idle)
        self.toplevel.Bind(EVT_NEW_ENTRY, self.on_new_entry)
        self.toplevel.Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)

    @logger.log_it
    def on_clear(self, event):
        event.Skip()
        self.DeleteAllItems()
        self.dirty = False
        wx.PostEvent(self.toplevel, NBPageUnchanged(page=self))

    def on_new_entry(self, event):
        event.Skip()
        if 'Event' in event.item:
            self.AddObject(event.item)
            if not self.dirty:
                self.dirty = True
                wx.PostEvent(self.toplevel, NBPageChanged(page=self))

    def on_idle(self, event):
        event.Skip()
        cnt = self.GetItemCount()
        if cnt <= MAX_COUNT:
            return
        diff = cnt - MAX_COUNT
        items = self.GetObjects()
        self.SetObjects(items[diff:])
