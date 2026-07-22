# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Tests für die einstellbaren Schriftarten/-größen im PDF-Export
(Kopf-/Fußzeilen, Tabellen-Kopfzeile, Tabellen-Inhalt)."""

import pytest

from atl.gui.pdf_export import (
    export_pdf,
    _resolve_font,
    _merge_fonts,
    DEFAULT_PDF_FONTS,
    PDF_FONT_CHOICES,
    _FONT_VARIANTS,
)


def test_font_choices_keys_are_known():
    for _label, key in PDF_FONT_CHOICES:
        assert key in _FONT_VARIANTS


def test_resolve_font_regular_and_bold():
    assert _resolve_font('DejaVu') == 'DejaVu'
    assert _resolve_font('DejaVu', bold=True) == 'DejaVu-Bold'
    assert _resolve_font('Times') == 'Times-Roman'
    assert _resolve_font('Times', bold=True) == 'Times-Bold'
    assert _resolve_font('Helvetica', bold=True) == 'Helvetica-Bold'


def test_resolve_font_unknown_falls_back_to_dejavu():
    assert _resolve_font('DoesNotExist') == 'DejaVu'
    assert _resolve_font('DoesNotExist', bold=True) == 'DejaVu-Bold'


def test_merge_fonts_defaults_when_none():
    merged = _merge_fonts(None)
    assert merged == {
        area: (v[0], float(v[1]), bool(v[2]), bool(v[3]))
        for area, v in DEFAULT_PDF_FONTS.items()
    }


def test_merge_fonts_partial_override():
    # Altes 2er-Format bleibt gültig; bold/italic werden mit False ergänzt.
    merged = _merge_fonts({'table_body': ('Times', 9)})
    assert merged['table_body'] == ('Times', 9.0, False, False)
    # nicht angegebene Bereiche behalten Standardwerte
    assert merged['header'] == (DEFAULT_PDF_FONTS['header'][0],
                                float(DEFAULT_PDF_FONTS['header'][1]),
                                bool(DEFAULT_PDF_FONTS['header'][2]),
                                bool(DEFAULT_PDF_FONTS['header'][3]))


def test_merge_fonts_invalid_values_fall_back():
    merged = _merge_fonts({
        'header': ('Nonexistent', 'abc'),
        'table_header': None,
        'table_body': 'garbage',
    })
    assert merged['header'] == (DEFAULT_PDF_FONTS['header'][0],
                                float(DEFAULT_PDF_FONTS['header'][1]),
                                bool(DEFAULT_PDF_FONTS['header'][2]),
                                bool(DEFAULT_PDF_FONTS['header'][3]))
    assert merged['table_header'] == (DEFAULT_PDF_FONTS['table_header'][0],
                                      float(DEFAULT_PDF_FONTS['table_header'][1]),
                                      bool(DEFAULT_PDF_FONTS['table_header'][2]),
                                      bool(DEFAULT_PDF_FONTS['table_header'][3]))
    assert merged['table_body'] == (DEFAULT_PDF_FONTS['table_body'][0],
                                    float(DEFAULT_PDF_FONTS['table_body'][1]),
                                    bool(DEFAULT_PDF_FONTS['table_body'][2]),
                                    bool(DEFAULT_PDF_FONTS['table_body'][3]))


def test_export_pdf_with_custom_fonts_creates_valid_pdf(tmp_path):
    header = ['Datum', 'Uhrzeit', 'Ereignis']
    rows = [
        ['21.04.2026', '12:00:00', 'FEUER'],
        ['21.04.2026', '12:00:01', 'STÖRUNG'],
    ]
    out = tmp_path / 'export_fonts.pdf'
    fonts = {
        'header': ('Times', 8),
        'table_header': ('Helvetica', 10),
        'table_body': ('Courier', 9),
    }
    export_pdf(str(out), header, rows, meta_title='Test', fonts=fonts)

    assert out.is_file()
    data = out.read_bytes()
    assert data.startswith(b'%PDF')
    # Die gewählten Standardfonts tauchen als BaseFont im PDF auf.
    assert b'Courier' in data
    assert b'Helvetica' in data
    assert b'Times' in data


def test_export_pdf_without_fonts_uses_defaults(tmp_path):
    header = ['A', 'B']
    rows = [['1', '2'], ['3', '4']]
    out = tmp_path / 'export_default_fonts.pdf'
    export_pdf(str(out), header, rows)

    assert out.is_file()
    assert out.read_bytes().startswith(b'%PDF')


def test_dejavu_serif_and_mono_are_choices():
    keys = {key for _label, key in PDF_FONT_CHOICES}
    assert 'DejaVuSerif' in keys
    assert 'DejaVuSansMono' in keys


def test_resolve_dejavu_serif_and_mono():
    assert _resolve_font('DejaVuSerif') == 'DejaVuSerif'
    assert _resolve_font('DejaVuSerif', bold=True) == 'DejaVuSerif-Bold'
    assert _resolve_font('DejaVuSansMono') == 'DejaVuSansMono'
    assert _resolve_font('DejaVuSansMono', bold=True) == 'DejaVuSansMono-Bold'


def test_register_font_registers_serif_and_mono():
    """Nach der Registrierung müssen Serif/Mono (inkl. Bold) in ReportLab
    verfügbar sein – entweder als echte TTF aus dem System-Font-Verzeichnis
    oder als DejaVu-Sans-Fallback."""
    from reportlab.pdfbase import pdfmetrics
    from atl.gui.pdf_export import _register_font

    _register_font()
    for name in ('DejaVu', 'DejaVu-Bold',
                 'DejaVuSerif', 'DejaVuSerif-Bold',
                 'DejaVuSansMono', 'DejaVuSansMono-Bold'):
        # getFont wirft, falls der Font nicht registriert wurde
        pdfmetrics.getFont(name)


def test_export_pdf_with_dejavu_serif_and_mono(tmp_path):
    header = ['Datum', 'Ereignis']
    rows = [['21.04.2026', 'FEUER, Störung äöüß']]
    out = tmp_path / 'export_serif_mono.pdf'
    fonts = {
        'header': ('DejaVuSerif', 8),
        'table_header': ('DejaVuSansMono', 9),
        'table_body': ('DejaVuSerif', 8),
    }
    export_pdf(str(out), header, rows, meta_title='Test', fonts=fonts)

    assert out.is_file()
    assert out.read_bytes().startswith(b'%PDF')


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
