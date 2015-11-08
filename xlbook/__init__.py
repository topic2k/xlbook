# -*- coding: utf-8 -*-

import logging
from .defs import *
from .book import Book


__author__ = 'topic'
# wFactor, hFactor code from gridxls from Andrea Giavanni
# some code from xlrd


logger = logging.getLogger('xlbook')
logger.debug('importing %s' % __file__)


# TODO: beim einlesen der Zellen prüfen ob Hintergrundfarbe gesetzt ist oder nicht (= weiss => Transparent bei Draw)

