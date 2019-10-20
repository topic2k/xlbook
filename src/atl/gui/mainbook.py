# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from wx.lib.agw import aui

from .applogctrl import AppLogCtrl
from .logctrl import LogCtrl
from .loglistctrl import LoglistPanel
from .servicefilectrl import ServiceFileCtrl
from .. import logger
from ..atlevents import EVT_NB_PAGE_CHANGED, EVT_NB_PAGE_UNCHANGED


class UINotebook:
    def create_notebook(self):
        aui_mgr = wx.GetApp().GetTopWindow().aui_mgr
        persist_mgr = wx.GetApp().GetTopWindow().persist_mgr

        pane_info = (
            aui.AuiPaneInfo()
            .Caption('Notebook')
            .Name('Notebook')
            .CaptionVisible(False)
            .Floatable(False)
            .Center()
        )

        mainbook = Mainbook(self)
        aui_mgr.AddPane(
            window=mainbook,
            arg1=pane_info,
        )
        persist_mgr.RegisterAndRestore(mainbook)


class Mainbook(aui.AuiNotebook):
    @logger.log_it
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=wx.ID_ANY,
            agwStyle=aui.AUI_NB_TOP
            | aui.AUI_NB_TAB_SPLIT
            | aui.AUI_NB_TAB_MOVE
            | aui.AUI_NB_SMART_TABS
            | aui.AUI_NB_TAB_FLOAT,
            name='Mainbook'
        )

        self.AddPage(LogCtrl(self), 'Ereignisspeicher')
        self.AddPage(LoglistPanel(self), 'Ereignisliste')
        self.AddPage(ServiceFileCtrl(self), 'Service')
        self.AddPage(AppLogCtrl(self), 'Programm-Meldungen')

        self.Bind(EVT_NB_PAGE_CHANGED, self.on_page_changed)
        self.Bind(EVT_NB_PAGE_UNCHANGED, self.on_page_unchanged)

    def on_page_changed(self, event):
        event.Skip()
        page = event.page
        idx = self.GetPageIndex(page)
        label = self.GetPageText(idx)
        if label[-1] != '*':
            self.SetPageText(idx, f'{label} *')

    def on_page_unchanged(self, event):
        event.Skip()
        page = event.page
        idx = self.GetPageIndex(page)
        label = self.GetPageText(idx)
        if label[-1] == '*':
            self.SetPageText(idx, f'{label[:-2]}')
