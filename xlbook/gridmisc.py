# -*- coding: utf-8 -*-

# Copyright (C) 2023 Torsten Pieper <t.pieper@alarm-tec.de>

import wx
import wx.adv
import wx.grid
import wx.lib.agw.aui
import wx.lib.masked
import wx.lib.newevent

from .defs import *
from .xlcell import XLCellAttr


# noinspection PyPep8Naming
class XLBaseRenderer(wx.grid.GridCellRenderer):

    def __init__(self):
        super(XLBaseRenderer, self).__init__()

        system_settings = wx.SystemSettings()
        self._selectcolor = system_settings.GetColour(index=wx.SYS_COLOUR_HIGHLIGHT)
        self._gridlinecolour = system_settings.GetColour(index=wx.SYS_COLOUR_3DLIGHT)

    @staticmethod
    def DrawLine(dc, x, y, x2, y2, lineStyle, lineColour):
        if lineStyle == XLBOOK_LINE_STYLE_NO_LINE:
            return
        
        penColour = lineColour
        penWidth = 1
        penStyle = wx.PENSTYLE_SOLID
        
        if lineStyle == XLBOOK_LINE_STYLE_THICK:
            penWidth = 3
        elif lineStyle == XLBOOK_LINE_STYLE_MEDIUM:
            penWidth = 2
        elif lineStyle == XLBOOK_LINE_STYLE_DASHED:
            penStyle = wx.PENSTYLE_SHORT_DASH
        elif lineStyle == XLBOOK_LINE_STYLE_DOTTED:
            penStyle = wx.PENSTYLE_DOT
        elif lineStyle == XLBOOK_LINE_STYLE_DOUBLE:
            # Für DOUBLE zeichnen wir zwei dünne Linien
            penlist = wx.PenList()
            pen = penlist.FindOrCreatePen(penColour, 1, wx.PENSTYLE_SOLID)
            dc.SetPen(pen)
            if x == x2: # Vertikal
                dc.DrawLine(int(x-1), int(y), int(x2-1), int(y2))
                dc.DrawLine(int(x+1), int(y), int(x2+1), int(y2))
            else: # Horizontal
                dc.DrawLine(int(x), int(y-1), int(x2), int(y2-1))
                dc.DrawLine(int(x), int(y+1), int(x2), int(y2+1))
            return
        elif lineStyle == XLBOOK_LINE_STYLE_HAIR:
            penStyle = wx.PENSTYLE_DOT 
        elif lineStyle == XLBOOK_LINE_STYLE_MEDIUM_DASHED:
            penWidth = 2
            penStyle = wx.PENSTYLE_LONG_DASH
        elif lineStyle == XLBOOK_LINE_STYLE_THIN_DASH_DOTTED:
            penStyle = wx.PENSTYLE_DOT_DASH
        elif lineStyle == XLBOOK_LINE_STYLE_MEDIUM_DASH_DOTTED:
            penWidth = 2
            penStyle = wx.PENSTYLE_DOT_DASH
        elif lineStyle == XLBOOK_LINE_STYLE_THIN_DASH_DOT_DOTTED:
            penStyle = wx.PENSTYLE_DOT_DASH
        elif lineStyle == XLBOOK_LINE_STYLE_MEDIUM_DASH_DOT_DOTTED:
            penWidth = 2
            penStyle = wx.PENSTYLE_DOT_DASH
        elif lineStyle == XLBOOK_LINE_STYLE_SLANTED_MEDIUM_DASH_DOTTED:
            penWidth = 2
            penStyle = wx.PENSTYLE_DOT_DASH
            
        penlist = wx.PenList()
        pen = penlist.FindOrCreatePen(penColour, penWidth, penStyle)
        dc.SetPen(pen)
        dc.DrawLine(int(x), int(y), int(x2), int(y2))

    def DrawBG(self, grid, attr, dc, rect, row, col, isSelected):
        x = rect.GetX()
        y = rect.GetY()
        w = rect.GetWidth()
        h = rect.GetHeight()
        colour = wx.WHITE

        dc.SetBackgroundMode(wx.SOLID)
        try:
            colour = attr.GetBackgroundColour()
        except AssertionError:
            print(row, col)
        dc.SetBrush(wx.Brush(colour, wx.BRUSHSTYLE_SOLID))
        dc.SetPen(wx.TRANSPARENT_PEN)
        dc.DrawRectangle(rect)

        if isSelected:
            # Auswahlrahmen zeichnen
            # Wir verwenden einen dicken Rahmen für die Auswahl, wie in Excel.
            # Um zu verhindern, dass benachbarte Zellen beim Neuzeichnen den Rahmen
            # überdecken, zeichnen wir ihn genau auf die Grenze.
            dc.SetPen(wx.Pen(self._selectcolor, 2))
            dc.SetBrush(wx.TRANSPARENT_BRUSH)
            # Wir zeichnen den Rahmen minimal innerhalb, damit er nicht abgeschnitten wird
            dc.DrawRectangle(x, y, w - 1, h - 1)

        # Gitterlinien zeichnen (nur wenn keine Rahmen vorhanden sind?)
        # Excel zeichnet Gitterlinien nur, wenn die Zelle keinen Rahmen in diese Richtung hat.
        dc.SetPen(wx.Pen(self._gridlinecolour))
        
        # Rechte Seite Gitterlinie
        if not attr.HasBorder(XLBOOK_BORDER_RIGHT):
            dc.DrawLine(x + w - 1, y, x + w - 1, y + h)
        
        # Untere Seite Gitterlinie
        if not attr.HasBorder(XLBOOK_BORDER_BOTTOM):
            dc.DrawLine(x, y + h - 1, x + w, y + h - 1)

        dc.SetBackgroundMode(wx.TRANSPARENT)

        # Rahmen zeichnen
        if attr.HasBorder(XLBOOK_BORDER_TOP):
            typ, clr = attr.GetBorder(XLBOOK_BORDER_TOP)
            self.DrawLine(dc, x, y, x + w, y, typ, clr)  # TOP
        if attr.HasBorder(XLBOOK_BORDER_RIGHT):
            typ, clr = attr.GetBorder(XLBOOK_BORDER_RIGHT)
            self.DrawLine(dc, x + w - 1, y, x + w - 1, y + h, typ, clr)  # RIGHT
        if attr.HasBorder(XLBOOK_BORDER_BOTTOM):
            typ, clr = attr.GetBorder(XLBOOK_BORDER_BOTTOM)
            self.DrawLine(dc, x, y + h - 1, x + w, y + h - 1, typ, clr)  # BOTTOM
        if attr.HasBorder(XLBOOK_BORDER_LEFT):
            typ, clr = attr.GetBorder(XLBOOK_BORDER_LEFT)
            self.DrawLine(dc, x, y, x, y + h, typ, clr)  # LEFT
        if attr.HasBorder(XLBOOK_BORDER_DIAG_UP):
            typ, clr = attr.GetBorder(XLBOOK_BORDER_DIAG_UP)
            self.DrawLine(dc, x, y + h - 1, x + w, y - 1, typ, clr)  # DIAGONAL UP
        if attr.HasBorder(XLBOOK_BORDER_DIAG_DOWN):
            typ, clr = attr.GetBorder(XLBOOK_BORDER_DIAG_DOWN)
            self.DrawLine(dc, x, y - 1, x + w, y + h - 1, typ, clr)  # DIAGONAL DOWN
        dc.SetLogicalFunction(wx.COPY)


# noinspection PyPep8Naming
class XLBoolRenderer(XLBaseRenderer):

    def __init__(self, parent, row, col):
        super(XLBoolRenderer, self).__init__()
        if not parent:
            return
        self._chkbox = wx.CheckBox(parent.GetGridWindow(), wx.ID_ANY)
        self._parent = parent
        self._row = row
        self._col = col
        self._chkbox.Bind(wx.EVT_CHECKBOX, self.OnCheckbox)

    def OnCheckbox(self, event):
        event.Skip()
        _gridData = self._parent.GetTable()
        value = self._chkbox.GetValue()
        _gridData.SetValue(self._row, self._col, value)

    def Draw(self, grid, attr, dc, rect, row, col, isSelected):
        x = rect.GetX()
        y = rect.GetY()

        _gridData = self._parent.GetTable()
        attr = _gridData.GetAttr(row, col, wx.grid.GridCellAttr.Any)
        try:
            self.DrawBG(grid, attr, dc, rect, row, col, isSelected)
            self._chkbox.SetPosition((x + 4, y + 2))
            value = _gridData.GetValue(row, col)
            self._chkbox.SetValue(value)
        finally:
            attr.DecRef()

    def GetBestSize(self, grid, attr, dc, row, col):
        return self._chkbox.GetBestSize()

    def Clone(self):
        return XLBoolRenderer(self._parent, self._row, self._col)


class XLCellRenderer(XLBaseRenderer):

    def _draw_cell_text(self, grid, dc, rect, row, col, clip=True):
        """Zeichnet den Text einer Zelle; clip=False lässt Overflow zu."""
        _gridData = grid.GetTable()
        attr: XLCellAttr = _gridData.GetAttr(row, col, wx.grid.GridCellAttr.Cell)
        try:
            dc.SetFont(attr.GetFont())
            text = _gridData.GetValueAsString(row, col)
            if not isinstance(text, str):
                text = str(text)
            tw, th = dc.GetTextExtent(text)
            x = rect.GetX()
            y = rect.GetY()
            w = rect.GetWidth()
            h = rect.GetHeight()
            if isinstance(attr, XLCellAttr):
                h_align, v_align = attr.align_h, attr.align_v
            elif attr.HasAlignment():
                h_align, v_align = attr.GetAlignment()
            else:
                h_align, v_align = grid.GetDefaultCellAlignment()
            if h_align == XLBOOK_ALIGN_RIGHT:
                x += w - tw - 1
            elif h_align == XLBOOK_ALIGN_CENTER:
                x += w / 2 - tw / 2
            else:
                x += 1
            if v_align == XLBOOK_ALIGN_CENTER:
                y += h / 2 - th / 2
            elif v_align == XLBOOK_ALIGN_BOTTOM:
                y += h - th
            else:
                y += 1
            dc.SetTextForeground(attr.GetTextColour())
            if not clip:
                dc.DrawText(text, int(x), int(y))
            else:
                dc.SetClippingRegion(rect)
                dc.DrawText(text, int(x), int(y))
                dc.DestroyClippingRegion()
        finally:
            attr.DecRef()

    @staticmethod
    def _draw_autofilter_button(dc, rect, active=False):
        """Zeichnet das Autofilter-Dropdown-Dreieck am rechten Rand der Zelle.

        ``active=True`` markiert eine Spalte mit gesetztem Filter (weißes
        Dreieck auf blauem Hintergrund), damit erkennbar ist, wo Filter
        aktuell wirken.
        """
        btn_w = XLBOOK_AUTOFILTER_BTN_WIDTH
        btn_h = XLBOOK_AUTOFILTER_BTN_HEIGHT
        bx = rect.x + rect.width - btn_w
        by = rect.y + (rect.height - btn_h) // 2
        # Button-Hintergrund
        if active:
            bg_colour = wx.Colour(0, 102, 204)
            border_colour = wx.Colour(0, 64, 160)
            tri_colour = wx.WHITE
        else:
            bg_colour = wx.Colour(230, 230, 230)
            border_colour = wx.Colour(128, 128, 128)
            tri_colour = wx.BLACK
        dc.SetPen(wx.Pen(border_colour))
        dc.SetBrush(wx.Brush(bg_colour))
        dc.DrawRectangle(bx, by, btn_w, btn_h)
        # Dreieck (Spitze nach unten)
        cx = bx + btn_w // 2
        cy = by + btn_h // 2
        tri_w = 4
        tri_h = 3
        points = [
            wx.Point(cx - tri_w, cy - tri_h + 1),
            wx.Point(cx + tri_w, cy - tri_h + 1),
            wx.Point(cx, cy + tri_h + 1),
        ]
        dc.SetPen(wx.Pen(tri_colour))
        dc.SetBrush(wx.Brush(tri_colour))
        dc.DrawPolygon(points)

    def Draw(self, grid: wx.grid.Grid, attr, dc, rect, row, col, is_selected):
        _gridData = grid.GetTable()
        attr: XLCellAttr = _gridData.GetAttr(row, col, wx.grid.GridCellAttr.Cell)
        try:
            self.DrawBG(grid, attr, dc, rect, row, col, is_selected)

            own_text = _gridData.GetValueAsString(row, col)
            if not isinstance(own_text, str):
                own_text = str(own_text)
            # Autofilter-Dreieck zeichnen, falls aktiv und Filter-Zeile
            af_active = (
                getattr(grid, '_autofilter_enabled', False)
                and row == getattr(grid, '_autofilter_row', 0)
            )
            # Eigenen Text zeichnen; bei Overflow die Clip-Region bis zur nächsten
            # nicht-leeren Zelle rechts erweitern.
            w = rect.GetWidth()
            dc.SetFont(attr.GetFont())
            tw, _ = dc.GetTextExtent(own_text)
            if af_active:
                # Reservierte Breite für Button beim Overflow-Check abziehen,
                # damit der Button nicht überzeichnet wird.
                w_eff = w - XLBOOK_AUTOFILTER_BTN_WIDTH
                if tw > w_eff:
                    tw = w_eff  # Overflow trotzdem in Grenzen halten
            if tw > w and grid.GetCellOverflow(row, col):
                # Clip-Breite bis zur nächsten nicht-leeren Zelle rechts ermitteln
                num_cols = grid.GetNumberCols()
                clip_right = rect.x + rect.width
                right_col = col + 1
                while right_col < num_cols:
                    right_text = _gridData.GetValueAsString(row, right_col)
                    if right_text:
                        break  # nicht-leere Zelle: Overflow endet hier
                    right_rect = grid.CellToRect(row, right_col)
                    clip_right = right_rect.x + right_rect.width
                    if clip_right >= rect.x + tw:
                        break  # Text passt bereits rein
                    right_col += 1
                clip_rect = wx.Rect(rect.x, rect.y, clip_right - rect.x, rect.height)
                dc.SetClippingRegion(clip_rect)
                self._draw_cell_text(grid, dc, rect, row, col, clip=False)
                dc.DestroyClippingRegion()
            else:
                self._draw_cell_text(grid, dc, rect, row, col, clip=True)

            if af_active:
                col_filters = getattr(grid, '_col_filters', {})
                is_filtered = col in col_filters and col_filters.get(col)
                self._draw_autofilter_button(dc, rect, active=bool(is_filtered))
        finally:
            attr.DecRef()

    def GetBestSize(self, grid, attr, dc, row, col):
        grid_data = grid.GetTable()
        text = grid_data.GetValueAsString(row, col)
        dc.SetFont(attr.GetFont())
        w, h = dc.GetTextExtent(text)
        return wx.Size(w, h)

    def Clone(self):
        return XLCellRenderer()


class XLBoolEditor(wx.grid.GridCellEditor):

    def __init__(self):
        super(XLBoolEditor, self).__init__()
        self._handler = None
        self._chkbox = None
        self._startValue = None

    def Create(self, parent, wxid, evt_handler):
        self._chkbox = wx.CheckBox(parent, wx.ID_ANY)
        self.SetControl(self._chkbox)
        if evt_handler:
            self._handler = evt_handler
            self._chkbox.PushEventHandler(evt_handler)

    def Destroy(self):
        # WICHTIG: Den in Create() gepushten Event-Handler hier NICHT manuell
        # entfernen. Die Basisklasse (wxGridCellEditor::DestroyControl) pop't
        # den obersten Handler des Controls genau einmal (mit Löschen) und
        # zerstört anschließend das Control. Ein zusätzliches manuelles
        # RemoveEventHandler führt zu einem doppelten Pop ("cannot pop the
        # wxWindow itself") bzw. – falls das Control zu diesem Zeitpunkt bereits
        # zerstört wurde – zu einer Access Violation. Damit der Handler beim
        # Fenster-Destroy nicht als "nicht entfernt" gilt, muss der gecachte
        # Editor rechtzeitig (solange Grid + Control noch leben) zerstört
        # werden – das erledigt Sheet.delete() via _destroy_cached_editors().
        self._handler = None
        wx.grid.GridCellEditor.Destroy(self)

    def SetSize(self, rect):
        self._chkbox.SetSize(rect.x, rect.y,
                             -1, -1, wx.SIZE_AUTO)

    def BeginEdit(self, row, col, grid):
        self._startValue = grid.GetTable().GetValue(row, col)
        x, y = self._chkbox.GetPosition()
        self._chkbox.SetPosition((x + 4, y + 2))
        self._chkbox.SetValue(self._startValue)
        self._chkbox.SetFocus()

    def EndEdit(self, row, col, grid, old_val):
        val = self._chkbox.GetValue()
        if val != self._startValue:
            return val
        else:
            return None

    def ApplyEdit(self, row, col, grid):
        val = self._chkbox.GetValue()
        grid.GetTable().SetValue(row, col, val)
        self._startValue = False

    def Reset(self):
        self._chkbox.SetValue(self._startValue)

    def Clone(self):
        return XLBoolEditor()


class XLDateEditor(wx.grid.GridCellEditor):

    def __init__(self):
        super(XLDateEditor, self).__init__()
        self._handler = None
        self._dtpicker = None
        self._startValue = None

    def Create(self, parent, wxid, evt_handler):
        self._dtpicker = wx.adv.DatePickerCtrl(parent, wxid, style=wx.adv.DP_DROPDOWN)
        self.SetControl(self._dtpicker)
        if evt_handler:
            self._handler = evt_handler
            self._dtpicker.PushEventHandler(evt_handler)

    def Destroy(self):
        # Siehe Hinweis in XLBoolEditor.Destroy: Handler NICHT manuell entfernen.
        self._handler = None
        wx.grid.GridCellEditor.Destroy(self)

    def SetSize(self, rect):
        self._dtpicker.SetSize(rect.x, rect.y,
                               rect.width + 2, rect.height + 2, wx.SIZE_AUTO)

    def BeginEdit(self, row, col, grid):
        val = grid.GetTable().GetValueAsDateTime(row, col)
        self._startValue = val
        if isinstance(val, wx.DateTime) and val.IsValid():
            self._dtpicker.SetValue(val)
        else:
            self._dtpicker.SetValue(wx.DateTime.Now())
        self._dtpicker.SetFocus()

    def EndEdit(self, row, col, grid, old_val):
        # Hinweis: Den gepushten Event-Handler hier NICHT entfernen.
        # wxGrid pop't den Handler intern beim endgültigen Zerstören des
        # Editors; vorzeitiges RemoveEventHandler hinterlässt nur das
        # Control selbst als "Handler" und löst die Assertion
        # "cannot pop the wxWindow itself" aus, sobald der gecachte Editor
        # später (z.B. bei Typwechsel der Zelle durch Entf) zerstört wird.
        val = self._dtpicker.GetValue()
        if val != self._startValue:
            return val
        else:
            return None

    def ApplyEdit(self, row, col, grid):
        val = self._dtpicker.GetValue()
        grid.GetTable().SetValue(row, col, val)
        self._startValue = wx.DefaultDateTime

    def Reset(self):
        if isinstance(self._startValue, wx.DateTime) and self._startValue.IsValid():
            self._dtpicker.SetValue(self._startValue)

    def Clone(self):
        return XLDateEditor()


class XLTimeEditor(wx.grid.GridCellEditor):

    def __init__(self):
        super(XLTimeEditor, self).__init__()
        self._handler = None
        self._timeCtrl = None
        self._startValue = None

    def Create(self, parent, wxid, evt_handler):
        self._timeCtrl = wx.lib.masked.TimeCtrl(parent, wxid, fmt24hr=True,
                                                useFixedWidthFont=False)
        self.SetControl(self._timeCtrl)
        if evt_handler:
            self._handler = evt_handler
            self._timeCtrl.PushEventHandler(evt_handler)

    def Destroy(self):
        # Siehe Hinweis in XLBoolEditor.Destroy: Handler NICHT manuell entfernen.
        self._handler = None
        wx.grid.GridCellEditor.Destroy(self)

    def SetSize(self, rect):
        self._timeCtrl.SetSize(rect.x, rect.y,
                               rect.width + 2, rect.height + 2, wx.SIZE_AUTO)

    def BeginEdit(self, row, col, grid):
        val = grid.GetTable().GetValueAsDateTime(row, col)
        self._startValue = val
        if isinstance(val, wx.DateTime) and val.IsValid():
            self._timeCtrl.SetValue(val)
        self._timeCtrl.SetFocus()

    def EndEdit(self, row, col, grid, old_val):
        # Siehe Hinweis in XLDateEditor.EndEdit: Handler hier nicht entfernen.
        val = self._timeCtrl.GetValue(as_wxDateTime=True)
        if val != self._startValue:
            return val
        else:
            return None

    def ApplyEdit(self, row, col, grid):
        val = self._timeCtrl.GetValue(as_wxDateTime=True)
        grid.GetTable().SetValue(row, col, val)
        self._startValue = wx.DefaultDateTime

    def Reset(self):
        if isinstance(self._startValue, wx.DateTime) and self._startValue.IsValid():
            self._timeCtrl.SetValue(self._startValue)

    def Clone(self):
        return XLTimeEditor()


class XLNumberEditor(wx.grid.GridCellEditor):

    def __init__(self):
        super(XLNumberEditor, self).__init__()
        self._handler = None
        self._nmbCtrl = None
        self._startValue = None

    def Create(self, parent, wxid, evt_handler):
        self._nmbCtrl = wx.lib.masked.NumCtrl(parent, wxid)
        # , value=None, allowNone=True, groupDigits=True, groupChar='.', decimalChar = ',',)
        self.SetControl(self._nmbCtrl)
        if evt_handler:
            self._handler = evt_handler
            self._nmbCtrl.PushEventHandler(evt_handler)

    def Destroy(self):
        # Siehe Hinweis in XLBoolEditor.Destroy: Handler NICHT manuell entfernen.
        self._handler = None
        wx.grid.GridCellEditor.Destroy(self)

    def SetSize(self, rect):
        self._nmbCtrl.SetSize(rect.x, rect.y, rect.width + 2, rect.height + 2, wx.SIZE_AUTO)

    def BeginEdit(self, row, col, grid):
        self._startValue = grid.GetTable().GetValueAsLong(row, col)
        self._nmbCtrl.SetValue(self._startValue)
        self._nmbCtrl.SetFocus()

    def EndEdit(self, row, col, grid, old_val):
        # Siehe Hinweis in XLDateEditor.EndEdit: Handler hier nicht entfernen.
        val = self._nmbCtrl.GetValue()
        if val != self._startValue:
            return val
        else:
            return None

    def ApplyEdit(self, row, col, grid):
        val = self._nmbCtrl.GetValue()
        grid.GetTable().SetValue(row, col, val)
        self._startValue = 0

    def Reset(self):
        self._nmbCtrl.SetValue(self._startValue)

    def Clone(self):
        return XLNumberEditor()


# noinspection PyPep8Naming
class XLValidator(wx.Validator):

    def __init__(self):
        super(XLValidator, self).__init__()
        self.Bind(wx.EVT_CHAR_HOOK, self.on_char)

    def Clone(self):
        return XLValidator()

    def Validate(self, win):
        return True

    def on_char(self, event):
        key = event.GetKeyCode()
        if event.ControlDown() and key == 46:
            # Ctrl-. pressed
            self.OnInsertDateToday()
        elif key == wx.WXK_DELETE:
            # Delete pressed
            self.OnDelete()
        else:
            # skip other keys
            event.Skip()

    def OnInsertDateToday(self):
        grid = self.GetWindow().GetParent()
        row = grid.GetGridCursorRow()
        col = grid.GetGridCursorCol()

        # Aktiven Editor sauber beenden, bevor der Zellwert gesetzt wird.
        try:
            if grid.IsCellEditControlEnabled():
                grid.DisableCellEditControl()
        except RuntimeError:
            pass

        grid.SetValueAutoType(row, col, wx.DateTime().Today())
        grid.SetCellDtFormatStr(row, col, '%d.%m.%Y')
        grid.GetParent().set_changed(True)
        grid.ForceRefresh()

    def OnDelete(self):
        grid = self.GetWindow().GetParent()

        # TODO: Dialog zur Abfrage, was gelöscht werden soll:
        #   Inhalt/Werte
        #   Formate
        #   Beides

        # Aktiven Editor sauber beenden, bevor Zellwerte/-typen geändert werden.
        # Andernfalls wird das Editor-Control während des Löschens zerstört und
        # der gepushte Event-Handler kann nicht mehr korrekt entfernt werden
        # ("cannot pop the wxWindow itself" Assertion in PopEventHandler).
        try:
            if grid.IsCellEditControlEnabled():
                grid.DisableCellEditControl()
        except RuntimeError:
            pass

        if grid.IsSelection():
            self.DeleteMany(grid)
        else:
            row = grid.GetGridCursorRow()
            col = grid.GetGridCursorCol()
            self.DeleteOne(grid, row, col)

        # Sofortiges Neuzeichnen erzwingen, damit die geleerten Zellen
        # nicht erst nach Verlassen der Zelle aktualisiert werden.
        grid.ForceRefresh()

    def DeleteMany(self, grid):
        cols = grid.GetSelectedCols()
        rows = grid.GetSelectedRows()
        cells = grid.GetSelectedCells()
        block_tl = grid.GetSelectionBlockTopLeft()
        block_br = grid.GetSelectionBlockBottomRight()
        col_cnt = grid.GetNumberCols()
        row_cnt = grid.GetNumberRows()

        # a column
        for row in range(row_cnt):
            for col in cols:
                self.DeleteOne(grid, row, col)

        # a row
        for row in rows:
            for col in range(col_cnt):
                self.DeleteOne(grid, row, col)

        # single cells
        for row, col in cells:
            self.DeleteOne(grid, row, col)

        # blocks of cells
        for nr in range(len(block_tl)):
            row_start, col_start = block_tl[nr]
            row_end, col_end = block_br[nr]
            for row in range(row_start, row_end + 1):
                for col in range(col_start, col_end + 1):
                    self.DeleteOne(grid, row, col)

    @staticmethod
    def DeleteOne(grid, row, col):
        # Wert + alle Attribute (Typ, Format, Borders, Alignment, Font,
        # Farben) auf Defaults zurücksetzen.
        grid.GetTable().ResetCell(row, col)
        grid.GetParent().set_changed(True)
