# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#


import wx

from .. import logger
from ..atlevents import EVT_NEW_ENTRY, NBPageChanged, NBPageUnchanged
from ..ids import ids

# TODO: make MAX_LEN configurable (respecting os max length)
MAX_LEN = 50000  # Maximale Anzahl Zeichen die angezeigt werden können/sollen


class LogCtrl(wx.TextCtrl):
    @logger.log_it
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=ids.ID_LOGCTRL,
            style=wx.TE_MULTILINE
            | wx.TE_READONLY
            | wx.TE_NOHIDESEL
            | wx.TE_DONTWRAP
            | wx.TE_RICH2,
            name='Loogbook'
        )
        logger.info(f"LOGCTRL = {ids.ID_LOGCTRL}")
        self.toplevel = parent.GetTopLevelParent()
        self.toplevel.Bind(EVT_NEW_ENTRY, self.on_new_entry)
        self.toplevel.Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)

    @logger.log_it
    def on_clear(self, event):
        event.Skip()
        self.Clear()
        wx.PostEvent(self.toplevel, NBPageUnchanged(page=self))

    def on_new_entry(self, event):
        evt = event.item['raw_event']
        for line in evt:
            self.append(line + '\n')
        event.Skip()
        wx.PostEvent(self.toplevel, NBPageChanged(page=self))

    def append(self, line):
        current_text = self.GetValue()
        len_new_text = len(line)
        if len(current_text) + len_new_text >= MAX_LEN:
            # ältesten Text entfernen um Platz zu schaffen
            pos = current_text.find('\n', len_new_text)
            if pos == -1:
                temp_text = current_text[len_new_text + 1:]
            else:
                temp_text = current_text[pos + 1:]
            self.ChangeValue(temp_text)
            self.Refresh()
        self.AppendText(line)
