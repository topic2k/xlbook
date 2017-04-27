# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os

import wx
from wx.lib.embeddedimage import PyEmbeddedImage

from ..logger import get_logger

__all__ = ["get_bitmap"]

log = get_logger()

bitmap_cache = {}
image_cache = {}

WIT_ICON = PyEmbeddedImage(
    "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAABHNCSVQICAgIfAhkiAAAALhJ"
    "REFUWIXtl80SgyAMhHeR99Y+eJseLAdHbJM0TjiwN2dI+MgfQpYFmSqpu0+AEQDqrwXyeorH"
    "McvCEIBdm3F7/fr0FKgBRFaIrHkAdykdQFmEGm2HL233BAIAYmxYEqjePo9SBYBvBKppclDz"
    "prMcqAhbAtknJx+3AKRHgGhnv4iApQY+jtSWpOY27BnifNt5uyk9BekAoZNwl21yDBSBi/63"
    "yOMiLAXaf8AuwP9n94vzaTYBsgHeht4lXXmb7yQAAAAASUVORK5CYII=")
img = WIT_ICON.GetImage()
image_cache['WIT'] = img.Rescale(24, 24, wx.IMAGE_QUALITY_HIGH)
bitmap_cache['WIT'] = img.ConvertToBitmap()


def get_bitmap(icon_name, size=24):
    if icon_name in bitmap_cache:
        return bitmap_cache[icon_name]
    file = os.path.join(os.path.dirname(__file__), icon_name)
    log.debug(f'Loading image: {repr(file)}')
    image = wx.Image(file)
    image_cache[icon_name] = image.Rescale(
        size, size, wx.IMAGE_QUALITY_HIGH
    )
    bitmap_cache[icon_name] = image.ConvertToBitmap()
    return bitmap_cache[icon_name]
