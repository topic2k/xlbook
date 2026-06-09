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
from atl.single_instance import acquire_single_instance
from atl.url_protocol import register_current_url_protocol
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

    if getattr(cli_args, 'background_service', False):
        from atl.background_service import main as run_service
        return run_service(cli_args.startup_args)

    if getattr(cli_args, 'tray', False):
        from atl.tray_app import main as run_tray
        return run_tray(cli_args.startup_args)

    single_instance = acquire_single_instance(cli_args.startup_args, bypass=cli_args.new_instance)
    if not single_instance.is_primary:
        return 0

    register_current_url_protocol()

    app = ATLogger()

    # Globalen Exception-Handler installieren (nach wx.App-Erstellung,
    # damit get_crash_dir() auf wx.StandardPaths zugreifen kann).
    from atl.crash_handler import install as install_crash_handler
    install_crash_handler()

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
    if single_instance.server is not None:
        single_instance.server.set_message_handler(lambda argv: wx.CallAfter(win.handle_single_instance_args, argv))
    win.Show()
    wx.CallAfter(win.handle_single_instance_args, cli_args.startup_args)
    try:
        app.MainLoop()
    finally:
        if single_instance.server is not None:
            single_instance.server.close()
    return 0


if __name__ == '__main__':
    main()
