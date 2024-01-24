# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import atexit
import multiprocessing
import os
import queue

import wx
import wx.html
import wx.lib.agw.persist as persist
import wx.py
import wx.py
from wx.lib.agw import aui

from .ObjectListView2 import ListCtrlPrinter
from .applogctrl import AppLogCtrl
from .dialogs import AboutDialog
from .dialogs import MessageDialog
from .dlg_config import ConfigDialog
from .logctrl import LogCtrl
from .loglistctrl import LoglistCtrl
from .loglistctrl import LoglistPanel
from .loglistctrl import ObjectListViewHandler
from .mainbook import Mainbook
from .mainbook import UINotebook
from .menu import UIMenubar
from .quickfilter import UIQuickFilter
from .servicefilectrl import ServiceFileCtrl
from .statusbar import CustomStatusBar
from .toolbar import UIToolbars
from .. import __app__
from .. import __copyright__
from .. import __version__
from .. import ids
from ..atlevents import ComportStatusEvent
from ..atlevents import EVT_PORT_CHANGE
from ..atlevents import NewEntryEvent
from ..cli import cli_args
from ..config import Config
from ..devices import Devices
from ..images import get_logo
from ..parser_process import ParserProcess
from ..port_watcher import PortWatcher
from ..serial_process import SerialProcess
from ..utils import get_data_dir


# help_provider = wx.html.HtmlHelpController()
# ret = help_provider.AddBook(r'.\doc\project.hhp')
# if not ret:
#     print("Failed adding book helpfiles/testing.hhp")
#

class SearchData(wx.FindReplaceData):
    last_searched_for = ''
    last_searched_from = (0, 0, 0)
    searched_whole_ctrl = False


class MainFrame(wx.Frame, UIToolbars, UINotebook, UIQuickFilter, UIMenubar):
    def __init__(self):
        super().__init__(
            parent=None,
            title=f"{__app__} {__version__} {__copyright__}",
            size=(1024, 768),
            name='MainFrame',
            style=wx.DEFAULT_FRAME_STYLE | wx.FRAME_EX_CONTEXTHELP,
        )
        self.SetIcon(wx.Icon(get_logo()))

        self.port_watcher = PortWatcher(self)
        self.Bind(EVT_PORT_CHANGE, self.on_port_change)
        self.gui_akku_dlg = None
        self._loglist_printer = None
        self.search_data = SearchData()

        self.config = config = Config()
        config.load()

        self.aui_mgr = aui_mgr = aui.AuiManager_DCP(
            agwFlags=(
                aui.AUI_MGR_ALLOW_FLOATING
                | aui.AUI_MGR_ALLOW_ACTIVE_PANE
                | aui.AUI_MGR_AUTONB_NO_CAPTION
            )
        )
        aui_mgr.SetManagedWindow(self)
        atexit.register(self.aui_mgr.UnInit)
        self.persist_mgr = persist_mgr = persist.PersistenceManager.Get()
        persist_mgr.SetManagerStyle(persist.PM_DEFAULT_STYLE)
        persist_mgr.SetPersistenceFile(
            os.path.join(get_data_dir(), "persistence_data4")
        )
        self.create_gui()
        # self.activity = ActivityIndicator(self)

        self.raw_queue = raw_queue = multiprocessing.Queue()
        self.serial_queue = multiprocessing.Queue()
        self.event_queue = multiprocessing.Queue()

        self.devices: Devices = Devices(self.serial_queue, self.raw_queue, config)
        last_device = config.get('last_device', self.devices.get_names()[0])
        try:
            self.devices.set_device(last_device)
        except KeyError:
            last_device = self.devices.get_names()[0]
            self.devices.set_device(last_device)

        # start the thread for device_parser event parsing
        self.parser_proc_cmd, parser2mcp_cmd_pipe = multiprocessing.Pipe()
        self.parser_proc = ParserProcess(self.serial_queue, self.event_queue, parser2mcp_cmd_pipe)
        self.parser_proc_cmd.send(['set_device', self.devices.get_module_name()])
        self.parser_proc.start()

        # start the serial receiver process
        self.serial_proc_cmd, serial_cmd = multiprocessing.Pipe()
        self.serial_proc = SerialProcess(raw_queue, self.serial_queue, serial_cmd)
        self.serial_proc.start()

        self.gui_logbook: LogCtrl = self.FindWindowByName('Logbook')
        self.gui_filter: LoglistPanel = self.FindWindowByName('LoglistPanel')
        self.gui_applog: AppLogCtrl = self.FindWindowByName('AppLog')
        self.gui_device_choice_ctrl = self.FindWindowByName('DeviceChoiceCtrl')
        self.gui_comport_choice_ctrl = self.FindWindowByName('ComportChoiceCtrl')
        # self.gui_device_toolbar = self.FindWindowByName('Toolbar_Device')
        self.gui_event_filter = self.FindWindowByName('EventFilter')
        self.gui_user_filter = self.FindWindowByName('UserFilter')
        self.gui_tb_device = self.aui_mgr.GetPaneByName('Pane_Device').window
        self.gui_tb_service = self.aui_mgr.GetPaneByName('Pane_Service').window
        self.gui_tb_tools = self.aui_mgr.GetPaneByName('Pane_Tools').window
        self.gui_tb_editxl_align: aui.AuiToolBar = self.aui_mgr.GetPaneByName('Pane_EditXl_Align').window
        self.gui_tb_editxl_font: aui.AuiToolBar = self.aui_mgr.GetPaneByName('Pane_EditXl_Font').window
        self.gui_tb_logbook: aui.AuiToolBar = self.aui_mgr.GetPaneByName('Pane_Logbook').window
        self.gui_tb_search: aui.AuiToolBar = self.aui_mgr.GetPaneByName('Pane_Search').window
        self.gui_quickfilter: aui.AuiToolBar = self.aui_mgr.GetPaneByName('Pane_Quickfilter').window
        if cli_args.debug or cli_args.verbose:
            self.gui_tb_debug: aui.AuiToolBar = self.aui_mgr.GetPaneByName('Pane_Debug').window
        self.gui_menubar: wx.MenuBar = self.GetMenuBar()
        self.gui_loglist: LoglistCtrl = self.FindWindowById(ids.ID_LOGLIST)
        self.gui_xlbook: ServiceFileCtrl = self.FindWindowByName('xlBook')
        self.gui_xlbook.devices = self.devices
        self.gui_mainbook: Mainbook = self.FindWindowByName('Mainbook')
        self.gui_statusbar: CustomStatusBar = self.GetStatusBar()
        self.gui_user_filter.SetChoices(
            sorted(
                config.user_filter_active +
                config.user_filter_inactive
            )
        )
        self.register_and_restore()
        self.update_gui_event_filter()
        self.set_device(last_device)
        self.gui_user_filter.SetChecked(config.user_filter_active)
        self.gui_device_choice_ctrl.SetItems(self.devices.get_names())
        self.gui_device_choice_ctrl.SetStringSelection(last_device)
        if config.serialcfg.get('port'):
            self.gui_comport_choice_ctrl.SetStringSelection(config.serialcfg['port'])

        self.update_device_choice_ctrl()
        self.update_comport_choice_ctrl()
        self.aui_mgr.Update()

        # self.pdfsaver = PdfSaver(config)
        # self.dailyTimer = wx.Timer(owner=self, id=ids.ID_SAVE_TIMER)
        # wx.CallAfter(self.init_timer)

        wx.CallAfter(self.port_watcher.register_device_notifications)
        wx.CallAfter(self.check_for_temp_log)
        wx.CallAfter(self.update_view_menu)
        wx.CallAfter(self.update_serial_port)
        wx.CallAfter(self.check_for_update)
        self.bindings()

    def get_config(self):
        return self.config

    def create_gui(self):
        self.SetStatusBar(CustomStatusBar(self))
        self.SetMenuBar(self.create_menubar())
        self.create_toolbars()
        self.create_pane_quickfilter()
        self.create_notebook()
        self.aui_mgr.Update()

        # define some global hotkeys
        hotkeys = [
            # wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('f'), ID_SEARCH_DLG),
            # wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('q'), wx.ID_CLOSE),
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, wx.WXK_F3, ids.ID_SEARCH_NEXT),
            wx.AcceleratorEntry(wx.ACCEL_SHIFT, wx.WXK_F3, ids.ID_SEARCH_PREV),
        ]
        self.SetAcceleratorTable(wx.AcceleratorTable(hotkeys))
    # noinspection DuplicatedCode

    def bindings(self):
        # self.Bind(wx.EVT_MENU, self.on_pdf, id=ids.ID_MN_PDF)
        # self.Bind(wx.EVT_TOOL, self.on_pdf, id=ids.ID_PDF)
        # self.Bind(wx.EVT_HELP, self.on_activate_help, id=wx.ID_HELP)
        self.Bind(wx.EVT_HELP, self.on_help)
        # self.Bind(wx.EVT_DETAILED_HELP, self.on_detailed_help)
        # self.Bind(wx.EVT_CONTEXT_MENU, self.on_help)
        self.Bind(wx.EVT_MENU, self.on_help, id=wx.ID_HELP)
        self.Bind(wx.EVT_FIND, self.on_search)
        self.Bind(wx.EVT_FIND_NEXT, self.on_search_next)
        self.Bind(wx.EVT_FIND_CLOSE, self.on_search_dlg_close)
        self.Bind(wx.EVT_CHOICE, self.on_device_selected, id=ids.ID_DEVICE)
        self.Bind(wx.EVT_CHOICE, self.on_port_selected, id=ids.ID_COMPORT)
        self.Bind(wx.EVT_CLOSE, self.on_close)
        self.Bind(wx.EVT_IDLE, self.on_idle)
        self.Bind(wx.EVT_MENU, self.on_print, id=wx.ID_PRINT)
        self.Bind(wx.EVT_MENU, self.on_print_preview, id=wx.ID_PREVIEW_PRINT)
        self.Bind(wx.EVT_MENU, self.on_page_setup, id=wx.ID_PAGE_SETUP)
        self.Bind(wx.EVT_MENU, self.on_config, id=ids.ID_CONFIG)
        self.Bind(wx.EVT_MENU, self.on_close, id=wx.ID_EXIT)
        self.Bind(wx.EVT_MENU, self.on_about, id=wx.ID_ABOUT)
        self.Bind(wx.EVT_MENU, self.on_pycrust, id=ids.ID_PYCRUST)
        self.Bind(wx.EVT_MENU, self.on_open_logfile, id=ids.ID_OPEN_LOG)
        self.Bind(wx.EVT_MENU, self.on_toggle_pane, id=ids.ID_TB_DEVICE, id2=ids.ID_TB_TOOLS)
        self.Bind(wx.EVT_MENU, self.on_toggle_pane, id=ids.ID_QUICKFILTER)
        self.Bind(wx.EVT_MENU, self.on_app_changelog, id=ids.ID_HISTORY)
        self.Bind(wx.EVT_MENU, self.on_email_app_msg, id=ids.ID_EMAIL_APP_MSG)
        self.Bind(wx.EVT_MENU, self.on_update_check, id=ids.ID_APPUPDATE)
        self.Bind(wx.EVT_MENU, self.on_create_servicefile, id=ids.ID_NEW_SHEET_DEVICE)
        self.Bind(wx.EVT_MENU, self.on_create_mg_list, id=ids.ID_MG_LIST_FROM_CONFIG)
        self.Bind(wx.EVT_MENU, self.on_create_statistic, id=ids.ID_STATISTIC)
        self.Bind(wx.EVT_TEXT_ENTER, self.on_search_from_txtctrl, id=ids.ID_SEARCH_STRING)
        self.Bind(wx.EVT_TOOL, self.on_test, id=ids.ID_TEST)
        self.Bind(wx.EVT_TOOL, self.on_accu_calc, id=ids.ID_ACCUCALC)
        self.Bind(wx.EVT_TOOL, self.on_logging_switch, id=ids.ID_LOGGING_ON_OFF)
        self.Bind(wx.EVT_TOOL, self.on_search_dlg, id=ids.ID_SEARCH_DLG)
        self.Bind(wx.EVT_TOOL, self.on_search_next, id=ids.ID_SEARCH_NEXT)
        self.Bind(wx.EVT_TOOL, self.on_search_prev, id=ids.ID_SEARCH_PREV)
        self.Bind(aui.EVT_AUI_PANE_CLOSED, self.on_toggle_pane)
        self.Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)

        def on_button(event):
            event.Skip()
            wx.GetApp().ShowInspectionTool()
        self.Bind(wx.EVT_TOOL, on_button, id=ids.ID_WIT)

        # wx.wxEVT_MENU is the same as wx.wxEVT_TOOL
        # self.Bind(wx.EVT_TOOL, self.on_open_logfile, id=ids.ID_OPEN_LOG)
        # self.Bind(wx.EVT_TOOL, self.on_toggle_pane, id=ids.ID_QUICKFILTER)
        # self.Bind(wx.EVT_TOOL, self.on_toggle_pane, id=ids.ID_TB_EDITXL_ALIGN)
        # self.Bind(wx.EVT_TOOL, self.on_toggle_pane, id=ids.ID_TB_DEBUG)
        # self.Bind(wx.EVT_TOOL, self.on_toggle_pane, id=ids.ID_TB_DEVICE)
        # self.Bind(wx.EVT_TOOL, self.on_toggle_pane, id=ids.ID_TB_EDITXL_FONT)
        # self.Bind(wx.EVT_TOOL, self.on_toggle_pane, id=ids.ID_TB_LOGBOOK)
        # self.Bind(wx.EVT_TOOL, self.on_toggle_pane, id=ids.ID_TB_SEARCH)
        # self.Bind(wx.EVT_TOOL, self.on_toggle_pane, id=ids.ID_TB_SERVICE)
        # self.Bind(wx.EVT_TOOL, self.on_toggle_pane, id=ids.ID_TB_TOOLS)

    # ---------------------------------------------------------------------------------------------------------------
    # <editor-fold desc="event handlers" >

    def on_clear(self, event):
        event.Skip()
        self.serial_proc_cmd.send('clear_log')
        self.parser_proc_cmd.send('clear_log')

    def on_help(self, event):
        if event.GetId() == wx.ID_HELP:
            print("activate help")
            help = wx.ContextHelp(self)
            return
        print('pos:', event.GetPosition())
        print('mouse:', wx.GetMousePosition())
        try:
            obj = wx.FindWindowAtPoint(event.GetPosition())
            help_key = obj.GetName()
            print('find obj:', obj.GetName())
            if isinstance(obj, wx.lib.agw.aui.AuiToolBar):
                item: wx.lib.agw.aui.AuiToolBarItem = obj.HitTest(*event.GetPosition())
                if item:
                    help_key += '_' + item.GetLabel().replace(' ', '_').rstrip('...')
                    print('\tlabel:', item.GetLabel())
                    print('\tkind', item.GetKind())
                    print('\twindow:', item.GetWindow())
                else:
                    print('\tno item hit')
            elif isinstance(obj, wx.lib.agw.aui.AuiTabCtrl):
                help_key = obj.GetParent().GetName()
                if help_key == 'Mainbook':
                    obj_x, obj_y = obj.GetScreenPosition()
                    evt_x, evt_y = event.GetPosition()
                    hit = obj.TabHitTest(evt_x - obj_x, evt_y - obj_y)
                    if hit:
                        help_key = hit.GetName()
        except:
            pass
        try:
            if event.GetOrigin() == wx.HelpEvent.Origin_Unknown:
                print('Origin_Unknown')
            elif event.GetOrigin() == wx.HelpEvent.Origin_HelpButton:
                print('Origin_HelpButton')
            elif event.GetOrigin() == wx.HelpEvent.Origin_Keyboard:
                print('Origin_Keyboard')
            else:
                print('unknown Origin value')
        except:
            pass
        try:
            print('event obj:', event.GetEventObject().GetName())
        except:
            pass
        try:
            print('target win:', event.GetEventObject().TargetWindow.Name())
        except:
            pass
        try:
            print('evt obj parent:', event.GetEventObject().Parent.GetName(), event.GetEventObject().Parent)
        except:
            pass
        try:
            print('fnd obj parent:', obj.GetParent().GetName(), obj.GetParent())
        except:
            pass
        try:
            print('evt obj grand parent:', event.GetEventObject().GrandParent.GetName(), event.GetEventObject().GrandParent)
        except:
            pass
        try:
            print('find obj grand parent:', obj.GetGrandParent().GetName(), obj.GetGrandParent())
        except:
            pass
        print('------------------------------------------------------------------------------------------')
        try:
            print('help key:', help_key)
        except UnboundLocalError:
            print('F1 key on Menu pressed?')
        print('------------------------------------------------------------------------------------------')
        event.Skip()

    def on_activate_help(self, event):
        print("activate help")
        help = wx.ContextHelp(self)
        # help.BeginContextHelp()

    def on_detailed_help(self, event):
        print("detailed event:", event)

    @staticmethod
    def on_about(_):
        dlg = AboutDialog(None)
        dlg.ShowModal()

    def on_accu_calc(self, _):
        from .dlg_accu_calc import AkkuRechner
        if self.gui_akku_dlg:
            self.gui_akku_dlg.Show()
            wx.CallAfter(self.gui_akku_dlg.SetFocus)
            return

        def on_close(_):
            self.gui_akku_dlg.Unbind(wx.EVT_CLOSE)
            self.gui_akku_dlg.Destroy()
            self.gui_akku_dlg = None

        self.gui_akku_dlg = AkkuRechner(None)
        self.gui_akku_dlg.Bind(wx.EVT_CLOSE, on_close)
        self.gui_akku_dlg.Show()

    def on_app_message(self, msg):
        self.gui_applog.append_text(msg + '\n')

    def on_app_changelog(self, _):
        wx.CallAfter(self.show_app_changelog)

    def on_close(self, event):
        if not self.before_closing():
            return
        event.Skip()
        wx.CallAfter(self.Destroy)

    def on_config(self, _):
        self.save_eventfilter()
        config_dlg = ConfigDialog(self, self.config, self.devices)
        # TODO: serielle Verbindung trennen
        if config_dlg.ShowModal() == wx.ID_OK:
            config_dlg.get_config()
            self.config.save()
            self.gui_comport_choice_ctrl.SetStringSelection(self.config.serialcfg['port'])
            self.update_serial_port()
            # self.start_stop_pdf()
            wx.CallAfter(self.update_gui_event_filter)
        config_dlg.Destroy()

    # def on_device_menu(self, event):
    #     event.Skip()
    #     wx.CallAfter(self.on_new_sheet_popup, event.GetId())

    def on_create_mg_list(self, event):
        self.gui_xlbook.sheet_from_device(self.devices.create_mg_list)

    def on_create_servicefile(self, event):
        self.gui_xlbook.sheet_from_device(self.devices.create_servicefile)

    def on_create_statistic(self, event):
        self.gui_xlbook.sheet_from_device(self.devices.create_statistic)

    def on_device_selected(self, event):
        wx.CallAfter(self.set_device, event.GetString())
        event.Skip()

    def on_port_selected(self, event):
        wx.CallAfter(self.update_serial_port)
        event.Skip()

    def on_drop_files(self, filenames):
        for fname in filenames:
            wx.CallAfter(self.devices.open_logfile, fname)

    def on_email_app_msg(self, event):
        event.Skip()
        wx.CallAfter(self.send_support_email)

    def on_idle(self, event):
        """ will be called on idle """
        self.check_cmd_pipe(self.serial_proc_cmd)
        self.check_cmd_pipe(self.parser_proc_cmd)
        self.check_event_queue()
        self.check_raw_queue()
        event.RequestMore()
        event.Skip()

    def on_logging_switch(self, event):
        wx.CallAfter(
            self.serial_proc_cmd.send, ('set_status', event.IsChecked())
        )

    def on_open_logfile(self, event):
        event.Skip()
        wx.CallAfter(self.open_logfile)

    # def on_pdf(self, event):
    #     self.config.create_pdf = event.IsChecked()
    #     self.start_stop_pdf()

    def on_page_setup(self, _):
        printer = self.get_loglist_printer()
        printer.PageSetup()

    def on_port_change(self, evt):
        evt.Skip()
        tb = self.FindWindowByName('Toolbar_Comport')
        tb_item: wx.Choice = tb.FindToolByIndex(0).window
        items: list = tb_item.GetItems()
        selected = tb_item.GetStringSelection()
        for item in items:
            if item.startswith(evt.port):
                if item != evt.port:
                    items.remove(item)
                    items.append(evt.port)
                    items.sort()
                    tb_item.SetItems(items)
                    if selected.startswith(evt.port):
                        selected = evt.port
                    tb_item.SetStringSelection(selected)
                elif evt.status == 'disconnected':
                    items.remove(item)
                    items.append(f"{evt.port} (nicht verfügbar)")
                    items.sort()
                    tb_item.SetItems(items)
                    if selected.startswith(evt.port):
                        selected = f"{evt.port} (nicht verfügbar)"
                    tb_item.SetStringSelection(selected)
                break
        else:
            items.append(evt.port)
            items.sort()
            tb_item.SetItems(items)
            tb_item.SetStringSelection(selected)

    def on_print(self, _):
        printer = self.get_loglist_printer()
        printer.Print()

    def on_print_preview(self, _):
        printer = self.get_loglist_printer()
        printer.PrintPreview()

    def on_pycrust(self, _):
        """
        Startet eine Python-Shell (PyCrust)
        """
        pycrust = wx.py.crust.CrustFrame(self)
        pycrust.Show()

    def on_search(self, event):
        event.Skip()
        wx.CallAfter(self.find_txt)

    def on_search_dlg(self, _=None):
        dlg = self.FindWindowByName('SearchDialog')
        if not dlg:
            dlg = wx.FindReplaceDialog(self, self.search_data, "Suchen", wx.FR_NOWHOLEWORD)
            dlg.SetName('SearchDialog')
            self.persist_mgr.Register(dlg)
        self.persist_mgr.Restore(dlg)
        dlg.Show()
        wx.CallAfter(dlg.SetFocus)

    def on_search_dlg_close(self, event):
        dlg = event.GetEventObject()
        self.persist_mgr.Save(dlg)
        dlg.Show(False)
        event.Skip()
        wx.CallAfter(self.SetFocus)

    def on_search_from_txtctrl(self, event):
        self.search_data.SetFindString(event.GetString())
        event.Skip()
        wx.CallAfter(self.find_txt)

    def on_search_next(self, event):
        event.Skip()
        wx.CallAfter(self.do_search_next)

    def on_search_prev(self, _):
        if not self.search_data.GetFindString():
            self.on_search_dlg()
            return
        flags = self.search_data.GetFlags()
        if flags & wx.FR_DOWN:
            flags = flags ^ wx.FR_DOWN
            self.search_data.SetFlags(flags)
        wx.CallAfter(self.find_txt)

    def on_test(self, _):
        dlg = MessageDialog(
            parent=self,
            message="this is a short message for testing",
            caption="the caption",
            wxid=ids.DLG_TEST
        )
        dlg.ShowModal()

    def on_toggle_pane(self, event):
        if event.GetEventType() == aui.wxEVT_AUI_PANE_CLOSED:
            pane: aui.AuiPaneInfo = event.GetPane()
            self.gui_menubar.Check(pane.window.GetId(), pane.IsShown())
        else:
            status = event.IsChecked()
            widget = self.FindWindowById(event.GetId())
            self.aui_mgr.ShowPane(widget, status)

    def on_update_check(self, _):
        wx.CallAfter(self.check_for_update, True)

    # </editor-fold>
    # ---------------------------------------------------------------------------------------------------------------

    # ---------------------------------------------------------------------------------------------------------------
    # <editor-fold desc="UI related methods" >

    def update_view_menu(self):
        tb_ids = [
            (ids.ID_TB_EDITXL_ALIGN, self.gui_tb_editxl_align),
            (ids.ID_TB_DEVICE, self.gui_tb_device),
            (ids.ID_TB_EDITXL_FONT, self.gui_tb_editxl_font),
            (ids.ID_TB_LOGBOOK, self.gui_tb_logbook),
            (ids.ID_TB_SEARCH, self.gui_tb_search),
            (ids.ID_TB_SERVICE, self.gui_tb_service),
            (ids.ID_TB_TOOLS, self.gui_tb_tools),
            (ids.ID_QUICKFILTER, self.gui_quickfilter),
        ]
        if cli_args.debug or cli_args.verbose:
            tb_ids.append([ids.ID_TB_DEBUG, self.gui_tb_debug])

        mb = self.gui_menubar
        gp = self.aui_mgr.GetPane
        for wxid, toolbar in tb_ids:
            mi: wx.MenuItem = mb.FindItemById(wxid)
            mi.Check(gp(toolbar).IsShown())

    def update_device_choice_ctrl(self):
        tb = self.FindWindowByName('Toolbar_Device')
        tb_item = tb.FindToolByIndex(0)
        w, h = tb_item.window.GetBestSize()
        tb_item.window.SetSize((w, h))
        tb_item.SetMinSize((w+10, h))
        tb.Realize()
        self.aui_mgr.DoFrameLayout()
        self.aui_mgr.Update()
        # self.aui_mgr.Update()  # TODO: check why a second Update() is needed

    def update_comport_choice_ctrl(self):
        tb = self.FindWindowByName('Toolbar_Comport')
        tb_item = tb.FindToolByIndex(0)
        w, h = tb_item.window.GetBestSize()
        tb_item.SetMinSize((w+10, h))
        tb.Realize()
        self.aui_mgr.DoFrameLayout()
        self.aui_mgr.Update()
        # self.aui_mgr.Update()  # TODO: check why a second Update() is needed

    def update_gui_event_filter(self):
        self.gui_event_filter.SetChoices(self.devices.get_list_of_events())
        self.gui_event_filter.SetChecked(self.config.event_filter[self.devices.get_name()])
        self.gui_filter.update_filters()

    def update_serial_port(self):
        self.config.serialcfg['port'] = self.gui_comport_choice_ctrl.GetStringSelection()
        self.serial_proc_cmd.send(('set_config', self.config.serialcfg))

    def save_eventfilter(self):
        if self.devices.current:
            self.config.event_filter[self.devices.get_name()] = self.gui_event_filter.GetChecked()

    def register_and_restore(self):
        self.persist_mgr.RegisterAndRestore(self)
        self.persist_mgr.RegisterAndRestore(self.gui_mainbook)
        self.persist_mgr.Register(self.gui_loglist, ObjectListViewHandler)

    def save_and_unregister(self):
        self.persist_mgr.SaveAndUnregister(self.gui_loglist)
        self.persist_mgr.SaveAndUnregister(self.gui_mainbook)
        self.persist_mgr.SaveAndUnregister(self)

    # </editor-fold>
    # ---------------------------------------------------------------------------------------------------------------

    # ---------------------------------------------------------------------------------------------------------------
    # <editor-fold desc="search related methods" >

    def do_search_next(self):
        if not self.search_data.GetFindString():
            self.on_search_dlg()
            return
        flags = self.search_data.GetFlags()
        if not flags & wx.FR_DOWN:
            flags = flags | wx.FR_DOWN
            self.search_data.SetFlags(flags)
        self.find_txt()

    def find_txt(self):
        if not self.search_data.GetFindString():
            return
        page: wx.Window = self.gui_mainbook.GetCurrentPage()
        if isinstance(page, (LogCtrl, AppLogCtrl)):
            self.find_in_text_ctrl(page)
        elif isinstance(page, LoglistPanel):
            self.find_in_log_list()
        elif isinstance(page, ServiceFileCtrl):
            if self.gui_xlbook.is_loaded():
                self.find_in_grid(self.gui_xlbook.get_current_page())

    def _find_helper(self, rows, cols):
        flags = self.search_data.GetFlags()
        searchfor = self.search_data.GetFindString()

        if not flags & wx.FR_MATCHCASE:
            searchfor = searchfor.upper()  # Groß-/Kleinschreibung nicht beachten
            self.search_data.last_searched_for = self.search_data.last_searched_for.upper()

        if self.search_data.last_searched_for == searchfor:
            # die Zeichenfolge soll erneut gesucht werden
            lastrow, lastcol, lastpos = self.search_data.last_searched_from
        else:
            if flags & wx.FR_DOWN:
                # vorwärts suchen
                lastrow = 0
                lastcol = 0
            else:
                lastrow = rows - 1
                lastcol = cols - 1

        rowstart = lastrow
        colstart = lastcol
        if flags & wx.FR_DOWN:
            step = 1
            rowend = rows
            colend = cols
            if self.search_data.last_searched_for == searchfor:
                colstart += 1
            if colstart >= cols:
                colstart = 0
                rowstart += 1
                if rowstart >= rows:
                    rowstart = 0
        else:
            step = -1
            rowend = -1
            colend = -1
            if self.search_data.last_searched_for == searchfor:
                colstart -= 1
            if colend < -1:
                colend = cols - 1
                rowend -= 1
                if rowend < -1:
                    rowend = rows - 1
        return searchfor, flags, rowstart, rowend, colstart, colend, step

    def find_in_grid(self, source):
        rows = source.GetNumberRows()
        cols = source.GetNumberCols()

        searchfor, flags, rowstart, rowend, colstart, colend, step = self._find_helper(rows, cols)

        row = col = pos = -1
        found = False
        for row in range(rowstart, rowend, step):
            for col in range(colstart, colend, step):
                searchtxt = source.GetCellValueAsString(row, col)
                if not searchtxt:
                    continue
                if not flags & wx.FR_MATCHCASE:
                    searchtxt = searchtxt.upper()
                pos = searchtxt.find(searchfor)
                if pos > -1:
                    found = True
                    break
            if found:
                break
            else:
                if flags & wx.FR_DOWN:
                    # vorwärts suchen
                    colstart = 0
                else:
                    colstart = cols - 1
        if found:
            self.search_data.last_searched_from = (row, col, pos)
            self.search_data.last_searched_for = searchfor
            source.ClearSelection()
            source.GoToCell(row, col)
            source.SelectBlock(row, col, row, col)
        else:
            # nicht gefunden
            if flags & wx.FR_DOWN:  # vorwärts suchen
                self.search_data.last_searched_from = (0, 0, 0)  # vom Anfang suchen
            else:  # rückwärts suchen
                self.search_data.last_searched_from = (rows - 1, cols - 1, 0)  # vom Ende suchen
            if not self.search_data.searched_whole_ctrl:  # wurde schon alles durchsucht ohne Fund?
                self.search_data.searched_whole_ctrl = True  # noch nicht,
                ok = self.find_in_grid(source)  # aber...
                self.search_data.searched_whole_ctrl = False  # jetzt schon
                if not ok:  # und es wurde wirklich nix gefunden
                    self.gui_statusbar.set_timed_status_text("Der Suchtext wurde nicht gefunden.")
        return found

    def find_in_log_list(self):
        loglist = self.gui_loglist
        rows = loglist.GetItemCount()
        cols = loglist.GetColumnCount()

        searchfor, flags, rowstart, rowend, colstart, colend, step = self._find_helper(rows, cols)

        found = False
        row = col = -1
        for row in range(rowstart, rowend, step):
            for col in range(colstart, colend, step):
                # nur in meiner Version mit UltimateListCtrl
                # if not loglist.IsColumnShown(col):
                #     # TODO: optional mit versteckten suchen (eigener SearchDialog?)
                #     continue
                item = loglist.GetItem(row, col)
                searchtxt = item.GetText()
                if not searchtxt:
                    continue
                if not isinstance(searchtxt, str):
                    searchtxt = str(searchtxt)
                if not flags & wx.FR_MATCHCASE:
                    searchtxt = searchtxt.upper()
                if searchfor in searchtxt:
                    found = True
                    break
            if found:
                break
            else:
                if flags & wx.FR_DOWN:
                    # vorwärts suchen
                    colstart = 0
                else:
                    colstart = cols - 1

        if found:
            self.search_data.last_searched_from = (row, col, 0)
            self.search_data.last_searched_for = searchfor
            loglist.DeselectAll()
            loglist.EnsureCellVisible(row, col)

            def select(loglist_ctrl, select_row):
                loglist_ctrl.Select(select_row)
                loglist_ctrl.Refresh()
            wx.CallAfter(select, loglist, row)
        else:
            # nicht gefunden
            if flags & wx.FR_DOWN:  # vorwärts suchen
                self.search_data.last_searched_from = (0, 0, 0)  # vom Anfang suchen
            else:  # rückwärts suchen
                self.search_data.last_searched_from = (rows - 1, cols - 1, 0)  # vom Ende suchen
            if not self.search_data.searched_whole_ctrl:  # wurde schon alles durchsucht ohne Fund?
                self.search_data.searched_whole_ctrl = True  # noch nicht,
                ok = self.find_in_log_list()  # aber...
                self.search_data.searched_whole_ctrl = False  # jetzt schon
                if not ok:  # und es wurde wirklich nix gefunden
                    self.gui_statusbar.set_timed_status_text("Der Suchtext wurde nicht gefunden.")
                    wx.Bell()
        return found

    def find_in_text_ctrl(self, source):
        flags = self.search_data.GetFlags()
        searchfor = self.search_data.GetFindString()

        searchtxt = source.GetValue()  # Groß-/Kleinschreibung beachten
        if not flags & wx.FR_MATCHCASE:
            searchfor = searchfor.upper()  # Groß-/Kleinschreibung wird ignoriert
            searchtxt = searchtxt.upper()

        # wenn ein weiteres vorkommen gesucht werden soll
        if self.search_data.last_searched_for == searchfor:
            if flags & wx.FR_DOWN:  # vorwärts suchen
                # Startposition der Suche nach dem letzten Fund setzen
                searchfrom = self.search_data.last_searched_from[3] + len(searchfor)
                if searchfrom >= len(searchtxt) - len(searchfor) + 1:
                    # Wenn am Ende des Logs, wieder von vorne beginnen
                    searchfrom = 0
            else:  # rückwärts suchen
                # Startposition der Suche ein Zeichen vor dem letzten Fund setzen
                searchfrom = self.search_data.last_searched_from[3] - len(searchfor)

                # Wenn die Anzahl Zeichen vor der Position weniger sind als die Länge
                # des zu suchenden Strings, am Ende des Logs beginnen
                if searchfrom < len(searchfor):
                    searchfrom = len(searchtxt) - 1
        else:
            if flags & wx.FR_DOWN:  # vorwärts suchen
                searchfrom = 0  # vom Anfang suchen
            else:  # rückwärts suchen
                searchfrom = len(searchtxt) - 1  # vom Ende suchen

        if flags & wx.FR_DOWN:  # vorwärts suchen
            newpos = searchtxt.find(searchfor, searchfrom)
        else:  # rückwärts suchen
            newpos = searchtxt.rfind(searchfor, 0, searchfrom)

        if newpos == -1:  # Suchtext wurde nicht gefunden
            if flags & wx.FR_DOWN:  # vorwärts suchen
                self.search_data.last_searched_from = (0, 0, 0)  # vom Anfang suchen
            else:  # rückwärts suchen
                self.search_data.last_searched_from = (0, 0, len(searchtxt) - 1)  # vom Ende suchen
            if not self.search_data.searched_whole_ctrl:  # wurde schon alles durchsucht ohne Fund?
                self.search_data.searched_whole_ctrl = True  # noch nicht,
                ok = self.find_in_text_ctrl(source)  # aber...
                self.search_data.searched_whole_ctrl = False  # jetzt schon
                if not ok:  # und es wurde wirklich nix gefunden
                    source.SetSelection(source.InsertionPoint, source.InsertionPoint)
                    self.gui_statusbar.set_timed_status_text("Der Suchtext wurde nicht gefunden.")
                    wx.Bell()
        else:
            self.search_data.last_searched_from = (0, 0, newpos)  # der Text wurde gefunden
            self.search_data.last_searched_for = searchfor
            source.SetSelection(newpos, newpos + len(searchfor))  # also markieren/hervorheben
            source.ShowPosition(newpos)  # und in sichtbaren Bereich bringen
            return True
        return False

    # </editor-fold>
    # ---------------------------------------------------------------------------------------------------------------

    # ---------------------------------------------------------------------------------------------------------------
    # <editor-fold desc="device and parsing related methods" >

    def check_for_temp_log(self):
        pass
        # if exists(self.config.temp_logfile):
        #   ask iif found temp should be opened and which device-type
        #   if yes:
        #       change device type
        #       self.device.open_log(self.config.temp_logfile)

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

    def check_event_queue(self):
        try:
            obj = self.event_queue.get_nowait()
        except queue.Empty:
            return
        if not obj:
            return
        if isinstance(obj, list):
            wx.CallAfter(self.process_new_items, obj)
        else:
            wx.CallAfter(self.process_single_new_item, obj)

    def check_raw_queue(self):
        try:
            rcv = self.raw_queue.get_nowait()
        except queue.Empty:
            return
        if not rcv:
            return
        if type(rcv) is not list:
            rcv = [rcv]
        for item in rcv:
            try:
                item = self.devices.decode_text(item)
            except UnicodeEncodeError:
                pass
            # if self.config.create_pdf or cli_args.create_pdf:
            #     self.pdfsaver.append_text(decoded)
            wx.CallAfter(self.gui_logbook.append_text, item)

    def process_single_new_item(self, item):
        item = self.devices.prepare_for_loglist(item)
        evt = NewEntryEvent(item=item, id=0)
        evt.SetEventObject(self)
        wx.QueueEvent(self.gui_loglist, evt)

    def process_new_items(self, item_list):
        new_events = []
        self.gui_loglist.stEmptyListMsg.SetName(
            self.gui_loglist.stEmptyListMsg.GetLabel()
        )
        self.gui_loglist.SetEmptyListMsg('lade Ereignisse...')
        self.gui_loglist.stEmptyListMsg.Show()

        for item in item_list:
            new_events.append(self.devices.prepare_for_loglist(item))
        evt = NewEntryEvent(item=new_events, id=0)
        evt.SetEventObject(self)
        wx.QueueEvent(self.gui_loglist, evt)

    def open_logfile(self):
        dlg = wx.FileDialog(
            parent=None,
            message='Ereignisspeicher laden',
            wildcard=self.devices.get_wildcard(),
            defaultDir=self.config.last_path,
            style=wx.FD_FILE_MUST_EXIST | wx.FD_OPEN
        )
        rc = dlg.ShowModal()
        fname = dlg.GetPath()  # fname with path
        self.config.last_path = dlg.GetDirectory()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return
        wx.CallAfter(self.devices.open_logfile, fname)

    def do_device_cmd(self, cmd, *args):
        print("DEVICE COMMAND:", cmd, args)
        wx.CallAfter(self.devices.do_cmd, cmd, *args)

    def set_device(self, device):
        self.serial_proc_cmd.send(('set_status', False))
        self.persist_mgr.SaveAndUnregister(self.gui_loglist)
        if self.devices.current:
            self.save_eventfilter()
            idx = self.gui_menubar.FindMenu(self.devices.short_name)
            if idx != wx.NOT_FOUND:
                self.gui_menubar.Remove(idx)

        self.devices.set_device(device)
        self.config.last_device = device
        mnu = self.devices.get_device_menu()
        if mnu:
            self.gui_menubar.Insert(3, mnu, self.devices.short_name)
        self.gui_logbook.on_clear()
        self.gui_loglist.on_clear()
        self.gui_applog.on_clear()

        self.gui_loglist.SetName(f'Loglist_{self.devices.get_name()}')
        self.persist_mgr.Register(self.gui_loglist, ObjectListViewHandler)
        columns = self.devices.get_columns()
        self.gui_loglist.SetColumns(columns, repopulate=False)
        self.persist_mgr.Restore(self.gui_loglist)

        self.gui_filter.set_column_for_event_filter(self.devices.get_column_for_event_filter())
        self.parser_proc_cmd.send(('set_device', self.devices.get_module_name()))
        self.serial_proc_cmd.send(('set_device', self.devices.get_module_name()))
        self.update_gui_event_filter()

        self.serial_proc_cmd.send('get_status')
        if self.devices.can_read_serial():
            self.gui_tb_device.EnableTool(ids.ID_LOGGING_ON_OFF, True)
        else:
            self.gui_tb_device.EnableTool(ids.ID_LOGGING_ON_OFF, False)

        self.gui_tb_service.EnableTool(ids.ID_FILL_SERVICE, self.devices.can_fill_service())
        self.gui_tb_tools.EnableTool(ids.ID_REVIEW, self.devices.can_create_reviewer_report())
        wx.CallAfter(self.gui_tb_service.Refresh)
        wx.CallAfter(self.gui_tb_device.Refresh)
        wx.CallAfter(self.gui_tb_tools.Refresh)

    # </editor-fold>
    # ---------------------------------------------------------------------------------------------------------------

    # ---------------------------------------------------------------------------------------------------------------
    # <editor-fold desc="printing related methods" >

    def set_print_page_header(self):
        if not self.gui_loglist.model_objects:
            start_date = '<erstes Datum>'
            end_date = '<letztes Datum>'
        else:
            start_date = self.gui_loglist.model_objects[0]['datum']
            end_date = self.gui_loglist.model_objects[0]['datum']

            for item in iter(self.gui_loglist.model_objects[1:]):
                if item['datum'] < start_date:
                    start_date = item['datum']
                elif item['datum'] > end_date:
                    end_date = item['datum']
            start_date = start_date.FormatDate()
            end_date = end_date.FormatDate()

        self._loglist_printer.SetPageHeader(
            leftText=f"Liste der Ereignisse vom {start_date} bis {end_date}",
            rightText=f"Ausdruck vom {wx.DateTime().Today().FormatDate()}",
        )

    def get_loglist_printer(self):
        if not self._loglist_printer:
            self._loglist_printer = ListCtrlPrinter()
            self.set_print_page_header()
            self._loglist_printer.printout.printData.SetOrientation(wx.LANDSCAPE)

            report_format = self._loglist_printer.GetReportFormat()
            report_format.IsShrinkToFit = False
            report_format.IncludeImages = False
            report_format.UseListCtrlTextFormat = False
            report_format.IsColumnHeadingsOnEachPage = True
            report_format.PageHeader.canWrap = True
            report_format.PageHeader.Padding = 0
            report_format.ListHeader = None
            report_format.ColumnHeader.font.PointSize = 8
            report_format.ColumnHeader.canWrap = True
            report_format.ColumnHeader.Padding = 0
            report_format.ColumnHeader.CellPadding = 0
            report_format.Row.font.PointSize = 8
            report_format.Row.SetGridPen(wx.GREY_PEN)
            report_format.Row.Padding = 0
            report_format.Row.CellPadding = 0
            report_format.Row.canWrap = False
            report_format.ListFooter = None
            report_format.PageFooter = None
            self._loglist_printer.SetReportFormat(report_format)

        self._loglist_printer.Clear()
        self._loglist_printer.AddListCtrl(self.gui_loglist)

        return self._loglist_printer

    # </editor-fold>
    # ---------------------------------------------------------------------------------------------------------------

    # ---------------------------------------------------------------------------------------------------------------
    # <editor-fold desc="Commands called from SerialProcess" >

    def on_comport_error(self, ):
        wx.Bell()
        dlg = wx.MessageDialog(
            parent=self,
            message=f'Schnittstellenfehler ({self.config.serialcfg["port"]})!\n'
                    f'Bitte Einstellungen überprüfen.',
            caption='Fehler',
            style=wx.OK | wx.ICON_EXCLAMATION
        )
        dlg.ShowModal()

    def on_comport_status(self, status):
        wx.QueueEvent(
            self.aui_mgr.GetPaneByName('Pane_Comport').window,
            ComportStatusEvent(status=status, id=0)
        )

    # </editor-fold>
    # ---------------------------------------------------------------------------------------------------------------

    # ---------------------------------------------------------------------------------------------------------------
    # <editor-fold desc="PDF related methods" >

    # def init_timer(self):
    #     """ Start timer for PDF save. """
    #     # call the timer method on each timer event...
    #     self.Bind(wx.EVT_TIMER, self.on_timer, id=ids.ID_SAVE_TIMER)
    #     # and on start of the app.
    #     if self.config.create_pdf or cli_args.create_pdf:
    #         self.on_timer(self.dailyTimer)

    # def on_timer(self, event=None):
    #     """
    #     Will be called from timer event and on first start.
    #     On each call, calculate the time till 00:00 and start
    #     a timer with that value as intervall.
    #     """
    #     # if not event:  # and event.GetId() == ids.ID_SAVE_TIMER:
    #     #     return
    #     if isinstance(event, wx.TimerEvent):
    #         from pubsub import pub
    #         pub.sendMessage('DailyTimer')
    #     if hasattr(sys, 'frozen'):
    #         # Täglich um 00:00 Uhr
    #         span = (
    #             wx.DateTime().Today()
    #             + wx.DateSpan(days=1)
    #             - wx.DateTime().Now()
    #         )
    #     else:
    #         # zum Testen. Z.B. alle 10 Sekunden
    #         span = wx.TimeSpan().Minutes(60)
    #     self.dailyTimer.Start(span.GetMilliseconds(), wx.TIMER_ONE_SHOT)

    # def start_stop_pdf(self):
    #     self.pdfsaver.start_stop(self.config.create_pdf or cli_args.create_pdf)
    #     if self.config.create_pdf or cli_args.create_pdf:
    #         self.on_timer(self.dailyTimer)
    #     else:
    #         self.dailyTimer.Stop()
    #
    #     mn = self.toplevel.GetMenuBar().FindItemById(ids.ID_MN_PDF)
    #     mn.Check(self.config.create_pdf or cli_args.create_pdf)
    #
    #     tool = self.tb_tools.FindTool(ids.ID_PDF)
    #     tool.SetState(
    #         aui.AUI_BUTTON_STATE_CHECKED
    #         if self.config.create_pdf or cli_args.create_pdf
    #         else aui.AUI_BUTTON_STATE_NORMAL
    #     )
    #     self.tb_tools.Refresh()

    # </editor-fold>
    # ---------------------------------------------------------------------------------------------------------------

    def before_closing(self):
        if self.gui_logbook.on_close() == wx.ID_CANCEL:
            return False

        self.port_watcher.unregister_device_notifications()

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

        # if hasattr(self, 'pdfsaver'):
        #     self.pdfsaver.stop()  # make sure every received logs are saved

        self.Unbind(wx.EVT_IDLE)
        self.DeletePendingEvents()

        self.save_and_unregister()
        self.aui_mgr.UnInit()

        self.save_eventfilter()
        self.config.user_filter_active = self.gui_user_filter.GetChecked()
        self.config.user_filter_inactive = list(
            set(self.gui_user_filter.GetChoices()).difference(self.config.user_filter_active)
        )
        self.config.save()
        return True

    def send_support_email(self):
        import sys
        if sys.platform[:3] == 'win':
            from ..simplemapi import send_mail, MAPIError
        else:
            from ..send_mail import send_mail, MAPIError

        msg = (
            "<html><body>"
            "Mit dieser eMail unterstützen Sie die Weiterentwicklung des Programmes.<br/>"
            "<br/>"
            "Während der Nutzung hat das Programm möglicherweise Meldungen im Ereignisspeicher "
            "gefunden, die nicht ausgewertet werden konnten. Durch Zusendung dieser "
            "eMail können diese in einem Programm-Update ergänzt werden.<br/>"
            "<br/>"
            "Im Anhang befinden sich folgende Dateien:"
            ""
            "<table>"
            "<tr><td>Hinweise.txt</td><td>Der Inhalt der Seite 'Programm-Meldungen'</td></tr>"
            "<tr><td>Ereignisspeicher.txt</td><td>Der Inhalt der Seite 'Ereignisspeicher'</td></tr>"
            "<tr><td>ATLogger.cfg</td><td>Die Programm-Einstellungen</td></tr>"
            "</table>"
            "<br/>"
            "Weitere Infos:"
            "<pre>"
            f"\tATLogger Version: {__version__}\n"
            f"\tBetriebsystem: {wx.GetOsDescription()}"
            "</pre>"
            "<br/>"
            "Die Anhänge und Daten werden nur zur Untersuchung verwendet, um das Programm für die "
            "Erkennung der Meldungen zu ergänzen und Fehler zu beheben.<br/>"
            "<br/>"
            "Sollten Sie mit der Übermittlung nicht einverstanden sein, so entfernen sie "
            "bitte die jeweilige Datei aus dem Anhang oder verwerfen diesen Mailentwurf."
            "<br/>"
            "<br/>"
            "Mit freundlichen Grüßen,<br/>"
            "die Entwickler von ATLogger<br/>"
            "<br/>"
            "</body>"
            "</html>"
        )
        recp = "ErrorReporter@ATLogger.de"
        subj = "[ATLogger] Hinweismeldungen"

        tmp = wx.StandardPaths.Get().GetTempDir()
        finfo = os.path.join(tmp, 'Programm-Meldungen.txt')
        flog = os.path.join(tmp, 'Ereignisspeicher.txt')
        applog = self.gui_applog.GetValue()
        log = self.gui_logbook.GetValue()
        with open(finfo, 'wb') as fh:
            fh.write(bytes(applog, 'utf8'))
        with open(flog, 'wb') as fh:
            fh.write(bytes(log, 'utf8'))
        try:
            send_mail(
                to=recp,
                subject=subj,
                body=msg,
                attach=[flog, finfo, self.config.config_file_path]
            )
        except MAPIError:
            pass  # TODO: show dialog with error

    def check_for_update(self, doit=False):
        return

    def show_app_changelog(self):
        import urllib3
        import wx.lib.dialogs
        from .. import __changelog_url__
        try:
            http = urllib3.PoolManager()
            req = http.urlopen(url=__changelog_url__, method='GET', timeout=4)
            changelog_text = req.data.decode('utf8')
            rc = req.status
            req.close()
        except urllib3.exceptions.HTTPError:
            pass
        else:
            if rc == 200:
                wx.lib.dialogs.MultiMessageBox(
                    'Was sich so über die Zeit verändert hat:', 'Programmchronik',
                    msg2=changelog_text,
                    parent=self,
                    # icon=self.appicon
                )
                return
        wx.MessageBox(
            message="Die Programmchronik konnte nicht (online) abgerufen werden."
        )
