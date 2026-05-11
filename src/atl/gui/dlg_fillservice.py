# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
import wx.adv
import wx.grid


SINGLE_DATE = 0
DATE_RANGE = 1
QUARTER_OF_YEAR = 2
FULL_YEAR = 3


class FillServiceDialog(wx.Dialog):

    def __init__(self, parent: wx.Window) -> None:
        super().__init__(
            parent=None,
            id=wx.ID_ANY,
            title='Wartungstabelle ausfüllen',
            style=wx.DEFAULT_DIALOG_STYLE,
            name='FillServiceDialog'
        )

        self.sizers = []
        self.choices = []
        self.selection = None

        self.add_choice(wx.HORIZONTAL, label='einzelnes Datum')
        self.add_choice(label='von Datum bis Datum')
        self.add_choice(label='Quartal')
        self.add_choice(label='Jahr')

        dat = wx.DateTime()
        dat.SetToCurrent()
        q = int(dat.GetMonth() / 3)
        m1 = q * 3
        m2 = m1 + 2

        self.cal0 = wx.adv.CalendarCtrl(self.get_window(SINGLE_DATE), wx.ID_ANY)
        self.cal0.SetToolTip(wx.ToolTip("Datum der Prüfung"))
        szr0 = wx.BoxSizer(wx.VERTICAL)
        szr0.Add(self.cal0, 0, wx.CENTER)

        dat.SetDay(1)
        dat.SetMonth(m1)
        self.cal1 = wx.adv.DatePickerCtrl(self.get_window(DATE_RANGE), wx.ID_ANY, style=wx.adv.DP_DROPDOWN)
        self.cal1.SetToolTip(wx.ToolTip("von Datum"))
        self.cal1.SetValue(dat)
        dat.SetMonth(m2)
        dat.SetDay(dat.GetNumberOfDays(m2))
        self.cal2 = wx.adv.DatePickerCtrl(self.get_window(DATE_RANGE), wx.ID_ANY, style=wx.adv.DP_DROPDOWN)
        self.cal2.SetToolTip(wx.ToolTip("bis Datum"))
        self.cal2.SetValue(dat)

        szr1 = wx.BoxSizer(wx.HORIZONTAL)
        szr1.Add(self.cal1, 1, wx.EXPAND | wx.ALL, 5)
        szr1.Add(self.cal2, 1, wx.EXPAND | wx.ALL, 5)

        curr_year = wx.DateTime().GetCurrentYear()
        names = ['1. Quartal', '2. Quartal', '3. Quartal', '4. Quartal', ]
        self.quarter = wx.RadioBox(self.get_window(QUARTER_OF_YEAR), wx.ID_ANY, label="", choices=names)
        self.quarter.SetSelection(q)
        self.year = wx.Slider(self.get_window(QUARTER_OF_YEAR), wx.ID_ANY, dat.GetYear(),
                              curr_year-10, curr_year+10, style=wx.SL_HORIZONTAL | wx.SL_AUTOTICKS | wx.SL_LABELS)
        szr2 = wx.BoxSizer(wx.VERTICAL)
        szr2.Add(self.quarter, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.CENTER, 5)
        szr2.Add(self.year, 0, wx.EXPAND | wx.TOP | wx.LEFT | wx.RIGHT, 5)

        self.fullyear = wx.Slider(self.get_window(FULL_YEAR), wx.ID_ANY, dat.GetYear(),
                                  curr_year-10, curr_year+10, style=wx.SL_HORIZONTAL | wx.SL_AUTOTICKS | wx.SL_LABELS)
        szr3 = wx.BoxSizer(wx.VERTICAL)
        szr3.Add(self.fullyear, 0, wx.EXPAND | wx.ALL, 5)

        self.add_child(SINGLE_DATE, szr0)
        self.add_child(DATE_RANGE, szr1)
        self.add_child(QUARTER_OF_YEAR, szr2)
        self.add_child(FULL_YEAR, szr3)

        self.create()
        self.Bind(wx.EVT_RADIOBUTTON, self.on_choice)

    def get_dates(self):
        dat1 = wx.DateTime()
        dat2 = wx.DateTime()
        if self.selection == SINGLE_DATE:
            dat1 = self.cal0.GetDate()
            dat2 = wx.DateTime(dat1)
        elif self.selection == DATE_RANGE:
            dat1 = self.cal1.GetValue()
            dat2 = self.cal2.GetValue()
        elif self.selection == QUARTER_OF_YEAR:
            q = self.quarter.GetSelection()
            y = self.year.GetValue()
            m1 = q * 3
            m2 = m1 + 2
            dat1.Set(1, m1, y, 0, 0, 0)
            dat2.Set(dat2.GetNumberOfDays(m2), m2, y, 23, 59, 59)
        elif self.selection == FULL_YEAR:
            y = self.fullyear.GetValue()
            dat1.Set(1, 0, y, 0, 0, 0)
            dat2.Set(31, 11, y, 23, 59, 59)
        else:
            dat1 = dat2 = None
        dat1.ParseTime('00:00:00')
        dat2.ParseTime('23:59:59')
        return dat1, dat2

    def get_window(self, idx):
        return self.sizers[idx].GetStaticBox()

    def on_choice(self, event):
        # Welcher Radio-Button wurde gedrückt
        obj = event.GetEventObject()
        # bereits aktiv? Dann weg hier
        if obj.choice_idx == self.selection:
            return
        # neue Auswahl -> Gruppe aktivieren
        self.enable_childs(obj.choice_idx)
        # vorige Auswahl deaktivieren
        self.choices[self.selection].SetValue(False)
        self.disable_childs(self.selection)
        # Marker auf neue Auswahl setzen
        self.selection = obj.choice_idx

    def add_child(self, idx, child):
        self.sizers[idx].Add(child, 1, wx.EXPAND | wx.CENTER | wx.ALL, 10)
        return

    def disable_childs(self, idx):
        def disable(item):
            childs = item.GetChildren()
            for child in childs:
                if child.IsSizer():
                    disable(child.GetSizer())
                elif child.IsWindow:
                    win = child.GetWindow()
                    if win:
                        win.Disable()
                elif child.IsSpacer():
                    pass

        disable(self.sizers[idx])

    def enable_childs(self, idx):
        def enable(item):
            childs = item.GetChildren()
            for child in childs:
                if child.IsSizer():
                    enable(child.GetSizer())
                elif child.IsWindow:
                    win = child.GetWindow()
                    if win:
                        win.Enable()
                elif child.IsSpacer():
                    pass

        enable(self.sizers[idx])

    def create(self):
        sizer = wx.BoxSizer(wx.VERTICAL)
        for idx, choice in enumerate(self.sizers):
            sizer.Add(choice, 0, wx.EXPAND | wx.ALL, 5)
            if idx > 0:
                self.disable_childs(idx)

        self.choices[0].SetValue(True)
        self.selection = 0
        stdbtn = self.CreateSeparatedButtonSizer(wx.OK | wx.CANCEL)
        sizer.Add(stdbtn, 1, wx.EXPAND | wx.ALL, 10)
        self.SetSizerAndFit(sizer)
        self.Layout()

    def add_choice(self, orient=wx.VERTICAL, label=None):
        nr = len(self.choices)
        if not label:
            label = 'Choice %d' % (nr + 1)
        box = wx.StaticBox(self, wx.ID_ANY)
        sizer = wx.StaticBoxSizer(box, orient)
        sizer.Add(wx.Size(5, 5))
        btn = wx.RadioButton(
            box, wx.ID_ANY, label=label, pos=(10, 0),
            name=str(nr), style=wx.RB_SINGLE
        )
        btn.choice_idx = nr
        self.choices.append(btn)
        self.sizers.append(sizer)
        # return the idx of the align choice
        return len(self.choices) - 1
