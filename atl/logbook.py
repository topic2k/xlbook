# -*- coding: utf-8 -*-

import wx

from .atlevents import EVT_NEW_ENTRY


class Logbook(wx.TextCtrl):
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=wx.ID_ANY,
            style=wx.TE_MULTILINE
                  | wx.TE_READONLY
                  | wx.TE_NOHIDESEL
                  | wx.TE_DONTWRAP
                  | wx.TE_RICH2,
            name='Loogbook'
        )
        wx.GetTopLevelParent(self).Bind(EVT_NEW_ENTRY, self.on_new_entry)

    def on_new_entry(self, event):
        for line in event.item['raw_event']:
            self.AppendText(line + '\n')
        self.AppendText('\n')
