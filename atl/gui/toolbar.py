# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging

logger = logging.getLogger('atl.toolbar')

import wx
import wx.lib.agw.aui as aui

from ..ids import ID_WIT


def CreateDebugPane(parent, aui_mgr):
    tb_debug = aui.AuiToolBar(
        parent,
        wx.ID_ANY,
        agwStyle=aui.AUI_TB_OVERFLOW
    )
    tb_debug.SetName(u"DebugToolbar")

    def on_button(event):
        wx.GetApp().ShowInspectionTool()
    btn = wx.Button(tb_debug, label="WIT")
    btn.Bind(wx.EVT_BUTTON, on_button)
    tb_debug.AddControl(btn, "Widget Inspection Tool")

    def on_button(event):
        wx.GetApp().pdfsaver.merge()
    btn = wx.Button(tb_debug, label="merge pdf")
    btn.Bind(wx.EVT_BUTTON, on_button)
    tb_debug.AddControl(btn, "PDF merge")

    tb_debug.Realize()

    aui_mgr.AddPane(
        tb_debug,
        aui.AuiPaneInfo().
            Name("TB_Debug").
            Caption("Debugger").
            Top().
            ToolbarPane().
            Gripper(True).
            CloseButton(False).
            Floatable(False)
    )
    return tb_debug
