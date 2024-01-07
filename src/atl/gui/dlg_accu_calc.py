# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx


STD_VALUES = [
    "0,8 Ah", "1,2 Ah", "1,3 Ah", "2 Ah", "2,2 Ah", "2,3 Ah", "2,5 Ah", "2,8 Ah",
    "2,9 Ah", "3,2 Ah", "3,3 Ah", "3,4 Ah", "3,5 Ah", "4 Ah", "4,5 Ah", "5 Ah",
    "5,5 Ah", "6,5 Ah", "7 Ah", "7,2 Ah", "8,5 Ah", "10 Ah", "12 Ah", "13 Ah",
    "14 Ah", "16 Ah", "17 Ah", "17,2 Ah", "18 Ah", "20 Ah", "22,2 Ah", "24 Ah",
    "25 Ah", "26 Ah", "27 Ah", "28 Ah", "30 Ah", "33 Ah", "36 Ah", "38 Ah", "40 Ah",
    "41 Ah", "42 Ah", "45 Ah", "50 Ah", "55 Ah", "60 Ah", "65 Ah", "69,5 Ah",
    "70 Ah", "80 Ah", "85 Ah", "94 Ah", "180 Ah"
]


class AkkuRechner(wx.Dialog):

    def __init__(self, parent):
        super().__init__(parent, title="Akku-Rechner", size=(600, 300), style=wx.DEFAULT_DIALOG_STYLE)

        txt_info1 = wx.StaticText(self, label="(Reihen-/Parallelschaltung beachten. Alle Angabe ohne Gewähr.)", style=wx.ALIGN_LEFT)
        txt_accu_capa = wx.StaticText(self, label="Akku-Kapazität", style=wx.ALIGN_RIGHT)
        self.capazity_ctrl = wx.ComboBox(self, value="7 Ah", choices=STD_VALUES, style=wx.TE_PROCESS_ENTER)
        self.capazity_ctrl.SetStringSelection("7 Ah")
        txt_power = wx.StaticText(self, label="Strom", style=wx.ALIGN_RIGHT)
        self.power_ctrl = wx.TextCtrl(self, style=wx.TE_CENTRE | wx.TE_PROCESS_ENTER | wx.EXPAND, validator=CalcValidator())
        txt_mampere = wx.StaticText(self, label="mA", style=wx.ALIGN_LEFT)
        self.time_display_ctrl = wx.StaticText(
            self,
            label=
            "Die mögliche Überbrückungszeit beträgt etwa "
            "... Stunden.\n"
            "(Rein rechnerisch.) Die Tatsächlichen Werte können abweichen.\n ",
            style=wx.ALIGN_LEFT
        )

        line = wx.StaticLine(self, size=(350, 2), style=wx.LI_HORIZONTAL)

        gbsizer = wx.GridBagSizer(0, 0)
        gbsizer.SetFlexibleDirection(wx.BOTH)
        gbsizer.SetNonFlexibleGrowMode(wx.FLEX_GROWMODE_NONE)
        gbsizer.Add(window=txt_info1, pos=(0, 0), span=(0, 4), flag=wx.ALIGN_CENTER_VERTICAL | wx.ALIGN_CENTER | wx.ALL, border=5)
        gbsizer.Add(window=txt_accu_capa, pos=(1, 0), flag=wx.ALIGN_CENTER_VERTICAL | wx.ALIGN_RIGHT | wx.ALL, border=5)
        gbsizer.Add(window=self.capazity_ctrl, pos=(1, 1), flag=wx.ALIGN_CENTER_VERTICAL | wx.ALL | wx.EXPAND, border=5)
        gbsizer.Add(window=txt_power, pos=(2, 0), flag=wx.ALIGN_CENTER_VERTICAL | wx.ALIGN_RIGHT | wx.ALL, border=5)
        gbsizer.Add(window=self.power_ctrl, pos=(2, 1), span=(0, 2), flag=wx.ALIGN_CENTER_VERTICAL | wx.ALL | wx.EXPAND, border=5)
        gbsizer.Add(window=txt_mampere, pos=(2, 3), flag=wx.ALIGN_CENTER_VERTICAL | wx.ALIGN_LEFT | wx.ALL, border=5)
        gbsizer.AddGrowableCol(1, 1)

        box = wx.StaticBox(self, wx.ID_ANY, label="Überbrückungszeit berechnen")
        sizer1 = wx.StaticBoxSizer(box, wx.VERTICAL)
        sizer1.Add(gbsizer, 1, wx.EXPAND | wx.ALL, 10)
        sizer1.Add(line, 0, wx.CENTER | wx.LEFT | wx.RIGHT, 30)
        sizer1.Add(self.time_display_ctrl, 0, wx.ALIGN_CENTER_HORIZONTAL | wx.ALIGN_CENTER_VERTICAL | wx.ALL, 10)

        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(sizer1, 1, wx.EXPAND | wx.ALL, 10)

        self.capazity_ctrl.Bind(wx.EVT_COMBOBOX, self.on_capacity)
        self.capazity_ctrl.Bind(wx.EVT_TEXT_ENTER, self.on_capacity)
        self.power_ctrl.Bind(wx.EVT_TEXT_ENTER, self.on_ampere)

        self.SetSizer(sizer)
        self.Layout()

    def on_ampere(self, event):
        txt = event.GetString()
        if not txt:
            return
        self.calculate()

    def on_capacity(self, event):
        txt = event.GetString()
        if not txt:
            return
        if 'Ah' not in txt:
            self.capazity_ctrl.SetValue(txt.strip(' AaHh') + ' Ah')
        self.calculate()

    def calculate(self):
        ampere = self.power_ctrl.GetValue()
        if not ampere:
            return
        power = self.capazity_ctrl.GetValue()
        if not power:
            return
        capa = float(power.strip(' AaHh').replace(',', '.'))
        mampere = float(ampere.replace(',', '.'))
        a = mampere / 1000.0
        time = "%.1f" % float(capa / a)
        self.time_display_ctrl.SetLabel(
            f"Die mögliche Überbrückungszeit beträgt etwa "
            f"{time.replace('.', ',')} Stunden.\n"
            f"(Rein rechnerisch.) Die Tatsächlichen Werte können abweichen.\n "
        )

    def refresh(self):
        self.Layout()
        self.Update()
        self.Refresh()


class CalcValidator(wx.Validator):

    def __init__(self):
        super().__init__()
        self.Bind(wx.EVT_CHAR, self.on_char)
        self.seperator = False

    def Clone(self):
        return CalcValidator()

    def Validate(self, win):
        tc = self.GetWindow()
        val = tc.GetValue()

        cnt = 0
        rc = True
        for x in val:
            if x not in '0123456789.,':
                rc = False
            if x in '.,':
                cnt += 1
        if cnt > 1:
            rc = False
        return rc

    def on_char(self, event):
        key = event.GetKeyCode()

        if key < wx.WXK_SPACE or key == wx.WXK_DELETE or key > 255:
            event.Skip()
            return

        if chr(key) in "0123456789":
            event.Skip()
            return

        if chr(key) in ".," and not self.seperator:
            self.seperator = True
            event.Skip()
            return

        if key == wx.WXK_RETURN:
            event.Skip()

        if not self.IsSilent():
            wx.Bell()

        # Returning without calling even.Skip eats the event before it
        # gets to the text control
        return

    def TransferToWindow(self):
        """ Transfer data from validator to window.

            The default implementation returns False, indicating that an error
            occurred.  We simply return True, as we don't do any data transfer.
        """
        return True  # Prevent wxDialog from complaining.

    def TransferFromWindow(self):
        """ Transfer data from window to validator.

            The default implementation returns False, indicating that an error
            occurred.  We simply return True, as we don't do any data transfer.
        """
        return True  # Prevent wxDialog from complaining.
