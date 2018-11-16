# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

# import signal  # wenn ohne GUI protokolliert werden soll

import wx

if __name__ == '__main__':
    # Need to call this to freeze the app (py2exe, PyInstaller)
    import multiprocessing
    multiprocessing.freeze_support()

    from atl.app import ATLogger
    app = ATLogger()

    # from atl.utils import get_data_dir
    # import cgitb
    # cgitb.enable(display=0, logdir=get_data_dir(), context=10, format="text")

    from atl.gui.mainframe import MainFrame
    win = MainFrame()
    win.Show()
    app.MainLoop()
