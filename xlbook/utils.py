# -*- coding: utf-8 -*-

# Copyright (C) 2023 Torsten Pieper <t.pieper@alarm-tec.de>

import datetime
import logging
import re
from colorsys import hls_to_rgb
from colorsys import rgb_to_hls
from math import floor

import wx
import wx.grid
import xlrd.formatting
from xlrd import xldate_as_tuple

from .defs import *

logger = logging.getLogger('xlbook.utils')


def format_value(cell):
    cell_type = cell.type
    # logger.debug('cell type: %s' % cell_type)
    # logger.debug('cell value: %s' % repr(value))
    # logger.debug('format type: %s' % XLBOOK_FORMAT_TYPE[format_type])
    # logger.debug('format string xl: %s' % format_str)

    if cell_type == XLBOOK_CELL_NUMBER:
        # Defensiv: Sollte in einer Zahl-Zelle doch ein nicht-numerischer Wert
        # liegen (z.B. nach einem Typwechsel), nicht abstuerzen, sondern den
        # Wert als String darstellen.
        try:
            text = format_number(cell.value, cell.format_str)[0]
        except (ValueError, TypeError, IndexError):
            text = '' if cell.value in (None, '') else str(cell.value)
    elif cell_type == XLBOOK_CELL_ERROR:
        text = '### CELL_ERROR ###'
    elif cell_type == XLBOOK_CELL_DATE:
        # print(XLBOOK_CELL_TYPE[cell.type], type(cell.value), cell.value,
        #     cell.dt_format_str, cell.format_str, cell.format_type)
        if isinstance(cell.value, wx.DateTime):
            text = cell.value.Format(cell.dt_format_str)
        elif cell.value in (None, ''):
            # Leere Zellen bleiben leer, auch wenn sie als Datum formatiert
            # wurden (statt '### Datum ###' anzuzeigen).
            text = ''
        else:
            text = '### Datum ###'
    else:
        # XLBOOK_CELL_EMPTY, XLBOOK_CELL_TEXT, XLBOOK_CELL_BLANK
        # Defensiv: Text-Zellen muessen einen String liefern. Falls (z.B. durch
        # einen Typwechsel) noch ein Nicht-String-Wert vorliegt, wird er hier
        # in einen String umgewandelt, statt ihn roh an den Renderer zu geben.
        value = cell.value
        if isinstance(value, str):
            text = value
        elif value in (None, ''):
            text = ''
        elif isinstance(value, wx.DateTime):
            text = value.Format(cell.dt_format_str)
        else:
            text = str(value)
    return text


def wx_datetime_from_xl_datetime(value, datemode):
    # print xldate_as_datetime(value, datemode)
    t = xldate_as_tuple(value, datemode)
    dt = wx.DateTime().FromDMY(t[2], t[1] - 1, t[0], t[3], t[4], t[5])
    # logger.debug('wxDT von xlDT : %s' % dt)
    return dt


def xl_serial_from_wx_datetime(dt, datemode=0):
    """Wandelt ein :class:`wx.DateTime` in die Excel-Seriennummer (Tage seit
    dem 30.12.1899 bei ``datemode=0``) um. Gegenstueck zu
    :func:`wx_datetime_from_xl_datetime`.

    Wird beim Typwechsel Datum -> Zahl benoetigt, damit der Datumswert nicht
    als ``wx.DateTime``-Objekt in einer Zahl-Zelle liegen bleibt.
    """
    if not (isinstance(dt, wx.DateTime) and dt.IsValid()):
        raise ValueError('kein gueltiges wx.DateTime')
    epoch = datetime.datetime(1904, 1, 1) if datemode else datetime.datetime(1899, 12, 30)
    py_dt = datetime.datetime(
        dt.GetYear(), dt.GetMonth() + 1, dt.GetDay(),
        dt.GetHour(), dt.GetMinute(), dt.GetSecond(),
    )
    delta = py_dt - epoch
    serial = delta.days + delta.seconds / 86400.0
    # Ganze Tage ohne Uhrzeitanteil als int zurueckgeben (schoenere Anzeige).
    return int(serial) if float(serial).is_integer() else serial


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

    # AM/PM und A/P vor der /-Ersetzung behandeln
    has_ampm = 'AM/PM' in format_str
    has_ap = (not has_ampm) and ('A/P' in format_str)
    format_str = format_str.replace('AM/PM', '\x02')
    format_str = format_str.replace('A/P', '\x03')

    # HH (Stunden) zuerst ersetzen, dabei das folgende MM als Minuten markieren
    pos = format_str.find('HH')
    if pos > -1:
        s1 = format_str[:pos]
        s2 = format_str[pos + 2:].replace('MM', '\x01', 1)
        hour_fmt = '%I' if (has_ampm or has_ap) else '%H'
        format_str = s1 + hour_fmt + s2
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

    # Minuten- und AM/PM-Platzhalter zuletzt auflösen (nach allen M-Ersetzungen)
    format_str = format_str.replace('\x01', '%M')
    format_str = format_str.replace('\x02', '%p')
    format_str = format_str.replace('\x03', '%p')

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
        pointSize=int(pyxl_font.size),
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
    # txt_width, txt_height, descent = dc.GetFullMultiLineTextExtent('0', wx_font)
    # height = txt_height + descent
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


# ========================================================================================================
# <editor-fold desc="colour from theme+tint" >
#
# the following code is from
# https://bitbucket.org/openpyxl/openpyxl/issues/987/add-utility-functions-for-colors-to-help

RGBMAX = 0xff  # Corresponds to 255
HLSMAX = 240  # MS excel's tint function expects that HLS is base 240. see:
# https://social.msdn.microsoft.com/Forums/en-US/e9d8c136-6d62-4098-9b1b-dac786149f43/excel-color-tint-algorithm-incorrect?forum=os_binaryfile#d3c2ac95-52e0-476b-86f1-e2a697f24969


def rgb_to_ms_hls(red, green=None, blue=None):
    """
    Converts rgb values in range (0,1) or a hex string of the form '[#aa]rrggbb'
    to HLSMAX based HLS, (alpha values are ignored)
    """
    if green is None:
        if isinstance(red, str):
            if len(red) > 6:
                red = red[-6:]  # Ignore preceding '#' and alpha values
            blue = int(red[4:], 16) / RGBMAX
            green = int(red[2:4], 16) / RGBMAX
            red = int(red[0:2], 16) / RGBMAX
        else:
            red, green, blue = red
    h, l, s = rgb_to_hls(red, green, blue)
    return int(round(h * HLSMAX)), int(round(l * HLSMAX)), int(round(s * HLSMAX))


def ms_hls_to_rgb(hue, lightness=None, saturation=None):
    """ Converts HLSMAX based HLS values to rgb values in the range (0,1) """
    if lightness is None:
        hue, lightness, saturation = hue
    return hls_to_rgb(hue / HLSMAX, lightness / HLSMAX, saturation / HLSMAX)


def rgb_to_hex(red, green=None, blue=None):
    """Converts (0,1) based RGB values to a hex string 'rrggbb'"""
    if green is None:
        red, green, blue = red
    return ('%02x%02x%02x' % (int(round(red * RGBMAX)), int(round(green * RGBMAX)), int(round(blue * RGBMAX)))).upper()


def get_nearest_xl_colour(colour, colour_map):
    c = colour.Get()
    nc = xlrd.formatting.nearest_colour_index(colour_map, c)
    return str(nc)


def get_theme_colors(wb):
    """Gets theme colors from the workbook"""
    # see: https://groups.google.com/forum/#!topic/openpyxl-users/I0k3TfqNLrc

    from openpyxl.xml.functions import QName, fromstring
    xlmns = 'http://schemas.openxmlformats.org/drawingml/2006/main'
    root = fromstring(wb.loaded_theme)
    theme_el = root.find(QName(xlmns, 'themeElements').text)
    color_schemes = theme_el.findall(QName(xlmns, 'clrScheme').text)
    first_color_scheme = color_schemes[0]

    colors = []

    for c in ['lt1', 'dk1', 'lt2', 'dk2', 'accent1', 'accent2', 'accent3', 'accent4', 'accent5', 'accent6']:
        accent = first_color_scheme.find(QName(xlmns, c).text)

        accent_list = list(accent)
        if 'window' in accent_list[0].attrib['val']:
            colors.append(accent_list[0].attrib['lastClr'])
        else:
            colors.append(accent_list[0].attrib['val'])

    return colors


def tint_luminance(tint, lum):
    """Tints a HLSMAX based luminance"""
    # See: http://ciintelligence.blogspot.co.uk/2012/02/converting-excel-theme-color-and-tint.html
    if tint < 0:
        return int(round(lum * (1.0 + tint)))
    else:
        return int(round(lum * (1.0 - tint) + (HLSMAX - HLSMAX * (1.0 - tint))))


def theme_and_tint_to_rgb(wb, theme, tint):
    """Given a workbook, a theme number and a tint return a hex based rgb"""
    rgb = get_theme_colors(wb)[theme]
    h, l, s = rgb_to_ms_hls(rgb)
    return rgb_to_hex(ms_hls_to_rgb(h, tint_luminance(tint, l), s))


# </editor-fold>

# ========================================================================================================
# <editor-fold desc="Convert between Excel character width and pixel width" >
#
# the following code is baes on
# https://stackoverflow.com/a/61041831/5952807

def get_screen_dpi():
    dc = wx.ScreenDC()
    return dc.GetPPI()


def get_text_metrics(fontname, fontsize):
    """ Measures '0' char size for the specified font name and size in pt """
    dc = wx.ScreenDC()
    font = wx.Font(wx.FontInfo(fontsize).FaceName(fontname))
    dc.SetFont(font)
    return dc.GetTextExtent("0")


def get_excel_max_digit_width(fontname="Calibri", fontsize=11):
    """Return Excel's MaxDigitWidth for persisted XLSX column widths."""
    if fontname == "Calibri" and fontsize == 11:
        dpi_x = get_screen_dpi()[0]
        return max(1, round(7 * dpi_x / 96))
    return get_text_metrics(fontname, fontsize)[0]


def ch_px(v, unit="ch"):
    """
    Convert between Excel character width and pixel width.
    `unit` - unit to convert from: 'ch' (default) or 'px'

    Uses the official Excel formula:
      px  = trunc(ch * MaxDigitWidth + 5)   for ch >= 1
      px  = trunc(ch * (MaxDigitWidth + 5)) for ch < 1
      ch  = (px - 5) / MaxDigitWidth        for px >= MaxDigitWidth + 5
      ch  = px / (MaxDigitWidth + 5)        for px < MaxDigitWidth + 5
    """
    from math import trunc
    z = get_excel_max_digit_width("Calibri", 11)  # MaxDigitWidth: "0" char width in px
    pad = 5  # Excel uses 5px fixed padding
    if unit == "ch":
        return trunc(v * (z + pad)) if v < 1 else trunc(v * z + pad)
    else:
        return v / (z + pad) if v < z + pad else (v - pad) / z

# </editor-fold>
