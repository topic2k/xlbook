# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import atexit
import multiprocessing
import os
import queue
import sys

import wx
import wx.py
from pubsub import pub
from wx.lib.agw import aui

from .dialogs import AboutDialog, MessageDialog
from .dlg_config import ConfigDialog
from .mainbook import create_notebook
from .menu import get_menubar
from .quickfilter import create_pane_quickfilter
from .statusbar import CustomStatusBar
from .toolbar import create_toolbars
from .. import ids
from .. import logger
from ..atlevents import ComportStatusEvent, NewEntryEvent
from ..cli import cli_args
from ..comport import SerialProcess
from ..config import Config
from ..devices import Devices
from ..images import get_bitmap, get_logo
from ..metadata import __app__, __copyright__, __version__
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

        self.SetIcon(wx.Icon(get_logo()))

        self.config = Config()
        self.create_gui()
        self.applog = self.FindWindowById(ids.ID_APP_LOG)
        self.event_filter = self.FindWindowById(ids.ID_QUICKFILTER_DEV)
        self.logctrl = self.FindWindowById(ids.ID_LOGCTRL)
        self.loglist = self.FindWindowById(ids.ID_LOGLIST)
        self.user_filter = self.FindWindowById(ids.ID_QUICKFILTER_USR)
        self.xlbook = self.FindWindowById(ids.ID_XLBOOK)
        wx.CallAfter(self.post_init)

    @logger.log_it
    def post_init(self):
        self.event_queue = event_queue = multiprocessing.Queue()
        self.raw_queue = raw_queue = multiprocessing.Queue()
        self.serial_queue = multiprocessing.Queue()
        self.serial_queue.put("First")
        print("int:", self.serial_queue)

        # start the thread for device_parser event parsing
        self.parser_proc_cmd, cmd_parser = multiprocessing.Pipe()
        self.parser_proc = ParserProcess(self.serial_queue, cmd_parser, event_queue)
        self.parser_proc.start()

        # start the serial receiver process
        self.serial_proc_cmd, serial_cmd = multiprocessing.Pipe()
        self.serial_proc = SerialProcess(raw_queue, self.serial_queue, serial_cmd)
        self.serial_proc.start()

        self.serial_proc_cmd.send(('set_config', self.config.serialcfg))

        self.user_filter.SetChoices(sorted(
            self.config.user_filter_active +
            self.config.user_filter_inactive
        ))
        self.user_filter.SetChecked(self.config.user_filter_active)
        self.devices = Devices(self, raw_queue, self.serial_queue, cmd_parser)
        last_device = self.config.get('last_device', str(self.devices[0]))
        self.set_device(self.devices[last_device])
        dev_chc = self.FindWindowById(ids.ID_DEVICE)
        dev_chc.Set(list(self.devices.keys()))
        dev_chc.SetStringSelection(last_device)
        dev_chc.SetInitialSize(dev_chc.GetEffectiveMinSize())
        pnl = self.FindWindowById(ids.ID_LOGLIST_PANEL)
        pnl.refresh_filters()
        self.aui_mgr.Update()

        self.pdfsaver = PdfSaver(self.config)
        self.bindings()
        wx.CallAfter(self.init_timer)
        wx.CallAfter(self.check_for_temp_log)

    @logger.log_it
    def check_for_temp_log(self):
        pass
        # if exists(self.config.temp_logfile):
        #   ask iif found temp should be opened and which device-type
        #   if yes:
        #       change device type
        #       self.device.open_log(self.config.temp_logfile)

    def main_on_idle(self, event):
        """ will be called on idle """
        self.check_cmd_pipe(self.serial_proc_cmd)
        self.check_cmd_pipe(self.parser_proc_cmd)
        self.check_event_queue()
        self.check_raw_queue()
        event.RequestMore()

    def bindings(self):
        self.Bind(wx.EVT_TOOL, self.on_test, id=ids.ID_TEST)
        self.Bind(wx.EVT_CLOSE, self.on_close)
        self.Bind(wx.EVT_IDLE, self.main_on_idle)
        self.Bind(wx.EVT_MENU, self.on_config, id=ids.ID_CONFIG)
        self.Bind(wx.EVT_MENU, self.on_close, id=wx.ID_EXIT)
        self.Bind(wx.EVT_MENU, self.on_about, id=wx.ID_ABOUT)
        self.Bind(wx.EVT_MENU, self.on_pdf, id=ids.ID_MN_PDF)
        self.Bind(wx.EVT_MENU, self.on_pycrust, id=ids.ID_PYCRUST)
        # self.Bind(wx.EVT_TOOL, self.on_pycrust, id=ids.ID_PYCRUST)
        self.Bind(wx.EVT_CHOICE, self.on_device_selected, id=ids.ID_DEVICE)
        self.Bind(wx.EVT_TOOL, self.on_pdf, id=ids.ID_PDF)
        self.Bind(
            event=wx.EVT_MENU,
            handler=self.on_toggle_pane,
            id=ids.ID_TB_DEVICE,
            id2=ids.ID_TB_TOOLS
        )
        self.Bind(aui.EVT_AUITOOLBAR_TOOL_DROPDOWN, self.on_new_sheet_dropdown,
                  id=ids.ID_NEW_SHEET)

    @logger.log_it
    def on_test(self, event):
        event.Skip()
        dlg = MessageDialog(
            parent=self,
            message="this is a short message for testing",
            caption="the caption",
            wxid=ids.DLG_TEST
        )
        dlg.ShowModal()

    @logger.log_it
    def on_new_sheet_dropdown(self, event):
        # if event.IsDropDownClicked():
        wxid = event.GetToolId()
        tb_service = event.GetEventObject()
        tb_service.SetToolSticky(wxid, True)
        art_provider = tb_service.GetArtProvider()
        # tool = tb_service.FindTool(wxid)

        tb_popup = aui.AuiToolBar(self, wx.ID_ANY, agwStyle=aui.AUI_TB_OVERFLOW)
        tb_popup.SetName('Popup')
        tb_popup.Hide()

        bmp = get_bitmap('empty.png')
        menu_popup = [
            tb_popup.AddSimpleTool(
                tool_id=ids.ID_NEW_BOOK_EMPTY,
                label='Neue leere Tabelle',
                bitmap=bmp,
                short_help_string='Neue leere Tabelle',
                kind=aui.ITEM_LABEL
            ),
            tb_popup.AddSimpleTool(
                tool_id=ids.ID_NEW_BOOK_TEMPLATE,
                label='Neue Tabelle von Vorlage',
                bitmap=bmp,
                short_help_string='Neue Tabelle von Vorlage',
                kind=aui.ITEM_LABEL
            ),
            *self.devices.get_new_sheet_popup(tb_popup)
        ]

        if self.xlbook.IsLoaded():
            menu_popup.extend([
                tb_popup.AddSeparator(),
                tb_popup.AddSimpleTool(
                    tool_id=ids.ID_NEW_SHEET_EMPTY,
                    label='Neues leeres Blatt',
                    bitmap=bmp,
                    short_help_string='Neues leeres Blatt',
                    kind=aui.ITEM_LABEL
                ),
                tb_popup.AddSimpleTool(
                    tool_id=ids.ID_NEW_SHEET_TEMPLATE,
                    label='Neues Blatt von Vorlage',
                    bitmap=bmp,
                    short_help_string='Neues Blatt von Vorlage',
                    kind=aui.ITEM_LABEL
                )
            ])

        rc = art_provider.ShowDropDown(tb_service, menu_popup)
        tb_service.SetToolSticky(wxid, False)
        if rc == ids.ID_NEW_BOOK_EMPTY:
            self.NewServiceFile(self.GetFile('Empty.xls'))
        # elif rc == ids.ID_NEW_BOOK_TEMPLATE:
        #     self.NewBookFromTemplate()
        # elif rc == ids.ID_NEW_SHEET_EMPTY:
        #     self.gui_gridxl.ImportSheet(self.GetFile(u'Empty.xls'))
        # elif rc == ids.ID_NEW_SHEET_TEMPLATE:
        #     self.ImportTemplate()
        # elif rc == ids.ID_NEW_SHEET_DEVICE:
        #     self.NewServiceFileFromDevice()
        else:
            self.devices.do_new_sheet_popup(rc)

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
        if self.config.create_pdf or cli_args.create_pdf:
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
        dlg = wx.MessageDialog(
            parent=self,
            message=
            f'Schnittstellenfehler ({self.config.serialcfg["port"]})!\n'
            f'Bitte Einstellungen überprüfen.',
            caption='Fehler',
            style=wx.OK | wx.ICON_EXCLAMATION
        )
        dlg.ShowModal()

    @logger.log_it
    def on_close(self, event):
        rc = self.logctrl.on_close()
        if event.CanVeto() and rc == wx.ID_CANCEL:
            event.Veto()
            return

        self.Unbind(wx.EVT_IDLE)
        self.DeletePendingEvents()
        self.on_config_close()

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

        self.config.event_filter[str(self.devices)] = self.event_filter.GetChecked()
        self.config.user_filter_active = self.user_filter.GetChecked()
        self.config.user_filter_inactive = list(
            set(self.user_filter.GetChoices()).difference(
                self.config.user_filter_active
            )
        )
        self.config.save()
        self.Destroy()

    @logger.log_it
    def init_timer(self):
        """ Start timer for PDF save. """
        self.dailyTimer = wx.Timer(self, id=ids.ID_SAVE_TIMER)
        # call the timer method on each timer event...
        self.Bind(wx.EVT_TIMER, self.on_timer, id=ids.ID_SAVE_TIMER)
        # and on start of the app.
        if self.config.create_pdf or cli_args.create_pdf:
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
            # zum Testen. Z.B. alle 10 Sekunden
            span = wx.TimeSpan().Minutes(60)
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
        self.tb_tools = create_toolbars(self, aui_mgr, self.config)
        create_pane_quickfilter(self, aui_mgr)
        create_notebook(self, aui_mgr, self.config)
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
        self.cfgdlg = ConfigDialog(self, self.config, self.devices)
        self.cfgdlg.Bind(wx.EVT_BUTTON, self.on_config_close, id=wx.ID_CANCEL)
        self.cfgdlg.Bind(wx.EVT_BUTTON, self.on_config_ok, id=wx.ID_OK)
        self.cfgdlg.Show()

    @logger.log_it
    def on_config_close(self, event=None):
        if self.cfgdlg:
            self.cfgdlg.Unbind(wx.EVT_CLOSE)
            self.cfgdlg.Destroy()
            self.cfgdlg = None
        if event:
            event.Skip()

    @logger.log_it
    def on_config_ok(self, event):
        self.cfgdlg.get_config()
        self.on_config_close(event)
        self.config.save()

        self.serial_proc_cmd.send(('set_config', self.config.serialcfg))
        self.start_stop_pdf()

    @logger.log_it
    def on_device_selected(self, event):
        self.set_device(event.GetString())

    @logger.log_it
    def set_device(self, device):
        if self.devices.current:
            self.config.event_filter[str(self.devices)] = self.event_filter.GetChecked()

        dev = self.devices
        dev.activate(device)
        self.loglist.SetColumns(dev.get_columns())

        event_filter = self.config.event_filter[str(device)]
        if not event_filter:
            event_filter = dev.event_filter

        self.event_filter.SetChoices(dev.event_list)
        self.event_filter.SetChecked(event_filter)
        self.parser_proc_cmd.send(('set_device', dev.get_parser()))
        self.serial_proc_cmd.send('get_status')
        self.config.last_device = device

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
        self.config.create_pdf = event.IsChecked()
        self.start_stop_pdf()

    @logger.log_it
    def start_stop_pdf(self):
        self.pdfsaver.start_stop(self.config.create_pdf or cli_args.create_pdf)
        if self.config.create_pdf or cli_args.create_pdf:
            self.on_timer(self.dailyTimer)
        else:
            self.dailyTimer.Stop()

        mn = self.GetMenuBar().FindItemById(ids.ID_MN_PDF)
        mn.Check(self.config.create_pdf or cli_args.create_pdf)

        tool = self.tb_tools.FindTool(ids.ID_PDF)
        tool.SetState(
            aui.AUI_BUTTON_STATE_CHECKED
            if self.config.create_pdf or cli_args.create_pdf
            else aui.AUI_BUTTON_STATE_NORMAL
        )
        self.tb_tools.Refresh()

    def on_pycrust(self, event):
        """
        Startet eine Python-Shell (PyCrust)
        """
        event.Skip()
        pycrust = wx.py.crust.CrustFrame(self)
        pycrust.Show()
