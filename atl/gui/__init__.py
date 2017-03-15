# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging
import atexit

from wx.lib.agw import aui
from .loglist import Loglist
from .mainbook import Mainbook
from .logctrl import LogCtrl
from .toolbar import create_debug_pane, create_device_pane

logger = logging.getLogger("atl.gui")


class CreateGui(object):
    def create_gui(self):
        logger.debug("create_gui")

        self.aui_mgr = aui_mgr = aui.AuiManager_DCP(
            agwFlags=(
                aui.AUI_MGR_ALLOW_FLOATING
                | aui.AUI_MGR_ALLOW_ACTIVE_PANE
                | aui.AUI_MGR_AUTONB_NO_CAPTION
            )
        )
        aui_mgr.SetManagedWindow(self)
        atexit.register(aui_mgr.UnInit)

        self.logctrl = LogCtrl(self, self.logbook)
        pane_info = (
            aui.AuiPaneInfo()
            .Caption('Ereignisspeicher')
            .Name('EreignisspeicherPane')
            .CaptionVisible(True)
            .Floatable(False)
            .Center()
        )
        self.logbook_pane = self.aui_mgr.AddPane(
            window=self.logctrl,
            arg1=pane_info,
        )
        # aui_mgr.Update()

        # def create_loglist_pane():
        #     loglist = Loglist(self)
        #     self.aui_mgr.AddPane(
        #         window=loglist,
        #         arg1=aui.AuiPaneInfo()
        #             .Caption('Ereignisliste')
        #             .Name('EreignislistePane')
        #             .CaptionVisible(True)
        #             .Floatable(True)
        #             #.NotebookControl(0)
        #             # .CenterPane()
        #         ,
        #         target=self.lb
        #     )
        #     self.aui_mgr.Update()

        self.tb_debug = create_debug_pane(self, aui_mgr)
        self.tb_device = create_device_pane(self, aui_mgr)

        aui_mgr.Update()

