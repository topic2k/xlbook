# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

# the original code is from pywin32
# win32/Demos/win32gui_devicenotify.py
# https://github.com/mhammond/pywin32/blob/main/win32/Demos/win32gui_devicenotify.py

import win32con
import win32file
import win32gui
import wx
import wx.lib.newevent

from . import win32gui_struct
from .atlevents import PortChangeEvent

# These device GUIDs are from Ioevent.h in the Windows SDK.  Ideally they
# could be collected somewhere for pywin32...
GUID_DEVINTERFACE_USB_DEVICE = "{A5DCBF10-6530-11D2-901F-00C04FB951ED}"


class PortWatcher(wx.EvtHandler):
    def __init__(self, wx_win):
        super().__init__()
        self.wx_win = wx_win
        self.hwnd = None
        self.wc = None
        self.Bind(wx.EVT_IDLE, self.on_idle)

    @staticmethod
    def on_idle(_):
        win32gui.PumpWaitingMessages()

    def on_device_change(self, _, __, wp, lp):
        # Unpack the 'lp' into the appropriate DEV_BROADCAST_* structure,
        # using the self-identifying data inside the DEV_BROADCAST_HDR.
        info = win32gui_struct.UnpackDEV_BROADCAST(lp)
        if wp == win32con.DBT_DEVICEARRIVAL and info.devicetype == win32con.DBT_DEVTYP_PORT:
            evt = PortChangeEvent(id=wx.NewIdRef(), port=info.name, status='connected')
            evt.SetEventObject(self)
            wx.QueueEvent(self.wx_win, evt)
        elif wp == win32con.DBT_DEVICEREMOVECOMPLETE and info.devicetype == win32con.DBT_DEVTYP_PORT:
            evt = PortChangeEvent(id=wx.NewIdRef(), port=info.name, status='disconnected')
            evt.SetEventObject(self)
            wx.QueueEvent(self.wx_win, evt)
        elif wp == win32con.DBT_DEVICEQUERYREMOVE and info.devicetype == win32con.DBT_DEVTYP_HANDLE:
            # Our handle is stored away in the structure - just close it
            win32file.CloseHandle(info.handle)
            # and cancel our notifications - if it gets plugged back in we get
            # the same notification and try and close the same handle...
            win32gui.UnregisterDeviceNotification(info.hdevnotify)
        return True

    def register_device_notifications(self):
        self.wc = wc = win32gui.WNDCLASS()
        wc.lpszClassName = 'atl_port_watcher'
        wc.style = win32con.CS_GLOBALCLASS | win32con.CS_VREDRAW | win32con.CS_HREDRAW
        wc.hbrBackground = win32con.COLOR_WINDOW+1
        wc.lpfnWndProc = {win32con.WM_DEVICECHANGE: self.on_device_change}
        win32gui.RegisterClass(wc)
        self.hwnd = hwnd = win32gui.CreateWindow(
            wc.lpszClassName,
            'Watching for COM-ports',
            # no need for it to be visible.
            win32con.WS_CAPTION,
            100, 100, 900, 900, 0, 0, 0, None
        )

        hdevs = []
        # Watch for all USB device notifications
        fltr = win32gui_struct.PackDEV_BROADCAST_DEVICEINTERFACE(GUID_DEVINTERFACE_USB_DEVICE)
        hdev = win32gui.RegisterDeviceNotification(
            hwnd,
            fltr,
            win32con.DEVICE_NOTIFY_WINDOW_HANDLE
        )
        hdevs.append(hdev)

    def unregister_device_notifications(self):
        win32gui.PumpWaitingMessages()
        if self.hwnd and win32gui.IsWindow(self.hwnd):
            win32gui.DestroyWindow(self.hwnd)
        self.hwnd = None
        if self.wc:
            try:
                win32gui.UnregisterClass(self.wc.lpszClassName, None)
            except Exception:
                pass
            self.wc = None
