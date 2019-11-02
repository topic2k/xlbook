# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from wx.lib.agw import aui

import wx.lib.agw.ultimatelistctrl as ulc
from wx.lib.agw import persist

from .. import ids
from .. import logger
from ..gui.ultimatechecklist import UltimateChecklist, ULC_COUNTER_IN_HEADER


class UIQuickFilter:

    def create_pane_quickfilter(self):
        aui_mgr = aui.GetManager(self)
        persist_mgr = persist.PersistenceManager.Get()

        qfpnl = QuickFilterPanel(self, ids.ID_QUICKFILTER)
        persist_mgr.RegisterAndRestore(qfpnl)

        aui_mgr.AddPane(
            qfpnl,
            aui.AuiPaneInfo().
            Name('Pane_Quickfilter').
            Caption('Filter für Ereignis-Liste').
            Right().
            MinSize(wx.Size(200, 200)).
            Floatable(True).
            Dockable(True).
            CloseButton(True).
            MaximizeButton(True).
            MinimizeButton(True)
        )


class QuickFilterPanel(aui.AuiNotebook):

    @logger.log_it
    def __init__(self, parent, wxid=wx.ID_ANY):
        super().__init__(
            parent=parent,
            id=wxid,
            agwStyle=aui.AUI_NB_SCROLL_BUTTONS | aui.AUI_NB_TOP,
            name='QuickFilterPanel'
        )
        self.AddPage(UserFilter(self), 'Eigene Filter')
        self.AddPage(EventFilter(self), 'Ereignisfilter')


class UserFilter(wx.Panel):

    @logger.log_it
    def __init__(self, parent):
        super().__init__(parent, name='UserFilterPanel')

        self.btn_del = wx.Button(self, wx.ID_ANY, 'mark. entfernen')
        self.btn_delAll = wx.Button(self, wx.ID_ANY, 'alle entfernen')
        self.btn_add = wx.TextCtrl(self, wx.ID_ANY, style=wx.TE_PROCESS_ENTER)
        self.checklist = UltimateChecklist(
            parent=self,
            wxid=ids.ID_QUICKFILTER_USR,
            agw_style=ULC_COUNTER_IN_HEADER
            | ulc.ULC_REPORT
            | ulc.ULC_AUTO_CHECK_CHILD
        )
        self.checklist.SetName('UserFilter')
        self.checklist.SetColumns([''])
        self.checklist.SetColumnWidth(0, ulc.ULC_AUTOSIZE_FILL)

        btn_szr = wx.BoxSizer(wx.HORIZONTAL)
        btn_szr.Add(self.btn_del, 0, wx.ALL, 5)
        btn_szr.Add(self.btn_delAll, 0, wx.ALL, 5)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.btn_add, 0, wx.ALL | wx.EXPAND, 5)
        sizer.Add(btn_szr, 0, wx.EXPAND, 5)
        sizer.Add(self.checklist, 1, wx.EXPAND)

        self.SetSizerAndFit(sizer)

        self.editing = None

        self.btn_add.Bind(wx.EVT_TEXT_ENTER, self.on_text_enter)
        self.btn_add.Bind(wx.EVT_CHAR, self.on_char)
        self.btn_del.Bind(wx.EVT_BUTTON, self.on_remove)
        self.btn_delAll.Bind(wx.EVT_BUTTON, self.on_remove_all)
        self.checklist.Bind(wx.EVT_LEFT_DCLICK, self.on_edit)

    @logger.log_it
    def on_text_enter(self, event):
        value = event.GetString()
        if not value:
            return
        self._text_enter(value, True)

    @logger.log_it
    def _text_enter(self, value, checked=True):
        if self.editing:
            checked = self.editing[1]
            self.editing = None

        if value not in self.checklist.GetItemsList():
            self.checklist.AddChoice(value, checked)
        self.btn_add.Clear()

    def on_char(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_ESCAPE:
            # cancel editing
            self.btn_add.Clear()
            if self.editing:
                self._text_enter(*self.editing)
        else:
            event.Skip()

    @logger.log_it
    def on_edit(self, event):
        if self.editing:
            self._text_enter(*self.editing)
        item = self.checklist.GetFocusedItem()
        value = self.checklist.GetItemText(item)
        self.editing = (value, self.checklist.IsItemChecked(item))
        self.checklist.DeleteItem(item)
        self.btn_add.SetValue(value)
        self.btn_add.SetInsertionPointEnd()
        wx.CallAfter(self.btn_add.SetFocus)
        event.Skip()

    @logger.log_it
    def on_remove_all(self, event):
        self.checklist.DeleteAllItems()
        event.Skip()

    @logger.log_it
    def on_remove(self, event):
        selected = self.checklist.GetSelectedItems()
        if not selected:
            return
        selected.sort(reverse=True)
        for item in selected:
            self.checklist.DeleteItem(item)
        event.Skip()


class EventFilter(wx.Panel):

    @logger.log_it
    def __init__(self, parent):
        super().__init__(parent, name='EventFilterPanel')

        self.checklist = UltimateChecklist(
            parent=self,
            wxid=ids.ID_QUICKFILTER_DEV,
            agw_style=ULC_COUNTER_IN_HEADER
            | ulc.ULC_REPORT
            | ulc.ULC_NO_HIGHLIGHT
            | ulc.ULC_AUTO_CHECK_CHILD
        )
        self.checklist.SetName('EventFilter')
        self.checklist.SetColumns([''])
        self.checklist.SetColumnWidth(0, ulc.ULC_AUTOSIZE_FILL)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.checklist, 1, wx.EXPAND)
        self.SetSizerAndFit(sizer)
