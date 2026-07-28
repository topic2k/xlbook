# -*- coding: utf-8 -*-

# Copyright (C) 2023 Torsten Pieper <t.pieper@alarm-tec.de>

import wx
import wx.grid

from .defs import *


class XLCell(object):

    def __init__(self):
        self.type = XLBOOK_CELL_BLANK
        self.note = ''
        self.value = ''
        self.format_type = XLBOOK_FORMAT_UNKNOWN
        self.format_str = '@'
        self.dt_format_str = '%Ec'
        self._attr = None

    @property
    def attr(self):
        if self._attr is None:
            self._attr = XLCellAttr()
        return self._attr

    @attr.setter
    def attr(self, value):
        self._attr = value

    def copy(self):
        """Erzeugt eine tiefe Kopie der Zelle inklusive ihrer Attribute.

        Wird von der Undo-/Redo-Mechanik genutzt, um vor und nach einer
        Änderung einen Schnappschuss des Zellzustandes festzuhalten."""
        cell = XLCell()
        cell.type = self.type
        cell.note = self.note
        cell.value = self.value
        cell.format_type = self.format_type
        cell.format_str = self.format_str
        cell.dt_format_str = self.dt_format_str
        if self._attr is not None:
            cell._attr = self._attr.copy()
        return cell


# noinspection PyPep8Naming
class XLCellAttr(wx.grid.GridCellAttr):

    def __init__(self, *args, **kwargs):
        super(XLCellAttr, self).__init__(*args, **kwargs)
        # Alignment
        self.align_h = XLBOOK_ALIGN_INVALID
        self.align_v = XLBOOK_ALIGN_TOP
        self.indent_level = 0
        self.rotation = 0
        self.shrink_to_fit = 0
        self.text_direction = 0
        self.text_wrapped = 0

        # Border
        self.border_top_line_style = XLBOOK_LINE_STYLE_NO_LINE
        self.border_right_line_style = XLBOOK_LINE_STYLE_NO_LINE
        self.border_bottom_line_style = XLBOOK_LINE_STYLE_NO_LINE
        self.border_left_line_style = XLBOOK_LINE_STYLE_NO_LINE
        self.border_diag_line_style = XLBOOK_LINE_STYLE_NO_LINE
        self.border_top_line_colour = wx.BLACK
        self.border_right_line_colour = wx.BLACK
        self.border_bottom_line_colour = wx.BLACK
        self.border_left_line_colour = wx.BLACK
        self.border_diag_line_colour = wx.BLACK
        self.border_diag_up = False
        self.border_diag_down = False
        self.SetKind(wx.grid.GridCellAttr.Cell)
        # Ausrichtung auch auf wx-Ebene setzen, damit HasAlignment() stets True
        # ist. Andernfalls wirft wxGridCellAttr::GetAlignment() die Assertion
        # "Missing default cell attribute", wenn das Attribut keine gesetzte
        # Ausrichtung und kein Default-Attr hat.
        self.SetAlignment(self.align_h, self.align_v)

    @staticmethod
    def _colour_key(colour):
        return tuple(colour.Get()) if colour and colour.IsOk() else None

    @staticmethod
    def _font_key(font):
        return font.GetNativeFontInfoDesc() if font and font.IsOk() else None

    def style_key(self):
        font = self.GetFont() if self.HasFont() else None
        text_colour = self.GetTextColour() if self.HasTextColour() else None
        bg_colour = self.GetBackgroundColour() if self.HasBackgroundColour() else None
        try:
            read_only = self.IsReadOnly()
        except RuntimeError:
            read_only = False
        return (
            self._font_key(font),
            self._colour_key(text_colour),
            self._colour_key(bg_colour),
            read_only,
            self.align_h, self.align_v, self.indent_level, self.rotation,
            self.shrink_to_fit, self.text_direction, self.text_wrapped,
            self.border_top_line_style, self._colour_key(self.border_top_line_colour),
            self.border_right_line_style, self._colour_key(self.border_right_line_colour),
            self.border_bottom_line_style, self._colour_key(self.border_bottom_line_colour),
            self.border_left_line_style, self._colour_key(self.border_left_line_colour),
            self.border_diag_line_style, self._colour_key(self.border_diag_line_colour),
            self.border_diag_up, self.border_diag_down,
        )

    def copy(self):
        attr = XLCellAttr()
        if self.HasFont():
            attr.SetFont(self.GetFont())
        if self.HasTextColour():
            attr.SetTextColour(self.GetTextColour())
        if self.HasBackgroundColour():
            attr.SetBackgroundColour(self.GetBackgroundColour())
        try:
            if self.IsReadOnly():
                attr.SetReadOnly(True)
        except RuntimeError:
            pass
        attr.align_h = self.align_h
        attr.align_v = self.align_v
        # Ausrichtung auch auf wx-Ebene übernehmen (siehe __init__), sonst geht
        # die per SetAlignment() gesetzte Ausrichtung beim Kopieren verloren und
        # GetAlignment() schlägt fehl.
        attr.SetAlignment(self.align_h, self.align_v)
        attr.indent_level = self.indent_level
        attr.rotation = self.rotation
        attr.shrink_to_fit = self.shrink_to_fit
        attr.text_direction = self.text_direction
        attr.text_wrapped = self.text_wrapped
        attr.border_top_line_style = self.border_top_line_style
        attr.border_right_line_style = self.border_right_line_style
        attr.border_bottom_line_style = self.border_bottom_line_style
        attr.border_left_line_style = self.border_left_line_style
        attr.border_diag_line_style = self.border_diag_line_style
        attr.border_top_line_colour = self.border_top_line_colour
        attr.border_right_line_colour = self.border_right_line_colour
        attr.border_bottom_line_colour = self.border_bottom_line_colour
        attr.border_left_line_colour = self.border_left_line_colour
        attr.border_diag_line_colour = self.border_diag_line_colour
        attr.border_diag_up = self.border_diag_up
        attr.border_diag_down = self.border_diag_down
        return attr

    def SetDefaultFormatting(self):
        # Alignment
        self.align_h = XLBOOK_ALIGN_INVALID
        self.align_v = XLBOOK_ALIGN_TOP
        self.indent_level = 0
        self.rotation = 0
        self.shrink_to_fit = 0
        self.text_direction = 0
        self.text_wrapped = 0

        # Border
        self.border_top_line_style = XLBOOK_LINE_STYLE_NO_LINE
        self.border_right_line_style = XLBOOK_LINE_STYLE_NO_LINE
        self.border_bottom_line_style = XLBOOK_LINE_STYLE_NO_LINE
        self.border_left_line_style = XLBOOK_LINE_STYLE_NO_LINE
        self.border_diag_line_style = XLBOOK_LINE_STYLE_NO_LINE
        self.border_top_line_colour = wx.BLACK
        self.border_right_line_colour = wx.BLACK
        self.border_bottom_line_colour = wx.BLACK
        self.border_left_line_colour = wx.BLACK
        self.border_diag_line_colour = wx.BLACK
        self.border_diag_up = False
        self.border_diag_down = False

    def HasBorder(self, border):
        if border == XLBOOK_BORDER_TOP:
            return bool(self.border_top_line_style)
        elif border == XLBOOK_BORDER_RIGHT:
            return bool(self.border_right_line_style)
        elif border == XLBOOK_BORDER_BOTTOM:
            return bool(self.border_bottom_line_style)
        elif border == XLBOOK_BORDER_LEFT:
            return bool(self.border_left_line_style)
        elif border == XLBOOK_BORDER_DIAG_UP:
            return self.border_diag_up
        elif border == XLBOOK_BORDER_DIAG_DOWN:
            return self.border_diag_down
        else:
            raise ValueError

    def SetBorder(self, border, line_style=None, colour=None):
        if border == XLBOOK_BORDER_TOP:
            if line_style is not None:
                self.border_top_line_style = line_style
            if colour:
                self.border_top_line_colour = colour
        if border == XLBOOK_BORDER_RIGHT:
            if line_style is not None:
                self.border_right_line_style = line_style
            if colour:
                self.border_right_line_colour = colour
        if border == XLBOOK_BORDER_BOTTOM:
            if line_style is not None:
                self.border_bottom_line_style = line_style
            if colour:
                self.border_bottom_line_colour = colour
        if border == XLBOOK_BORDER_LEFT:
            if line_style is not None:
                self.border_left_line_style = line_style
            if colour:
                self.border_left_line_colour = colour
        if border == XLBOOK_BORDER_DIAG_UP:
            if line_style is not None:
                if line_style == XLBOOK_LINE_STYLE_NO_LINE:
                    self.border_diag_up = False
                else:
                    self.border_diag_up = True
                    self.border_diag_line_style = line_style
            if colour:
                self.border_diag_line_colour = colour
        if border == XLBOOK_BORDER_DIAG_DOWN:
            if line_style is not None:
                if line_style == XLBOOK_LINE_STYLE_NO_LINE:
                    self.border_diag_down = False
                else:
                    self.border_diag_down = True
                    self.border_diag_line_style = line_style
            if colour:
                self.border_diag_line_colour = colour

    def GetBorder(self, border):
        if border == XLBOOK_BORDER_TOP:
            return self.border_top_line_style, self.border_top_line_colour
        elif border == XLBOOK_BORDER_RIGHT:
            return self.border_right_line_style, self.border_right_line_colour
        elif border == XLBOOK_BORDER_BOTTOM:
            return self.border_bottom_line_style, self.border_bottom_line_colour
        elif border == XLBOOK_BORDER_LEFT:
            return self.border_left_line_style, self.border_left_line_colour
        elif border == XLBOOK_BORDER_DIAG_UP:
            if self.border_diag_up:
                return self.border_diag_line_style, self.border_diag_line_colour
            else:
                return XLBOOK_LINE_STYLE_NO_LINE, wx.WHITE
        elif border == XLBOOK_BORDER_DIAG_DOWN:
            if self.border_diag_down:
                return self.border_diag_line_style, self.border_diag_line_colour
            else:
                return XLBOOK_LINE_STYLE_NO_LINE, wx.WHITE
        else:
            raise ValueError
