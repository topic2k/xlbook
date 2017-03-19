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
from .ids import ids
from .parser import ParserThread
from .pdfsaver import PdfSaver
from .logger import get_logger
from.events import ComportStatusEvent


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

        # start the thread for device event parsing
        self.parser_thread = ParserThread(serial_queue)
        self.parser_thread.start()

        # start the serial receiver process
        self.serial_proc_cmd, cmd_comport = multiprocessing.Pipe()
        self.serial_proc = SerialProcess(serial_queue, cmd_comport)
        self.serial_proc.start()

        win = MainFrame(
            self.parser_thread,
            self.serial_proc,
            self.serial_proc_cmd,
            self.logbook,
            self.pdfsaver
        )
        win.Show()
        win.init_timer()  # start timer for pdf save

        return True

    def OnExit(self):
        self.serial_proc_cmd.send("stop")
        self.serial_proc.join()

        self.parser_thread.stop()
        self.parser_thread.join()

        self.serial_queue.close()
        self.serial_queue.join_thread()

        return super().OnExit()


class MainFrame(wx.Frame, CreateGui):
    def __init__(
            self,
            parser_thread,  # parser thread
            serial_proc,  # serial process
            serial_proc_cmd,  # command pipe to serial process
            logbook,  # list of events
            pdfsaver  # class to save eventlist as pdf
    ):
        super().__init__(
            parent=None,
            title="ATLogger 3.0",
            size=(800, 600)
        )
        logger.info('MainFrame init')

        self.logbook = logbook
        self.serial_proc = serial_proc
        self.serial_proc_cmd = serial_proc_cmd
        self.parser_thread = parser_thread
        self.pdfsaver = pdfsaver
        self.__stop_main = multiprocessing.Event()

        self.create_gui()
        self.Refresh()

        self.Bind(wx.EVT_CLOSE, self.on_close)
        self.Bind(EVT_NEW_ENTRY, self.on_new_event)
        self.Bind(wx.EVT_IDLE, self.main)
        self.parser_thread.set_device(Nf3000(self))
        serial_proc_cmd.send("get_comport_status")

    def error(self):
        self.log.warning("Something is wrong")

    def main(self, event):
        if self.serial_proc_cmd.poll():
            func = None
            args = []
            cmd = self.serial_proc_cmd.recv()
            if isinstance(cmd, (list, tuple)):
                cmd, args = cmd[0], cmd[1:]
            if callable(cmd):
                if type(cmd) == type:
                    # cmd is a class
                    pass
                else:
                    # cmd is a function
                    func = cmd
            else:
                func = getattr(self, cmd, self.error)
            if func:
                func(*args)

    def on_comport_status(self, status):
        logger.info("on_comport_status")
        #pub.sendMessage("comport_status", status=status)
        wx.PostEvent(self, ComportStatusEvent(status=status))


    def on_close(self, event):
        self.aui_mgr.UnInit()
        event.Skip()

    def on_new_event(self, event):
        self.logbook.append(event.item)
        pub.sendMessage(topicName='NewEntry')

    def init_timer(self):
        logger.debug("init save timer")
        self.dailyTimer = wx.Timer(self, id=ids.ID_SAVE_TIMER)
        self.Bind(wx.EVT_TIMER, self.on_timer)
        self.on_timer(self.dailyTimer)

    def on_timer(self, event=None):
        logger.debug("on timer")
        if event and event.GetId() == ids.ID_SAVE_TIMER:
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

