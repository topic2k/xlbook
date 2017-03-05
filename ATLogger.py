# -*- coding: utf-8 -*-

# import signal  # wenn ohne GUI protokolliert werden soll
import multiprocessing
from atl import ATLogger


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
    multiprocessing.freeze_support()

    # run the app
    main()
