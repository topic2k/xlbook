# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import atexit
import multiprocessing
import os
import sys

import wx
from pubsub import pub
from wx.lib.agw import aui

from .config_dialog import ConfigDialog
from .logctrl import LogCtrl
from .loglist import Loglist
from .mainbook import Mainbook
from .menu import get_menubar
from .toolbar import (
    create_toolbar_debug,
    create_toolbar_device,
    create_toolbar_logbook,
    create_toolbar_service,
    create_toolbar_search,
    create_toolbar_tools,
)
from ..metadata import __app__, __copyright__, __vendor__, __version__
from ..atlevents import ComportStatusEvent, NewEntryEvent
from ..comport import SerialProcess
from ..devices import Devices
from ..ids import ids
from ..logger import get_logger
from ..parser import ParserProcess
from ..pdfsaver import PdfSaver

log = get_logger()


# ----------------------------------------------------------------------------
# The following code is needed for pyinstaller --onefile
# https://github.com/pyinstaller/pyinstaller/wiki/Recipe-Multiprocessing
#
# Module multiprocessing is organized differently in Python 3.4+
if sys.platform.startswith('win'):
    import multiprocessing.popen_spawn_win32 as forking
else:
    import multiprocessing.popen_fork as forking

if sys.platform.startswith('win'):
    # First define a modified version of Popen.
    class _Popen(forking.Popen):
        def __init__(self, *args, **kw):
            if hasattr(sys, 'frozen'):
                # We have to set original _MEIPASS2 value from sys._MEIPASS
                # to get --onefile mode working.
                os.putenv('_MEIPASS2', getattr(sys, '_MEIPASS'))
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
# ----------------------------------------------------------------------------


def get_config_dir():
    paths = wx.StandardPaths.Get()
    cfg_dir = paths.GetConfigDir()
    if (
        not os.path.exists(cfg_dir)
        or os.path.isfile(cfg_dir)
    ):
        try:
            os.makedirs(cfg_dir, exist_ok=True)
        except FileExistsError:
            nr = 0
            while os.path.exists(cfg_dir):
                nr += 1
                cfg_dir = f'{paths.GetUserConfigDir()} ({nr:02})'
            os.makedirs(cfg_dir, exist_ok=True)
    return cfg_dir


class MainFrame(wx.Frame):
    def __init__(self):
        super().__init__(
            parent=None,
            title=f"{__app__} {__version__} {__copyright__}",
            size=(800, 600)
        )
        log.info('MainFrame init')
        from ..cli import cli_args
        self.cli_args = cli_args
        self.app_cfg_dir = get_config_dir()
        self.app_cfg_name = os.path.join(self.app_cfg_dir, 'config')
        self.app_cfg = wx.FileConfig(
            appName=__app__,
            vendorName=__vendor__,
            localFilename=self.app_cfg_name
        )

        self.logbook = []
        if cli_args.pdf:
            self.pdfsaver = PdfSaver(self, self.logbook, self.app_cfg_dir)
            wx.CallAfter(self.init_timer)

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

        self.__stop_main__ = multiprocessing.Event()

        self.aui_mgr = None
        self.cfgdlg = None
        self.dailyTimer = None
        self.logctrl = None
        self.logctrl_pane = None
        self.loglist = None
        self.loglist_pane = None
        self.serialcfg = None
        self.tb_debug = None
        self.tb_device = None
        self.tb_logbook = None
        self.tb_search = None
        self.tb_service = None
        self.tb_tools = None

        self.SetMenuBar(get_menubar())
        self.device = Devices(self)
        self.create_gui()
        self.Refresh()

        self.Bind(wx.EVT_CLOSE, self.on_close)
        self.Bind(wx.EVT_IDLE, self.main)
        self.Bind(wx.EVT_MENU, self.on_pre_config, id=ids.ID_CONFIG)

        self.load_serial_config()
        self.set_device(self.device[0])

    def main(self, event):
        """ will be called on idle """
        self.check_cmd_pipe(self.serial_proc_cmd)
        self.check_cmd_pipe(self.parser_proc_cmd)
        self.check_event_queue()
        event.RequestMore()

    def check_event_queue(self):
        if self.event_queue.empty():
            return
        new_event = self.event_queue.get_nowait()
        if not new_event:
            return
        self.logbook.append(new_event)
        wx.PostEvent(self, NewEntryEvent(item=new_event))

    @staticmethod
    def error():
        log.warning("Something is wrong")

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
                func = getattr(self, cmd)
            if func:
                wx.CallAfter(func, *args)

    @staticmethod
    def device_cmd(cmd, *args):
        print("DEVICE COMMAND:", cmd, args)

    def on_comport_status(self, status):
        log.info("on_comport_status")
        log.info(f"is comport open? {status}")
        wx.PostEvent(self, ComportStatusEvent(status=status))

    def on_close(self, event):
        # make sure every received logs are saved
        if self.cli_args.pdf:
            self.pdfsaver.save_and_cleanup_when_needed()

        self.aui_mgr.UnInit()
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
        event.Skip()

    def init_timer(self):
        """ Start timer for PDF save. """
        log.debug("init save timer")
        self.dailyTimer = wx.Timer(self, id=ids.ID_SAVE_TIMER)
        # call the timer method on each timer event...
        self.Bind(wx.EVT_TIMER, self.on_timer) #, id=ids.ID_SAVE_TIMER)
        # and on start of the app.
        self.on_timer(self.dailyTimer)

    def on_timer(self, event=None):
        """
        Will be called from timer event and on first start.
        On each call, calculate the time till 00:00 and start
        a timer with that value as intervall.
        """
        log.debug("on timer")
        if not event:  # and event.GetId():  # == ids.ID_SAVE_TIMER:
            return
        if isinstance(event, wx.TimerEvent):
            pub.sendMessage('DailyTimer')
        span = (
            # alle x Sekunden
            wx.TimeSpan().Seconds(5)

            # Täglich um 00:00 Uhr
            # wx.DateTime().Today()
            # + wx.DateSpan(days=1)
            # - wx.DateTime().Now()
        )
        self.dailyTimer.Start(span.GetMilliseconds(), wx.TIMER_ONE_SHOT)

    def create_gui(self):
        log.debug("create_gui")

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
        self.logctrl_pane = self.aui_mgr.AddPane(
            window=self.logctrl,
            arg1=pane_info,
        )

        self.loglist = Loglist(self)
        pane_info = (
            aui.AuiPaneInfo()
            .Caption('Ereignisliste')
            .Name('EreignislistePane')
            .CaptionVisible(True)
            .Floatable(True)
            # .NotebookControl(0)
            .Center()
        )
        self.loglist_pane = self.aui_mgr.AddPane(
            window=self.loglist,
            arg1=pane_info,
        )

        self.tb_device = create_toolbar_device(self, aui_mgr)
        self.tb_logbook = create_toolbar_logbook(self, aui_mgr)
        self.tb_service = create_toolbar_service(self, aui_mgr)
        self.tb_debug = create_toolbar_debug(self, aui_mgr)
        self.tb_search = create_toolbar_search(self, aui_mgr)
        self.tb_tools = create_toolbar_tools(self, aui_mgr)
        aui_mgr.Update()

    @staticmethod
    def on_app_message(msg):
        print("APP-MESSAGE: ", msg)

    def on_pre_config(self, event):
        event.Skip()
        if not self.cfgdlg:
            #self.serial_proc_cmd.send(('get_config', 'on_config'))
            self.on_config(None)

    def on_config(self, serialcfg):
        serialcfg = {'baudrate': 9600, 'bytesize': 8, 'parity': 'N', 'stopbits': 1, 'xonxoff': False, 'dsrdtr': False, 'rtscts': False, 'timeout': None, 'write_timeout': None, 'inter_byte_timeout': None, 'port': 'COM6'}
        self.cfgdlg = ConfigDialog(self, serialcfg)
        self.cfgdlg.Bind(wx.EVT_BUTTON, self.on_config_close, id=wx.ID_CANCEL)
        self.cfgdlg.Bind(wx.EVT_BUTTON, self.on_config_ok, id=wx.ID_OK)
        self.cfgdlg.Show()

    def on_config_close(self, event):
        if self.cfgdlg:
            self.cfgdlg.Unbind(wx.EVT_CLOSE)
            self.cfgdlg = None
        event.Skip()

    def on_config_ok(self, event):
        serialcfg = self.cfgdlg.page_comport.serialConfig.get_serial_config()
        self.serial_proc_cmd.send(('set_config', serialcfg))
        self.save_serial_config(serialcfg)
        self.on_config_close(event)

    def load_serial_config(self):
        self.app_cfg.SetPath('/Serial-Settings')
        serialcfg = dict(
            port=self.app_cfg.Read('port', 'COM1'),
            baudrate=self.app_cfg.ReadInt('baudrate', 9600),
            bytesize=self.app_cfg.ReadInt('bytesize', 8),
            stopbits=self.app_cfg.ReadFloat('stopbits', 1),
            parity=self.app_cfg.Read('parity', 'N'),
            rtscts=self.app_cfg.ReadBool('rtscts', False),
            xonxoff=self.app_cfg.ReadBool('xonxoff', False)
        )
        self.serial_proc_cmd.send(('set_config', serialcfg))

    def save_serial_config(self, serialcfg):
        self.app_cfg.SetPath('/Serial-Settings')
        self.app_cfg.Write('port', serialcfg['port']),
        self.app_cfg.WriteInt('baudrate', serialcfg['baudrate'])
        self.app_cfg.WriteInt('bytesize', serialcfg['bytesize'])
        self.app_cfg.WriteFloat('stopbits', serialcfg['stopbits'])
        self.app_cfg.Write('parity', serialcfg['parity'])
        self.app_cfg.WriteBool('rtscts', serialcfg['rtscts'])
        self.app_cfg.WriteBool('xonxoff', serialcfg['xonxoff'])
        self.app_cfg.Flush()

    def set_device(self, device):
        dev = self.device
        dev.activate(device)
        self.loglist.SetColumns(dev.get_columns())
        self.parser_proc_cmd.send(('set_device', dev.get_parser()))
        self.serial_proc_cmd.send('get_status')
