# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import collections
import os

import wx

from ..base import DeviceBase
from ... import ids
from ...gui.dlg_printout import MGListDialog
from ...gui.xlgrid import XlEmNotFound, XlMgNotFound
from ... import __app__
from ...utils import get_data_dir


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



