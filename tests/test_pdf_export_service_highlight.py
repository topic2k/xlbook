# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Tests für die rötliche Hervorhebung von Wartungs-/Service-Ereignissen
im PDF-Export (ReportLab TableRenderCB)."""

import pytest

from atl.gui.pdf_export import export_pdf, _ServiceRowHighlighter


SHADE_LIGHT, SHADE_DARK = _ServiceRowHighlighter._SHADES


def test_shades_no_service_rows():
    assert _ServiceRowHighlighter.shades_for_rows(None, 5) == {}
    assert _ServiceRowHighlighter.shades_for_rows([], 5) == {}


def test_shades_single_row_is_light():
    shades = _ServiceRowHighlighter.shades_for_rows([2], 5)
    assert shades == {2: SHADE_LIGHT}


def test_shades_consecutive_rows_alternate():
    # 0,1,2 direkt aufeinanderfolgend -> hell, dunkel, hell
    shades = _ServiceRowHighlighter.shades_for_rows([0, 1, 2], 4)
    assert shades[0] == SHADE_LIGHT
    assert shades[1] == SHADE_DARK
    assert shades[2] == SHADE_LIGHT


def test_shades_non_consecutive_reset_to_light():
    # Lücke zwischen 0 und 2 -> beide starten wieder hell
    shades = _ServiceRowHighlighter.shades_for_rows([0, 2], 4)
    assert shades == {0: SHADE_LIGHT, 2: SHADE_LIGHT}


def test_shades_mixed_runs():
    # Run 0,1 (hell,dunkel); Lücke; Run 3,4,5 (hell,dunkel,hell)
    shades = _ServiceRowHighlighter.shades_for_rows([0, 1, 3, 4, 5], 6)
    assert shades == {
        0: SHADE_LIGHT,
        1: SHADE_DARK,
        3: SHADE_LIGHT,
        4: SHADE_DARK,
        5: SHADE_LIGHT,
    }


def test_export_pdf_with_service_rows_creates_valid_pdf(tmp_path):
    header = ['Datum', 'Uhrzeit', 'Ereignis']
    rows = [
        ['21.04.2026', '12:00:00', 'FEUER'],
        ['21.04.2026', '12:00:01', 'STÖRUNG'],
        ['21.04.2026', '12:00:02', 'FEUER'],
    ]
    out = tmp_path / 'export_service.pdf'
    export_pdf(str(out), header, rows, meta_title='Test', service_rows=[0, 2])

    assert out.is_file()
    data = out.read_bytes()
    assert data.startswith(b'%PDF')
    assert len(data) > 500


def test_export_pdf_without_service_rows_still_works(tmp_path):
    header = ['A', 'B']
    rows = [['1', '2'], ['3', '4']]
    out = tmp_path / 'export_plain.pdf'
    export_pdf(str(out), header, rows)

    assert out.is_file()
    assert out.read_bytes().startswith(b'%PDF')


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
