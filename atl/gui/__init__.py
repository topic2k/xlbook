# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import atexit
import multiprocessing

import wx
from pubsub import pub
from wx.lib.agw import aui

from .logctrl import LogCtrl
from .loglist import Loglist
from .mainbook import Mainbook
from .menu import CreateMenu
from .toolbar import create_debug_pane, create_device_pane
from ..atlevents import ComportStatusEvent, NewEntryEvent
from ..device_NF3000 import Device as Nf3000
from ..ids import ids
from ..logger import get_logger
from .config_dialog import ConfigDialog

logger = get_logger()


class MainFrame(wx.Frame):
    def __init__(
            self,
            args,
            parser_proc,  # parser thread
            parser_proc_cmd,  # command pipe to parser process
            serial_proc,  # serial process
            serial_proc_cmd,  # command pipe to serial process
            event_queue,  # queue for getting evententries from parser process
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
        self.event_queue = event_queue
        self.serial_proc = serial_proc
        self.serial_proc_cmd = serial_proc_cmd
        self.parser_proc = parser_proc
        self.parser_proc_cmd = parser_proc_cmd
        self.pdfsaver = pdfsaver
        self.__stop_main__ = multiprocessing.Event()

        self.cfgdlg = None
        self.serialcfg = None

        self.create_gui()
        self.Refresh()

        self.Bind(wx.EVT_CLOSE, self.on_close)
        self.Bind(wx.EVT_IDLE, self.main)
        self.Bind(wx.EVT_MENU, self.on_config)

        parser_proc_cmd.send(("set_device", Nf3000))
        serial_proc_cmd.send("get_comport_status")

    def main(self, event):
        """ will be called on idle """
        self.check_cmd_pipe(self.serial_proc_cmd)
        self.check_cmd_pipe(self.parser_proc_cmd)
        self.check_event_queue()

    def check_event_queue(self):
        if self.event_queue.empty():
            return
        new_event = self.event_queue.get_nowait()
        if not new_event:
            return
        self.logbook.append(new_event)
        wx.PostEvent(self, NewEntryEvent())

    def error(self):
        logger.warning("Something is wrong")

    def check_cmd_pipe(self, cmd_pipe):
        if cmd_pipe.poll():
            func = None
            args = []
            cmd = cmd_pipe.recv()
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
        wx.PostEvent(self, ComportStatusEvent(status=status))

    def on_close(self, event):
        self.aui_mgr.UnInit()
        event.Skip()

    def init_timer(self):
        """ Start timer for PDF save. """
        logger.debug("init save timer")
        self.dailyTimer = wx.Timer(self, id=ids.ID_SAVE_TIMER)
        # call the timer method on each timer event...
        self.Bind(wx.EVT_TIMER, self.on_timer)
        # and on start of the app.
        self.on_timer(self.dailyTimer)

    def on_timer(self, event=None):
        """
        Will be called from timer event and on first start.
        On each call calculate the time till 00:00 and start
        a timer with that value as intervall.
        """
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

    def create_gui(self):
        logger.debug("create_gui")

        self.aui_mgr = aui_mgr = aui.AuiManager_DCP(
            agwFlags=(
                aui.AUI_MGR_ALLOW_FLOATING
                | aui.AUI_MGR_ALLOW_ACTIVE_PANE
                | aui.AUI_MGR_AUTONB_NO_CAPTION
            )
        )
        aui_mgr.SetManagedWindow(self)
        atexit.register(aui_mgr.UnInit)

        self.logctrl = LogCtrl(self, self.logbook)
        pane_info = (
            aui.AuiPaneInfo()
            .Caption('Ereignisspeicher')
            .Name('EreignisspeicherPane')
            .CaptionVisible(True)
            .Floatable(False)
            .Center()
        )
        self.logbook_pane = self.aui_mgr.AddPane(
            window=self.logctrl,
            arg1=pane_info,
        )
        # aui_mgr.Update()

        # def create_loglist_pane():
        #     loglist = Loglist(self)
        #     self.aui_mgr.AddPane(
        #         window=loglist,
        #         arg1=aui.AuiPaneInfo()
        #             .Caption('Ereignisliste')
        #             .Name('EreignislistePane')
        #             .CaptionVisible(True)
        #             .Floatable(True)
        #             #.NotebookControl(0)
        #             # .CenterPane()
        #         ,
        #         target=self.lb
        #     )
        #     self.aui_mgr.Update()

        self.tb_debug = create_debug_pane(self, aui_mgr)
        self.tb_device = create_device_pane(self, aui_mgr)
        aui_mgr.Update()
        CreateMenu(self)

    def on_config(self, event):
        if not self.cfgdlg:
            # sending the following cmd will in return call on_config2
            self.serial_proc_cmd.send("get_comport_config")

    def on_config2(self, serialcfg):
        self.cfgdlg = ConfigDialog(self, serialcfg)
        self.cfgdlg.Bind(wx.EVT_CLOSE, self.on_config_close)
        self.cfgdlg.Show()

    def on_config_close(self, event):
        if self.cfgdlg:
            self.cfgdlg.Unbind(wx.EVT_CLOSE)
            self.cfgdlg = None
