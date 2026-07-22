# PDF-Export mit ReportLab – Notizen & Erkenntnisse

## Ziel
Export der Ereignisliste (`LoglistDV`) als PDF-Datei, analog zu CSV/TSV/XLSX/ODS.

## ReportLab API-Wahl
- **`platypus`** (High-Level) verwenden – nicht `canvas` (Low-Level).
- Relevante Klassen: `SimpleDocTemplate`, `Table`, `TableStyle`, `Paragraph`
- Seitenformat: `landscape(A4)` – die Ereignisliste ist breit.

## Integration in bestehenden Code

### 1. Abhängigkeit hinzufügen
```powershell
uv add reportlab
```

### 2. `WILDCARD_SAVE` in `loglistctrl.py` erweitern
```python
WILDCARD_SAVE = (
    "Komma-getrennte Liste (*.csv)|*.csv;*.CSV"
    "|Tab-getrennte Liste (*.tsv)|*.tsv;*.TSV"
    "|Excel 2007-2019 (*.xlsx)|*.xlsx;*.XLSX"
    "|ODF-Tabellendokument (*.ods)|*.ods;*.ODS"
    "|PDF-Dokument (*.pdf)|*.pdf;*.PDF"   # NEU – filter_idx == 4
)
```

### 3. Neue IDs in `loglistctrl.py`
```python
ID_EXPORT_TABLE_PDF  = wx.NewIdRef()
ID_EXPORT_MARKED_PDF = wx.NewIdRef()
```

### 4. Kontextmenü (`on_context_menu`) erweitern
```python
exp_tbl_sub.Append(ID_EXPORT_TABLE_PDF,  'PDF-Dokument (*.pdf)')
exp_mkd_sub.Append(ID_EXPORT_MARKED_PDF, 'PDF-Dokument (*.pdf)')
# Bindings:
self.Bind(wx.EVT_MENU, lambda evt: self.export_table(4),  id=ID_EXPORT_TABLE_PDF)
self.Bind(wx.EVT_MENU, lambda evt: self.export_marked(4), id=ID_EXPORT_MARKED_PDF)
```

### 5. `_write_export` in `loglistctrl.py` erweitern
```python
elif filter_idx == 4:  # PDF
    _export_pdf(path, header, rows)
```

## Hilfsfunktion `_export_pdf`

```python
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

def _export_pdf(path, header, rows):
    # Umlaut-sicherer Font registrieren (siehe Abschnitt "Umlaute")
    _register_font()

    doc = SimpleDocTemplate(
        path,
        pagesize=landscape(A4),
        leftMargin=20, rightMargin=20,
        topMargin=30, bottomMargin=30,
        title='Ereignisliste ATLogger'
    )

    styles = getSampleStyleSheet()
    normal = styles['Normal']
    normal.fontName = 'DejaVu'
    normal.fontSize = 7

    # Zellen als Paragraph für Zeilenumbruch bei langen Texten
    data = []
    for i, row in enumerate([header] + rows):
        fn = 'DejaVu-Bold' if i == 0 else 'DejaVu'
        data.append([Paragraph(str(cell), styles['Normal']) for cell in row])

    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ('BACKGROUND',    (0, 0), (-1, 0),  colors.HexColor('#4F81BD')),
        ('TEXTCOLOR',     (0, 0), (-1, 0),  colors.white),
        ('FONTNAME',      (0, 0), (-1, 0),  'DejaVu-Bold'),
        ('FONTNAME',      (0, 1), (-1, -1), 'DejaVu'),
        ('FONTSIZE',      (0, 0), (-1, -1), 7),
        ('ROWBACKGROUNDS',(0, 1), (-1, -1), [colors.white, colors.HexColor('#DCE6F1')]),
        ('GRID',          (0, 0), (-1, -1), 0.4, colors.grey),
        ('VALIGN',        (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING',    (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]))

    def add_page_number(canvas, doc):
        canvas.saveState()
        canvas.setFont('DejaVu', 7)
        canvas.setFillColor(colors.grey)
        page_num = f'Seite {doc.page}'
        canvas.drawRightString(landscape(A4)[0] - 20, 15, page_num)
        canvas.restoreState()

    doc.build([table], onFirstPage=add_page_number, onLaterPages=add_page_number)
```

## Umlaute / Sonderzeichen (kritisch!)

ReportLab-Standardfonts (Helvetica, Times) unterstützen **keine deutschen Umlaute**.
Lösung: TTF-Font registrieren.

```python
import os, sys

def _register_font():
    """Registriert DejaVuSans als 'DejaVu' und 'DejaVu-Bold' in ReportLab."""
    try:
        pdfmetrics.getFont('DejaVu')
        return  # bereits registriert
    except Exception:
        pass

    # Suchpfade: neben der EXE, im Projektverzeichnis, matplotlib-Fallback
    candidates = [
        os.path.join(os.path.dirname(sys.executable), 'DejaVuSans.ttf'),
        os.path.join(os.path.dirname(__file__), '..', '..', 'fonts', 'DejaVuSans.ttf'),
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
            return

    # Fallback: Helvetica (keine Umlaute, aber kein Absturz)
    pdfmetrics.registerFont(TTFont('DejaVu', 'Helvetica'))
```

### Empfehlung für Deployment
Die Datei `DejaVuSans.ttf` und `DejaVuSans-Bold.ttf` in `src/atl/fonts/` ablegen
und in `ATLogger.spec` (PyInstaller) als `datas` einbinden:
```python
datas=[('src/atl/fonts/*.ttf', 'atl/fonts')],
```

## Spaltenbreiten

ReportLab kann Breiten automatisch schätzen (`colWidths=None`), aber bei vielen
Spalten ist manuelles Berechnen besser:

```python
page_width = landscape(A4)[0] - 40  # Ränder abziehen
col_count = len(header)
col_widths = [page_width / col_count] * col_count
table = Table(data, colWidths=col_widths, repeatRows=1)
```

Alternativ: Spaltenbreiten aus den `AtlColumn`-Definitionen (`c.width`) ableiten
und proportional auf die Seitenbreite skalieren.

## Service-/Wartungs-Ereignisse hervorheben (`TableRenderCB`)

Ereignisse, die auch zum Ausfüllen der Wartungstabelle verwendet werden
(`config.service_filter[str(device)]`), werden im PDF rötlich hinterlegt.

- Umgesetzt in `src/atl/gui/pdf_export.py` über die ReportLab-5-`Table`-Option
  `renderCB` (abstrakte Basis `reportlab.platypus.tables.TableRenderCB`).
  Klasse: `_ServiceRowHighlighter`.
- `export_pdf(..., service_rows=...)` erhält die 0-basierten Indizes der
  Service-Datenzeilen (Header ausgenommen). `loglistctrl.LoglistDV`
  (`_service_events` / `_service_row_indices`) berechnet diese für
  `export_table` und `export_marked` und übergibt sie via `meta['service_rows']`.
- Zwei rötliche Töne (`_SHADES`): direkt aufeinanderfolgende Service-Zeilen
  wechseln hell/dunkel ab (`shades_for_rows()`), damit sie sich abheben;
  Nicht-Service-Zeilen behalten die normalen `ROWBACKGROUNDS`.
- **Wichtig:** ReportLab verpackt Flowable-Zellen beim Layout in ein
  `_ExpandedCellTuple` (Tuple). Die Farbe wird als Attribut `_atl_service_bg`
  am `Paragraph` markiert und in `startCell` **auch in Tuple-Elementen** gesucht
  (`_cell_bg`). Das ist robust gegenüber Seitenumbrüchen (Zellobjekte bleiben
  beim Splitten erhalten, die Zeilennummern werden neu vergeben).
- Gezeichnet wird in `startCell` (vor dem Zelltext, über den `ROWBACKGROUNDS`).

## Offene Punkte / TODOs
- [ ] Font-Pfad für PyInstaller-Build testen (`.spec` anpassen)
- [ ] Spaltenbreiten aus `AtlColumn.width` ableiten statt gleichmäßig verteilen
- [ ] Seitenkopf mit Anlagenname / Datum / ATLogger-Logo?
- [ ] Filterinformationen (aktiver Datumsfilter etc.) im PDF-Kopf ausgeben?
- [ ] `_export_pdf` als eigene Datei `pdf_export.py` auslagern (Trennung von Concerns)
