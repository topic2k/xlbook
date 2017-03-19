# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

# import signal  # wenn ohne GUI protokolliert werden soll


def main():
    # wenn ohne GUI protokolliert werden soll
    # def signal_handler(sig, frame):
    #     # Ctrl+C pressed
    #     _prog_stop.set()
    # signal.signal(signal.SIGINT, signal_handler)
    #
    # while not _prog_stop.isSet():
    #     pass

    app = ATLogger()
    app.MainLoop()


if __name__ == '__main__':
    # Need to call this to freeze the app (py2exe, PyInstaller)
    import multiprocessing
    multiprocessing.freeze_support()

    # run the app
    from atl import ATLogger
    main()
