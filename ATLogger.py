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

    from atl import ATLogger
    app = ATLogger()
    from atl import MainFrame
    win = MainFrame()
    win.Show()
    app.MainLoop()
