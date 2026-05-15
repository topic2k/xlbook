# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx

from .. import ids


class Fields:
    def __init__(self, pane, tip=''):
        self.pane = pane
        self.tip = tip


class CustomStatusBar(wx.StatusBar):
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=ids.ID_STATUSBAR,
            style=wx.STB_ELLIPSIZE_START
            | wx.FULL_REPAINT_ON_RESIZE
            | wx.STB_SIZEGRIP,
            name='CustomStatusBar'
        )

        self.SetFieldsCount(3)
        # field 0: allgemeiner Statustext / Hilfe
        # field 1: Anzahl gefilteter/gesamter Ereignisse in Logliste
        # field 2: Dateiname Wartungsliste

        # Sets the fields to be relative widths to each other.
        self.SetStatusWidths([-4, -1, -5])

        # Tooltips for every field
        self.tip = ''
        self._fields = [
            'Allgemeiner Status',
            'Ereignisliste: sichtbare / gesamte Ereignisse',
            'Dateiname der Wartungstabelle'
        ]

        self.egg_timer = wx.Timer(self)
        self.egg_timer.old_status_text = ''
        self.Bind(wx.EVT_TIMER, self.status_text_timed_out, self.egg_timer)
        self.Bind(wx.EVT_MOTION, self.on_mouse_motion)

    def on_mouse_motion(self, event):
        x, y = event.GetPosition()
        top = 0
        left = 0
        for idx in range(self.GetFieldsCount()):
            rect = self.GetFieldRect(idx)
            if top < y < top + rect.Height:
                ypos = True
            else:
                ypos = False
            if left < x < left + rect.Width:
                xpos = True
            else:
                left += rect.Width
                xpos = False
            if ypos and xpos:
                if self.tip != self._fields[idx]:
                    self.tip = self._fields[idx]
                    self.SetToolTip(self._fields[idx])
                break
        event.Skip()

    def set_tooltip(self, tip, idx=0):
        self._fields[idx] = tip

    def set_timed_status_text(self, txt="", eggs=5000):
        # Wenn bereits ein temporärer Text angezeigt wird, den ursprünglichen
        # Text NICHT überschreiben — sonst geht er verloren.
        if not self.egg_timer.IsRunning():
            self.egg_timer.old_status_text = self.GetStatusText(0)
        self.SetStatusText(txt, 0)
        self.egg_timer.Start(milliseconds=eggs, oneShot=True)

    def status_text_timed_out(self, _):
        # noinspection PyUnresolvedReferences
        self.SetStatusText(self.egg_timer.old_status_text, 0)
        self.egg_timer.old_status_text = ''
