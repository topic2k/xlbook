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
und in `build-tools/ATLogger.spec` (PyInstaller) als `datas` einbinden:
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

### Optionaler Schalter im PDF-Export-Dialog

Die Hervorhebung ist optional und lässt sich pro Export im PDF-Export-Dialog
(`PdfMetaDialog`, `src/atl/gui/dlg_pdf_meta.py`) über die Checkbox
„Wartungs-/Service-Ereignisse farblich hervorheben" an-/abschalten.

- Der Zustand wird als `config.pdf_highlight_service` (Default `True`) gespeichert
  und beim nächsten Öffnen des Dialogs wiederhergestellt.
- Gibt es für das aktuelle Gerät keine Service-Ereignisse
  (`config.service_filter[str(device)]` leer), ist die Checkbox deaktiviert
  (mit erklärendem Tooltip), da die Hervorhebung dann ohnehin wirkungslos wäre.
- `loglistctrl.LoglistDV.export_table` / `export_marked` berechnen `service_rows`
  nur, wenn der Schalter aktiv ist (`meta['highlight_service']`); andernfalls wird
  `service_rows=None` an `export_pdf` übergeben und es findet keine Einfärbung statt.
- `pdf_highlight_service` ist in `mainframe.py` (`_GENERAL_KEYS`) enthalten und wird
  beim Zurücksetzen der allgemeinen Einstellungen mit auf den Default gesetzt.

## Schriftart, Schriftgröße & Fett/Kursiv (einstellbar pro Bereich)

Der PDF-Export erlaubt getrennte Schriftart, -größe sowie **Fett** und **Kursiv**
für drei Bereiche: **Kopf-/Fußzeilen** (`header`), **Tabellen-Kopfzeile**
(`table_header`) und **Tabellen-Inhalt** (`table_body`).

- Umgesetzt in `src/atl/gui/pdf_export.py`:
  - `PDF_FONT_CHOICES` – auswählbare Familien (Anzeigename, interner Schlüssel):
    `DejaVu Sans`, `DejaVu Serif`, `DejaVu Sans Mono`, `Helvetica`, `Times`,
    `Courier`.
  - `_FONT_VARIANTS` bildet den Schlüssel auf ein 4er-Tupel
    `(Regular, Bold, Italic, Bold-Italic)`-Fontnamen ab;
    `_resolve_font(key, bold=, italic=)` liefert den registrierten ReportLab-Namen.
    `DejaVu`/`DejaVuSerif`/`DejaVuSansMono` werden per `_register_font()` als TTF
    registriert (inkl. Oblique/Italic-Varianten); die übrigen sind eingebaute
    Type-1-Standardfonts (WinAnsi, Umlaute vorhanden, mit Bold/Oblique-Varianten).
  - **TTF-Registrierung zur Laufzeit** (`_font_dirs()` / `_find_font_file()` /
    `_register_ttf()`): Gesucht wird in dieser Reihenfolge – neben der EXE, in
    den gebündelten Schriften (`src/atl/fonts`), im **Windows-System-Font-
    Verzeichnis** (`%WINDIR%\Fonts`), im benutzerspezifischen Font-Verzeichnis
    (`%LOCALAPPDATA%\Microsoft\Windows\Fonts`) und – falls installiert – in den
    matplotlib-TTFs.
    - `DejaVu Sans` (`DejaVuSans.ttf` + Bold) wird bevorzugt aus den gebündelten
      Schriften geladen (umlautsicher, immer vorhanden).
    - `DejaVu Serif` (`DejaVuSerif.ttf` + Bold/Italic/BoldItalic) und
      `DejaVu Sans Mono` (`DejaVuSansMono.ttf` + Bold/Oblique/BoldOblique) werden
      **zur Laufzeit aus dem System-Font-Verzeichnis** registriert. Fehlen sie
      dort, greift ein Fallback auf DejaVu Sans (Regular bzw. Bold), damit die
      Auswahl nie ins Leere läuft und Umlaute erhalten bleiben.
    - Kursiv/Fett-Kursiv von `DejaVu Sans` kommen aus `DejaVuSans-Oblique.ttf`
      bzw. `DejaVuSans-BoldOblique.ttf` (Fallback: Regular/Bold).
    - `_register_font()` registriert alle Familien einmalig (Guard
      `_FONTS_REGISTERED`).
  - `DEFAULT_PDF_FONTS` = `{header: ('DejaVu', 7, False, False),
    table_header: ('DejaVu', 7, True, False), table_body: ('DejaVu', 7, False, False)}`
    (Tabellen-Kopfzeile ist per Default fett).
  - `export_pdf(..., fonts=...)` erhält ein Dict
    `{bereich: (font_key, size, bold, italic)}`. `_merge_fonts()` ergänzt
    fehlende/ungültige Werte robust mit den Defaults und akzeptiert weiterhin
    das alte 2er-Format `(font_key, size)` (bold/italic = False).
  - Kopf-/Fußzeile nutzt die Modul-Globals `_export_hf_font`/`_export_hf_size`/
    `_export_hf_bold`/`_export_hf_italic` (gesetzt in `export_pdf`, verwendet in
    `_NumberedCanvas._draw_header_footer`). Tabellen-Kopfzeile und -Inhalt nutzen
    die per Checkbox gewählte Bold/Italic-Variante ihrer Familie.
- Persistenz (`src/atl/config.py`, je ein einfacher Skalar):
  `pdf_font_header`/`pdf_font_size_header`/`pdf_font_bold_header`/
  `pdf_font_italic_header` (analog für `table_header` und `table_body`).
  Alle Keys sind in `mainframe._GENERAL_KEYS` (Reset „Allgemein").
- UI: `PdfMetaDialog` (`src/atl/gui/dlg_pdf_meta.py`) zeigt im Rahmen
  „Schriftarten" je Bereich ein `wx.Choice` (Familie) + `wx.SpinCtrl` (4–48 pt)
  + zwei `wx.CheckBox` (**Fett**/**Kursiv**); Property `fonts` liefert das Dict
  mit 4er-Tupeln (`_font_value`/`_split_font_value`). `loglistctrl._ask_pdf_meta`
  lädt/speichert die Config-Werte und übergibt `meta['fonts']` an `export_pdf`.

## WYSIWYG-Vorschau im PDF-Export-Dialog

Der PDF-Export-Dialog (`PdfMetaDialog`, `src/atl/gui/dlg_pdf_meta.py`) zeigt
rechts neben den Eingabefeldern eine **WYSIWYG-Vorschau** des zu erzeugenden
PDFs. Sie wird bei jeder Änderung (Titel/Betreff/Ersteller, Schriftarten/-größen,
Service-Highlight, Spaltenauswahl) automatisch aktualisiert.

- **Render-Pipeline:** In `src/atl/gui/pdf_export.py` erzeugt
  `render_pdf_pages(path, zoom=2.0, max_pages=None)` aus einem PDF eine Liste von
  PNG-Bytes (ein Element je Seite) mittels **PyMuPDF** (`import pymupdf`, Fallback
  `import fitz`). Die Funktion ist bewusst **frei von wx-Abhängigkeiten**.
- **Temp-PDF:** Der Dialog schreibt für die Vorschau ein Temp-PDF
  (`tempfile.mkdtemp(prefix='atl_pdf_preview_')` → `preview.pdf`) über dieselbe
  `export_pdf(...)`-Funktion wie der echte Export – dadurch ist die Vorschau
  pixelgenau (WYSIWYG). Das Temp-Verzeichnis wird bei OK/Abbrechen/Schließen via
  `_cleanup_preview()` gelöscht.
- **Anzeige & Navigation:** Ein `wx.ScrolledWindow` mit `wx.StaticBitmap` zeigt
  die aktuelle Seite; das Bild wird auf die Fensterbreite skaliert (Basis) und
  anschließend mit dem Benutzer-Zoom multipliziert (`_bitmap_for_page`). Buttons
  „◀/▶" blättern durch die Seiten, ein Label zeigt „Seite x/y", die Buttons
  „−/+" und ein „Volle Breite"-Label steuern/zeigen den Zoom, zusätzliche Buttons
  „Volle Breite" und „Ganze Seite" setzen den Zoom auf feste Werte, ein
  „Aktualisieren"-Button erzwingt einen Neuaufbau.
- **Zoom (Strg + Plus/Minus, Strg + Mausrad, −/+-Buttons, „Volle Breite"/„Ganze Seite"):**
  Der Zoomfaktor `_zoom` (Default `1.0` == „an Fensterbreite angepasst") wird über
  `_set_zoom` / `_zoom_in` / `_zoom_out` / `_zoom_reset` gesteuert und auf
  `_ZOOM_MIN`..`_ZOOM_MAX` (0.25–5.0, Schritt `_ZOOM_STEP` 1.25) geklemmt
  (`_clamp_zoom`). Bedienung: `−/+`-Buttons, Button „Volle Breite" (== `_zoom_reset`,
  Zoom `1.0`), Button „Ganze Seite" (`_zoom_fit_page`: passt die ganze Seite –
  Breite **und** Höhe – ins Vorschaufenster), `EVT_CHAR_HOOK` (`_on_char_hook`:
  Strg + `+`/`=`, Strg + `-`, Strg + `0` zum Zurücksetzen) und Mausrad über dem
  Vorschaufenster **nur mit gedrückter Strg-Taste** (`_on_preview_wheel`, nur bei
  sichtbarer Vorschau; ohne Strg scrollt das Rad normal). Ein Zoom neu-**skaliert**
  nur das aktuelle Seitenbild (kein erneutes PDF-Rendern). Der Faktor wird als
  `config.pdf_preview_zoom` persistiert (Property `preview_zoom`).
- **Scrollbalken-stabile Skalierung (verhindert Repaint-Schleife bei „Ganze
  Seite"):** Sowohl die Basis-Skalierung (`_bitmap_for_page`) als auch das
  Einpassen der ganzen Seite (`_zoom_fit_page`) verwenden die Hilfsmethode
  `_available_view_size()`. Diese leitet die verfügbare Anzeigefläche aus
  `preview_win.GetSize()` ab (bleibt konstant, wenn ein Scrollbalken
  erscheint/verschwindet) und reserviert immer Platz für Rahmen, Innenabstand
  und einen möglichen Scrollbalken (`wx.SYS_VSCROLL_X`). Zuvor wurde
  `GetClientSize()` benutzt, dessen Breite/Höhe sich beim Ein-/Ausblenden der
  Bildlaufleisten ändert – dadurch kam es bei „Ganze Seite" zu einer
  oszillierenden Kette aus `EVT_SIZE` → Neu-Skalieren → Scrollbalken toggeln →
  `EVT_SIZE` … (Flackern/Größenwechsel der Tabelle). Mit der stabilen Bezugsgröße
  ist das Einpassen idempotent (kein Zoom-Drift beim Re-Skalieren durch den
  Resize-Timer).
- **Fenstergeometrie getrennt je Zustand:** Fenstergröße **und** -position werden
  getrennt für **ausgeblendete** und **sichtbare** Vorschau gemerkt
  (`self._geom = {'hidden': [x,y,w,h], 'visible': [...]}`). Beim Umschalten
  (`_set_preview_visible`) wird zunächst die aktuelle Geometrie des bisherigen
  Zustands via `_capture_geometry` gesichert, danach die gespeicherte Geometrie
  des Zielzustands via `_apply_geometry` (auf `GetMinSize` geklemmt) wieder
  hergestellt; fehlt sie, greift der Default (`Fit()` bzw. Vorschaubreite). Beim
  Öffnen wird die gespeicherte `hidden`-Geometrie angewendet, sonst zentriert.
  `_on_ok`/`_on_cancel`/`_on_close` erfassen die Geometrie des aktuellen
  Zustands. `loglistctrl._ask_pdf_meta` lädt `config.pdf_dlg_geom_hidden` /
  `pdf_dlg_geom_visible` / `pdf_preview_zoom`, übergibt sie an den Dialog und
  speichert sie **immer** zurück (auch bei Abbruch, jeweils mit `cfg.save()`).
  Alle drei Keys sind in `mainframe._GENERAL_KEYS` (Reset „Allgemein").
- **Ein-/ausklappbar (Default: ausgeblendet):** Die Vorschau ist beim Öffnen des
  Dialogs **ausgeblendet**; der Dialog erscheint kompakt (nur die linke
  Eingabespalte, `Fit()`). Ein Button „Vorschau einblenden ▸" / „Vorschau
  ausblenden ◂" (`btn_toggle_preview`) schaltet sie um (`_on_toggle_preview` →
  `_set_preview_visible`). Beim Einblenden wird das Vorschau-Sizer sichtbar
  gemacht (`szr_top.Show(..., recursive=True)`), der Dialog auf Vorschaubreite
  vergrößert und **einmalig** gerendert; beim Ausblenden schrumpft er wieder via
  `Fit()`. `_schedule_preview`/`_refresh_preview` sind No-Ops, solange die
  Vorschau ausgeblendet ist (`_preview_visible`), sodass im ausgeblendeten
  Zustand kein Temp-PDF erzeugt wird. Ohne `preview_provider` gibt es weder
  Umschaltbutton noch Vorschaupanel.
- **Debounce:** Änderungen starten einen `wx.Timer` (`StartOnce(400ms)`) neu, um
  bei schnellem Tippen nicht bei jedem Zeichen zu rendern (`_schedule_preview`).
- **Repaint-Drosselung bei Fenstergrößenänderung:** `EVT_SIZE` des
  Vorschaufensters feuert beim Resize sehr häufig. Statt bei jedem Event neu zu
  skalieren/zu zeichnen, startet `_on_preview_win_size` einen eigenen
  Drossel-Timer (`_resize_timer`, `StartOnce(120ms)`) neu; erst wenn das
  Größenändern kurz ruht, passt `_on_resize_timer` das aktuelle Seitenbild
  **einmalig** über `_show_page` an die neue Breite an. Beide Timer werden in
  `_cleanup_preview()` gestoppt. Wichtig: Es wird nur neu **skaliert** (kein
  erneutes PDF-Rendern), das teure `export_pdf`/`render_pdf_pages` bleibt dem
  Inhalts-Debounce vorbehalten.
- **Beispieldaten:** `loglistctrl.LoglistDV._pdf_preview_provider(data_objects,
  max_rows=40)` liefert eine Callable
  `provider(pdf_columns, highlight_service) -> (header, rows, service_rows)` mit
  einer begrenzten Zeilenzahl (Performance). `_ask_pdf_meta(data_objects=...)`
  übergibt sie als `preview_provider` an den Dialog; `export_marked` baut die
  markierten Zeilen **vor** dem Dialog auf, damit die Vorschau die tatsächliche
  Auswahl zeigt (`export_table` nutzt `self.filtered_data`).
- **Gemerkte Spaltenauswahl (pro Gerät):** Die im Dialog „Spalten für
  PDF-Export..." gewählte Reihenfolge, Sichtbarkeit (`hidden`), Breite **und der
  Spaltentitel** (`title`) werden pro Gerät in
  `config.pdf_columns_hidden[device_key]` als geordnete Liste
  `[{id, hidden, title, width}, ...]` gespeichert. `loglistctrl._ask_pdf_meta`
  lädt sie beim Öffnen (übergeben als `hidden_map`) und speichert sie bei „OK"
  wieder zurück (`cfg.save()`); der Dialog wendet die gespeicherte Reihenfolge,
  die Hidden-Flags und den gemerkten Titel im Konstruktor auf seine
  `pdf_columns`-Kopie an (Titel nur, wenn nicht leer). Der Titel selbst wird im
  `ColumnsDialog` (Spalte „Spaltentitel", `get_column_defs` → `column_def.title`)
  editiert; da er geräteabhängig ist, überschreibt der gemerkte Wert den
  Default-Titel des Geräts. Neu hinzugekommene Spalten (nicht in der
  gespeicherten Liste) werden hinten angehängt. `pdf_columns_hidden` ist in
  `mainframe._GENERAL_KEYS` (Reset „Allgemein").
- **Robustheit:** Fehler beim Datenermitteln/Rendern werden abgefangen und als
  Text im Vorschaubereich angezeigt, statt den Dialog abstürzen zu lassen.
- **Tests:** `tests/test_pdf_preview.py` (Render-Pipeline),
  `tests/test_pdf_preview_dialog.py` (Dialog end-to-end inkl. Ein-/Ausklappen,
  `fonts`-Property, **Zoom-Grenzen/Konstruktor** und **getrennte Geometrie je
  Zustand**, **Zoom „Volle Breite"/„Ganze Seite"** und **Anwenden gespeicherter
  Spaltenauswahl**, mit wx-`importorskip`), `tests/test_pdf_columns_persist.py`
  (Config-Round-Trip von `pdf_columns_hidden`) und `tests/test_pdf_fonts.py`
  (Font-Modell `_resolve_font`/`_merge_fonts`, Rückwärtskompatibilität, Export mit
  Fett/Kursiv).

## Einstellungsdialog als Notebook + erweiterte PDF-Metadaten

Der PDF-Export-Dialog (`PdfMetaDialog`, `src/atl/gui/dlg_pdf_meta.py`) legt seine
Einstellungen in einem `wx.Notebook` (`self.notebook`) mit drei Registerkarten ab
(die WYSIWYG-Vorschau bleibt rechts daneben, der „Vorschau einblenden"-Button
unter dem Notebook):

- **„Metadaten"** (`page_meta`): Titel (`txt_title`), Betreff (`txt_subject`),
  Ersteller (`txt_author`) sowie **neu** Stichwörter (`txt_keywords`) und
  Erstellungsprogramm (`txt_creator`).
- **„Schriftarten"** (`page_fonts`): die drei Font-Zeilen (Kopf-/Fußzeilen,
  Tabellen-Kopfzeile, Tabellen-Inhalt). `_add_font_row(parent, sizer, label,
  value)` erhält jetzt das `parent`-Fenster (die Notebook-Seite), da die
  Steuerelemente Kinder der Seite sein müssen (nicht mehr `self`).
- **„Optionen"** (`page_opts`): Checkbox „Wartungs-/Service-Ereignisse farblich
  hervorheben" und Button „Spalten für PDF-Export...".

Erweiterte PDF-Metadaten (`export_pdf(..., meta_keywords='', meta_creator='')`):
- `meta_keywords` → PDF-`keywords`, `meta_creator` → PDF-`creator`. Bleiben sie
  leer, greifen die bisherigen Vorgaben (`Ereignisspeicher, …` bzw.
  `ATLogger – www.atlogger.de`).
- Getter am Dialog: `meta_keywords`, `meta_creator` (analog `meta_title` etc.).
- Persistenz (`src/atl/config.py`): `pdf_title`, `pdf_subject`, `pdf_keywords`,
  `pdf_creator` (alle Default `''`). `loglistctrl._ask_pdf_meta` lädt sie beim
  Öffnen, gibt `keywords`/`creator` an den Dialog und speichert alle vier bei
  „OK" zurück; `_write_export` reicht `meta['keywords']`/`meta['creator']` an
  `export_pdf` durch.
- Tests: `tests/test_pdf_meta_notebook.py` (eingebettete Metadaten via PyMuPDF,
  Vorgaben bei leeren Werten, Notebook mit drei Seiten, neue Getter).

## Offene Punkte / TODOs
- [ ] Font-Pfad für PyInstaller-Build testen (`.spec` anpassen)
- [ ] Spaltenbreiten aus `AtlColumn.width` ableiten statt gleichmäßig verteilen
- [ ] Seitenkopf mit Anlagenname / Datum / ATLogger-Logo?
- [ ] Filterinformationen (aktiver Datumsfilter etc.) im PDF-Kopf ausgeben?
- [ ] `_export_pdf` als eigene Datei `pdf_export.py` auslagern (Trennung von Concerns)
