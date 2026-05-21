# -*- coding: utf-8 -*-
#
# Einfacher, eigener Suchdialog als Ersatz für wx.FindReplaceDialog,
# damit Position/Größe zuverlässig beeinflussbar/persistierbar sind.

import wx


class SearchDialog(wx.Dialog):
    """Eigener Suchen-Dialog, der kompatible wx.Find*-Events postet.

    Erwartet ein `wx.FindReplaceData`-ähnliches Objekt (z. B. MainFrame.SearchData)
    in `search_data`. Der Dialog liest/schreibt Find-String und Flags darin
    und postet bei Interaktion `wx.EVT_FIND`, `wx.EVT_FIND_NEXT`, `wx.EVT_FIND_CLOSE`.
    """

    def __init__(self, parent, search_data: wx.FindReplaceData, title: str = "Suchen"):
        super().__init__(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self._search_data = search_data

        self.SetName('SearchDialog')

        pnl = wx.Panel(self)

        lbl = wx.StaticText(pnl, label="Suchtext:")
        self.txt = wx.TextCtrl(pnl, value=search_data.GetFindString() or "", style=wx.TE_PROCESS_ENTER)
        self.txt.SetMinSize(wx.Size(220, -1))

        self.chk_matchcase = wx.CheckBox(pnl, label="Groß-/Kleinschreibung beachten")
        self.chk_wholeword = wx.CheckBox(pnl, label="Ganzes Wort")
        # self.chk_down = wx.CheckBox(pnl, label="Richtung: vorwärts (F3)")

        # Flags übernehmen
        flags = int(search_data.GetFlags() or 0)
        self.chk_matchcase.SetValue(bool(flags & wx.FR_MATCHCASE))
        self.chk_wholeword.SetValue(bool(flags & wx.FR_WHOLEWORD))
        # Standard: FR_DOWN ist gesetzt → vorwärts suchen
        # self.chk_down.SetValue(bool(flags & wx.FR_DOWN) or not flags)

        btn_find = wx.Button(pnl, wx.ID_FIND, "Weitersuchen (F3)")
        btn_find_prev = wx.Button(pnl, wx.ID_BACKWARD, "Rückwärts suchen (Shift-F3)")
        btn_close = wx.Button(pnl, wx.ID_CLOSE, "Schließen")

        # Layout
        g = wx.FlexGridSizer(0, 2, 8, 8)
        g.AddGrowableCol(1, 1)
        g.Add(lbl, 0, wx.ALIGN_CENTER_VERTICAL)
        g.Add(self.txt, 1, wx.EXPAND)
        g.Add((1, 1))
        g.Add(self.chk_matchcase)
        g.Add((1, 1))
        g.Add(self.chk_wholeword)
        # g.Add((1, 1))
        # g.Add(self.chk_down)

        h = wx.BoxSizer(wx.HORIZONTAL)
        h.Add(btn_find, 0, wx.RIGHT, 8)
        h.Add(btn_find_prev, 0, wx.RIGHT, 8)
        h.AddStretchSpacer(1)
        h.Add(btn_close, 0)

        s = wx.BoxSizer(wx.VERTICAL)
        s.Add(g, 0, wx.ALL | wx.EXPAND, 10)
        s.Add(h, 0, wx.ALL | wx.EXPAND, 10)
        pnl.SetSizer(s)

        tops = wx.BoxSizer(wx.VERTICAL)
        tops.Add(pnl, 1, wx.EXPAND)
        self.SetSizerAndFit(tops)
        self.Layout()

        # Events
        self.Bind(wx.EVT_BUTTON, self._on_find_next, btn_find)
        self.Bind(wx.EVT_BUTTON, self._on_find_prev, btn_find_prev)
        self.Bind(wx.EVT_BUTTON, self._on_close, btn_close)
        self.Bind(wx.EVT_CLOSE, self._on_close)
        self.Bind(wx.EVT_CHAR_HOOK, self._on_char_hook)
        self.txt.Bind(wx.EVT_TEXT_ENTER, self._on_find_next)

    # Kompatibel zur AGW FindReplaceHandler-Nutzung
    def GetData(self) -> wx.FindReplaceData:
        return self._search_data

    # Hilfen
    def _collect_flags(self, forward: bool = True) -> int:
        flags = 0
        if self.chk_matchcase.GetValue():
            flags |= wx.FR_MATCHCASE
        if self.chk_wholeword.GetValue():
            flags |= wx.FR_WHOLEWORD
        if forward:
            flags |= wx.FR_DOWN
        return flags

    def _update_data(self, forward: bool = True):
        txt = self.txt.GetValue() or ""
        flags = self._collect_flags(forward)
        self._search_data.SetFindString(txt)
        self._search_data.SetFlags(flags)

    def _post_find_event(self, evt_type, forward: bool):
        self._update_data(forward)
        evt = wx.FindDialogEvent(evt_type)
        evt.SetEventObject(self)  # wichtig für on_search_dlg_close etc.
        wx.PostEvent(self.GetParent(), evt)

    # Button-Handler
    def _on_find_next(self, _):
        self._post_find_event(wx.wxEVT_FIND_NEXT, True)

    def _on_find_prev(self, _):
        self._post_find_event(wx.wxEVT_FIND, False)  # bestehende Logik invertiert in MainFrame

    def _on_char_hook(self, evt):
        if evt.GetKeyCode() == wx.WXK_ESCAPE:
            self._on_close(evt)
            return
        if evt.GetKeyCode() == wx.WXK_F3:
            if evt.ShiftDown():
                self._on_find_prev(evt)
            else:
                self._on_find_next(evt)
            return
        evt.Skip()

    def _on_close(self, _):
        # EVT_FIND_CLOSE kompatibel posten, MainFrame räumt danach auf
        evt = wx.FindDialogEvent(wx.wxEVT_FIND_CLOSE)
        evt.SetEventObject(self)
        wx.PostEvent(self.GetParent(), evt)
