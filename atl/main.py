# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging
import multiprocessing

import wx
from pubsub import pub
from wx.lib.mixins.inspection import InspectableApp

from .atlevents import EVT_NEW_ENTRY
from .comport import SerialProcess
from .device_NF3000 import Device as Nf3000
from .gui import CreateGui
from .ids import ID_SAVE_TIMER
from .parser import ParserThread
from .pdfsaver import PdfSaver

logger = logging.getLogger("atl")
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter(
    '%(asctime)s - %(filename)s:%(lineno)d - %(processName)s:%(threadName)s - '
    '%(levelname)s - %(message)s'
)

# fh = logging.FileHandler("threading.log")
# fh.setFormatter(formatter)
# logger.addHandler(fh)

sh = logging.StreamHandler()
sh.setFormatter(formatter)
logger.addHandler(sh)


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

        # start the thread for device event parsing
        self.parser_thread = ParserThread(serial_queue)
        self.parser_thread.start()

        # start the serial receiver process
        self.serial_proc = SerialProcess(serial_queue)

        win = MainFrame(
            self.parser_thread,
            self.serial_proc,
            self.logbook,
            self.pdfsaver
        )
        win.Show()
        win.init_timer()  # start timer for pdf save

        return True

    def OnExit(self):
        self.serial_proc.close_comport()
        self.serial_proc.stop()
        self.serial_proc.process.join()

        self.parser_thread.stop()
        self.parser_thread.join()

        self.serial_queue.close()
        self.serial_queue.join_thread()

        return super().OnExit()


class MainFrame(wx.Frame, CreateGui):
    def __init__(self, parser_thread, serial_proc, logbook, pdfsaver):
        super().__init__(
            parent=None,
            title="ATLogger 3.0",
            size=(800, 600)
        )
        logger.info('MainFrame init')

        self.logbook = logbook
        self.serial_proc = serial_proc
        self.parser_thread = parser_thread
        self.pdfsaver = pdfsaver

        self.create_gui()
        self.Refresh()

        self.Bind(wx.EVT_CLOSE, self.on_close)
        self.Bind(EVT_NEW_ENTRY, self.on_new_event)

        parser_thread.set_device(Nf3000(self))

    def on_close(self, event):
        self.aui_mgr.UnInit()
        event.Skip()

    def on_new_event(self, event):
        self.logbook.append(event.item)
        pub.sendMessage(topicName='NewEntry')

    def init_timer(self):
        logger.debug("init save timer")
        self.dailyTimer = wx.Timer(self, id=ID_SAVE_TIMER)
        self.Bind(wx.EVT_TIMER, self.on_timer)
        self.on_timer(self.dailyTimer)

    def on_timer(self, event=None):
        logger.debug("on timer")
        if event and event.GetId() == ID_SAVE_TIMER:
            if isinstance(event, wx.TimerEvent):
                pub.sendMessage('DailyTimer')
            ms = (
                # alle x Sekunden
                wx.TimeSpan().Seconds(30)

                # Täglich um 00:00 Uhr
                # wx.DateTime().Today()
                # + wx.DateSpan(days=1)
                # - wx.DateTime().Now()
            )
            self.dailyTimer.Start(ms.GetMilliseconds(), wx.TIMER_ONE_SHOT)

