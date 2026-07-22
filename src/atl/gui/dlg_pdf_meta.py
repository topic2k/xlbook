# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import copy
import getpass
import io
import logging
import os
import shutil
import tempfile

import wx

from .dlg_loglist_columns import ColumnsDialog
from .pdf_export import PDF_FONT_CHOICES, DEFAULT_PDF_FONTS, export_pdf, render_pdf_pages




class PdfMetaDialog(wx.Dialog):
    """Dialog zur Eingabe von PDF-Metadaten und Spaltenauswahl vor dem PDF-Export."""

    # Grenzen und Schrittweite des Vorschau-Zooms
    _ZOOM_MIN = 0.25
    _ZOOM_MAX = 5.0
    _ZOOM_STEP = 1.25

    def __init__(self, parent, loglist_ctrl, title='', subject='', author='', device_key='', hidden_map=None, ui_widths=None, highlight_service=True, has_service_events=True, fonts=None, preview_provider=None, geom_hidden=None, geom_visible=None, preview_zoom=1.0):
        super().__init__(
            parent, wx.ID_ANY, 'PDF-Export',
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.MAXIMIZE_BOX
        )
        self._log = logging.getLogger('ATLogger.PdfMetaDialog')
        self._device_key = device_key
        self._loglist_ctrl = loglist_ctrl
        # Callable(pdf_columns, highlight_service) -> (header, rows, service_rows)
        # liefert die Beispieldaten für die WYSIWYG-Vorschau.
        self._preview_provider = preview_provider
        # Temp-Verzeichnis + aktueller Vorschau-Zustand
        self._preview_dir = None
        self._preview_pages = []      # Liste von PNG-Bytes (je Seite)
        self._preview_page = 0        # aktuell angezeigte Seite (0-basiert)
        self._preview_visible = False  # Vorschau standardmäßig ausgeblendet
        # Getrennt gespeicherte Fenstergeometrie [x, y, w, h] je Zustand
        self._geom = {
            'hidden':  self._sanitize_geom(geom_hidden),
            'visible': self._sanitize_geom(geom_visible),
        }
        # Vorschau-Zoomfaktor (1.0 == an Fensterbreite anpassen)
        self._zoom = self._clamp_zoom(preview_zoom)
        # Eigene Kopie der Spalten – wird nur für den PDF-Export verwendet
        self.pdf_columns = copy.deepcopy(loglist_ctrl.columns)
        # Aktuelle UI-Breiten in die Kopie übertragen (vor gespeicherter Reihenfolge)
        if ui_widths and isinstance(ui_widths, dict):
            for col in self.pdf_columns:
                name = getattr(col, 'id', None)
                if name and name in ui_widths:
                    col.width = ui_widths[name]
        # Gespeicherte Reihenfolge und Hidden-Flags aus Config anwenden
        if hidden_map and isinstance(hidden_map, list):
            # Neue geordnete Liste: [{id, hidden}, ...]
            name_to_col = {getattr(c, 'id', ''): c for c in self.pdf_columns}
            ordered = []
            for entry in hidden_map:
                name = entry.get('id', '') if isinstance(entry, dict) else ''
                if name and name in name_to_col:
                    col = name_to_col.pop(name)
                    col.hidden = entry.get('hidden', False)
                    if 'width' in entry and entry['width'] is not None:
                        col.width = entry['width']
                    ordered.append(col)
            # Spalten die neu hinzugekommen sind (nicht in gespeicherter Reihenfolge) anhängen
            ordered.extend(name_to_col.values())
            self.pdf_columns = ordered
        elif hidden_map and isinstance(hidden_map, dict):
            # Rückwärtskompatibilität: altes Format {id: hidden}
            for col in self.pdf_columns:
                name = getattr(col, 'id', None)
                if name and name in hidden_map:
                    col.hidden = hidden_map[name]

        # --- Felder ---
        lbl_title   = wx.StaticText(self, label='Titel (Kopfzeile Mitte):')
        lbl_subject = wx.StaticText(self, label='Betreff (Fußzeile Mitte):')
        lbl_author  = wx.StaticText(self, label='Ersteller:')

        self.txt_title   = wx.TextCtrl(self, value=title,   size=(320, -1))
        self.txt_subject = wx.TextCtrl(self, value=subject, size=(320, -1))
        self.txt_author  = wx.TextCtrl(self, value=author,  size=(320, -1))

        # Schalter: Wartungs-/Service-Ereignisse rötlich hervorheben
        self.chk_highlight = wx.CheckBox(
            self, label='Wartungs-/Service-Ereignisse farblich hervorheben'
        )
        self.chk_highlight.SetValue(bool(highlight_service))
        if not has_service_events:
            # Kein Gerät / keine Service-Ereignisse -> Schalter ohne Wirkung
            self.chk_highlight.Enable(False)
            self.chk_highlight.SetToolTip(
                'Für dieses Gerät sind keine Wartungs-/Service-Ereignisse definiert.'
            )

        # Schriftart-/Schriftgroesse-Auswahl je Bereich
        self._font_keys = [key for _label, key in PDF_FONT_CHOICES]
        self._font_labels = [label for label, _key in PDF_FONT_CHOICES]
        fonts = fonts or {}
        box_fonts = wx.StaticBox(self, label='Schriftarten')
        szr_fonts = wx.StaticBoxSizer(box_fonts, wx.VERTICAL)
        fgs_fonts = wx.FlexGridSizer(rows=3, cols=5, vgap=6, hgap=8)
        fgs_fonts.AddGrowableCol(1, 1)
        (self.cho_font_header, self.spn_size_header,
         self.chk_bold_header, self.chk_italic_header) = self._add_font_row(
            fgs_fonts, 'Kopf-/Fußzeilen:', fonts.get('header', DEFAULT_PDF_FONTS['header']))
        (self.cho_font_theader, self.spn_size_theader,
         self.chk_bold_theader, self.chk_italic_theader) = self._add_font_row(
            fgs_fonts, 'Tabellen-Kopfzeile:', fonts.get('table_header', DEFAULT_PDF_FONTS['table_header']))
        (self.cho_font_tbody, self.spn_size_tbody,
         self.chk_bold_tbody, self.chk_italic_tbody) = self._add_font_row(
            fgs_fonts, 'Tabellen-Inhalt:', fonts.get('table_body', DEFAULT_PDF_FONTS['table_body']))
        szr_fonts.Add(fgs_fonts, 0, wx.EXPAND | wx.ALL, 8)

        btn_columns = wx.Button(self, label='Spalten für PDF-Export...')
        btn_ok      = wx.Button(self, id=wx.ID_OK,     label='&OK')
        btn_cancel  = wx.Button(self, id=wx.ID_CANCEL, label='&Abbrechen')

        # --- Layout: linke Spalte (Eingaben) ---
        fgs = wx.FlexGridSizer(rows=3, cols=2, vgap=8, hgap=8)
        fgs.AddGrowableCol(1, 1)
        fgs.Add(lbl_title,   0, wx.ALIGN_CENTER_VERTICAL)
        fgs.Add(self.txt_title,   1, wx.EXPAND)
        fgs.Add(lbl_subject, 0, wx.ALIGN_CENTER_VERTICAL)
        fgs.Add(self.txt_subject, 1, wx.EXPAND)
        fgs.Add(lbl_author,  0, wx.ALIGN_CENTER_VERTICAL)
        fgs.Add(self.txt_author,  1, wx.EXPAND)

        szr_left = wx.BoxSizer(wx.VERTICAL)
        szr_left.Add(fgs, 0, wx.EXPAND | wx.ALL, 15)
        szr_left.Add(szr_fonts, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 15)
        szr_left.Add(self.chk_highlight, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 15)
        szr_left.Add(btn_columns, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 15)

        # Umschalter für die WYSIWYG-Vorschau (nur wenn Vorschau verfügbar)
        self.btn_toggle_preview = None
        if self._preview_provider is not None:
            self.btn_toggle_preview = wx.Button(self, label='Vorschau einblenden  ▸')
            szr_left.Add(self.btn_toggle_preview, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 15)

        # --- Layout: rechte Spalte (WYSIWYG-Vorschau) ---
        szr_top = wx.BoxSizer(wx.HORIZONTAL)
        szr_top.Add(szr_left, 0, wx.EXPAND)
        self._szr_top = szr_top
        self._szr_preview = None
        if self._preview_provider is not None:
            self._szr_preview = self._build_preview_panel()
            szr_top.Add(self._szr_preview, 1, wx.EXPAND | wx.ALL, 10)

        # --- Buttonleiste ---
        szr_btn = wx.BoxSizer(wx.HORIZONTAL)
        szr_btn.AddStretchSpacer()
        szr_btn.Add(btn_cancel, 0, wx.RIGHT, 5)
        szr_btn.Add(btn_ok, 0)

        szr_main = wx.BoxSizer(wx.VERTICAL)
        szr_main.Add(szr_top, 1, wx.EXPAND)
        szr_main.Add(wx.StaticLine(self), 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
        szr_main.Add(szr_btn, 0, wx.EXPAND | wx.ALL, 10)

        self.SetSizer(szr_main)

        btn_columns.Bind(wx.EVT_BUTTON, self._on_columns)
        btn_ok.Bind(wx.EVT_BUTTON, self._on_ok)
        btn_cancel.Bind(wx.EVT_BUTTON, self._on_cancel)

        # Debounce-Timer für Live-Aktualisierung der Vorschau
        self._preview_timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_preview_timer, self._preview_timer)
        # Drossel-Timer für das Neu-Einpassen bei Fenstergrößenänderung
        self._resize_timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_resize_timer, self._resize_timer)
        self._bind_preview_updates()
        self.Bind(wx.EVT_CLOSE, self._on_close)

        # Tastatur-Zoom (Strg + Plus/Minus/0) global im Dialog abfangen.
        self.Bind(wx.EVT_CHAR_HOOK, self._on_char_hook)

        # Vorschau standardmäßig ausgeblendet – Dialog kompakt anzeigen.
        if self._szr_preview is not None:
            self.btn_toggle_preview.Bind(wx.EVT_BUTTON, self._on_toggle_preview)
            self._szr_top.Show(self._szr_preview, False, recursive=True)
        self.SetMinSize((420, -1))
        self.Fit()
        # Gespeicherte Geometrie des ausgeblendeten Zustands anwenden, sonst zentrieren.
        if not self._apply_geometry('hidden'):
            self.CenterOnParent()

    def _add_font_row(self, sizer, label, value):
        """Fügt eine Zeile (Label, Schriftart-Choice, Größen-Spin, Fett, Kursiv) hinzu.

        ``value`` ist ein ``(font_key, size[, bold, italic])``-Tupel für die
        Vorbelegung (das alte 2er-Format wird weiterhin akzeptiert). Gibt
        ``(wx.Choice, wx.SpinCtrl, wx.CheckBox, wx.CheckBox)`` zurück.
        """
        font_key, size, bold, italic = self._split_font_value(value)
        cho = wx.Choice(self, choices=self._font_labels)
        try:
            idx = self._font_keys.index(font_key)
        except ValueError:
            idx = 0
        cho.SetSelection(idx)
        spn = wx.SpinCtrl(self, min=4, max=48, initial=int(round(float(size))))
        spn.SetToolTip('Schriftgröße in Punkt')
        chk_bold = wx.CheckBox(self, label='Fett')
        chk_bold.SetValue(bool(bold))
        chk_italic = wx.CheckBox(self, label='Kursiv')
        chk_italic.SetValue(bool(italic))
        sizer.Add(wx.StaticText(self, label=label), 0, wx.ALIGN_CENTER_VERTICAL)
        sizer.Add(cho, 1, wx.EXPAND)
        sizer.Add(spn, 0, wx.ALIGN_CENTER_VERTICAL)
        sizer.Add(chk_bold, 0, wx.ALIGN_CENTER_VERTICAL)
        sizer.Add(chk_italic, 0, wx.ALIGN_CENTER_VERTICAL)
        return cho, spn, chk_bold, chk_italic

    @staticmethod
    def _split_font_value(value):
        """Zerlegt einen Font-Wert in ``(font_key, size, bold, italic)``.

        Akzeptiert sowohl das alte 2er-Format ``(font_key, size)`` als auch das
        neue 4er-Format ``(font_key, size, bold, italic)``.
        """
        default = DEFAULT_PDF_FONTS['table_body']
        seq = list(value) if isinstance(value, (list, tuple)) else []
        font_key = seq[0] if len(seq) > 0 else default[0]
        size = seq[1] if len(seq) > 1 else default[1]
        bold = seq[2] if len(seq) > 2 else False
        italic = seq[3] if len(seq) > 3 else False
        return font_key, size, bool(bold), bool(italic)

    def _font_value(self, cho, spn, chk_bold, chk_italic):
        """Liest (font_key, size, bold, italic) aus den Steuerelementen einer Zeile."""
        sel = cho.GetSelection()
        if sel < 0 or sel >= len(self._font_keys):
            sel = 0
        return (self._font_keys[sel], spn.GetValue(),
                chk_bold.GetValue(), chk_italic.GetValue())

    def _on_columns(self, event):
        # ColumnsDialog braucht ein echtes wx.Window als parent.
        # Wir tauschen temporär die columns des echten Ctrl gegen unsere Kopie aus,
        # öffnen den Dialog, und stellen danach die Originalspalten wieder her.
        real_ctrl = self._loglist_ctrl
        original_columns = real_ctrl.columns
        real_ctrl.columns = self.pdf_columns
        try:
            pdf_label = 'Spalten für PDF-Ausgabe\n(Anlagentyp: %s)' % (self._device_key or '')
            dlg = ColumnsDialog(real_ctrl, label_text=pdf_label)
            if dlg.ShowModal() == wx.ID_OK:
                self.pdf_columns = dlg.get_column_defs()
                self._schedule_preview()
            dlg.Destroy()
        finally:
            real_ctrl.columns = original_columns

    # ------------------------------------------------------------------
    # Fenstergeometrie (getrennt für Vorschau sichtbar/ausgeblendet)
    # ------------------------------------------------------------------
    @staticmethod
    def _sanitize_geom(geom):
        """Normalisiert eine gespeicherte Geometrie zu ``[x, y, w, h]`` oder ``None``."""
        if not geom or not isinstance(geom, (list, tuple)) or len(geom) != 4:
            return None
        try:
            return [int(round(float(v))) for v in geom]
        except (ValueError, TypeError):
            return None

    def _current_geom_key(self):
        return 'visible' if self._preview_visible else 'hidden'

    def _capture_geometry(self, key=None):
        """Merkt die aktuelle Fenstergeometrie für den angegebenen Zustand."""
        if key is None:
            key = self._current_geom_key()
        if self.IsIconized() or self.IsMaximized():
            return
        x, y = self.GetPosition()
        w, h = self.GetSize()
        self._geom[key] = [int(x), int(y), int(w), int(h)]

    def _apply_geometry(self, key):
        """Stellt eine gespeicherte Fenstergeometrie wieder her (True bei Erfolg)."""
        geom = self._geom.get(key)
        if not geom:
            return False
        x, y, w, h = geom
        min_w, min_h = self.GetMinSize()
        if min_w > 0:
            w = max(w, min_w)
        if min_h > 0:
            h = max(h, min_h)
        self.SetSize(x, y, w, h)
        return True

    # ------------------------------------------------------------------
    # Zoom der Vorschau
    # ------------------------------------------------------------------
    @classmethod
    def _clamp_zoom(cls, zoom):
        try:
            zoom = float(zoom)
        except (ValueError, TypeError):
            zoom = 1.0
        return max(cls._ZOOM_MIN, min(cls._ZOOM_MAX, zoom))

    def _set_zoom(self, zoom):
        """Setzt den Zoomfaktor und zeichnet die aktuelle Seite neu."""
        new_zoom = self._clamp_zoom(zoom)
        if abs(new_zoom - self._zoom) < 1e-6:
            return
        self._zoom = new_zoom
        self._update_zoom_label()
        if self._preview_pages:
            self._show_page(self._preview_page)

    def _zoom_in(self):
        self._set_zoom(self._zoom * self._ZOOM_STEP)

    def _zoom_out(self):
        self._set_zoom(self._zoom / self._ZOOM_STEP)

    def _zoom_reset(self):
        self._set_zoom(1.0)

    def _available_view_size(self):
        """Stabile verfügbare Anzeigefläche (Breite, Höhe) für die Skalierung.

        Wichtig gegen die Repaint-Schleife bei „Ganze Seite": Die Größe wird
        aus ``GetSize`` abgeleitet (ändert sich **nicht**, wenn ein Scrollbalken
        erscheint/verschwindet) und reserviert immer Platz für Rahmen,
        Innenabstand und einen möglichen Scrollbalken. Dadurch bleibt die
        Bezugsgröße konstant und ein Ein-/Ausblenden der Bildlaufleisten löst
        keine oszillierende Neu-Skalierung mehr aus.
        """
        size = self.preview_win.GetSize()
        sb = wx.SystemSettings.GetMetric(wx.SYS_VSCROLL_X)
        if sb <= 0:
            sb = 17
        # 2 px Rahmen je Seite (BORDER_SUNKEN) + 8 px Innenabstand je Seite (win_szr)
        inset = 2 * (2 + 8)
        avail_w = max(size.width - inset - sb, 100)
        avail_h = max(size.height - inset - sb, 100)
        return avail_w, avail_h

    def _zoom_fit_page(self):
        """Zoomt so, dass die ganze Seite ins Vorschaufenster passt."""
        if not self._preview_pages:
            self._set_zoom(1.0)
            return
        try:
            png = self._preview_pages[self._preview_page]
            img = wx.Image(io.BytesIO(png), wx.BITMAP_TYPE_PNG)
        except Exception:
            return
        if not img.IsOk():
            return
        iw, ih = img.GetWidth(), img.GetHeight()
        if iw <= 0 or ih <= 0:
            return
        # Stabile (scrollbalken-unabhängige) Bezugsgröße verwenden, sonst
        # oszilliert das Ein-/Ausblenden der Bildlaufleisten endlos.
        avail_w, avail_h = self._available_view_size()
        # Basis-Skalierung wie in _bitmap_for_page (an Breite anpassen,
        # nicht vergrößern); der Zoomfaktor multipliziert diese Basis.
        base_scale = min(avail_w / float(iw), 1.0)
        if base_scale <= 0:
            return
        # Ziel-Skalierung: die ganze Seite (Breite UND Höhe) muss passen.
        target = min(avail_w / float(iw), avail_h / float(ih))
        self._set_zoom(target / base_scale)

    def _update_zoom_label(self):
        lbl = getattr(self, 'lbl_zoom', None)
        if lbl is not None:
            lbl.SetLabel('%d %%' % int(round(self._zoom * 100)))

    def _on_char_hook(self, event):
        """Strg + Plus/Minus/0 steuert den Vorschau-Zoom."""
        if self._preview_visible and event.ControlDown():
            key = event.GetKeyCode()
            if key in (wx.WXK_ADD, wx.WXK_NUMPAD_ADD, ord('+'), ord('=')):
                self._zoom_in()
                return
            if key in (wx.WXK_SUBTRACT, wx.WXK_NUMPAD_SUBTRACT, ord('-')):
                self._zoom_out()
                return
            if key in (ord('0'), wx.WXK_NUMPAD0):
                self._zoom_reset()
                return
        event.Skip()

    def _on_preview_wheel(self, event):
        """Mausrad über der Vorschau zoomt nur mit gedrückter Strg-Taste.

        Ohne Strg wird das Event weitergereicht, damit das Scrollfenster
        normal scrollen kann.
        """
        if not self._preview_visible or not event.ControlDown():
            event.Skip()
            return
        rotation = event.GetWheelRotation()
        if rotation > 0:
            self._zoom_in()
        elif rotation < 0:
            self._zoom_out()

    # ------------------------------------------------------------------
    # WYSIWYG-Vorschau
    # ------------------------------------------------------------------
    def _build_preview_panel(self):
        """Baut das rechte Vorschaupanel und gibt dessen Sizer zurück."""
        box = wx.StaticBox(self, label='Vorschau (WYSIWYG)')
        szr = wx.StaticBoxSizer(box, wx.VERTICAL)

        # Navigationsleiste: Seite zurück/vor, Seitenanzeige, Zoom, Aktualisieren
        self.btn_prev = wx.Button(box, label='◀', size=(36, -1))
        self.btn_next = wx.Button(box, label='▶', size=(36, -1))
        self.lbl_page = wx.StaticText(box, label='Seite –/–')
        self.btn_zoom_out = wx.Button(box, label='−', size=(36, -1))
        self.btn_zoom_in = wx.Button(box, label='+', size=(36, -1))
        self.lbl_zoom = wx.StaticText(box, label='100 %')
        self.btn_zoom_100 = wx.Button(box, label='100 %', size=(56, -1))
        self.btn_zoom_fit = wx.Button(box, label='Ganze Seite')
        self.btn_zoom_out.SetToolTip('Verkleinern (Strg + -)')
        self.btn_zoom_in.SetToolTip('Vergrößern (Strg + +)')
        self.btn_zoom_100.SetToolTip('Zoom auf 100 % zurücksetzen (Strg + 0)')
        self.btn_zoom_fit.SetToolTip('Ganze Seite ins Fenster einpassen')
        self.btn_refresh = wx.Button(box, label='Aktualisieren')

        nav = wx.BoxSizer(wx.HORIZONTAL)
        nav.Add(self.btn_prev, 0, wx.RIGHT, 4)
        nav.Add(self.btn_next, 0, wx.RIGHT, 8)
        nav.Add(self.lbl_page, 0, wx.ALIGN_CENTER_VERTICAL)
        nav.AddStretchSpacer()
        nav.Add(self.btn_zoom_out, 0, wx.RIGHT, 4)
        nav.Add(self.lbl_zoom, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
        nav.Add(self.btn_zoom_in, 0, wx.RIGHT, 8)
        nav.Add(self.btn_zoom_100, 0, wx.RIGHT, 4)
        nav.Add(self.btn_zoom_fit, 0, wx.RIGHT, 8)
        nav.Add(self.btn_refresh, 0)
        szr.Add(nav, 0, wx.EXPAND | wx.ALL, 6)

        # Scrollbares Fenster mit dem gerenderten Seitenbild
        self.preview_win = wx.ScrolledWindow(box, style=wx.BORDER_SUNKEN)
        self.preview_win.SetScrollRate(10, 10)
        self.preview_win.SetBackgroundColour(wx.Colour(120, 120, 120))
        self.preview_bmp = wx.StaticBitmap(self.preview_win)
        win_szr = wx.BoxSizer(wx.VERTICAL)
        win_szr.Add(self.preview_bmp, 0, wx.ALL, 8)
        self.preview_win.SetSizer(win_szr)
        szr.Add(self.preview_win, 1, wx.EXPAND | wx.ALL, 6)

        self.btn_prev.Bind(wx.EVT_BUTTON, lambda e: self._goto_page(self._preview_page - 1))
        self.btn_next.Bind(wx.EVT_BUTTON, lambda e: self._goto_page(self._preview_page + 1))
        self.btn_zoom_out.Bind(wx.EVT_BUTTON, lambda e: self._zoom_out())
        self.btn_zoom_in.Bind(wx.EVT_BUTTON, lambda e: self._zoom_in())
        self.btn_zoom_100.Bind(wx.EVT_BUTTON, lambda e: self._zoom_reset())
        self.btn_zoom_fit.Bind(wx.EVT_BUTTON, lambda e: self._zoom_fit_page())
        self.btn_refresh.Bind(wx.EVT_BUTTON, lambda e: self._refresh_preview())
        self.preview_win.Bind(wx.EVT_SIZE, self._on_preview_win_size)
        self.preview_win.Bind(wx.EVT_MOUSEWHEEL, self._on_preview_wheel)

        self._update_zoom_label()
        self._update_nav()
        return szr

    def _bind_preview_updates(self):
        """Bindet Änderungs-Events aller Steuerelemente an die Live-Vorschau."""
        if self._preview_provider is None:
            return
        for ctrl in (self.txt_title, self.txt_subject, self.txt_author):
            ctrl.Bind(wx.EVT_TEXT, self._on_control_changed)
        for cho in (self.cho_font_header, self.cho_font_theader, self.cho_font_tbody):
            cho.Bind(wx.EVT_CHOICE, self._on_control_changed)
        for spn in (self.spn_size_header, self.spn_size_theader, self.spn_size_tbody):
            spn.Bind(wx.EVT_SPINCTRL, self._on_control_changed)
        for chk in (self.chk_bold_header, self.chk_italic_header,
                    self.chk_bold_theader, self.chk_italic_theader,
                    self.chk_bold_tbody, self.chk_italic_tbody):
            chk.Bind(wx.EVT_CHECKBOX, self._on_control_changed)
        self.chk_highlight.Bind(wx.EVT_CHECKBOX, self._on_control_changed)

    def _on_control_changed(self, event):
        self._schedule_preview()
        event.Skip()

    def _on_toggle_preview(self, event):
        self._set_preview_visible(not self._preview_visible)

    def _set_preview_visible(self, visible):
        """Blendet die WYSIWYG-Vorschau ein bzw. aus und passt den Dialog an."""
        if self._szr_preview is None:
            return
        # Geometrie des bisherigen Zustands merken, bevor umgeschaltet wird.
        self._capture_geometry('visible' if self._preview_visible else 'hidden')
        self._preview_visible = bool(visible)
        self._szr_top.Show(self._szr_preview, self._preview_visible, recursive=True)
        self.btn_toggle_preview.SetLabel(
            'Vorschau ausblenden  ◂' if self._preview_visible
            else 'Vorschau einblenden  ▸')
        if self._preview_visible:
            # Dialog auf Vorschaubreite vergrößern (nur, wenn er zu klein ist).
            self.SetMinSize((900, 560))
            self.Layout()
            # Gespeicherte Geometrie des sichtbaren Zustands anwenden, sonst Default.
            if not self._apply_geometry('visible'):
                w, h = self.GetSize()
                self.SetSize((max(w, 980), max(h, 640)))
            self.Layout()
            self._refresh_preview()
        else:
            # Vorschau ausgeblendet -> Dialog wieder kompakt.
            self.SetMinSize((420, -1))
            self.Layout()
            # Gespeicherte Geometrie des ausgeblendeten Zustands anwenden, sonst Fit.
            if not self._apply_geometry('hidden'):
                self.Fit()

    def _schedule_preview(self, delay_ms=400):
        """Startet den Debounce-Timer für die Vorschau-Aktualisierung neu."""
        if self._preview_provider is None or not self._preview_visible:
            return
        if self._preview_timer.IsRunning():
            self._preview_timer.Stop()
        self._preview_timer.StartOnce(delay_ms)

    def _on_preview_timer(self, event):
        self._refresh_preview()

    def _refresh_preview(self):
        """Erzeugt ein Temp-PDF mit den aktuellen Einstellungen und rendert es."""
        if self._preview_provider is None or not self._preview_visible:
            return
        try:
            header, rows, service_rows = self._preview_provider(
                self.pdf_columns, self.highlight_service
            )
        except Exception:
            self._log.exception('Vorschau-Daten konnten nicht ermittelt werden')
            self._show_preview_error('Vorschaudaten nicht verfügbar.')
            return

        try:
            if self._preview_dir is None:
                self._preview_dir = tempfile.mkdtemp(prefix='atl_pdf_preview_')
            pdf_path = os.path.join(self._preview_dir, 'preview.pdf')
            export_pdf(
                pdf_path, header, rows,
                meta_title=self.meta_title,
                meta_subject=self.meta_subject,
                meta_author=self.meta_author,
                pdf_columns=self.pdf_columns,
                service_rows=service_rows,
                fonts=self.fonts,
            )
            self._preview_pages = render_pdf_pages(pdf_path, zoom=2.0)
        except Exception:
            self._log.exception('Vorschau konnte nicht erzeugt werden')
            self._show_preview_error('Vorschau konnte nicht erzeugt werden.')
            return

        if not self._preview_pages:
            self._show_preview_error('Keine Seiten für die Vorschau.')
            return
        if self._preview_page >= len(self._preview_pages):
            self._preview_page = 0
        self._show_page(self._preview_page)

    def _show_preview_error(self, message):
        """Zeigt eine Fehlermeldung statt eines Vorschaubildes an."""
        self._preview_pages = []
        self.preview_bmp.SetBitmap(wx.NullBitmap)
        self.lbl_page.SetLabel(message)
        self.preview_win.Layout()
        self.preview_win.FitInside()

    def _bitmap_for_page(self, page_index):
        """Erzeugt eine an Fensterbreite und Zoomfaktor angepasste ``wx.Bitmap``."""
        png = self._preview_pages[page_index]
        img = wx.Image(io.BytesIO(png), wx.BITMAP_TYPE_PNG)
        if not img.IsOk():
            return None
        iw, ih = img.GetWidth(), img.GetHeight()
        # Basis-Skalierung: an die verfügbare Breite anpassen (nicht vergrößern),
        # anschließend mit dem Benutzer-Zoomfaktor multiplizieren. Zoom 1.0
        # entspricht damit "an Fensterbreite angepasst". Die Bezugsbreite wird
        # scrollbalken-unabhängig ermittelt, damit das Ein-/Ausblenden der
        # Bildlaufleisten keine oszillierende Neu-Skalierung auslöst.
        avail, _avail_h = self._available_view_size()
        base_scale = min(avail / float(iw), 1.0)
        scale = base_scale * self._zoom
        if abs(scale - 1.0) > 1e-3:
            img = img.Scale(max(int(iw * scale), 1), max(int(ih * scale), 1),
                            wx.IMAGE_QUALITY_HIGH)
        return img.ConvertToBitmap()

    def _show_page(self, page_index):
        """Zeigt die Seite ``page_index`` im Vorschaufenster an."""
        if not self._preview_pages:
            return
        page_index = max(0, min(page_index, len(self._preview_pages) - 1))
        self._preview_page = page_index
        bmp = self._bitmap_for_page(page_index)
        if bmp is not None:
            self.preview_bmp.SetBitmap(bmp)
        self.preview_win.Layout()
        self.preview_win.FitInside()
        self.preview_win.Scroll(0, 0)
        self._update_nav()

    def _goto_page(self, page_index):
        if not self._preview_pages:
            return
        self._show_page(page_index)

    def _update_nav(self):
        """Aktualisiert Seitenanzeige und Aktivierung der Navigationsbuttons."""
        total = len(self._preview_pages)
        if total:
            self.lbl_page.SetLabel('Seite %d/%d' % (self._preview_page + 1, total))
        else:
            self.lbl_page.SetLabel('Seite –/–')
        self.btn_prev.Enable(self._preview_page > 0)
        self.btn_next.Enable(self._preview_page < total - 1)

    def _on_preview_win_size(self, event):
        # Bei Größenänderung das Neu-Einpassen drosseln: Ein Resize erzeugt
        # viele EVT_SIZE-Events; ohne Drosselung würde das Bild bei jedem Event
        # neu skaliert und gezeichnet. Der Timer wird bei jedem Event neu
        # gestartet und feuert erst, wenn das Größenändern eine kurze Weile
        # ruht.
        if self._preview_pages:
            if self._resize_timer.IsRunning():
                self._resize_timer.Stop()
            self._resize_timer.StartOnce(120)
        event.Skip()

    def _on_resize_timer(self, event):
        # Das aktuelle Bild einmalig an die neue Fenstergröße anpassen.
        if self._preview_pages:
            self._show_page(self._preview_page)

    def _on_close(self, event):
        self._capture_geometry()
        self._cleanup_preview()
        event.Skip()

    def _cleanup_preview(self):
        """Stoppt die Timer und entfernt das Temp-Verzeichnis der Vorschau."""
        for _attr in ('_preview_timer', '_resize_timer'):
            try:
                timer = getattr(self, _attr, None)
                if timer and timer.IsRunning():
                    timer.Stop()
            except Exception:
                pass
        if self._preview_dir:
            shutil.rmtree(self._preview_dir, ignore_errors=True)
            self._preview_dir = None

    def _on_ok(self, event):
        self._capture_geometry()
        self._cleanup_preview()
        self.EndModal(wx.ID_OK)

    def _on_cancel(self, event):
        self._capture_geometry()
        self._cleanup_preview()
        self.EndModal(wx.ID_CANCEL)

    @property
    def meta_title(self):
        return self.txt_title.GetValue().strip()

    @property
    def meta_subject(self):
        return self.txt_subject.GetValue().strip()

    @property
    def meta_author(self):
        return self.txt_author.GetValue().strip()

    @property
    def highlight_service(self):
        return self.chk_highlight.GetValue()

    @property
    def fonts(self):
        """Gibt die gewählten Schrifteinstellungen je Bereich zurück."""
        return {
            'header':       self._font_value(self.cho_font_header, self.spn_size_header,
                                             self.chk_bold_header, self.chk_italic_header),
            'table_header': self._font_value(self.cho_font_theader, self.spn_size_theader,
                                             self.chk_bold_theader, self.chk_italic_theader),
            'table_body':   self._font_value(self.cho_font_tbody, self.spn_size_tbody,
                                             self.chk_bold_tbody, self.chk_italic_tbody),
        }

    @property
    def geom_hidden(self):
        """Gespeicherte Fenstergeometrie [x, y, w, h] bei ausgeblendeter Vorschau."""
        return list(self._geom.get('hidden') or [])

    @property
    def geom_visible(self):
        """Gespeicherte Fenstergeometrie [x, y, w, h] bei sichtbarer Vorschau."""
        return list(self._geom.get('visible') or [])

    @property
    def preview_zoom(self):
        """Aktueller Vorschau-Zoomfaktor."""
        return self._zoom


def get_default_author():
    """Gibt den aktuellen Windows-Benutzernamen zurück."""
    try:
        return getpass.getuser()
    except Exception:
        return ''
