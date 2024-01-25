# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from wx.lib.agw import aui

from .dialogs import MessageDialog
from .. import ids
from .. import logger
from ..atlevents import NBPageChanged, NBPageUnchanged
from .. import gui
from .loglistctrl import DropTarget
from ..help_ids import help_ids


# TODO: make MAX_LEN configurable (respecting os max length)
MAX_LEN = 50000  # Maximale Anzahl Zeichen die angezeigt werden können/sollen


class LogCtrl(wx.TextCtrl):
    @logger.log_it
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=ids.ID_LOGCTRL,
            style=wx.TE_MULTILINE
            | wx.TE_READONLY
            | wx.TE_NOHIDESEL
            | wx.TE_DONTWRAP
            | wx.TE_RICH2,
            name='Logbook'
        )
        # self.SetHelpText(help_ids['Ereignisspeicher'])
        gui.logctrl = self
        self.dirty = False
        self.saved = True
        self.parent = parent
        self.config = wx.GetApp().get_config()
        self.SetDropTarget(DropTarget())
        # mb: wx.MenuBar = self.GetTopLevelParent().GetMenuBar()
        # mb.Bind(wx.EVT_MENU, self.on_clear, id=ids.ID_CLEAR_LOG)
        # mb.Bind(wx.EVT_MENU, self.on_save_log, id=ids.ID_SAVE_LOG)
        # mb.Bind(wx.EVT_MENU, self.on_save_log_as, id=ids.ID_SAVE_LOG_AS)
        # self.Bind(wx.EVT_IDLE, self.on_idle)
        self.tb = self.FindWindowById(id=ids.ID_TB_LOGBOOK)
        self.tb.EnableTool(ids.ID_SAVE_LOG, False)
        self.tb.EnableTool(ids.ID_SAVE_LOG_AS, False)
        self.tb.Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)
        self.tb.Bind(wx.EVT_TOOL, self.on_save_log, id=ids.ID_SAVE_LOG)
        self.tb.Bind(wx.EVT_TOOL, self.on_save_log_as, id=ids.ID_SAVE_LOG_AS)
        wx.GetTopLevelParent(self).Bind(aui.EVT_AUINOTEBOOK_PAGE_CHANGED, self.on_notebook_changed)

    def on_notebook_changed(self, event):
        event.Skip()
        if event.EventObject.GetCurrentPage() is self:
            self.dirty = False
            self.QueueEvent(NBPageUnchanged(page=self, id=0))

    def append_text(self, txt):
        self.AppendText(txt)
        # with open(self.config.temp_logfile, 'ta') as fh:
        #     fh.write(txt)
        if not self.dirty:
            self.dirty = True
            self.tb.EnableTool(ids.ID_SAVE_LOG, True)
            self.tb.EnableTool(ids.ID_SAVE_LOG_AS, True)
            self.tb.Refresh()
            self.QueueEvent(NBPageChanged(page=self, id=0))

    def on_clear(self, event=None):
        if event:
            event.Skip()
        self.Clear()
        self.dirty = False
        self.set_tooltip('')
        self.config.last_logfile = ''
        self.tb.EnableTool(ids.ID_SAVE_LOG, False)
        self.tb.EnableTool(ids.ID_SAVE_LOG_AS, False)
        self.tb.Refresh()
        self.QueueEvent(NBPageUnchanged(page=self, id=0))
        # os.remove(self.config.temp_logfile)

    def on_idle(self, event):
        current_text = self.GetValue()
        txt_len = len(current_text)
        if txt_len >= MAX_LEN:
            # ältesten Text entfernen um Platz zu schaffen
            strt = max(0, txt_len - MAX_LEN)
            pos = current_text.find('\n', strt)
            if pos == -1:
                temp_text = current_text[strt + 1:]
            else:
                temp_text = current_text[pos + 1:]
            self.ChangeValue(temp_text)
            self.Refresh()
        event.Skip()

    def save(self, fname):
        with open(fname, 'w') as fh:
            fh.write(self.GetValue())
        self.dirty = False
        self.saved = True
        self.set_tooltip(fname)
        self.config.last_logfile = fname
        # self.tb.EnableTool(ids.ID_SAVE_LOG, True)
        self.tb.Refresh()
        self.QueueEvent(NBPageUnchanged(page=self, id=0))
        # os.remove(self.config.temp_logfile)

    @logger.log_it
    def on_save_log(self, event):
        event.Skip()
        pth = self.config.last_logfile
        if pth:
            wx.CallAfter(self.save, pth)
        else:
            wx.CallAfter(self.save_as)

    @logger.log_it
    def on_save_log_as(self, event):
        event.Skip()
        wx.CallAfter(self.save_as)

    def save_as(self):
        dlg = wx.FileDialog(
            parent=None,
            message='Ereignisspeicher speichern',
            defaultDir=self.config.last_path,
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )
        rc = dlg.ShowModal()
        pth = dlg.GetPath()
        self.config.last_path = dlg.GetDirectory()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return
        wx.CallAfter(self.save, pth)

    def set_tooltip(self, fname):
        self.parent.SetPageTooltip(
            page_idx=self.parent.GetPageIndex(self),
            tooltip=f'{fname}'
        )

    def on_close(self):
        if self.saved:
            return wx.ID_OK
        dlg = MessageDialog(
            parent=self,
            message='Der empfangene Ereignisspeicher wurde noch nicht '
                    'gesichert.\nJetzt speichern?',
            style=wx.DEFAULT_DIALOG_STYLE
            | wx.YES_NO
            | wx.YES_DEFAULT
            | wx.CANCEL
        )
        rc = dlg.ShowModal()
        if rc == wx.ID_YES:
            self.save_as()
        # if os.path.exists(self.config.temp_logfile):
        #     os.remove(self.config.temp_logfile)
        return rc
