import wx
import wx.adv
#from wx.lib.mixins.inspection import InspectableApp


class MainFrame(wx.Frame):
    def __init__(self):
        super(MainFrame, self).__init__(None, title='Test App (Ctrl-Alt-I  =  WIT)')

        self.panel = wx.Panel(self)

        self.dtpicker = wx.adv.DatePickerCtrl(self.panel, wx.ID_ANY) #, style=wx.adv.DP_DROPDOWN)

        self.szr = wx.BoxSizer(wx.VERTICAL)
        self.szr.Add(self.dtpicker, 1, wx.EXPAND)
        self.panel.SetSizerAndFit(self.szr)


if __name__ == '__main__':
    #app = InspectableApp()
    app = wx.App()
    win = MainFrame()
    win.Show()
    app.MainLoop()
