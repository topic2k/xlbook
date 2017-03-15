# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging

import wx
import wx.lib.agw.aui as aui
from pubsub import pub

from ..ids import ids


logger = logging.getLogger('atl.toolbar')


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


def create_device_pane(parent, aui_mgr):
    tb = aui.AuiToolBar(
        parent,
        ids.ID_PANE_DEVICE,
        agwStyle=aui.AUI_TB_OVERFLOW
    )
    tb.SetName(u"Toolbar_Device")

    def on_checkbox(event):
        pub.sendMessage(topicName='ToggleComport', state=event.IsChecked())

    btn = wx.CheckBox(tb, label="ComportOnOff")
    btn.Bind(wx.EVT_CHECKBOX, on_checkbox)
    tb.AddControl(btn, "Comport On Off")

    def on_comport_status(state):
        print("comport state is now "+ str(state))
        btn.SetValue(state)

    pub.subscribe(on_comport_status, "ComportStatus")
    pub.sendMessage('GetComportStatus')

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
