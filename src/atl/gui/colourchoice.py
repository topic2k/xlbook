# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from wx.adv import ODCB_PAINTING_CONTROL, OwnerDrawnComboBox


# choices = [ repr(item) for item in color_map.printout_items() ]
# item:  Ein dict-item in str formatiert 'key,(R, G, B)'

class ColourChoice(OwnerDrawnComboBox):
    def __init__(
        self,
        parent,
        wxid=wx.ID_ANY,
        value=wx.EmptyString,
        pos=wx.DefaultPosition,
        size=wx.DefaultSize,
        choices=None,
        style=wx.CB_READONLY,
        validator=wx.DefaultValidator,
        name=wx.ComboBoxNameStr
    ):
        if choices is None:
            choices = list()
        super().__init__(
            parent, wxid, value, pos, size,
            choices, style, validator, name
        )
        self.ctrl_size = size

    # Overridden from OwnerDrawnComboBox, called to draw each
    # item in the list
    def OnDrawItem(self, dc, rect, item, flags):
        if item == wx.NOT_FOUND:
            # painting the control, but there is no valid item selected yet
            return

        r = wx.Rect(*rect)  # make a copy

        colour = eval(self.Items[item])
        dc.SetPen(wx.Pen((0, 0, 0), 1, wx.PENSTYLE_SOLID))
        brush = wx.Brush(colour, wx.BRUSHSTYLE_SOLID)
        dc.SetBrush(brush)

        if flags & ODCB_PAINTING_CONTROL:
            # for painting the control itself
            dc.DrawRectangle(r.x + 4, r.y + 4, r.width - 8, r.height - 8)
        else:
            # for painting the printout_items in the popup
            dc.DrawRoundedRectangle(
                r.x + 4, r.y + 2, r.width - 6, r.height - 4, -0.35
            )

    # Overridden from OwnerDrawnComboBox, should return the height
    # needed to display an item in the popup, or -1 for default
    def OnMeasureItem(self, item):
        height = self.ctrl_size[1]
        if height == -1 or height < 20:
            height = 20
        return height

    # Overridden from OwnerDrawnComboBox.  Callback for item width, or
    # -1 for default/undetermined
    def OnMeasureItemWidth(self, item):
        width = self.ctrl_size[0]
        if width < 100:
            width = 100
        return width

    def get_colour(self):
        val = self.GetValue()
        return eval(val) if val else wx.WHITE
