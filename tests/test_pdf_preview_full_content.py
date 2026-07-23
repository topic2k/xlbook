# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Regressionstest: Die WYSIWYG-Vorschau des PDF-Exports darf den Inhalt NICHT
mehr auf eine feste Zeilenanzahl begrenzen, damit die tatsächliche Anzahl
Seiten ersichtlich ist.

Frueher schnitt ``_pdf_preview_provider`` die Daten auf 40 Zeilen zu
(``data_objects[:40]``); dadurch zeigte die Vorschau nie die echte Seitenzahl.
Jetzt (``max_rows=None``) werden alle Zeilen beruecksichtigt.
"""

import pytest

wx = pytest.importorskip('wx')

from atl.gui.loglistctrl import LoglistDV


class _FakeCol:
    def __init__(self, cid):
        self.id = cid
        self.title = cid
        self.hidden = False


class _FakeCtrl:
    """Duck-Type mit genau den Methoden, die der Provider benoetigt."""

    def _pdf_columns_data(self, sample, pdf_columns):
        header = ['Ereignis']
        rows = [[str(obj)] for obj in sample]
        return header, rows

    def _row_colors_for(self, sample, event_colors):
        return None


def test_preview_provider_uses_all_rows_by_default():
    # 250 Beispieldaten -> ohne Begrenzung muessen alle in die Vorschau.
    data = list(range(250))
    provider = LoglistDV._pdf_preview_provider(_FakeCtrl(), data)
    header, rows, row_colors = provider([_FakeCol('event')], None)
    assert header == ['Ereignis']
    assert len(rows) == 250
    assert rows[0] == ['0']
    assert rows[-1] == ['249']


def test_preview_provider_still_honours_explicit_max_rows():
    data = list(range(250))
    provider = LoglistDV._pdf_preview_provider(_FakeCtrl(), data, max_rows=10)
    _header, rows, _rc = provider([_FakeCol('event')], None)
    assert len(rows) == 10
