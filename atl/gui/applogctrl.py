# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx

from .. import logger
from ..atlevents import NBPageChanged, NBPageUnchanged
from ..ids import ids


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
        self.toplevel = parent.GetTopLevelParent()
        self.toplevel.Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)

    def append_text(self, txt):
        self.AppendText(txt)
        if not self.dirty:
            self.dirty = True
            wx.PostEvent(self.toplevel, NBPageChanged(page=self))

    def on_clear(self, event):
        event.Skip()
        self.Clear()
        self.dirty = False
        wx.PostEvent(self.toplevel, NBPageUnchanged(page=self))
