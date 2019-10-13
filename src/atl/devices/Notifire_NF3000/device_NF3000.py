# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import collections
import os

import adodbapi
import wx
from wx.lib.agw.ultimatelistctrl import ULC_FORMAT_CENTER, ULC_FORMAT_LEFT

from .base import DeviceBase
from .. import ids
from .. import logger
from atl.gui.dlg_printout import MGListDialog
from atl.gui.xlgrid import XlEmNotFound, XlMgNotFound
from ..metadata import __app__
from ..utils import get_data_dir



class Device(DeviceBase):
    def post_init(self, cmd_pipe, event_queue):
        self.options_panel = OptionsPanel

        # Daten die aus dem Ereignisspeicher ausgelesen werden können
        # TODO: default Zuordnungen
        self.extra_info_items = collections.OrderedDict({
            # Spaltenkey: Bezeichnung
            'Typ': 'Meldertyp',
            'EMText': 'Meldertext',
            'MGText': 'Meldergruppentext',
        })

        # TODO: default_service_filter
        # self.default_service_filter = [
        #     'FEUER abgeschalteter Melder',
        #     'FEUER',
        #     'Test-Feuer',
        #     'THERMO-ALARM',
        #     'Voralarm abgeschalteter Melder',
        #     'VORALARM',
        # ]


    def do_new_sheet_popup(self, rc):
        if rc == ids.ID_NEW_SHEET_DEVICE:
            wx.CallAfter(self.do_new_sheet)


    def on_new_sheet(self, event):
        event.Skip()
        wx.CallAfter(self.do_new_sheet)

    def do_new_sheet(self):
        xl = self.xlbook
        new = not xl.is_loaded()
        if new:
            self.config.last_servicefile = ''
            xl.create()
        done = self.create_servicefile()
        if new and not done:
            xl.close()
        xl.Refresh()
        if done:
            xl.find_and_set_default_sheet()


    @staticmethod
    def timestring_to_wx_date(timestr):
        t = wx.DateTime()
        try:
            t.ParseTime(timestr)
        except TypeError:
            pass
        return t

    def datestring_to_wx_date(self, datestr):
        try:
            d, m, y = datestr.split('-')
        except (KeyError, ValueError):
            return wx.DateTime()
        else:
            y = int(y)
            cy = wx.DateTime.GetCurrentYear()
            cy2 = int(str(cy)[2:4])
            if y > cy2:
                y += 1900
            else:
                y += 2000
            return wx.DateTime.FromDMY(int(d), self.monthnames.index(m), y)

    def on_printout(self, items):
        if not self.config.device_cfg[self.__str__()].get(
            'extract_from_printout', False
        ):
            return
        if len(items) == 0:
            return
        # aname = wx.GetApp().GetAppName()
        dlg = MGListDialog(
            None,
            'Sollen die ausgedruckten Melder in die Tabelle übernommen'
            ' werden?\n(Ist keine Tabelle geladen, wird eine erstellt.)',
            f'{__app__} {wx.Now()}',
            msg2=items,
        )
        dlg.items = items
        dlg.Bind(wx.EVT_BUTTON, self.add_items_from_printout)
        dlg.Show()

    def add_items_from_printout(self, event):
        dlg = event.GetEventObject().GetTopLevelParent()
        items = dlg.items[:]
        wxid = event.GetId()
        dlg.Destroy()
        if wxid == wx.ID_CANCEL:
            return

        sb = self.toplevel.GetStatusBar()
        sb.PushStatusText("Wartungstabelle ergänzen...")

        xlgrid = self.toplevel.FindWindowById(ids.ID_XLBOOK)
        if not xlgrid.is_loaded():
            xlgrid.new_service_file(
                os.path.join(get_data_dir(), 'Template.xls')
            )
            xlgrid.find_and_set_default_service_sheet()
        sheetxl = xlgrid.get_default_page()
        if not sheetxl:
            xlgrid.import_sheet(
                os.path.join(get_data_dir(), 'Template.xls')
            )
            xlgrid.find_and_set_default_service_sheet()
        sheetxl = xlgrid.get_default_page()

        extra_items = self.get_extra_items(xlgrid)
        xlgrid.Freeze()
        for entry in items:
            mg, em = self.mg_em_from_entry(entry)
            try:
                xlgrid.find_cell(mg, em)
            except (XlMgNotFound, XlEmNotFound):
                row = xlgrid.find_best_row(mg, em)
                sheetxl.InsertRows(row, 1)
                xlgrid.update_item(row, mg, em, None, entry, extra_items)
        xlgrid.Thaw()
        sb.PopStatusText()


class OptionsPanel(wx.Panel):
    def __init__(self, parent, config):
        super().__init__(parent)

        self.chk = wx.CheckBox(
            parent=self,
            label='Daten von Ausdruck benutzen, um Tabelle zu '
                  'erstellen/ergänzen'
        )
        self.chk.SetValue(config.get('extract_from_printout', False))
        szr = wx.BoxSizer(wx.HORIZONTAL)
        szr.Add(self.chk, 0, wx.ALL, 15)
        self.SetSizer(szr)

    def get_config(self):
        return dict(extract_from_printout=self.chk.IsChecked())



