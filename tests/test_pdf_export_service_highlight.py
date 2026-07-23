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


def test_shades_from_colors_maps_hex_to_color():
    from reportlab.lib import colors
    shades = _ServiceRowHighlighter.shades_from_colors(
        {0: '#FF0000', 2: colors.HexColor('#00FF00')}, 4)
    assert shades[0] == colors.HexColor('#FF0000')
    assert shades[2] == colors.HexColor('#00FF00')
    assert 1 not in shades and 3 not in shades


def test_shades_from_colors_ignores_out_of_range_and_none():
    shades = _ServiceRowHighlighter.shades_from_colors(
        {0: '#FF0000', 5: '#00FF00', 1: None}, 3)
    assert list(shades.keys()) == [0]


def test_shades_from_colors_alternate_same_color_consecutive():
    from reportlab.lib import colors
    # 0,1,2 alle rot -> hell, abgedunkelt, hell
    shades = _ServiceRowHighlighter.shades_from_colors(
        {0: '#FF0000', 1: '#FF0000', 2: '#FF0000'}, 3)
    base = colors.HexColor('#FF0000')
    dark = _ServiceRowHighlighter._darken(base)
    assert shades[0] == base
    assert shades[1] == dark
    assert shades[2] == base
    # Die abgedunkelte Variante ist dunkler als das Original.
    assert dark.red < base.red or dark.green < base.green or dark.blue < base.blue


def test_shades_from_colors_no_darken_when_color_changes():
    from reportlab.lib import colors
    # Aufeinanderfolgend, aber unterschiedliche Farben -> keine Abdunklung.
    shades = _ServiceRowHighlighter.shades_from_colors(
        {0: '#FF0000', 1: '#00FF00', 2: '#FF0000'}, 3)
    assert shades[0] == colors.HexColor('#FF0000')
    assert shades[1] == colors.HexColor('#00FF00')
    assert shades[2] == colors.HexColor('#FF0000')


def test_shades_from_colors_gap_resets_alternation():
    from reportlab.lib import colors
    base = colors.HexColor('#FF0000')
    dark = _ServiceRowHighlighter._darken(base)
    # Run 0,1 (hell, dunkel); Luecke bei 2; Run 3,4 (hell, dunkel).
    shades = _ServiceRowHighlighter.shades_from_colors(
        {0: '#FF0000', 1: '#FF0000', 3: '#FF0000', 4: '#FF0000'}, 5)
    assert shades[0] == base
    assert shades[1] == dark
    assert 2 not in shades
    assert shades[3] == base
    assert shades[4] == dark


def test_export_pdf_with_row_colors_creates_valid_pdf(tmp_path):
    header = ['Datum', 'Uhrzeit', 'Ereignis']
    rows = [
        ['21.04.2026', '12:00:00', 'FEUER'],
        ['21.04.2026', '12:00:01', 'STÖRUNG'],
        ['21.04.2026', '12:00:02', 'FEUER'],
    ]
    out = tmp_path / 'export_row_colors.pdf'
    export_pdf(str(out), header, rows, meta_title='Test',
               row_colors={0: '#FF0000', 2: '#00FF00'})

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
