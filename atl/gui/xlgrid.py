# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import xlbook
import wx

from ..ids import ids
from ..  import logger


class BookCtrl(xlbook.Book):
    def __init__(self, parent):
        super().__init__(parent=parent, id=ids.ID_XLBOOK)
        self.toplevel = parent.GetTopLevelParent()
        self.toplevel.Bind(wx.EVT_TOOL, self.on_open, id=ids.ID_OPEN_SERVICE)
        self.toplevel.Bind(wx.EVT_TOOL, self.on_close, id=ids.ID_CLOSE_SERVICE)

    @logger.log_it
    def on_open(self, event):
        event.Skip()
        dlg = wx.FileDialog(
            parent=None,
            message='Wartungstabelle laden',
            style=wx.FD_FILE_MUST_EXIST | wx.FD_OPEN
        )
        rc = dlg.ShowModal()
        if rc != wx.ID_OK:
            return
        pth = dlg.GetPath()  # fname with path
        dlg.Destroy()
        wx.CallAfter(self.open, pth)

    @logger.log_it
    def open(self, fname):
        self.LoadBook(fname)

    @logger.log_it
    def on_close(self, event):
        event.Skip()
        self.CloseBook()
