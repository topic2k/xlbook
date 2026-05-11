# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx.lib.newevent

# noinspection DuplicatedCode
AppMsgEvent, EVT_APP_MSG = wx.lib.newevent.NewCommandEvent()
ComportStatusEvent, EVT_COMPORT_STATUS = wx.lib.newevent.NewCommandEvent()
NtfyStatusEvent, EVT_NTFY_STATUS = wx.lib.newevent.NewCommandEvent()
DeviceDisabledEvent, EVT_DEVICE_DISABLED = wx.lib.newevent.NewCommandEvent()
DeviceEnabledEvent, EVT_DEVICE_ENABLED = wx.lib.newevent.NewCommandEvent()
EvaluateEvent, EVT_EVALUATE = wx.lib.newevent.NewCommandEvent()
MGFromPrint, EVT_MG_FROM_PRINT = wx.lib.newevent.NewCommandEvent()
# noinspection DuplicatedCode
NBPageChanged, EVT_NB_PAGE_CHANGED = wx.lib.newevent.NewCommandEvent()
NBPageUnchanged, EVT_NB_PAGE_UNCHANGED = wx.lib.newevent.NewCommandEvent()
NewEntryEvent, EVT_NEW_ENTRY = wx.lib.newevent.NewCommandEvent()
PortChangeEvent, EVT_PORT_CHANGE = wx.lib.newevent.NewCommandEvent()
ResultEvent, EVT_RESULT = wx.lib.newevent.NewCommandEvent()
SerialRxEvent, EVT_SERIAL_RX = wx.lib.newevent.NewCommandEvent()