# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import atexit
import datetime
import multiprocessing
import os
import pathlib
import queue
import shutil
import sys
import requests
import json
import logging

try:
    from tuf.api.exceptions import BadVersionNumberError, UnsignedMetadataError, RepositoryError, ExpiredMetadataError
except ImportError:
    BadVersionNumberError = None
    UnsignedMetadataError = None
    RepositoryError = None
    ExpiredMetadataError = None

import wx
import wx.html
import wx.lib.agw.persist as persist
import wx.py
import wx.py
from tufup.client import Client
from wx.lib.agw import aui


def _aui_repaint_safe(self, dc=None):
    """Monkey-patch for AuiManager.Repaint: guard against zero-size client area
    (e.g. during window minimize) to prevent wxBufferedDC assertion failure."""
    w, h = self._frame.GetClientSize()
    if w <= 0 or h <= 0:
        return
    if dc is None:
        if not self._frame.IsDoubleBuffered():
            client_dc = wx.BufferedDC(wx.ClientDC(self._frame), wx.Size(w, h))
        else:
            client_dc = wx.ClientDC(self._frame)
        dc = client_dc
    pt = self._frame.GetClientAreaOrigin()
    if pt.x != 0 or pt.y != 0:
        dc.SetDeviceOrigin(pt.x, pt.y)
    self.Render(dc)


aui.AuiManager.Repaint = _aui_repaint_safe

from .applogctrl import AppLogCtrl
from .dialogs import AboutDialog, ChangelogDialog, MessageDialog, UpdateInfoDialog, UpdateDebugDialog
from .dlg_config import ConfigDialog, OptInDialog, apply_opt_in_selection
from .logctrl import LogCtrl
from .loglistctrl import LoglistDV
from .loglistctrl import LoglistPanel
from .loglistctrl import LoglistDVHandler
from .mainbook import Mainbook
from .mainbook import UINotebook
from .menu import UIMenubar
from .servicefilectrl import ServiceFileCtrl
from .statusbar import CustomStatusBar
from .toolbar import UIToolbars
from .update_installer import build_changelog_url, build_update_install_callback, build_windows_update_install_kwargs
from .. import __app__
from .. import __channel__
from .. import __copyright__
from .. import __version__
from .. import ids
from .. import diagnostics
from .. import logger as log
from ..atlevents import ComportStatusEvent
from ..atlevents import EVT_PORT_CHANGE
from ..atlevents import NewEntryEvent
from ..cli import cli_args
from ..config import Config
from ..devices import Devices
from ..images import get_bitmap, get_logo, make_qr_bitmap
from ..crash_handler import SubprocessCrashEvent
from ..parser_process import ParserProcess
from ..port_watcher import PortWatcher
from ..serial_process import SerialProcess
from ..single_instance import collect_app_urls
from ..utils import get_data_dir, get_prog_dir
from serialx.tools.list_ports import comports as list_ports


DEFAULT_MAINFRAME_SIZE = wx.Size(1124, 768)


def _crash_test_worker(event_queue, process_name='TestWorker'):
    """Hilfsfunktion fuer echten Subprocess-Crash-Test. Muss auf Modul-Ebene liegen (spawn-Pickling)."""
    import sys
    from atl.crash_handler import install_subprocess_crash_handler, send_subprocess_crash
    install_subprocess_crash_handler(event_queue, process_name)
    try:
        raise RuntimeError(f'Test-Crash im Subprozess (echt) [{process_name}]')
    except Exception:
        send_subprocess_crash(event_queue, process_name, sys.exc_info())
        raise


class SearchData(wx.FindReplaceData):
    last_searched_for = ''
    last_searched_from = (0, 0, 0)
    searched_whole_ctrl = False


class MainFrame(wx.Frame, UIToolbars, UINotebook, UIMenubar):
    def __init__(self):
        super().__init__(
            parent=None,
            title=f"{__app__}{' (Beta)' if __channel__ == 'beta' else ''} {__version__} {__copyright__}",
            size=DEFAULT_MAINFRAME_SIZE,
            name='MainFrame',
            style=wx.DEFAULT_FRAME_STYLE | wx.FRAME_EX_CONTEXTHELP,
        )
        self.SetIcon(wx.Icon(get_logo()))

        _manual_path = os.path.join(get_prog_dir(), 'docs', 'Benutzerhandbuch.html')
        if not os.path.exists(_manual_path):
            # Fallback: relativ zu dieser Datei (src/atl/gui/ -> Projektroot)
            _manual_path = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'docs', 'Benutzerhandbuch.html')
            _manual_path = os.path.normpath(_manual_path)
        if os.path.exists(_manual_path):
            self._manual_path = _manual_path
        else:
            self._manual_path = None
            log.debug(f"Handbuch nicht gefunden: {_manual_path}")

        self.port_watcher = PortWatcher(self)
        self.Bind(EVT_PORT_CHANGE, self.on_port_change)
        self.gui_akku_dlg = None
        self.gui_ntfy_chat_dlg = None
        self._loglist_printer = None
        self.search_data = SearchData()
        self.startup_urls = []

        self.config = config = Config()
        self._first_start = not os.path.exists(config.config_file_path)
        config.load()
        if self._first_start:
            self._show_first_start_opt_in_dialog(config)
        diagnostics.init_sentry(config)
        self._sentry_flush_timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.on_sentry_flush_timer, self._sentry_flush_timer)
        self._update_sentry_flush_timer()

        # Bereinige ignorierte Versionen (entferne Versionen <= aktuelle Version)
        if config.ignored_versions:
            try:
                def parse_v(v):
                    return [int(x) for x in str(v).split('.')]
                
                curr_v = parse_v(__version__)
                original_count = len(config.ignored_versions)
                config.ignored_versions = [
                    v for v in config.ignored_versions 
                    if parse_v(v) > curr_v
                ]
                if len(config.ignored_versions) != original_count:
                    log.info(f"Cleaned up {original_count - len(config.ignored_versions)} old ignored versions.")
                    config.save()
            except Exception as e:
                log.warning(f"Could not clean up ignored_versions: {e}")

        # Session-Modus (CLI-Argumente haben Vorrang für diese Session)
        self.debug_active = config.debug or cli_args.debug
        self.verbose_active = config.verbose or cli_args.verbose

        if self.debug_active:
            log.set_loglevel(logging.DEBUG)
        elif self.verbose_active:
            log.set_loglevel(logging.INFO)
        else:
            log.set_loglevel(logging.WARNING)
        log.init_file_logging()

        if cli_args.create_pdf:
            config.create_pdf = True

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
        # Poll-Mechanismus für Event-/Raw-Queues per Timer initialisieren
        self._init_queue_timer()
        # self.activity = ActivityIndicator(self)

        self.raw_queue = raw_queue = multiprocessing.Queue()
        self.serial_queue = multiprocessing.Queue()
        self.event_queue = multiprocessing.Queue()

        self.devices: Devices = Devices(self.serial_queue, self.raw_queue, config, parent=self)
        last_device = config.get('last_device', self.devices.get_names()[0])
        try:
            self.devices.set_device(last_device)
        except KeyError:
            last_device = self.devices.get_names()[0]
            self.devices.set_device(last_device)

        # start the thread for device_parser event parsing
        self.parser_proc_cmd, parser2mcp_cmd_pipe = multiprocessing.Pipe()
        self.parser_proc = ParserProcess(self.serial_queue, self.event_queue, parser2mcp_cmd_pipe)
        self.parser_proc.daemon = False
        self.parser_proc_cmd.send(['set_device', self.devices.get_module_name()])
        self.parser_proc.start()

        # start the serial receiver process
        self.serial_proc_cmd, serial_cmd = multiprocessing.Pipe()
        self.serial_proc = SerialProcess(raw_queue, self.serial_queue, serial_cmd, self.event_queue)
        self.serial_proc.daemon = True
        self.serial_proc.start()

        self.gui_logbook: LogCtrl = self.FindWindowByName('Logbook')
        # Provide queues to the logbook control so it can dispatch pasted/file data
        try:
            self.gui_logbook.serial_queue = self.serial_queue
            self.gui_logbook.raw_queue = self.raw_queue
        except Exception:
            pass
        self.gui_filter: LoglistPanel = self.FindWindowByName('LoglistPanel')
        self.gui_applog: AppLogCtrl = self.FindWindowByName('AppLog')
        self.gui_device_choice_ctrl = self.FindWindowByName('DeviceChoiceCtrl')
        self.gui_comport_choice_ctrl = self.FindWindowByName('ComportChoiceCtrl')
        # self.gui_device_toolbar = self.FindWindowByName('Toolbar_Device')
        self.gui_tb_device = self.aui_mgr.GetPaneByName('Pane_Device').window
        self.gui_tb_comport = self.aui_mgr.GetPaneByName('Pane_Comport').window
        self.gui_tb_ntfy = self.aui_mgr.GetPaneByName('Pane_ntfy').window
        self.gui_tb_service = self.aui_mgr.GetPaneByName('Pane_Service').window
        self.gui_tb_tools = self.aui_mgr.GetPaneByName('Pane_Tools').window
        self.gui_tb_editxl_align: aui.AuiToolBar = self.aui_mgr.GetPaneByName('Pane_EditXl_Align').window
        self.gui_tb_editxl_font: aui.AuiToolBar = self.aui_mgr.GetPaneByName('Pane_EditXl_Font').window
        self.gui_tb_logbook: aui.AuiToolBar = self.aui_mgr.GetPaneByName('Pane_Logbook').window
        self.gui_tb_search: aui.AuiToolBar = self.aui_mgr.GetPaneByName('Pane_Search').window
        self.gui_tb_debug: aui.AuiToolBar = self.aui_mgr.GetPaneByName('Pane_Debug').window
        self.gui_menubar: wx.MenuBar = self.GetMenuBar()
        self.gui_loglist: LoglistDV = self.FindWindowById(ids.ID_LOGLIST)
        self.gui_xlbook: ServiceFileCtrl = self.FindWindowByName('xlBook')
        self.gui_xlbook.devices = self.devices
        self.gui_mainbook: Mainbook = self.FindWindowByName('Mainbook')
        self.gui_statusbar: CustomStatusBar = self.GetStatusBar()
        self.register_and_restore()
        if self._first_start:
            self.CentreOnScreen()
        self.set_device(last_device)
        self.gui_device_choice_ctrl.SetItems(self.devices.get_names())
        self.gui_device_choice_ctrl.SetStringSelection(last_device)
        saved_port = config.serialcfg.get('port')
        if saved_port and saved_port in self.gui_comport_choice_ctrl.GetItems():
            self.gui_comport_choice_ctrl.SetStringSelection(saved_port)

        self.update_device_choice_ctrl()
        self.update_comport_choice_ctrl()

        # Debug Toolbar Sichtbarkeit erzwingen (überschreibt geladene Perspektive)
        debug_pane = self.aui_mgr.GetPane('Pane_Debug')
        if debug_pane.IsOk():
            debug_pane.Show(self.debug_active or self.verbose_active)
        
        self.aui_mgr.Update()

        # self.pdfsaver = PdfSaver(config)
        # self.dailyTimer = wx.Timer(owner=self, id=ids.ID_SAVE_TIMER)
        # wx.CallAfter(self.init_timer)

        wx.CallAfter(self.port_watcher.register_device_notifications)
        wx.CallAfter(self._check_crash_recovery)
        wx.CallAfter(self.check_for_temp_log)
        wx.CallAfter(self.update_view_menu)
        wx.CallAfter(self._update_ntfy_button, self.config.ntfy_enabled)
        wx.CallAfter(self._update_synochat_button, self.config.synochat_enabled)
        wx.CallAfter(self.update_serial_port)
        wx.CallAfter(self.check_for_update)
        self.bindings()

    def get_config(self):
        return self.config

    def handle_single_instance_args(self, argv=None):
        argv = list(argv or [])
        app_urls = collect_app_urls(argv)
        self.startup_urls.extend(app_urls)
        self._activate_existing_window()
        if app_urls:
            for app_url in app_urls:
                log.info(
                    'URL-Aufruf empfangen: %s (Aktion=%s, Parameter=%s)',
                    app_url.raw,
                    app_url.action,
                    dict(app_url.params),
                )
            if hasattr(self, 'gui_statusbar') and self.gui_statusbar is not None:
                self.gui_statusbar.SetStatusText(f'URL-Aufruf empfangen: {app_urls[-1].raw}')
        elif argv:
            log.info('Startargumente von weiterer Instanz empfangen: %s', argv)

    def _activate_existing_window(self):
        try:
            if self.IsIconized():
                self.Iconize(False)
            self.Raise()
            self.RequestUserAttention()
        except RuntimeError:
            pass
        except Exception:
            log.exception('ATLogger-Fenster konnte nicht aktiviert werden')

    def _show_first_start_opt_in_dialog(self, config):
        with OptInDialog(self, config) as dlg:
            if dlg.ShowModal() == wx.ID_OK:
                dlg.get_config(config)
            else:
                apply_opt_in_selection(config, False, False)
        config.save()

    def create_gui(self):
        self.SetStatusBar(CustomStatusBar(self))
        self.SetMenuBar(self.create_menubar())
        self.create_toolbars()
        self.create_notebook()
        self.aui_mgr.Update()

        # define some global hotkeys
        hotkeys = [
            # wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('f'), ID_SEARCH_DLG),
            # wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('q'), wx.ID_CLOSE),
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, wx.WXK_F3, ids.ID_SEARCH_NEXT),
            wx.AcceleratorEntry(wx.ACCEL_SHIFT, wx.WXK_F3, ids.ID_SEARCH_PREV),
            wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('c'), ids.ID_COPY_MARKED),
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
        self.Bind(wx.EVT_MENU, self.on_ntfy_chat, id=ids.ID_NTFY_CHAT)
        self.Bind(wx.EVT_MENU, self.on_close, id=wx.ID_EXIT)
        self.Bind(wx.EVT_MENU, self.on_about, id=wx.ID_ABOUT)
        self.Bind(wx.EVT_MENU, self.on_pycrust, id=ids.ID_PYCRUST)
        self.Bind(wx.EVT_MENU, self.on_open_logfile, id=ids.ID_OPEN_LOG)
        self.Bind(wx.EVT_MENU, self.on_toggle_pane, id=ids.ID_TB_COMPORT, id2=ids.ID_TB_TOOLS)
        self.Bind(wx.EVT_MENU, self.on_app_changelog, id=ids.ID_HISTORY)
        self.Bind(wx.EVT_MENU, self.on_email_app_msg, id=ids.ID_EMAIL_APP_MSG)
        self.Bind(wx.EVT_MENU, self.on_email_log_file, id=ids.ID_EMAIL_LOG_FILE)
        self.Bind(wx.EVT_MENU, self.on_update_check, id=ids.ID_APPUPDATE)
        self.Bind(wx.EVT_MENU, self.on_reset_layout, id=ids.ID_RESET_LAYOUT)
        self.Bind(wx.EVT_MENU, self.on_reset_config, id=ids.ID_RESET_CONFIG)
        self.Bind(wx.EVT_MENU, self.on_create_servicefile, id=ids.ID_NEW_SHEET_DEVICE)
        self.Bind(wx.EVT_MENU, self.on_create_mg_list, id=ids.ID_MG_LIST_FROM_CONFIG)
        self.Bind(wx.EVT_MENU, self.on_create_statistic, id=ids.ID_STATISTIC)
        self.Bind(wx.EVT_MENU, self.on_compare_servicefiles, id=ids.ID_COMPARE_SERVICEFILES)
        self.Bind(wx.EVT_TEXT_ENTER, self.on_search_from_txtctrl, id=ids.ID_SEARCH_STRING)
        self.Bind(wx.EVT_TOOL, self.on_test, id=ids.ID_TEST)
        self.Bind(wx.EVT_TOOL, self.on_accu_calc, id=ids.ID_ACCUCALC)
        self.Bind(wx.EVT_TOOL, self.on_logging_switch, id=ids.ID_LOGGING_ON_OFF)
        self.Bind(wx.EVT_TOOL, self.on_ntfy_switch, id=ids.ID_NTFY_ON_OFF)
        self.Bind(wx.EVT_TOOL, self.on_ntfy_qr, id=ids.ID_NTFY_QR)
        self.Bind(wx.EVT_TOOL, self.on_synochat_switch, id=ids.ID_SYNOCHAT_ON_OFF)
        self.Bind(wx.EVT_TOOL, self.on_search_dlg, id=ids.ID_SEARCH_DLG)
        self.Bind(wx.EVT_TOOL, self.on_search_next, id=ids.ID_SEARCH_NEXT)
        self.Bind(wx.EVT_TOOL, self.on_search_prev, id=ids.ID_SEARCH_PREV)
        self.Bind(aui.EVT_AUI_PANE_CLOSED, self.on_toggle_pane)
        self.Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)
        self.Bind(wx.EVT_MENU, self.on_copy_marked, id=ids.ID_COPY_MARKED)

        def on_button(event):
            event.Skip()
            wx.GetApp().ShowInspectionTool()
        self.Bind(wx.EVT_TOOL, on_button, id=ids.ID_WIT)

        # wx.wxEVT_MENU is the same as wx.wxEVT_TOOL
        # self.Bind(wx.EVT_TOOL, self.on_open_logfile, id=ids.ID_OPEN_LOG)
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

    def on_copy_marked(self, event):
        page = wx.FindWindowByName('Mainbook')
        if page is None:
            return
        page = page.GetCurrentPage()
        if page is None:
            return
        loglist = None
        if hasattr(page, 'loglist'):
            loglist = page.loglist
        elif hasattr(page, 'on_copy_marked'):
            page.on_copy_marked(event)
            return
        if loglist is not None and hasattr(loglist, '_copy_marked_with_dialog'):
            loglist._copy_marked_with_dialog()
        elif loglist is not None and hasattr(loglist, 'on_copy_marked'):
            loglist.on_copy_marked(event)

    def on_clear(self, event):
        event.Skip()
        self.serial_proc_cmd.send('clear_log')
        self.parser_proc_cmd.send('clear_log')

    def on_help(self, event):
        if event.GetEventType() == wx.EVT_HELP.typeId or event.GetId() == wx.ID_HELP:
            log.debug("activate help")
            # self._open_manual()
            # return
        log.debug('pos:', event.GetPosition())
        log.debug('mouse:', wx.GetMousePosition())
        try:
            obj = wx.FindWindowAtPoint(event.GetPosition())
            help_key = obj.GetName()
            log.debug('find obj:', obj.GetName())
            if isinstance(obj, wx.lib.agw.aui.AuiToolBar):
                item: wx.lib.agw.aui.AuiToolBarItem = obj.HitTest(*event.GetPosition())
                if item:
                    help_key += '_' + item.GetLabel().replace(' ', '_').rstrip('...')
                    log.debug('\tlabel:', item.GetLabel())
                    log.debug('\tkind', item.GetKind())
                    log.debug('\twindow:', item.GetWindow())
                else:
                    log.debug('\tno item hit')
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
                log.debug('Origin_Unknown')
            elif event.GetOrigin() == wx.HelpEvent.Origin_HelpButton:
                log.debug('Origin_HelpButton')
            elif event.GetOrigin() == wx.HelpEvent.Origin_Keyboard:
                log.debug('Origin_Keyboard')
            else:
                log.debug('unknown Origin value')
        except:
            pass
        try:
            log.debug('event obj:', event.GetEventObject().GetName())
        except:
            pass
        try:
            log.debug('target win:', event.GetEventObject().TargetWindow.Name())
        except:
            pass
        try:
            log.debug('evt obj parent:', event.GetEventObject().Parent.GetName(), event.GetEventObject().Parent)
        except:
            pass
        try:
            log.debug('fnd obj parent:', obj.GetParent().GetName(), obj.GetParent())
        except:
            pass
        try:
            log.debug('evt obj grand parent:', event.GetEventObject().GrandParent.GetName(), event.GetEventObject().GrandParent)
        except:
            pass
        try:
            log.debug('find obj grand parent:', obj.GetGrandParent().GetName(), obj.GetGrandParent())
        except:
            pass
        log.debug('------------------------------------------------------------------------------------------')
        try:
            log.debug(f'help key: {help_key}')
        except UnboundLocalError:
            log.debug('F1 key on Menu pressed?')
        log.debug('------------------------------------------------------------------------------------------')
        event.Skip()

    def on_activate_help(self, event):
        log.debug("activate help")
        help = wx.ContextHelp(self)
        # help.BeginContextHelp()

    def on_detailed_help(self, event):
        log.debug("detailed event:", event)
        self._open_manual()

    def _open_manual(self):
        if self._manual_path:
            wx.LaunchDefaultBrowser('file:///' + self._manual_path.replace('\\', '/'))
        else:
            wx.MessageBox('Handbuch nicht gefunden.', 'Hilfe', wx.OK | wx.ICON_INFORMATION)

    def on_about(self, _):
        dlg = AboutDialog(self)
        dlg.ShowModal()
        dlg.Destroy()

    def on_ntfy_chat(self, _):
        from .dlg_ntfy_chat import NtfyChatFrame
        if self.gui_ntfy_chat_dlg:
            self.gui_ntfy_chat_dlg.Show()
            wx.CallAfter(self.gui_ntfy_chat_dlg.SetFocus)
            return

        def on_close(_):
            self.gui_ntfy_chat_dlg.Unbind(wx.EVT_CLOSE)
            self.gui_ntfy_chat_dlg.Destroy()
            self.gui_ntfy_chat_dlg = None

        self.gui_ntfy_chat_dlg = NtfyChatFrame(None, self.config)
        self.gui_ntfy_chat_dlg.Bind(wx.EVT_CLOSE, on_close)
        self.gui_ntfy_chat_dlg.Show()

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
        if hasattr(self, '_sentry_flush_timer') and self._sentry_flush_timer.IsRunning():
            self._sentry_flush_timer.Stop()
        # Die Schliessen-Anforderung ist hier vollstaendig behandelt. Wenn das
        # Event weitergereicht wird, fuehrt wx den Default-Close ebenfalls aus,
        # waehrend unten bereits ein Destroy eingeplant ist. Das kann beim
        # Beenden zu doppeltem Destroy/Cleanup und damit zu Haengern fuehren.
        wx.CallAfter(self.Destroy)

    def _flush_sentry_outbox(self) -> None:
        if diagnostics.error_reports_enabled():
            diagnostics.flush_outbox_async()

    def _update_sentry_flush_timer(self) -> None:
        if not hasattr(self, '_sentry_flush_timer'):
            return
        if diagnostics.error_reports_enabled():
            self._sentry_flush_timer.Start(diagnostics.SENTRY_OUTBOX_FLUSH_INTERVAL_MS)
            wx.CallAfter(self._flush_sentry_outbox)
        elif self._sentry_flush_timer.IsRunning():
            self._sentry_flush_timer.Stop()

    def on_sentry_flush_timer(self, _event) -> None:
        self._flush_sentry_outbox()

    def on_config(self, _, page=None):
        config_dlg = ConfigDialog(self, self.config, self.devices)
        if page == 'ntfy':
            # ntfy-Seite ist Index 5 im LabelBook
            config_dlg.book.SetSelection(5)
        # TODO: serielle Verbindung trennen
        if config_dlg.ShowModal() == wx.ID_OK:
            config_dlg.get_config()
            self.config.save()
            diagnostics.init_sentry(self.config)
            self._update_sentry_flush_timer()

            # Session-Status aktualisieren
            self.debug_active = self.config.debug or cli_args.debug
            self.verbose_active = self.config.verbose or cli_args.verbose

            if self.debug_active:
                log.set_loglevel(logging.DEBUG)
            elif self.verbose_active:
                log.set_loglevel(logging.INFO)
            else:
                log.set_loglevel(logging.WARNING)
            log.init_file_logging()

            # Toolbar-ChoiceCtrl (COM/URL) neu befüllen und Auswahl anwenden
            self.update_comport_choice_ctrl()
            self.gui_comport_choice_ctrl.SetStringSelection(self.config.serialcfg['port'])
            self.update_serial_port()
            # self.start_stop_pdf()
            self.parser_proc_cmd.send(('set_ntfy_config', self._ntfy_config_dict()))
            self.parser_proc_cmd.send(('set_synochat_config', self._synochat_config_dict()))
            self._update_ntfy_button(self.config.ntfy_enabled)
            self._update_synochat_button(self.config.synochat_enabled)
            pane = self.aui_mgr.GetPane('Pane_Debug')
            if pane.IsOk():
                pane.Show(self.debug_active or self.verbose_active)
                self.aui_mgr.Update()
                wx.CallAfter(self.update_view_menu)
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

    def on_compare_servicefiles(self, event):
        self.gui_xlbook.sheet_from_device(self.devices.compare_servicefiles)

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

    def on_email_log_file(self, event):
        event.Skip()
        wx.CallAfter(self.send_log_file_email)

    def on_idle(self, event):
        """ will be called on idle """
        if not self: return
        self.check_cmd_pipe(self.serial_proc_cmd)
        self.check_cmd_pipe(self.parser_proc_cmd)
        self.check_event_queue()
        self.check_raw_queue()
        event.Skip()

    # Timer-getriggerter Poll für Queues – entkoppelt von Idle-Phasen, um Latenz zu verringern
    def _init_queue_timer(self):
        try:
            # bereits vorhanden? nichts tun
            if getattr(self, '_queue_timer', None):
                return
        except Exception:
            pass
        self._queue_timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.on_queue_timer, self._queue_timer)
        # 30 ms: zügig, aber UI-freundlich
        self._queue_timer.Start(30)

    def on_queue_timer(self, _evt):
        # Befehls-Pipes weiterhin im Idle prüfen (kurzlebig),
        # hier nur die Datenpfade in kurzen Intervallen ziehen
        # Während des Shutdowns nichts mehr pollen
        if getattr(self, '_is_shutting_down', False):
            return
        self.check_event_queue()
        self.check_raw_queue()

    def on_logging_switch(self, event):
        wx.CallAfter(
            self.serial_proc_cmd.send, ('set_status', event.IsChecked())
        )

    def on_ntfy_switch(self, event):
        if event.IsChecked():
            server = (self.config.ntfy_server or '').strip()
            topic = (self.config.ntfy_topic or '').strip()
            if not server or not topic:
                self._update_ntfy_button(False)
                dlg = wx.Dialog(
                    self,
                    title='ntfy – Konfiguration unvollständig',
                    style=wx.DEFAULT_DIALOG_STYLE,
                )
                szr = wx.BoxSizer(wx.VERTICAL)
                szr.Add(
                    wx.StaticText(
                        dlg,
                        label=(
                            "Mitteilungen können nicht aktiviert werden.\n\n"
                            "Bitte zuerst Server-URL und Topic in den "
                            "Einstellungen (Push/ntfy) konfigurieren."
                        )
                    ),
                    0, wx.ALL, 12
                )
                btn_szr = wx.StdDialogButtonSizer()
                btn_settings = wx.Button(dlg, wx.ID_ANY, label='Einstellungen öffnen…')
                btn_ok = wx.Button(dlg, wx.ID_OK, label='OK')
                btn_settings.Bind(
                    wx.EVT_BUTTON,
                    lambda e: (dlg.EndModal(wx.ID_OK), self.on_config(None, page='ntfy'))
                )
                btn_szr.Add(btn_settings, 0, wx.RIGHT, 8)
                btn_szr.Add(btn_ok, 0)
                btn_szr.Realize()
                szr.Add(btn_szr, 0, wx.ALIGN_RIGHT | wx.ALL, 8)
                dlg.SetSizerAndFit(szr)
                dlg.CenterOnParent()
                dlg.ShowModal()
                dlg.Destroy()
                return
        self.config.ntfy_enabled = event.IsChecked()
        self.parser_proc_cmd.send(('set_ntfy_config', self._ntfy_config_dict()))
        self.parser_proc_cmd.send(('set_synochat_config', self._synochat_config_dict()))
        self._update_ntfy_button(self.config.ntfy_enabled)

    def on_ntfy_qr(self, event):
        """Zeigt ein transientes Tooltip-Popup mit den QR-Codes für die ntfy-Verbindung."""
        server = (self.config.ntfy_server or 'https://ntfy.sh').strip()
        topic = (self.config.ntfy_topic or '').strip()
        if not topic:
            return

        server_clean = server.rstrip('/')
        ntfy_url = f'{server_clean}/{topic}'

        popup = wx.PopupTransientWindow(self, wx.SIMPLE_BORDER)
        panel = wx.Panel(popup)

        szr = wx.BoxSizer(wx.VERTICAL)
        qr_row = wx.BoxSizer(wx.HORIZONTAL)

        # QR 1: vollständige Kanal-URL
        col1 = wx.BoxSizer(wx.VERTICAL)
        col1.Add(wx.StaticText(panel, label='Kanal-URL:'), 0, wx.BOTTOM, 4)
        bmp1 = wx.StaticBitmap(panel, bitmap=make_qr_bitmap(ntfy_url, size=180))
        col1.Add(bmp1, 0)
        col1.Add(wx.StaticText(panel, label=ntfy_url), 0, wx.TOP, 4)

        # QR 2: nur Kanal-Name (Topic)
        col2 = wx.BoxSizer(wx.VERTICAL)
        col2.Add(wx.StaticText(panel, label='Kanal-Name (Topic):'), 0, wx.BOTTOM, 4)
        bmp2 = wx.StaticBitmap(panel, bitmap=make_qr_bitmap(topic, size=180))
        col2.Add(bmp2, 0)
        col2.Add(wx.StaticText(panel, label=topic), 0, wx.TOP, 4)

        qr_row.Add(col1, 0, wx.ALL, 12)
        qr_row.Add(col2, 0, wx.ALL, 12)
        szr.Add(qr_row, 0, wx.EXPAND)

        panel.SetSizer(szr)
        szr.Fit(panel)

        popup_szr = wx.BoxSizer(wx.VERTICAL)
        popup_szr.Add(panel, 0, wx.ALL, 2)
        popup.SetSizerAndFit(popup_szr)

        # Klick innerhalb des Popups soll es ebenfalls schließen
        def _dismiss(e):
            popup.Dismiss()
        for w in [popup, panel] + list(panel.GetChildren()):
            w.Bind(wx.EVT_LEFT_DOWN, _dismiss)

        # Popup unterhalb des Toolbar-Buttons positionieren
        btn_rect = self.gui_tb_ntfy.GetToolRect(ids.ID_NTFY_QR)
        pos = self.gui_tb_ntfy.ClientToScreen(btn_rect.GetBottomLeft())
        popup.Position(pos, (0, 0))
        popup.Popup()

    def on_synochat_switch(self, event):
        self.config.synochat_enabled = event.IsChecked()
        self.parser_proc_cmd.send(('set_synochat_config', self._synochat_config_dict()))
        self._update_synochat_button(self.config.synochat_enabled)

    def _update_synochat_button(self, enabled: bool):
        icon = 'icons8-synochat-64-gn.png' if enabled else 'icons8-synochat-64-og.png'
        self.gui_tb_ntfy.ToggleTool(ids.ID_SYNOCHAT_ON_OFF, enabled)
        self.gui_tb_ntfy.SetToolBitmap(ids.ID_SYNOCHAT_ON_OFF, get_bitmap(icon))
        self.gui_tb_ntfy.Refresh()

    def _update_ntfy_button(self, enabled: bool):
        icon = 'icons8-push-benachrichtigungen-64-gn.png' if enabled else 'icons8-push-benachrichtigungen-64-og.png'
        self.gui_tb_ntfy.ToggleTool(ids.ID_NTFY_ON_OFF, enabled)
        self.gui_tb_ntfy.SetToolBitmap(ids.ID_NTFY_ON_OFF, get_bitmap(icon))
        # QR-Tool dynamisch hinzufügen/entfernen je nach Config-Daten
        has_config = bool(
            (self.config.ntfy_server or '').strip() and
            (self.config.ntfy_topic or '').strip()
        )
        has_tool = self.gui_tb_ntfy.FindTool(ids.ID_NTFY_QR) is not None
        if has_config and not has_tool:
            self.gui_tb_ntfy.AddSimpleTool(
                tool_id=ids.ID_NTFY_QR,
                label='QR-Codes',
                bitmap=make_qr_bitmap((self.config.ntfy_topic or '').strip()),
                short_help_string='Verbindungs-QR-Codes anzeigen',
            )
            self.gui_tb_ntfy.Realize()
        elif not has_config and has_tool:
            self.gui_tb_ntfy.DeleteTool(ids.ID_NTFY_QR)
            self.gui_tb_ntfy.Realize()
        self.gui_tb_ntfy.Refresh()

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
        wx.MessageBox(
            "Druckfunktion derzeit nicht verfügbar.",
            "Drucken",
            wx.OK | wx.ICON_INFORMATION,
            parent=self,
        )

    def on_print_preview(self, _):
        wx.MessageBox(
            "Druckvorschau derzeit nicht verfügbar.",
            "Druckvorschau",
            wx.OK | wx.ICON_INFORMATION,
            parent=self,
        )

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
            log.debug("SearchDialog: keine bestehende Instanz gefunden – neu erstellen")
            try:
                from .search_dialog import SearchDialog as _CustomSearchDialog
                dlg = _CustomSearchDialog(self, self.search_data, "Suchen")
                dlg.SetName('SearchDialog')
            except Exception:
                log.exception("SearchDialog: Eigener Dialog konnte nicht erstellt werden")
                return
        else:
            log.debug("SearchDialog: bestehende Instanz gefunden (shown=%s)", dlg.IsShown())

        # Persistenz nur beim Erst-Erzeugen: RegisterAndRestore
        if not self.persist_mgr.Find(dlg):
            try:
                self.persist_mgr.RegisterAndRestore(dlg)
            except Exception:
                log.exception("SearchDialog: RegisterAndRestore fehlgeschlagen")

        # Anzeigen/aktivieren
        try:
            dlg.Show()
            dlg.Raise()
        except Exception:
            log.exception("SearchDialog: Fehler bei Show()/Raise()")
        wx.CallAfter(dlg.SetFocus)

    def on_search_dlg_close(self, event):
        dlg = event.GetEventObject()
        try:
            self.persist_mgr.SaveAndUnregister(dlg)
        except Exception:
            log.exception("SearchDialog: Fehler in SaveAndUnregister()")
        try:
            dlg.Destroy()
        except Exception:
            log.exception("SearchDialog: Fehler bei Destroy()")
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
        choices = [
            'Crash-Test: Hauptprozess (sys.excepthook)',
            'Crash-Test: ParserProcess simuliert (event_queue)',
            'Crash-Test: SerialProcess simuliert (event_queue)',
            'Crash-Test: ParserProcess echt (spawn + RuntimeError)',
            'Crash-Test: SerialProcess echt (spawn + RuntimeError)',
            'Update-Server-Test',
        ]
        dlg = wx.SingleChoiceDialog(self, 'Test auswaehlen:', 'Debug-Test', choices)
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return
        idx = dlg.GetSelection()
        dlg.Destroy()
        {0: self._test_main_crash_handler,
         1: lambda: self._test_subprocess_crash_simulated('ParserProcess'),
         2: lambda: self._test_subprocess_crash_simulated('SerialProcess'),
         3: lambda: self._test_subprocess_crash_real('ParserProcess'),
         4: lambda: self._test_subprocess_crash_real('SerialProcess'),
         5: self._test_update_server}.get(idx, lambda: None)()

    def _test_main_crash_handler(self):
        try:
            raise RuntimeError('Test-Crash im Hauptprozess (sys.excepthook-Test)')
        except RuntimeError:
            sys.excepthook(*sys.exc_info())

    def _test_subprocess_crash_simulated(self, process_name='ParserProcess'):
        import datetime
        evt = SubprocessCrashEvent(
            process_name=f'{process_name} (simuliert)',
            traceback_text=f'Traceback (simulated):\n  File "test", line 1\nRuntimeError: Test-Crash simuliert [{process_name}]\n',
            timestamp=datetime.datetime.now().isoformat(),
        )
        self.event_queue.put_nowait(evt)
        wx.CallAfter(self.check_event_queue)

    def _test_subprocess_crash_real(self, process_name='ParserProcess'):
        import multiprocessing as _mp
        ctx = _mp.get_context('spawn')
        p = ctx.Process(target=_crash_test_worker, args=(self.event_queue, process_name), daemon=True)
        p.start()

    def _test_update_server(self):
        # Detaillierter Update-Test für Debug-Modus
        import requests
        results = ["=== Update-Funktionalität Test ==="]
        changelog_data = None
        
        # 1. URLs prüfen (kanalabhängig)
        if self.config.update_beta:
            base_url = self.config.update_url_beta.rstrip('/')
        else:
            base_url = self.config.update_url.rstrip('/')
        metadata_url = f"{base_url}/metadata/"
        targets_url = f"{base_url}/targets/"
        results.append(f"Kanal: {'Beta' if self.config.update_beta else 'Stable'}")
        results.append(f"Base URL: {base_url}")
        
        # 2. Server-Erreichbarkeit prüfen (HTTP HEAD)
        for name, url in [("Metadata", metadata_url), ("Targets", targets_url)]:
            try:
                # Prüfe eine konkrete Datei für Metadaten, bei Targets ist 403 (No Index) oft normal
                if name == "Metadata":
                    test_url = f"{url}timestamp.json"
                else:
                    test_url = url
                
                resp = requests.head(test_url, timeout=5)
                if resp.status_code < 400:
                    status = "OK"
                elif resp.status_code == 403 and name == "Targets":
                    status = "OK (Verzeichniszugriff eingeschränkt, aber vermutlich erreichbar)"
                else:
                    status = f"Fehler {resp.status_code}"
                
                results.append(f"{name} Server ({test_url}): {status}")
            except Exception as e:
                results.append(f"{name} Server: Verbindung fehlgeschlagen ({e})")

        # 2b. Changelog prüfen
        try:
            cl_url = build_changelog_url(base_url)
            resp = requests.get(cl_url, timeout=5)
            if resp.status_code == 200:
                changelog_data = resp.json()
                results.append(f"Changelog Server ({cl_url}): OK")
                
                # Versionen sortieren (absteigend)
                def parse_v(v):
                    try:
                        return [int(x) for x in str(v).split('.')]
                    except:
                        return [0]
                
                versions = sorted(changelog_data.keys(), key=parse_v, reverse=True)
                top_3 = versions[:5]
                if top_3:
                    results.append(f"Verfügbare Versionen im Changelog: {', '.join(top_3)}")
            else:
                results.append(f"Changelog Server ({cl_url}): Fehler {resp.status_code}")
        except Exception as e:
            results.append(f"Changelog Server: Verbindung fehlgeschlagen ({e})")

        # 3. root.json Pfad prüfen (kanalabhängig)
        base_dir = sys._MEIPASS if hasattr(sys, '_MEIPASS') else os.path.join(os.path.dirname(__file__), '..')
        if self.config.update_beta:
            embedded_root_path = os.path.join(base_dir, 'atl', 'root-beta.json') if hasattr(sys, '_MEIPASS') else os.path.join(base_dir, 'root-beta.json')
            if not os.path.exists(embedded_root_path):
                embedded_root_path = os.path.join(base_dir, 'atl', 'root.json') if hasattr(sys, '_MEIPASS') else os.path.join(base_dir, 'root.json')
        else:
            embedded_root_path = os.path.join(base_dir, 'atl', 'root.json') if hasattr(sys, '_MEIPASS') else os.path.join(base_dir, 'root.json')

        results.append(f"Eingebettete root.json: {embedded_root_path}")
        results.append(f"Vorhanden: {'Ja' if os.path.exists(embedded_root_path) else 'NEIN'}")

        # 4. Tufup Client Test
        try:
            channel_subdir = 'update-beta' if self.config.update_beta else 'update'
            update_dir = os.path.join(get_data_dir(), channel_subdir)
            metadata_dir = os.path.join(update_dir, 'metadata')
            target_dir = os.path.join(update_dir, 'targets')
            os.makedirs(metadata_dir, exist_ok=True)
            os.makedirs(target_dir, exist_ok=True)

            local_root_path = os.path.join(metadata_dir, 'root.json')
            if os.path.exists(embedded_root_path):
                shutil.copy2(embedded_root_path, local_root_path)
            
            results.append(f"Lokale root.json: {local_root_path}")
            results.append(f"Vorhanden: {'Ja' if os.path.exists(local_root_path) else 'NEIN'}")

            install_dir = pathlib.Path(os.path.dirname(sys.executable)) if hasattr(sys, 'frozen') else pathlib.Path.cwd()
            
            # Schreibrechte prüfen
            is_writable = os.access(install_dir, os.W_OK)
            if is_writable:
                try:
                    test_file = os.path.join(install_dir, '.tufup_test')
                    with open(test_file, 'w') as f:
                        f.write('test')
                    os.remove(test_file)
                except:
                    is_writable = False
            
            results.append(f"Installationsverzeichnis: {install_dir}")
            results.append(f"Schreibrechte vorhanden: {'Ja' if is_writable else 'NEIN (Admin-Rechte erforderlich)'}")

            def do_check(clear_cache=False):
                if clear_cache:
                    results.append("Bereinige Metadaten-Cache wegen Fehler...")
                    self._clear_metadata_cache(metadata_dir)
                    if os.path.exists(embedded_root_path):
                        shutil.copy2(embedded_root_path, local_root_path)

                client = Client(
                    app_name=__app__,
                    app_install_dir=install_dir,
                    current_version=__version__,
                    metadata_dir=pathlib.Path(metadata_dir),
                    metadata_base_url=metadata_url,
                    target_dir=pathlib.Path(target_dir),
                    target_base_url=targets_url
                )
                return client, client.check_for_updates()

            try:
                client, new_update = do_check()
            except Exception as te:
                # Prüfe auf TUF-Spezifische Fehler für Retry
                t_err_str = str(te)
                tuf_error = any(x in t_err_str for x in ["BadVersionNumberError", "UnsignedMetadataError", "RepositoryError", "ExpiredMetadataError"])
                if tuf_error or (BadVersionNumberError and isinstance(te, BadVersionNumberError)):
                    results.append(f"Erster Versuch fehlgeschlagen ({type(te).__name__}), versuche Cache-Reset...")
                    client, new_update = do_check(clear_cache=True)
                else:
                    raise te

            results.append(f"Update verfügbar: {'Ja' if new_update else 'Nein'}")
            if new_update:
                results.append(f"Neue Version: {new_update.version}")
            
            # Anzeige der letzten verfügbaren Versionen aus den Metadaten
            try:
                all_archives = [
                    tm for tm in client.trusted_target_metas 
                    if tm.is_archive and tm.id == __app__
                ]
                all_archives.sort(key=lambda x: x.version, reverse=True)
                top_versions = [str(tm.version) for tm in all_archives[:5]]
                if top_versions:
                    results.append(f"Verfügbare Versionen am Server (die 5 Letzten): {', '.join(top_versions)}")
            except Exception as ex:
                log.warning(f"Fehler beim Abrufen der Versionsliste: {ex}")
        except Exception as e:
            results.append(f"Client-Fehler: {e}")
            import traceback
            results.append(traceback.format_exc())

        # Ergebnis anzeigen
        dlg = UpdateDebugDialog(self, results, changelog_data)
        dlg.ShowModal()
        dlg.Destroy()

    def on_toggle_pane(self, event):
        if event.GetEventType() == aui.wxEVT_AUI_PANE_CLOSED:
            pane: aui.AuiPaneInfo = event.GetPane()
            self.gui_menubar.Check(pane.window.GetId(), pane.IsShown())
        else:
            status = event.IsChecked()
            widget = self.FindWindowById(event.GetId())
            self.aui_mgr.ShowPane(widget, status)
            self.aui_mgr.Update()

    def on_update_check(self, _):
        wx.CallAfter(self.check_for_update, True)

    def on_reset_config(self, _):
        choices = [
            ('all',     'Alle Einstellungen'),
            ('general', 'Allgemein'),
            ('serial',  'Schnittstelle'),
            ('device',  'Geräte-Einstellungen (Ereignisliste, Wartungstabelle)'),
            ('ntfy',    'ntfy'),
        ]

        dlg = wx.Dialog(self, title='Einstellungen zurücksetzen', style=wx.DEFAULT_DIALOG_STYLE)
        szr = wx.BoxSizer(wx.VERTICAL)
        szr.Add(wx.StaticText(dlg, label='Welche Einstellungen sollen zurückgesetzt werden?'),
                0, wx.ALL, 12)
        checkboxes = []
        for key, label in choices:
            cb = wx.CheckBox(dlg, label=label, name=key)
            szr.Add(cb, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
            checkboxes.append((key, cb))

        btn_szr = wx.StdDialogButtonSizer()
        btn_ok = wx.Button(dlg, wx.ID_OK, label='Zurücksetzen')
        btn_cancel = wx.Button(dlg, wx.ID_CANCEL, label='Abbrechen')
        btn_szr.AddButton(btn_ok)
        btn_szr.AddButton(btn_cancel)
        btn_szr.Realize()
        szr.Add(btn_szr, 0, wx.ALIGN_RIGHT | wx.ALL, 8)
        dlg.SetSizerAndFit(szr)

        # "Alle" wählen schaltet die anderen aus und umgekehrt
        all_cb = checkboxes[0][1]
        other_cbs = [cb for _, cb in checkboxes[1:]]

        def on_all(evt):
            if all_cb.IsChecked():
                for cb in other_cbs:
                    cb.SetValue(False)
                    cb.Enable(False)
            else:
                for cb in other_cbs:
                    cb.Enable(True)
            evt.Skip()

        def on_other(evt):
            if any(cb.IsChecked() for cb in other_cbs):
                all_cb.SetValue(False)
                all_cb.Enable(True)
            evt.Skip()

        all_cb.Bind(wx.EVT_CHECKBOX, on_all)
        for cb in other_cbs:
            cb.Bind(wx.EVT_CHECKBOX, on_other)

        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return

        selected = [key for key, cb in checkboxes if cb.IsChecked()]
        dlg.Destroy()

        if not selected:
            return

        # Schlüssel-Gruppen
        _GENERAL_KEYS = {
            'autoscroll', 'debug', 'verbose', 'create_pdf', 'last_device',
            'last_servicefile', 'last_path', 'version', 'update_check',
            'update_interval', 'update_beta', 'update_url_beta', 'last_update_check',
            'ignored_versions', 'update_url', 'pdf_author',
            'pdf_title', 'pdf_subject', 'pdf_keywords', 'pdf_creator',
            'pdf_event_colors',
            'pdf_font_header', 'pdf_font_size_header',
            'pdf_font_bold_header', 'pdf_font_italic_header',
            'pdf_font_table_header', 'pdf_font_size_table_header',
            'pdf_font_bold_table_header', 'pdf_font_italic_table_header',
            'pdf_font_table_body', 'pdf_font_size_table_body',
            'pdf_font_bold_table_body', 'pdf_font_italic_table_body',
            'pdf_dlg_geom_hidden', 'pdf_dlg_geom_visible', 'pdf_preview_zoom',
            'user_filter_active', 'user_filter_inactive',
            'pdf_columns_hidden', 'dialog_show_again',
        }
        _SERIAL_KEYS = {'serialcfg'}
        _DEVICE_KEYS = {'device_cfg', 'event_filter', 'service_filter'}
        _NTFY_KEYS = {
            'ntfy_enabled', 'ntfy_server', 'ntfy_topic', 'ntfy_priority',
            'ntfy_token', 'ntfy_username', 'ntfy_password', 'ntfy_filter',
        }

        if 'all' in selected:
            confirm = wx.MessageDialog(
                self,
                'Alle Einstellungen werden zurückgesetzt und das Programm neu gestartet.\n\nFortfahren?',
                'Einstellungen zurücksetzen',
                wx.YES_NO | wx.ICON_WARNING
            )
            if confirm.ShowModal() != wx.ID_YES:
                confirm.Destroy()
                return
            confirm.Destroy()
            config_file = self.config.config_file_path
            atexit.register(lambda: pathlib.Path(config_file).unlink(missing_ok=True))
            import subprocess
            subprocess.Popen([sys.executable] + sys.argv + ['--new-instance'])
            self.on_close(wx.CommandEvent())
            return

        # Nur ausgewählte Schlüssel zurücksetzen
        keys_to_reset = set()
        if 'general' in selected:
            keys_to_reset |= _GENERAL_KEYS
        if 'serial' in selected:
            keys_to_reset |= _SERIAL_KEYS
        if 'device' in selected:
            keys_to_reset |= _DEVICE_KEYS
        if 'ntfy' in selected:
            keys_to_reset |= _NTFY_KEYS

        # Klassenwerte (Defaults) wiederherstellen
        class_defaults = dict(Config.__dict__)
        from collections import defaultdict as _dd
        for key in keys_to_reset:
            if key in class_defaults:
                val = class_defaults[key]
                # defaultdict-Felder neu instanziieren
                if isinstance(val, _dd):
                    from ..config import _DEFAULTDICT_FACTORIES
                    factory = _DEFAULTDICT_FACTORIES.get(key, lambda: None)
                    setattr(self.config, key, _dd(factory))
                elif isinstance(val, list):
                    setattr(self.config, key, list(val))
                elif isinstance(val, dict):
                    setattr(self.config, key, dict(val))
                else:
                    setattr(self.config, key, val)

        self.config.save()
        info_dlg = wx.Dialog(self, title='Einstellungen zurückgesetzt', style=wx.DEFAULT_DIALOG_STYLE)
        info_szr = wx.BoxSizer(wx.VERTICAL)
        info_szr.Add(
            wx.StaticText(
                info_dlg,
                label='Die gewählten Einstellungen wurden zurückgesetzt.\n\n'
                      'Einige Änderungen werden erst nach einem Neustart wirksam.'
            ),
            0, wx.ALL, 12
        )
        btn_szr = wx.StdDialogButtonSizer()
        btn_restart = wx.Button(info_dlg, wx.ID_ANY, label='Jetzt neustarten')
        btn_ok = wx.Button(info_dlg, wx.ID_OK, label='OK')
        btn_szr.Add(btn_restart, 0, wx.RIGHT, 8)
        btn_szr.Add(btn_ok, 0)
        btn_szr.Realize()
        info_szr.Add(btn_szr, 0, wx.ALIGN_RIGHT | wx.ALL, 8)
        info_dlg.SetSizerAndFit(info_szr)

        do_restart = [False]
        btn_restart.Bind(wx.EVT_BUTTON, lambda e: (do_restart.__setitem__(0, True), info_dlg.EndModal(wx.ID_OK)))

        info_dlg.ShowModal()
        info_dlg.Destroy()

        if do_restart[0]:
            import subprocess
            subprocess.Popen([sys.executable] + sys.argv + ['--new-instance'])
            self.on_close(wx.CommandEvent())

    def on_reset_layout(self, _):
        dlg = wx.MessageDialog(
            self,
            'Das Fenster-Layout wird zurückgesetzt und das Programm neu gestartet.\n\nFortfahren?',
            'Fenster-Layout zurücksetzen',
            wx.YES_NO | wx.ICON_QUESTION
        )
        if dlg.ShowModal() != wx.ID_YES:
            dlg.Destroy()
            return
        dlg.Destroy()
        persistence_file = os.path.join(get_data_dir(), "persistence_data4")
        atexit.register(lambda: pathlib.Path(persistence_file).unlink(missing_ok=True))
        import subprocess
        subprocess.Popen([sys.executable] + sys.argv + ['--new-instance'])
        self.on_close(wx.CommandEvent())

    # </editor-fold>
    # ---------------------------------------------------------------------------------------------------------------

    # ---------------------------------------------------------------------------------------------------------------
    # <editor-fold desc="UI related methods" >

    def update_view_menu(self):
        tb_ids = [
            (ids.ID_TB_EDITXL_ALIGN, self.gui_tb_editxl_align),
            (ids.ID_TB_DEVICE, self.gui_tb_device),
            (ids.ID_TB_COMPORT, self.gui_tb_comport),
            (ids.ID_TB_NTFY, self.gui_tb_ntfy),
            (ids.ID_TB_EDITXL_FONT, self.gui_tb_editxl_font),
            (ids.ID_TB_LOGBOOK, self.gui_tb_logbook),
            (ids.ID_TB_SEARCH, self.gui_tb_search),
            (ids.ID_TB_SERVICE, self.gui_tb_service),
            (ids.ID_TB_TOOLS, self.gui_tb_tools),
            (ids.ID_TB_DEBUG, self.gui_tb_debug),
        ]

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

    def update_comport_choice_ctrl(self):
        # Items (COM-Ports + gespeicherte URLs) aktualisieren und Layout anpassen
        try:
            tb = self.FindWindowByName('Toolbar_Comport')
            tb_item = tb.FindToolByIndex(0)
            choice: wx.Choice = tb_item.window
            # Ports & URLs sammeln
            ports = [p.device for p in list_ports()]
            urls = list(dict.fromkeys(getattr(self.config, 'serial_urls', []) or []))
            items = list(dict.fromkeys([*sorted(ports), *urls]))
            # aktuelle Auswahl merken
            current = self.config.serialcfg.get('path') or self.config.serialcfg.get('port') or ''
            # neu setzen
            choice.Clear()
            if items:
                choice.AppendItems([str(i) for i in items])
            if current:
                if current not in items:
                    choice.Append(current)
                choice.SetStringSelection(current)
            # Größe/Layouts
            w, h = choice.GetBestSize()
            tb_item.SetMinSize((w+10, h))
            tb.Realize()
            self.aui_mgr.DoFrameLayout()
            self.aui_mgr.Update()
        except Exception:
            # Fallback: Nur Layout aktualisieren
            try:
                tb = self.FindWindowByName('Toolbar_Comport')
                tb.Realize()
                self.aui_mgr.Update()
            except Exception:
                pass

    def update_serial_port(self):
        self.config.serialcfg['port'] = self.gui_comport_choice_ctrl.GetStringSelection()
        self.serial_proc_cmd.send(('set_config', self.config.serialcfg))

    def register_and_restore(self):
        self.persist_mgr.RegisterAndRestore(self)
        self.persist_mgr.RegisterAndRestore(self.gui_mainbook)
        # Nach Restore sicherstellen, dass alle Seiten sichtbar sind. Eine
        # gespeicherte Perspective enthält neu hinzugefügte Seiten (z.B.
        # "Komponenten") nicht und blendet sie damit unbeabsichtigt aus.
        try:
            self.gui_mainbook.ensure_all_pages_visible()
        except Exception:
            pass
        self.persist_mgr.Register(self.gui_loglist, LoglistDVHandler)
        # Wichtiger Schritt: Spaltenlayout der Logliste direkt wiederherstellen
        # (Reihenfolge, Sichtbarkeit, Breiten, Titel, ...)
        try:
            self.persist_mgr.Restore(self.gui_loglist)
        except Exception:
            pass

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

        # Regex für Ganzes-Wort-/MatchCase-Option aufbauen
        import re
        if flags & wx.FR_WHOLEWORD:
            pattern = r"\b%s\b" % re.escape(searchfor)
        else:
            pattern = re.escape(searchfor)
        re_flags = 0 if (flags & wx.FR_MATCHCASE) else re.IGNORECASE
        regex = re.compile(pattern, re_flags)

        row = col = pos = -1
        found = False
        for row in range(rowstart, rowend, step):
            for col in range(colstart, colend, step):
                searchtxt = source.GetCellValueAsString(row, col)
                if not searchtxt:
                    continue
                m = regex.search(searchtxt)
                if m is not None:
                    pos = m.start()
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
        # Regex für Ganzes-Wort-/MatchCase-Option aufbauen
        import re
        if flags & wx.FR_WHOLEWORD:
            pattern = r"\b%s\b" % re.escape(searchfor)
        else:
            pattern = re.escape(searchfor)
        re_flags = 0 if (flags & wx.FR_MATCHCASE) else re.IGNORECASE
        regex = re.compile(pattern, re_flags)

        found = False
        row = col = -1
        for row in range(rowstart, rowend, step):
            for col in range(colstart, colend, step):
                if not loglist.IsColumnShown(col):
                    # TODO: optional mit versteckten suchen (eigener SearchDialog?)
                    continue
                try:
                    searchtxt = loglist.GetTextValue(row, col)
                except Exception:
                    searchtxt = ''
                if not searchtxt:
                    continue
                if not isinstance(searchtxt, str):
                    searchtxt = str(searchtxt)
                if regex.search(searchtxt) is not None:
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
            try:
                loglist.UnselectAll()
            except Exception:
                pass
            try:
                loglist.EnsureVisible(loglist.RowToItem(row))
            except Exception:
                pass

            def select(loglist_ctrl, select_row):
                try:
                    loglist_ctrl.SelectRow(select_row)
                except Exception:
                    pass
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
        import re
        flags = self.search_data.GetFlags()
        find_str = self.search_data.GetFindString()
        text = source.GetValue()

        # Regex für Ganzes-Wort-/MatchCase-Option aufbauen
        if flags & wx.FR_WHOLEWORD:
            pattern = r"\b%s\b" % re.escape(find_str)
        else:
            pattern = re.escape(find_str)
        re_flags = 0 if (flags & wx.FR_MATCHCASE) else re.IGNORECASE
        regex = re.compile(pattern, re_flags)

        # Startposition bestimmen
        if self.search_data.last_searched_for == find_str:
            if flags & wx.FR_DOWN:  # vorwärts suchen
                start = self.search_data.last_searched_from[3] + max(1, len(find_str))
            else:  # rückwärts suchen
                start = self.search_data.last_searched_from[3] - 1
        else:
            start = 0 if (flags & wx.FR_DOWN) else len(text) - 1

        def _find_forward(t: str, s: int) -> int:
            m = regex.search(t, max(0, s))
            return -1 if m is None else m.start()

        def _find_backward(t: str, s: int) -> int:
            # Suche alle Treffer bis s und nimm den letzten
            end = max(0, s)
            last = -1
            for m in regex.finditer(t[:end]):
                last = m.start()
            return last

        if flags & wx.FR_DOWN:
            pos = _find_forward(text, start)
            # Wrap-Around
            if pos == -1 and not self.search_data.searched_whole_ctrl:
                self.search_data.searched_whole_ctrl = True
                pos = _find_forward(text, 0)
                self.search_data.searched_whole_ctrl = False
        else:
            pos = _find_backward(text, start)
            if pos == -1 and not self.search_data.searched_whole_ctrl:
                self.search_data.searched_whole_ctrl = True
                pos = _find_backward(text, len(text))
                self.search_data.searched_whole_ctrl = False

        if pos == -1:
            # nicht gefunden
            if flags & wx.FR_DOWN:
                self.search_data.last_searched_from = (0, 0, 0)
            else:
                self.search_data.last_searched_from = (0, 0, len(text) - 1)
            source.SetSelection(source.InsertionPoint, source.InsertionPoint)
            self.gui_statusbar.set_timed_status_text("Der Suchtext wurde nicht gefunden.")
            wx.Bell()
            return False
        else:
            self.search_data.last_searched_from = (0, 0, pos)
            self.search_data.last_searched_for = find_str
            end_pos = pos + (len(find_str) if find_str else 1)
            source.SetSelection(pos, end_pos)
            source.ShowPosition(pos)
            return True

    # </editor-fold>
    # ---------------------------------------------------------------------------------------------------------------

    # ---------------------------------------------------------------------------------------------------------------
    # <editor-fold desc="device and parsing related methods" >

    def _check_crash_recovery(self):
        """Prüft beim Start, ob seit dem letzten Lauf neue Crash-Dumps entstanden sind."""
        try:
            from atl.crash_handler import get_new_crash_groups, record_startup, get_crash_dir

            groups = get_new_crash_groups()

            if not groups:
                return

            n = len(groups)
            latest = groups[0]

            ts_raw = latest.get('timestamp', '')
            try:
                ts_dt = datetime.datetime.strptime(ts_raw, '%Y%m%d_%H%M%S')
                ts_display = ts_dt.strftime('%d.%m.%Y %H:%M:%S')
            except Exception:
                ts_display = ts_raw

            # Prüfen ob überhaupt etwas wiederherstellbar ist
            any_recoverable = False
            for g in groups:
                di = g.get('device_info') or {}
                if di.get('device') and di['device'] != '(unbekannt)':
                    any_recoverable = True
                    break
                lf = di.get('logfile')
                if lf and os.path.isfile(lf):
                    any_recoverable = True
                    break
                lf_dump = g.get('ereignisspeicher')
                if lf_dump and os.path.isfile(lf_dump):
                    any_recoverable = True
                    break
                sf = g.get('service') or di.get('servicefile')
                if sf and os.path.isfile(sf):
                    any_recoverable = True
                    break

            msg_header = (
                f'Seit dem letzten Start {"wurde" if n == 1 else "wurden"} '
                f'{n} Crash-Dump{"" if n == 1 else "s"} gespeichert.\n'
                f'\nLetzter Crash: {ts_display}'
                f'\nCrash-Dump-Ordner: {get_crash_dir()}'
            )

            if not any_recoverable:
                record_startup()
                wx.MessageBox(
                    msg_header,
                    'Crash-Dump gefunden',
                    wx.OK | wx.ICON_WARNING,
                    parent=self,
                )
                return

            # Pro Gruppe Aktionen und Checkboxen aufbauen
            # group_entries: Liste von (group_idx, action, value, checkbox_label)
            # group_checkboxes: Liste von wx.CheckBox (parallel zu group_entries)
            group_entries = []   # (g_idx, action, value, label)
            for g_idx, g in enumerate(groups):
                di = g.get('device_info') or {}
                ts_g = g.get('timestamp', '')
                try:
                    ts_g_dt = datetime.datetime.strptime(ts_g, '%Y%m%d_%H%M%S')
                    ts_g_str = ts_g_dt.strftime('%d.%m.%Y %H:%M:%S')
                except Exception:
                    ts_g_str = ts_g
                device_name = di.get('device', '(unbekannt)')
                logfile = di.get('logfile')
                # Originale Service-Datei (.xlsx) aus device_info für die Wiederherstellung
                servicefile_orig = di.get('servicefile')
                # CSV-Dump für die Vorschau
                servicefile_csv = g.get('service')
                # Logfile aus Gruppe selbst prüfen (originale Logdatei)
                lf_from_group = (g.get('device_info') or {}).get('logfile')
                if lf_from_group and os.path.isfile(lf_from_group):
                    logfile = lf_from_group
                # Fallback: gespeicherter Ereignisspeicher-Dump (z.B. bei Subprocess-Crash)
                if not (logfile and os.path.isfile(logfile)):
                    lf_dump = g.get('ereignisspeicher')
                    if lf_dump and os.path.isfile(lf_dump):
                        logfile = lf_dump
                if device_name and device_name != '(unbekannt)':
                    group_entries.append((g_idx, 'device', device_name,
                                          f'[{ts_g_str}] Device wiederherstellen: {device_name}'))
                # Service-Wiederherstellung: CSV-Dump verwenden (kein Dateiname, kein Überschreiben)
                if servicefile_csv and os.path.isfile(servicefile_csv):
                    group_entries.append((g_idx, 'service', servicefile_csv,
                                          f'[{ts_g_str}] Wartungstabelle wiederherstellen (aus Dump)'))
                if logfile and os.path.isfile(logfile):
                    group_entries.append((g_idx, 'logfile', logfile,
                                          f'[{ts_g_str}] Ereignisspeicher wiederherstellen (aus Dump)'))

            if not group_entries:
                record_startup()
                wx.MessageBox(
                    msg_header,
                    'Crash-Dump gefunden',
                    wx.OK | wx.ICON_WARNING,
                    parent=self,
                )
                return

            # Dialog aufbauen
            dlg = wx.Dialog(
                self,
                title='Crash-Recovery',
                style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
            )
            dlg_szr = wx.BoxSizer(wx.VERTICAL)
            dlg_szr.Add(
                wx.StaticText(dlg, label=msg_header + '\n\nWelche Daten sollen wiederhergestellt werden?'),
                0, wx.ALL, 12,
            )

            # CheckListBox für die Einträge
            clb_labels = [label for _g_idx, _action, _value, label in group_entries]
            clb = wx.CheckListBox(dlg, choices=clb_labels)
            # Nur die neuesten Daten (erste/neueste Crash-Gruppe) vorauswählen
            newest_g_idx = group_entries[0][0] if group_entries else None
            for i, (g_idx, _action, _value, _label) in enumerate(group_entries):
                clb.Check(i, g_idx == newest_g_idx)
            dlg_szr.Add(clb, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

            btn_szr = wx.BoxSizer(wx.HORIZONTAL)
            btn_preview = wx.Button(dlg, label='Vorschau…')
            btn_preview.Enable(False)  # initial deaktiviert, bis eine Zeile selektiert ist
            btn_ok = wx.Button(dlg, wx.ID_OK, label='Wiederherstellen')
            btn_ok.Enable(any(clb.IsChecked(i) for i in range(clb.GetCount())))
            btn_cancel = wx.Button(dlg, wx.ID_CANCEL, label='Abbrechen')
            btn_szr.Add(btn_preview, 0, wx.RIGHT, 8)
            btn_szr.AddStretchSpacer()
            btn_szr.Add(btn_ok, 0, wx.RIGHT, 4)
            btn_szr.Add(btn_cancel, 0)
            dlg_szr.Add(btn_szr, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 12)
            dlg.SetSizerAndFit(dlg_szr)
            dlg.SetMinSize(wx.Size(520, 320))

            def _update_preview_btn(_evt=None):
                btn_preview.Enable(clb.GetSelection() != wx.NOT_FOUND)
                btn_ok.Enable(any(clb.IsChecked(i) for i in range(clb.GetCount())))

            clb.Bind(wx.EVT_LISTBOX, _update_preview_btn)
            clb.Bind(wx.EVT_CHECKLISTBOX, _update_preview_btn)

            def on_preview(_evt):
                import csv
                import io
                import wx.grid
                sel = clb.GetSelection()
                if sel == wx.NOT_FOUND:
                    return
                _g_idx, action, value, _label = group_entries[sel]
                file_entries = []
                if action == 'logfile':
                    path = value
                    try:
                        with open(path, 'r', encoding='utf-8-sig', errors='replace') as _f:
                            raw = _f.read()
                    except Exception as _e:
                        raw = f'(Datei konnte nicht gelesen werden: {_e})'
                    file_entries.append(('logfile', path, raw))
                elif action == 'service':
                    path = value
                    ext = os.path.splitext(path)[1].lower()
                    if ext in ('.xlsx', '.ods'):
                        # Binärformat – über xlbook einlesen und als Grid anzeigen
                        # sheets_data wird erst beim Dialog-Aufbau befüllt (wx-Parent nötig)
                        file_entries.append(('service_xlbook', path, ext))
                    else:
                        # tsv oder csv
                        delim = '\t' if ext == '.tsv' else ';'
                        try:
                            with open(path, 'r', encoding='utf-8-sig', errors='replace') as _f:
                                raw = _f.read()
                        except Exception as _e:
                            raw = f'(Datei konnte nicht gelesen werden: {_e})'
                        file_entries.append(('service_text', path, raw, delim))
                if not file_entries:
                    wx.MessageBox(
                        'Für die gewählten Optionen gibt es keine Dateivorschau.',
                        'Vorschau',
                        wx.OK | wx.ICON_INFORMATION,
                        parent=dlg,
                    )
                    return
                pdlg = wx.Dialog(
                    dlg,
                    title='Datei-Vorschau',
                    style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
                    size=wx.Size(800, 600),
                )
                pszr = wx.BoxSizer(wx.VERTICAL)
                mono_font = wx.Font(9, wx.FONTFAMILY_TELETYPE, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL)
                _tab_labels = {'logfile': 'Ereignisspeicher', 'service_text': 'Service', 'service_binary': 'Service', 'service_xlbook': 'Service'}
                pnb = wx.Notebook(pdlg)
                for entry in file_entries:
                    entry_type = entry[0]
                    path = entry[1]
                    tab_label = _tab_labels.get(entry_type, entry_type)
                    if entry_type == 'service_xlbook':
                        # Pro Sheet ein eigener Tab im Notebook
                        _xlbook_path = entry[1]
                        _xlbook_ext = entry[2]
                        sheets_data = []
                        _load_err = None
                        try:
                            # xlsx und ods über xlbook laden; temporärer unsichtbarer
                            # Frame als Parent, damit kein Widget im Dialog erscheint
                            import xlbook as _xlbook_mod
                            _tmp_frame = wx.Frame(None)
                            try:
                                _wb = _xlbook_mod.Book(_tmp_frame)
                                _wb.load(_xlbook_path)
                                for _si in range(_wb.GetPageCount()):
                                    _sh = _wb.GetPage(_si)
                                    _tab = _wb.GetPageText(_si)
                                    _nrows = _sh.GetNumberRows() if hasattr(_sh, 'GetNumberRows') else 0
                                    _ncols = _sh.GetNumberCols() if hasattr(_sh, 'GetNumberCols') else 0
                                    _rows = [
                                        [_sh.GetCellValue(_r, _c) for _c in range(_ncols)]
                                        for _r in range(_nrows)
                                    ]
                                    # Trailing-Leerzeilen entfernen
                                    while _rows and all(c == '' for c in _rows[-1]):
                                        _rows.pop()
                                    sheets_data.append((_tab, _rows))
                            finally:
                                _tmp_frame.Destroy()
                        except Exception as _e:
                            _load_err = str(_e)
                        if _load_err or not sheets_data:
                            # Fallback: Fehlermeldung als einzelner Tab
                            page = wx.Panel(pnb)
                            page_szr = wx.BoxSizer(wx.VERTICAL)
                            page_szr.Add(wx.StaticText(page, label=_xlbook_path), 0, wx.ALL, 8)
                            _msg = _load_err or '(keine Daten)'
                            tc = wx.TextCtrl(
                                page,
                                value=f'Vorschau konnte nicht geladen werden:\n{_msg}',
                                style=wx.TE_MULTILINE | wx.TE_READONLY,
                            )
                            page_szr.Add(tc, 1, wx.EXPAND | wx.ALL, 8)
                            page.SetSizer(page_szr)
                            pnb.AddPage(page, 'Service')
                            continue
                        for sheet_tab, sheet_rows in sheets_data:
                            page = wx.Panel(pnb)
                            page_szr = wx.BoxSizer(wx.VERTICAL)
                            page_szr.Add(
                                wx.StaticText(page, label=path),
                                0, wx.LEFT | wx.RIGHT | wx.TOP, 8,
                            )
                            if sheet_rows:
                                n_cols = max((len(r) for r in sheet_rows), default=1)
                                n_rows = len(sheet_rows)
                                grid = wx.grid.Grid(page)
                                grid.CreateGrid(n_rows, n_cols)
                                grid.SetColLabelSize(0)
                                for r, row in enumerate(sheet_rows):
                                    for c, val in enumerate(row):
                                        grid.SetCellValue(r, c, str(val) if val is not None else '')
                                        grid.SetReadOnly(r, c, True)
                                grid.SetDefaultCellFont(mono_font)
                                grid.AutoSizeColumns()
                                grid.EnableEditing(False)
                                page_szr.Add(grid, 1, wx.EXPAND | wx.ALL, 8)
                            else:
                                page_szr.Add(wx.StaticText(page, label='(leer)'), 0, wx.ALL, 8)
                            page.SetSizer(page_szr)
                            pnb.AddPage(page, sheet_tab)
                        continue
                    page = wx.Panel(pnb)
                    page_szr = wx.BoxSizer(wx.VERTICAL)
                    page_szr.Add(
                        wx.StaticText(page, label=path),
                        0, wx.LEFT | wx.RIGHT | wx.TOP, 8,
                    )
                    if entry_type == 'service_binary':
                        ext = entry[2]
                        err = entry[3] if len(entry) > 3 else ''
                        msg = f'Vorschau für {ext.upper()}-Dateien nicht verfügbar.'
                        if err:
                            msg += f'\n\nFehler: {err}'
                        tc = wx.TextCtrl(
                            page,
                            value=msg,
                            style=wx.TE_MULTILINE | wx.TE_READONLY,
                        )
                        page_szr.Add(tc, 1, wx.EXPAND | wx.ALL, 8)
                    elif entry_type == 'service_text':
                        raw = entry[2]
                        delim = entry[3]
                        try:
                            reader = csv.reader(io.StringIO(raw), delimiter=delim)
                            rows = list(reader)
                        except Exception:
                            rows = []
                        if rows:
                            n_cols = max(len(r) for r in rows)
                            n_rows = len(rows)
                            grid = wx.grid.Grid(page)
                            grid.CreateGrid(n_rows, n_cols)
                            grid.SetColLabelSize(0)
                            for r, row in enumerate(rows):
                                for c, val in enumerate(row):
                                    grid.SetCellValue(r, c, val)
                                    grid.SetReadOnly(r, c, True)
                            grid.SetDefaultCellFont(mono_font)
                            grid.AutoSizeColumns()
                            grid.EnableEditing(False)
                            page_szr.Add(grid, 1, wx.EXPAND | wx.ALL, 8)
                        else:
                            tc = wx.TextCtrl(
                                page, value=raw,
                                style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_DONTWRAP | wx.HSCROLL,
                            )
                            tc.SetFont(mono_font)
                            page_szr.Add(tc, 1, wx.EXPAND | wx.ALL, 8)
                    else:
                        raw = entry[2]
                        tc = wx.TextCtrl(
                            page,
                            value=raw,
                            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_DONTWRAP | wx.HSCROLL,
                        )
                        tc.SetFont(mono_font)
                        page_szr.Add(tc, 1, wx.EXPAND | wx.ALL, 8)
                    page.SetSizer(page_szr)
                    pnb.AddPage(page, tab_label)
                pszr.Add(pnb, 1, wx.EXPAND | wx.ALL, 8)
                pbtn = wx.Button(pdlg, wx.ID_CLOSE, label='Schließen')
                pbtn.Bind(wx.EVT_BUTTON, lambda e: pdlg.EndModal(wx.ID_CLOSE))
                pszr.Add(pbtn, 0, wx.ALIGN_RIGHT | wx.ALL, 8)
                pdlg.SetSizer(pszr)
                pdlg.ShowModal()
                pdlg.Destroy()

            btn_preview.Bind(wx.EVT_BUTTON, on_preview)

            # Zeitstempel jetzt schreiben, damit die Dumps beim nächsten Start
            # nicht erneut angeboten werden
            record_startup()

            if dlg.ShowModal() != wx.ID_OK:
                dlg.Destroy()
                return

            selected_actions = [
                (action, value)
                for i, (_g_idx, action, value, _label) in enumerate(group_entries)
                if clb.IsChecked(i)
            ]
            dlg.Destroy()

            if not selected_actions:
                return

            # Aktionen in der richtigen Reihenfolge ausführen:
            # 1. Device setzen, 2. Service laden, 3. Logfile laden
            for action, value in selected_actions:
                if action == 'device':
                    try:
                        self.set_device(value)
                        self.gui_device_choice_ctrl.SetStringSelection(value)
                    except Exception:
                        log.exception('Crash-Recovery: Device konnte nicht gesetzt werden: %s', value)

            for action, value in selected_actions:
                if action == 'service':
                    try:
                        ext = os.path.splitext(value)[1].lower()
                        if ext in ('.xlsx', '.ods'):
                            # Originaldatei direkt laden
                            wx.CallAfter(self.gui_xlbook.load_servicefile, value)
                        else:
                            # tsv/csv: über restore_from_csv_dump
                            delim = '\t' if ext == '.tsv' else ';'
                            with open(value, 'r', encoding='utf-8-sig', errors='replace') as _f:
                                dump_text = _f.read()
                            if delim == '\t':
                                # tsv in csv (;) umwandeln für restore_from_csv_dump
                                import csv as _csv_mod
                                import io as _io_mod
                                lines_out = []
                                reader = _csv_mod.reader(_io_mod.StringIO(dump_text), delimiter='\t')
                                buf = _io_mod.StringIO()
                                writer = _csv_mod.writer(buf, delimiter=';')
                                for row in reader:
                                    writer.writerow(row)
                                dump_text = buf.getvalue()
                            wx.CallAfter(self.gui_xlbook.restore_from_csv_dump, dump_text)
                    except Exception:
                        log.exception('Crash-Recovery: Wartungstabelle konnte nicht wiederhergestellt werden: %s', value)

            for action, value in selected_actions:
                if action == 'logfile':
                    try:
                        # Dump-Datei laden ohne _current_logfile zu setzen,
                        # um ein unbeabsichtigtes Überschreiben zu vermeiden
                        wx.CallAfter(self.devices.open_logfile, value)
                    except Exception:
                        log.exception('Crash-Recovery: Ereignisspeicher konnte nicht wiederhergestellt werden: %s', value)

            # Anbieten, den Crash-Dump-Ordner zu leeren
            try:
                from atl.crash_handler import get_crash_dir
                crash_dir = get_crash_dir()
                files = [f for f in os.listdir(crash_dir) if os.path.isfile(os.path.join(crash_dir, f))]
                if files:
                    dlg_clear = wx.MessageDialog(
                        self,
                        f'Der Crash-Dump-Ordner enthält {len(files)} Datei(en).\n'
                        f'Ordner: {crash_dir}\n\n'
                        'Sollen die Crash-Dumps jetzt gelöscht werden?',
                        'Crash-Dumps bereinigen',
                        wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION,
                    )
                    if dlg_clear.ShowModal() == wx.ID_YES:
                        self._clear_crash_dumps()
                    dlg_clear.Destroy()
            except Exception:
                log.exception('Crash-Recovery: Fehler beim Anbieten der Dump-Bereinigung')

        except Exception:
            log.exception('Crash-Recovery-Prüfung fehlgeschlagen')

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
            try:
                cmd = cmd_pipe.recv()
            except EOFError:
                return
            if isinstance(cmd, (list, tuple)):
                cmd, args = cmd[0], cmd[1:]
            if callable(cmd):
                if not isinstance(cmd, type):
                    # cmd is a function/callable instance
                    func = cmd
            else:
                try:
                    func = getattr(self, cmd)
                except AttributeError:
                    log.warning(f"MainFrame has no method '{cmd}'")
            if func:
                func(*args)

    def set_gauge_range(self, range_val):
        pass

    def set_gauge_value(self, value):
        pass

    def set_status_text(self, text, i=0):
        self.gui_statusbar.SetStatusText(text, i)

    def set_timed_status_text(self, text, timeout=5000):
        self.gui_statusbar.set_timed_status_text(text, timeout)

    def start_gauge(self):
        pass

    def stop_gauge(self):
        # Zeige temporär "Fertig." an; der vorherige Statustext wird nach
        # Ablauf des Timers automatisch von der Statusbar wiederhergestellt.
        self.gui_statusbar.set_timed_status_text("Fertig.", 3000)

    def check_event_queue(self):
        # Queue kann während des Shutdowns bereits geschlossen sein
        if not getattr(self, 'event_queue', None):
            return
        try:
            obj = self.event_queue.get_nowait()
        except queue.Empty:
            return
        except (ValueError, OSError, EOFError) as e:
            # In Python 3.14 wirft multiprocessing.Queue ValueError("Queue ... is closed")
            # wenn sie bereits geschlossen wurde. Danach nicht weiter pollen.
            log.debug(f"event_queue not available (closed/broken): {e}; disabling further polling")
            self.event_queue = None
            return
        if not obj:
            return
        if isinstance(obj, SubprocessCrashEvent):
            self._on_subprocess_crash(obj)
            return
        if isinstance(obj, list):
            self.process_new_items(obj)
        else:
            self.process_single_new_item(obj)

    def _on_subprocess_crash(self, event: SubprocessCrashEvent) -> None:
        """Zeigt einen Subprocess-Crash in Programm-Meldungen an und schreibt einen Crash-Dump."""
        try:
            from atl.crash_handler import (
                _write_crash_file, _timestamp_str, get_crash_dir,
                _dump_logctrl, _dump_service, _dump_device_info,
            )
            ts = _timestamp_str()
            crash_dir = get_crash_dir()
            tb_file = _write_crash_file(crash_dir, ts, event.traceback_text)
            dump_files = [tb_file]
            p = _dump_device_info(crash_dir, ts)
            if p:
                dump_files.append(p)
            p = _dump_logctrl(crash_dir, ts)
            if p:
                dump_files.append(p)
            p = _dump_service(crash_dir, ts)
            if p:
                dump_files.append(p)

            msg_lines = [
                '=' * 72,
                f'UNBEHANDELTE AUSNAHME IN SUBPROZESS ({event.process_name}):',
                event.traceback_text.rstrip(),
                f'Zeitstempel: {event.timestamp}',
            ]
            msg_lines.append('Gespeicherte Dateien:')
            for p in dump_files:
                msg_lines.append(f'  {p}')
            msg_lines.append(f'Speicherort: {crash_dir}')
            msg_lines.append('=' * 72)
            full_msg = '\n'.join(msg_lines)
            from atl import logger as atl_logger
            atl_logger.log.critical(full_msg)

            def _post_link():
                try:
                    applog = self.FindWindowByName('AppLog')
                    if applog is not None:
                        applog.show_crash_dir_link(crash_dir)
                except Exception:
                    pass

            wx.CallAfter(_post_link)
        except Exception:
            pass

    def check_raw_queue(self):
        # Alle aktuell verfügbaren Elemente bis zur Erschöpfung ziehen
        out_chunks = []
        if not getattr(self, 'raw_queue', None):
            return
        while True:
            try:
                rcv = self.raw_queue.get_nowait()
            except queue.Empty:
                break
            except (ValueError, OSError, EOFError) as e:
                log.debug(f"raw_queue not available (closed/broken): {e}; disabling further polling")
                self.raw_queue = None
                break
            if not rcv:
                continue
            if type(rcv) is not list:
                rcv = [rcv]
            for item in rcv:
                try:
                    decoded = self.devices.decode_text(item)
                except UnicodeEncodeError:
                    decoded = item
                out_chunks.append(decoded)

        if out_chunks:
            # In einem Rutsch einfügen, um UI-Overhead zu reduzieren
            self.gui_logbook.append_text(''.join(out_chunks))

    def process_single_new_item(self, item):
        item = self.devices.prepare_for_loglist(item)
        evt = NewEntryEvent(item=item, id=0)
        evt.SetEventObject(self)
        wx.QueueEvent(self.gui_loglist, evt)
        self._queue_maintenance_new_entry(item)

    def process_new_items(self, item_list):
        new_events = []

        for item in item_list:
            new_events.append(self.devices.prepare_for_loglist(item))
        evt = NewEntryEvent(item=new_events, id=0)
        evt.SetEventObject(self)
        wx.QueueEvent(self.gui_loglist, evt)
        self._queue_maintenance_new_entry(new_events)

    def _queue_maintenance_new_entry(self, item):
        page = None
        try:
            page = self.gui_mainbook.FindWindowByName('MaintenancePage')
        except Exception:
            page = None
        if page is None:
            return
        evt = NewEntryEvent(item=item, id=0)
        evt.SetEventObject(self)
        wx.QueueEvent(page, evt)

    def open_logfile(self):
        log_dir = self.config.get('last_log_dir', os.path.dirname(__file__))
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
        self._current_logfile = fname
        dlg.Destroy()
        
        if rc != wx.ID_OK:
            return

        wx.CallAfter(self.devices.open_logfile, fname)

    def do_device_cmd(self, cmd, *args):
        log.debug("DEVICE COMMAND:", cmd, args)
        wx.CallAfter(self.devices.do_cmd, cmd, *args)

    def _synochat_config_dict(self) -> dict:
        """Gibt ein picklefähiges Dict mit den Synology Chat-Einstellungen zurück."""
        return {
            'synochat_enabled':     getattr(self.config, 'synochat_enabled', False),
            'synochat_webhook_url': getattr(self.config, 'synochat_webhook_url', ''),
        }

    def _ntfy_config_dict(self) -> dict:
        """Gibt ein picklefähiges Dict mit den ntfy-Einstellungen zurück."""
        raw_filter = getattr(self.config, 'ntfy_filter', {})
        device_key = str(self.devices) if self.devices else ''
        ntfy_filter = list(raw_filter.get(device_key, [])) if isinstance(raw_filter, dict) else []
        return {
            'ntfy_enabled':      getattr(self.config, 'ntfy_enabled', False),
            'ntfy_server':       getattr(self.config, 'ntfy_server', 'https://ntfy.sh'),
            'ntfy_topic':        getattr(self.config, 'ntfy_topic', ''),
            'ntfy_priority':     getattr(self.config, 'ntfy_priority', 'default'),
            'ntfy_token':        getattr(self.config, 'ntfy_token', ''),
            'ntfy_username':     getattr(self.config, 'ntfy_username', ''),
            'ntfy_password':     getattr(self.config, 'ntfy_password', ''),
            'ntfy_filter':       ntfy_filter,
            'ntfy_msg_format':   dict(getattr(self.config, 'ntfy_msg_format', {})),
            'ntfy_free_texts':   list(getattr(self.config, 'ntfy_free_texts', [])),
            'ntfy_humanize_dates': getattr(self.config, 'ntfy_humanize_dates', True),
            'device_key':        device_key,
        }

    def set_device(self, device):
        self.serial_proc_cmd.send(('set_status', False))
        self.persist_mgr.SaveAndUnregister(self.gui_loglist)
        if self.devices.current:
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
        self.persist_mgr.Register(self.gui_loglist, LoglistDVHandler)
        columns = self.devices.get_columns()
        self.gui_loglist.SetColumns(columns, repopulate=False)
        self.persist_mgr.Restore(self.gui_loglist)

        self.parser_proc_cmd.send(('set_device', self.devices.get_module_name()))
        self.parser_proc_cmd.send(('set_ntfy_config', self._ntfy_config_dict()))
        self.parser_proc_cmd.send(('set_synochat_config', self._synochat_config_dict()))
        serial_codepage = self.devices.current.serial_codepage or self.devices.current.codepage
        self.serial_proc_cmd.send(('set_device', self.devices.get_module_name(), serial_codepage))
        
        self.serial_proc_cmd.send('get_status')
        if self.devices.can_read_serial():
            self.gui_tb_comport.EnableTool(ids.ID_LOGGING_ON_OFF, True)
        else:
            self.gui_tb_comport.EnableTool(ids.ID_LOGGING_ON_OFF, False)
        self.gui_tb_service.EnableTool(ids.ID_FILL_SERVICE, self.devices.can_fill_service())
        self.gui_tb_tools.EnableTool(ids.ID_REVIEW, self.devices.can_create_reviewer_report())
        wx.CallAfter(self.gui_tb_service.Refresh)
        wx.CallAfter(self.gui_tb_device.Refresh)
        wx.CallAfter(self.gui_tb_comport.Refresh)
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
        return None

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
        if not self.devices.can_read_serial():
            return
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

    def _stop_process(self, process, command_pipe, name):
        if not process:
            return
        if process.is_alive() and command_pipe:
            try:
                command_pipe.send("stop")
            except (BrokenPipeError, EOFError, OSError) as e:
                log.debug(f"{name}: stop command could not be sent: {e}")
        process.join(timeout=5)
        if process.is_alive():
            log.warning(f"{name} did not stop in time; terminating it before shutdown.")
            process.terminate()
            process.join(timeout=2)
        if process.is_alive() and hasattr(process, 'kill'):
            log.warning(f"{name} is still alive after terminate; killing it before shutdown.")
            process.kill()
            process.join(timeout=2)

    def _stop_worker_processes(self):
        self._stop_process(self.serial_proc, self.serial_proc_cmd, 'SerialProcess')
        self._stop_process(self.parser_proc, self.parser_proc_cmd, 'ParserProcess')

    @staticmethod
    def _close_multiprocessing_queue(mp_queue, name):
        try:
            mp_queue.close()
            mp_queue.join_thread()
        except (ValueError, OSError) as e:
            log.debug(f"{name}: queue already closed or unavailable: {e}")

    def _close_multiprocessing_queues(self):
        # Setze Shutdown-Flag, damit Timer-Handler nicht mehr pollen
        self._is_shutting_down = True
        # Stoppe den Queue-Timer, falls aktiv
        try:
            if getattr(self, '_queue_timer', None) and self._queue_timer.IsRunning():
                self._queue_timer.Stop()
        except Exception:
            pass
        # Schliesse Queues und entferne Referenzen
        try:
            if getattr(self, 'event_queue', None):
                self._close_multiprocessing_queue(self.event_queue, 'event_queue')
        finally:
            self.event_queue = None
        try:
            if getattr(self, 'raw_queue', None):
                self._close_multiprocessing_queue(self.raw_queue, 'raw_queue')
        finally:
            self.raw_queue = None
        try:
            if getattr(self, 'serial_queue', None):
                self._close_multiprocessing_queue(self.serial_queue, 'serial_queue')
        finally:
            self.serial_queue = None

    def _prepare_update_install(self, progress_dlg):
        log.info("Preparing ATLogger shutdown for update installation...")
        if progress_dlg:
            try:
                progress_dlg.Destroy()
            except RuntimeError:
                pass
        if hasattr(self, '_sentry_flush_timer') and self._sentry_flush_timer.IsRunning():
            self._sentry_flush_timer.Stop()
        try:
            self.port_watcher.unregister_device_notifications()
        except Exception as e:
            log.debug(f"Could not unregister device notifications before update: {e}")
        # während Update-Vorbereitung sofort Queue-Polling beenden
        self._is_shutting_down = True
        try:
            if getattr(self, '_queue_timer', None) and self._queue_timer.IsRunning():
                self._queue_timer.Stop()
        except Exception:
            pass
        self._stop_worker_processes()
        self._close_multiprocessing_queues()

    def before_closing(self):
        if self.gui_logbook.on_close() == wx.ID_CANCEL:
            return False

        self.port_watcher.unregister_device_notifications()

        # Markiere Shutdown und stoppe Timer vor dem Beenden der Prozesse/Queues
        self._is_shutting_down = True
        try:
            if getattr(self, '_queue_timer', None) and self._queue_timer.IsRunning():
                self._queue_timer.Stop()
        except Exception:
            pass

        self._stop_worker_processes()

        self._close_multiprocessing_queues()

        # if hasattr(self, 'pdfsaver'):
        #     self.pdfsaver.stop()  # make sure every received logs are saved

        self.Unbind(wx.EVT_IDLE)
        self.DeletePendingEvents()

        self.save_and_unregister()
        self.aui_mgr.UnInit()

        self.config.save()
        return True

    def send_support_email(self):
        from ..send_mail import send_mail, MAPIError, is_mail_client_available
        from ..synochat import is_webhook_reachable, send_file

        tmp = wx.StandardPaths.Get().GetTempDir()
        finfo = os.path.join(tmp, 'Programm-Meldungen.txt')
        flog = os.path.join(tmp, 'Ereignisspeicher.txt')
        applog = self.gui_applog.GetValue()
        logbook = self.gui_logbook.GetValue()
        with open(finfo, 'wb') as fh:
            fh.write(bytes(applog, 'utf8'))
        with open(flog, 'wb') as fh:
            fh.write(bytes(logbook, 'utf8'))

        # Zuerst SynoChat versuchen (fester Support-Webhook, unabhängig von Einstellungen)
        synochat_url = 'https://atechat.spdns.de/webapi/entry.cgi?api=SYNO.Chat.External&method=incoming&version=2&token=%22CsNXBH9bRvq8KsGIZtWUK3dzEM2jnI5CeRMj0xWtym87y8Zy5GAocw42cRHbi8Y1%22'
        log.debug(f'send_support_email: support-webhook url={bool(synochat_url)}')
        if synochat_url:
            reachable = is_webhook_reachable(synochat_url)
            log.debug(f'send_support_email: synochat webhook reachable={reachable}')
            if reachable:
                header_msg = f'[ATLogger {__version__}] Hinweismeldungen'
                files_to_send = [
                    ('Programm-Meldungen.txt', bytes(applog, 'utf8')),
                    ('Ereignisspeicher.txt', bytes(logbook, 'utf8')),
                ]
                errors = []
                for fname, fcontent in files_to_send:
                    ok, err = send_file(synochat_url, fname, fcontent, header_msg)
                    log.debug(f'send_support_email: synochat send_file {fname!r} ok={ok}, err={err!r}')
                    header_msg = ''  # Begleittext nur bei erster Datei
                    if not ok:
                        errors.append(f'{fname}: {err}')
                if not errors:
                    wx.MessageBox(
                        'Die Programm-Meldungen wurden erfolgreich über Synology Chat gesendet.',
                        'Gesendet',
                        wx.OK | wx.ICON_INFORMATION,
                        self
                    )
                    return
                else:
                    log.warning(f'synochat: send_support_email fehlgeschlagen: {errors}')
            else:
                log.debug('synochat: Webhook nicht erreichbar — Fallback auf E-Mail')
        mail_available = is_mail_client_available()
        log.debug(f'send_support_email: is_mail_client_available={mail_available}')
        if not mail_available:
            wx.MessageBox(
                'Es wurde kein E-Mail-Programm gefunden und Synology Chat ist nicht verfügbar.\n\n'
                'Bitte installieren Sie einen E-Mail-Client (z. B. Outlook oder Thunderbird) '
                'oder konfigurieren Sie Synology Chat in den Einstellungen.',
                'Kein Versandweg verfügbar',
                wx.OK | wx.ICON_WARNING,
                self
            )
            return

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

        log.info('send_support_email: Öffne E-Mail-Programm')
        try:
            send_mail(
                to=recp,
                subject=subj,
                body=msg,
                attach=[flog, finfo, self.config.config_file_path]
            )
        except MAPIError:
            pass  # TODO: show dialog with error

    def send_log_file_email(self):
        from ..send_mail import send_mail, MAPIError, is_mail_client_available
        from ..synochat import is_webhook_reachable, send_file
        from ..utils import get_data_dir
        import logging.handlers

        # Alle RotatingFileHandler flushen, damit die Datei aktuell ist
        import multiprocessing
        _mp_logger = multiprocessing.get_logger()
        for _h in _mp_logger.handlers:
            if isinstance(_h, logging.handlers.RotatingFileHandler):
                _h.flush()

        log_dir = get_data_dir()
        log_file = os.path.join(log_dir, 'ATLogger.log')

        # Alle vorhandenen Log-Dateien sammeln (ATLogger.log, ATLogger.log.1, ...)
        attach = []
        if os.path.isfile(log_file):
            attach.append(log_file)
        for i in range(1, 4):
            rotated = f'{log_file}.{i}'
            if os.path.isfile(rotated):
                attach.append(rotated)

        if not attach:
            wx.MessageBox(
                'Es wurden keine Log-Dateien gefunden.\n\n'
                'Bitte stellen Sie sicher, dass Debug- oder Verbose-Modus '
                'in den Einstellungen aktiviert ist.',
                'Log-Dateien nicht gefunden',
                wx.OK | wx.ICON_INFORMATION,
                self
            )
            return

        # Zuerst SynoChat versuchen (fester Support-Webhook, unabhängig von Einstellungen)
        synochat_url = 'https://atechat.spdns.de/webapi/entry.cgi?api=SYNO.Chat.External&method=incoming&version=2&token=%22CsNXBH9bRvq8KsGIZtWUK3dzEM2jnI5CeRMj0xWtym87y8Zy5GAocw42cRHbi8Y1%22'
        log.debug(f'send_log_file_email: support-webhook url={bool(synochat_url)}')
        if synochat_url:
            reachable = is_webhook_reachable(synochat_url)
            log.debug(f'send_log_file_email: synochat webhook reachable={reachable}')
            if reachable:
                header_msg = f'[ATLogger {__version__}] Debug-Log-Dateien'
                errors = []
                for log_path in attach:
                    try:
                        with open(log_path, 'rb') as fh:
                            fcontent = fh.read()
                    except Exception as e:
                        log.warning(f'send_log_file_email: Lesefehler {log_path}: {e}')
                        errors.append(f'{os.path.basename(log_path)}: {e}')
                        continue
                    ok, err = send_file(synochat_url, os.path.basename(log_path), fcontent, header_msg)
                    log.debug(f'send_log_file_email: synochat send_file {os.path.basename(log_path)!r} ok={ok}, err={err!r}')
                    header_msg = ''  # Begleittext nur bei erster Datei
                    if not ok:
                        errors.append(f'{os.path.basename(log_path)}: {err}')
                if not errors:
                    wx.MessageBox(
                        'Die Log-Dateien wurden erfolgreich über Synology Chat gesendet.',
                        'Gesendet',
                        wx.OK | wx.ICON_INFORMATION,
                        self
                    )
                    return
                else:
                    log.warning(f'synochat: send_log_file_email fehlgeschlagen: {errors}')
            else:
                log.debug('synochat: Webhook nicht erreichbar — Fallback auf E-Mail')
        mail_available = is_mail_client_available()
        log.debug(f'send_log_file_email: is_mail_client_available={mail_available}')
        if not mail_available:
            wx.MessageBox(
                'Es wurde kein E-Mail-Programm gefunden und Synology Chat ist nicht verfügbar.\n\n'
                'Bitte installieren Sie einen E-Mail-Client (z. B. Outlook oder Thunderbird) '
                'oder konfigurieren Sie Synology Chat in den Einstellungen.',
                'Kein Versandweg verfügbar',
                wx.OK | wx.ICON_WARNING,
                self
            )
            return

        log.info('send_log_file_email: Öffne E-Mail-Programm')
        msg = (
            "<html><body>"
            "Im Anhang befinden sich die Debug-Log-Datei(en) von ATLogger.<br/>"
            "<br/>"
            "Die Dateien werden nur zur Fehleranalyse und Weiterentwicklung des "
            "Programmes verwendet.<br/>"
            "<br/>"
            "Weitere Infos:"
            "<pre>"
            f"\tATLogger Version: {__version__}\n"
            f"\tBetriebsystem: {wx.GetOsDescription()}"
            "</pre>"
            "<br/>"
            "Sollten Sie mit der Übermittlung nicht einverstanden sein, so verwerfen "
            "Sie bitte diesen Mailentwurf."
            "<br/><br/>"
            "Mit freundlichen Grüßen,<br/>"
            "die Entwickler von ATLogger<br/>"
            "</body></html>"
        )
        recp = "ErrorReporter@ATLogger.de"
        subj = "[ATLogger] Debug-Log-Dateien"

        try:
            send_mail(
                to=recp,
                subject=subj,
                body=msg,
                attach=attach
            )
        except MAPIError:
            pass  # TODO: show dialog with error

    def is_update_due(self):
        if self.config.update_interval == 'Bei jedem Start':
            return True

        last_check_str = self.config.last_update_check
        if not last_check_str:
            return True

        try:
            last_check = datetime.datetime.fromisoformat(last_check_str)
        except (ValueError, TypeError):
            return True

        if last_check.tzinfo is not None:
            now = datetime.datetime.now(datetime.timezone.utc).astimezone(last_check.tzinfo)
        else:
            now = datetime.datetime.now()
        diff = now - last_check

        if self.config.update_interval == 'Täglich':
            return diff.days >= 1
        elif self.config.update_interval == 'Wöchentlich':
            return diff.days >= 7
        elif self.config.update_interval == 'Monatlich':
            return diff.days >= 30

        return False

    def _clear_crash_dumps(self, parent=None) -> bool:
        """Löscht alle Dateien im Crash-Dump-Ordner. Gibt True zurück wenn gelöscht wurde."""
        try:
            from atl.crash_handler import get_crash_dir
            crash_dir = get_crash_dir()
            if not os.path.isdir(crash_dir):
                return False
            files = [f for f in os.listdir(crash_dir) if os.path.isfile(os.path.join(crash_dir, f))]
            if not files:
                return False
            removed = 0
            errors = []
            for fname in files:
                fpath = os.path.join(crash_dir, fname)
                try:
                    os.remove(fpath)
                    removed += 1
                except Exception as e:
                    errors.append(fname)
                    log.warning(f'Crash-Dump konnte nicht gelöscht werden: {fpath}: {e}')
            if errors:
                wx.MessageBox(
                    f'{removed} Datei(en) gelöscht.\n'
                    f'Folgende Dateien konnten nicht gelöscht werden:\n' + '\n'.join(errors),
                    'Crash-Dumps bereinigen',
                    wx.OK | wx.ICON_WARNING,
                    parent=parent or self,
                )
            else:
                log.info(f'Crash-Dump-Ordner bereinigt: {removed} Datei(en) gelöscht.')
            return removed > 0
        except Exception:
            log.exception('Fehler beim Bereinigen des Crash-Dump-Ordners')
            return False

    def _clear_metadata_cache(self, metadata_dir):
        """Löscht alle Dateien im Metadaten-Verzeichnis außer root.json."""
        log.info(f"Bereinige Metadaten-Cache in {metadata_dir}...")
        try:
            for filename in os.listdir(metadata_dir):
                if filename == 'root.json':
                    continue
                filepath = os.path.join(metadata_dir, filename)
                try:
                    if os.path.isfile(filepath):
                        os.unlink(filepath)
                    elif os.path.isdir(filepath):
                        shutil.rmtree(filepath)
                except Exception as e:
                    log.warning(f"Konnte {filepath} nicht löschen: {e}")
        except Exception as e:
            log.error(f"Fehler beim Zugriff auf Metadaten-Verzeichnis: {e}")

    def _check_single_channel(self, base_url, channel_subdir, embedded_root_name, install_dir):
        """Prüft einen einzelnen Update-Kanal und gibt (client, new_update, base_url) zurück oder None bei Fehler."""
        metadata_url = f"{base_url}/metadata/"
        targets_url = f"{base_url}/targets/"

        update_dir = os.path.join(get_data_dir(), channel_subdir)
        metadata_dir = os.path.join(update_dir, 'metadata')
        target_dir = os.path.join(update_dir, 'targets')
        os.makedirs(metadata_dir, exist_ok=True)
        os.makedirs(target_dir, exist_ok=True)

        # Alte heruntergeladene Update-Dateien bereinigen
        try:
            removed = 0
            for f in pathlib.Path(target_dir).glob('*'):
                if f.is_file():
                    try:
                        f.unlink()
                        removed += 1
                    except Exception as ex:
                        log.warning(f"tufup cleanup: Konnte {f.name} nicht löschen: {ex}")
            if removed:
                log.info(f"tufup target cache bereinigt ({channel_subdir}, {removed} Datei(en) entfernt).")
        except Exception as e:
            log.warning(f"tufup cleanup fehlgeschlagen (nicht kritisch): {e}")

        # Pfad zur eingebetteten root.json
        base_dir = sys._MEIPASS if hasattr(sys, '_MEIPASS') else os.path.join(os.path.dirname(__file__), '..')
        if hasattr(sys, '_MEIPASS'):
            embedded_root_path = os.path.join(base_dir, 'atl', embedded_root_name)
        else:
            embedded_root_path = os.path.join(base_dir, embedded_root_name)
        # Fallback auf root.json falls spezifische Datei nicht existiert
        if not os.path.exists(embedded_root_path):
            if embedded_root_name != 'root.json':
                log.info(f"{embedded_root_name} nicht gefunden, verwende root.json als Fallback.")
            embedded_root_path = os.path.join(base_dir, 'atl', 'root.json') if hasattr(sys, '_MEIPASS') else os.path.join(base_dir, 'root.json')

        local_root_path = os.path.join(metadata_dir, 'root.json')
        if os.path.exists(embedded_root_path):
            if not os.path.exists(local_root_path) or os.path.getmtime(embedded_root_path) > os.path.getmtime(local_root_path):
                log.info(f"Copying {embedded_root_name} from {embedded_root_path} to {local_root_path}")
                shutil.copy2(embedded_root_path, local_root_path)
        else:
            log.warning(f"Embedded root.json not found at {embedded_root_path}")

        def do_check(clear_cache=False):
            if clear_cache:
                self._clear_metadata_cache(metadata_dir)
                if os.path.exists(embedded_root_path):
                    shutil.copy2(embedded_root_path, local_root_path)
            client = Client(
                app_name=__app__,
                app_install_dir=install_dir,
                current_version=__version__,
                metadata_dir=pathlib.Path(metadata_dir),
                metadata_base_url=metadata_url,
                target_dir=pathlib.Path(target_dir),
                target_base_url=targets_url
            )
            return client, client.check_for_updates()

        try:
            client, new_update = do_check()
        except Exception as e:
            tuf_error = any(x in str(e) for x in ["BadVersionNumberError", "UnsignedMetadataError", "RepositoryError", "ExpiredMetadataError"])
            if tuf_error or (BadVersionNumberError and isinstance(e, BadVersionNumberError)):
                log.warning(f"Update-Prüfung ({channel_subdir}) fehlgeschlagen ({type(e).__name__}), versuche Cache-Reset...")
                client, new_update = do_check(clear_cache=True)
            else:
                raise e

        return client, new_update, base_url, metadata_dir, target_dir

    def check_for_update(self, forced=False):
        log.info(f"Checking for updates (forced={forced})...")
        if not self.config.update_check and not forced:
            log.debug("Update check disabled in config.")
            return

        if not forced and not self.is_update_due():
            log.debug("Update not due yet.")
            return

        try:
            install_dir = pathlib.Path(os.path.dirname(sys.executable)) if hasattr(sys, 'frozen') else pathlib.Path.cwd()
            log.debug(f"Install dir for update: {install_dir}")

            # Schreibrechte prüfen für eventuelle Admin-Anforderung
            is_writable = os.access(install_dir, os.W_OK)
            if is_writable:
                try:
                    test_file = os.path.join(install_dir, '.tufup_test')
                    with open(test_file, 'w') as f:
                        f.write('test')
                    os.remove(test_file)
                except:
                    is_writable = False

            needs_admin = not is_writable
            if needs_admin:
                log.info("Installation directory is not writable. Update will request admin privileges.")

            # Stable-Kanal immer prüfen
            stable_base_url = self.config.update_url.rstrip('/')
            log.info(f"Prüfe Stable-Kanal: {stable_base_url}")
            stable_result = self._check_single_channel(stable_base_url, 'update', 'root.json', install_dir)
            client, new_update, base_url = stable_result[0], stable_result[1], stable_result[2]

            # Bei aktiviertem Beta-Kanal zusätzlich Beta prüfen und neuere Version bevorzugen
            if self.config.update_beta:
                beta_base_url = self.config.update_url_beta.rstrip('/')
                log.info(f"Prüfe Beta-Kanal: {beta_base_url}")
                try:
                    beta_result = self._check_single_channel(beta_base_url, 'update-beta', 'root-beta.json', install_dir)
                    beta_client, beta_update = beta_result[0], beta_result[1]
                    # Neuere Version gewinnt (stable vs. beta)
                    if beta_update and (not new_update or beta_update.version > new_update.version):
                        log.info(f"Beta-Update ({beta_update.version}) ist neuer als Stable-Update ({new_update.version if new_update else 'keins'}).")
                        client, new_update, base_url = beta_client, beta_update, beta_result[2]
                    elif new_update and (not beta_update or new_update.version >= beta_update.version):
                        log.info(f"Stable-Update ({new_update.version}) ist neuer oder gleich Beta ({beta_update.version if beta_update else 'keins'}).")
                except Exception as e:
                    log.warning(f"Beta-Kanal-Prüfung fehlgeschlagen (nicht kritisch): {e}")

            # Zeitstempel der Prüfung speichern (UTC, damit DST-unabhängig)
            self.config.last_update_check = datetime.datetime.now(datetime.timezone.utc).isoformat()
            self.config.save()

            if new_update:
                new_version = new_update.version
                log.info(f"New update found: {new_version}")

                # Überprüfen, ob diese Version ignoriert werden soll (nur bei automatischer Prüfung)
                if not forced and str(new_version) in self.config.ignored_versions:
                    log.info(f"Update version {new_version} is ignored. Skipping notification.")
                    return

                # Changelog laden
                changelog_text = ""
                try:
                    cl_url = build_changelog_url(base_url)
                    log.info(f"Loading changelog from {cl_url}...")
                    resp = requests.get(cl_url, timeout=5)
                    if resp.status_code == 200:
                        cl_data = resp.json()
                        relevant = []
                        
                        def parse_v(v):
                            return [int(x) for x in str(v).split('.')]

                        curr_v = parse_v(__version__)
                        new_v = parse_v(new_version)
                        
                        for ver, changes in cl_data.items():
                            try:
                                v = parse_v(ver)
                                if v > curr_v and v <= new_v:
                                    relevant.append(f"Version {ver}:")
                                    relevant.extend([f" - {c}" for c in changes])
                                    relevant.append("")
                            except:
                                continue
                        
                        if relevant:
                            changelog_text = "\n".join(relevant)
                        else:
                            changelog_text = "Keine detaillierten Ã„nderungsinformationen verfügbar."
                    else:
                        changelog_text = f"Changelog konnte nicht geladen werden (Status: {resp.status_code})."
                except Exception as e:
                    log.warning(f"Fehler beim Laden des Changelogs: {e}")
                    changelog_text = "Changelog konnte nicht geladen werden."

                # Update-Info-Dialog anzeigen
                dlg = UpdateInfoDialog(self, new_version, changelog_text)
                res = dlg.ShowModal()
                dlg.Destroy()

                if res == wx.ID_YES:
                    log.info("User accepted update download.")
                    # Anbieten, den Crash-Dump-Ordner vor dem Update zu leeren
                    try:
                        from atl.crash_handler import get_crash_dir
                        crash_dir = get_crash_dir()
                        files = [f for f in os.listdir(crash_dir) if os.path.isfile(os.path.join(crash_dir, f))]
                        if files:
                            dlg_clear = wx.MessageDialog(
                                self,
                                f'Der Crash-Dump-Ordner enthält {len(files)} Datei(en).\n'
                                f'Ordner: {crash_dir}\n\n'
                                'Sollen die Crash-Dumps vor dem Update gelöscht werden?',
                                'Crash-Dumps bereinigen',
                                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION,
                            )
                            if dlg_clear.ShowModal() == wx.ID_YES:
                                self._clear_crash_dumps()
                            dlg_clear.Destroy()
                    except Exception:
                        log.exception('Update: Fehler beim Anbieten der Dump-Bereinigung')
                    progress_dlg = wx.ProgressDialog(
                        "Update wird heruntergeladen",
                        "Bitte warten...",
                        parent=self,
                        style=wx.PD_APP_MODAL | wx.PD_CAN_ABORT | wx.PD_AUTO_HIDE
                    )

                    def progress_hook(bytes_downloaded=0, bytes_expected=0, **_):
                        if bytes_expected > 0:
                            percent = int(bytes_downloaded / bytes_expected * 100)
                            wx.CallAfter(progress_dlg.Update, percent)

                    log.info(f"Calling client.download_and_apply_update(as_admin={needs_admin})...")
                    # skip_confirmation=True ist essenziell für GUI-Apps, da sonst auf Konsolen-Input gewartet wird
                    # as_admin=True fordert UAC-Elevation an, falls das Installationsverzeichnis geschützt ist
                    
                    # Automatischer Neustart nach Update (Windows)
                    # Auf Mac ist der Neustart bereits in tufup implementiert.
                    extra_kwargs = {}
                    if sys.platform == 'win32' and hasattr(sys, 'frozen'):
                        # Registry-Pfad für Inno Setup Deinstallations-Eintrag
                        app_id = "{64426127-EA9D-4DCB-B322-F8DDCE2AA198}"
                        reg_key = f"HKEY_LOCAL_MACHINE\\SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{app_id}_is1"
                        extra_kwargs.update(build_windows_update_install_kwargs(
                            app_exe=sys.executable,
                            app_pid=os.getpid(),
                            app_name=__app__,
                            new_version=new_version,
                            reg_key=reg_key,
                        ))
                        log.debug(f"Using restart template for Windows with app_exe: {sys.executable}, version: {new_version}")

                    client.download_and_apply_update(
                        progress_hook=progress_hook,
                        skip_confirmation=True,
                        install=build_update_install_callback(
                            lambda: self._prepare_update_install(progress_dlg)
                        ),
                        as_admin=needs_admin,
                        **extra_kwargs
                    )
                    
                    # Falls download_and_apply_update zurückkehrt, wurde der Prozess nicht beendet (Fehler oder Abbruch)
                    log.warning("client.download_and_apply_update returned unexpectedly.")
                    progress_dlg.Destroy()
                elif res == wx.ID_IGNORE:
                    log.info(f"User decided to ignore version {new_version}")
                    if str(new_version) not in self.config.ignored_versions:
                        self.config.ignored_versions.append(str(new_version))
                        self.config.save()
            else:
                log.info("No updates found.")
        except Exception as e:
            log.exception(f"Update check failed with exception: {e}")
            if forced:
                wx.MessageBox(
                    f"Fehler bei der Update-Prüfung:\n{str(e)}",
                    "Update-Fehler",
                    wx.OK | wx.ICON_ERROR
                )
        else:
            if forced and not new_update:
                wx.MessageBox(
                    "Es ist keine neue Programmversion verfügbar.",
                    "Programm-Update",
                    wx.OK | wx.ICON_INFORMATION
                )

    def show_app_changelog(self):
        # changelog.json suchen: PyInstaller _MEIPASS → neben Executable → Projekt-Root (Entwicklung)
        if hasattr(sys, '_MEIPASS'):
            candidates = [sys._MEIPASS, os.path.dirname(sys.executable)]
        else:
            # Entwicklungsumgebung: ausgehend von dieser Datei bis zum Projekt-Root
            this_file = os.path.abspath(__file__)
            # src/atl/gui/mainframe.py → 3 Ebenen hoch = Projekt-Root
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(this_file))))
            candidates = [
                os.path.dirname(os.path.abspath(sys.argv[0])),
                project_root,
            ]
        changelog_path = None
        for candidate in candidates:
            p = os.path.join(candidate, 'changelog.json')
            if os.path.isfile(p):
                changelog_path = p
                break
        if changelog_path is None:
            wx.MessageBox(
                "Die Datei changelog.json wurde nicht gefunden.",
                "Programmänderungen",
                wx.OK | wx.ICON_WARNING
            )
            return
        try:
            with open(changelog_path, encoding='utf-8') as f:
                changelog_data = json.load(f)
        except Exception as e:
            wx.MessageBox(
                f"Fehler beim Lesen der Programmänderungen:\n{e}",
                "Programmänderungen",
                wx.OK | wx.ICON_ERROR
            )
            return
        dlg = ChangelogDialog(self, changelog_data)
        dlg.ShowModal()
        dlg.Destroy()
