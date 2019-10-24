# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import atexit
import os

import wx
import wx.lib.agw.persist as persist
import wx.py
from wx.lib.agw import aui

from .dialogs import AboutDialog, MessageDialog
from .dlg_config import ConfigDialog
from .mainbook import UINotebook
from .menu import UIMenubar
from .quickfilter import UIQuickFilter
from .statusbar import CustomStatusBar
from .toolbar import UIToolbars
from .. import __app__, __copyright__, __version__
from .. import ids
from .. import logger
from ..config import Config
from ..controller import MCP
from ..images import get_logo
from ..utils import get_data_dir


class MainFrame(wx.Frame, UIToolbars, UINotebook, UIQuickFilter, UIMenubar):
    def __init__(self):
        super().__init__(
            parent=None,
            title=f"{__app__} {__version__} {__copyright__}",
            size=(1024, 768),
            name='MainFrame'
        )
        self.SetIcon(wx.Icon(get_logo()))

        self.config = Config()
        self.config.load()

        self.aui_mgr = aui.AuiManager_DCP(
            agwFlags=(
                aui.AUI_MGR_ALLOW_FLOATING
                | aui.AUI_MGR_ALLOW_ACTIVE_PANE
                | aui.AUI_MGR_AUTONB_NO_CAPTION
            )
        )
        self.aui_mgr.SetManagedWindow(self)
        atexit.register(self.aui_mgr.UnInit)
        self.persist_mgr = persist.PersistenceManager.Get()
        self.persist_mgr.SetManagerStyle(persist.PM_DEFAULT_STYLE)
        self.persist_mgr.SetPersistenceFile(
            os.path.join(get_data_dir(), "persistence_data")
        )
        self.persist_mgr.Register(self)
        self.create_gui()
        self.mcp = MCP(self, self.config)
        self.persist_mgr.Restore(self)
        self.bindings()

    def get_config(self):
        return self.config

    def create_gui(self):
        self.SetStatusBar(CustomStatusBar(self))
        self.create_toolbars()
        self.create_pane_quickfilter()
        self.create_notebook()
        self.SetMenuBar(self.create_menubar())
        self.register_and_restore()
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
        self.Bind(wx.EVT_CHOICE, self.on_device_selected, id=ids.ID_DEVICE)
        self.Bind(wx.EVT_CLOSE, self.on_close)
        self.Bind(wx.EVT_IDLE, self.on_idle)
        self.Bind(wx.EVT_MENU, self.on_config, id=ids.ID_CONFIG)
        self.Bind(wx.EVT_MENU, self.on_close, id=wx.ID_EXIT)
        self.Bind(wx.EVT_MENU, self.on_about, id=wx.ID_ABOUT)
        self.Bind(wx.EVT_MENU, self.on_pycrust, id=ids.ID_PYCRUST)
        self.Bind(wx.EVT_MENU, self.on_device_menu, id=ids.ID_NEW_SHEET_DEVICE, id2=ids.ID_STATISTIC)
        # self.Bind(wx.EVT_MENU, self.on_pdf, id=ids.ID_MN_PDF)
        # self.Bind(wx.EVT_TOOL, self.on_pdf, id=ids.ID_PDF)
        self.Bind(wx.EVT_TOOL, self.on_open_logfile, id=ids.ID_OPEN_LOG)
        self.Bind(wx.EVT_TOOL, self.on_test, id=ids.ID_TEST)
        self.Bind(wx.EVT_TOOL, self.on_logging_switch, id=ids.ID_LOGGING_ON_OFF)
        self.Bind(
            event=wx.EVT_MENU,
            handler=self.on_toggle_pane,
            id=ids.ID_TB_DEVICE,
            id2=ids.ID_TB_TOOLS
        )

    def on_idle(self, event):
        """ will be called on idle """
        event.Skip()
        self.mcp.do_on_idle()
        # event.RequestMore()  # TODO: needed for pipe cmds?

    def on_logging_switch(self, event):
        self.mcp.do_on_logging_switch(event.IsChecked())

    @logger.log_it
    def on_test(self, event):
        dlg = MessageDialog(
            parent=self,
            message="this is a short message for testing",
            caption="the caption",
            wxid=ids.DLG_TEST
        )
        dlg.ShowModal()

    def on_device_menu(self, event):
        event.Skip()
        wx.CallAfter(self.mcp.on_new_sheet_popup, event.GetId())


    def on_close(self, event):
        rc = self.mcp.gui_logbook.on_close()
        if event.CanVeto() and rc == wx.ID_CANCEL:
            event.Veto()
            return
        self.mcp.do_on_close()
        event.Skip()
        wx.CallAfter(self.Destroy)

    def register_and_restore(self):
        pass
        # menubar = self.GetMenuBar()
        # view_menu = menubar.GetMenu(2)
        # view_items = view_menu.GetMenuItems()
        # tb_items = view_items[0].GetSubMenu().GetMenuItems()
        # for item in tb_items:
        #     widget = self.FindWindowById(item.GetId())
        #     pane = self.aui_mgr.GetPaneByWidget(widget)
        #     item.Check(pane.IsShown())
        #
        # menubar.Check(ID_QUICKFILTER, self.aui_mgr.GetPane(self.quickfilter).IsShown())
        # if DEBUG:
        #     self.aui_mgr.ShowPane(self.tb_debug, True)
        #     menubar.Check(ID_TB_DEBUG, True)

    def on_config(self, event):
        self.mcp.save_eventfilter()
        config_dlg = ConfigDialog(self, self.config, self.mcp.devices)
        # TODO: serielle Verbindung trennen
        if config_dlg.ShowModal() == wx.ID_OK:
            config_dlg.get_config()
            self.config.save()
            # self.mcp.update_serial_port()
            # self.mcp.start_stop_pdf()
            wx.CallAfter(self.mcp.update_gui_event_filter)
        config_dlg.Destroy()

    def on_device_selected(self, event):
        self.mcp.set_device(event.GetString())

    def on_toggle_pane(self, event):
        wxid = event.GetId()
        status = event.IsChecked()
        widget = self.FindWindowById(wxid)
        self.aui_mgr.ShowPane(widget, status)

    def on_about(self, event):
        dlg = AboutDialog(None)
        dlg.ShowModal()

    def on_pdf(self, event):
        self.config.create_pdf = event.IsChecked()
        self.mcp.start_stop_pdf()

    def on_pycrust(self, event):
        """
        Startet eine Python-Shell (PyCrust)
        """
        pycrust = wx.py.crust.CrustFrame(self)
        pycrust.Show()

    def on_open_logfile(self, event):
        dlg = wx.FileDialog(
            parent=None,
            message='Ereignisspeicher laden',
            wildcard=self.mcp.devices.get_wildcard(),
            defaultDir=self.config.last_path,
            style=wx.FD_FILE_MUST_EXIST | wx.FD_OPEN
        )
        rc = dlg.ShowModal()
        fname = dlg.GetPath()  # fname with path
        self.config.last_path = dlg.GetDirectory()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return
        wx.CallAfter(self.mcp.do_open_logfile, fname)

    def on_drop_files(self, filenames):
        for fname in filenames:
            self.mcp.do_open_logfile(fname)
