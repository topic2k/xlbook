# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

# pip install -U --pre -f https://wxpython.org/Phoenix/snapshot-builds/ wxPython
# import signal  # wenn ohne GUI protokolliert werden soll


if __name__ == '__main__':
    # Need to call this to freeze the app (py2exe, PyInstaller)
    import multiprocessing
    multiprocessing.freeze_support()

    import sentry_sdk
    sentry_sdk.init("https://cd157bce8b8e4a71a8fc70e3c3a0bc26@sentry.io/1427344")

    from atl.app import ATLogger
    app = ATLogger()

    # from atl.utils import get_data_dir
    # import cgitb
    # cgitb.enable(display=0, logdir=get_data_dir(), context=10, format="text")

    from atl.gui.mainframe import MainFrame
    win = MainFrame()
    win.Show()
    app.MainLoop()
