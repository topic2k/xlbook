import logging
import wx
import wx.grid
from .defs import XLGRID_CELL_BLANK, XLGRID_ALIGN_INVALID, XLGRID_ALIGN_TOP, XLGRID_FORMAT_UNKNOWN, \
    XLGRID_LINE_STYLE_NO_LINE, XLGRID_BORDER_TOP, XLGRID_BORDER_RIGHT, XLGRID_BORDER_BOTTOM, XLGRID_BORDER_LEFT, \
    XLGRID_BORDER_DIAG_UP, XLGRID_BORDER_DIAG_DOWN


__author__ = 'topic'


logger = logging.getLogger('xlbook.cell')
logger.debug('importing %s' % __file__)


class Cell(object):
    def __init__(self):
        self.type = XLGRID_CELL_BLANK
        self.note = ''
        self.value = ''
        self.format_type = XLGRID_FORMAT_UNKNOWN
        self.format_str = '@'
        self.dt_format_str = '%Ec'
        self.attr = XLGridCellAttr()


class XLGridCellAttr(wx.grid.GridCellAttr):
    def __init__(self, *args, **kwargs):
        super(XLGridCellAttr, self).__init__(*args, **kwargs)
        logger.debug('XLGridCellAttr init')
        self.SetDefaultFormatting()

    def SetDefaultFormatting(self):
        logger.debug('XLGridCellAttr SetDefaultFormatting')
        # Alignment
        self.align_h = XLGRID_ALIGN_INVALID
        self.align_v = XLGRID_ALIGN_TOP
        self.indent_level = 0
        self.rotation = 0
        self.shrink_to_fit = 0
        self.text_direction = 0
        self.text_wrapped = 0

        # Border
        self.border_top_line_style = XLGRID_LINE_STYLE_NO_LINE
        self.border_right_line_style = XLGRID_LINE_STYLE_NO_LINE
        self.border_bottom_line_style = XLGRID_LINE_STYLE_NO_LINE
        self.border_left_line_style = XLGRID_LINE_STYLE_NO_LINE
        self.border_diag_line_style = XLGRID_LINE_STYLE_NO_LINE
        self.border_top_line_colour = wx.BLACK
        self.border_right_line_colour = wx.BLACK
        self.border_bottom_line_colour = wx.BLACK
        self.border_left_line_colour = wx.BLACK
        self.border_diag_line_colour = wx.BLACK
        self.border_diag_up = False
        self.border_diag_down = False

    def HasBorder(self, border):
        logger.debug('XLGridCellAttr HasBorder')
        if border == XLGRID_BORDER_TOP:
            return(bool(self.border_top_line_style))
        elif border == XLGRID_BORDER_RIGHT:
            return(bool(self.border_right_line_style))
        elif border == XLGRID_BORDER_BOTTOM:
            return(bool(self.border_bottom_line_style))
        elif border == XLGRID_BORDER_LEFT:
            return(bool(self.border_left_line_style))
        elif border == XLGRID_BORDER_DIAG_UP:
            return(self.border_diag_up)
        elif border == XLGRID_BORDER_DIAG_DOWN:
            return(self.border_diag_down)
        else:
            raise ValueError

    def SetBorder(self, border, lineStyle=None, colour=None):
        logger.debug('XLGridCellAttr SetBorder')
        if border == XLGRID_BORDER_TOP:
            if lineStyle: self.border_top_line_style = lineStyle
            if colour: self.border_top_line_colour = colour
        if border == XLGRID_BORDER_RIGHT:
            if lineStyle: self.border_right_line_style = lineStyle
            if colour: self.border_right_line_colour = colour
        if border == XLGRID_BORDER_BOTTOM:
            if lineStyle: self.border_bottom_line_style = lineStyle
            if colour: self.border_bottom_line_colour = colour
        if border == XLGRID_BORDER_LEFT:
            if lineStyle: self.border_left_line_style = lineStyle
            if colour: self.border_left_line_colour = colour
        if border == XLGRID_BORDER_DIAG_UP:
            if lineStyle:
                if lineStyle == XLGRID_LINE_STYLE_NO_LINE:
                    self.border_diag_up = False
                else:
                    self.border_diag_up = True
                    self.border_diag_line_style = lineStyle
            if colour: self.border_diag_line_colour = colour
        if border == XLGRID_BORDER_DIAG_DOWN:
            if lineStyle:
                if lineStyle == XLGRID_LINE_STYLE_NO_LINE:
                    self.border_diag_down = False
                else:
                    self.border_diag_down = True
                    self.border_diag_line_style = lineStyle
            if colour: self.border_diag_line_colour = colour

    def GetBorder(self, border):
        logger.debug('XLGridCellAttr GetBorder')
        if border == XLGRID_BORDER_TOP:
            return(self.border_top_line_style, self.border_top_line_colour)
        elif border == XLGRID_BORDER_RIGHT:
            return(self.border_right_line_style, self.border_right_line_colour)
        elif border == XLGRID_BORDER_BOTTOM:
            return(self.border_bottom_line_style, self.border_bottom_line_colour)
        elif border == XLGRID_BORDER_LEFT:
            return(self.border_left_line_style, self.border_left_line_colour)
        elif border == XLGRID_BORDER_DIAG_UP:
            if self.border_diag_up:
                return(self.border_diag_line_style, self.border_diag_line_colour)
            else:
                return(XLGRID_LINE_STYLE_NO_LINE, wx.WHITE)
        elif border == XLGRID_BORDER_DIAG_DOWN:
            if self.border_diag_down:
                return(self.border_diag_line_style, self.border_diag_line_colour)
            else:
                return(XLGRID_LINE_STYLE_NO_LINE, wx.WHITE)
        else:
            raise ValueError

