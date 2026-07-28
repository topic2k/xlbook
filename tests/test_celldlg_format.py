# -*- coding: utf-8 -*-
# Copyright (C) 2024 Junie

import wx
import pytest

from xlbook.celldlg import _FormatPanel, _FORMAT_TYPE_NAMES
from xlbook.defs import XLBOOK_FORMAT_CUSTOM, XLBOOK_FORMAT_TEXT, XLBOOK_FORMAT_DATE
from xlbook.xlcell import XLCell


@pytest.fixture(scope='module')
def wx_app():
    app = wx.App()
    yield app


def _custom_index():
    for i, (_, v) in enumerate(_FORMAT_TYPE_NAMES):
        if v == XLBOOK_FORMAT_CUSTOM:
            return i
    raise AssertionError("Benutzerdefiniert fehlt in _FORMAT_TYPE_NAMES")


def _make_panel(wx_app, format_type):
    frame = wx.Frame(None)
    cell = XLCell()
    cell.format_type = format_type
    panel = _FormatPanel(frame, cell)
    return frame, panel


def test_fmt_str_disabled_for_non_custom(wx_app):
    frame, panel = _make_panel(wx_app, XLBOOK_FORMAT_TEXT)
    try:
        assert not panel._fmt_str.IsEnabled()
        # Formatstring darf ohne Benutzeraktion nicht als geändert gelten.
        assert not panel.is_format_str_changed()
    finally:
        frame.Close()


def test_fmt_str_enabled_and_used_for_custom(wx_app):
    frame, panel = _make_panel(wx_app, XLBOOK_FORMAT_CUSTOM)
    try:
        assert panel._fmt_str.IsEnabled()
        # Bei Benutzerdefiniert wird der Wert immer als Formatstring verwendet.
        assert panel.is_format_str_changed()
        assert panel.is_custom_format()
    finally:
        frame.Close()


def test_switch_to_custom_enables_field(wx_app):
    frame, panel = _make_panel(wx_app, XLBOOK_FORMAT_TEXT)
    try:
        assert not panel._fmt_str.IsEnabled()
        panel._fmt_choice.SetSelection(_custom_index())
        panel._on_type_changed(None)
        assert panel._fmt_str.IsEnabled()
        assert panel.is_format_str_changed()
    finally:
        frame.Close()


def test_date_preset_custom_entry_enables_field(wx_app):
    # Datum-Zelle mit einem konkreten Preset-Formatstring: der passende
    # Preset (Index > 0) ist vorgewählt, das Feld ist deaktiviert.
    frame = wx.Frame(None)
    try:
        cell = XLCell()
        cell.format_type = XLBOOK_FORMAT_DATE
        cell.format_str = "DD.MM.YYYY"
        panel = _FormatPanel(frame, cell)
        assert panel._preset_choice.GetSelection() > 0
        assert not panel._fmt_str.IsEnabled()
        assert not panel.is_format_str_changed()

        # Preset "(benutzerdefiniert)" (Index 0) wählen -> Feld aktiv + benutzt.
        panel._preset_choice.SetSelection(0)
        panel._on_preset_changed(None)
        assert panel._fmt_str.IsEnabled()
        assert panel.is_format_str_changed()
    finally:
        frame.Close()
