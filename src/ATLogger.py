# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from wx.lib.mixins.inspection import InspectableApp

from atl import __app__, __copyright__, __vendor__, __vendor_full__


class ATLogger(InspectableApp):
    def __init__(self):
        super().__init__(redirect=False)
        self.locale = wx.Locale(wx.LANGUAGE_GERMAN)

        self.SetAppDisplayName(__app__ + "  " + __copyright__)
        self.SetAppName(__app__)
        self.SetVendorName(__vendor__)
        self.SetVendorDisplayName(__vendor_full__)

    def get_config(self):
        return self.GetTopWindow().get_config()


def main():
    # Need to call this to freeze the app (py2exe, PyInstaller)
    import multiprocessing
    multiprocessing.freeze_support()

    # import sentry_sdk
    # sentry_sdk.init("https://4c46c39536a545ddaba68338080f6df5@sentry.io/1545467")

    # noinspection PyUnresolvedReferences,PyPackageRequirements
    import wx.adv  # this is just to avoid a debug message (Adding duplicate image handler...)

    app = ATLogger()
    from atl.gui.mainframe import MainFrame
    win = MainFrame()
    win.Show()
    app.MainLoop()


if __name__ == '__main__':
    main()
