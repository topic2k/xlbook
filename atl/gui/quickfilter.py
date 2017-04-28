# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from .. import logger
import wx
import wx.lib.agw.aui as aui
from ..ids import ids


def create_pane_quickfilter(parent, aui_mgr):
    qfpnl = QuickFilterPanel(parent, ids.ID_QUICKFILTER)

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
    def __init__(self, parent, wxid=wx.ID_ANY):
        super().__init__(
            parent=parent,
            id=wxid,
            agwStyle=aui.AUI_NB_SCROLL_BUTTONS | aui.AUI_NB_TOP,
            name='QuickfilterPanel'
        )

        self.user_filter = UserFilter(self)
        self.device_filter = EventFilter(self)
        self.AddPage(self.user_filter, 'Eigene Filter')
        self.AddPage(self.device_filter, 'Ereignisfilter')


class UserFilter(wx.Panel):
    def __init__(self, parent):
        super(UserFilter, self).__init__(parent)

        self.btn_del = wx.Button(self, wx.ID_ANY, u"mark. entfernen")
        self.btn_delAll = wx.Button(self, wx.ID_ANY, u"alle entfernen")
        self.btn_add = wx.TextCtrl(self, wx.ID_ANY, style=wx.TE_PROCESS_ENTER)
        self.checklist = UltimateChecklist(self, ID_QUICKFILTER_USR,
                                           agwStyle=ULC_COUNTER_IN_HEADER |
                                           ULC.ULC_REPORT |
                                           ULC.ULC_AUTO_CHECK_CHILD
                                           )
        self.checklist.SetColumns([''])
        self.checklist.SetColumnWidth(0, ULC.ULC_AUTOSIZE_FILL)

        btn_szr = wx.BoxSizer(wx.HORIZONTAL)
        btn_szr.Add(self.btn_del, 0, wx.ALL, 5)
        btn_szr.Add(self.btn_delAll, 0, wx.ALL, 5)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.btn_add, 0, wx.ALL | wx.EXPAND, 5)
        sizer.Add(btn_szr, 0, wx.EXPAND, 5)
        sizer.Add(self.checklist, 1, wx.EXPAND)

        self.SetSizerAndFit(sizer)

        self.editing = None

        self.btn_add.Bind(wx.EVT_TEXT_ENTER, self.OnTextEnter)
        self.btn_add.Bind(wx.EVT_CHAR, self.OnChar)
        self.btn_del.Bind(wx.EVT_BUTTON, self.OnRemove)
        self.btn_delAll.Bind(wx.EVT_BUTTON, self.OnRemoveAll)
        self.checklist.Bind(wx.EVT_LEFT_DCLICK, self.OnEdit)

    def OnTextEnter(self, event):
        value = event.GetString()
        if not value:
            return
        self._TextEnter(value, True)

    def _TextEnter(self, value, checked=True):
        if self.editing:
            checked = self.editing[1]
            self.editing = None

        if value not in self.checklist.GetItemsList():
            self.checklist.AddChoice(value, checked)
        self.btn_add.Clear()

    def OnChar(self, event):
        key = event.GetKeyCode()
        if key == wx.WXK_ESCAPE:
            self.btn_add.Clear()
            if self.editing:
                self._TextEnter(*self.editing)
        else:
            event.Skip()

    def OnEdit(self, event):
        if self.editing:
            self._TextEnter(*self.editing)
        item = self.checklist.GetFocusedItem()
        value = self.checklist.GetItemText(item)
        self.editing = (value, self.checklist.IsItemChecked(item))
        self.checklist.DeleteItem(item)
        self.btn_add.SetValue(value)
        self.btn_add.SetInsertionPointEnd()
        wx.CallAfter(self.btn_add.SetFocus)
        pass

    def OnRemoveAll(self, event):
        self.checklist.DeleteAllItems()

    def OnRemove(self, event):
        selected = self.checklist.GetSelectedItems()
        if not selected:
            return
        selected.sort(reverse=True)
        for item in selected:
            self.checklist.DeleteItem(item)

class EventFilter(wx.Panel):
    def __init__(self, parent):
        super(EventFilter, self).__init__(parent)

        sizer = wx.BoxSizer(wx.VERTICAL)

        self.checklist = UltimateChecklist(self, ID_QUICKFILTER_DEV,
                                           agwStyle=ULC_COUNTER_IN_HEADER |
                                           ULC.ULC_REPORT |
                                           ULC.ULC_NO_HIGHLIGHT |
                                           ULC.ULC_AUTO_CHECK_CHILD
                                           )
        self.checklist.SetColumns([''])
        self.checklist.SetColumnWidth(0, ULC.ULC_AUTOSIZE_FILL)

        sizer.Add(self.checklist, 1, wx.EXPAND)

        self.SetSizerAndFit(sizer)


