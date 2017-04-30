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
from .mainbook import create_notebook
from .menu import get_menubar
from .quickfilter import create_pane_quickfilter
from .statusbar import CustomStatusBar
from .toolbar import create_toolbars
from .. import logger
from ..atlevents import ComportStatusEvent, NewEntryEvent
from ..comport import SerialProcess
from ..devices import Devices
from ..ids import ids
from ..metadata import __app__, __copyright__, __vendor__, __version__
from ..parser import ParserProcess
from ..pdfsaver import PdfSaver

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
    @logger.log_it
    def __init__(self):
        super().__init__(
            parent=None,
            title=f"{__app__} {__version__} {__copyright__}",
            size=(1024, 768)
        )
        from ..cli import cli_args
        self.cli_args = cli_args
        self.app_cfg_dir = get_config_dir()
        self.app_cfg_name = os.path.join(self.app_cfg_dir, 'config')
        self.app_cfg = wx.FileConfig(
            appName=__app__,
            vendorName=__vendor__,
            localFilename=self.app_cfg_name
        )

        if cli_args.pdf:
            self.pdfsaver = PdfSaver(self, self.app_cfg_dir)
            wx.CallAfter(self.init_timer)

        self.event_queue = event_queue = multiprocessing.Queue()
        self.raw_queue = raw_queue = multiprocessing.Queue()
        self.serial_queue = serial_queue = multiprocessing.Queue()

        # start the thread for device_parser event parsing
        self.parser_proc_cmd, cmd_parser = multiprocessing.Pipe()
        self.parser_proc = ParserProcess(serial_queue, cmd_parser, event_queue)
        self.parser_proc.start()

        # start the serial receiver process
        self.serial_proc_cmd, serial_cmd = multiprocessing.Pipe()
        self.serial_proc = SerialProcess(raw_queue, serial_queue, serial_cmd)
        self.serial_proc.start()

        self.__stop_main__ = multiprocessing.Event()

        self.aui_mgr = None
        self.cfgdlg = None
        self.dailyTimer = None
        self.serialcfg = None
        self.loglist = None

        self.device = Devices(self, raw_queue, serial_queue, cmd_parser)
        self.create_gui()
        self.logctrl = self.FindWindowById(ids.ID_LOGCTRL)
        self.loglist = self.FindWindowById(ids.ID_LOGLIST)
        self.applog = self.FindWindowById(ids.ID_APP_LOG)
        self.bindings()

        serialcfg = self.load_serial_config()
        self.serial_proc_cmd.send(('set_config', serialcfg))
        self.set_device(self.device[0])

    def main(self, event):
        """ will be called on idle """
        self.check_cmd_pipe(self.serial_proc_cmd)
        self.check_cmd_pipe(self.parser_proc_cmd)
        self.check_event_queue()
        self.check_raw_queue()
        event.RequestMore()

    def bindings(self):
        self.Bind(wx.EVT_CLOSE, self.on_close)
        self.Bind(wx.EVT_IDLE, self.main)
        self.Bind(wx.EVT_MENU, self.on_config, id=ids.ID_CONFIG)
        self.Bind(wx.EVT_MENU, self.on_close, id=wx.ID_EXIT)
        self.Bind(wx.EVT_TOOL, self.on_save_log_as, id=ids.ID_SAVE_LOG_AS)
        self.Bind(wx.EVT_TOOL, self.on_save_log, id=ids.ID_SAVE_LOG)
        self.Bind(
            wx.EVT_MENU,
            self.on_toggle_pane,
            id=ids.ID_TB_DEVICE,
            id2=ids.ID_TB_TOOLS
        )

    def check_event_queue(self):
        if self.event_queue.empty():
            return
        new_event = self.event_queue.get_nowait()
        if not new_event:
            return
        wx.PostEvent(self, NewEntryEvent(item=new_event))

    def check_raw_queue(self):
        if self.raw_queue.empty():
            return
        rcv = self.raw_queue.get_nowait()
        if not rcv:
            return
        decoded = self.device.decode_text(rcv)
        if self.cli_args.pdf:
            self.pdfsaver.append_text(decoded)
        self.logctrl.append_text(decoded)

    @staticmethod
    def error():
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
                func = getattr(self, cmd)
            if func:
                wx.CallAfter(func, *args)

    @logger.log_it
    def device_cmd(self, cmd, *args):
        print("DEVICE COMMAND:", cmd, args)

    @logger.log_it
    def on_comport_status(self, status):
        wx.PostEvent(self, ComportStatusEvent(status=status))

    @logger.log_it
    def on_comport_erro(self,):
        wx.Bell()
        serialcfg = self.load_serial_config()
        dlg = wx.MessageDialog(
            parent=self,
            message=f'Schnittstellenfehler ({serialcfg["port"]})!\n'
                    f'Bitte Einstellungen überprüfen.',
            caption='Fehler',
            style=wx.OK | wx.ICON_EXCLAMATION
        )
        dlg.ShowModal()

    @logger.log_it
    def on_close(self, event):
        self.Unbind(wx.EVT_IDLE)
        self.DeletePendingEvents()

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

        self.raw_queue.close()
        self.raw_queue.join_thread()

        self.serial_queue.close()
        self.serial_queue.join_thread()
        self.Destroy()

    @logger.log_it
    def init_timer(self):
        """ Start timer for PDF save. """
        self.dailyTimer = wx.Timer(self, id=ids.ID_SAVE_TIMER)
        # call the timer method on each timer event...
        self.Bind(wx.EVT_TIMER, self.on_timer, id=ids.ID_SAVE_TIMER)
        # and on start of the app.
        self.on_timer(self.dailyTimer)

    @logger.log_it
    def on_timer(self, event=None):
        """
        Will be called from timer event and on first start.
        On each call, calculate the time till 00:00 and start
        a timer with that value as intervall.
        """
        # if not event:  # and event.GetId() == ids.ID_SAVE_TIMER:
        #     return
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

    @logger.log_it
    def create_gui(self):
        self.aui_mgr = aui_mgr = aui.AuiManager_DCP(
            agwFlags=(
                aui.AUI_MGR_ALLOW_FLOATING
                | aui.AUI_MGR_ALLOW_ACTIVE_PANE
                | aui.AUI_MGR_AUTONB_NO_CAPTION
            )
        )
        aui_mgr.SetManagedWindow(self)
        atexit.register(aui_mgr.UnInit)

        self.SetStatusBar(CustomStatusBar(self))
        create_notebook(self, aui_mgr)
        create_toolbars(self, aui_mgr)
        create_pane_quickfilter(self, aui_mgr)
        aui_mgr.Update()

        self.SetMenuBar(get_menubar(self, aui_mgr))

    @logger.log_it
    def on_app_message(self, msg):
        self.applog.append_text(msg + '\n')

    @logger.log_it
    def on_config(self, event):
        event.Skip()
        if self.cfgdlg:
            self.cfgdlg.Show()
            wx.CallAfter(self.cfgdlg.SetFocus)
            return
        serialcfg = self.load_serial_config()
        self.cfgdlg = ConfigDialog(self, serialcfg)
        self.cfgdlg.Bind(wx.EVT_BUTTON, self.on_config_close, id=wx.ID_CANCEL)
        self.cfgdlg.Bind(wx.EVT_BUTTON, self.on_config_ok, id=wx.ID_OK)
        self.cfgdlg.Show()

    @logger.log_it
    def on_config_close(self, event):
        if self.cfgdlg:
            self.cfgdlg.Unbind(wx.EVT_CLOSE)
            self.cfgdlg = None
        event.Skip()

    @logger.log_it
    def on_config_ok(self, event):
        serialcfg = self.cfgdlg.page_comport.serialConfig.get_serial_config()
        self.serial_proc_cmd.send(('set_config', serialcfg))
        self.save_serial_config(serialcfg)
        self.on_config_close(event)
        event.Skip()

    @logger.log_it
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
        return serialcfg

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

    @logger.log_it
    def set_device(self, device):
        dev = self.device
        dev.activate(device)
        self.loglist.SetColumns(dev.get_columns())

        self.parser_proc_cmd.send(('set_device', dev.get_parser()))
        self.serial_proc_cmd.send('get_status')

    @logger.log_it
    def on_save_log_as(self, event):
        event.Skip()
        dlg = wx.FileDialog(
            parent=None,
            message='Ereignisspeicher laden',
            style=wx.FD_SAVE
        )
        rc = dlg.ShowModal()
        if rc != wx.ID_OK:
            return
        fname = dlg.GetFilename()  # only filename
        pth = dlg.GetPath()  # fname with path
        dlg.Destroy()
        self.app_cfg.SetPath('/')
        self.app_cfg.Write('last logfile', pth)
        self.app_cfg.Flush()
        wx.CallAfter(self.logctrl.save, pth)

    @logger.log_it
    def on_save_log(self, event):
        event.Skip()
        self.app_cfg.SetPath('/')
        pth = self.app_cfg.Read('last logfile', '')
        if pth:
            wx.CallAfter(self.logctrl.save, pth)

    def on_toggle_pane(self, event):
        wxid = event.GetId()
        status = event.IsChecked()
        widget = self.FindWindowById(wxid)
        self.aui_mgr.ShowPane(widget, status)
