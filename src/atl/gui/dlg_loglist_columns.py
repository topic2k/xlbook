# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from typing import List
import logging

import wx
from wx.lib.agw import ultimatelistctrl as ulc

from .columns import ATLColumn


ALIGN_ULC = [ulc.ULC_FORMAT_LEFT, ulc.ULC_FORMAT_CENTER, ulc.ULC_FORMAT_RIGHT]
ALIGN_TXT = ['linksbündig', 'zentriert', 'rechtsbündig']
ALIGN_OLV = ['left', 'center', 'right']


class ColumnsDialog(wx.Dialog):
    """ Auswahl und Reihenfolge der anzuzeigenden Spalten. """
    def __init__(self, parent, wxid=wx.ID_ANY, title='Spaltenauswahl', name='ColumnsDialog', label_text=None, read_header_widths=True):
        super().__init__(parent, wxid, title, name=name,  style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)

        self.parent = parent
        self._log = logging.getLogger('ATLogger.ColumnsDialog')
        self.drag_idx = None
        # Ob die aktuellen Spaltenbreiten aus dem Header des Parent-Controls
        # uebernommen werden sollen. Beim PDF-Export sollen die bereits in den
        # uebergebenen Spalten gesetzten (ggf. per Drag angepassten) Breiten
        # erhalten bleiben -> False.
        self._read_header_widths = read_header_widths

        # Layout
        self.cList = ulc.UltimateListCtrl(
            self,
            agwStyle=ulc.ULC_REPORT
            | ulc.ULC_HAS_VARIABLE_ROW_HEIGHT
            | ulc.ULC_AUTO_CHECK_CHILD
            | ulc.ULC_AUTO_CHECK_PARENT
            | ulc.ULC_AUTO_TOGGLE_CHILD
        )

        col_info = ulc.UltimateListItem()
        col_info.SetMask(ulc.ULC_MASK_KIND | ulc.ULC_MASK_ALIGN | ulc.ULC_MASK_TOOLTIP)
        col_info.SetKind(1)
        col_info.SetAlign(ulc.ULC_FORMAT_CENTER)
        col_info.SetToolTip("Die Reihenfolge kann per Dran'n'Drop geändert werden.")
        self.cList.InsertColumnInfo(-1, col_info)
        col_info.SetMask(ulc.ULC_MASK_TEXT | ulc.ULC_MASK_KIND | ulc.ULC_MASK_TOOLTIP)
        col_info.SetKind(0)
        col_info.SetText('Spalte')
        self.cList.InsertColumnInfo(-1, col_info)
        col_info.SetText('Spaltentitel')
        self.cList.InsertColumnInfo(-1, col_info)
        col_info.SetText('Ausrichtung')
        self.cList.InsertColumnInfo(-1, col_info)

        # Übernehme aktuelle Breiten für sichtbare Spalten und setze Hidden-Flag
        self._log.debug('ColumnsDialog init: %d columns incoming', len(parent.columns))
        # Sichtbare Spalten nach list_index sortieren → Position in dieser Liste = sichtbarer Index
        visible_sorted = sorted(
            [(midx, c) for midx, c in enumerate(parent.columns) if not getattr(c, 'hidden', False)],
            key=lambda t: getattr(t[1], 'list_index', 0)
        )
        vis_idx_map = {midx: vis_pos for vis_pos, (midx, _c) in enumerate(visible_sorted)}
        for idx, c_defn in enumerate(parent.columns):
            self._log.debug(' init[%d]: id=%s title=%s hidden=%s list_index=%s width=%s',
                            idx, getattr(c_defn,'id',None), getattr(c_defn,'title',None),
                            getattr(c_defn,'hidden',None), getattr(c_defn,'list_index',getattr(c_defn,'list_column_index',None)), getattr(c_defn,'width',None))
            # hidden wird direkt aus c_defn gelesen; list_index bestimmt nur die Reihenfolge
            if self._read_header_widths and not getattr(c_defn, 'hidden', False):
                # Sichtbare Spalte: Breite aus dem Header übernehmen
                # vis_idx_map liefert den korrekten sichtbaren Index (nicht list_index!)
                vis_pos = vis_idx_map.get(idx)
                if vis_pos is not None:
                    try:
                        column = parent.GetColumn(vis_pos)
                        c_defn.width = column.GetWidth()
                        self._log.debug('  visible: header width read: %s', c_defn.width)
                    except Exception:
                        pass
            self.insert_item(idx=idx, column_defn=c_defn)

        self.cList.SetColumnWidth(0, ulc.ULC_AUTOSIZE)
        self.cList.SetColumnWidth(1, ulc.ULC_AUTOSIZE)
        self.cList.SetColumnWidth(2, ulc.ULC_AUTOSIZE_FILL)
        self.cList.SetColumnWidth(3, ulc.ULC_AUTOSIZE)

        btn_cancel = wx.Button(self, id=wx.ID_CANCEL, label="&Abbrechen")
        btn_ok = wx.Button(self, id=wx.ID_OK, label="&OK")
        if label_text is None:
            label_text = 'Spalten bearbeiten für Anlagentyp:\n%s' % wx.GetApp().GetTopWindow().devices.current
        label = wx.StaticText(self, wx.ID_ANY, label_text, style=wx.ALIGN_CENTER)

        szr_main = wx.BoxSizer(wx.HORIZONTAL)
        szr_main.Add(self.cList, 1, wx.EXPAND | wx.ALL, 15)

        szr_stdbtn = wx.BoxSizer(wx.HORIZONTAL)
        szr_stdbtn.AddStretchSpacer()
        szr_stdbtn.Add(btn_cancel, 0, wx.ALL, 5)
        szr_stdbtn.Add(btn_ok, 0, wx.ALL, 5)

        szr_all = wx.BoxSizer(wx.VERTICAL)
        szr_all.Add(label, 0, wx.ALL | wx.ALIGN_CENTER, 15)
        szr_all.Add(szr_main, 1, wx.EXPAND)
        szr_all.Add(wx.StaticLine(self), 0, wx.EXPAND)
        szr_all.Add(szr_stdbtn, 0, wx.EXPAND)

        self.SetSizerAndFit(szr_all)
        self.SetSize((400, 500))
        self.CenterOnParent()

        # Bindings
        self.cList.Bind(ulc.EVT_LIST_BEGIN_DRAG, self.on_begin_drag)
        self.cList.Bind(ulc.EVT_LIST_END_DRAG, self.on_drag_end)

        # Header-Checkbox manuell setzen wenn der Dialog angezeigt wird (EVT_SHOW),
        # damit ULC vollständig initialisiert und gerendert ist.
        all_visible = all(not getattr(c, 'hidden', False) for c in parent.columns)
        self._all_visible = all_visible
        self.Bind(wx.EVT_SHOW, self._on_show)

    def _on_show(self, event):
        event.Skip()
        if event.IsShown():
            self.Unbind(wx.EVT_SHOW)
            self._set_header_checkbox(self._all_visible)

    def _set_header_checkbox(self, checked: bool):
        # ULC_AUTO_CHECK_PARENT setzt die Header-Checkbox nur bei Benutzerinteraktion.
        # Wir replizieren die Logik manuell und erzwingen ein Refresh des Header-Fensters.
        try:
            col_info = self.cList.GetColumn(0)
            if self.cList._mainWin.GetCheckedItemCount(0) == self.cList._mainWin.GetItemCount():
                col_info.Check(True)
            else:
                col_info.Check(False)
            self.cList.SetColumn(0, col_info)
            # Header-Fenster explizit neu zeichnen
            header_win = getattr(self.cList, '_headerWin', None)
            if header_win:
                header_win.Refresh()
            self.cList.Refresh()
        except Exception:
            pass

    def insert_item(self, idx: int, column_defn: ATLColumn):
        item = ulc.UltimateListItem()
        item.SetMask(ulc.ULC_MASK_KIND | ulc.ULC_MASK_CHECK | ulc.ULC_MASK_DATA | ulc.ULC_MASK_TOOLTIP)
        item.SetToolTip("Die Reihenfolge kann per Dran'n'Drop geändert werden.")
        item.SetId(idx)
        item.SetColumn(0)
        item.SetKind(1)
        item.SetData(column_defn)
        # Checkbox repräsentiert "sichtbar" -> checked = not hidden
        item.Check(not column_defn.hidden)
        logging.getLogger('ATLogger.ColumnsDialog').debug(' insert_item[%d]: id=%s checked=%s title=%s align=%s width=%s',
                                                          idx, column_defn.id, not column_defn.hidden, column_defn.title, column_defn.align, column_defn.width)
        self.cList.InsertItem(item)

        item.SetMask(ulc.ULC_MASK_TEXT | ulc.ULC_MASK_KIND)
        item.SetKind(0)
        item.SetColumn(1)
        item.SetText(column_defn.id)
        self.cList.SetItem(item)

        item.SetMask(ulc.ULC_MASK_WINDOW)
        item.SetColumn(2)
        text_ctrl = wx.TextCtrl(self.cList, value=column_defn.title)
        item.SetWindow(text_ctrl, True)
        self.cList.SetItem(item)

        item.SetMask(ulc.ULC_MASK_WINDOW)
        item.SetColumn(3)
        choice_ctrl = wx.Choice(self.cList, wx.ID_ANY, choices=ALIGN_TXT)
        try:
            choice_ctrl.SetSelection(ALIGN_OLV.index(column_defn.align))
        except ValueError:
            choice_ctrl.SetSelection(0)
        item.SetWindow(choice_ctrl, False)
        self.cList.SetItem(item)

    def on_begin_drag(self, event):
        idx = event.GetIndex()
        self.drag_idx = idx

    def on_drag_end(self, event):
        if self.drag_idx is None:
            return
        new_idx = event.GetIndex()
        if new_idx == self.drag_idx:
            return
        if self.drag_idx < new_idx:
            new_idx -= 1

        item = self.cList.GetItem(self.drag_idx, 0)
        data = item.GetData()
        # checked = item.IsChecked()
        # item = self.cList.GetItem(self.drag_idx, 2)
        # ctrl = item.GetWindow()
        # txt = ctrl.GetValue()
        # item = self.cList.GetItem(self.drag_idx, 3)
        # ctrl = item.GetWindow()
        # choice = ctrl.GetSelection()

        self.cList.Freeze()
        self.cList.DeleteItem(self.drag_idx)
        self.insert_item(new_idx, data)
        self.cList.Update()
        self.cList.Thaw()

    def get_column_defs(self):
        log = logging.getLogger('ATLogger.ColumnsDialog')
        olv_columns: List[ATLColumn] = []
        log.debug('get_column_defs: items=%d', self.cList.GetItemCount())
        for list_col_idx in range(self.cList.GetItemCount()):
            item = self.cList.GetItem(list_col_idx, 0)
            column_def: ATLColumn = item.GetData()
            # Master-Vorgabe: list_index entspricht der Listenposition (0..N-1)
            column_def.list_index = list_col_idx
            column_def.hidden = not item.IsChecked()

            item = self.cList.GetItem(list_col_idx, 2)
            column_def.title = item.GetWindow().GetValue()

            item = self.cList.GetItem(list_col_idx, 3)
            column_def.align = ALIGN_OLV[item.GetWindow().GetSelection()]
            log.debug(' get[%d]: id=%s checked=%s -> hidden=%s list_index=%s title=%s align=%s width=%s',
                      list_col_idx, column_def.id, not column_def.hidden, column_def.hidden,
                      column_def.list_index, column_def.title, column_def.align, column_def.width)
            olv_columns.append(column_def)
        log.debug('get_column_defs: result_count=%d', len(olv_columns))
        return olv_columns
