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
            # | wx.TE_READONLY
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

        # Paste support from clipboard (Ctrl+V and context menu)
        self.Bind(wx.EVT_CHAR_HOOK, self.on_char_hook)
        self.Bind(wx.EVT_CONTEXT_MENU, self.on_context_menu)
        # Block manual typing while keeping the control editable (no TE_READONLY),
        # so that context menu items remain enabled.
        self.Bind(wx.EVT_CHAR, self.on_char)
        self.Bind(wx.EVT_LEFT_DOWN, self.on_left_down)
        self.Bind(wx.EVT_LEFT_UP, self.on_left_up)
        self.Bind(wx.EVT_MOTION, self.on_mouse_motion)
        # Ensure the caret stays hidden (Windows specific) unless text is selected.
        self._hide_caret_if_no_selection()
        self.Bind(wx.EVT_SET_FOCUS, self._rehide_caret)

    def on_notebook_changed(self, event):
        event.Skip()
        if event.EventObject.GetCurrentPage() is self:
            self.dirty = False
            self.mark_page_unchanged()

    def append_text(self, txt):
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
        with open(fname, 'w', encoding='utf-8') as fh:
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

    # ---------- Clipboard paste support ----------
    def _clipboard_has_text(self) -> bool:
        data = wx.TextDataObject()
        if not wx.TheClipboard.Open():
            return False
        try:
            has = wx.TheClipboard.IsSupported(wx.DataFormat(wx.DF_TEXT)) and wx.TheClipboard.GetData(data)
            return bool(has and data.GetText())
        finally:
            wx.TheClipboard.Close()

    def paste_from_clipboard(self):
        data = wx.TextDataObject()
        if not wx.TheClipboard.Open():
            return
        try:
            if not (wx.TheClipboard.IsSupported(wx.DataFormat(wx.DF_TEXT)) and wx.TheClipboard.GetData(data)):
                return
            text = data.GetText() or ''
        finally:
            wx.TheClipboard.Close()

        # Treat like a freshly opened log file: append content and dispatch to queues
        self.AppendText(text)
        # Dispatch pasted data to processing queue as list-of-lines
        lines = text.splitlines(True)
        # Send to serial/parser queue
        q = getattr(self, 'serial_queue', None)
        if q:
            try:
                q.put_nowait(lines)
            except Exception:
                pass
        self.dirty = True
        self.saved = False
        self.tb.EnableTool(ids.ID_SAVE_LOG, True)
        self.tb.EnableTool(ids.ID_SAVE_LOG_AS, True)
        self.tb.Refresh()
        self.mark_page_changed()

    def on_char_hook(self, event: wx.KeyEvent):
        # Handle Ctrl+V for paste while control is read-only
        if event.ControlDown() and event.GetKeyCode() in (ord('V'), ord('v')):
            self.paste_from_clipboard()
            return  # do not propagate
        event.Skip()

    def on_context_menu(self, event: wx.ContextMenuEvent):
        menu = wx.Menu()
        paste_item = menu.Append(wx.ID_PASTE, 'Einfügen')
        paste_item.Enable(True)
        # menu.Enable(wx.ID_PASTE, True) # self._clipboard_has_text())

        def _on_paste(_evt):
            self.paste_from_clipboard()

        self.Bind(wx.EVT_MENU, _on_paste, paste_item)
        self.PopupMenu(menu)
        menu.Destroy()

    # ----- Input suppression & caret handling (no TE_READONLY) -----
    def _rehide_caret(self, _evt=None):
        if _evt is not None:
            _evt.Skip()
        wx.CallAfter(self._hide_caret_if_no_selection)

    def _has_selection(self) -> bool:
        try:
            start, end = self.GetSelection()
            return start != end
        except Exception:
            return False

    def _hide_caret_if_no_selection(self):
        if self._has_selection():
            return
        try:
            self.HideNativeCaret()
        except Exception:
            pass

    def _refresh_selection(self):
        try:
            self.Refresh()
        except Exception:
            pass
        self._hide_caret_if_no_selection()

    def on_left_down(self, event: wx.MouseEvent):
        event.Skip()

    def on_left_up(self, event: wx.MouseEvent):
        event.Skip()
        wx.CallAfter(self._refresh_selection)

    def on_mouse_motion(self, event: wx.MouseEvent):
        event.Skip()
        if event.Dragging() and event.LeftIsDown():
            wx.CallAfter(self._refresh_selection)

    def on_char(self, event: wx.KeyEvent):
        """Suppress any text-editing keys while allowing navigation and our custom paste.

        We avoid wx.TE_READONLY to keep the context menu enabled, but still prevent
        user edits by swallowing character input here. Navigation keys continue to work.
        """
        key = event.GetKeyCode()
        ctrl = event.ControlDown()
        alt = event.AltDown()
        # Handle single-line view scrolling with cursor up/down explicitly,
        # independent of the (hidden) caret position.
        if key == wx.WXK_UP:
            try:
                # Scroll the visible area up by one text line without moving the caret
                self.ScrollLines(-1)
            except Exception:
                pass
            return
        if key == wx.WXK_DOWN:
            try:
                # Scroll the visible area down by one text line without moving the caret
                self.ScrollLines(1)
            except Exception:
                pass
            return

        # Allow navigation keys and modifiers only
        NAV_KEYS = {
            wx.WXK_LEFT, wx.WXK_RIGHT, wx.WXK_UP, wx.WXK_DOWN,
            wx.WXK_HOME, wx.WXK_END, wx.WXK_PAGEUP, wx.WXK_PAGEDOWN,
            wx.WXK_F3, wx.WXK_F5, wx.WXK_F7, wx.WXK_F8, wx.WXK_F9, wx.WXK_F10, wx.WXK_F11, wx.WXK_F12,
            wx.WXK_ESCAPE
        }

        # Allow common Ctrl shortcuts except paste (handled in on_char_hook)
        if ctrl and not alt:
            if key in (ord('C'), ord('c'), ord('A'), ord('a'), ord('F'), ord('f'), ord('H'), ord('h')):
                event.Skip()
                return
            if key in (ord('V'), ord('v')):
                # Paste is handled by on_char_hook; swallow here to avoid default paste
                return

        if key in NAV_KEYS:
            event.Skip()
            return

        # Swallow Backspace/Delete/Return/Tab and any printable chars to block editing
        if key in (wx.WXK_BACK, wx.WXK_DELETE, wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER, wx.WXK_TAB):
            return

        # If it looks like a printable character, swallow it
        uni = chr(key) if 0 <= key <= 0x10FFFF else ''
        if uni and not ctrl and not alt and not uni.isspace():
            return

        # Fallback: do not allow by default
        return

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
