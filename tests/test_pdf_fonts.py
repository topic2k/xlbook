# -*- coding: utf-8 -*-
#
# Tests für die Fett/Kursiv-Erweiterung der PDF-Font-Auswahl.
#
# Geprüft werden das Font-Modell (_resolve_font, _merge_fonts), die
# Rückwärtskompatibilität zum alten 2er-Format sowie ein Export mit
# Fett/Kursiv-Einstellungen (inkl. Render-Pipeline).

import os

import pytest

from atl.gui import pdf_export
from atl.gui.pdf_export import (
    DEFAULT_PDF_FONTS,
    _merge_fonts,
    _resolve_font,
    export_pdf,
    render_pdf_pages,
)


HEADER = ['Datum', 'Uhrzeit', 'Ereignis']
ROWS = [['21.04.2026', '12:00:0%d' % (i % 10), 'Störung Ümläut %d' % i]
        for i in range(8)]


def test_resolve_font_variants():
    """_resolve_font liefert die passende Regular/Bold/Italic/BoldItalic-Variante."""
    pdf_export._register_font()
    assert _resolve_font('DejaVu') == 'DejaVu'
    assert _resolve_font('DejaVu', bold=True) == 'DejaVu-Bold'
    assert _resolve_font('DejaVu', italic=True) == 'DejaVu-Italic'
    assert _resolve_font('DejaVu', bold=True, italic=True) == 'DejaVu-BoldItalic'
    # Standardfonts (kein TTF nötig)
    assert _resolve_font('Times', italic=True) == 'Times-Italic'
    assert _resolve_font('Helvetica', bold=True, italic=True) == 'Helvetica-BoldOblique'
    # Unbekannter Schlüssel -> DejaVu-Fallback
    assert _resolve_font('gibtsnicht', bold=True) == 'DejaVu-Bold'


def test_merge_fonts_defaults_and_types():
    """_merge_fonts liefert immer 4er-Tupel mit bool-Flags."""
    merged = _merge_fonts(None)
    for area, value in merged.items():
        assert len(value) == 4
        font_key, size, bold, italic = value
        assert isinstance(bold, bool)
        assert isinstance(italic, bool)
    # Defaults: Tabellen-Kopfzeile ist fett
    assert merged['table_header'][2] is False


def test_merge_fonts_backwards_compatible():
    """Das alte 2er-Format (font_key, size) wird weiterhin akzeptiert."""
    merged = _merge_fonts({'table_body': ('Times', 9)})
    font_key, size, bold, italic = merged['table_body']
    assert font_key == 'Times'
    assert size == 9
    assert bold is False
    assert italic is False


def test_merge_fonts_bold_italic():
    """4er-Format mit Fett/Kursiv wird durchgereicht."""
    merged = _merge_fonts({'header': ('DejaVu', 8, True, True)})
    assert merged['header'] == ('DejaVu', 8.0, True, True)


def test_export_pdf_with_bold_italic(tmp_path):
    """Export mit Fett/Kursiv-Fonts erzeugt eine gültige, renderbare PDF."""
    fonts = {
        'header':       ('DejaVu', 8, False, True),
        'table_header': ('DejaVu', 8, True, False),
        'table_body':   ('DejaVu', 7, True, True),
    }
    pdf_path = os.path.join(str(tmp_path), 'fonts.pdf')
    export_pdf(pdf_path, HEADER, ROWS, meta_title='Titel',
               meta_subject='Betreff', fonts=fonts)
    assert os.path.isfile(pdf_path)
    pages = render_pdf_pages(pdf_path, zoom=1.0)
    assert len(pages) >= 1
    assert pages[0][:8] == b'\x89PNG\r\n\x1a\n'
