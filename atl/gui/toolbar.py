# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
import wx.lib.agw.aui as aui
from pubsub import pub

from ..atlevents import EVT_COMPORT_STATUS
from ..ids import ids
from ..logger import get_logger

logger = get_logger()


def create_debug_pane(parent, aui_mgr):
    tb = aui.AuiToolBar(
        parent,
        ids.ID_PANE_DEBUG,
        agwStyle=aui.AUI_TB_OVERFLOW
    )
    tb.SetName(u"Toolbar_Debug")

    def on_button(event):
        wx.GetApp().ShowInspectionTool()
    btn = wx.Button(tb, label="WIT")
    btn.Bind(wx.EVT_BUTTON, on_button)
    tb.AddControl(btn, "Widget Inspection Tool")

    def on_button(event):
        wx.GetApp().pdfsaver.merge()
    btn = wx.Button(tb, label="merge pdf")
    btn.Bind(wx.EVT_BUTTON, on_button)
    tb.AddControl(btn, "PDF merge")

    def on_button(event):
        pub.sendMessage('DailyTimer')
    btn = wx.Button(tb, label="save pdf")
    btn.Bind(wx.EVT_BUTTON, on_button)
    tb.AddControl(btn, "save PDF")

    tb.Realize()

    aui_mgr.AddPane(
        tb,
        aui.AuiPaneInfo().
            Name("Pane_Debug").
            Caption("Debugger").
            Top().
            ToolbarPane().
            Gripper(True).
            CloseButton(False).
            Floatable(False)
    )
    return tb


class DevicePane(aui.AuiToolBar):
    pass


def create_device_pane(parent, aui_mgr):
    tb = aui.AuiToolBar(
        parent,
        ids.ID_PANE_DEVICE,
        agwStyle=aui.AUI_TB_OVERFLOW
    )
    tb.SetName(u"Toolbar_Device")

    btn = add_comport_onoff(parent, tb)
    tb.AddControl(btn, "Comport On Off")
    tb.Realize()

    aui_mgr.AddPane(
        tb,
        aui.AuiPaneInfo().
            Name("Pane_Device").
            Caption("Device").
            Top().
            ToolbarPane().
            Gripper(True).
            CloseButton(False).
            Floatable(False)
    )
    return tb


def add_comport_onoff(parent, tb):
    def on_checkbox(event):
        parent.serial_proc_cmd.send(("set_status", event.IsChecked()))

    def on_comport_status(event):
        btn.SetValue(event.status)

    parent.btn = btn = wx.CheckBox(tb, label="ComportOnOff")
    btn.Bind(wx.EVT_CHECKBOX, on_checkbox)
    parent.Bind(EVT_COMPORT_STATUS, on_comport_status)
    return btn
