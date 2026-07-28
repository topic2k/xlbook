# -*- coding: utf-8 -*-

# Copyright (C) 2023 Torsten Pieper <t.pieper@alarm-tec.de>

import wx
import wx.grid

from .defs import *


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

_LINE_STYLE_NAMES = [
    ("Keine", XLBOOK_LINE_STYLE_NO_LINE),
    ("Dünn", XLBOOK_LINE_STYLE_THIN),
    ("Mittel", XLBOOK_LINE_STYLE_MEDIUM),
    ("Gestrichelt", XLBOOK_LINE_STYLE_DASHED),
    ("Gepunktet", XLBOOK_LINE_STYLE_DOTTED),
    ("Dick", XLBOOK_LINE_STYLE_THICK),
    ("Doppelt", XLBOOK_LINE_STYLE_DOUBLE),
    ("Haar", XLBOOK_LINE_STYLE_HAIR),
]

_FORMAT_TYPE_NAMES = [
    ("Text", XLBOOK_FORMAT_TEXT),
    ("Datum", XLBOOK_FORMAT_DATE),
    ("Uhrzeit", XLBOOK_FORMAT_TIME),
    ("Zahl", XLBOOK_FORMAT_NUMBER),
    ("Allgemein", XLBOOK_FORMAT_GENERAL),
    ("Benutzerdefiniert", XLBOOK_FORMAT_CUSTOM),
]

# Vordefinierte Formatstrings für Datum und Uhrzeit (Excel-Syntax)
_DATE_FORMAT_PRESETS = [
    ("TT.MM.JJJJ",              "DD.MM.YYYY"),
    ("TT.MM.JJ",                "DD.MM.YY"),
    ("TT. MMMM JJJJ",          "DD. MMMM YYYY"),
    ("TT. MMM JJJJ",           "DD. MMM YYYY"),
    ("MMMM JJJJ",              "MMMM YYYY"),
    ("MMM JJJJ",               "MMM YYYY"),
    ("TT.MM.JJJJ HH:MM",       "DD.MM.YYYY HH:MM"),
    ("TT.MM.JJJJ HH:MM:SS",    "DD.MM.YYYY HH:MM:SS"),
    ("JJJJ-MM-TT",             "YYYY-MM-DD"),
    ("JJJJ-MM-TT HH:MM:SS",    "YYYY-MM-DD HH:MM:SS"),
    ("TT/MM/JJJJ",             "DD/MM/YYYY"),
    ("MM/TT/JJJJ",             "MM/DD/YYYY"),
]

_TIME_FORMAT_PRESETS = [
    ("HH:MM",                  "HH:MM"),
    ("HH:MM:SS",               "HH:MM:SS"),
    ("HH:MM AM/PM",            "HH:MM AM/PM"),
    ("HH:MM:SS AM/PM",         "HH:MM:SS AM/PM"),
    ("[HH]:MM:SS",             "[HH]:MM:SS"),
    ("MM:SS",                  "MM:SS"),
]

_NUMBER_FORMAT_PRESETS = [
    ("1234",                    "0"),
    ("1234,57",                 "#,##0.00"),
    ("1.234",                   "#,##0"),
    ("1.234,57",                "#,##0.00"),
    ("-1234",                   "-0"),
    ("-1234,57",                "-#,##0.00"),
    ("1234 (rot negativ)",      "#,##0;[RED]-#,##0"),
    ("1234,57 (rot negativ)",   "#,##0.00;[RED]-#,##0.00"),
    ("1234 (Vorzeichen)",       "+#,##0;-#,##0;0"),
    ("1234,57 (Vorzeichen)",    "+#,##0.00;-#,##0.00;0.00"),
    ("12%",                     "0%"),
    ("12,34%",                  "0.00%"),
    ("1,23E+03",                "0.00E+00"),
    ("1 234/5",                 "# ?/?"),
    ("1 23/45",                 "# ??/??"),
]

_FORMAT_PRESETS = {
    XLBOOK_FORMAT_DATE: _DATE_FORMAT_PRESETS,
    XLBOOK_FORMAT_TIME: _TIME_FORMAT_PRESETS,
    XLBOOK_FORMAT_NUMBER: _NUMBER_FORMAT_PRESETS,
}

_HALIGN_NAMES = [
    ("Standard", XLBOOK_ALIGN_INVALID),
    ("Links", XLBOOK_ALIGN_LEFT),
    ("Zentriert", XLBOOK_ALIGN_CENTER),
    ("Rechts", XLBOOK_ALIGN_RIGHT),
]

_VALIGN_NAMES = [
    ("Standard", XLBOOK_ALIGN_INVALID),
    ("Oben", XLBOOK_ALIGN_TOP),
    ("Mitte", wx.ALIGN_CENTER),
    ("Unten", XLBOOK_ALIGN_BOTTOM),
]


# ---------------------------------------------------------------------------
# Rahmen-Panel mit anklickbaren Linien
# ---------------------------------------------------------------------------

class BorderPreviewPanel(wx.Panel):
    """Zeigt eine 2x2-Zellen-Vorschau mit anklickbaren Rahmenlinien."""

    def __init__(self, parent, on_change=None):
        super().__init__(parent, size=(180, 160))
        self.SetMinSize((180, 160))
        self.SetBackgroundColour(wx.WHITE)

        # Zustand: welche Rahmen sind aktiv
        self._borders = {
            'outer_top': False,
            'outer_right': False,
            'outer_bottom': False,
            'outer_left': False,
            'inner_h': False,
            'inner_v': False,
            'diag_down': False,
            'diag_up': False,
        }
        # Optionaler Callback, der bei Benutzer-Klick aufgerufen wird, damit
        # das umschließende Panel ein "dirty"-Flag setzen kann.
        self._on_change = on_change

        self.Bind(wx.EVT_PAINT, self._on_paint)
        self.Bind(wx.EVT_LEFT_UP, self._on_click)

    def _cell_rect(self):
        """Gibt (x0, y0, w, h) des Gesamt-Gitters zurück."""
        W, H = self.GetClientSize()
        margin = 20
        x0 = margin
        y0 = margin
        w = W - 2 * margin
        h = H - 2 * margin
        return x0, y0, w, h

    def _on_paint(self, _event):
        dc = wx.PaintDC(self)
        dc.Clear()
        x0, y0, w, h = self._cell_rect()
        mx = x0 + w // 2
        my = y0 + h // 2

        active_pen = wx.Pen(wx.BLACK, 2)
        inactive_pen = wx.Pen(wx.Colour(200, 200, 200), 1, wx.PENSTYLE_DOT)

        def draw(key, x1, y1, x2, y2):
            if self._borders.get(key):
                dc.SetPen(active_pen)
            else:
                dc.SetPen(inactive_pen)
            dc.DrawLine(x1, y1, x2, y2)

        draw('outer_top',    x0, y0, x0 + w, y0)
        draw('outer_bottom', x0, y0 + h, x0 + w, y0 + h)
        draw('outer_left',   x0, y0, x0, y0 + h)
        draw('outer_right',  x0 + w, y0, x0 + w, y0 + h)
        draw('inner_h',      x0, my, x0 + w, my)
        draw('inner_v',      mx, y0, mx, y0 + h)
        draw('diag_down',    x0, y0, x0 + w, y0 + h)
        draw('diag_up',      x0, y0 + h, x0 + w, y0)

    def _on_click(self, event):
        x, y = event.GetPosition()
        x0, y0, w, h = self._cell_rect()
        mx = x0 + w // 2
        my = y0 + h // 2
        tol = 8

        def near(val, target):
            return abs(val - target) < tol

        toggled = False
        if near(y, y0) and x0 <= x <= x0 + w:
            self._borders['outer_top'] = not self._borders['outer_top']; toggled = True
        elif near(y, y0 + h) and x0 <= x <= x0 + w:
            self._borders['outer_bottom'] = not self._borders['outer_bottom']; toggled = True
        elif near(x, x0) and y0 <= y <= y0 + h:
            self._borders['outer_left'] = not self._borders['outer_left']; toggled = True
        elif near(x, x0 + w) and y0 <= y <= y0 + h:
            self._borders['outer_right'] = not self._borders['outer_right']; toggled = True
        elif near(y, my) and x0 <= x <= x0 + w:
            self._borders['inner_h'] = not self._borders['inner_h']; toggled = True
        elif near(x, mx) and y0 <= y <= y0 + h:
            self._borders['inner_v'] = not self._borders['inner_v']; toggled = True

        if not toggled:
            # Diagonalen: Nähe zur Linie prüfen
            # diag_down: von (x0,y0) nach (x0+w, y0+h)
            # Geradengleichung: (y-y0)/(h) = (x-x0)/(w)
            if w > 0 and h > 0:
                dy_down = abs((y - y0) * w - (x - x0) * h) / (w * h) ** 0.5
                dy_up = abs((y - (y0 + h)) * w - (x - x0) * (-h)) / (w * h) ** 0.5
                if dy_down < tol * 2 and x0 <= x <= x0 + w:
                    self._borders['diag_down'] = not self._borders['diag_down']
                    toggled = True
                elif dy_up < tol * 2 and x0 <= x <= x0 + w:
                    self._borders['diag_up'] = not self._borders['diag_up']
                    toggled = True

        if toggled and self._on_change:
            self._on_change()
        self.Refresh()

    def set_borders(self, state: dict):
        self._borders.update(state)
        self.Refresh()

    def get_borders(self) -> dict:
        return dict(self._borders)


# ---------------------------------------------------------------------------
# Tab: Zellformat
# ---------------------------------------------------------------------------

class _FormatPanel(wx.Panel):
    def __init__(self, parent, cell):
        super().__init__(parent)
        self._cell = cell

        # Pristine-Flags: True solange der Benutzer das Feld nicht angefasst hat
        self._type_pristine = True
        self._str_pristine = True

        sizer = wx.BoxSizer(wx.VERTICAL)

        sizer.Add(wx.StaticText(self, label="Zellformat:"), 0, wx.ALL, 6)
        self._fmt_choice = wx.Choice(self, choices=[n for n, _ in _FORMAT_TYPE_NAMES])
        cur_fmt = cell.format_type if cell else XLBOOK_FORMAT_TEXT
        for i, (_, v) in enumerate(_FORMAT_TYPE_NAMES):
            if v == cur_fmt:
                self._fmt_choice.SetSelection(i)
                break
        else:
            self._fmt_choice.SetSelection(0)
        sizer.Add(self._fmt_choice, 0, wx.ALL | wx.EXPAND, 6)

        # Preset-Dropdown (nur für Datum/Uhrzeit sichtbar)
        self._preset_label = wx.StaticText(self, label="Formatvorlage:")
        sizer.Add(self._preset_label, 0, wx.ALL, 6)
        self._preset_choice = wx.Choice(self, choices=[])
        sizer.Add(self._preset_choice, 0, wx.ALL | wx.EXPAND, 6)

        sizer.Add(wx.StaticText(self, label="Formatstring:"), 0, wx.ALL, 6)
        self._fmt_str = wx.TextCtrl(self, value=cell.format_str if cell else '@')
        sizer.Add(self._fmt_str, 0, wx.ALL | wx.EXPAND, 6)

        self.SetSizer(sizer)

        self._fmt_choice.Bind(wx.EVT_CHOICE, self._on_type_changed)
        self._preset_choice.Bind(wx.EVT_CHOICE, self._on_preset_changed)
        self._fmt_str.Bind(wx.EVT_TEXT, self._on_str_changed)

        # Initialen Zustand setzen
        self._update_presets(cur_fmt)
        # Das Formatstring-Feld ist nur aktiv, wenn sein Wert verwendet wird
        # ("Benutzerdefiniert" oder Preset "(benutzerdefiniert)").
        self._update_fmt_str_enabled()

    def _update_presets(self, fmt_type):
        presets = _FORMAT_PRESETS.get(fmt_type)
        has_presets = bool(presets)
        self._preset_label.Show(has_presets)
        self._preset_choice.Show(has_presets)
        if has_presets:
            self._preset_choice.Clear()
            self._preset_choice.Append("(benutzerdefiniert)")
            for label, _ in presets:
                self._preset_choice.Append(label)
            # Aktuellen Formatstring mit Preset abgleichen
            cur_str = self._fmt_str.GetValue()
            sel = 0
            for i, (_, fmt) in enumerate(presets):
                if fmt == cur_str:
                    sel = i + 1
                    break
            self._preset_choice.SetSelection(sel)
        self.Layout()
        parent = self.GetParent()
        if parent:
            parent.Layout()

    def _on_type_changed(self, _event):
        self._type_pristine = False
        fmt_type = self.get_format_type()
        self._update_presets(fmt_type)
        self._update_fmt_str_enabled()

    def _update_fmt_str_enabled(self):
        """Das Formatstring-TextCtrl darf nur aktiv sein, wenn sein Wert auch
        als Formatstring verwendet wird: entweder weil als Zellformat
        "Benutzerdefiniert" gewählt ist, oder weil im Preset-Dropdown der
        Eintrag "(benutzerdefiniert)" ausgewählt ist."""
        self._fmt_str.Enable(self._should_use_custom_str())

    def _is_custom_preset_selected(self):
        """True, wenn für den aktuellen Zelltyp Presets angezeigt werden und
        darin der Eintrag "(benutzerdefiniert)" (Index 0) gewählt ist."""
        presets = _FORMAT_PRESETS.get(self.get_format_type())
        if not presets:
            return False
        return self._preset_choice.GetSelection() == 0

    def _should_use_custom_str(self):
        """True, wenn der Wert des Formatstring-TextCtrls als Formatstring
        verwendet werden soll."""
        return self.is_custom_format() or self._is_custom_preset_selected()

    def _on_preset_changed(self, _event):
        self._str_pristine = False
        fmt_type = self.get_format_type()
        presets = _FORMAT_PRESETS.get(fmt_type, [])
        idx = self._preset_choice.GetSelection()
        if idx > 0 and (idx - 1) < len(presets):
            _, fmt_str = presets[idx - 1]
            self._fmt_str.SetValue(fmt_str)
        # Bei "(benutzerdefiniert)" (Index 0) das TextCtrl aktivieren, sonst
        # deaktivieren.
        self._update_fmt_str_enabled()

    def _on_str_changed(self, _event):
        self._str_pristine = False

    def is_format_type_changed(self):
        return not self._type_pristine

    def is_format_str_changed(self):
        # Wenn der Formatstring verwendet werden soll (Zellformat
        # "Benutzerdefiniert" oder Preset "(benutzerdefiniert)"), wird der Wert
        # des TextCtrls immer angewendet, auch wenn er nicht editiert wurde.
        return (not self._str_pristine) or self._should_use_custom_str()

    def get_format_type(self):
        idx = self._fmt_choice.GetSelection()
        if idx < 0:
            return XLBOOK_FORMAT_TEXT
        return _FORMAT_TYPE_NAMES[idx][1]

    def is_custom_format(self):
        return self.get_format_type() == XLBOOK_FORMAT_CUSTOM

    def get_format_str(self):
        return self._fmt_str.GetValue()


# ---------------------------------------------------------------------------
# Tab: Schrift
# ---------------------------------------------------------------------------

class _FontPanel(wx.Panel):
    def __init__(self, parent, attr):
        super().__init__(parent)
        self._attr = attr

        # "Pristine"-Flags: True, solange der Benutzer den Wert noch nicht
        # angefasst hat. Wird in OnFormatCells ausgewertet, um nicht
        # explizit gesetzte Schrift/Schriftfarbe nicht zu überschreiben.
        self._font_pristine = True
        self._colour_pristine = True
        # Merken, ob die Zelle überhaupt einen gültigen Font/Farbe hatte
        self._had_font = bool(attr and attr.GetFont().IsOk()) if attr else False
        self._had_colour = bool(attr and attr.GetTextColour().IsOk()) if attr else False

        sizer = wx.BoxSizer(wx.VERTICAL)

        # Font picker
        sizer.Add(wx.StaticText(self, label="Schriftart und -größe:"), 0, wx.ALL, 6)
        fnt = attr.GetFont() if attr else wx.NullFont
        if not fnt.IsOk():
            fnt = wx.SystemSettings.GetFont(wx.SYS_DEFAULT_GUI_FONT)
        self._font_picker = wx.FontPickerCtrl(self, font=fnt,
                                               style=wx.FNTP_FONTDESC_AS_LABEL | wx.FNTP_USE_TEXTCTRL)
        sizer.Add(self._font_picker, 0, wx.ALL | wx.EXPAND, 6)
        self._font_picker.Bind(wx.EVT_FONTPICKER_CHANGED, self._on_font_changed)

        # Stil-Checkboxen
        style_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self._cb_bold = wx.CheckBox(self, label="Fett")
        self._cb_italic = wx.CheckBox(self, label="Kursiv")
        self._cb_underline = wx.CheckBox(self, label="Unterstrichen")
        self._cb_strike = wx.CheckBox(self, label="Durchgestrichen")
        style_sizer.Add(self._cb_bold, 0, wx.ALL, 4)
        style_sizer.Add(self._cb_italic, 0, wx.ALL, 4)
        style_sizer.Add(self._cb_underline, 0, wx.ALL, 4)
        style_sizer.Add(self._cb_strike, 0, wx.ALL, 4)
        sizer.Add(style_sizer, 0, wx.ALL, 4)

        if fnt.IsOk():
            self._cb_bold.SetValue(fnt.GetWeight() == wx.FONTWEIGHT_BOLD)
            self._cb_italic.SetValue(fnt.GetStyle() == wx.FONTSTYLE_ITALIC)
            self._cb_underline.SetValue(fnt.GetUnderlined())
            self._cb_strike.SetValue(fnt.GetStrikethrough())

        # Bei jeder Änderung der Stil-Checkboxen den Font als "berührt" markieren
        for _cb in (self._cb_bold, self._cb_italic, self._cb_underline, self._cb_strike):
            _cb.Bind(wx.EVT_CHECKBOX, self._on_font_style_changed)

        # Schriftfarbe
        colour_sizer = wx.BoxSizer(wx.HORIZONTAL)
        colour_sizer.Add(wx.StaticText(self, label="Schriftfarbe:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        txt_colour = attr.GetTextColour() if attr else wx.BLACK
        if not txt_colour.IsOk():
            txt_colour = wx.BLACK
        self._colour_btn = wx.ColourPickerCtrl(self, colour=txt_colour)
        self._colour_btn.Bind(wx.EVT_COLOURPICKER_CHANGED, self._on_colour_changed)
        colour_sizer.Add(self._colour_btn, 0)
        sizer.Add(colour_sizer, 0, wx.ALL, 6)

        self.SetSizer(sizer)

    def _on_font_changed(self, event):
        self._font_pristine = False
        fnt = event.GetFont()
        if fnt.IsOk():
            self._cb_bold.SetValue(fnt.GetWeight() == wx.FONTWEIGHT_BOLD)
            self._cb_italic.SetValue(fnt.GetStyle() == wx.FONTSTYLE_ITALIC)
            self._cb_underline.SetValue(fnt.GetUnderlined())
            self._cb_strike.SetValue(fnt.GetStrikethrough())

    def _on_font_style_changed(self, _event):
        self._font_pristine = False

    def _on_colour_changed(self, _event):
        self._colour_pristine = False

    def is_font_changed(self):
        """True, wenn Font/Stil vom Benutzer angefasst wurde ODER die Zelle
        bereits einen explizit gesetzten Font hatte (dann darf zurückgeschrieben
        werden, weil Wert beim Öffnen korrekt vorbelegt wurde)."""
        return (not self._font_pristine) or self._had_font

    def is_colour_changed(self):
        """True, wenn die Textfarbe vom Benutzer angefasst wurde ODER die Zelle
        bereits eine explizit gesetzte Farbe hatte."""
        return (not self._colour_pristine) or self._had_colour

    def get_font(self):
        fnt = self._font_picker.GetSelectedFont()
        fnt.SetWeight(wx.FONTWEIGHT_BOLD if self._cb_bold.GetValue() else wx.FONTWEIGHT_NORMAL)
        fnt.SetStyle(wx.FONTSTYLE_ITALIC if self._cb_italic.GetValue() else wx.FONTSTYLE_NORMAL)
        fnt.SetUnderlined(self._cb_underline.GetValue())
        fnt.SetStrikethrough(self._cb_strike.GetValue())
        return fnt

    def get_text_colour(self):
        return self._colour_btn.GetColour()


# ---------------------------------------------------------------------------
# Tab: Ausrichtung
# ---------------------------------------------------------------------------

class _AlignPanel(wx.Panel):
    def __init__(self, parent, attr):
        super().__init__(parent)

        # Pristine-Flags pro Feld
        self._h_pristine = True
        self._v_pristine = True
        self._wrap_pristine = True

        sizer = wx.BoxSizer(wx.VERTICAL)

        # Aktuelle Ausrichtung direkt aus den XLCellAttr-Feldern lesen.
        cur_h = attr.align_h if attr else XLBOOK_ALIGN_INVALID
        cur_v = attr.align_v if attr else XLBOOK_ALIGN_INVALID

        sizer.Add(wx.StaticText(self, label="Horizontale Ausrichtung:"), 0, wx.ALL, 6)
        self._halign = wx.Choice(self, choices=[n for n, _ in _HALIGN_NAMES])
        for i, (_, v) in enumerate(_HALIGN_NAMES):
            if v == cur_h:
                self._halign.SetSelection(i)
                break
        else:
            self._halign.SetSelection(0)
        sizer.Add(self._halign, 0, wx.ALL | wx.EXPAND, 6)

        sizer.Add(wx.StaticText(self, label="Vertikale Ausrichtung:"), 0, wx.ALL, 6)
        self._valign = wx.Choice(self, choices=[n for n, _ in _VALIGN_NAMES])
        for i, (_, v) in enumerate(_VALIGN_NAMES):
            if v == cur_v:
                self._valign.SetSelection(i)
                break
        else:
            self._valign.SetSelection(0)
        sizer.Add(self._valign, 0, wx.ALL | wx.EXPAND, 6)

        self._cb_wrap = wx.CheckBox(self, label="Zeilenumbruch")
        if attr:
            self._cb_wrap.SetValue(bool(attr.text_wrapped))
        sizer.Add(self._cb_wrap, 0, wx.ALL, 6)

        self.SetSizer(sizer)

        self._halign.Bind(wx.EVT_CHOICE, self._on_h_changed)
        self._valign.Bind(wx.EVT_CHOICE, self._on_v_changed)
        self._cb_wrap.Bind(wx.EVT_CHECKBOX, self._on_wrap_changed)

    def _on_h_changed(self, _event):
        self._h_pristine = False

    def _on_v_changed(self, _event):
        self._v_pristine = False

    def _on_wrap_changed(self, _event):
        self._wrap_pristine = False

    def is_halign_changed(self):
        return not self._h_pristine

    def is_valign_changed(self):
        return not self._v_pristine

    def is_wrap_changed(self):
        return not self._wrap_pristine

    def get_halign(self):
        idx = self._halign.GetSelection()
        return _HALIGN_NAMES[idx][1] if idx >= 0 else XLBOOK_ALIGN_INVALID

    def get_valign(self):
        idx = self._valign.GetSelection()
        return _VALIGN_NAMES[idx][1] if idx >= 0 else XLBOOK_ALIGN_INVALID

    def get_wrap(self):
        return self._cb_wrap.GetValue()


# ---------------------------------------------------------------------------
# Tab: Rahmen
# ---------------------------------------------------------------------------

class _BorderPanel(wx.Panel):
    def __init__(self, parent, attr):
        super().__init__(parent)

        # "Dirty"-Flag: True, sobald der Benutzer im Border-Tab irgend etwas
        # angefasst hat (Linienstil, -farbe, Schnellauswahl-Buttons, oder
        # Klick in der Vorschau). Bei Mehrfachauswahl wird der Border-Block
        # nur dann auf alle Zielzellen geschrieben, wenn dieses Flag gesetzt
        # ist — sonst bleiben die existierenden Rahmen unangetastet.
        self._dirty = False

        main_sizer = wx.BoxSizer(wx.HORIZONTAL)

        # Linke Seite: Schnellauswahl + Linienstil
        left_sizer = wx.BoxSizer(wx.VERTICAL)

        left_sizer.Add(wx.StaticText(self, label="Schnellauswahl:"), 0, wx.ALL, 4)
        btn_none = wx.Button(self, label="Kein Rahmen")
        btn_outer = wx.Button(self, label="Außenrahmen")
        btn_all = wx.Button(self, label="Alle Rahmen")
        btn_none.Bind(wx.EVT_BUTTON, self._on_none)
        btn_outer.Bind(wx.EVT_BUTTON, self._on_outer)
        btn_all.Bind(wx.EVT_BUTTON, self._on_all)
        left_sizer.Add(btn_none, 0, wx.ALL | wx.EXPAND, 2)
        left_sizer.Add(btn_outer, 0, wx.ALL | wx.EXPAND, 2)
        left_sizer.Add(btn_all, 0, wx.ALL | wx.EXPAND, 2)

        # Aktuelle Linien-Werte aus dem ersten existierenden Rahmen (inkl.
        # Diagonalen) der Zelle vorbelegen, damit beim Schließen des Dialogs
        # bestehende Rahmen nicht versehentlich auf "dünn/schwarz" normiert
        # werden.
        init_style = XLBOOK_LINE_STYLE_THIN
        init_colour = wx.BLACK
        if attr is not None:
            for _bord in (XLBOOK_BORDER_TOP, XLBOOK_BORDER_RIGHT,
                          XLBOOK_BORDER_BOTTOM, XLBOOK_BORDER_LEFT,
                          XLBOOK_BORDER_DIAG_UP, XLBOOK_BORDER_DIAG_DOWN):
                _s, _c = attr.GetBorder(_bord)
                if _s and _s != XLBOOK_LINE_STYLE_NO_LINE:
                    init_style = _s
                    if _c and _c.IsOk():
                        init_colour = _c
                    break

        left_sizer.Add(wx.StaticText(self, label="Linienstil:"), 0, wx.ALL | wx.TOP, 8)
        self._style_choice = wx.Choice(self, choices=[n for n, _ in _LINE_STYLE_NAMES])
        _sel = 1  # Dünn als Fallback-Standard
        for _i, (_, _v) in enumerate(_LINE_STYLE_NAMES):
            if _v == init_style:
                _sel = _i
                break
        self._style_choice.SetSelection(_sel)
        self._style_choice.Bind(wx.EVT_CHOICE, self._on_dirty)
        left_sizer.Add(self._style_choice, 0, wx.ALL | wx.EXPAND, 4)

        left_sizer.Add(wx.StaticText(self, label="Linienfarbe:"), 0, wx.ALL, 4)
        self._colour_btn = wx.ColourPickerCtrl(self, colour=init_colour)
        self._colour_btn.Bind(wx.EVT_COLOURPICKER_CHANGED, self._on_dirty)
        left_sizer.Add(self._colour_btn, 0, wx.ALL, 4)

        main_sizer.Add(left_sizer, 0, wx.ALL, 6)

        # Rechte Seite: Vorschau
        right_sizer = wx.BoxSizer(wx.VERTICAL)
        right_sizer.Add(wx.StaticText(self, label="Vorschau (anklicken):"), 0, wx.ALL, 4)
        self._preview = BorderPreviewPanel(self, on_change=self._on_dirty)
        right_sizer.Add(self._preview, 1, wx.ALL | wx.EXPAND, 4)
        main_sizer.Add(right_sizer, 1, wx.ALL | wx.EXPAND, 6)

        self.SetSizer(main_sizer)

        # Initialen Zustand aus attr laden
        if attr:
            state = {
                'outer_top': attr.HasBorder(XLBOOK_BORDER_TOP),
                'outer_right': attr.HasBorder(XLBOOK_BORDER_RIGHT),
                'outer_bottom': attr.HasBorder(XLBOOK_BORDER_BOTTOM),
                'outer_left': attr.HasBorder(XLBOOK_BORDER_LEFT),
                'inner_h': False,
                'inner_v': False,
                'diag_down': attr.HasBorder(XLBOOK_BORDER_DIAG_DOWN),
                'diag_up': attr.HasBorder(XLBOOK_BORDER_DIAG_UP),
            }
            self._preview.set_borders(state)

    def _get_line_style(self):
        idx = self._style_choice.GetSelection()
        if idx < 0:
            return XLBOOK_LINE_STYLE_THIN
        return _LINE_STYLE_NAMES[idx][1]

    def _on_dirty(self, *_):
        self._dirty = True

    def is_changed(self):
        return self._dirty

    def _on_none(self, _):
        self._dirty = True
        self._preview.set_borders({k: False for k in self._preview.get_borders()})

    def _on_outer(self, _):
        self._dirty = True
        b = self._preview.get_borders()
        b['outer_top'] = True
        b['outer_right'] = True
        b['outer_bottom'] = True
        b['outer_left'] = True
        self._preview.set_borders(b)

    def _on_all(self, _):
        self._dirty = True
        b = self._preview.get_borders()
        b['outer_top'] = True
        b['outer_right'] = True
        b['outer_bottom'] = True
        b['outer_left'] = True
        b['inner_h'] = True
        b['inner_v'] = True
        self._preview.set_borders(b)

    def get_border_state(self):
        return self._preview.get_borders()

    def get_line_style(self):
        return self._get_line_style()

    def get_line_colour(self):
        return self._colour_btn.GetColour()


# ---------------------------------------------------------------------------
# Haupt-Dialog
# ---------------------------------------------------------------------------

class CellFormatDialog(wx.Dialog):
    """Dialog 'Zelle(n) formatieren' mit Tabs für Format, Schrift, Ausrichtung, Rahmen."""

    def __init__(self, parent, cell, attr):
        super().__init__(parent, title="Zelle(n) formatieren",
                         style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)

        self._cell = cell
        self._attr = attr

        nb = wx.Notebook(self)
        self._fmt_panel = _FormatPanel(nb, cell)
        self._font_panel = _FontPanel(nb, attr)
        self._align_panel = _AlignPanel(nb, attr)
        self._border_panel = _BorderPanel(nb, attr)

        nb.AddPage(self._fmt_panel, "Format")
        nb.AddPage(self._font_panel, "Schrift")
        nb.AddPage(self._align_panel, "Ausrichtung")
        nb.AddPage(self._border_panel, "Rahmen")

        btn_sizer = wx.StdDialogButtonSizer()
        btn_ok = wx.Button(self, wx.ID_OK, "OK")
        btn_ok.SetDefault()
        btn_cancel = wx.Button(self, wx.ID_CANCEL, "Abbrechen")
        btn_sizer.AddButton(btn_ok)
        btn_sizer.AddButton(btn_cancel)
        btn_sizer.Realize()

        main_sizer = wx.BoxSizer(wx.VERTICAL)
        main_sizer.Add(nb, 1, wx.ALL | wx.EXPAND, 6)
        main_sizer.Add(btn_sizer, 0, wx.ALL | wx.EXPAND, 6)
        self.SetSizer(main_sizer)
        self.SetSize((480, 420))
        self.Layout()

    def get_format_type(self):
        return self._fmt_panel.get_format_type()

    def get_format_str(self):
        return self._fmt_panel.get_format_str()

    def is_format_type_changed(self):
        return self._fmt_panel.is_format_type_changed()

    def is_format_str_changed(self):
        return self._fmt_panel.is_format_str_changed()

    def get_font(self):
        return self._font_panel.get_font()

    def get_text_colour(self):
        return self._font_panel.get_text_colour()

    def is_font_changed(self):
        return self._font_panel.is_font_changed()

    def is_colour_changed(self):
        return self._font_panel.is_colour_changed()

    def get_halign(self):
        return self._align_panel.get_halign()

    def get_valign(self):
        return self._align_panel.get_valign()

    def get_wrap(self):
        return self._align_panel.get_wrap()

    def is_halign_changed(self):
        return self._align_panel.is_halign_changed()

    def is_valign_changed(self):
        return self._align_panel.is_valign_changed()

    def is_wrap_changed(self):
        return self._align_panel.is_wrap_changed()

    def get_border_state(self):
        return self._border_panel.get_border_state()

    def get_line_style(self):
        return self._border_panel.get_line_style()

    def get_line_colour(self):
        return self._border_panel.get_line_colour()

    def is_border_changed(self):
        return self._border_panel.is_changed()
