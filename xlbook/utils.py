# -*- coding: utf-8 -*-

import logging
import re

import wx
import wx.grid
from xlrd import xldate_as_tuple

from .defs import *


logger = logging.getLogger('xlbook.utils')
logger.debug('importing %s' % __file__)


def format_value(cell):
    cell_type = cell.type
    # logger.debug('cell type: %s' % cell_type)
    # logger.debug('cell value: %s' % repr(value))
    # logger.debug('format type: %s' % XLBOOK_FORMAT_TYPE[format_type])
    # logger.debug('format string xl: %s' % format_str)

    if cell_type == XLBOOK_CELL_NUMBER:
        text = format_number(cell.value, cell.format_str)[0]
    elif cell_type == XLBOOK_CELL_ERROR:
        text = '### CELL_ERROR ###'
    elif cell_type == XLBOOK_CELL_DATE:
        # print(XLBOOK_CELL_TYPE[cell.type], type(cell.value), cell.value,
        #     cell.dt_format_str, cell.format_str, cell.format_type)
        if isinstance(cell.value, wx.DateTime):
            text = cell.value.Format(cell.dt_format_str)
        else:
            text = '### Datum ###'
    else:
        # XLBOOK_CELL_EMPTY, XLBOOK_CELL_TEXT, XLBOOK_CELL_BLANK
        text = cell.value
    return text


def wx_datetime_from_xl_datetime(value, datemode):
    # print xldate_as_datetime(value, datemode)
    t = xldate_as_tuple(value, datemode)
    dt = wx.DateTime().FromDMY(t[2], t[1] - 1, t[0], t[3], t[4], t[5])
    # logger.debug('wxDT von xlDT : %s' % dt)
    return dt


def format_date(dt, format_str):
    dt_format = get_dt_format_str_from_xl_format_str(dt, format_str)
    return dt.Format(dt, dt_format)


def get_dt_format_str_from_xl_format_str(dt, format_str):
    format_str = format_str.split(';', 1)[0].upper()
    y = dt.GetYear()
    quarter = 'Quartal'
    if dt.IsBetween(wx.DateTime().FromDMY(1, 0, y), wx.DateTime().FromDMY(31, 2, y)):
        quarter = '1. Quartal'
    elif dt.IsBetween(wx.DateTime().FromDMY(1, 3, y), wx.DateTime().FromDMY(30, 5, y)):
        quarter = '2. Quartal'
    elif dt.IsBetween(wx.DateTime().FromDMY(1, 6, y), wx.DateTime().FromDMY(30, 8, y)):
        quarter = '3. Quartal'
    elif dt.IsBetween(wx.DateTime().FromDMY(1, 9, y), wx.DateTime().FromDMY(31, 11, y)):
        quarter = '4. Quartal'

    if format_str.strip().upper() == 'GENERAL':
        return '%d.%m.%Y'

    pos = format_str.find('HH')
    if pos > -1:
        s1 = format_str[:pos]
        s2 = format_str[pos + 2:].replace('MM', '%M', 1)
        format_str = s1 + '%H' + s2
    format_str = format_str.replace('SS', '%S')
    format_str = format_str.replace('DDDD', '%A')
    format_str = format_str.replace('DDD', '%a')
    format_str = format_str.replace('DD', '%d')
    # format_str = format_str.replace('D','%e') # crash
    format_str = format_str.replace('D', '%d')
    format_str = format_str.replace('MMMM', '%B')
    format_str = format_str.replace('MMM', '%b')
    format_str = format_str.replace('MM', '%m')
    format_str = format_str.replace('M', '%m')
    format_str = format_str.replace('YYYY', '%Y')
    format_str = format_str.replace('YY', '%y')
    format_str = format_str.replace('\\', '')
    format_str = format_str.replace('/', LOCALE_DECIMAL_POINT)
    # format_str = format_str.replace('/', LOCALE_SEP)
    format_str = format_str.replace('"', '')
    format_str = format_str.replace('QQ', quarter)
    format_str = format_str.replace('WW', '%W')
    # logger.debug('--------- format_date ---------')
    # logger.debug('format string wx: %s' % format_str)
    # logger.debug('DateTime: %s' % dt)
    # logger.debug('result: %s' % text)
    # logger.debug('------------------------------')
    return format_str


def get_xl_format_str_from_dt_format_str(format_str):
    format_str = format_str.replace('%H', 'HH')
    format_str = format_str.replace('%M', 'MM')
    format_str = format_str.replace('%S', 'SS')
    format_str = format_str.replace('%A', 'DDD')
    format_str = format_str.replace('%a', 'DDD')
    format_str = format_str.replace('%d', 'DD')
    # format_str = format_str.replace('%e','D') # crash
    # format_str = format_str.replace('%d','D')
    format_str = format_str.replace('%B', 'MMMM')
    format_str = format_str.replace('%b', 'MMM')
    format_str = format_str.replace('%m', 'MM')
    # format_str = format_str.replace('%m','M')
    format_str = format_str.replace('%Y', 'YYYY')
    format_str = format_str.replace('%y', 'YY')
    format_str = format_str.replace('%x', 'DD/MM/YYYY')
    format_str = format_str.replace('%Y', 'HH:MM:SS')
    format_str = format_str.replace(LOCALE_DECIMAL_POINT, '/')
    # format_str = format_str.replace(LOCALE_SEP,'/')
    format_str = format_str.replace('1. Quartal', 'QQ')
    format_str = format_str.replace('2. Quartal', 'QQ')
    format_str = format_str.replace('3. Quartal', 'QQ')
    format_str = format_str.replace('4. Quartal', 'QQ')
    format_str = format_str.replace('%W', 'WW')
    return format_str


def format_number(value, format_str):
    # print 'format_number', type(value), repr(formatStr)
    results = []
    if not format_str:
        return [str(int(float(value)))]

    temp_str = format_str.split(';')

    for tmp in temp_str:
        thousands = True if ',' in tmp else False
        floatnumb = True if '.' in tmp else False

        r = re.search('(0*)([.]?)', tmp)
        if r:
            preceeding_null = len(r.groups()[0])
        else:
            preceeding_null = 0

        pattern = '{:'
        if preceeding_null > 0:
            pattern += '0'
            width = preceeding_null
            if thousands:
                w = len(str(int(float(value))))
                w = (w - 1) / 3
                width += w
            pattern += str(width)
        if thousands:
            pattern += ','
        pattern += 'd}'

        g0 = 0
        prec = 0
        if floatnumb:
            r0 = re.search(r'\.(0*)', tmp)
            r1 = re.search(r'\.(#*)', tmp)
            g0 = len(r0.group(1))
            prec = len(r1.group(1))
        if floatnumb and g0 + prec > 0:
            pattern += '.{:'
            if g0 > 0:
                pattern += '0<' + str(g0)
                prec = g0
            value = round(float(value), prec)
            v1 = int(value)
            v2 = int(str(value).split('.')[1])
            pattern += 'd}'

            result = pattern.format(v1, v2)
        else:
            result = pattern.format(int(round(float(value))))
        results.append(result)
    return results


def wx_font_from_pyxl_font(pyxl_font):
    fnt = wx.Font(
        pointSize=pyxl_font.size,
        # pixelSize=wx.Size(0, pyxl_font.size),
        family=wx.FONTFAMILY_DEFAULT,
        style=wx.FONTSTYLE_NORMAL,
        weight=wx.FONTWEIGHT_NORMAL,
        underline=False,
        faceName=pyxl_font.name,
    )
    if pyxl_font.bold:
        fnt.MakeBold()
    if pyxl_font.italic:
        fnt.MakeItalic()
    if pyxl_font.underline:
        fnt.MakeUnderlined()
    if pyxl_font.strikethrough:
        fnt.MakeStrikethrough()
    return fnt


def get_factor_from_xl_font(xl_font):
    family = XF2WX_FONT_FAMILY[xl_font.family]
    name = xl_font.name
    size = int(round(xl_font.height / 20.0))
    weight = xf_fontweight_to_wx_fontweight(xl_font.weight)
    style = wx.FONTSTYLE_ITALIC if xl_font.italic else wx.FONTSTYLE_NORMAL
    underline = True if xl_font.underlined else False
    wx_font = wx.Font(size, family, style, weight, underline, name)
    if xl_font.struck_out:
        wx_font.SetStrikethrough(True)
    return get_factor_from_wx_font(wx_font)


def get_factor_from_wx_font(wx_font):
    dc = wx.ClientDC(wx.GetApp().GetTopWindow())
    dc.SetFont(wx_font)
    txt_width, txt_height, descent, leading = dc.GetFullTextExtent('0', wx_font)
    height = txt_height + descent - leading
    w_factor = txt_width / 256.0
    h_factor = height / 256.0
    return w_factor, h_factor


def xf_fontweight_to_wx_fontweight(weight):
    idx = (weight - 100) // 225
    return XF2WX_FONT_WEIGHT[idx]


def test_xf_fontweight_to_wx_fontweight():
    assert xf_fontweight_to_wx_fontweight(650) == 2


class DropTarget(wx.FileDropTarget):
    def __init__(self, target):
        super().__init__()
        self.target = target

    def OnDropFiles(self, x, y, filenames):
        # --- Workaround for (possible) DoubleCmd bug
        # doubleCmd doesn't put the filenames in a list, instead a str in format
        # /home/user/filename-1.txt\nfile:///home/user/filename-2.txt\nfile:///home/user/filename-3.txt
        if len(filenames) == 1 and '\n' in filenames[0]:
            filenames = filenames[0].split('\n')
            for idx in range(len(filenames)):
                if filenames[idx].startswith('file://'):
                    filenames[idx] = filenames[idx][7:]
        # ------

        wx.CallAfter(
            self.target.on_drop_files,
            filenames
        )
        return True
