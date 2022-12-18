# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2023 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2023 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from typing import List

import wx
from wx.lib.agw import ultimatelistctrl as ulc

from .ObjectListView2 import ColumnDefn


ALIGN_ULC = [ulc.ULC_FORMAT_LEFT, ulc.ULC_FORMAT_CENTER, ulc.ULC_FORMAT_RIGHT]
ALIGN_TXT = ['linksbündig', 'zentriert', 'rechtsbündig']
ALIGN_OLV = ['left', 'center', 'right']


class ColumnsDialog(wx.Dialog):
    """ Auswahl und Reihenfolge der anzuzeigenden Spalten. """
    def __init__(self, parent, wxid=wx.ID_ANY, title='Spaltenauswahl', name='ColumnsDialog'):
        super().__init__(parent, wxid, title, name=name,  style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)

        self.parent = parent
        self.drag_idx = None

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

        for idx in range(len(parent.columns)):
            c_defn: ColumnDefn = parent.columns[idx]
            column: ulc.UltimateListItem = parent.GetColumn(c_defn.list_column_index)
            c_defn.width = column.GetWidth()
            c_defn.hidden = column.IsShown()
            self.insert_item(idx=idx, column_defn=c_defn)

        self.cList.SetColumnWidth(0, ulc.ULC_AUTOSIZE)
        self.cList.SetColumnWidth(1, ulc.ULC_AUTOSIZE)
        self.cList.SetColumnWidth(2, ulc.ULC_AUTOSIZE_FILL)
        self.cList.SetColumnWidth(3, ulc.ULC_AUTOSIZE)

        btn_cancel = wx.Button(self, id=wx.ID_CANCEL, label="&Abbrechen")
        btn_ok = wx.Button(self, id=wx.ID_OK, label="&OK")
        label = wx.StaticText(
            self,
            wx.ID_ANY,
            'Spalten bearbeiten für Anlagentyp:\n%s' %
            wx.GetApp().GetTopWindow().devices.current,
            style=wx.ALIGN_CENTER
        )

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

    def insert_item(self, idx: int, column_defn: ColumnDefn):
        item = ulc.UltimateListItem()
        item.SetMask(ulc.ULC_MASK_KIND | ulc.ULC_MASK_CHECK | ulc.ULC_MASK_DATA | ulc.ULC_MASK_TOOLTIP)
        item.SetToolTip("Die Reihenfolge kann per Dran'n'Drop geändert werden.")
        item.SetId(idx)
        item.SetColumn(0)
        item.SetKind(1)
        item.SetData(column_defn)
        item.Check(column_defn.hidden)
        self.cList.InsertItem(item)

        item.SetMask(ulc.ULC_MASK_TEXT | ulc.ULC_MASK_KIND)
        item.SetKind(0)
        item.SetColumn(1)
        item.SetText(column_defn.name)
        self.cList.SetItem(item)

        item.SetMask(ulc.ULC_MASK_WINDOW)
        item.SetColumn(2)
        text_ctrl = wx.TextCtrl(self.cList, value=column_defn.title)
        item.SetWindow(text_ctrl, True)
        self.cList.SetItem(item)

        item.SetMask(ulc.ULC_MASK_WINDOW)
        item.SetColumn(3)
        choice_ctrl = wx.Choice(self.cList, wx.ID_ANY, choices=ALIGN_TXT)
        choice_ctrl.SetSelection(ALIGN_OLV.index(column_defn.align))
        item.SetWindow(choice_ctrl, False)
        self.cList.SetItem(item)

    def on_begin_drag(self, event):
        idx = event.GetIndex()
        self.drag_idx = idx

    def on_drag_end(self, event):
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
        olv_columns: List[ColumnDefn] = []
        for list_col_idx in range(self.cList.GetItemCount()):
            item = self.cList.GetItem(list_col_idx, 0)
            column_def: ColumnDefn = item.GetData()
            column_def.list_column_index = list_col_idx
            column_def.hidden = not item.IsChecked()

            item = self.cList.GetItem(list_col_idx, 2)
            column_def.title = item.GetWindow().GetValue()

            item = self.cList.GetItem(list_col_idx, 3)
            column_def.align = ALIGN_OLV[item.GetWindow().GetSelection()]

            olv_columns.append(column_def)
        return olv_columns
