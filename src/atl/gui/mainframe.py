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

from .servicefilectrl import ServiceFileCtrl
from .dialogs import AboutDialog, MessageDialog
from .dlg_config import ConfigDialog
from .mainbook import UINotebook, Mainbook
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
from .loglistctrl import LoglistCtrl, LoglistPanel
from .applogctrl import AppLogCtrl
from .logctrl import LogCtrl


class MainFrame(wx.Frame, UIToolbars, UINotebook, UIQuickFilter, UIMenubar):
    def __init__(self):
        super().__init__(
            parent=None,
            title=f"{__app__} {__version__} {__copyright__}",
            size=(1024, 768),
            name='MainFrame'
        )
        self.SetIcon(wx.Icon(get_logo()))
        self.gui_akku_dlg = None
        self.lastsearchfor = ''
        self.lastsearchfrom = ''
        self.searchedwholetxt = False
        self.find_data = wx.FindReplaceData()
        self.find_dlg = wx.FindReplaceDialog(self, self.find_data, "Suchen", wx.FR_NOWHOLEWORD)
        self.find_dlg.SetName('SearchDialog')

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
        self.persist_mgr.RegisterAndRestore(self.find_dlg)
        self.create_gui()

        self.mcp = MCP(self, self.config)
        self.gui_loglist: LoglistCtrl = self.FindWindowByName('Loglist')
        self.gui_xlbook: ServiceFileCtrl = self.FindWindowByName('xlBook')
        self.gui_mainbook: Mainbook = self.FindWindowByName('Mainbook')
        self.gui_statusbar: CustomStatusBar = self.GetStatusBar()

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
        self.Bind(wx.EVT_FIND, self.on_find)
        self.Bind(wx.EVT_FIND_NEXT, self.on_search_next)
        self.Bind(wx.EVT_FIND_CLOSE, self.on_find_close)
        self.Bind(wx.EVT_CHOICE, self.on_device_selected, id=ids.ID_DEVICE)
        self.Bind(wx.EVT_CLOSE, self.on_close)
        self.Bind(wx.EVT_IDLE, self.on_idle)
        self.Bind(wx.EVT_MENU, self.on_config, id=ids.ID_CONFIG)
        self.Bind(wx.EVT_MENU, self.on_close, id=wx.ID_EXIT)
        self.Bind(wx.EVT_MENU, self.on_about, id=wx.ID_ABOUT)
        self.Bind(wx.EVT_MENU, self.on_pycrust, id=ids.ID_PYCRUST)
        self.Bind(wx.EVT_MENU, self.on_device_menu, id=ids.ID_NEW_SHEET_DEVICE, id2=ids.ID_STATISTIC)
        self.Bind(wx.EVT_MENU, self.on_toggle_pane, id=ids.ID_TB_DEVICE, id2=ids.ID_TB_TOOLS)
        # self.Bind(wx.EVT_MENU, self.on_pdf, id=ids.ID_MN_PDF)
        # self.Bind(wx.EVT_TOOL, self.on_pdf, id=ids.ID_PDF)
        self.Bind(wx.EVT_TEXT_ENTER, self.on_direct_search, id=ids.ID_SEARCH_STRING)
        self.Bind(wx.EVT_TOOL, self.on_open_logfile, id=ids.ID_OPEN_LOG)
        self.Bind(wx.EVT_TOOL, self.on_test, id=ids.ID_TEST)
        self.Bind(wx.EVT_TOOL, self.on_accu_calc, id=ids.ID_ACCUCALC)
        self.Bind(wx.EVT_TOOL, self.on_logging_switch, id=ids.ID_LOGGING_ON_OFF)
        self.Bind(wx.EVT_TOOL, self.on_search_dlg, id=ids.ID_SEARCH_DLG)
        self.Bind(wx.EVT_TOOL, self.on_search_next, id=ids.ID_SEARCH_NEXT)
        self.Bind(wx.EVT_TOOL, self.on_search_prev, id=ids.ID_SEARCH_PREV)
        self.Bind(wx.EVT_TEXT_ENTER, self.on_direct_search, id=ids.ID_SEARCH_STRING)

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

    def on_direct_search(self, event):
        self.find_data.SetFindString(event.GetString())
        self.find_txt()

    def on_search_next(self, _):
        flags = self.find_data.GetFlags()
        if not flags & wx.FR_DOWN:
            flags = flags | wx.FR_DOWN
            self.find_data.SetFlags(flags)
        self.find_txt()

    def on_search_prev(self, _):
        flags = self.find_data.GetFlags()
        if flags & wx.FR_DOWN:
            flags = flags ^ wx.FR_DOWN
            self.find_data.SetFlags(flags)
        wx.CallAfter(self.find_txt)

    def find_txt(self):
        if not self.find_data.GetFindString():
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
        flags = self.find_data.GetFlags()
        searchfor = self.find_data.GetFindString()

        if not flags & wx.FR_MATCHCASE:
            searchfor = searchfor.upper()  # Groß-/Kleinschreibung nicht beachten
            self.lastsearchfor = self.lastsearchfor.upper()

        if self.lastsearchfor == searchfor:
            # die Zeichenfolge soll erneut gesucht werden
            lastrow, lastcol, lastpos = self.lastsearchfrom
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
            if self.lastsearchfor == searchfor:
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
            if self.lastsearchfor == searchfor:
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
            self.lastsearchfrom = (row, col, pos)
            self.lastsearchfor = searchfor
            source.ClearSelection()
            source.GoToCell(row, col)
            source.SelectBlock(row, col, row, col)
        else:
            # nicht gefunden
            if flags & wx.FR_DOWN:  # vorwärts suchen
                self.lastsearchfrom = (0, 0, 0)  # vom Anfang suchen
            else:  # rückwärts suchen
                self.lastsearchfrom = (rows - 1, cols - 1, 0)  # vom Ende suchen
            if not self.searchedwholetxt:  # wurde schon alles durchsucht ohne Fund?
                self.searchedwholetxt = True  # noch nicht,
                ok = self.find_in_grid(source)  # aber...
                self.searchedwholetxt = False  # jetzt schon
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
            self.lastsearchfrom = (row, col, 0)
            self.lastsearchfor = searchfor
            loglist.DeselectAll()
            loglist.EnsureCellVisible(row, col)
            loglist.Select(row)
        else:
            # nicht gefunden
            if flags & wx.FR_DOWN:  # vorwärts suchen
                self.lastsearchfrom = (0, 0, 0)  # vom Anfang suchen
            else:  # rückwärts suchen
                self.lastsearchfrom = (rows - 1, cols - 1, 0)  # vom Ende suchen
            if not self.searchedwholetxt:  # wurde schon alles durchsucht ohne Fund?
                self.searchedwholetxt = True  # noch nicht,
                ok = self.find_in_log_list()  # aber...
                self.searchedwholetxt = False  # jetzt schon
                if not ok:  # und es wurde wirklich nix gefunden
                    self.gui_statusbar.set_timed_status_text("Der Suchtext wurde nicht gefunden.")
                    wx.Bell()
        return found

    def find_in_text_ctrl(self, source):
        flags = self.find_data.GetFlags()
        searchfor = self.find_data.GetFindString()

        searchtxt = source.GetValue()  # Groß-/Kleinschreibung beachten
        if not flags & wx.FR_MATCHCASE:
            searchfor = searchfor.upper()  # Groß-/Kleinschreibung wird ignoriert
            searchtxt = searchtxt.upper()

        # wenn ein weiteres vorkommen gesucht werden soll
        if self.lastsearchfor == searchfor:
            if flags & wx.FR_DOWN:  # vorwärts suchen
                # Startposition der Suche nach dem letzten Fund setzen
                searchfrom = self.lastsearchfrom + len(searchfor)
                if searchfrom >= len(searchtxt) - len(searchfor) + 1:
                    # Wenn am Ende des Logs, wieder von vorne beginnen
                    searchfrom = 0
            else:  # rückwärts suchen
                # Startposition der Suche ein Zeichen vor dem letzten Fund setzen
                searchfrom = self.lastsearchfrom - len(searchfor)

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
                self.lastsearchfrom = 0  # vom Anfang suchen
            else:  # rückwärts suchen
                self.lastsearchfrom = len(searchtxt) - 1  # vom Ende suchen
            if not self.searchedwholetxt:  # wurde schon alles durchsucht ohne Fund?
                self.searchedwholetxt = True  # noch nicht,
                ok = self.find_in_text_ctrl(source)  # aber...
                self.searchedwholetxt = False  # jetzt schon
                if not ok:  # und es wurde wirklich nix gefunden
                    source.SetSelection(source.InsertionPoint, source.InsertionPoint)
                    self.gui_statusbar.set_timed_status_text("Der Suchtext wurde nicht gefunden.")
                    wx.Bell()
        else:
            self.lastsearchfrom = newpos  # der Text wurde gefunden
            self.lastsearchfor = searchfor
            source.SetSelection(newpos, newpos + len(searchfor))  # also markieren/hervorheben
            source.ShowPosition(newpos)  # und in sichtbaren Bereich bringen
            return True
        return False

    def on_search_dlg(self, _):
        self.find_dlg.Show()
        wx.CallAfter(self.find_dlg.SetFocus)

    def on_find(self, _):
        self.find_txt()

    def on_find_close(self, _):
        self.persist_mgr.Save(self.find_dlg)
        self.find_dlg.Show(False)
        wx.CallAfter(self.SetFocus)
