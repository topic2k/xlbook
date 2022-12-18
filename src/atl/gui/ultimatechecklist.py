# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2023 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2023 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
import wx.lib.agw.ultimatelistctrl as ulc


ULC_KIND_NORMAL = 0  # A normal item
ULC_KIND_CHECKBOX = 1  # checkbox-like item
ULC_KIND_RADIO = 2  # A radiobutton-type item

ULC_COUNTER_IN_HEADER = 0x100000000


# noinspection PyUnusedLocal
def dummy(*args, **kwargs):
    """
     A dummy function to speed up some functions (SetChoices, SetChecked).
    """
    pass


# noinspection PyPep8Naming
class UltimateChecklist(ulc.UltimateListCtrl):
    def __init__(
        self,
        parent,
        wxid=wx.ID_ANY,
        choices=None,
        columns=None,
        agw_style=ulc.ULC_REPORT | ulc.ULC_NO_HIGHLIGHT | ulc.ULC_AUTO_CHECK_CHILD
    ):
        super().__init__(parent, id=wxid, agwStyle=agw_style)

        self._bak_SendNotify = self._mainWin.SendNotify
        self._bak_RefreshLines = self._mainWin.RefreshLines
        self._dirty = False
        self.columns = None
        if not columns and choices:
            columns = choices[0].keys()
        if columns:
            self.SetColumns(columns)
        if choices:
            self.SetChoices(choices)

        self.Bind(ulc.EVT_LIST_COL_CHECKED, self._on_col_checked)
        self.Bind(ulc.EVT_LIST_ITEM_CHECKED, self._on_item_checked)
        self.Bind(wx.EVT_IDLE, self._update_header)

    def DeleteAllItems(self):
        super().DeleteAllItems()
        self._dirty = True

    def DeleteItem(self, *args, **kwargs):
        super().DeleteItem(*args, **kwargs)
        self._dirty = True

    def _on_item_checked(self, event):
        event.Skip()
        self._dirty = True

    def _update_header(self, event):
        """
        Un/check the checkbox in the header if all printout_items
        are un/checked and update the label if it contains
        the checked/printout_items counter.
        """
        event.Skip()
        if not self._dirty:
            return

        cnt = self.GetItemCount()
        chkd = self.GetCheckedItemCount()
        col = self.GetColumn(0) if self.GetColumnCount() > 0 else None
        if not col:
            return

        chg = False
        if chkd == cnt and not col.IsChecked():
            col.Check(True)
            chg = True
        elif chkd != cnt and col.IsChecked():
            col.Check(False)
            chg = True
        self._header_counter(cnt, chkd, col, chg)
        self._dirty = False

    def _on_col_checked(self, event):
        event.Skip()
        self._dirty = True

    def _col_checked(self):
        cnt = self.GetItemCount()
        chkd = self.GetCheckedItemCount()
        col = self.GetColumn(0)
        self._header_counter(cnt, chkd, col)

    def _header_counter(self, cnt, chkd, col, chg=False):
        if self.GetAGWWindowStyleFlag() & ULC_COUNTER_IN_HEADER:
            lbl = '' if cnt == 0 else f'{chkd} / {cnt}'
            col.SetText(lbl)
            chg = True
        if chg:
            self.SetColumn(0, col)
            self.Refresh()

    def SetColumns(self, columns):
        self.columns = list()
        if self.GetItemCount() > 0:
            self.DeleteAllItems()
        if self.GetColumnCount() > 0:
            self.DeleteAllColumns()
        info = ulc.UltimateListItem()
        info.SetMask(ulc.ULC_MASK_TEXT | ulc.ULC_MASK_CHECK |
                     ulc.ULC_MASK_KIND | ulc.ULC_MASK_WIDTH |
                     ulc.ULC_MASK_FORMAT)
        if isinstance(columns[0], list):
            info.SetText(columns[0][0])
            info.SetAlign(columns[0][1])
            self.columns.append(columns[0][0])
        else:
            info.SetText(columns[0])
            info.SetAlign(ulc.ULC_FORMAT_LEFT)
        info.SetWidth(ulc.ULC_AUTOSIZE)
        info.SetKind(ULC_KIND_CHECKBOX)
        self.InsertColumnInfo(0, info)

        def insert_column(c1, c2, fmt):
            self.columns.append(c2)
            self.InsertColumn(
                c1,
                c2,
                format=fmt,
                width=ulc.ULC_AUTOSIZE
            )

        if isinstance(columns[0], list):
            for col in range(1, len(columns)):
                insert_column(col, columns[col][0], columns[col][1])
        else:
            for col in range(1, len(columns)):
                insert_column(col, columns[col], ulc.ULC_ALIGN_LEFT)

    def _toggle_nitro(self, inject=True):
        if inject:
            self._mainWin.SendNotify = dummy
            self._mainWin.RefreshLines = dummy
        else:
            self._mainWin.SendNotify = self._bak_SendNotify
            self._mainWin.RefreshLines = self._bak_RefreshLines

    def GetChoices(self):
        return self.GetItemsList()

    def SetChoices(self, choices):
        self.Freeze()
        self.Unbind(wx.EVT_IDLE, handler=self._update_header)
        self._toggle_nitro(True)
        wx.Yield()
        self.DeleteAllItems()
        col = self.GetColumn(0)
        col.Check(False)
        self.SetColumn(0, col)
        for choice in choices:
            self.AddChoice(choice, item_data=choice)
        self._toggle_nitro(False)
        self.Thaw()
        self.Bind(wx.EVT_IDLE, self._update_header)

    def AddChoice(self, choice, checked=False, item_data=None):
        idx = self.GetItemCount()
        new_item = ulc.UltimateListItem()
        new_item.SetId(idx)
        new_item.SetColumn(0)
        new_item.SetKind(ULC_KIND_CHECKBOX)
        new_item.Check(checked)
        new_item.SetState(ulc.ULC_STATE_FOCUSED)
        new_item.SetPyData(item_data)
        if isinstance(choice, dict):
            new_item.SetText(choice[self.columns[0]])
            self.InsertItem(new_item)
            for col in range(1, len(self.columns)):
                self.SetStringItem(idx, col, str(choice[self.columns[col]]))
        elif isinstance(choice, (list, tuple)):
            new_item.SetText(choice[0])
            self.InsertItem(new_item)
            for col in range(1, len(self.columns)):
                self.SetStringItem(idx, col, choice[col])
        elif isinstance(choice, str):
            new_item.SetText(choice)
            self.InsertItem(new_item)
        else:
            raise TypeError(f"Unhandled type '{type(choice)}' for parameter 'choice'")

        self._dirty = True
        return idx

    def CheckItem(self, item, checked=True):
        if isinstance(item, int):
            item = self.GetItem(item)
        item.Check(checked)
        self.SetItem(item)
        self._dirty = True

    def SetChecked(self, checked):
        self.Freeze()
        self.Unbind(wx.EVT_IDLE, handler=self._update_header)
        self._toggle_nitro(True)
        wx.Yield()
        for idx in range(self.GetItemCount()):
            item = self.GetItem(idx)
            val = item.GetText() in checked
            self.CheckItem(item, val)
        self._toggle_nitro(False)
        self.Thaw()
        self.Bind(wx.EVT_IDLE, self._update_header)

    def SetDefaultSize(self):
        # My simple way to set a default size for the ULC
        x, y, w, h = self.GetItemRect(0)
        height = h * 12
        width = w + 60
        self.SetMinSize((width, height))

    def AutoSizeColumns(self):
        for col in range(len(self.columns)):
            width_header = self.GetColumnWidth(col)
            self.SetColumnWidth(col, ulc.ULC_AUTOSIZE)
            width_items = self.GetColumnWidth(col)
            self.SetColumnWidth(col, max(width_header, width_items, 40)+8)

    def GetChecked(self):
        checked = []
        for idx in range(self.GetItemCount()):
            item = self.GetItem(idx)
            if item.IsChecked():
                checked.append(item.GetText())
        return checked

    def GetCheckedItemsData(self):
        checked = []
        for idx in range(self.GetItemCount()):
            if self.GetItem(idx).IsChecked():
                checked.append(self.GetItemPyData(idx))
        return checked

    def GetItemsList(self):
        return [self.GetItem(itemNr).GetText() for itemNr in range(self.GetItemCount())]

    def GetSelectedItemsStringList(self):
        if self.GetSelectedItemCount() == 0:
            return
        selected = []
        item = self.GetFirstSelected()
        while item != -1:
            selected.append(item.GetText())
            item = self.GetNextSelected(item)
        return selected

    def GetSelectedItems(self):
        if self.GetSelectedItemCount() == 0:
            return
        selected = []
        item = self.GetFirstSelected()
        while item != -1:
            selected.append(item)
            item = self.GetNextSelected(item)
        return selected
