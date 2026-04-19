# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""
Original ItemsPicker Created on Oct 3, 2010

@authors: Daphna Rosenbom,Gitty Zinger,Moshe Cohavi and Yoav Glazner
The widget is contributed by NDS ltd under the same license as wxPython

items_picker.ItemsPicker:
  - Displays available items to choose from,</LI>
  - Selection is done by the Add button or Double Click,</LI>
  - De-Selection is done by the Remove button or Double Click,</LI>

  Derived from wxPanel
"""

import wx
from ..images import get_bitmap

IP_DEFAULT_STYLE = 0
IP_SORT_CHOICES = 1
IP_SORT_SELECTED = 2
IP_REMOVE_FROM_CHOICES = 4

wxEVT_IP_SELECTION_CHANGED = wx.NewEventType()
EVT_IP_SELECTION_CHANGED = wx.PyEventBinder(wxEVT_IP_SELECTION_CHANGED, 1)
LB_STYLE = wx.LB_EXTENDED | wx.LB_HSCROLL


class IpSelectionChanged(wx.PyCommandEvent):
    def __init__(self, wxid, items, obj=None):
        wx.PyCommandEvent.__init__(self, wxEVT_IP_SELECTION_CHANGED, wxid)
        self.__items = items
        self.SetEventObject(obj)

    def get_items(self):
        return self.__items


class ItemsPicker(wx.Panel):
    """
    ItemsPicker is a widget that allows the user to form a set of picked
    items out of a given list
    """
    def __init__(
        self,
        parent,
        wxid=wx.ID_ANY,
        choices=None,
        src_label='',
        dst_label='',
        ip_style=IP_DEFAULT_STYLE,
        selections=None,
        size=(200, 200),
        *args, **kwargs
    ):
        """
        ItemsPicker(parent, choices = [], src_label = '', dst_label = '',
                    ip_style = IP_DEFAULT_STYLE)
        """
        super().__init__(parent=parent, id=wxid, *args, **kwargs)
        self.SetName('ItemsPicker')
        self._ip_style = ip_style
        self._init_selections = selections
        sizer = wx.FlexGridSizer(rows=1, cols=3, gap=(0, 0))
        sizer.AddGrowableRow(0, 1)
        sizer.AddGrowableCol(0, 1)
        sizer.AddGrowableCol(2, 1)
        sizer.AddMany([
            (self._create_source_list(choices, src_label, size), 1, wx.EXPAND),
            (self._create_button_sizer(), 0, wx.ALIGN_CENTER | wx.ALL, 5),
            (self._create_dest_list(dst_label, size), 1, wx.EXPAND),
            ])
        self.SetSizer(sizer)
        self.MinSize = self.BestSize
        self.Layout()
        self.Fit()

    def set_items(self, items):
        """
        set_items(self, items)=> None
        items - Sequence of strings that the user can pick from
        """
        self._source.SetItems(items)

    def get_items(self):
        """
        get_items(self)=> items
        returns list of strings that the user can pick from
        """
        return self._source.GetItems()

    items = property(
        fget=get_items,
        fset=set_items,
        doc='See get_items/SetItems'
    )

    def get_selections(self):
        """
        get_selections(self)=>items
        returns list of strings that were selected
        """
        return self._dest.GetItems()

    def set_selections(self, items):
        """
        SetSelections(self, items)=>None
        items - Sequence of strings to be selected
        The items are displayed in the selection part of the widget
        """
        try:
            assert len(items) == len(set(items)), \
                'duplicate items are not allowed'
        except AssertionError as err:
            print(err)
            print("----- SetSelections-----")
            if items is not None:
                for i in items:
                    print(i)
            else:
                print("no items")
            print("--------------")
            it = list(set(items))
            raise
        if items != self._dest.GetItems():
            self._dest.SetItems(items)
            self._post_selection_changed()

    selections = property(
        fget=get_selections,
        fset=set_selections,
        doc='See GetSelections/SetSelections'
    )

    def _create_button_sizer(self):
        sizer = wx.BoxSizer(wx.VERTICAL)
        self.btn_add = wx.BitmapButton(
            parent=self,
            id=wx.ID_ANY,
            bitmap=get_bitmap('1rightarrow.png'),
            name='Hinzufügen'
        )
        self.btn_add.SetToolTip(wx.ToolTip('Hinzufügen'))
        self.btn_add.Bind(wx.EVT_BUTTON, self._on_add)

        self.btn_add_all = wx.BitmapButton(
            parent=self,
            id=wx.ID_ANY,
            bitmap=get_bitmap('2rightarrow.png'),
            name='Alle hinzufügen'
        )
        self.btn_add_all.SetToolTip(wx.ToolTip('Alle hinzufügen'))
        self.btn_add_all.Bind(wx.EVT_BUTTON, self._on_add_all)

        self.btn_revert = wx.BitmapButton(
            parent=self,
            id=wx.ID_ANY,
            bitmap=get_bitmap('reload.png'),
            name='Rückgängig'
        )
        self.btn_revert.SetToolTip(wx.ToolTip('Rückgängig'))
        self.btn_revert.Bind(wx.EVT_BUTTON, self._on_revert)

        self.btn_remove_all = wx.BitmapButton(
            parent=self,
            id=wx.ID_ANY,
            bitmap=get_bitmap('2leftarrow.png'),
            name='Alle entfernen'
        )
        self.btn_remove_all.SetToolTip(wx.ToolTip('Alle entfernen'))
        self.btn_remove_all.Bind(wx.EVT_BUTTON, self._on_remove_all)

        self.btn_remove = wx.BitmapButton(
            parent=self,
            id=wx.ID_ANY,
            bitmap=get_bitmap('1leftarrow.png'),
            name='Entfernen'
        )
        self.btn_remove.SetToolTip(wx.ToolTip('Entfernen'))
        self.btn_remove.Bind(wx.EVT_BUTTON, self._on_remove)

        sizer.Add(self.btn_add, 0, wx.EXPAND)
        sizer.Add(self.btn_add_all, 0, wx.EXPAND | wx.TOP, 5)
        sizer.Add(self.btn_revert, 0, wx.EXPAND | wx.TOP, 5)
        sizer.Add(self.btn_remove_all, 0, wx.EXPAND | wx.TOP, 5)
        sizer.Add(self.btn_remove, 0, wx.EXPAND | wx.TOP, 5)
        return sizer

    def _on_revert(self, event):
        event.Skip()
        if self._ip_style & IP_REMOVE_FROM_CHOICES:
            self._move_all_items(self._dest, self._source)
            s_items = self._source.GetItems()
            s_items = set(s_items).difference(self._init_selections)
            self._source.SetItems([item for item in s_items])
        self._dest.SetItems(self._init_selections)
        self._post_selection_changed()

    def _on_add(self, event):
        event.Skip()
        if self._ip_style & IP_REMOVE_FROM_CHOICES:
            self._move_items(self._source, self._dest)
        else:
            self._add_selected_items()

    def _on_add_all(self, event):
        event.Skip()
        if self._ip_style & IP_REMOVE_FROM_CHOICES:
            self._move_all_items(self._source, self._dest)
        else:
            self._add_all_items()

    def _move_all_items(self, source, dest):
        s_items = source.GetStrings()
        d_items = dest.GetStrings()
        dest.SetItems(d_items + s_items)
        source.SetItems([])
        self._post_selection_changed()

    def _move_items(self, source, dest):
        curr_first_visible_source = source.HitTest((2, 2))
        curr_first_visible_dest = dest.HitTest((2, 2))
        selections = source.GetSelections()
        selected_items = list(map(source.GetString, selections))
        dest.SetItems(dest.GetItems() + selected_items)
        selections = set(selections)
        source.SetItems(
            [item for i, item in enumerate(source.GetItems())
             if i not in selections]
        )
        src_cnt = source.GetCount()
        curr_first_visible_source = curr_first_visible_source \
            if curr_first_visible_source < src_cnt else src_cnt - 1
        if curr_first_visible_source > -1:
            source.SetFirstItem(curr_first_visible_source)

        dest_cnt = dest.GetCount()
        curr_first_visible_dest = curr_first_visible_dest \
            if curr_first_visible_dest < dest_cnt else dest_cnt - 1
        if curr_first_visible_dest > -1:
            dest.SetFirstItem(curr_first_visible_dest)

        self._post_selection_changed()

    def _add_selected_items(self):
        new_items = map(self._source.GetString, self._source.GetSelections())
        items = self._dest.GetItems()
        old_items = set(items)
        for newItem in new_items:
            if newItem not in old_items:
                items.append(newItem)
        self.set_selections(items)

    def _add_all_items(self):
        new_items = self._source.GetItems()
        items = self._dest.GetItems()
        old_items = set(items)
        for newItem in new_items:
            if newItem not in old_items:
                items.append(newItem)
        self.set_selections(items)

    def _post_selection_changed(self):
        self.GetEventHandler().ProcessEvent(
            IpSelectionChanged(self.GetId(), self._dest.GetItems(), self)
        )

    def _on_remove(self, event):
        event.Skip()
        if self._ip_style & IP_REMOVE_FROM_CHOICES:
            self._move_items(self._dest, self._source)
        else:
            self._remove_selected()

    def _on_remove_all(self, event):
        event.Skip()
        if self._ip_style & IP_REMOVE_FROM_CHOICES:
            self._move_all_items(self._dest, self._source)
        else:
            self._remove_all()

    def _remove_selected(self):
        selections = self._dest.GetSelections()
        if selections:
            all_items = self._dest.GetItems()
            items = [item for i, item in enumerate(all_items)
                     if i not in selections]
            self.set_selections(items)
            self._post_selection_changed()

    def _remove_all(self):
        self.set_selections([])
        self._post_selection_changed()

    def _create_source_list(self, items, label, size):
        style = LB_STYLE
        if self._ip_style & IP_SORT_CHOICES:
            style |= wx.LB_SORT
        sizer = wx.BoxSizer(wx.VERTICAL)
        if label:
            sizer.Add(
                window=wx.StaticText(self, label=label),
                proportion=0,
                flag=wx.ALIGN_LEFT | wx.LEFT | wx.TOP,
                border=5
            )
        self._source = wx.ListBox(self, -1, style=style, size=size)
        self._source.Bind(wx.EVT_LISTBOX_DCLICK, self._on_double_click)
        self._source.SetItems(items.copy())
        sizer.Add(
            window=self._source,
            proportion=1,
            flag=wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM,
            border=5
        )
        return sizer

    def _create_dest_list(self, label, size):
        style = LB_STYLE
        if self._ip_style & IP_SORT_SELECTED:
            style |= wx.LB_SORT
        sizer = wx.BoxSizer(wx.VERTICAL)
        if label:
            sizer.Add(
                window=wx.StaticText(self, label=label),
                proportion=0,
                flag=wx.ALIGN_LEFT | wx.LEFT | wx.TOP,
                border=5
            )
        self._dest = wx.ListBox(self, -1, style=style, size=size)
        self._dest.Bind(wx.EVT_LISTBOX_DCLICK, self._on_double_click)
        if self._init_selections:
            if self._ip_style & IP_REMOVE_FROM_CHOICES:
                s_items = self._source.GetItems()
                setitems = set(s_items)
                itemsdiff = setitems.difference(self._init_selections)
                itemlist = list(itemsdiff)
                self._source.SetItems(itemlist)
            self.set_selections(self._init_selections)
        sizer.Add(self._dest, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 5)
        return sizer

    def _on_double_click(self, event):
        lb = event.GetEventObject()
        selections = lb.GetSelections()
        if len(selections) != 1:
            # DCLICK only works on one item
            return
        if event.GetSelection() != selections[0]:
            # this can happen using ^DCLICK when two items are selected
            return
        if lb == self._source:
            self._on_add(event)
        else:
            self._on_remove(event)
