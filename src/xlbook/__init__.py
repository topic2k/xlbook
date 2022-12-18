# -*- coding: utf-8 -*-

from . import defs
from .defs import *
from .book import Book
from .sheet import Sheet
from .cell import Cell, XLGridCellAttr

__author__ = 'topic2k'
__version__ = '0.3.3'

# __all__ = ['Book', 'Sheet', 'Cell']

# wFactor, hFactor code from gridxls from Andrea Giavanni
# some code from xlrd

# TODO: beim einlesen der Zellen prüfen ob Hintergrundfarbe
#       gesetzt ist oder nicht (= weiss => Transparent bei Draw)

# pip install -U --force --no-deps .
