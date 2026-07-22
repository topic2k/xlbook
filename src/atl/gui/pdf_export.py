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


def _register_font():
    """Registriert DejaVuSans als 'DejaVu' und 'DejaVu-Bold' in ReportLab."""
    try:
        pdfmetrics.getFont('DejaVu')
        return  # bereits registriert
    except Exception:
        pass

    # Suchpfade: neben der EXE, im Projektverzeichnis (src/atl/fonts/), matplotlib-Fallback
    candidates = [
        os.path.join(os.path.dirname(sys.executable), 'DejaVuSans.ttf'),
        os.path.join(os.path.dirname(__file__), '..', 'fonts', 'DejaVuSans.ttf'),
    ]
    try:
        import matplotlib
        mpl_fonts = os.path.join(os.path.dirname(matplotlib.__file__), 'mpl-data', 'fonts', 'ttf')
        candidates.append(os.path.join(mpl_fonts, 'DejaVuSans.ttf'))
        candidates.append(os.path.join(mpl_fonts, 'DejaVuSans-Bold.ttf'))
    except ImportError:
        pass

    for p in candidates:
        if os.path.isfile(p):
            pdfmetrics.registerFont(TTFont('DejaVu', p))
            bold = p.replace('DejaVuSans.ttf', 'DejaVuSans-Bold.ttf')
            if os.path.isfile(bold):
                pdfmetrics.registerFont(TTFont('DejaVu-Bold', bold))
            else:
                pdfmetrics.registerFont(TTFont('DejaVu-Bold', p))
            return

    # Fallback: Helvetica (keine Umlaute, aber kein Absturz)
    pdfmetrics.registerFont(TTFont('DejaVu', 'Helvetica'))
    pdfmetrics.registerFont(TTFont('DejaVu-Bold', 'Helvetica-Bold'))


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
        self.setFont('DejaVu', 7)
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
               service_rows=None):
    """Exportiert header + rows als PDF-Tabelle im Querformat A4.

    ``service_rows`` ist eine optionale Menge/Liste 0-basierter Indizes in
    ``rows`` (ohne Kopfzeile). Diese Zeilen werden – analog zum Ausfüllen der
    Wartungstabelle – rötlich hervorgehoben (bei direkt folgenden Zeilen
    abwechselnd etwas abgedunkelt).
    """
    global _export_timestamp, _export_title, _export_subject
    _export_timestamp = datetime.datetime.now()
    _export_title = meta_title
    _export_subject = meta_subject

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
    normal.fontName = 'DejaVu'
    normal.fontSize = 7

    bold_style = styles['Normal'].clone('NormalBold')
    bold_style.fontName = 'DejaVu-Bold'
    bold_style.fontSize = 7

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
        ('FONTNAME',       (0, 0), (-1, 0),  'DejaVu-Bold'),
        ('FONTNAME',       (0, 1), (-1, -1), 'DejaVu'),
        ('FONTSIZE',       (0, 0), (-1, -1), 7),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#DCE6F1')]),
        ('GRID',           (0, 0), (-1, -1), 0.4, colors.grey),
        ('VALIGN',         (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING',     (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING',  (0, 0), (-1, -1), 2),
    ]))

    doc.build([table], canvasmaker=_NumberedCanvas)
