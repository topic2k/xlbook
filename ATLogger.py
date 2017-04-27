# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

# import signal  # wenn ohne GUI protokolliert werden soll


if __name__ == '__main__':
    # Need to call this to freeze the app (py2exe, PyInstaller)
    import multiprocessing
    multiprocessing.freeze_support()

    # run the app
    import sys
    from atl.cli import argparser
    cli_args = argparser.parse_args(sys.argv[1:])
    from atl.app import ATLogger
    app = ATLogger(cli_args)
    from atl.gui import MainFrame
    win = MainFrame(cli_args)
    win.Show()
    app.MainLoop()
