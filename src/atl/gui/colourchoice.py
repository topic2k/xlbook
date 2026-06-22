# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from wx.adv import ODCB_PAINTING_CONTROL, OwnerDrawnComboBox


# choices = [ repr(item) for item in color_map.printout_items() ]
# item:  Ein dict-item in str formatiert 'key,(R, G, B)'

CUSTOM_COLOUR_LABEL = "Benutzerdefiniert..."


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
        self._prev_selection = wx.NOT_FOUND
        self.Bind(wx.EVT_COMBOBOX, self._on_selection)

    def SetItems(self, items):
        """Setzt die Farbliste und fügt am Anfang den 'Benutzerdefiniert...' Eintrag hinzu."""
        items = list(items)
        if CUSTOM_COLOUR_LABEL in items:
            items.remove(CUSTOM_COLOUR_LABEL)
        items.insert(0, CUSTOM_COLOUR_LABEL)
        super().SetItems(items)

    def _on_selection(self, event):
        idx = self.GetSelection()
        if idx == wx.NOT_FOUND:
            event.Skip()
            return
        value = self.GetString(idx)
        if value == CUSTOM_COLOUR_LABEL:
            self._open_colour_dialog()
            return
        self._prev_selection = idx
        event.Skip()

    def _open_colour_dialog(self):
        """Öffnet einen wx.ColourDialog und fügt die gewählte Farbe zur Liste hinzu."""
        data = wx.ColourData()
        data.SetChooseFull(True)
        dlg = wx.ColourDialog(self.GetTopLevelParent(), data)
        if dlg.ShowModal() == wx.ID_OK:
            colour = dlg.GetColourData().GetColour()
            rgb = (colour.Red(), colour.Green(), colour.Blue())
            colour_repr = repr(rgb)
            # Farbe vor dem "Benutzerdefiniert..." Eintrag einfügen, falls noch nicht vorhanden
            items = list(self.GetItems())
            if colour_repr not in items:
                # Nach dem ersten Eintrag (CUSTOM_COLOUR_LABEL) einfügen
                items.insert(1, colour_repr)
                super().SetItems(items)
                # Dem Workbook die Farbe hinzufügen
                self._add_colour_to_book(rgb)
            self.SetStringSelection(colour_repr)
            self._prev_selection = self.GetSelection()
            # EVT_COMBOBOX auslösen damit abhängige Handler reagieren
            new_evt = wx.CommandEvent(wx.wxEVT_COMBOBOX, self.GetId())
            new_evt.SetEventObject(self)
            new_evt.SetInt(self.GetSelection())
            wx.PostEvent(self.GetParent(), new_evt)
        else:
            # Abbruch: vorherige Auswahl wiederherstellen
            if self._prev_selection != wx.NOT_FOUND:
                self.SetSelection(self._prev_selection)
        dlg.Destroy()

    def _add_colour_to_book(self, rgb_tuple):
        """Fügt die Farbe dem xlbook-Workbook hinzu, falls vorhanden."""
        # Suche nach dem Book-Widget im Fenster-Baum
        win = self.GetParent()
        while win:
            book = getattr(win, '_book', None)
            if book is not None and hasattr(book, 'add_colour'):
                book.add_colour(rgb_tuple)
                return
            win = win.GetParent()

    # Overridden from OwnerDrawnComboBox, called to draw each
    # item in the list
    def OnDrawItem(self, dc, rect, item, flags):
        if item == wx.NOT_FOUND:
            # painting the control, but there is no valid item selected yet
            return

        r = wx.Rect(*rect)  # make a copy
        text = self.Items[item]

        if text == CUSTOM_COLOUR_LABEL:
            # "Benutzerdefiniert..." als Text zeichnen
            dc.SetTextForeground(wx.BLACK)
            dc.DrawText(text, r.x + 6, r.y + (r.height - dc.GetCharHeight()) // 2)
            return

        colour = eval(text)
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
        if val and val != CUSTOM_COLOUR_LABEL:
            return eval(val)
        return wx.WHITE
