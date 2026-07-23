# -*- coding: utf-8 -*-
#
# Tests fuer das Anpassen der Spaltenbreiten per Drag&Drop in der
# WYSIWYG-Vorschau des PdfMetaDialog.
#
# Es werden sowohl die reine Rechenlogik (statische Hilfsmethoden) als auch
# das Zusammenspiel im Dialog (End-to-End) getestet. GUI-Tests werden ohne
# verfuegbares Display / GUI-Backend uebersprungen.

import pytest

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
    """Minimaler Ersatz fuer LoglistDV – nur was der Dialog benoetigt."""
    def __init__(self):
        self.columns = [
            _FakeColumn('date', 'Datum', width=80),
            _FakeColumn('time', 'Uhrzeit', width=80),
            _FakeColumn('event', 'Ereignis', width=160),
        ]


HEADER = ['Datum', 'Uhrzeit', 'Ereignis']
ROWS = [['21.04.2026', '12:00:%02d' % i, 'Stoerung %d' % i] for i in range(10)]


# ----------------------------------------------------------------------
# Reine Rechenlogik (ohne GUI)
# ----------------------------------------------------------------------
def test_boundaries_from_widths_positions_and_count():
    # 3 Spalten -> 2 innere Grenzen; px_per_pt = 2.0, linker Rand 20 pt.
    widths_pt = [100.0, 200.0, 300.0]
    bounds = PdfMetaDialog._boundaries_from_widths(widths_pt, 20, 2.0)
    assert len(bounds) == 2
    # Grenze 0 nach Spalte 0: (20 + 100) * 2 = 240
    assert bounds[0] == pytest.approx(240.0)
    # Grenze 1 nach Spalte 1: (20 + 100 + 200) * 2 = 640
    assert bounds[1] == pytest.approx(640.0)
    # streng monoton steigend
    assert bounds[0] < bounds[1]


def test_boundaries_from_widths_single_column_has_no_inner_boundary():
    assert PdfMetaDialog._boundaries_from_widths([123.0], 20, 2.0) == []
    assert PdfMetaDialog._boundaries_from_widths([], 20, 2.0) == []


def test_compute_drag_widths_transfers_and_preserves_sum():
    new_a, new_b = PdfMetaDialog._compute_drag_widths(100.0, 100.0, 30.0, 15.0)
    assert new_a == pytest.approx(130.0)
    assert new_b == pytest.approx(70.0)
    # Summe bleibt konstant
    assert new_a + new_b == pytest.approx(200.0)


def test_compute_drag_widths_respects_min_width():
    # Sehr grosser Delta -> rechte Spalte darf min_raw nicht unterschreiten.
    new_a, new_b = PdfMetaDialog._compute_drag_widths(100.0, 100.0, 500.0, 15.0)
    assert new_b == pytest.approx(15.0)
    assert new_a == pytest.approx(185.0)
    assert new_a + new_b == pytest.approx(200.0)
    # Negativer Delta -> linke Spalte darf min_raw nicht unterschreiten.
    new_a2, new_b2 = PdfMetaDialog._compute_drag_widths(100.0, 100.0, -500.0, 15.0)
    assert new_a2 == pytest.approx(15.0)
    assert new_b2 == pytest.approx(185.0)


def test_compute_drag_widths_too_small_total_splits_evenly():
    new_a, new_b = PdfMetaDialog._compute_drag_widths(10.0, 10.0, 5.0, 15.0)
    assert new_a == pytest.approx(10.0)
    assert new_b == pytest.approx(10.0)


# ----------------------------------------------------------------------
# End-to-End im Dialog
# ----------------------------------------------------------------------
@pytest.fixture(scope='module')
def app():
    try:
        application = wx.App()
    except Exception as exc:  # pragma: no cover - kein GUI-Backend
        pytest.skip('wx.App konnte nicht erstellt werden: %s' % exc)
    yield application


def test_preview_exposes_column_boundaries(app):
    def provider(pdf_columns, highlight_service):
        return HEADER, ROWS, None

    dlg = PdfMetaDialog(None, _FakeCtrl(), preview_provider=provider)
    try:
        dlg._set_preview_visible(True)
        assert len(dlg._preview_pages) >= 1
        # 3 sichtbare Spalten -> 2 innere Grenzen.
        assert len(dlg._preview_boundaries_px) == 2
        assert dlg._preview_px_per_pt > 0
        assert dlg._preview_total_raw > 0
        # Ein Treffer direkt auf einer Grenze wird erkannt.
        bx = dlg._preview_boundaries_px[0]
        assert dlg._boundary_hit_test(bx) == 0
        # Weit weg von jeder Grenze -> kein Treffer.
        assert dlg._boundary_hit_test(bx + 1000) == -1
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()


def test_drag_boundary_adjusts_adjacent_column_widths(app):
    def provider(pdf_columns, highlight_service):
        return HEADER, ROWS, None

    dlg = PdfMetaDialog(None, _FakeCtrl(), preview_provider=provider)
    try:
        dlg._set_preview_visible(True)
        visible = dlg._visible_pdf_columns()
        w0_before = visible[0].width
        w1_before = visible[1].width
        sum_before = w0_before + w1_before
        # Grenze 0 nach rechts ziehen -> linke Spalte wird breiter.
        bx = dlg._preview_boundaries_px[0]
        dlg._apply_column_drag(0, bx + 60)
        visible = dlg._visible_pdf_columns()
        assert visible[0].width > w0_before
        assert visible[1].width < w1_before
        # Summe der beiden benachbarten Spalten bleibt (bis auf Rundung) gleich.
        assert abs((visible[0].width + visible[1].width) - sum_before) <= 1
        # Nach dem Ziehen wurde die Vorschau neu erzeugt (Grenzen aktualisiert).
        assert len(dlg._preview_boundaries_px) == 2
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()
