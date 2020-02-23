# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2020 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2020 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#


# Need to call this to freeze the app (py2exe, PyInstaller)
import multiprocessing
multiprocessing.freeze_support()

# import sys
# sys.frozen = True

import warnings
warnings.simplefilter('ignore', DeprecationWarning)

# noinspection PyUnresolvedReferences,PyPackageRequirements
import wx.adv  # this is just to avoid a debug message (Adding duplicate image handler...)

import wx

wx._core.WindowIDRef.__index__ = wx._core.WindowIDRef.__int__  # hack to surpress DeprecationWarnings

from wx.lib.mixins.inspection import InspectableApp

from atl import __app__, __copyright__, __vendor__, __vendor_full__
from atl.gui.mainframe import MainFrame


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

    # import sentry_sdk
    # sentry_sdk.init("https://4c46c39536a545ddaba68338080f6df5@sentry.io/1545467")

    app = ATLogger()
    win = MainFrame()
    win.Show()
    app.MainLoop()


if __name__ == '__main__':
    main()
