# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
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
from ..images import get_bitmap


# TODO: make MAX_LEN configurable (respecting os max length)
MAX_LEN = 50000  # Maximale Anzahl Zeichen die angezeigt werden können/sollen

WILDCARD = (
    "Alle unterstützten Dateitypen|*.txt;*.log"
    "|Text-Datei (*.txt)|*.txt;*.TXT"
    "|Log-Datei (*.log)|*.log;*.LOG"
    "|Alle Dateien (*.*)|*.*"
)

WILDCARD_UNIFIED = (
    "Log-Datei (*.log)|*.log;*.LOG"
    "|Text-Datei (*.txt)|*.txt;*.TXT"
    "|Komma-getrennte Liste (*.csv)|*.csv;*.CSV"
    "|Tab-getrennte Liste (*.tsv)|*.tsv;*.TSV"
    "|Excel 2007-2019 (*.xlsx)|*.xlsx;*.XLSX"
    "|ODF-Tabellendokument (*.ods)|*.ods;*.ODS"
)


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
        aui_mgr = aui.GetManager(parent)
        gui.logctrl = self
        self.dirty = False
        self.saved = True
        self.parent = parent
        self.config = wx.GetApp().get_config()
        self.SetDropTarget(DropTarget())
        mb: wx.MenuBar = self.GetTopLevelParent().GetMenuBar()
        # mb.Bind(wx.EVT_MENU, self.on_clear, id=ids.ID_CLEAR_LOG)
        # mb.Bind(wx.EVT_MENU, self.on_save, id=ids.ID_SAVE_LOG)
        mb.Bind(wx.EVT_MENU, self.on_save_as, id=ids.ID_SAVE_LOG_AS)
        # self.Bind(wx.EVT_IDLE, self.on_idle)
        self.tb = self.FindWindowById(id=ids.ID_TB_LOGBOOK)
        self.tb.EnableTool(ids.ID_SAVE_LOG, False)
        self.tb.EnableTool(ids.ID_SAVE_LOG_AS, False)
        self.tb.Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)
        self.tb.Bind(wx.EVT_TOOL, self.on_save, id=ids.ID_SAVE_LOG)
        # self.tb.Bind(wx.EVT_TOOL, self.on_save_as, id=ids.ID_SAVE_LOG_AS)
        aui_mgr.Bind(aui.EVT_AUITOOLBAR_TOOL_DROPDOWN, self.on_save_as_dropdown, ids.ID_SAVE_LOG_AS)
        wx.GetTopLevelParent(self).Bind(aui.EVT_AUINOTEBOOK_PAGE_CHANGED, self.on_notebook_changed)

    def on_notebook_changed(self, event):
        event.Skip()
        if event.EventObject.GetCurrentPage() is self:
            self.dirty = False
            self.mark_page_unchanged()

    def append_text(self, txt):
        # Ensure each appended entry ends with a newline so that
        # the Ereignisspeicher shows separate lines instead of
        # concatenating everything in a single line.
        if not txt.endswith("\n"):
            txt = txt + "\n"
        self.AppendText(txt)
        if not self.dirty:
            self.dirty = True
            self.tb.EnableTool(ids.ID_SAVE_LOG, True)
            self.tb.EnableTool(ids.ID_SAVE_LOG_AS, True)
            self.tb.Refresh()
            self.mark_page_changed()

    def mark_page_changed(self):
        self.QueueEvent(NBPageChanged(page=self, id=0))

    def mark_page_unchanged(self):
        self.QueueEvent(NBPageUnchanged(page=self, id=0))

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
        self.mark_page_unchanged()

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

    def on_save_as_dropdown(self, evt):
        if evt.IsDropDownClicked():
            self.new_sheet_dropdown(evt.GetEventObject())
        else:
            wx.CallAfter(self.save_as_unified)
        evt.Skip()

    def new_sheet_dropdown(self, tb_logbok):
        art_provider = tb_logbok.GetArtProvider()

        tb_popup = aui.AuiToolBar(self, wx.ID_ANY, agwStyle=aui.AUI_TB_OVERFLOW)
        tb_popup.SetName('Log_SaveAs_Popup')
        tb_popup.Hide()

        bmp = get_bitmap('document_save_as.png')
        menu_popup = [
            tb_popup.AddSimpleTool(
                tool_id=ids.ID_SAVE_LOG_AS,
                label='Ereignisspeicher (*.txt | *.log)',
                bitmap=bmp,
                # short_help_string='Den reinen empfangenen Text speichern.',
                kind=aui.ITEM_NORMAL
            ),
            tb_popup.AddSimpleTool(
                tool_id=ids.ID_SAVE_LOGLIST_AS,
                label='Ereignisliste (*.csv | *.tsv | *.xlsx | *.ods)',
                bitmap=bmp,
                # short_help_string='Als formatierten Text speichern.',
                kind=aui.ITEM_NORMAL
            ),
        ]

        rc = art_provider.ShowDropDown(tb_logbok, menu_popup)
        wx.CallAfter(self.do_after_save_as_popup, rc)

    def do_after_save_as_popup(self, popup_rc):
        match popup_rc:
            case ids.ID_SAVE_LOG_AS:
                wx.CallAfter(self.save_as)
            case ids.ID_SAVE_LOGLIST_AS:
                wx.CallAfter(self.FindWindowById(ids.ID_LOGLIST).save_as)

    def save(self, fname):
        with open(fname, 'w') as fh:
            fh.write(self.GetValue())
        self.dirty = False
        self.saved = True
        self.set_tooltip(fname)
        self.config.last_logfile = fname
        self.tb.Refresh()
        self.mark_page_unchanged()

    @logger.log_it
    def on_save(self, event):
        event.Skip()
        pth = self.config.last_logfile
        if pth:
            wx.CallAfter(self.save, pth)
        else:
            wx.CallAfter(self.save_as)

    @logger.log_it
    def on_save_as(self, event):
        event.Skip()
        wx.CallAfter(self.save_as)

    def save_as(self):
        dlg = wx.FileDialog(
            parent=None,
            message='Ereignisspeicher speichern',
            defaultDir=self.config.last_path,
            wildcard=WILDCARD,
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )
        rc = dlg.ShowModal()
        pth = dlg.GetPath()
        self.config.last_path = dlg.GetDirectory()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return
        wx.CallAfter(self.save, pth)

    def save_as_unified(self):
        """Speicherdialog mit allen Formaten: log/txt → Ereignisspeicher, csv/tsv/xlsx/ods → Ereignisliste."""
        exts = ['.log', '.txt', '.csv', '.tsv', '.xlsx', '.ods']
        dlg = wx.FileDialog(
            parent=None,
            message='Speichern als',
            defaultDir=self.config.last_path,
            wildcard=WILDCARD_UNIFIED,
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )
        rc = dlg.ShowModal()
        pth = dlg.GetPath()
        chosen_idx = dlg.GetFilterIndex()
        self.config.last_path = dlg.GetDirectory()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return
        chosen_ext = exts[chosen_idx]
        if not pth.lower().endswith(chosen_ext):
            pth += chosen_ext
        if chosen_idx <= 1:
            # log oder txt → Ereignisspeicher
            wx.CallAfter(self.save, pth)
        else:
            # csv/tsv/xlsx/ods → Ereignisliste exportieren
            loglist = self.FindWindowById(ids.ID_LOGLIST)
            header, rows = loglist._all_columns_data(loglist.filtered_data)
            wx.CallAfter(loglist._write_export, pth, chosen_idx - 2, header, rows)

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
        return rc
