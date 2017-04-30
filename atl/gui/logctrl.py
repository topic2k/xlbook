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
        self.dirty = False
        self.toplevel = parent.GetTopLevelParent()
        self.Bind(wx.EVT_IDLE, self.on_idle)
        self.toplevel.Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)

    def append_text(self, txt):
        self.AppendText(txt)
        if not self.dirty:
            self.dirty = True
            wx.PostEvent(self.toplevel, NBPageChanged(page=self))

    @logger.log_it
    def on_clear(self, event):
        event.Skip()
        self.Clear()
        self.dirty = False
        wx.PostEvent(self.toplevel, NBPageUnchanged(page=self))

    def on_idle(self, event):
        current_text = self.GetValue()
        txt_len = len(current_text)
        if txt_len >= MAX_LEN:
            # ältesten Text entfernen um Platz zu schaffen
            strt = max(0, txt_len - MAX_LEN)
            pos = current_text.find('\n', strt)
            if pos == -1:
                temp_text = current_text[strt + 1:]
            else:
                temp_text = current_text[pos + 1:]
            self.ChangeValue(temp_text)
            self.Refresh()
        event.Skip()

    def save(self, fname):
        with open(fname, 'w') as fh:
            fh.write(self.GetValue())
        self.dirty = False
        wx.PostEvent(self.toplevel, NBPageUnchanged(page=self))
        sb = self.toplevel.GetStatusBar()
        sb.SetStatusText(fname, ids.SB_LOGFILE)
        sb.set_tooltip(
            f'Datei für Ereignisspeicher:  {fname}',
            ids.SB_LOGFILE
        )
