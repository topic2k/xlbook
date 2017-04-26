# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os

import wx

from ..logger import get_logger

__all__ = ["get_bitmap"]

logger = get_logger()

bitmap_cache = {}
image_cache = {}


def get_bitmap(icon_name, size=32):
    if icon_name in bitmap_cache:
        return bitmap_cache[icon_name]
    file = os.path.join(os.path.dirname(__file__), icon_name)
    image_cache[icon_name] = wx.Image(file)
    image = image_cache[icon_name].Rescale(size, size, wx.IMAGE_QUALITY_HIGH)
    bitmap_cache[icon_name] = image.ConvertToBitmap()
    return bitmap_cache[icon_name]
