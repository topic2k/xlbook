# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from wx.lib.agw import aui

from .applogctrl import AppLogCtrl
from .logctrl import LogCtrl
from .loglist import LoglistPanel
from .. import logger
from ..atlevents import EVT_NB_PAGE_CHANGED, EVT_NB_PAGE_UNCHANGED
from.xlgrid import BookCtrl


def create_notebook(parent, aui_mgr, config):
    pane_info = (
        aui.AuiPaneInfo()
            .Caption('Notebook')
            .Name('Notebook')
            .CaptionVisible(False)
            .Floatable(False)
            .Center()
    )
    notebook = Mainbook(parent, config)
    aui_mgr.AddPane(
        window=notebook,
        arg1=pane_info,
    )


class Mainbook(aui.AuiNotebook):
    @logger.log_it
    def __init__(self, parent, config):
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
        self.toplevel = parent.GetTopLevelParent()
        self.toplevel.Bind(EVT_NB_PAGE_CHANGED, self.on_page_changed)
        self.toplevel.Bind(EVT_NB_PAGE_UNCHANGED, self.on_page_unchanged)

        loglistpanel = LoglistPanel(self)
        self.loglist = loglistpanel.loglist
        self.AddPage(LogCtrl(self, config), 'Ereignisspeicher')
        self.AddPage(loglistpanel, 'Ereignisliste')
        self.AddPage(BookCtrl(self, config), 'Service')
        self.AddPage(AppLogCtrl(self), 'Programm-Meldungen')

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
