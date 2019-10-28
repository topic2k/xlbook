# -*- coding: utf-8 -*-

# License: wxWindows license

# Original version:
#   Author:    Phillip Piper
#   Created:   29 February 2008
#   Copyright: (c) 2008 Phillip Piper

# version based on UltimateListCtrl:
#   Author: Torsten Pieper
#   created: November 2019

__author__ = "Phillip Piper"
__date__ = "18 June 2008"


from io import BytesIO

import wx
import wx.lib.agw.ultimatelistctrl as ulc


# Built in images so clients don't have to do the same

def _get_small_up_arrow_data():
    return ulc.zlib.decompress(
        b'x\xda\xeb\x0c\xf0s\xe7\xe5\x92\xe2b``\xe0\xf5\xf4p\t\x02\xd2\x02 \xcc\xc1\
\x06$\xe5?\xffO\x04R,\xc5N\x9e!\x1c@P\xc3\x91\xd2\x01\xe4[z\xba8\x86X\xf4&\
\xa7\xa4$\xa5-`1\x08\\R\xcd"\x11\x10\x1f\xfe{~\x0es\xc2,N\xc9\xa6\xab\x0c%\
\xbe?x\x0e\x1a0LO\x8ay\xe4sD\xe3\x90\xfay\x8bYB\xec\x8d\x8c\x0c\xc1\x01b9\
\xe1\xbc\x8fw\x01\ra\xf0t\xf5sY\xe7\x94\xd0\x04\x00\xb7\x89#\xbb')


def _get_small_up_arrow_bitmap():
    stream = BytesIO(_get_small_up_arrow_data())
    return wx.Bitmap(wx.Image(stream))


def _get_small_down_arrow_data():
    return ulc.zlib.decompress(
        b'x\xda\xeb\x0c\xf0s\xe7\xe5\x92\xe2b``\xe0\xf5\xf4p\t\x02\xd2\x02 \xcc\xc1\
\x06$\xe5?\xffO\x04R,\xc5N\x9e!\x1c@P\xc3\x91\xd2\x01\xe4\x07x\xba8\x86X\xf4\
&\xa7\xa4$\xa5-`1\x08\\R}\x85\x81\r\x04\xc4R\xfcjc\xdf\xd6;II\xcd\x9e%Y\xb8\
\x8b!v\xd2\x844\x1e\xe6\x0f\x92M\xde2\xd9\x12\x0b\xb4\x8f\xbd6rSK\x9b\xb3c\
\xe1\xc2\x87\xf6v\x95@&\xdb\xb1\x8bK|v22,W\x12\xd0\xdb-\xc4\xe4\x044\x9b\xc1\
\xd3\xd5\xcfe\x9dSB\x13\x00$1+:')


def _get_small_down_arrow_bitmap():
    stream = BytesIO(_get_small_down_arrow_data())
    return wx.Bitmap(wx.Image(stream))


# noinspection PyPep8Naming
class NamedImageList(object):

    """
    A named image list is an Adaptor that gives a normal image list (:class:`wx.ImageList <wx:ImageList>`)
    the ability to reference images by name, rather than just index
    """

    def __init__(self, image_list=None, image_size=16):
        """
        """
        self.imageList = image_list or wx.ImageList(image_size, image_size)
        self.imageSize = image_size
        self.nameToImageIndexMap = {}

    def GetSize(self, _=None):
        """
        Return a pair that represents the size of the image in this list
        """
        # Mac and Linux have trouble getting the size of empty image lists
        if self.imageList.GetImageCount() == 0:
            return self.imageSize, self.imageSize
        else:
            return self.imageList.GetSize(0)

    def AddNamedImage(self, name, image):
        """
        Add the given image (:class:`wx.Bitmap <wx:Bitmap>`) to our list, and remember its name.
        Returns the images index.
        """
        image_index = self.imageList.Add(image)
        if name is not None:
            self.nameToImageIndexMap[name] = image_index
        return image_index

    def HasName(self, name):
        """
        Does this list have an image with the given name?"
        """
        return name in self.nameToImageIndexMap

    def GetImageIndex(self, name):
        """
        Return the image with the given name, or -1 if it doesn't exist
        """
        return self.nameToImageIndexMap.get(name, -1)
