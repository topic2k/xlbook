# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

# https://github.com/mkleehammer/pyodbc/wiki/Connecting-to-Microsoft-Access
#
# https://stackoverflow.com/questions/25596737/working-
# with-an-access-database-in-python-on-non-windows-platform-linux-or-mac
#
# https://www.connectionstrings.com/using-jet-in-64-bit-environments/

# "Microsoft Access Driver (*.mdb)" - This is the older 32-bit "Jet" ODBC driver.
# "Microsoft Access Driver (*.mdb, *.accdb)" - This is the newer "ACE" ODBC driver.
# https://www.microsoft.com/de-DE/download/details.aspx?id=13255
# https://www.microsoft.com/en-US/download/details.aspx?id=13255
#
# The easiest way to check if one of the Microsoft Access ODBC drivers is
# available to your Python environment (on Windows) is to do
#
# >>> import pyodbc
# >>> [x for x in pyodbc.drivers() if x.startswith('Microsoft Access Driver')]
#
# If you see an empty list then you are running 64-bit Python and you need to
# install the 64-bit version of the "ACE" driver. If you only see ['Microsoft Access Driver (*.mdb)'] and
# you need to work with an .accdb file then you need to install the 32-bit version of the "ACE" driver.

try:
    import pyodbc
except ImportError:
    import pypyodbc as pyodbc
import wx
from wx.lib.agw.ultimatelistctrl import ULC_FORMAT_CENTER, ULC_FORMAT_LEFT
from ...gui.dialogs import UltimateCheckListDialog


NW_TYPE_SINGLE = 0
NW_TYPE_HZUZ = 1
NW_TYPE_ID2 = 2
NETWORK_TYPES = {
    NW_TYPE_SINGLE: 'Einzelzentrale',
    NW_TYPE_HZUZ: 'HZ/UZ-Netzwerk',
    NW_TYPE_ID2: 'ID²-Netzwerk'
}


# noinspection SqlNoDataSourceInspection
class NF3000Config:
    def _check_driver(self):
        drv = [x for x in pyodbc.drivers() if x.startswith('Microsoft Access Driver')]
        if drv:
            return True
        dlg = wx.MessageDialog(
            parent=None,
            message='Um Daten aus der Anlagenprogrammierung auslesen zu können,'
            'wird ein Microsoft Access Treiber benötigt. Dieser ist frei verfügbar:'
            '\nhttps://www.microsoft.com/de-DE/download/details.aspx?id=13255'
            # '\nfür 32-Bit-Betriebssystem: '
            # 'https://download.microsoft.com/download/0/6/A/06AD225D-42E3-4A58-A35C-71CCF694C9C6/AccessDatabaseEngine.exe'
            # '\nfür 64-Bit-Betriebssystem: '
            # 'https://download.microsoft.com/download/0/6/A/06AD225D-42E3-4A58-A35C-71CCF694C9C6/AccessDatabaseEngine_X64.exe'
            ,
            caption='Hinweis',
            style=wx.OK | wx.CANCEL,
        )
        dlg.SetOKLabel('Downloadseite')
        rc = dlg.ShowModal()
        if rc == wx.ID_OK:
            import webbrowser
            webbrowser.open('https://www.microsoft.com/de-DE/download/details.aspx?id=13255')
        dlg.Destroy()
        return False

    def get_elements(self, database):
        if not self._check_driver():
            return

        # connect to the database
        conn_str = 'DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};' \
                   f'DBQ={database};'
        conn = pyodbc.connect(conn_str)

        # create a cursor
        cursor = conn.cursor()

        # Datenbank version prüfen
        sql = 'SELECT DbVersion FROM tblDbVersion'
        try:
            cursor.execute(sql)
        except pyodbc.DatabaseError:
            print(f'Keine Versionsinfo in Programmierdatei {repr(database)}')
        else:
            dbver = cursor.fetchone()
            if dbver.DbVersion != '1.1':
                dlg = wx.MessageDialog(
                    parent=None,
                    message='Die Funktion wurde mit dieser Version der '
                            'Datenbank nicht geprüft. Es könnte zu '
                            'Fehlfunktionen kommen.\n'
                            'Dennoch fortfahren?',
                    style=wx.OK | wx.CANCEL | wx.ICON_INFORMATION
                )
                rc = dlg.ShowModal()
                if rc == wx.ID_CANCEL:
                    return rc

        # Informationen über Anlagen holen
        sql = 'SELECT PanelId, Description, NetworkType, ' \
              'UseNetworkZones FROM tblPanelHeader'
        cursor.execute(sql)

        sheets = {}
        if cursor.rowcount == 0:
            # Keine Anlagendaten vorhanden !?
            # close the cursor and connection
            cursor.close()
            conn.close()
            del conn
            return wx.NOT_FOUND
        elif cursor.rowcount > 1:
            # Mehr als eine Anlage, also abfragen welche Anlagendaten und ob
            # eine Tabelle oder eine per Anlage erstellt werden soll.
            panel_headers = cursor.fetchall()
            panels, one_sheet = self.panel_multiple_choice_dialog(
                conn, panel_headers)

            if panels == wx.ID_CANCEL or not panels:
                # close the cursor and connection
                cursor.close()
                conn.close()
                del conn
                return wx.ID_CANCEL

            sheet_label = panels[0]['Bezeichnung']
            for panel in panels:
                elements, zones = self.get_elements_from_panel(
                    cursor,
                    panel['PanelId'],
                    panel['NetworkType'],
                    panel['UseNetworkZones']
                )
                if one_sheet:
                    v = sheets.get(sheet_label, None)
                    if v:
                        all_elements = v[0]
                        all_elements.extend(elements)
                        all_elements.sort()
                        all_zones = v[1]
                        all_zones.update(zones)
                        sheets.update({sheet_label: [all_elements, all_zones]})
                    else:
                        sheets.update({sheet_label: [elements, zones]})
                else:
                    sheets.update({panel['Bezeichnung']: [elements, zones]})
        else:
            # Nur eine Anlage in der Datei vorhanden
            panel_headers = cursor.fetchone()
            print(panel_headers)
            elements, zones = self.get_elements_from_panel(
                cursor,
                panel_headers.PanelId,
                panel_headers.NetworkType,
                panel_headers.UseNetworkZones
            )
            sheets.update({panel_headers.Description: [elements, zones]})

        # close the cursor and connection
        cursor.close()
        conn.close()
        del conn
        return sheets

    @staticmethod
    def get_elements_from_panel(cur, panel_nr, nw_type, network_zones):
        # Melder/-gruppen auslesen
        sql = f'SELECT * FROM tblDevices WHERE PanelId={panel_nr} ' \
              f'AND NetworkType={nw_type} ORDER BY '
        if network_zones:
            sql += 'NetworkZoneNum, ZoneRefNum'
        else:
            sql += 'InternalZoneNum, DeviceID'
        cur.execute(sql)
        if cur.rowcount == 0:
            # Keine Ringelemente vorhanden in der Anlage
            return [], {}
        devs = cur.fetchall()
        elements = []
        for dev in devs:
            ring = dev.DeviceID / 100 + 1
            adr = dev.DeviceID % 100
            mg = dev.NetworkZoneNum if network_zones else dev.InternalZoneNum
            em = dev.ZoneRefNum if network_zones else adr
            # MG, EM, UMG, Typ, Ring, Adr, Meldertext
            elements.append(
                (  # TODO: change to namedlist, dict, class, etc.
                    mg, em, dev.CellNumber,
                    dev.PhysicalDevType, ring,
                    adr, dev.Description
                )
            )

        if network_zones:
            sql = f'SELECT Description, NetworkZoneID FROM ' \
                  f'tblZoneReference WHERE PanelId={panel_nr} AND NetworkType={nw_type} ' \
                  f'ORDER BY NetworkZoneId'
        else:
            sql = f'SELECT Description, LocalZoneID FROM ' \
                  f'tblZoneReference WHERE PanelId={panel_nr} AND NetworkType={nw_type} ' \
                  f'ORDER BY LocalZoneID'

        cur.execute(sql)
        all_mg = cur.fetchall()
        zones = {}
        for mg in all_mg:
            txt = mg.Description if mg.Description else ''
            nr = mg.NetworkZoneID if network_zones else mg.LocalZoneID
            # MG: Gruppentext
            zones.update({nr: txt})

        return elements, zones

    @staticmethod
    def panel_multiple_choice_dialog(conn, panel_headers):
        tbl_net_settings = conn.cursor()
        panels = []
        for panel in panel_headers:
            sql = f'SELECT StationName, Address FROM tblNetworkSetting ' \
                  f'WHERE PanelId={panel.PanelId} ' \
                  f'AND NetworkType={panel.NetworkType}'
            tbl_net_settings.execute(sql)
            net_settings = tbl_net_settings.fetchall()
            if tbl_net_settings.rowcount > 1 and panel.NetworkType == 1:
                sql = f'SELECT StationName, Address FROM tblNetworkSetting ' \
                      f'WHERE PanelId={panel.PanelId} ' \
                      f'AND NetworkType={panel.NetworkType} ' \
                      f'AND Address=0'
                tbl_net_settings.execute(sql)
                net_settings = tbl_net_settings.fetchall()
            if tbl_net_settings.rowcount > 0:
                nwname = net_settings[0].StationName
                nwaddress = str(net_settings[0].Address)
            else:
                nwname = nwaddress = ''

            panels.append({
                'PanelId': panel.PanelId,
                'Bezeichnung': panel.Description,
                'NetworkType': panel.NetworkType,
                'Netzwerk-Typ': NETWORK_TYPES[panel.NetworkType],
                'UseNetworkZones': bool(panel.UseNetworkZones),
                'Bezeichnung im Netzwerk': nwname,
                'Adresse': nwaddress,
            })
        tbl_net_settings.close()

        columns = [
            ['Bezeichnung', ULC_FORMAT_LEFT],
            ['Netzwerk-Typ', ULC_FORMAT_LEFT],
            ['Bezeichnung im Netzwerk', ULC_FORMAT_LEFT],
            ['Adresse', ULC_FORMAT_CENTER],
            ['PanelId', ULC_FORMAT_CENTER],
        ]
        dlg = PanelsDialog(
            None,
            columns,
            panels,
            title='ATLogger',
            message='In der Datenbank sind mehrere Anlagen vorhanden.'
                    '\nWählen sie eine oder mehrere aus.'
        )
        rc = dlg.ShowModal()
        if rc == wx.ID_OK:
            return dlg.get_checked(), dlg.get_value()
        else:
            return wx.ID_CANCEL, False


class PanelsDialog(UltimateCheckListDialog):
    def __init__(
        self,
        parent,
        columns,
        choices,
        wxid=wx.ID_ANY,
        message='',
        title='',
        pos=wx.DefaultPosition,
        size=wx.DefaultSize,
        style=wx.DEFAULT_DIALOG_STYLE,
        name=wx.DialogNameStr
    ):
        super().__init__(
            parent=parent,
            columns=columns,
            choices=choices,
            id=wxid,
            message=message,
            title=title,
            pos=pos,
            size=size,
            style=style | wx.RESIZE_BORDER,
            name=name
        )
        self.btn_one = None
        self.create_gui(
            message=message,
            choices=self._init_choices,
            columns=self._init_columns
        )
        self.expand_gui()
        self.check_nw_type_panels(2)

    def expand_gui(self):
        szr_main = self.GetSizer()

        szr = wx.BoxSizer(wx.HORIZONTAL)
        btn = wx.Button(self, wx.ID_ANY, NETWORK_TYPES[0])
        btn.Bind(wx.EVT_BUTTON, self.check_single_panels)
        szr.Add(btn, 0, wx.ALL, 5)
        btn = wx.Button(self, wx.ID_ANY, NETWORK_TYPES[2])
        btn.Bind(wx.EVT_BUTTON, self.check_id2_net_panels)
        szr.Add(btn, 0, wx.ALL, 5)
        btn = wx.Button(self, wx.ID_ANY, NETWORK_TYPES[1])
        btn.Bind(wx.EVT_BUTTON, self.check_hzuz_panels)
        szr.Add(btn, 0, wx.ALL, 5)
        szr_main.Insert(2, szr, 0, wx.ALIGN_CENTER)

        szr = wx.BoxSizer(wx.VERTICAL)
        btn = wx.RadioButton(
            parent=self,
            id=wx.ID_ANY,
            label='Pro Anlage eine Tabelle erstellen.'
        )
        szr.Add(btn, 0, wx.ALL, 5)
        self.btn_one = wx.RadioButton(
            parent=self,
            id=wx.ID_ANY,
            label='Alle Anlagen in einer Tabelle zusammenfassen.'
        )
        self.btn_one.SetValue(True)
        szr.Add(self.btn_one, 0, wx.ALL, 5)
        szr_main.Insert(3, szr, 0, wx.ALIGN_CENTER)
        self.Fit()

    def check_id2_net_panels(self, event):
        event.Skip()
        self.check_nw_type_panels(NW_TYPE_ID2)

    def check_single_panels(self, event):
        event.Skip()
        self.check_nw_type_panels(NW_TYPE_SINGLE)

    def check_hzuz_panels(self, event):
        event.Skip()
        self.check_nw_type_panels(NW_TYPE_HZUZ)

    def check_nw_type_panels(self, nwtype):
        for idx in range(self.checklist.GetItemCount()):
            item = self.checklist.GetItem(
                idx, self.checklist.columns.index('Netzwerk-Typ')
            )
            # noinspection PyProtectedMember
            self.checklist._mainWin.CheckItem(
                self.checklist.GetItem(idx),
                item.GetText() == NETWORK_TYPES[nwtype]
            )
        self.checklist.Refresh()

    def get_value(self):
        return self.btn_one.GetValue()
