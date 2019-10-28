# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------------
# Name:         ObjectListView module initialization
# Author:       Phillip Piper
# Created:      29 February 2008
# Copyright:    (c) 2008 by Phillip Piper
# License:      wxWindows license
# ----------------------------------------------------------------------------
# Change log:
# 2008/08/02  JPP   Added list printing material
# 2008/07/24  JPP   Added list group related material
# 2008/06/19  JPP   Added sort event related material
# 2008/04/11  JPP   Initial Version

"""
An ObjectListView provides a more convienent and powerful interface to a ListCtrl.
"""

__version__ = '2.0.1'
__copyright__ = "Copyright (c) 2008 Phillip Piper (phillip_piper@bigfoot.com)"

import wx

from .abstractlistview import FastObjectListView
from .abstractlistview import VirtualObjectListView
from .batchedupdate import BatchedUpdate
from .celleditor import CellEditorRegistry
from .celleditor import MakeAutoCompleteComboBox
from .celleditor import MakeAutoCompleteTextBox
from .columndefn import ColumnDefn
from .filter import Chain
from .filter import Head
from .filter import Predicate
from .filter import Tail
from .filter import TextSearch
from .grouplistview import GroupListView
from .grouplistview import ListGroup
from .helpers import NamedImageList
from .listctrlprinter import BlockFormat
from .listctrlprinter import ImageDecoration
from .listctrlprinter import LineDecoration
from .listctrlprinter import ListCtrlPrinter
from .listctrlprinter import RectangleDecoration
from .listctrlprinter import ReportFormat
from .objectlistview import ObjectListView
from .olvevent import CellEditFinishedEvent
from .olvevent import CellEditFinishingEvent
from .olvevent import CellEditStartedEvent
from .olvevent import CellEditStartingEvent
from .olvevent import EVT_CELL_EDIT_FINISHED
from .olvevent import EVT_CELL_EDIT_FINISHING
from .olvevent import EVT_CELL_EDIT_STARTED
from .olvevent import EVT_CELL_EDIT_STARTING
from .olvevent import EVT_COLLAPSED
from .olvevent import EVT_COLLAPSING
from .olvevent import EVT_EXPANDED
from .olvevent import EVT_EXPANDING
from .olvevent import EVT_GROUP_CREATING
from .olvevent import EVT_GROUP_SORT
from .olvevent import EVT_ITEM_CHECKED
from .olvevent import EVT_SORT
from .olvevent import SortEvent


if 'phoenix' not in wx.PlatformInfo:
    raise EnvironmentError("wxPython version >= 4.0.7 needed")

__all__ = [
    "FastObjectListView",
    "VirtualObjectListView",
    "BatchedUpdate",
    "CellEditorRegistry",
    "MakeAutoCompleteComboBox",
    "MakeAutoCompleteTextBox",
    "ColumnDefn",
    "Chain",
    "Head",
    "Predicate",
    "Tail",
    "TextSearch",
    "GroupListView",
    "ListGroup",
    "NamedImageList",
    "BlockFormat",
    "ImageDecoration",
    "LineDecoration",
    "ListCtrlPrinter",
    "RectangleDecoration",
    "ReportFormat",
    "ObjectListView",
    "CellEditFinishedEvent",
    "CellEditFinishingEvent",
    "CellEditStartedEvent",
    "CellEditStartingEvent",
    "EVT_CELL_EDIT_FINISHED",
    "EVT_CELL_EDIT_FINISHING",
    "EVT_CELL_EDIT_STARTED",
    "EVT_CELL_EDIT_STARTING",
    "EVT_COLLAPSED",
    "EVT_COLLAPSING",
    "EVT_EXPANDED",
    "EVT_EXPANDING",
    "EVT_GROUP_CREATING",
    "EVT_GROUP_SORT",
    "EVT_ITEM_CHECKED",
    "EVT_SORT",
    "SortEvent",
]
