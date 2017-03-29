# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import multiprocessing
import os
import sys

import wx
from wx.lib.mixins.inspection import InspectableApp

from .comport import SerialProcess
from .gui import MainFrame
from .logger import get_logger
from .parser import ParserProcess
from .pdfsaver import PdfSaver


logger = get_logger()


# Module multiprocessing is organized differently in Python 3.4+
try:
    # Python 3.4+
    if sys.platform.startswith('win'):
        import multiprocessing.popen_spawn_win32 as forking
    else:
        import multiprocessing.popen_fork as forking
except ImportError:
    import multiprocessing.forking as forking

if sys.platform.startswith('win'):
    # First define a modified version of Popen.
    class _Popen(forking.Popen):
        def __init__(self, *args, **kw):
            if hasattr(sys, 'frozen'):
                # We have to set original _MEIPASS2 value from sys._MEIPASS
                # to get --onefile mode working.
                os.putenv('_MEIPASS2', sys._MEIPASS)
            try:
                super(_Popen, self).__init__(*args, **kw)
            finally:
                if hasattr(sys, 'frozen'):
                    # On some platforms (e.g. AIX) 'os.unsetenv()' is not
                    # available. In those cases we cannot delete the variable
                    # but only set it to the empty string. The bootloader
                    # can handle this case.
                    if hasattr(os, 'unsetenv'):
                        os.unsetenv('_MEIPASS2')
                    else:
                        os.putenv('_MEIPASS2', '')

    # Second override 'Popen' class with our modified version.
    forking.Popen = _Popen


class ATLogger(InspectableApp):
    def __init__(self, args=None):
        self.parser_thread = None
        self.serial_proc = None
        self.serial_queue = None
        self.args = args
        super().__init__(redirect=None, filename=None)
        self.locale = wx.Locale(wx.LANGUAGE_GERMAN)

    def OnInit(self):
        logger.info('OnInit')

        self.logbook = []
        self.pdfsaver = PdfSaver(self.logbook)

        self.serial_queue = serial_queue = multiprocessing.Queue()
        self.event_queue = event_queue = multiprocessing.Queue()

        # start the thread for device event parsing
        self.parser_proc_cmd, cmd_parser = multiprocessing.Pipe()
        self.parser_proc = ParserProcess(serial_queue, cmd_parser, event_queue)
        self.parser_proc.start()

        # start the serial receiver process
        self.serial_proc_cmd, cmd_comport = multiprocessing.Pipe()
        self.serial_proc = SerialProcess(serial_queue, cmd_comport)
        self.serial_proc.start()

        win = MainFrame(
            self.args,
            self.parser_proc,
            self.parser_proc_cmd,
            self.serial_proc,
            self.serial_proc_cmd,
            event_queue,
            self.logbook,
            self.pdfsaver
        )
        win.Show()
        win.init_timer()  # start timer for pdf save

        return True

    def OnExit(self):
        self.serial_proc_cmd.send("stop")
        if self.serial_proc:
            self.serial_proc.join()

        self.parser_proc_cmd.send("stop")
        if self.parser_proc:
            self.parser_proc.join()

        self.event_queue.close()
        self.event_queue.join_thread()

        self.serial_queue.close()
        self.serial_queue.join_thread()

        return super().OnExit()
