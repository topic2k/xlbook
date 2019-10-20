# -*- coding: utf-8 -*-

import wx
import wx.grid

from .defs import *


class Cell(object):

    def __init__(self):
        self.type = XLBOOK_CELL_BLANK
        self.note = ''
        self.value = ''
        self.format_type = XLBOOK_FORMAT_UNKNOWN
        self.format_str = '@'
        self.dt_format_str = '%Ec'
        self.attr = XLGridCellAttr()


# noinspection PyPep8Naming
class XLGridCellAttr(wx.grid.GridCellAttr):

    def __init__(self, *args, **kwargs):
        super(XLGridCellAttr, self).__init__(*args, **kwargs)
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

    # def __get__(self, instance, owner):
    #     print('instance:', instance)
    #     print('owner:', owner)
    #     return super().__get__(instance, owner)

    # def __getattr__(self, item):
    #     print('item:', item)
    #     return self.__dict__[item]
    #

    # def __getattribute__(self, item):
    #     print('item:', item)
    #     return super().__getattribute__(item)

    # def GetKind(self):
    #     return super().GetKind()
    #
    # def SetKind(self, kind):
    #     return super().SetKind(kind)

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
            if line_style:
                self.border_top_line_style = line_style
            if colour:
                self.border_top_line_colour = colour
        if border == XLBOOK_BORDER_RIGHT:
            if line_style:
                self.border_right_line_style = line_style
            if colour:
                self.border_right_line_colour = colour
        if border == XLBOOK_BORDER_BOTTOM:
            if line_style:
                self.border_bottom_line_style = line_style
            if colour:
                self.border_bottom_line_colour = colour
        if border == XLBOOK_BORDER_LEFT:
            if line_style:
                self.border_left_line_style = line_style
            if colour:
                self.border_left_line_colour = colour
        if border == XLBOOK_BORDER_DIAG_UP:
            if line_style:
                if line_style == XLBOOK_LINE_STYLE_NO_LINE:
                    self.border_diag_up = False
                else:
                    self.border_diag_up = True
                    self.border_diag_line_style = line_style
            if colour:
                self.border_diag_line_colour = colour
        if border == XLBOOK_BORDER_DIAG_DOWN:
            if line_style:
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
