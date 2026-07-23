# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Regressionstest fuer den PDF-Export-Absturz bei sehr schmalen Spalten.

Bei stark dominierenden Spalten (z. B. eine sehr breite ``zusaetzliche Infos``-
Spalte neben vielen schmalen Spalten) skalierte die proportionale
Breitenberechnung einzelne Spalten unter die Summe aus Left-/Right-Padding
(6 + 6 = 12 pt). ReportLab meldete dann::

    ValueError: ... flowable given negative availWidth=...

``_calc_col_widths`` setzt zu schmale Spalten nun auf eine Mindestbreite und
verteilt den Platz neu, sodass die Gesamtbreite erhalten bleibt und kein
Absturz mehr auftritt.
"""

from reportlab.lib.pagesizes import A4, landscape

from atl.gui.pdf_export import export_pdf, _calc_col_widths, _MIN_COL_WIDTH


class _Col:
    def __init__(self, cid, width=40, hidden=False, align='left'):
        self.id = cid
        self.title = cid
        self.width = width
        self.hidden = hidden
        self.align = align


# 14 sichtbare Spalten mit EINER stark dominierenden Spalte (wie es sich beim
# Ziehen der Spaltenbreiten ergeben kann). Ohne Mindestbreiten-Klemmung
# schrumpfen die schmalen Spalten unter das Zell-Padding -> ReportLab-Absturz.
_ISSUE_WIDTHS = [72, 48, 239, 133, 220, 40, 40, 50, 40, 40, 140, 140, 40, 6000]


def _page_width():
    return landscape(A4)[0] - 40


def test_calc_col_widths_never_below_minimum():
    # Extremfall: eine dominante Spalte, viele schmale Spalten.
    cols = [_Col('big', width=5000)] + [_Col('c%d' % i, width=20) for i in range(13)]
    widths = _calc_col_widths(cols, _page_width())
    assert widths is not None
    assert min(widths) >= _MIN_COL_WIDTH - 1e-6
    # Gesamtbreite bleibt erhalten.
    assert abs(sum(widths) - _page_width()) < 1e-6


def test_calc_col_widths_all_above_padding():
    cols = [_Col('big', width=5000)] + [_Col('c%d' % i, width=20) for i in range(13)]
    widths = _calc_col_widths(cols, _page_width())
    # Padding ist 6 + 6 = 12 pt; jede Breite muss echt groesser sein.
    assert all(w > 12.0 for w in widths)


def test_calc_col_widths_min_width_fallback_equal_split():
    # Mehr Spalten als Platz fuer Mindestbreiten -> gleichmaessige Aufteilung.
    cols = [_Col('c%d' % i, width=10) for i in range(200)]
    widths = _calc_col_widths(cols, _page_width(), min_width=10.0)
    assert widths is not None
    assert len(widths) == 200
    assert abs(widths[0] - _page_width() / 200) < 1e-6


def test_calc_col_widths_unchanged_when_all_fit():
    # Wenn keine Spalte unter die Mindestbreite faellt, bleibt es rein proportional.
    cols = [_Col('a', width=100), _Col('b', width=100), _Col('c', width=100)]
    widths = _calc_col_widths(cols, 600.0)
    assert widths == [200.0, 200.0, 200.0]


def test_export_pdf_with_dominant_column_does_not_crash(tmp_path):
    header = [
        'Nr', 'Wochentag', 'Datum', 'Uhrzeit', 'Ereignis', 'MG', 'EM', 'Typ',
        'Ring', 'Adresse', 'Gruppentext', 'Meldertext', 'Meßwert',
        'zusätzliche Infos',
    ]
    cols = [_Col(h, width=w) for h, w in zip(header, _ISSUE_WIDTHS)]
    rows = [
        [str(i), 'Mo', '21.04.2026', '12:00:00', 'FEUER äöü', '1', '2', 'A',
         '1', '5', 'Gruppe', 'Melder', '3',
         'sehr langer zusätzlicher Text ' * 5]
        for i in range(40)
    ]
    out = tmp_path / 'issue_export.pdf'
    export_pdf(str(out), header, rows, meta_title='Test', pdf_columns=cols)
    assert out.is_file()
    assert out.read_bytes().startswith(b'%PDF')
