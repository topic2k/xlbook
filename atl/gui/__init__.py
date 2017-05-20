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
import wx.py
from pubsub import pub
from wx.lib.agw import aui

from .dialogs import AboutDialog
from .dlg_config import ConfigDialog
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
from ..metadata import __app__, __copyright__, __version__
from ..parser import ParserProcess
from ..pdfsaver import PdfSaver
from ..config import Config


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


class MainFrame(wx.Frame):
    @logger.log_it
    def __init__(self):
        super().__init__(
            parent=None,
            title=f"{__app__} {__version__} {__copyright__}",
            size=(1024, 768)
        )
        self.aui_mgr = None
        self.cfgdlg = None
        self.dailyTimer = None
        self.devices = None
        self.event_queue = None
        self.loglist = None
        self.parser_proc = None
        self.parser_proc_cmd = None
        self.pdfsaver = None
        self.raw_queue = None
        self.serial_proc = None
        self.serial_proc_cmd = None
        self.serial_queue = None
        self.serialcfg = None
        self.tb_tools = None

        self.config = Config()
        self.create_gui()
        self.applog = self.FindWindowById(ids.ID_APP_LOG)
        self.event_filter = self.FindWindowById(ids.ID_QUICKFILTER_DEV)
        self.logctrl = self.FindWindowById(ids.ID_LOGCTRL)
        self.loglist = self.FindWindowById(ids.ID_LOGLIST)
        self.user_filter = self.FindWindowById(ids.ID_QUICKFILTER_USR)

        wx.CallAfter(self.post_init)

    def post_init(self):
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

        serialcfg = self.load_serial_config()
        self.serial_proc_cmd.send(('set_config', serialcfg))

        self.devices = Devices(self, raw_queue, serial_queue, cmd_parser)
        last_device = self.config.read('LastDevice', str(self.devices[0]))
        self.set_device(self.devices[last_device])
        dev_chc = self.FindWindowById(ids.ID_DEVICE)
        dev_chc.Set(list(self.devices.keys()))
        dev_chc.SetStringSelection(last_device)
        dev_chc.SetInitialSize(dev_chc.GetEffectiveMinSize())
        self.aui_mgr.Update()

        self.pdfsaver = PdfSaver(self.config)
        self.bindings()
        wx.CallAfter(self.init_timer)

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
        self.Bind(wx.EVT_MENU, self.on_about, id=wx.ID_ABOUT)
        self.Bind(wx.EVT_MENU, self.on_pdf, id=ids.ID_MN_PDF)
        self.Bind(wx.EVT_MENU, self.on_pycrust, id=ids.ID_PYCRUST)
        # self.Bind(wx.EVT_TOOL, self.on_pycrust, id=ids.ID_PYCRUST)
        self.Bind(wx.EVT_TOOL, self.on_pdf, id=ids.ID_PDF)
        self.Bind(wx.EVT_TOOL, self.on_save_log, id=ids.ID_SAVE_LOG)
        self.Bind(wx.EVT_TOOL, self.on_save_log_as, id=ids.ID_SAVE_LOG_AS)
        self.Bind(
            event=wx.EVT_MENU,
            handler=self.on_toggle_pane,
            id=ids.ID_TB_DEVICE,
            id2=ids.ID_TB_TOOLS
        )

    def check_event_queue(self):
        if self.event_queue.empty():
            return
        new_event = self.event_queue.get_nowait()
        if not new_event:
            return
        item = self.devices.prepare_for_loglist(new_event)
        wx.PostEvent(self, NewEntryEvent(item=item))

    def check_raw_queue(self):
        if self.raw_queue.empty():
            return
        rcv = self.raw_queue.get_nowait()
        if not rcv:
            return
        decoded = self.devices.decode_text(rcv)
        if self.config.CreatePdf:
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
    def do_device_cmd(self, cmd, *args):
        print("DEVICE COMMAND:", cmd, args)
        self.devices.do_cmd(cmd, *args)

    @logger.log_it
    def on_comport_status(self, status):
        wx.PostEvent(self, ComportStatusEvent(status=status))

    @logger.log_it
    def on_comport_error(self, ):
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
        self.on_config_close(event)

        # make sure every received logs are saved
        self.pdfsaver.stop()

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
        if self.config.CreatePdf:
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
        if hasattr(sys, 'frozen'):
            # Täglich um 00:00 Uhr
            span = (
                wx.DateTime().Today()
                + wx.DateSpan(days=1)
                - wx.DateTime().Now()
            )
        else:
            # zum Testen. Alle 10 Sekunden
            span = wx.TimeSpan().Seconds(10)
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
        create_pane_quickfilter(self, aui_mgr)
        create_notebook(self, aui_mgr, self.config)
        self.tb_tools = create_toolbars(self, aui_mgr, self.config)
        aui_mgr.Update()

        self.SetMenuBar(get_menubar(self, aui_mgr, self.config))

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
        self.cfgdlg = ConfigDialog(self, self.config, serialcfg, self.devices)
        self.cfgdlg.Bind(wx.EVT_BUTTON, self.on_config_close, id=wx.ID_CANCEL)
        self.cfgdlg.Bind(wx.EVT_BUTTON, self.on_config_ok, id=wx.ID_OK)
        self.cfgdlg.Show()

    @logger.log_it
    def on_config_close(self, event):
        if self.cfgdlg:
            self.cfgdlg.Unbind(wx.EVT_CLOSE)
            self.cfgdlg.Destroy()
            self.cfgdlg = None
        event.Skip()

    @logger.log_it
    def on_config_ok(self, event):
        self.cfgdlg.get_config()
        self.on_config_close(event)

        self.serial_proc_cmd.send(('set_config', self.config["serial"]))
        self.save_serial_config()

        self.start_stop_pdf()

    @logger.log_it
    def load_serial_config(self):
        config = self.config
        serialcfg = dict(
            port=config.read('port', 'COM1', '/Serial-Settings'),
            baudrate=config.read_int('baudrate', 9600, '/Serial-Settings'),
            bytesize=config.read_int('bytesize', 8, '/Serial-Settings'),
            stopbits=config.read_float('stopbits', 1, '/Serial-Settings'),
            parity=config.read('parity', 'N', '/Serial-Settings'),
            rtscts=config.read_bool('rtscts', False, '/Serial-Settings'),
            xonxoff=config.read_bool('xonxoff', False, '/Serial-Settings')
        )
        return serialcfg

    def save_serial_config(self):
        config = self.config
        serialcfg = config['serial']
        config.write('port', serialcfg['port'], '/Serial-Settings'),
        config.write_int('baudrate', serialcfg['baudrate'], '/Serial-Settings')
        config.write_int('bytesize', serialcfg['bytesize'], '/Serial-Settings')
        config.write_float('stopbits', serialcfg['stopbits'], '/Serial-Settings')
        config.write('parity', serialcfg['parity'], '/Serial-Settings')
        config.write_bool('rtscts', serialcfg['rtscts'], '/Serial-Settings')
        config.write_bool('xonxoff', serialcfg['xonxoff'], '/Serial-Settings')

    @logger.log_it
    def set_device(self, device):
        dev = self.devices
        dev.activate(device)
        self.loglist.SetColumns(dev.get_columns())
        self.event_filter.SetChoices(device.event_list)
        self.event_filter.SetChecked(device.event_filter)
        self.parser_proc_cmd.send(('set_device', dev.get_parser()))
        self.serial_proc_cmd.send('get_status')
        self.config.write('LastDevice', str(device))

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
        self.config.write('LastLogfile', pth)
        wx.CallAfter(self.logctrl.save, pth)

    @logger.log_it
    def on_save_log(self, event):
        event.Skip()
        pth = self.config.read('LastLogfile', '')
        if pth:
            wx.CallAfter(self.logctrl.save, pth)

    @logger.log_it
    def on_toggle_pane(self, event):
        wxid = event.GetId()
        status = event.IsChecked()
        widget = self.FindWindowById(wxid)
        self.aui_mgr.ShowPane(widget, status)

    @staticmethod
    def on_about(event):
        event.Skip()
        dlg = AboutDialog(None)
        dlg.ShowModal()

    @logger.log_it
    def on_pdf(self, event):
        event.Skip()
        self.config.CreatePdf = event.IsChecked()
        self.start_stop_pdf()

    @logger.log_it
    def start_stop_pdf(self):
        self.pdfsaver.start_stop(self.config.CreatePdf)
        if self.config.CreatePdf:
            self.on_timer(self.dailyTimer)
        else:
            self.dailyTimer.Stop()

        mn = self.GetMenuBar().FindItemById(ids.ID_MN_PDF)
        mn.Check(self.config.CreatePdf)

        tool = self.tb_tools.FindTool(ids.ID_PDF)
        tool.SetState(
            aui.AUI_BUTTON_STATE_CHECKED
            if self.config.CreatePdf
            else aui.AUI_BUTTON_STATE_NORMAL
        )
        self.tb_tools.Refresh()

    def on_pycrust(self, event):
        """
        Startet eine Python-Shell (PyCrust)
        """
        pycrust = wx.py.crust.CrustFrame(self)
        pycrust.Show()
