# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import datetime
import os
import sys

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
from reportlab.platypus.tables import TableRenderCB
from reportlab.pdfgen.canvas import Canvas


def _font_dirs():
    """Liefert die Suchverzeichnisse fuer TTF-Schriftdateien.

    Reihenfolge: neben der EXE, gebuendelte Schriften (``src/atl/fonts``),
    das Windows-System-Font-Verzeichnis (``%WINDIR%\\Fonts``), das
    benutzerspezifische Font-Verzeichnis (Windows 10+) sowie – falls
    installiert – die von matplotlib mitgelieferten TTFs.
    """
    dirs = [
        os.path.dirname(sys.executable),
        os.path.join(os.path.dirname(__file__), '..', 'fonts'),
        os.path.join(os.environ.get('WINDIR', r'C:\Windows'), 'Fonts'),
    ]
    local = os.environ.get('LOCALAPPDATA')
    if local:
        dirs.append(os.path.join(local, 'Microsoft', 'Windows', 'Fonts'))
    try:
        import matplotlib
        dirs.append(os.path.join(
            os.path.dirname(matplotlib.__file__), 'mpl-data', 'fonts', 'ttf'))
    except ImportError:
        pass
    return dirs


def _find_font_file(filenames):
    """Sucht die erste existierende Datei aus ``filenames`` in den Font-Verzeichnissen."""
    for directory in _font_dirs():
        for name in filenames:
            path = os.path.join(directory, name)
            if os.path.isfile(path):
                return path
    return None


def _register_ttf(font_name, filenames, fallback_path=None):
    """Registriert die erste gefundene TTF unter ``font_name``.

    ``filenames`` ist eine Liste moeglicher Dateinamen (in Vorzugsreihenfolge).
    Wird keine Datei in den Suchverzeichnissen gefunden, wird – falls angegeben
    – ``fallback_path`` registriert. Gibt ``True`` zurueck, wenn eine
    Registrierung erfolgte bzw. der Font bereits registriert war.
    """
    try:
        pdfmetrics.getFont(font_name)
        return True  # bereits registriert
    except Exception:
        pass
    path = _find_font_file(filenames) or fallback_path
    if path and os.path.isfile(path):
        try:
            pdfmetrics.registerFont(TTFont(font_name, path))
            return True
        except Exception:
            pass
    return False


_FONTS_REGISTERED = False


def _register_font():
    """Registriert die TTF-Schriftfamilien fuer den PDF-Export.

    - ``DejaVu`` / ``DejaVu-Bold`` (DejaVu Sans) werden vorrangig aus den
      gebuendelten Schriften (``src/atl/fonts``) geladen – umlautsicher.
    - ``DejaVuSerif`` und ``DejaVuSansMono`` (jeweils inkl. Bold) werden zur
      Laufzeit aus dem System-Font-Verzeichnis registriert. Fehlen sie dort,
      wird auf DejaVu Sans zurueckgegriffen, damit der Export nie abstuerzt und
      Umlaute erhalten bleiben.
    """
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return

    sans = _find_font_file(['DejaVuSans.ttf'])
    sans_bold = _find_font_file(['DejaVuSans-Bold.ttf']) or sans

    # DejaVu Sans (Basis, umlautsicher)
    if not _register_ttf('DejaVu', ['DejaVuSans.ttf']):
        pdfmetrics.registerFont(TTFont('DejaVu', 'Helvetica'))
    if not _register_ttf('DejaVu-Bold', ['DejaVuSans-Bold.ttf'], fallback_path=sans):
        pdfmetrics.registerFont(TTFont('DejaVu-Bold', 'Helvetica-Bold'))

    # DejaVu Sans – Kursiv/Fett-Kursiv (Oblique). Fallback: Regular bzw. Bold,
    # damit Kursiv nie ins Leere laeuft und Umlaute erhalten bleiben.
    _register_ttf('DejaVu-Italic', ['DejaVuSans-Oblique.ttf'], fallback_path=sans)
    _register_ttf('DejaVu-BoldItalic', ['DejaVuSans-BoldOblique.ttf'], fallback_path=sans_bold)

    # DejaVu Serif / DejaVu Sans Mono – zur Laufzeit aus dem System-Font-
    # Verzeichnis. Fallback: DejaVu Sans, damit die Auswahl nie ins Leere
    # laeuft und Umlaute erhalten bleiben.
    _register_ttf('DejaVuSerif', ['DejaVuSerif.ttf'], fallback_path=sans)
    _register_ttf('DejaVuSerif-Bold', ['DejaVuSerif-Bold.ttf'], fallback_path=sans_bold)
    _register_ttf('DejaVuSerif-Italic', ['DejaVuSerif-Italic.ttf'], fallback_path=sans)
    _register_ttf('DejaVuSerif-BoldItalic', ['DejaVuSerif-BoldItalic.ttf'], fallback_path=sans_bold)
    _register_ttf('DejaVuSansMono', ['DejaVuSansMono.ttf'], fallback_path=sans)
    _register_ttf('DejaVuSansMono-Bold', ['DejaVuSansMono-Bold.ttf'], fallback_path=sans_bold)
    _register_ttf('DejaVuSansMono-Italic', ['DejaVuSansMono-Oblique.ttf'], fallback_path=sans)
    _register_ttf('DejaVuSansMono-BoldItalic', ['DejaVuSansMono-BoldOblique.ttf'], fallback_path=sans_bold)

    _FONTS_REGISTERED = True


# Auswaehlbare Schriftarten fuer den PDF-Export.
# Jeder Eintrag: (Anzeigename, interner Schluessel).
# Der Schluessel wird in der Config gespeichert und ueber ``_FONT_VARIANTS``
# auf die tatsaechlich in ReportLab registrierten Font-Namen abgebildet.
PDF_FONT_CHOICES = [
    ('DejaVu Sans', 'DejaVu'),
    ('DejaVu Serif', 'DejaVuSerif'),
    ('DejaVu Sans Mono', 'DejaVuSansMono'),
    ('Helvetica', 'Helvetica'),
    ('Times', 'Times'),
    ('Courier', 'Courier'),
]

# Schluessel -> (Regular, Bold, Italic, Bold-Italic)-Fontnamen
_FONT_VARIANTS = {
    'DejaVu':          ('DejaVu', 'DejaVu-Bold', 'DejaVu-Italic', 'DejaVu-BoldItalic'),
    'DejaVuSerif':     ('DejaVuSerif', 'DejaVuSerif-Bold', 'DejaVuSerif-Italic', 'DejaVuSerif-BoldItalic'),
    'DejaVuSansMono':  ('DejaVuSansMono', 'DejaVuSansMono-Bold', 'DejaVuSansMono-Italic', 'DejaVuSansMono-BoldItalic'),
    'Helvetica':       ('Helvetica', 'Helvetica-Bold', 'Helvetica-Oblique', 'Helvetica-BoldOblique'),
    'Times':           ('Times-Roman', 'Times-Bold', 'Times-Italic', 'Times-BoldItalic'),
    'Courier':         ('Courier', 'Courier-Bold', 'Courier-Oblique', 'Courier-BoldOblique'),
}

# Standard-Schrifteinstellungen je Bereich: {bereich: (font_key, size, bold, italic)}.
DEFAULT_PDF_FONTS = {
    'header':       ('DejaVu', 7, False, False),   # Kopf-/Fusszeilen
    'table_header': ('DejaVu', 7, False, False),    # Tabellen-Kopfzeile
    'table_body':   ('Courier', 7, False, False),  # Tabellen-Inhalt
}


def _resolve_font(font_key, bold=False, italic=False):
    """Bildet einen Font-Schluessel + Fett/Kursiv auf einen registrierten ReportLab-Font ab."""
    regular, bold_name, italic_name, bold_italic_name = _FONT_VARIANTS.get(
        font_key, _FONT_VARIANTS['DejaVu'])
    if bold and italic:
        return bold_italic_name
    if bold:
        return bold_name
    if italic:
        return italic_name
    return regular


def _merge_fonts(fonts):
    """Ergaenzt fehlende Bereiche/Werte mit den Standardwerten.

    Akzeptiert sowohl das alte 2er-Format ``(font_key, size)`` als auch das
    neue 4er-Format ``(font_key, size, bold, italic)`` (rueckwaertskompatibel).
    """
    merged = {}
    for area, default in DEFAULT_PDF_FONTS.items():
        value = (fonts or {}).get(area)
        if not value or not isinstance(value, (list, tuple)):
            merged[area] = default
            continue
        seq = list(value)
        font_key = seq[0] if len(seq) > 0 else default[0]
        size = seq[1] if len(seq) > 1 else default[1]
        bold = seq[2] if len(seq) > 2 else default[2]
        italic = seq[3] if len(seq) > 3 else default[3]
        if font_key not in _FONT_VARIANTS:
            font_key = default[0]
        try:
            size = float(size)
        except (ValueError, TypeError):
            size = default[1]
        merged[area] = (font_key, size, bool(bold), bool(italic))
    return merged


class _NumberedCanvas(Canvas):
    """Canvas-Unterklasse, die nach dem Build Gesamtseitenzahl eintragen kann."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_header_footer(self._pageNumber, total)
            super().showPage()
        super().save()

    def _draw_header_footer(self, page_num, total):
        pw, ph = landscape(A4)
        self.saveState()
        self.setFont(
            _resolve_font(_export_hf_font, bold=_export_hf_bold, italic=_export_hf_italic),
            _export_hf_size,
        )
        self.setFillColor(colors.grey)

        # Header links: leer; Mitte: Titel; rechts: "Stand: TT.MM.JJJJ HH:MM"
        stand = _export_timestamp.strftime('%d.%m.%Y %H:%M')
        self.drawRightString(pw - 20, ph - 15, f'Stand: {stand}')
        if _export_title:
            self.drawCentredString(pw / 2, ph - 15, _export_title)

        # Footer links: leer; Mitte: Subject; rechts: "Seite x/zz"
        self.drawRightString(pw - 20, 15, f'Seite {page_num}/{total}')
        if _export_subject:
            self.drawCentredString(pw / 2, 15, _export_subject)

        self.restoreState()


_export_timestamp = datetime.datetime.now()
_export_title = ''
_export_subject = ''
_export_hf_font = 'DejaVu'
_export_hf_size = 7
_export_hf_bold = False
_export_hf_italic = False


class _ServiceRowHighlighter(TableRenderCB):
    """TableRenderCB, der Wartungs-/Service-Ereigniszeilen hervorhebt.

    Ereignisse, die auch zum Ausfüllen der Wartungstabelle verwendet werden
    (``config.service_filter[str(device)]``), werden mit einem rötlichen
    Hintergrund unterlegt. Direkt aufeinanderfolgende Service-Zeilen werden
    dabei abwechselnd etwas abgedunkelt, damit sie sich voneinander abheben.

    Die Zielfarbe wird beim Aufbau der Tabelle als Attribut ``_atl_service_bg``
    direkt an den Zell-``Paragraph`` gehängt. Das ist robust gegenüber
    Seitenumbrüchen, da ReportLab beim Splitten dieselben Zellobjekte an die
    Teiltabellen weiterreicht (die Zeilennummern hingegen werden neu vergeben).
    """

    # zwei rötliche Töne: hell und etwas abgedunkelt
    _SHADES = (colors.HexColor('#F8CDCD'), colors.HexColor('#EFA9A9'))

    @classmethod
    def shades_for_rows(cls, service_rows, n_rows):
        """Ordnet Service-Datenzeilen r\u00f6tliche Farben zu.

        ``service_rows`` sind 0-basierte Indizes in die Datenzeilen (ohne
        Kopfzeile). R\u00fcckgabe: ``dict`` {Datenzeilen-Index -> Farbe}. Direkt
        aufeinanderfolgende Service-Zeilen wechseln die Schattierung, sodass
        sie sich voneinander abheben.
        """
        service_set = set(service_rows or ())
        shades = cls._SHADES
        result = {}
        alt = 0
        prev = False
        for i in range(n_rows):
            if i in service_set:
                alt = (alt ^ 1) if prev else 0
                result[i] = shades[alt]
                prev = True
            else:
                prev = False
        return result

    @staticmethod
    def _cell_bg(cellval):
        """Ermittelt die Service-Hintergrundfarbe einer Zelle.

        ReportLab verpackt Flowable-Zellen beim Layout in ein
        ``_ExpandedCellTuple`` (Tuple). Deshalb muss die Markierung sowohl am
        Zellobjekt selbst als auch in dessen (verschachtelten) Elementen
        gesucht werden.
        """
        colour = getattr(cellval, '_atl_service_bg', None)
        if colour is not None:
            return colour
        if isinstance(cellval, (list, tuple)):
            for sub in cellval:
                colour = _ServiceRowHighlighter._cell_bg(sub)
                if colour is not None:
                    return colour
        return None

    def startCell(self, T, rowNo, colNo, cellval, cellstyle, pos, size):
        colour = self._cell_bg(cellval)
        if colour is None:
            return
        colpos, rowpos = pos
        colwidth, rowheight = size
        canv = T.canv
        canv.saveState()
        canv.setFillColor(colour)
        canv.rect(colpos, rowpos, colwidth, rowheight, stroke=0, fill=1)
        canv.restoreState()

    # alle übrigen Callbacks sind bewusst No-Ops
    def startTable(self, T): pass
    def startBG(self, T): pass
    def endBG(self, T): pass
    def startRow(self, T, rowNo): pass
    def endCell(self, T): pass
    def endRow(self, T): pass
    def startLines(self, T): pass
    def endLines(self, T): pass
    def endTable(self, T): pass


def _calc_col_widths(pdf_columns, page_width):
    """Leitet Spaltenbreiten proportional aus ATLColumn.width ab."""
    visible = [c for c in pdf_columns if not getattr(c, 'hidden', False)]
    raw_widths = [max(getattr(c, 'width', 60) or 60, 20) for c in visible]
    total = sum(raw_widths)
    if total <= 0:
        return None
    return [page_width * w / total for w in raw_widths]


def export_pdf(path, header, rows, meta_title='', meta_subject='', meta_author='', pdf_columns=None,
               service_rows=None, fonts=None):
    """Exportiert header + rows als PDF-Tabelle im Querformat A4.

    ``service_rows`` ist eine optionale Menge/Liste 0-basierter Indizes in
    ``rows`` (ohne Kopfzeile). Diese Zeilen werden – analog zum Ausfüllen der
    Wartungstabelle – rötlich hervorgehoben (bei direkt folgenden Zeilen
    abwechselnd etwas abgedunkelt).

    ``fonts`` ist ein optionales Dict ``{bereich: (font_key, size, bold, italic)}``
    mit den Bereichen ``'header'`` (Kopf-/Fusszeilen), ``'table_header'``
    (Tabellen-Kopfzeile) und ``'table_body'`` (Tabellen-Inhalt). Das alte
    2er-Format ``(font_key, size)`` wird weiterhin akzeptiert. Fehlende
    Angaben werden aus ``DEFAULT_PDF_FONTS`` ergaenzt.
    """
    global _export_timestamp, _export_title, _export_subject
    global _export_hf_font, _export_hf_size, _export_hf_bold, _export_hf_italic
    _export_timestamp = datetime.datetime.now()
    _export_title = meta_title
    _export_subject = meta_subject

    fonts = _merge_fonts(fonts)
    hf_font, hf_size, hf_bold, hf_italic = fonts['header']
    th_font, th_size, th_bold, th_italic = fonts['table_header']
    tb_font, tb_size, tb_bold, tb_italic = fonts['table_body']
    _export_hf_font = hf_font
    _export_hf_size = hf_size
    _export_hf_bold = hf_bold
    _export_hf_italic = hf_italic

    _register_font()

    doc = SimpleDocTemplate(
        path,
        pagesize=landscape(A4),
        leftMargin=20, rightMargin=20,
        topMargin=30, bottomMargin=30,
        title=meta_title or 'Ereignisliste ATLogger',
        author=meta_author or 'ATLogger',
        subject=meta_subject or 'Ereignisliste Export',
        creator='ATLogger – www.atlogger.de',
        keywords='Ereignisspeicher, Ereignisliste, ATLogger, Export',
    )

    styles = getSampleStyleSheet()
    normal = styles['Normal']
    normal.fontName = _resolve_font(tb_font, bold=tb_bold, italic=tb_italic)
    normal.fontSize = tb_size
    normal.leading = tb_size * 1.2

    bold_style = styles['Normal'].clone('NormalBold')
    bold_style.fontName = _resolve_font(th_font, bold=th_bold, italic=th_italic)
    bold_style.fontSize = th_size
    bold_style.leading = th_size * 1.2

    # Spaltenbreiten aus ATLColumn.width ableiten (proportional skaliert)
    page_width = landscape(A4)[0] - 40  # Ränder abziehen
    col_count = len(header)
    if pdf_columns:
        col_widths = _calc_col_widths(pdf_columns, page_width)
    else:
        col_widths = [page_width / col_count] * col_count if col_count else None

    # Zellen als Paragraph für Zeilenumbruch bei langen Texten.
    # Service-Zeilen (auch für die Wartungstabelle verwendete Ereignisse)
    # erhalten einen rötlichen Hintergrund; direkt aufeinanderfolgende
    # Service-Zeilen wechseln dabei die Schattierung.
    shade_by_row = _ServiceRowHighlighter.shades_for_rows(service_rows, len(rows))
    data = []
    for i, row in enumerate([header] + rows):
        style = bold_style if i == 0 else normal
        cells = [Paragraph(str(cell), style) for cell in row]
        if i > 0:
            colour = shade_by_row.get(i - 1)
            if colour is not None:
                for cell in cells:
                    cell._atl_service_bg = colour
        data.append(cells)

    render_cb = _ServiceRowHighlighter() if shade_by_row else None
    table = Table(data, colWidths=col_widths, repeatRows=1, renderCB=render_cb)
    table.setStyle(TableStyle([
        ('BACKGROUND',     (0, 0), (-1, 0),  colors.HexColor('#4F81BD')),
        ('TEXTCOLOR',      (0, 0), (-1, 0),  colors.white),
        ('FONTNAME',       (0, 0), (-1, 0),  _resolve_font(th_font, bold=th_bold, italic=th_italic)),
        ('FONTNAME',       (0, 1), (-1, -1), _resolve_font(tb_font, bold=tb_bold, italic=tb_italic)),
        ('FONTSIZE',       (0, 0), (-1, 0),  th_size),
        ('FONTSIZE',       (0, 1), (-1, -1), tb_size),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#DCE6F1')]),
        ('GRID',           (0, 0), (-1, -1), 0.4, colors.grey),
        ('VALIGN',         (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING',     (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING',  (0, 0), (-1, -1), 2),
    ]))

    doc.build([table], canvasmaker=_NumberedCanvas)


def render_pdf_pages(path, zoom=2.0, max_pages=None):
    """Rendert die Seiten eines PDF zu PNG-Bytes (für die WYSIWYG-Vorschau).

    Gibt eine Liste von PNG-Bytes zurück (ein Element je Seite). ``zoom``
    skaliert die Auflösung (``1.0`` entspricht 72 dpi). ``max_pages`` begrenzt
    optional die Anzahl der gerenderten Seiten.

    Verwendet PyMuPDF (``pymupdf``/``fitz``); ist es nicht verfügbar, wird ein
    ``ImportError`` ausgelöst, den der Aufrufer abfangen kann.
    """
    try:
        import pymupdf as _fitz
    except ImportError:  # pragma: no cover - Fallback für ältere PyMuPDF-Versionen
        import fitz as _fitz

    images = []
    doc = _fitz.open(path)
    try:
        n = doc.page_count
        if max_pages is not None:
            n = min(n, max_pages)
        matrix = _fitz.Matrix(zoom, zoom)
        for i in range(n):
            page = doc.load_page(i)
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            images.append(pix.tobytes('png'))
    finally:
        doc.close()
    return images
