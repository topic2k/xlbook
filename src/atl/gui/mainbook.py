# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import sys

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

        # "Komponenten"-Seite nur im Quellcode-Modus, nicht im frozen Build.
        if not getattr(sys, 'frozen', False):
            try:
                from .componentspage import ComponentsPage, MaintenanceAdminPage, MaintenancePage
                self.AddPage(ComponentsPage(self), 'Komponenten')
                self.AddPage(MaintenancePage(self), 'Wartung/Inspektion')
                self.AddPage(MaintenanceAdminPage(self), 'Wartung Admin')
            except Exception:
                logger.log.exception('ComponentsPage konnte nicht geladen werden')

        self.Bind(EVT_NB_PAGE_CHANGED, self.on_page_changed)
        self.Bind(EVT_NB_PAGE_UNCHANGED, self.on_page_unchanged)

    def ensure_all_pages_visible(self):
        """ Stellt sicher, dass alle in self._tabs registrierten Seiten auch in
        einem AuiTabCtrl sichtbar sind. Nach `LoadPerspective` (Persistenz) kann
        es vorkommen, dass neu hinzugefügte Seiten nicht im gespeicherten
        Layout enthalten sind und damit zwar in `_tabs` stehen, aber in keinem
        Tab-Ctrl angezeigt werden. Diese Methode fügt fehlende Seiten in den
        ersten verfügbaren AuiTabCtrl ein.
        """
        try:
            # Erstes Tab-Ctrl als Ziel ermitteln
            target_ctrl = None
            all_panes = self._mgr.GetAllPanes()
            for pane in all_panes:
                wnd = pane.window
                # TabFrame hat ein Attribut _tabs (AuiTabCtrl)
                inner = getattr(wnd, '_tabs', None)
                if inner is not None:
                    target_ctrl = inner
                    break
            if target_ctrl is None:
                return

            count = self._tabs.GetPageCount()
            for i in range(count):
                wnd = self._tabs.GetWindowFromIdx(i)
                ctrl, _ = self.FindTab(wnd)
                if ctrl is None:
                    page_info = self._tabs.GetPage(i)
                    target_ctrl.InsertPage(page_info.window, page_info,
                                           target_ctrl.GetPageCount())
                    target_ctrl.DoShowHide()
                    target_ctrl.Refresh()
            self.DoSizing()
        except Exception:
            logger.log.exception('ensure_all_pages_visible fehlgeschlagen')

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
