# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx

from .. import ids
from .. import logger
from ..atlevents import NBPageChanged, NBPageUnchanged
from wx.lib.agw import aui


class AppLogCtrl(wx.TextCtrl):
    @logger.log_it
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=ids.ID_APP_LOG,
            style=wx.TE_MULTILINE
            | wx.TE_READONLY
            | wx.TE_NOHIDESEL
            | wx.TE_DONTWRAP
            | wx.TE_RICH2,
            name='AppLog'
        )
        self.dirty = False

        # self.toplevel = parent.GetTopLevelParent()
        # tb = self.toplevel.FindWindowById(id=ids.ID_TB_LOGBOOK)
        aui_mgr = aui.GetManager(parent)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)
        wx.GetTopLevelParent(self).Bind(aui.EVT_AUINOTEBOOK_PAGE_CHANGED, self.on_notebook_changed)

    def on_notebook_changed(self, event):
        event.Skip()
        if event.EventObject.GetCurrentPage() is self:
            self.dirty = False
            self.QueueEvent(NBPageUnchanged(page=self, id=0))

    def append_text(self, txt):
        self.AppendText(txt)
        if not self.dirty:
            self.dirty = True
            self.QueueEvent(NBPageChanged(page=self, id=0))

    @logger.log_it
    def on_clear(self, event=None):
        if event:
            event.Skip()
        self.Clear()
        self.dirty = False
        self.QueueEvent(NBPageUnchanged(page=self, id=0))
