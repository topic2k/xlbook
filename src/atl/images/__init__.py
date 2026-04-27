# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os

import wx
from wx.lib.embeddedimage import PyEmbeddedImage

from ..logger import get_logger

__all__ = ['get_bitmap', 'get_logo', 'make_qr_bitmap']

log = get_logger()
bitmap_cache = {}
image_cache = {}


def add_wit_image():

    icon = PyEmbeddedImage(
        "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAABHNCSVQICAgIfAh"
        "kiAAAALhJREFUWIXtl80SgyAMhHeR99Y+eJseLAdHbJM0TjiwN2dI+MgfQpYFmS"
        "qpu0+AEQDqrwXyeorHMcvCEIBdm3F7/fr0FKgBRFaIrHkAdykdQFmEGm2HL233B"
        "AIAYmxYEqjePo9SBYBvBKppclDzprMcqAhbAtknJx+3AKRHgGhnv4iApQY+jtSW"
        "pOY27BnifNt5uyk9BekAoZNwl21yDBSBi/63yOMiLAXaf8AuwP9n94vzaTYBsgH"
        "eht4lXXmb7yQAAAAASUVORK5CYII="
    )
    img = icon.GetImage()
    image_cache['WIT'] = img.Rescale(24, 24, wx.IMAGE_QUALITY_HIGH)
    bitmap_cache['WIT'] = img.ConvertToBitmap()


def get_bitmap(icon_name, size=24):
    if icon_name in bitmap_cache:
        return bitmap_cache[icon_name]
    elif isinstance(icon_name, bytes):
        bmp = wx.ArtProvider.GetBitmap(icon_name, wx.ART_TOOLBAR, (size, size))
        bitmap_cache[icon_name] = bmp
        return bitmap_cache[icon_name]

    if icon_name == 'WIT':
        add_wit_image()
    else:
        file = os.path.join(os.path.dirname(__file__), icon_name)
        # log.debug(f'Loading image: {repr(file)}')
        image = wx.Image(file)
        image_cache[icon_name] = image.Rescale(
            size, size, wx.IMAGE_QUALITY_HIGH
        )
        bitmap_cache[icon_name] = image.ConvertToBitmap()
    return bitmap_cache[icon_name]


def make_qr_bitmap(data, size=24):
    import io
    import qrcode
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=4,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color='black', back_color='white')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    wx_img = wx.Image(buf, wx.BITMAP_TYPE_PNG)
    wx_img = wx_img.Scale(size, size, wx.IMAGE_QUALITY_NEAREST)
    return wx.Bitmap(wx_img)


def get_logo():
    fname = os.path.join(os.path.dirname(__file__), 'Newsfire.png')
    return wx.Bitmap(fname, wx.BITMAP_TYPE_ANY)
