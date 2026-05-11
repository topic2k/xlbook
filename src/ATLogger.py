# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#


# Need to call this to freeze the app (py2exe, PyInstaller)
import multiprocessing
multiprocessing.freeze_support()

# import sys
# sys.frozen = True

from atl import __app__, __copyright__, __vendor__, __vendor_full__, __version__
from atl.cli import cli_args
# import sentry_sdk
#
#
# sentry_sdk.init(
#     dsn="https://4c46c39536a545ddaba68338080f6df5@o194806.ingest.sentry.io/1545467",
#     release=__version__,
#     send_default_pii=True,
#     # enable_tracing=True,
#     # Set traces_sample_rate to 1.0 to capture 100%
#     # of transactions for performance monitoring.
#     # We recommend adjusting this value in production.
#     traces_sample_rate=1.0,
# )
# from sentry_sdk import capture_message
# capture_message('Starting ATLogger')

import wx
from wx.lib.mixins.inspection import InspectableApp
from atl.gui.mainframe import MainFrame
import logging
from atl.logger import init_file_logging, set_loglevel

try:
    import pyodbc
except ImportError:
    import pypyodbc as pyodbc

# import pypyodbc
# import sys
# sys.modules['pyodbc'] = pypyodbc


class ATLogger(InspectableApp):
    def __init__(self):
        super().__init__(redirect=False)
        self.locale = wx.Locale(wx.LANGUAGE_GERMAN)

        self.SetAppDisplayName(__app__ + "  " + __copyright__)
        self.SetAppName(__app__)
        self.SetVendorName(__vendor__)
        self.SetVendorDisplayName(__vendor_full__)

        # Logging initialisieren, nachdem wx.App bereit ist
        init_file_logging()

    def get_config(self):
        return self.GetTopWindow().get_config()


def main():

    app = ATLogger()
    if cli_args.debug:
        try:
            set_loglevel(logging.DEBUG)
            root = logging.getLogger()
            if not root.handlers:
                sh = logging.StreamHandler()
                sh.setLevel(logging.DEBUG)
                fmt = logging.Formatter('%(asctime)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s')
                sh.setFormatter(fmt)
                root.addHandler(sh)
            root.setLevel(logging.DEBUG)
        except Exception:
            pass
    logging.info(f'ATLogger {__version__} gestartet')
    win = MainFrame()
    win.Show()
    app.MainLoop()


if __name__ == '__main__':
    main()
