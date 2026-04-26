# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import copy
import getpass
import logging

import wx

from .dlg_loglist_columns import ColumnsDialog




class PdfMetaDialog(wx.Dialog):
    """Dialog zur Eingabe von PDF-Metadaten und Spaltenauswahl vor dem PDF-Export."""

    def __init__(self, parent, loglist_ctrl, title='', subject='', author='', device_key='', hidden_map=None, ui_widths=None):
        super().__init__(
            parent, wx.ID_ANY, 'PDF-Export',
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        self._log = logging.getLogger('ATLogger.PdfMetaDialog')
        self._device_key = device_key
        self._loglist_ctrl = loglist_ctrl
        # Eigene Kopie der Spalten – wird nur für den PDF-Export verwendet
        self.pdf_columns = copy.deepcopy(loglist_ctrl.columns)
        # Aktuelle UI-Breiten in die Kopie übertragen (vor gespeicherter Reihenfolge)
        if ui_widths and isinstance(ui_widths, dict):
            for col in self.pdf_columns:
                name = getattr(col, 'name', None)
                if name and name in ui_widths:
                    col.width = ui_widths[name]
        # Gespeicherte Reihenfolge und Hidden-Flags aus Config anwenden
        if hidden_map and isinstance(hidden_map, list):
            # Neue geordnete Liste: [{name, hidden}, ...]
            name_to_col = {getattr(c, 'name', ''): c for c in self.pdf_columns}
            ordered = []
            for entry in hidden_map:
                name = entry.get('name', '') if isinstance(entry, dict) else ''
                if name and name in name_to_col:
                    col = name_to_col.pop(name)
                    col.hidden = entry.get('hidden', False)
                    if 'width' in entry and entry['width'] is not None:
                        col.width = entry['width']
                    ordered.append(col)
            # Spalten die neu hinzugekommen sind (nicht in gespeicherter Reihenfolge) anhängen
            ordered.extend(name_to_col.values())
            self.pdf_columns = ordered
        elif hidden_map and isinstance(hidden_map, dict):
            # Rückwärtskompatibilität: altes Format {name: hidden}
            for col in self.pdf_columns:
                name = getattr(col, 'name', None)
                if name and name in hidden_map:
                    col.hidden = hidden_map[name]

        # --- Felder ---
        lbl_title   = wx.StaticText(self, label='Titel (Kopfzeile Mitte):')
        lbl_subject = wx.StaticText(self, label='Betreff (Fußzeile Mitte):')
        lbl_author  = wx.StaticText(self, label='Ersteller:')

        self.txt_title   = wx.TextCtrl(self, value=title,   size=(320, -1))
        self.txt_subject = wx.TextCtrl(self, value=subject, size=(320, -1))
        self.txt_author  = wx.TextCtrl(self, value=author,  size=(320, -1))

        btn_columns = wx.Button(self, label='Spalten für PDF-Export...')
        btn_ok      = wx.Button(self, id=wx.ID_OK,     label='&OK')
        btn_cancel  = wx.Button(self, id=wx.ID_CANCEL, label='&Abbrechen')

        # --- Layout ---
        fgs = wx.FlexGridSizer(rows=3, cols=2, vgap=8, hgap=8)
        fgs.AddGrowableCol(1, 1)
        fgs.Add(lbl_title,   0, wx.ALIGN_CENTER_VERTICAL)
        fgs.Add(self.txt_title,   1, wx.EXPAND)
        fgs.Add(lbl_subject, 0, wx.ALIGN_CENTER_VERTICAL)
        fgs.Add(self.txt_subject, 1, wx.EXPAND)
        fgs.Add(lbl_author,  0, wx.ALIGN_CENTER_VERTICAL)
        fgs.Add(self.txt_author,  1, wx.EXPAND)

        szr_btn = wx.BoxSizer(wx.HORIZONTAL)
        szr_btn.Add(btn_columns, 0, wx.RIGHT, 10)
        szr_btn.AddStretchSpacer()
        szr_btn.Add(btn_cancel, 0, wx.RIGHT, 5)
        szr_btn.Add(btn_ok, 0)

        szr_main = wx.BoxSizer(wx.VERTICAL)
        szr_main.Add(fgs, 0, wx.EXPAND | wx.ALL, 15)
        szr_main.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        szr_main.Add(szr_btn, 0, wx.EXPAND | wx.ALL, 10)

        self.SetSizerAndFit(szr_main)
        self.SetMinSize((420, -1))
        self.CenterOnParent()

        btn_columns.Bind(wx.EVT_BUTTON, self._on_columns)
        btn_ok.Bind(wx.EVT_BUTTON, self._on_ok)

    def _on_columns(self, event):
        # ColumnsDialog braucht ein echtes wx.Window als parent.
        # Wir tauschen temporär die columns des echten Ctrl gegen unsere Kopie aus,
        # öffnen den Dialog, und stellen danach die Originalspalten wieder her.
        real_ctrl = self._loglist_ctrl
        original_columns = real_ctrl.columns
        real_ctrl.columns = self.pdf_columns
        try:
            pdf_label = 'Spalten für PDF-Ausgabe\n(Anlagentyp: %s)' % (self._device_key or '')
            dlg = ColumnsDialog(real_ctrl, label_text=pdf_label)
            if dlg.ShowModal() == wx.ID_OK:
                self.pdf_columns = dlg.get_column_defs()
            dlg.Destroy()
        finally:
            real_ctrl.columns = original_columns

    def _on_ok(self, event):
        self.EndModal(wx.ID_OK)

    @property
    def meta_title(self):
        return self.txt_title.GetValue().strip()

    @property
    def meta_subject(self):
        return self.txt_subject.GetValue().strip()

    @property
    def meta_author(self):
        return self.txt_author.GetValue().strip()


def get_default_author():
    """Gibt den aktuellen Windows-Benutzernamen zurück."""
    try:
        return getpass.getuser()
    except Exception:
        return ''
