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
from ..images import get_bitmap

logger = get_logger()


def create_toolbar_debug(parent, aui_mgr):
    tb = aui.AuiToolBar(
        parent,
        ids.ID_TB_DEBUG,
        agwStyle=aui.AUI_TB_OVERFLOW
    )
    tb.SetName('Toolbar_Debug')

    def on_button(event):
        wx.GetApp().ShowInspectionTool()
    btn = wx.Button(tb, label='WIT')
    btn.Bind(wx.EVT_BUTTON, on_button)
    tb.AddControl(control=btn, label='Widget Inspection Tool')

    tb.Realize()
    aui_mgr.AddPane(
        tb,
        aui.AuiPaneInfo().
        Name('Pane_Debug').
        Caption('Debugger').
        Top().
        ToolbarPane().
        Gripper(True).
        CloseButton(False).
        Floatable(False)
    )
    return tb


def create_toolbar_device(parent, aui_mgr):
    tb = aui.AuiToolBar(
        parent,
        ids.ID_TB_DEVICE,
        agwStyle=aui.AUI_TB_OVERFLOW
    )
    tb.SetName('Toolbar_Device')

    def on_checkbox(event):
        event.Skip()
        parent.serial_proc_cmd.send(('set_status', event.IsChecked()))

    def on_comport_status(event):
        event.Skip()
        if event.status:
            tb.SetToolBitmap(
                ids.ID_LOGGING_ON_OFF,
                get_bitmap('control_power_green.png')
            )
        else:
            tb.SetToolBitmap(
                ids.ID_LOGGING_ON_OFF,
                get_bitmap('control_power.png')
            )
        tb.Refresh()

    dev_select = wx.Choice(
        parent=tb,
        name='Toolbar_Device_Selection',
        choices=list(parent.device.keys())
    )
    dev_select.SetSelection(0)
    dev_select.SetInitialSize(dev_select.GetEffectiveMinSize())

    tb.AddControl(control=dev_select, label='Anlagentyp')
    tb.AddCheckTool(
        tool_id=ids.ID_LOGGING_ON_OFF,
        label='protokollieren',
        bitmap=get_bitmap('control_power.png'),
        disabled_bitmap=get_bitmap('control_power_x.png'),
        short_help_string='protokollieren',
        long_help_string='Serielle Schnittstelle verbinden//freigeben'
    )
    tb.Bind(wx.EVT_TOOL, on_checkbox, id=ids.ID_LOGGING_ON_OFF)
    parent.Bind(EVT_COMPORT_STATUS, on_comport_status)

    tb.Realize()
    aui_mgr.AddPane(
        tb,
        aui.AuiPaneInfo().
        Name('Pane_Device').
        Caption('Device').
        Top().
        ToolbarPane().
        Gripper(True).
        CloseButton(False).
        Floatable(False)
    )
    return tb


def create_toolbar_logbook(parent, aui_mgr):
    tb = aui.AuiToolBar(
        parent,
        ids.ID_TB_LOGBOOK,
        agwStyle=aui.AUI_TB_OVERFLOW
    )
    tb.SetName('Toolbar_Logbook')

    tb.AddSimpleTool(
        tool_id=ids.ID_CLEAR_LOG,
        label='Ereignisspeicher/-Liste löschen',
        bitmap=get_bitmap('empty.png'),
        short_help_string='Ereignisspeicher/-Liste löschen',
    )
    tb.AddSimpleTool(
        tool_id=ids.ID_OPEN_LOGFILE,
        label='Ereignisspeicher laden...',
        bitmap=get_bitmap('document_open.png'),
        short_help_string='Ereignisspeicher laden...',
    )
    tb.AddSimpleTool(
        tool_id=ids.ID_SAVE_LOGFILE,
        bitmap=get_bitmap('document_save_as.png'),
        short_help_string='Logbuch speichern...',
        label='Logbuch speichern...',
    )

    tb.Realize()
    aui_mgr.AddPane(
        tb,
        aui.AuiPaneInfo().
        Name('Pane_Logbook').
        Caption('Logbook').
        Top().
        ToolbarPane().
        Gripper(True).
        CloseButton(False).
        Floatable(False)
    )
    return tb
