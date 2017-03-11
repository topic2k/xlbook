# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging

import wx
from pubsub import pub


logger = logging.getLogger('atl.logbook')

MAX_LEN = 50000  # Maximale Anzahl Zeichen die angezeigt werden können/sollen


class LogCtrl(wx.TextCtrl):
    def __init__(self, parent, logbook):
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
        self.logbook = logbook
        self._dirty = False
        pub.subscribe(self.on_new_entry, 'NewEntry')

    def on_new_entry(self):
        for line in self.logbook[-1]['raw_event']:
            self.append(line + '\n')
        self.append('\n')

    def append(self, line):
        self._dirty = True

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
