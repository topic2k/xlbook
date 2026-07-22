# -*- coding: utf-8 -*-
#
# End-to-End-Test der WYSIWYG-Vorschau im PdfMetaDialog.
#
# Erzeugt eine wx.App, instanziiert den Dialog mit einem Preview-Provider und
# prüft, dass die Vorschau tatsächlich Seiten (Bitmaps) erzeugt. Wird ohne
# verfügbares Display / GUI-Backend übersprungen.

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
    """Minimaler Ersatz für LoglistDV – nur was der Dialog benötigt."""
    def __init__(self):
        self.columns = [
            _FakeColumn('date', 'Datum'),
            _FakeColumn('time', 'Uhrzeit'),
            _FakeColumn('event', 'Ereignis', width=160),
        ]


HEADER = ['Datum', 'Uhrzeit', 'Ereignis']
ROWS = [['21.04.2026', '12:00:%02d' % i, 'Störung Ümläut %d' % i] for i in range(10)]


@pytest.fixture(scope='module')
def app():
    try:
        application = wx.App()
    except Exception as exc:  # pragma: no cover - kein GUI-Backend
        pytest.skip('wx.App konnte nicht erstellt werden: %s' % exc)
    yield application


def test_dialog_generates_preview(app):
    def provider(pdf_columns, highlight_service):
        return HEADER, ROWS, None

    dlg = PdfMetaDialog(None, _FakeCtrl(), title='Titel', subject='Betreff',
                        author='pytest', preview_provider=provider)
    try:
        # Vorschau ist standardmäßig ausgeblendet -> _refresh_preview ist wirkungslos.
        assert dlg._preview_visible is False
        dlg._refresh_preview()
        assert dlg._preview_pages == []
        # Vorschau einblenden erzeugt die Seiten synchron.
        dlg._set_preview_visible(True)
        assert dlg._preview_visible is True
        assert len(dlg._preview_pages) >= 1
        assert dlg._preview_page == 0
        # Bitmap für die aktuelle Seite muss erzeugbar sein.
        bmp = dlg._bitmap_for_page(0)
        assert bmp is not None and bmp.IsOk()
        # Navigation über das Ende hinaus bleibt stabil.
        dlg._goto_page(99)
        assert dlg._preview_page == len(dlg._preview_pages) - 1
        # Wieder ausblenden ist stabil.
        dlg._set_preview_visible(False)
        assert dlg._preview_visible is False
    finally:
        dlg._cleanup_preview()
        assert dlg._preview_dir is None
        dlg.Destroy()


def test_dialog_without_provider_has_no_preview(app):
    dlg = PdfMetaDialog(None, _FakeCtrl(), title='Titel')
    try:
        dlg._refresh_preview()
        assert dlg._preview_pages == []
        # Ohne Provider gibt es keinen Umschaltbutton.
        assert dlg.btn_toggle_preview is None
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()


def test_dialog_zoom_controls(app):
    def provider(pdf_columns, highlight_service):
        return HEADER, ROWS, None

    dlg = PdfMetaDialog(None, _FakeCtrl(), preview_provider=provider,
                        preview_zoom=1.0)
    try:
        dlg._set_preview_visible(True)
        assert abs(dlg.preview_zoom - 1.0) < 1e-6
        dlg._zoom_in()
        assert dlg.preview_zoom > 1.0
        dlg._zoom_out()
        dlg._zoom_out()
        assert dlg.preview_zoom < 1.0
        dlg._zoom_reset()
        assert abs(dlg.preview_zoom - 1.0) < 1e-6
        # Grenzen werden eingehalten.
        for _ in range(50):
            dlg._zoom_in()
        assert dlg.preview_zoom <= PdfMetaDialog._ZOOM_MAX + 1e-9
        for _ in range(50):
            dlg._zoom_out()
        assert dlg.preview_zoom >= PdfMetaDialog._ZOOM_MIN - 1e-9
        # Bild lässt sich bei aktivem Zoom weiterhin erzeugen.
        dlg._zoom_reset()
        bmp = dlg._bitmap_for_page(0)
        assert bmp is not None and bmp.IsOk()
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()


def test_dialog_zoom_initial_from_constructor(app):
    # Ungültige/aussergewöhnliche Werte werden auf die Grenzen geklemmt.
    dlg = PdfMetaDialog(None, _FakeCtrl(), preview_zoom=2.0)
    try:
        assert abs(dlg.preview_zoom - 2.0) < 1e-6
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()
    dlg = PdfMetaDialog(None, _FakeCtrl(), preview_zoom=999.0)
    try:
        assert dlg.preview_zoom == PdfMetaDialog._ZOOM_MAX
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()


def test_dialog_geometry_per_state_properties(app):
    gh = [10, 20, 500, 400]
    gv = [30, 40, 1000, 700]
    dlg = PdfMetaDialog(None, _FakeCtrl(), geom_hidden=gh, geom_visible=gv)
    try:
        # Konstruktor-Werte werden getrennt je Zustand geführt.
        assert dlg.geom_hidden == gh
        assert dlg.geom_visible == gv
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()


def test_dialog_geometry_invalid_is_ignored(app):
    dlg = PdfMetaDialog(None, _FakeCtrl(), geom_hidden=[1, 2, 3],
                        geom_visible='unsinn')
    try:
        assert dlg.geom_hidden == []
        assert dlg.geom_visible == []
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()


def test_dialog_applies_saved_column_selection(app):
    # Gespeicherte Spaltenauswahl (Reihenfolge + Hidden) wird beim Öffnen
    # des Dialogs auf die PDF-Spalten angewandt ("Spalten merken").
    hidden_map = [
        {'id': 'event', 'hidden': False, 'width': 200},
        {'id': 'date', 'hidden': True},
        {'id': 'time', 'hidden': False},
    ]
    dlg = PdfMetaDialog(None, _FakeCtrl(), title='Titel', hidden_map=hidden_map)
    try:
        ids = [getattr(c, 'id', '') for c in dlg.pdf_columns]
        assert ids == ['event', 'date', 'time']
        by_id = {getattr(c, 'id', ''): c for c in dlg.pdf_columns}
        assert by_id['date'].hidden is True
        assert by_id['event'].hidden is False
        assert by_id['event'].width == 200
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()


def test_dialog_zoom_fit_page_and_100(app):
    def provider(pdf_columns, highlight_service):
        return HEADER, ROWS, None

    dlg = PdfMetaDialog(None, _FakeCtrl(), preview_provider=provider)
    try:
        dlg._set_preview_visible(True)
        # "Ganze Seite" liefert einen gültigen Zoom innerhalb der Grenzen.
        dlg._zoom_fit_page()
        assert PdfMetaDialog._ZOOM_MIN - 1e-9 <= dlg.preview_zoom <= PdfMetaDialog._ZOOM_MAX + 1e-9
        # Regression: "Ganze Seite" muss stabil sein (keine Repaint-Schleife).
        # Die Bezugsgröße ist scrollbalken-unabhängig, daher ändert ein
        # erneutes Skalieren (wie beim Resize-Timer) den Zoom nicht, und ein
        # zweites Einpassen liefert exakt denselben Faktor.
        z1 = dlg.preview_zoom
        dlg._show_page(dlg._preview_page)
        assert abs(dlg.preview_zoom - z1) < 1e-9
        dlg._zoom_fit_page()
        assert abs(dlg.preview_zoom - z1) < 1e-9
        # "100 %" setzt exakt auf 1.0 zurück.
        dlg._zoom_reset()
        assert abs(dlg.preview_zoom - 1.0) < 1e-6
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()


def test_dialog_fonts_property_reflects_bold_italic(app):
    fonts = {
        'header':       ('Times', 9, True, False),
        'table_header': ('DejaVu', 8, False, True),
        'table_body':   ('Courier', 7, True, True),
    }
    dlg = PdfMetaDialog(None, _FakeCtrl(), title='Titel', fonts=fonts)
    try:
        result = dlg.fonts
        # Jede Bereichs-Angabe ist ein 4er-Tupel (font_key, size, bold, italic).
        for area, value in result.items():
            assert len(value) == 4
        assert result['header'] == ('Times', 9, True, False)
        assert result['table_header'] == ('DejaVu', 8, False, True)
        assert result['table_body'] == ('Courier', 7, True, True)
        # Checkbox-Zustand spiegelt die Vorbelegung wider.
        assert dlg.chk_bold_header.GetValue() is True
        assert dlg.chk_italic_theader.GetValue() is True
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()
