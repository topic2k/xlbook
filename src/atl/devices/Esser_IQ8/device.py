# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import locale
from typing import Callable
from collections import defaultdict

import wx
from lxml import etree
from wx.lib.agw import aui
from xlbook import Book

from . import COLUMNS, DEVICE_EVENTS, DEVICE_TYPES
from ..base import BaseDevice
from ... import ids
from ... import logger
from ...images import get_bitmap


def get_panel_data(panel_data: etree.ElementTree, no_merge: bool) -> (dict, dict):
    """
    Wandelt die aus Tools8000 exportierten Topologie-Daten in einfacher
    zu benutztende Strukturen.

    :param panel_data : ElemenTree class with exported topology data from Tools8000
    :type panel_data : etree.ElementTree
    :param no_merge : if more than one node in topologie data, don't ask if they should be merged into one list.
    :type no_merge: bool



    :returns : sheets, labels

    """
    root = panel_data.getroot()

    groups = root.find('DetectorZones')
    group_labels = {
        int(item.findtext('Number')): item.findtext('Label', '') for item in groups
    }

    def sort_elements(element_dict):
        sorted_devices = dict()
        for mg in element_dict:
            sorted_devices[mg] = dict(sorted(element_dict[mg].items(), key=lambda item: item[0]))
        sorted_elements = dict(sorted(sorted_devices.items(), key=lambda item: item[0]))
        return sorted_elements

    sheets_dict = defaultdict(defaultdict)
    nodes = root.findall('PanelData')
    onesheet = True
    if len(nodes) > 1 and not no_merge:
        dlg = wx.MessageDialog(
            parent=None,
            message="Soll jede Zentrale einzeln gelistet werden,\noder eine Liste für alle zusammen?",
            caption='Mehrere Zentralen vorhanden',
            style=wx.OK | wx.CANCEL | wx.CANCEL_DEFAULT | wx.ICON_QUESTION
        )
        dlg.SetOKCancelLabels('einzeln', 'zusammen')
        onesheet = dlg.ShowModal() != wx.ID_OK

    for child in nodes:
        panel_number = child.find('PanelNumber').text
        elements_inputs = defaultdict(defaultdict)
        elements_outputs = defaultdict(defaultdict)
        for element in child.getchildren():
            if element.tag != 'Device':
                continue
            zone = element.find('DetectorZone')
            mg = int(zone.findtext('Number'))
            em = int(zone.findtext('DeviceNumber'))
            typ = element.findtext('Type', '')
            try:
                typ = DEVICE_TYPES[typ]  # '<unbekannt>'
            except KeyError:
                logger.warning(f'Unbekannter Elementtyp: mg={mg}, em={em}, typ={typ}')
            ring = int(panel_number + element.findtext('LoopNumber', 0))
            ka = int(element.findtext('PositionOnLoop', 0))
            em_txt = element.findtext('Label', '')  # '<kein Meldertext vorhanden>'
            snr = int(element.findtext('SerialNumber', 0))
            device_info = {
                'Type': typ,
                'SerialNumber': snr,
                'LoopNumber': ring,
                'PositionOnLoop': ka,
                'Label': em_txt,
            }
            elements_inputs[mg].update({em: device_info})

            controls = element.find('ControlZones')
            if controls is not None:
                for ctrl in controls:
                    out_nr = int(ctrl.findtext('OutputNumber'))
                    device_info = {
                        'Type': typ,
                        'DeviceZoneNumer': f'{mg:>03}-{em:>02},  Ausgang {out_nr:>02}',
                        'SerialNumber': snr,
                        'LoopNumber': ring,
                        'PositionOnLoop': ka,
                        'OutputNumber': out_nr,
                        'Label': ctrl.findtext('Label', ''),
                    }
                    ctrl_mg = int(ctrl.findtext('Number', ''))
                    elements_outputs[ctrl_mg].update({0: device_info})

            inputs = element.find('InputZones')
            if inputs is not None:
                for inp in inputs:
                    inp_nr = int(inp.findtext('InputNumber'))
                    device_info = {
                        'Type': typ,
                        'SerialNumber': snr,
                        'DeviceZoneNumer': f'{mg:>03}-{em:>02},  Eingang {inp_nr:>02}',
                        'LoopNumber': ring,
                        'PositionOnLoop': ka,
                        'InputNumber': inp_nr,
                        'Label': inp.findtext('Label', ''),
                    }
                    inp_mg = int(inp.findtext('Number', ''))
                    elements_inputs[inp_mg].update({0: device_info})

        if onesheet:
            label_inputs = "Meldergruppen"
            label_outputs = "Steuergruppen"
        else:
            label_inputs = f"{child.attrib['Type']}_{panel_number}_Meldergruppen"
            label_outputs = f"{child.attrib['Type']}_{panel_number}_Steuergruppen"

        sheets_dict[label_inputs].update(sort_elements(elements_inputs))
        sheets_dict[label_outputs].update(sort_elements(elements_outputs))

    if onesheet:
        sheets_dict['Meldergruppen'] = sort_elements(sheets_dict['Meldergruppen'])
        sheets_dict['Steuergruppen'] = sort_elements(sheets_dict['Steuergruppen'])

    return sheets_dict, group_labels


class Device(BaseDevice):
    long_name = 'Esser IQ8control (CSV)'
    short_name = 'IQ8_CSV'
    codepage = 'cp1252'
    # Die IQ8 liefert über die serielle Schnittstelle CP850 (DOS), beim
    # Datei-Export hingegen CP1252.
    serial_codepage = 'cp850'
    openlog_codepage = ('utf16', 'utf-8', 'cp1252', 'latin_1', 'cp850')
    columns = COLUMNS
    events = DEVICE_EVENTS
    default_service_filter = []
    column_for_event_filter = 2
    _can_fill_service: bool = True
    _can_create_mg_list: bool = True
    _can_create_reviewer_report: bool = False
    _can_create_statistic: bool = True
    _can_read_serial: bool = True
    wildcard = (
        "Alle unterstützen Dateien (csv, log, txt)|*.csv;*.CSV;*.log;*.LOG;*.txt;*.TXT|"
        "IQ8control Ereignisspeicher (*.csv)|*.csv;*.CSV|"
        "Serielle Logdateien (*.log, *.txt)|*.log;*.LOG;*.txt;*.TXT|"
        "Alle Dateien (*.*)|*.*"
    )

    @staticmethod
    def get_module_name():
        return __package__

    @staticmethod
    def get_device_menu():
        mnu = wx.Menu()
        mnu.Append(
            id=int(ids.ID_NEW_SHEET_DEVICE),
            helpString='Wartungstabelle aus Anlagenprogrammierung erstellen',
            item='Wartungstabelle aus Anlagenprogrammierung erstellen',
            kind=wx.ITEM_NORMAL
        )
        mnu.Append(
            id=int(ids.ID_MG_LIST_FROM_CONFIG),
            helpString='Gruppenübersicht aus Anlagenprogrammierung erstellen',
            item='Gruppenübersicht aus Anlagenprogrammierung erstellen',
            kind=wx.ITEM_NORMAL
        )
        mnu.Append(
            id=int(ids.ID_STATISTIC),
            helpString='Statistik aus Anlagenprogrammierung erstellen',
            item='Statistik aus Anlagenprogrammierung erstellen',
            kind=wx.ITEM_NORMAL
        )
        return mnu

    @staticmethod
    def get_new_sheet_popup(tb):
        bmp = get_bitmap('empty.png')
        return [
            tb.AddSeparator(),
            tb.AddSimpleTool(
                tool_id=ids.ID_NEW_SHEET_DEVICE,
                label='Wartungstabelle aus Anlagenprogrammierung erstellen',
                bitmap=bmp,
                short_help_string='Wartungstabelle aus Anlagenprogrammierung erstellen',
                kind=aui.ITEM_NORMAL
            ),
            tb.AddSimpleTool(
                tool_id=ids.ID_MG_LIST_FROM_CONFIG,
                label='Gruppenübersicht aus Anlagenprogrammierung erstellen',
                bitmap=bmp,
                short_help_string='Gruppenübersicht aus Anlagenprogrammierung erstellen',
                kind=aui.ITEM_NORMAL
            ),
            tb.AddSimpleTool(
                tool_id=ids.ID_STATISTIC,
                label='Statistik aus Anlagenprogrammierung erstellen',
                bitmap=bmp,
                short_help_string='Statistik aus Anlagenprogrammierung erstellen',
                kind=aui.ITEM_NORMAL
            ),
        ]

    def prepare_for_loglist(self, item: dict) -> dict:
        item = item.copy()
        for k, v in item.items():
            if v is None:
                item[k] = ''

        # Ensure 'ereignis' and 'event' exist to avoid KeyErrors in LoglistDV
        if 'ereignis' not in item:
            item['ereignis'] = ''
        if 'event' not in item:
            item['event'] = ''

        if 'datum' in item and item['datum']:
            try:
                parts = item['datum'].split('.')
                d = int(parts[0])
                m = int(parts[1]) - 1
                if len(parts) > 2 and parts[2] and len(parts[2]) >= 2:
                    y = int(parts[2])
                    if y < 100:
                        y += 2000
                else:
                    y = self.relativ_to_date.GetYear()
                    if m > self.relativ_to_date.GetMonth():
                        y -= 1

                if 0 <= m <= 11 and 1 <= d <= wx.DateTime.GetNumberOfDays(m, y):
                    item['datum'] = wx.DateTime().FromDMY(day=d, month=m, year=y)
                else:
                    item['datum'] = wx.DateTime()  # Invalid date
                    logger.warning(f"Ungültiges Datum in Esser_IQ8: {item.get('datum')!r}")
            except (ValueError, IndexError):
                logger.error(f'Datumsfehler in Esser_IQ8: {item!r}')
                item['datum'] = wx.DateTime()
        else:
            item['datum'] = wx.DateTime()

        if 'uhrzeit' in item:
            item['uhrzeit'] = self.timestring_to_wx_date(item['uhrzeit'])
        else:
            item['uhrzeit'] = wx.DateTime()

        return item

    @staticmethod
    def get_mg_em_from_entry(entry):
        mg = entry.get('gruppe', None)
        if mg and isinstance(mg, str):
            try:
                mg = int(float(mg))
            except ValueError:
                pass
        em = entry.get('melder', None)
        if em and isinstance(em, str):
            try:
                em = int(float(em))
            except ValueError:
                pass
        return mg, em

    def create_servicefile(self, gui_xlbook: Book):
        return self.do_with_topo_data(gui_xlbook, self.do_create_servicefile)

    def create_mg_list(self, gui_xlbook: Book):
        return self.do_with_topo_data(gui_xlbook, self.do_create_mg_list)

    def create_statistic(self, gui_xlbook: Book):
        return self.do_with_topo_data(gui_xlbook, self._do_create_statistic, no_merge=True)

    def do_with_topo_data(self, gui_xlbook: Book, func: Callable, no_merge=False):
        wildcard = "Topologiedaten (*.xml)|*.xml"
        dlg = wx.FileDialog(
            parent=None,
            message="Exportierte Topologiedaten auswählen...",
            wildcard=wildcard,
            defaultDir=self.config.last_path,
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST
        )
        rc = dlg.ShowModal()
        topo_xml = dlg.GetPath()
        self.config.last_path = dlg.GetDirectory()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return False

        try:
            topo: etree.ElementTree = etree.parse(topo_xml)
            root = topo.getroot()
            assert root.tag == 'TopologyImportExport'
        except AssertionError:
            dlg = wx.MessageDialog(
                parent=None,
                message='Die Datei enthält keine Topologiedaten '
                        'oder ist defekt.',
                caption='Fehler',
                style=wx.OK | wx.ICON_EXCLAMATION
            )
            dlg.ShowModal()
            return False

        func(gui_xlbook, *get_panel_data(topo, no_merge))
        return True

    @staticmethod
    def do_create_mg_list(gui_xlbook: Book, sheets, group_labels):
        def count(the_set, the_list):
            cnt = 0
            for x in the_set:
                cnt += the_list.count(x)
            return cnt

        dkm = {'DKM'}
        opt = {'OPT', 'OPT/Akustik'}
        thermo = {'TDIFF', 'TMAX'}
        multi = {'O²T', 'O²T/Akustik', 'OT', 'OTI', 'OTG'}
        ak = {'IQ8 Sounder', 'OPT/Akustik', 'O²T/Akustik'}
        other = dkm | opt | thermo | multi | ak

        dc = wx.MemoryDC()

        one_node = len(sheets) == 2
        for label in sheets:
            sheet = sheets[label]

            groups = dict()
            for grp in sheet:
                for item in sheet[grp]:
                    try:
                        groups[grp].append(sheet[grp][item]['Type'])
                    except KeyError:
                        groups[grp] = [sheet[grp][item]['Type']]

            if one_node:
                gui_xlbook.add_sheet(
                    label=label,
                    nrows=len(groups) + 2,
                    ncols=9
                )
            else:
                zentralen_typ, zentralen_nr, gruppenart = label.split('_')
                gui_xlbook.add_sheet(
                    label=gruppenart if one_node else f"Zentrale {zentralen_nr} {gruppenart}",
                    nrows=len(groups) + 2,
                    ncols=9
                )

            gui_xlbook.SetValueAutoType(0, 0, 'MG')
            gui_xlbook.SetValueAutoType(0, 1, 'Anzahl Gesamt')
            gui_xlbook.SetValueAutoType(0, 2, 'DKM')
            gui_xlbook.SetValueAutoType(0, 3, 'Optisch')
            gui_xlbook.SetValueAutoType(0, 4, 'Thermo')
            gui_xlbook.SetValueAutoType(0, 5, 'Multi')
            gui_xlbook.SetValueAutoType(0, 6, 'Akustik')
            gui_xlbook.SetValueAutoType(0, 7, 'Andere')
            gui_xlbook.SetValueAutoType(0, 8, 'Gruppentext')
            gui_xlbook.SetColAlignment(0, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(1, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(2, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(3, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(4, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(5, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(6, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(7, wx.ALIGN_LEFT, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(8, wx.ALIGN_LEFT, wx.ALIGN_INVALID)

            row = 0
            for grp, item in groups.items():
                row += 1
                gui_xlbook.SetValueAutoType(row, 0, grp)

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
                    gui_xlbook.SetValueAutoType(row, 1, cnt_all)
                    # add(gruppenart, grp, 'gesamt', cnt_all)
                if cnt_dkm:
                    gui_xlbook.SetValueAutoType(row, 2, cnt_dkm)
                    # add(gruppenart, grp, 'dkm', cnt_dkm)
                if cnt_opt:
                    gui_xlbook.SetValueAutoType(row, 3, cnt_opt)
                    # add(gruppenart, grp, 'opt', cnt_opt)
                if cnt_thermo:
                    gui_xlbook.SetValueAutoType(row, 4, cnt_thermo)
                    # add(gruppenart, grp, 'thermo', cnt_thermo)
                if cnt_multi:
                    gui_xlbook.SetValueAutoType(row, 5, cnt_multi)
                    # add(gruppenart, grp, 'multi', cnt_multi)
                if cnt_ak:
                    gui_xlbook.SetValueAutoType(row, 6, cnt_ak)
                    # add(gruppenart, grp, 'akustik', cnt_ak)
                if cnt_set:
                    txt = ''
                    for i in cnt_set:
                        txt += f'{item.count(i)} {i}\n'
                        # add(gruppenart, grp, 'other', {i: item.count(i)})
                    gui_xlbook.SetValueAutoType(row, 7, txt.strip())
                    gui_xlbook.SetRowSize(
                        row=row,
                        height=dc.GetMultiLineTextExtent(txt.strip()).GetHeight() + 2
                    )
                try:
                    # mit Gruppentext
                    gui_xlbook.SetValueAutoType(row, 8, group_labels[grp])
                except KeyError:
                    # kein Gruppentext
                    pass
            wx.CallAfter(gui_xlbook.AutoSizeColumns)

    @staticmethod
    def do_create_servicefile(gui_xlbook: Book, sheets: dict, group_labels: dict):
        year = wx.DateTime().GetCurrentYear()
        for label, groups in sheets.items():
            cnt = 0
            for grp in groups:
                cnt += len(groups[grp])
            gui_xlbook.add_sheet(label, cnt + 1, 12)

            gui_xlbook.SetValueAutoType(0, 0, 'MG')
            gui_xlbook.SetValueAutoType(0, 1, 'EM')
            gui_xlbook.SetValueAutoType(0, 2, 'Typ')
            gui_xlbook.SetValueAutoType(0, 3, 'Ein-/Ausgang von Element')
            gui_xlbook.SetValueAutoType(0, 4, 'Ring')
            gui_xlbook.SetValueAutoType(0, 5, 'Adresse')
            gui_xlbook.SetValueAutoType(0, 6, 'Gruppentext')
            gui_xlbook.SetValueAutoType(0, 7, 'Meldertext')
            gui_xlbook.SetValueAutoType(0, 8, '1.Q %d' % year)
            gui_xlbook.SetValueAutoType(0, 9, '2.Q %d' % year)
            gui_xlbook.SetValueAutoType(0, 10, '3.Q %d' % year)
            gui_xlbook.SetValueAutoType(0, 11, '4.Q %d' % year)
            gui_xlbook.SetColAlignment(0, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(1, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(2, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(3, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(4, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(5, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(8, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(9, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(10, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
            gui_xlbook.SetColAlignment(11, wx.ALIGN_CENTER, wx.ALIGN_INVALID)

            row = 1
            for mg in groups:
                for em, device_info in groups[mg].items():
                    gui_xlbook.SetValueAutoType(row, 0, mg)  # MG
                    gui_xlbook.SetValueAutoType(row, 1, em)  # EM
                    gui_xlbook.SetValueAutoType(row, 2, device_info['Type'])  # Typ
                    gui_xlbook.SetValueAutoType(row, 3, device_info.get('DeviceZoneNumer', ''))  # MG-EM von Gerät
                    gui_xlbook.SetValueAutoType(row, 4, device_info['LoopNumber'])  # Ring
                    gui_xlbook.SetValueAutoType(row, 5, device_info['PositionOnLoop'])  # Adresse
                    gui_xlbook.SetValueAutoType(row, 6, group_labels.get(mg, ''))  # Gruppentext
                    gui_xlbook.SetValueAutoType(row, 7, device_info['Label'])  # Meldertext
                    row += 1

            gui_xlbook.AutoSizeColumns()

    @staticmethod
    def _do_create_statistic(gui_xlbook: Book, sheets: dict, group_labels: dict):
        statistic = dict()
        statistic['Gesamt'] = dict()
        lines = 1
        for label, groups in sheets:
            lines += 2
            statistic[node] = [dict()]
            for element in sheets[node][0]:
                try:
                    statistic['Gesamt'][element[TYP]] += 1
                except KeyError:
                    statistic['Gesamt'][element[TYP]] = 1
                    lines += 1

                try:
                    statistic[node][0][element[TYP]] += 1
                except KeyError:
                    statistic[node][0][element[TYP]] = 1
                    lines += 1

                try:
                    loop = statistic[node][int(element[LOOP])]
                    try:
                        loop[element[TYP]] += 1
                    except KeyError:
                        loop[element[TYP]] = 1
                        lines += 1
                except IndexError:
                    statistic[node].append({element[TYP]: 1})
                    lines += 1

        def make_bold(nrow, ncol):
            fnt = gui_xlbook.GetCellFont(nrow, ncol)
            if fnt.GetWeight() != wx.FONTWEIGHT_BOLD:
                fnt.SetWeight(wx.FONTWEIGHT_BOLD)
            else:
                fnt.SetWeight(wx.FONTWEIGHT_NORMAL)
            gui_xlbook.SetCellFont(nrow, ncol, fnt)

        gui_xlbook.add_sheet(
            label='Statistik',
            nrows=lines + 10,
            ncols=10
        )

        row = 0
        gui_xlbook.SetColAlignment(3, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        gui_xlbook.SetValueAutoType(row, 0, 'Gesamt Anlage')
        make_bold(row, 0)
        elements = sorted(statistic['Gesamt'], key=locale.strxfrm)
        for item in elements:
            row += 1
            gui_xlbook.SetValueAutoType(row, 1, item)
            gui_xlbook.SetValueAutoType(row, 2, statistic["Gesamt"][item])
            gui_xlbook.SetCellAlignment(row, 2, wx.ALIGN_CENTER, wx.ALIGN_INVALID)
        statistic.pop('Gesamt')
        nodes = sorted(statistic, key=locale.strxfrm)

        for node in nodes:
            row += 2
            gui_xlbook.SetValueAutoType(row, 0, node)
            make_bold(row, 0)
            for loop in range(len(statistic[node])):
                row += 1
                gui_xlbook.SetValueAutoType(row, 1, 'Gesamt Zentrale' if loop == 0 else f'\tRing {loop}')
                elements = sorted(statistic[node][loop], key=locale.strxfrm)
                for item in elements:
                    row += 1
                    gui_xlbook.SetValueAutoType(row, 2, item)
                    gui_xlbook.SetValueAutoType(row, 3, statistic[node][loop][item])
        wx.CallAfter(gui_xlbook.AutoSizeColumns)

