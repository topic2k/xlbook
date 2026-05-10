# -*- coding: utf-8 -*-

from types import SimpleNamespace

import wx

from atl.devices.Notifier_NF3000.db_reader import NF3000Config


class EmptyPanelHeaderCursor:
    rowcount = -1

    def __init__(self):
        self.executed_sql = None

    def execute(self, sql):
        self.executed_sql = sql

    def fetchall(self):
        return []


def test_build_sheets_returns_not_found_when_panel_header_is_empty():
    cursor = EmptyPanelHeaderCursor()

    result = NF3000Config()._build_sheets(cursor, None)

    assert result == wx.NOT_FOUND
    assert cursor.executed_sql == 'SELECT PanelId, Description, NetworkType, UseNetworkZones FROM tblPanelHeader'


def test_build_multi_panel_sheets_forces_separate_sheets_without_one_sheet_choice():
    config = NF3000Config()
    panel_headers = [
        SimpleNamespace(PanelId=1, Description='BMZ 1', NetworkType=0, UseNetworkZones=False),
        SimpleNamespace(PanelId=2, Description='BMZ 2', NetworkType=0, UseNetworkZones=False),
    ]

    def panel_dialog(_conn, _panel_headers, show_one_sheet_choice=True):
        assert _panel_headers == panel_headers
        assert show_one_sheet_choice is False
        return [
            {'PanelId': 1, 'Bezeichnung': 'BMZ 1', 'NetworkType': 0, 'UseNetworkZones': False},
            {'PanelId': 2, 'Bezeichnung': 'BMZ 2', 'NetworkType': 0, 'UseNetworkZones': False},
        ], True

    def elements(_cursor, panel_id, _network_type, _use_network_zones):
        return [f'Element {panel_id}'], {panel_id: f'Zone {panel_id}'}

    config.panel_multiple_choice_dialog = panel_dialog
    config.get_elements_from_panel = elements

    result = config._build_multi_panel_sheets(
        None, None, panel_headers, show_one_sheet_choice=False
    )

    assert result == {
        'BMZ 1': [['Element 1'], {1: 'Zone 1'}],
        'BMZ 2': [['Element 2'], {2: 'Zone 2'}],
    }