# -*- coding: utf-8 -*-

# Getestet mit Konfigurationdatei
# Version   Subversion
#       3   12


import logging
import wx

import base
from .morley_dxc_config import MorleyDXcConfig
from ...ids import ID_MG_LIST_FROM_CONFIG

logger = logging.getLogger(__name__)
logger.debug('import %s' % __file__)


# noinspection PyPep8Naming
class Device(base.BaseDevice):
    def __str__(self):
        return 'Morley'

    def __repr__(self):
        return 'Morley'

    def __init__(self, parent):
        super(Device, self).__init__(parent)

        self.codepage = "iso-8859-1"

        self.can_create_servicefile = True
        # self.has_fill_service = True
        # self.has_reviewer_report = True
        # self.has_seriell_support = True

        self.columns = []

    def disable(self):
        self.deviceMenu.Unbind(wx.EVT_MENU, id=ID_MG_LIST_FROM_CONFIG)
        base.BaseDevice.disable(self)

    def enable(self, deviceMenu=None):
        base.BaseDevice.enable(self, deviceMenu)
        self.deviceMenu.Bind(
            wx.EVT_MENU, self.on_mg_liste, id=ID_MG_LIST_FROM_CONFIG
        )

    # noinspection PyMethodOverriding
    def CreateServiceFile(self, gridxl, gauge=None):
        wildcard = "Morley Konfiguration (*.cpo)|*.cpo"
        dlg = wx.FileDialog(
            self.parent,
            message=u"Morley-Konfigurationsdatei auswählen...",
            wildcard=wildcard,
            style=wx.OPEN | wx.FD_FILE_MUST_EXIST
        )
        if dlg.ShowModal() != wx.ID_OK:
            if gauge:
                gauge.StopPulse()
            if gridxl.IsFrozen():
                gridxl.Thaw()
            return False
        cpo_file = dlg.GetPath()
        dlg.Destroy()

        gridxl.Freeze()
        device_config = MorleyDXcConfig(cpo_file)
        if not device_config.is_valid():
            if gauge:
                gauge.StopPulse()
            if gridxl.IsFrozen():
                gridxl.Thaw()
            return False

        gridxl.add_sheet(
            u'{} {} {}'.format(
                device_config.projekt,
                device_config.objekt,
                device_config.ort
            ),
            len(device_config),
            11
        )
        year = wx.DateTime_GetCurrentYear()
        gridxl.SetCellValueAs(0, 0, u'MG')
        gridxl.SetCellValueAs(0, 1, u'Adresse')
        gridxl.SetCellValueAs(0, 2, u'Typ')
        gridxl.SetCellValueAs(0, 3, u'Meldertext')
        gridxl.SetCellValueAs(0, 4, u'Gruppentext')
        gridxl.SetCellValueAs(0, 5, u'1.Q %d' % year)
        gridxl.SetCellValueAs(0, 6, u'2.Q %d' % year)
        gridxl.SetCellValueAs(0, 7, u'3.Q %d' % year)
        gridxl.SetCellValueAs(0, 8, u'4.Q %d' % year)
        gridxl.SetCellValueAs(0, 9, u'Bemerkung')
        gridxl.SetColAlignment(0, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(1, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(2, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(3, wx.ALIGN_LEFT, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(4, wx.ALIGN_LEFT, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(5, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(8, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        row = 1
        items = device_config.get_device_list()
        #items.sort(key=lambda x: x['group'])
        for item in items:
            cat = item['cat']
            dvc_type = item['type']
            d = device_config.device_types[cat]
            dev_type = d[dvc_type]

            gridxl.SetCellValueAs(row, 0, item['group'])
            gridxl.SetCellValueAs(row, 1, item['ref'])
            gridxl.SetCellValueAs(row, 2, dev_type[0])
            gridxl.SetCellValueAs(row, 3, item['label'])
            gridxl.SetCellValueAs(
                row, 4, device_config.gruppentexte[item['group']]
            )
            if item.get('action'):
                gridxl.SetCellValueAs(
                    row, 9, u'Modul-Aktion: {}'.format(
                        device_config.INPUT_ACTION[item['action']]
                    )
                )
            row += 1
        gridxl.AutoSizeColumns()
        if gauge:
            gauge.StopPulse()
        if gridxl.IsFrozen():
            gridxl.Thaw()
        return True

    def on_mg_liste(self, event):
        gridxl = self.parent.gui_gridxl
        new = not gridxl.is_loaded()
        if new:
            gridxl.create()
        done = self.mg_liste(self.parent.gui_gridxl)
        if new and not done:
            gridxl.close()
        gridxl.Refresh()
        wx.Yield()
        event.Skip()

    def mg_liste(self, gridxl, gauge=None):

        def prep_return():
            if gauge:
                gauge.StopPulse()
            if gridxl.IsFrozen():
                gridxl.Thaw()

        wildcard = "Morley Konfiguration (*.cpo)|*.cpo"
        dlg = wx.FileDialog(
            self.parent,
            message=u"Morley-Konfigurationsdatei auswählen...",
            wildcard=wildcard,
            style=wx.OPEN | wx.FD_FILE_MUST_EXIST
        )
        if dlg.ShowModal() != wx.ID_OK:
            prep_return()
            return False
        cpo_file = dlg.GetPath()
        dlg.Destroy()

        gridxl.Freeze()
        device_config = DeviceConfig(cpo_file)
        if not device_config.is_valid():
            prep_return()
            return False

        groups = {}

        for dvc in device_config.devices:
            typ = device_config.device_types[dvc['cat']][dvc['type']][1]
            for inp in dvc['inputs']:
                mg = inp.get('group', 0)
                try:
                    groups[mg].append(typ)
                except KeyError:
                    groups[mg] = [typ]
            for out in dvc['outputs']:
                mg = out.get('group', 0)
                try:
                    groups[mg].append(typ)
                except KeyError:
                    groups[mg] = [typ]

        title = u'Gruppen -'
        if device_config.objekt:
            title += ' ' + device_config.objekt
        if device_config.ort:
            title += ' ' + device_config.ort
        gridxl.add_sheet(
            title,
            len(groups) + 2,
            9
        )
        gridxl.SetCellValueAs(0, 0, u'MG')
        gridxl.SetCellValueAs(0, 1, u'Anzahl Gesamt')
        gridxl.SetCellValueAs(0, 2, u'DKM')
        gridxl.SetCellValueAs(0, 3, u'ORM')
        gridxl.SetCellValueAs(0, 4, u'Thermo')
        gridxl.SetCellValueAs(0, 5, u'Multi')
        gridxl.SetCellValueAs(0, 6, u'Akustik')
        gridxl.SetCellValueAs(0, 7, u'Andere')
        gridxl.SetCellValueAs(0, 7, u'Gruppentext')
        gridxl.SetColAlignment(0, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(1, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(2, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(3, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(4, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(5, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(6, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(7, wx.ALIGN_LEFT, wx.ALIGN_INVALID)
        gridxl.SetColAlignment(8, wx.ALIGN_LEFT, wx.ALIGN_INVALID)
        row = 1
        dkm = {'DKM'}
        opt = {'OPT', 'ION', 'LPX', 'LPR', 'FLT'}
        thermo = {'TH', 'TFIX58', 'TDIFF', 'TFIX78'}
        multi = {'MLT', 'SM2', 'SM3', 'SM4', 'SMT2', 'SMT3', 'SMT4'}
        ak = {'AK'}
        other = dkm | opt | thermo | multi | ak

        def count(the_set, the_list):
            cnt = 0
            for x in the_set:
                cnt += the_list.count(x)
            return cnt

        dc = wx.MemoryDC()

        for grp, item in groups.iteritems():
            gridxl.SetCellValueAs(row, 0, grp)

            cnt_set = dkm.intersection(item)
            cnt_dkm = count(cnt_set, item)
            cnt_set = opt.intersection(item)
            cnt_opt = count(cnt_set, item)
            cnt_set = thermo.intersection(item)
            cnt_thermo = count(cnt_set, item)
            cnt_set = multi.intersection(item)
            cnt_multi = count(cnt_set, item)
            cnt_set = ak.intersection(item)
            cnt_ak = count(cnt_set, item)
            cnt_set = set(item) - other
            cnt_other = count(cnt_set, item)
            cnt_all = (
                cnt_dkm
                + cnt_opt
                + cnt_thermo
                + cnt_multi
                + cnt_ak
                + cnt_other
            )

            if cnt_all:
                gridxl.SetCellValueAs(row, 1, cnt_all)
            if cnt_dkm:
                gridxl.SetCellValueAs(row, 2, cnt_dkm)
            if cnt_opt:
                gridxl.SetCellValueAs(row, 3, cnt_opt)
            if cnt_thermo:
                gridxl.SetCellValueAs(row, 4, cnt_thermo)
            if cnt_multi:
                gridxl.SetCellValueAs(row, 5, cnt_multi)
            if cnt_ak:
                gridxl.SetCellValueAs(row, 6, cnt_ak)
            if cnt_set:
                txt = ''
                for i in cnt_set:
                    txt += u'{} {}\n'.format(item.count(i), i)
                gridxl.SetCellValueAs(row, 7, txt.strip())
                _, h, _ = dc.GetMultiLineTextExtent(txt.strip())
                gridxl.SetRowSize(row, h + 2)
            gridxl.SetCellValueAs(row, 8, device_config.gruppentexte[grp])
            row += 1
        gridxl.AutoSizeColumns()
        prep_return()
        return True


