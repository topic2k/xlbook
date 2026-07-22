# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from wx.lib.agw import ultimatelistctrl as ulc

from .. import ids


class MGListDialog(wx.Dialog):
    CONTENT_MAX_W = 550
    CONTENT_MAX_H = 350

    def __init__(
        self,
        parent,
        message,
        title='Message Box',
        msg2=None,
        style=wx.OK | wx.CANCEL | wx.ICON_NONE,
        pos=wx.DefaultPosition,
        icon=None,
        btn_labels=None
    ):
        super().__init__(
            parent=parent,
            id=ids.DLG_PRINTOUT,
            title=title,
            pos=pos,
            style=wx.DEFAULT_DIALOG_STYLE
            | style & (wx.STAY_ON_TOP | wx.DIALOG_NO_PARENT)
        )

        isize = (32, 32)
        bitmap = None
        if icon:
            bitmap = wx.Bitmap(icon)
            # if isinstance(icon, wx.Icon):
            #     bitmap = wx.Bitmap(icon)
            # elif isinstance(icon, wx.Image):
            #     bitmap = wx.Bitmap(icon)
            # else:
            #     assert isinstance(icon, wx.Bitmap)
            #     bitmap = icon
        else:
            # check for icons in the style flags
            if style & wx.ICON_ERROR or style & wx.ICON_HAND:
                artid = wx.ART_ERROR
            elif style & wx.ICON_EXCLAMATION:
                artid = wx.ART_WARNING
            elif style & wx.ICON_QUESTION:
                artid = wx.ART_QUESTION
            elif style & wx.ICON_INFORMATION:
                artid = wx.ART_INFORMATION
            else:
                artid = None

            if artid:
                bitmap = wx.ArtProvider.GetBitmap(
                    artid, wx.ART_MESSAGE_BOX, isize
                )

        if bitmap:
            bitmap = wx.StaticBitmap(self, wx.ID_ANY, bitmap)
        else:
            bitmap = isize  # will be a spacer when added to the sizer

        # Sizer to contain the icon, text area and buttons
        sizer = wx.BoxSizer(wx.HORIZONTAL)
        sizer.Add(bitmap, 0, wx.TOP | wx.LEFT, 12)
        sizer.AddSpacer(10)

        # Make the text area
        msg_szr = wx.BoxSizer(wx.VERTICAL)

        stext = wx.StaticText(self, wx.ID_ANY, message)
        # stext.SetLabelMarkup(message)  Wrap() causes all markup to be lost,
        #  so don't try to use it yet...
        stext.Wrap(self.CONTENT_MAX_W)
        msg_szr.Add(stext)
        if msg2:
            msg_szr.AddSpacer(15)
            item_list = ulc.UltimateListCtrl(
                parent=self,
                id=wx.ID_ANY,
                agwStyle=wx.LC_REPORT
                | wx.LC_VRULES
                | wx.LC_HRULES
                | ulc.ULC_NO_HIGHLIGHT
            )
            item_list.InsertColumn(0, 'MG')
            item_list.InsertColumn(1, 'EM')
            item_list.InsertColumn(2, 'Typ')
            item_list.InsertColumn(3, 'Meldertext')

            for item in msg2:
                entry = [item.get('mg', ''), item.get('em', ''), item.get('typ', ''), item.get('emtext', '')]
                item_list.Append(entry)

            item_list.SetColumnWidth(0, -2)
            item_list.SetColumnWidth(1, -2)
            item_list.SetColumnWidth(2, -2)
            item_list.SetColumnWidth(3, -1)

            # Set size to be used by the sizer based on the message content,
            # with good maximums
            txt = ''
            for i in msg2:
                txt += repr(i) + '\n'
            dc = wx.ClientDC(item_list)
            dc.SetFont(item_list.GetFont())
            w, h, lh = dc.GetFullMultiLineTextExtent(txt)
            w = min(self.CONTENT_MAX_W,
                    10 + w + wx.SystemSettings.GetMetric(wx.SYS_VSCROLL_X))
            h = min(self.CONTENT_MAX_H, 10 + h)
            item_list.SetMinSize((w, h))
            msg_szr.Add(item_list, 0, wx.EXPAND)

        # Make the buttons
        btn_szr = self.CreateStdDialogButtonSizer(
            style & (
                wx.OK
                | wx.CANCEL
                | wx.YES_NO
                | wx.NO_DEFAULT
                | wx.CANCEL_DEFAULT
                | wx.YES_DEFAULT
                | wx.OK_DEFAULT
            )
        )
        self.Bind(wx.EVT_BUTTON, self.on_button)
        if btn_labels:
            for wxid, label in btn_labels.iteritems():
                btn = self.FindWindowById(wxid)
                if btn:
                    btn.SetLabel(label)

        msg_szr.AddSpacer(15)
        msg_szr.Add(
            btn_szr, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, 12
        )

        sizer.Add(msg_szr, 0, wx.LEFT | wx.RIGHT | wx.TOP, 12)
        self.SetSizer(sizer)
        self.Fit()
        if parent:
            self.CenterOnParent()
        else:
            self.CenterOnScreen()

        # for c in self.Children:
        #     if isinstance(c, wx.Button):
        #         wx.CallAfter(c.SetFocus)
        #         break

    def on_button(self, evt):
        if self.IsModal():
            self.EndModal(evt.EventObject.Id)
        else:
            self.Close()
        evt.Skip()
