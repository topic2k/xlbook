# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx.lib.newevent

ResultEvent, EVT_RESULT = wx.lib.newevent.NewEvent()
SerialRxEvent, EVT_SERIAL_RX = wx.lib.newevent.NewEvent()
EvaluateEvent, EVT_EVALUATE = wx.lib.newevent.NewEvent()
NewEntryEvent, EVT_NEW_ENTRY = wx.lib.newevent.NewEvent()
MGFromPrint, EVT_MG_FROM_PRINT = wx.lib.newevent.NewEvent()
AppMsgEvent, EVT_APP_MSG = wx.lib.newevent.NewEvent()
DeviceEnabledEvent, EVT_DEVICE_ENABLED = wx.lib.newevent.NewEvent()
DeviceDisabledEvent, EVT_DEVICE_DISABLED = wx.lib.newevent.NewEvent()
ComportStatusEvent, EVT_COMPORT_STATUS = wx.lib.newevent.NewEvent()
NBPageChanged, EVT_NB_PAGE_CHANGED = wx.lib.newevent.NewEvent()
NBPageUnchanged, EVT_NB_PAGE_UNCHANGED = wx.lib.newevent.NewEvent()

