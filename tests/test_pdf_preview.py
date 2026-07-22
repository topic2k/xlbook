# -*- coding: utf-8 -*-
#
# Smoke-Tests für die WYSIWYG-Vorschau des PDF-Exports.
#
# Getestet wird die Render-Pipeline, die der PdfMetaDialog für die Vorschau
# verwendet: export_pdf() erzeugt ein PDF, render_pdf_pages() rendert es zu
# PNG-Bytes je Seite.

import os

import pytest

from atl.gui.pdf_export import export_pdf, render_pdf_pages


HEADER = ['Datum', 'Uhrzeit', 'Ereignis', 'Gruppe', 'Melder', 'Meldertext']
ROWS = [
    ['21.04.2026', '12:00:0%d' % (i % 10), 'Störung Ümläut %d' % i,
     str(i % 5), str(i), 'Meldertext für Zeile %d' % i]
    for i in range(25)
]


def test_render_pdf_pages_returns_png(tmp_path):
    """export_pdf + render_pdf_pages liefert mindestens eine PNG-Seite."""
    pdf_path = os.path.join(str(tmp_path), 'preview.pdf')
    export_pdf(pdf_path, HEADER, ROWS, meta_title='Testtitel',
               meta_subject='Testbetreff', meta_author='pytest')
    assert os.path.isfile(pdf_path)

    pages = render_pdf_pages(pdf_path, zoom=1.5)
    assert isinstance(pages, list)
    assert len(pages) >= 1
    # Jede Seite muss gültige PNG-Bytes sein (PNG-Signatur).
    for png in pages:
        assert isinstance(png, (bytes, bytearray))
        assert png[:8] == b'\x89PNG\r\n\x1a\n'


def test_render_pdf_pages_respects_max_pages(tmp_path):
    """max_pages begrenzt die Anzahl der gerenderten Seiten."""
    # Viele Zeilen erzwingen mehrere Seiten.
    many_rows = [
        ['21.04.2026', '12:00:00', 'Ereignis %d' % i, '1', str(i), 'Text %d' % i]
        for i in range(400)
    ]
    pdf_path = os.path.join(str(tmp_path), 'preview_multi.pdf')
    export_pdf(pdf_path, HEADER, many_rows)

    full = render_pdf_pages(pdf_path, zoom=1.0)
    assert len(full) >= 2  # sollte mehrseitig sein

    limited = render_pdf_pages(pdf_path, zoom=1.0, max_pages=1)
    assert len(limited) == 1


def test_render_pdf_pages_with_service_rows(tmp_path):
    """Service-Zeilen-Highlighting darf die Render-Pipeline nicht brechen."""
    pdf_path = os.path.join(str(tmp_path), 'preview_service.pdf')
    export_pdf(pdf_path, HEADER, ROWS, service_rows=[0, 2, 3])
    pages = render_pdf_pages(pdf_path, zoom=1.5)
    assert len(pages) >= 1
