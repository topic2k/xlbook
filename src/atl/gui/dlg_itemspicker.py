# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
import wx.grid

from .itemspicker import ItemsPicker, IP_REMOVE_FROM_CHOICES, IP_SORT_SELECTED, IP_SORT_CHOICES


class ItemsPickerDialog(wx.Dialog):

    def __init__(self, parent=None, title="Example", info="select:", items=None, selected=None):
        super().__init__(
            parent=parent,
            id=wx.ID_ANY,
            title=title,
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER
        )
        if selected is None:
            selected = []
        if items is None:
            items = []
        self.SetName("ItemsPickerDialog")

        vbox = wx.BoxSizer(wx.VERTICAL)
        self.SetSizer(vbox)

        txt_titel = wx.StaticText(self, label=info, style=wx.ALIGN_LEFT)
        self.ip = ItemsPicker(
            parent=self,
            wxid=wx.ID_ANY,
            choices=items,
            src_label="zur Auswahl:",
            dst_label="gewählte:",
            selections=selected,
            ip_style=IP_SORT_CHOICES | IP_SORT_SELECTED | IP_REMOVE_FROM_CHOICES
        )
        btnbox = self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)

        vbox.Add(txt_titel, 0, wx.ALL, 15)
        vbox.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        vbox.Add(self.ip, 1, wx.EXPAND)
        vbox.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        vbox.Add(btnbox, 0, wx.EXPAND | wx.ALL, 10)

        self.MinSize = self.BestSize
        self.Fit()
        if parent:
            self.CenterOnParent()
        else:
            self.Center()

    def get_selections(self):
        return self.ip.get_selections()
