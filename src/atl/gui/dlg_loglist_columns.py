# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from wx.lib.agw import ultimatelistctrl as ulc


class ColumnsDialog(wx.Dialog):
    """ Auswahl und Reihenfolge der anzuzeigenden Spalten. """
    def __init__(self, parent, wxid=wx.ID_ANY, title='Spaltenauswahl', name='ColumnsDialog'):
        super().__init__(parent, wxid, title, name=name,  style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)

        self.parent = parent
        self.drag_idx = None
        self.alignLst = [ulc.ULC_FORMAT_LEFT, ulc.ULC_FORMAT_CENTER, ulc.ULC_FORMAT_RIGHT]
        self.alignTxt = ['linksbündig', 'zentriert', 'rechtsbündig']
        self.alignOlv = ['left', 'center', 'right']

        # Layout
        self.cList = ulc.UltimateListCtrl(
            self,
            agwStyle=ulc.ULC_REPORT | ulc.ULC_NO_HIGHLIGHT
            | ulc.ULC_HAS_VARIABLE_ROW_HEIGHT
            | ulc.ULC_EDIT_LABELS
            | ulc.ULC_AUTO_CHECK_CHILD
            | ulc.ULC_AUTO_CHECK_PARENT
            | ulc.ULC_AUTO_TOGGLE_CHILD
        )

        col_info = ulc.UltimateListItem()
        col_info.SetMask(ulc.ULC_MASK_KIND)
        col_info.SetKind(1)
        self.cList.InsertColumnInfo(-1, col_info)
        col_info.SetMask(ulc.ULC_MASK_TEXT | ulc.ULC_MASK_KIND)
        col_info.SetKind(0)
        col_info.SetText('Spalte')
        self.cList.InsertColumnInfo(-1, col_info)
        col_info.SetText('Spaltentitel')
        self.cList.InsertColumnInfo(-1, col_info)
        col_info.SetText('Ausrichtung')
        self.cList.InsertColumnInfo(-1, col_info)

        for colIdx in range(parent.GetColumnCount()):
            column = parent.GetColumn(colIdx)
            idx = self.cList.GetItemCount()
            self.insert_item(
                idx,
                column.IsShown(),
                (column.GetWidth(), parent.columns[idx]),
                column.GetText(),
                self.alignLst.index(column.GetAlign())
            )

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
        szr_main.Add(self.cList, 1, wx.EXPAND | wx.ALL, 0)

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

        self.persist_mgr = wx.GetApp().GetTopWindow().persist_mgr
        self.persist_mgr.RegisterAndRestore(self)

        # Bindings
        btn_ok.Bind(wx.EVT_BUTTON, self.on_close_dlg)
        btn_cancel.Bind(wx.EVT_BUTTON, self.on_close_dlg)
        self.Bind(wx.EVT_CLOSE, self.on_close_dlg)
        self.cList.Bind(ulc.EVT_LIST_BEGIN_DRAG, self.on_begin_drag)
        self.cList.Bind(ulc.EVT_LIST_END_DRAG, self.on_drag_end)

    def insert_item(self, idx, checked, py_data, text, choice):
        item = ulc.UltimateListItem()
        item.SetMask(ulc.ULC_MASK_KIND | ulc.ULC_MASK_CHECK | ulc.ULC_MASK_PYDATA)
        item.SetId(idx)
        item.SetColumn(0)
        item.SetKind(1)
        item.SetPyData(py_data)
        item.Check(checked)
        self.cList.InsertItem(item)

        item.SetMask(ulc.ULC_MASK_TEXT | ulc.ULC_MASK_KIND)
        item.SetColumn(1)
        item.SetKind(0)
        item.SetText(py_data[1].name)
        self.cList.SetItem(item)

        item.SetMask(ulc.ULC_MASK_KIND | ulc.ULC_MASK_WINDOW)
        item.SetColumn(2)
        item.SetKind(0)
        text_ctrl = wx.TextCtrl(self.cList, value=text)
        item.SetWindow(text_ctrl, True)
        self.cList.SetItem(item)

        item.SetMask(ulc.ULC_MASK_KIND | ulc.ULC_MASK_WINDOW)
        item.SetColumn(3)
        item.SetKind(0)
        choice_ctrl = wx.Choice(self.cList, wx.ID_ANY, choices=self.alignTxt)
        choice_ctrl.SetSelection(choice)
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
        checked = item.IsChecked()
        py_data = item.GetPyData()
        item = self.cList.GetItem(self.drag_idx, 2)
        ctrl = item.GetWindow()
        txt = ctrl.GetValue()
        item = self.cList.GetItem(self.drag_idx, 3)
        ctrl = item.GetWindow()
        choice = ctrl.GetSelection()

        self.cList.Freeze()
        self.cList.DeleteItem(self.drag_idx)
        self.insert_item(new_idx, checked, py_data, txt, choice)
        self.cList.Update()
        self.cList.Thaw()

    def on_close_dlg(self, event):
        self.persist_mgr.SaveAndUnregister(self)
        event.Skip()

    def get_column_defs(self):
        olv_columns = []
        for colIdx in range(self.cList.GetItemCount()):
            item = self.cList.GetItem(colIdx, 0)
            width, column_def = item.GetPyData()
            column_def.width = width
            column_def.hidden = not item.IsChecked()
            item = self.cList.GetItem(colIdx, 2)
            column_def.title = item.GetWindow().GetValue()
            item = self.cList.GetItem(colIdx, 3)
            column_def.align = self.alignOlv[item.GetWindow().GetSelection()]
            olv_columns.append(column_def)
        return olv_columns
