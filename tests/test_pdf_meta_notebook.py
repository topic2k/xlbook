# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Tests fuer die erweiterten PDF-Metadaten (Stichwörter/Erstellungsprogramm)
sowie den Umbau der PDF-Export-Einstellungen auf ein ``wx.Notebook``.

Teil 1 (immer): ``export_pdf`` bettet die zusaetzlichen Metadaten korrekt ein
und faellt bei leeren Werten auf sinnvolle Vorgaben zurueck.

Teil 2 (nur mit wx/GUI): Der ``PdfMetaDialog`` legt die Einstellungen auf drei
Registerkarten ab und liefert die neuen Metadaten ueber seine Getter.
"""

import os

import pytest

from atl.gui.pdf_export import export_pdf


HEADER = ['Datum', 'Uhrzeit', 'Ereignis']
ROWS = [['21.04.2026', '12:00:%02d' % i, 'Störung Ümläut %d' % i] for i in range(5)]


def _read_metadata(pdf_path):
    """Liest die PDF-Metadaten mit PyMuPDF (fitz) aus."""
    try:
        import pymupdf as _fitz
    except ImportError:  # pragma: no cover
        import fitz as _fitz
    doc = _fitz.open(pdf_path)
    try:
        return dict(doc.metadata or {})
    finally:
        doc.close()


def test_export_pdf_embeds_keywords_and_creator(tmp_path):
    pdf_path = os.path.join(str(tmp_path), 'meta.pdf')
    export_pdf(pdf_path, HEADER, ROWS,
               meta_title='Titel', meta_subject='Betreff', meta_author='pytest',
               meta_keywords='Feuer, Wartung, Test',
               meta_creator='MeinProgramm 1.0')
    assert os.path.isfile(pdf_path)
    meta = _read_metadata(pdf_path)
    assert meta.get('keywords') == 'Feuer, Wartung, Test'
    assert meta.get('creator') == 'MeinProgramm 1.0'
    assert meta.get('title') == 'Titel'


def test_export_pdf_metadata_defaults_when_empty(tmp_path):
    pdf_path = os.path.join(str(tmp_path), 'meta_default.pdf')
    export_pdf(pdf_path, HEADER, ROWS, meta_title='Titel')
    meta = _read_metadata(pdf_path)
    # Leere Werte -> Vorgaben.
    assert 'ATLogger' in (meta.get('creator') or '')
    assert 'Ereignis' in (meta.get('keywords') or '')


# ---------------------------------------------------------------------------
# GUI-Tests (nur wenn wx verfuegbar)
# ---------------------------------------------------------------------------
wx = pytest.importorskip('wx')

from atl.gui.dlg_pdf_meta import PdfMetaDialog


class _FakeColumn:
    def __init__(self, cid, title, width=80):
        self.id = cid
        self.title = title
        self.width = width
        self.hidden = False

    def string_value(self, obj):
        return str(obj.get(self.id, ''))


class _FakeCtrl:
    def __init__(self):
        self.columns = [
            _FakeColumn('date', 'Datum'),
            _FakeColumn('event', 'Ereignis', width=160),
        ]


@pytest.fixture(scope='module')
def app():
    try:
        application = wx.App()
    except Exception as exc:  # pragma: no cover - kein GUI-Backend
        pytest.skip('wx.App konnte nicht erstellt werden: %s' % exc)
    yield application


def test_dialog_uses_notebook_with_four_pages(app):
    dlg = PdfMetaDialog(None, _FakeCtrl(), title='Titel')
    try:
        assert isinstance(dlg.notebook, wx.Notebook)
        assert dlg.notebook.GetPageCount() == 4
        labels = [dlg.notebook.GetPageText(i) for i in range(4)]
        assert labels == ['Metadaten', 'Schriftarten', 'Ereignisse', 'Optionen']
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()


def test_dialog_event_colors_roundtrip(app):
    # Vorbelegte Ereignis-Farben werden angezeigt und ueber die Property
    # ``event_colors`` (nur aktivierte Ereignisse) wieder ausgelesen.
    dlg = PdfMetaDialog(
        None, _FakeCtrl(), title='Titel',
        event_names=['FEUER', 'STÖRUNG', 'ABSCHALTUNG'],
        event_colors={'FEUER': '#FF0000'})
    try:
        # Nur 'FEUER' ist aktiviert -> genau dieser Eintrag wird geliefert.
        assert dlg.event_colors == {'FEUER': '#FF0000'}
        # Ein weiteres Ereignis aktivieren und Farbe setzen.
        chk, pick = dlg._event_color_ctrls['STÖRUNG']
        chk.SetValue(True)
        pick.SetColour(wx.Colour(0, 128, 255))
        result = dlg.event_colors
        assert result['FEUER'] == '#FF0000'
        assert result['STÖRUNG'] == '#0080FF'
        assert 'ABSCHALTUNG' not in result
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()


def test_dialog_events_page_empty_when_no_events(app):
    dlg = PdfMetaDialog(None, _FakeCtrl(), title='Titel')
    try:
        assert dlg._event_color_ctrls == {}
        assert dlg.event_colors == {}
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()


def test_dialog_exposes_new_metadata(app):
    dlg = PdfMetaDialog(None, _FakeCtrl(), title='Titel', subject='Betreff',
                        author='pytest', keywords='A, B, C',
                        creator='Programm X')
    try:
        assert dlg.meta_title == 'Titel'
        assert dlg.meta_subject == 'Betreff'
        assert dlg.meta_author == 'pytest'
        assert dlg.meta_keywords == 'A, B, C'
        assert dlg.meta_creator == 'Programm X'
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()
