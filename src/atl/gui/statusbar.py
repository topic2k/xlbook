# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx

from .. import ids
from ..images import get_bitmap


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

        self.SetFieldsCount(4)
        # field 0: allgemeiner Statustext / Hilfe
        # field 1: Anzahl gefilteter/gesamter Ereignisse in Logliste
        # field 2: Dateiname Wartungsliste
        # field 3: Fortschrittsbalken (gauge)

        # Sets the fields to be relative widths to each other.
        self.SetStatusWidths([-3, -1, -6, -1])

        # Tooltips for every field
        self.tip = ''
        self._fields = [
            'Allgemeiner Status',
            'Ereignisliste: sichtbare / gesamte Ereignisse',
            'Dateiname der Wartungstabelle',
            ''
        ]

        self.dirty = False
        self.egg_timer = wx.Timer(self)
        self.egg_timer.old_status_text = ''
        self.Bind(wx.EVT_SIZE, self.on_size)
        self.Bind(wx.EVT_IDLE, self.on_idle)
        self.Bind(wx.EVT_TIMER, self.status_text_timed_out, self.egg_timer)

        self.gauge = wx.Gauge(self, wx.ID_ANY, name="StatusBarGauge")
        self.reposition()
        self.gauge.Hide()
        self.pulse_timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_pulse_timer, self.pulse_timer)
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

    def start_pulse(self):
        self.gauge.Show()
        self.gauge.Pulse()
        self.pulse_timer.Start(50)

    def stop_pulse(self):
        self.pulse_timer.Stop()
        self.gauge.SetValue(0)
        self.gauge.Hide()

    def set_gauge_value(self, size):
        if not self.gauge.IsShown():
            self.gauge.Show()
            self.reposition()
        self.gauge.SetValue(size)

    def set_gauge_range(self, gauge_range):
        if not self.gauge.IsShown():
            self.gauge.Show()
        self.gauge.SetRange(gauge_range)
        self.reposition()

    def hide_gauge(self):
        self.gauge.Hide()
        self.reposition()

    def reposition(self):
        # reposition and resize widgets
        if self.GetFieldsCount() < 4:
            return
        
        rect = self.GetFieldRect(3)
        self.gauge.SetPosition((rect.x + 2, rect.y + 2))
        self.gauge.SetSize((rect.width - 4, rect.height - 4))
        self.dirty = False

    # def __del__(self):
    #     self.stop_pulse()
    #     super().__del__()
    #
    def on_size(self, evt):
        evt.Skip()
        self.reposition()  # for normal size events

        # Set a flag so the idle time handler will also do the repositioning.
        # It is done this way to get around a buglet where GetFieldRect is not
        # accurate during the EVT_SIZE resulting from a frame maximize.
        self.dirty = True

    def _on_pulse_timer(self, _):
        self.gauge.Pulse()

    def on_idle(self, evt):
        evt.Skip()
        if self.dirty:
            self.reposition()

    def set_timed_status_text(self, txt="", eggs=5000):
        self.egg_timer.old_status_text = self.GetStatusText(0)
        self.SetStatusText(txt, 0)
        self.egg_timer.Start(milliseconds=eggs, oneShot=True)

    def status_text_timed_out(self, _):
        # noinspection PyUnresolvedReferences
        self.SetStatusText(self.egg_timer.old_status_text, 0)
