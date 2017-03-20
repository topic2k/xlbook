# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import multiprocessing

import wx
from wx.lib.mixins.inspection import InspectableApp

from .comport import SerialProcess
from .logger import get_logger
from .parser import ParserProcess
from .pdfsaver import PdfSaver
from .gui import MainFrame

logger = get_logger()


class ATLogger(InspectableApp):
    def __init__(self):
        self.parser_thread = None
        self.serial_proc = None
        self.serial_queue = None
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
        self.serial_proc.join()

        self.parser_proc_cmd.send("stop")
        self.parser_proc.join()

        self.event_queue.close()
        self.event_queue.join_thread()

        self.serial_queue.close()
        self.serial_queue.join_thread()

        return super().OnExit()



