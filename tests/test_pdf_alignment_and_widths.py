# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Regressionstests fuer den PDF-Export:

1. Die Spalten-Ausrichtung (links/zentriert/rechts) wird beim Export
   beruecksichtigt (``ATLColumn.align`` -> Paragraph-Alignment).
2. Beim Bearbeiten der PDF-Spalten (``ColumnsDialog`` mit
   ``read_header_widths=False``) bleiben die bereits gesetzten
   Spaltenbreiten erhalten (werden NICHT aus dem Header ueberschrieben).
"""

import pytest

from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

from atl.gui.pdf_export import export_pdf, _col_alignments


class _Col:
    def __init__(self, cid, align='left', width=80, hidden=False):
        self.id = cid
        self.title = cid
        self.align = align
        self.width = width
        self.hidden = hidden


# ----------------------------------------------------------------------
# Reine Rechenlogik: _col_alignments
# ----------------------------------------------------------------------
def test_col_alignments_maps_visible_columns():
    cols = [
        _Col('a', align='left'),
        _Col('b', align='center'),
        _Col('c', align='right'),
    ]
    aligns = _col_alignments(cols, 3)
    assert aligns == [TA_LEFT, TA_CENTER, TA_RIGHT]


def test_col_alignments_ignores_hidden_columns():
    cols = [
        _Col('a', align='right'),
        _Col('b', align='center', hidden=True),
        _Col('c', align='left'),
    ]
    # Nur 2 sichtbare Spalten -> 2 Ausrichtungen in Reihenfolge der sichtbaren.
    aligns = _col_alignments(cols, 2)
    assert aligns == [TA_RIGHT, TA_LEFT]


def test_col_alignments_defaults_left_without_columns():
    assert _col_alignments(None, 3) == [TA_LEFT, TA_LEFT, TA_LEFT]


def test_col_alignments_defaults_left_on_length_mismatch():
    # Wenn die Anzahl sichtbarer Spalten nicht zum Header passt -> alles links.
    cols = [_Col('a', align='right')]
    assert _col_alignments(cols, 3) == [TA_LEFT, TA_LEFT, TA_LEFT]


def test_col_alignments_unknown_align_falls_back_left():
    cols = [_Col('a', align='justify'), _Col('b', align='')]
    assert _col_alignments(cols, 2) == [TA_LEFT, TA_LEFT]


# ----------------------------------------------------------------------
# End-to-End: export_pdf mit gemischter Ausrichtung
# ----------------------------------------------------------------------
def test_export_pdf_with_mixed_alignment_creates_valid_pdf(tmp_path):
    header = ['Datum', 'Nummer', 'Ereignis']
    rows = [
        ['21.04.2026', '1', 'FEUER'],
        ['21.04.2026', '2', 'STÖRUNG äöü'],
    ]
    cols = [
        _Col('date', align='left', width=100),
        _Col('num', align='right', width=60),
        _Col('event', align='center', width=200),
    ]
    out = tmp_path / 'export_align.pdf'
    export_pdf(str(out), header, rows, meta_title='Test', pdf_columns=cols)

    assert out.is_file()
    assert out.read_bytes().startswith(b'%PDF')


# ----------------------------------------------------------------------
# GUI: ColumnsDialog erhaelt Breiten bei read_header_widths=False
# ----------------------------------------------------------------------
wx = pytest.importorskip('wx')

from atl.gui.dlg_loglist_columns import ColumnsDialog  # noqa: E402
from atl.gui.columns import ATLColumn  # noqa: E402


class _FakeHeaderColumn:
    """Ersatz fuer eine ULC-Header-Spalte mit abweichender Breite."""
    def __init__(self, width):
        self._w = width

    def GetWidth(self):
        return self._w


class _ParentCtrl(wx.Frame):
    """Minimaler wx-Parent mit ``columns`` und ``GetColumn`` fuer den Dialog."""
    def __init__(self):
        super().__init__(None)
        self.columns = [
            ATLColumn(id='date', title='Datum', align='left', width=111),
            ATLColumn(id='time', title='Uhrzeit', align='center', width=222),
            ATLColumn(id='event', title='Ereignis', align='right', width=333),
        ]

    def GetColumn(self, vis_pos):
        # Wuerde beim Uebernehmen der Header-Breiten ganz andere Werte liefern.
        return _FakeHeaderColumn(999)


@pytest.fixture(scope='module')
def app():
    try:
        application = wx.App()
    except Exception as exc:  # pragma: no cover - kein GUI-Backend
        pytest.skip('wx.App konnte nicht erstellt werden: %s' % exc)
    yield application


def test_columns_dialog_preserves_widths_when_not_reading_header(app):
    parent = _ParentCtrl()
    try:
        dlg = ColumnsDialog(parent, label_text='PDF', read_header_widths=False)
        try:
            widths = {c.id: c.width for c in dlg.get_column_defs()}
            # Die urspruenglichen (uebergebenen) Breiten bleiben erhalten.
            assert widths == {'date': 111, 'time': 222, 'event': 333}
            # Die Ausrichtung wird ebenfalls unveraendert durchgereicht.
            aligns = {c.id: c.align for c in dlg.get_column_defs()}
            assert aligns == {'date': 'left', 'time': 'center', 'event': 'right'}
        finally:
            dlg.Destroy()
    finally:
        parent.Destroy()


def test_columns_dialog_reads_header_widths_when_enabled(app):
    parent = _ParentCtrl()
    try:
        dlg = ColumnsDialog(parent, label_text='Loglist', read_header_widths=True)
        try:
            widths = {c.id: c.width for c in dlg.get_column_defs()}
            # Alle sichtbaren Spalten uebernehmen die Header-Breite (999).
            assert widths == {'date': 999, 'time': 999, 'event': 999}
        finally:
            dlg.Destroy()
    finally:
        parent.Destroy()
