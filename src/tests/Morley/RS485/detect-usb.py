# the original code is from pywin32
# win32/Demos/win32gui_devicenotify.py
# https://github.com/mhammond/pywin32/blob/main/win32/Demos/win32gui_devicenotify.py

import win32con
import win32file
import win32gui
import win32gui_struct
import wx
import wx.lib.newevent


# These device GUIDs are from Ioevent.h in the Windows SDK.  Ideally they
# could be collected somewhere for pywin32...
GUID_DEVINTERFACE_USB_DEVICE = "{A5DCBF10-6530-11D2-901F-00C04FB951ED}"


class DeviceWatcher(wx.EvtHandler):
    def __init__(self, wx_win):
        super().__init__()
        self.wx_win = wx_win
        self.hwnd = None
        self.wc = None
        self.Bind(wx.EVT_IDLE, self.on_idle)

    def on_device_change(self, wnd, msg, wp, lp):
        # Unpack the 'lp' into the appropriate DEV_BROADCAST_* structure,
        # using the self-identifying data inside the DEV_BROADCAST_HDR.
        info = win32gui_struct.UnpackDEV_BROADCAST(lp)
        # print("Device change notification:", wp, str(info))
        if wp == win32con.DBT_DEVICEARRIVAL and info.devicetype == win32con.DBT_DEVTYP_PORT:
            evt = PortChangeEvent(id=wx.NewIdRef(), port=info.friendly_name.decode('latin1'), status='connected')
            evt.SetEventObject(self)
            wx.QueueEvent(self.wx_win, evt)
        elif wp == win32con.DBT_DEVICEREMOVECOMPLETE and info.devicetype == win32con.DBT_DEVTYP_PORT:
            evt = PortChangeEvent(id=wx.NewIdRef(), port=info.friendly_name.decode('latin1'), status='disconnected')
            evt.SetEventObject(self)
            wx.QueueEvent(self.wx_win, evt)
        elif wp == win32con.DBT_DEVICEQUERYREMOVE and info.devicetype == win32con.DBT_DEVTYP_HANDLE:
            # Our handle is stored away in the structure - just close it
            win32file.CloseHandle(info.handle)
            # and cancel our notifications - if it gets plugged back in we get
            # the same notification and try and close the same handle...
            win32gui.UnregisterDeviceNotification(info.hdevnotify)
        return True

    def test_device_notifications(self):
        self.wc = wc = win32gui.WNDCLASS()
        wc.lpszClassName = 'test_devicenotify'
        wc.style = win32con.CS_GLOBALCLASS | win32con.CS_VREDRAW | win32con.CS_HREDRAW
        wc.hbrBackground = win32con.COLOR_WINDOW+1
        wc.lpfnWndProc = {win32con.WM_DEVICECHANGE: self.on_device_change}
        class_atom = win32gui.RegisterClass(wc)
        self.hwnd = hwnd = win32gui.CreateWindow(
            wc.lpszClassName,
            'Testing some devices',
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

    @staticmethod
    def on_idle(_):
        win32gui.PumpWaitingMessages()

    def close(self):
        win32gui.PumpWaitingMessages()
        win32gui.DestroyWindow(self.hwnd)
        win32gui.UnregisterClass(self.wc.lpszClassName, None)


def on_port_change(evt):
    evt.Skip()
    print(evt.port, evt.status)


if __name__ == '__main__':
    # optionally pass device/directory names to watch for notifications.
    # Eg, plug in a USB device - assume it connects as E: - then execute:
    # % win32gui_devicenotify.py E:
    # Then remove and insert the device.
    # test_device_notifications()
    a = wx.App()
    f = wx.Frame(None, -1, "")
    PortChangeEvent, EVT_PORT_CHANGE = wx.lib.newevent.NewCommandEvent()

    txt = wx.StaticText(f, -1, "Hello World!")
    watch = DeviceWatcher(f)
    f.Bind(EVT_PORT_CHANGE, on_port_change)
    f.Show()
    wx.CallAfter(watch.test_device_notifications)
    a.MainLoop()


    watch.close()

    print('done')
