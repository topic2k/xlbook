# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------------
# Name:         objectlistview.py
# Author:       Phillip Piper
# Created:      29 February 2008
# Copyright:    (c) 2008 Phillip Piper
# License:      wxWindows license
# ----------------------------------------------------------------------------
# version based on UltimateListCtrl:
#   Author: Torsten Pieper
#   created: November 2019
# ----------------------------------------------------------------------------

"""
An `ObjectListView` provides a more convienent and powerful interface to a ListCtrl.

The major features of an `ObjectListView` are:

    * Automatically transforms a collection of model objects into a ListCtrl.
    * Automatically sorts rows by their data type.
    * Easily edits the values shown in the ListCtrl.
    * Supports all ListCtrl views (report, list, large and small icons).
    * Columns can be fixed-width, have a minimum and/or maximum width, or be space-filling.
    * Displays a "list is empty" message when the list is empty (obviously).
    * Supports custom formatting of rows
    * Supports alternate rows background colors.
    * Supports checkbox columns
    * Supports searching (by typing) on the sorted column -- even on virtual lists.
    * Supports filtering of rows
    * The `FastObjectListView` version can build a list of 10,000 objects in less than 0.1 seconds.
    * The `VirtualObjectListView` version supports millions of rows through ListCtrl's virtual mode.
    * The `GroupListView` version partitions it's rows into collapsible groups.

An `ObjectListView` works in a declarative manner: the programmer configures how it should
work, then gives it the list of objects to display. The primary configuration is in the
definitions of the columns. Columns are configured to know which aspect of their model
they should display, how it should be formatted, and even how new values should be written
back into the model. See `ColumnDefn` for more information.

"""

__author__ = "Phillip Piper"
__date__ = "18 June 2008"

# ObjectListView based on UltimateListCtrl by Torsten Pieper in Nov 2019

import itertools
import locale
import operator
import time
import unicodedata
from typing import List

import wx
from wx.lib.agw.ultimatelistctrl import ULC_AUTOSIZE
from wx.lib.agw.ultimatelistctrl import ULC_HITTEST_ONITEM
from wx.lib.agw.ultimatelistctrl import ULC_HITTEST_ONITEMICON
from wx.lib.agw.ultimatelistctrl import ULC_HITTEST_ONITEMLABEL
from wx.lib.agw.ultimatelistctrl import ULC_MASK_ALIGN
from wx.lib.agw.ultimatelistctrl import ULC_MASK_FORMAT
from wx.lib.agw.ultimatelistctrl import ULC_MASK_IMAGE
from wx.lib.agw.ultimatelistctrl import ULC_MASK_SHOWN
from wx.lib.agw.ultimatelistctrl import ULC_MASK_TEXT
from wx.lib.agw.ultimatelistctrl import ULC_MASK_WIDTH
from wx.lib.agw.ultimatelistctrl import ULC_NEXT_ALL
from wx.lib.agw.ultimatelistctrl import ULC_RECT_BOUNDS
from wx.lib.agw.ultimatelistctrl import ULC_RECT_LABEL
from wx.lib.agw.ultimatelistctrl import ULC_REPORT
from wx.lib.agw.ultimatelistctrl import ULC_STATE_FOCUSED
from wx.lib.agw.ultimatelistctrl import ULC_STATE_SELECTED
from wx.lib.agw.ultimatelistctrl import UltimateListCtrl
from wx.lib.agw.ultimatelistctrl import UltimateListItem

from .celleditor import CellEditorRegistry
from .columndefn import ColumnDefn
from .helpers import _get_small_down_arrow_bitmap
from .helpers import _get_small_up_arrow_bitmap
from .helpers import NamedImageList
from .olvevent import BeginFilteringEvent
from .olvevent import CellEditFinishedEvent
from .olvevent import CellEditFinishingEvent
from .olvevent import CellEditStartedEvent
from .olvevent import CellEditStartingEvent
from .olvevent import ListFilteredEvent
from .olvevent import SortEvent


def cmp(a, b):
    # protect for unorderable types
    if type(a) == type(b) and b is not None:
        return (a > b) - (a < b)
    else:
        a_s = str(a)
        b_s = str(b)
        return (a_s > b_s) - (a_s < b_s)


# noinspection PyPep8Naming
class ObjectListView(UltimateListCtrl):

    """
    An object list displays various aspects of a list of objects in a multi-column list control.

    To use an ObjectListView, the programmer defines what columns are in the control and which
    bits of information each column should display. The programmer then calls `SetObjects` with
    the list of objects that the ObjectListView should display. The ObjectListView then builds
    the control.

    Columns hold much of the intelligence of this control. Columns define both the format
    (width, alignment), the aspect to be shown in the column, and the columns behaviour.
    See `ColumnDefn` for full details.

    These are public instance variables. (All other variables should be considered private.)

    * cell_edit_mode
        This control whether and how the cells of the control are editable. It can be
        set to one of the following values:

        CELLEDIT_NONE
           Cell editing is not allowed on the control This is the default.

        CELLEDIT_SINGLECLICK
           Single clicking on any subitem cell begins an edit operation on that cell.
           Single clicking on the primaru cell does *not* start an edit operation.
           It simply selects the row. Pressing F2 edits the primary cell.

        CELLEDIT_DOUBLECLICK
           Double clicking any cell starts an edit operation on that cell, including
           the primary cell. Pressing F2 edits the primary cell.

        CELLEDIT_F2ONLY
           Pressing F2 edits the primary cell. Tab/Shift-Tab can be used to edit other
           cells. Clicking does not start any editing.

    * even_rows_back_color
        When `use_alternate_back_colors` is true, even numbered rows will have this
        background color.

    * handle_standard_keys
        When this is True (the default), several standard keys will be handled as
        commands by the ObjectListView. If this is False, they will be ignored.

        Ctrl-A
            Select all model objects

        Ctrl-C
            Put a text version of the selected rows onto the clipboard (on Windows,
            this is will also put a HTML version into the clipboard)

        Left-Arrow, Right-Arrow
            [GroupListView only] This will collapse/expand all selected groups.

    * odd_rows_back_color
        When `use_alternate_back_colors` is true, odd numbered rows will have this
        background color.

    * row_formatter
        To further control the formatting of individual rows, this property
        can be set to a object_getter that expects two parameters: the listitem whose
        characteristics are to be set, and the model object being displayed on that row.

        The row formatter is called after the alternate back colours (if any) have been
        set.

        Remember: the background and text colours are overridden by system defaults
        while a row is selected.

    * typing_searches_sort_column
        If this boolean is True (the default), when the user types into the list, the
        control will try to find a prefix match on the values in the sort column. If this
        is False, or the list is unsorted or if the sorted column is marked as not
        searchable (via `is_searchable` attribute), the primary column will be matched.

    * use_alternate_back_colors
        If this property is true, even and odd rows will be given different
        background. The background colors are controlled by the properties
        `even_rows_back_color` and `odd_rows_back_color`. This is true by default.
    """

    CELLEDIT_NONE = 0
    CELLEDIT_SINGLECLICK = 1
    CELLEDIT_DOUBLECLICK = 2
    CELLEDIT_F2ONLY = 3

    """
    Names of standard images used within the ObjectListView. If you want to use your
    own image in place of a standard one, simple register it with AddNamedImages() using
    one of the following names.
    """
    NAME_DOWN_IMAGE = "object_list_view.downImage"
    NAME_UP_IMAGE = "object_list_view.upImage"
    NAME_CHECKED_IMAGE = "object_list_view.checkedImage"
    NAME_UNCHECKED_IMAGE = "object_list_view.uncheckedImage"
    NAME_UNDETERMINED_IMAGE = "object_list_view.undeterminedImage"
    NAME_EXPANDED_IMAGE = "object_list_view.expandedImage"
    NAME_COLLAPSED_IMAGE = "object_list_view.collapsedImage"

    """
    When typing into the list, a delay between keystrokes greater than this (in seconds)
    will be interpretted as a new search and any previous search text will be cleared
    """
    SEARCH_KEYSTROKE_DELAY = 0.75

    """When typing into a list and searching on an unsorted column, we don't even try to search
    if there are more than this many rows."""
    MAX_ROWS_FOR_UNSORTED_SEARCH = 100000

    def __init__(self, *args, **kwargs):
        """
        Create an ObjectListView.

        Apart from the normal ListCtrl parameters, this constructor looks for any of the
        following optional parameters:

            * `cell_edit_mode`
            * `row_formatter`
            * `sortable`
            * `use_alternate_back_colors`

        The behaviour of these properties are described in the class documentation, except
        for `sortable.`

        `sortable` controls whether the rows of the control will be sorted when the user
        clicks on the header. This is true by default. If it is False, clicking the header
        will be nothing, and no images will be registered in the image lists. This
        parameter only has effect at creation time -- it has no impact after creation.

        """

        # We have two collections of objects: our model objects and our working list
        # ("inner_list"). The model objects are those given to use by the user; the working
        # list is what is actually used to populate the control. This separation let us
        # modify what is presented to the user without losing our base data. This allows
        # to (in the future) implement filtering or some other view-like capabilities.
        # Currently, for ObjectListView, these collections will be identical, but for a
        # GroupListView they are different.

        self.model_objects = []
        self.inner_list = []
        self.columns = []
        self.sort_column_index = -1
        self.sort_ascending = True
        self.small_image_list = None
        self.normal_image_list = None
        self.cell_editor = None
        self.cell_being_edited = None
        self.selection_before_cell_edit = []
        self.check_state_column = None
        self.handle_standard_keys = True
        self.search_prefix = ""
        self.when_last_typing_event = 0
        self.filter = None
        self.object_to_index_map = None

        self.row_formatter = kwargs.pop("row_formatter", None)
        self.use_alternate_back_colors = kwargs.pop("use_alternate_back_colors",  True)
        self.sortable = kwargs.pop("sortable", True)
        self.cell_edit_mode = kwargs.pop("cell_edit_mode", self.CELLEDIT_NONE)
        self.typing_searches_sort_column = kwargs.pop(
            "typing_searches_sort_column",
            True)

        self.even_rows_back_color = wx.Colour(240, 248, 255)  # ALICE BLUE
        self.odd_rows_back_color = wx.Colour(255, 250, 205)  # LEMON CHIFFON

        UltimateListCtrl.__init__(self, *args, **kwargs)

        if self.sortable:
            self.EnableSorting()

        self.Bind(wx.EVT_CHAR, self._handle_char)
        self.Bind(wx.EVT_LEFT_DOWN, self._handle_left_down)
        self.Bind(wx.EVT_LEFT_UP, self._handle_left_click_or_double_click)
        self.Bind(wx.EVT_LEFT_DCLICK, self._handle_left_click_or_double_click)
        self.Bind(wx.EVT_LIST_COL_BEGIN_DRAG, self._handle_column_begin_drag)
        self.Bind(wx.EVT_LIST_COL_DRAGGING, self._handle_column_dragging)
        self.Bind(wx.EVT_LIST_COL_END_DRAG, self._handle_column_end_drag)
        self.Bind(wx.EVT_MOUSEWHEEL, self._handle_mouse_wheel)
        self.Bind(wx.EVT_SCROLLWIN, self._handle_scroll)
        self.Bind(wx.EVT_SIZE, self._handle_size)

        self.stEmptyListMsg = wx.StaticText(
            parent=self,
            label="This list is empty",
            style=wx.ALIGN_CENTER | wx.ST_NO_AUTORESIZE | wx.FULL_REPAINT_ON_RESIZE
        )
        self.stEmptyListMsg.SetForegroundColour(wx.LIGHT_GREY)
        self.stEmptyListMsg.SetFont(
            wx.Font(
                pointSize=24,
                family=wx.FONTFAMILY_DEFAULT,
                style=wx.FONTSTYLE_NORMAL,
                weight=wx.FONTWEIGHT_NORMAL,
            )
        )

    # --------------------------------------------------------------#000000#FFFFFF
    # <editor-fold desc="Setup" >

    def SetColumns(self, columns, repopulate=True):
        """
        Set the list of columns that will be displayed.

        The elements of the list can be either ColumnDefn objects or a tuple holding the values
        to be given to the ColumnDefn constructor.

        The first column is the primary column -- this will be shown in the the non-report views.

        This clears any preexisting CheckStateColumn. The first column that is a check state
        column will be installed as the CheckStateColumn for this listview.
        """

        sort_col = self.GetSortColumn()
        UltimateListCtrl.ClearAll(self)
        self.check_state_column = None
        self.columns = []
        for x in columns:
            if isinstance(x, ColumnDefn):
                self.AddColumnDefn(x)
            else:
                self.AddColumnDefn(ColumnDefn(*x))
        # Try to preserve the column column
        self.SetSortColumn(sort_col)
        if repopulate:
            self.RepopulateList()

    def AddColumnDefn(self, defn):
        """
        Append the given ColumnDefn object to our list of active columns.

        If this method is called directly, you must also call RepopulateList()
        to populate the new column with data.
        """

        self.columns.append(defn)
        self._do_insert_column(defn)

    def _do_insert_column(self, defn: ColumnDefn):
        col_idx = len(self.columns) - 1
        defn.list_column_index = col_idx
        info = UltimateListItem()
        mask = (
            ULC_MASK_TEXT
            | ULC_MASK_FORMAT
            | ULC_MASK_WIDTH
            | ULC_MASK_ALIGN
            | ULC_MASK_SHOWN
        )
        info.SetAlign(defn.GetAlignment())
        info.SetText(defn.title)
        info.SetWidth(defn.width)
        info.SetMask(mask)
        info.SetShown(not defn.hidden)
        if isinstance(defn.header_image, str) and self.small_image_list is not None:
            idx = self.small_image_list.GetImageIndex(defn.header_image)
            if idx != -1:
                info.SetImage(idx)
                info.SetMask(mask | ULC_MASK_IMAGE)

        self.InsertColumnInfo(col_idx, info)

        # The first checkbox column becomes the check state column for the
        # control
        if defn.HasCheckState() and self.check_state_column is None:
            self.InstallCheckStateColumn(defn)

    def _initialize_check_box_images(self):
        """
        Initialize some checkbox images for use by this control.
        """

        def _make_bitmap(state, size):
            bitmap = wx.Bitmap(size, size)
            dc = wx.MemoryDC(bitmap)
            dc.Clear()

            wx.RendererNative.Get().DrawCheckBox(
                self, dc, (0, 0, size, size),
                state)
            dc.SelectObject(wx.NullBitmap)
            return bitmap

        def _make_bitmaps(name, state):
            self.AddNamedImages(
                name, _make_bitmap(
                    state, 16), _make_bitmap(
                    state, 32))

        # If there isn't a small image list, make one
        if self.small_image_list is None:
            self.SetImageLists()

        _make_bitmaps(self.NAME_CHECKED_IMAGE, wx.CONTROL_CHECKED)
        _make_bitmaps(self.NAME_UNCHECKED_IMAGE, wx.CONTROL_CURRENT)
        _make_bitmaps(self.NAME_UNDETERMINED_IMAGE, wx.CONTROL_UNDETERMINED)

    def CreateCheckStateColumn(self, column_index=0):
        """
        Create a fixed width column at the given index to show the checkedness
        of objects in this list.

        If this is installed at column 0 (which is the default), the listview
        should only be used in Report view.

        This should be called after SetColumns() has been called, since
        SetColumns() removed any previous check state column.

        RepopulateList() or SetObjects() must be called after this.
        """

        col = ColumnDefn("", fixed_width=24, is_editable=False)
        # Install a value getter so sorting works
        col.value_getter = col.GetCheckState
        # We don't want any string for the value
        col.string_converter = lambda x: ""
        col.is_internal = True  # This is an autocreated column
        col._event_handler = self
        self.columns.insert(column_index, col)
        self.SetColumns(self.columns, False)
        self.InstallCheckStateColumn(col)

    def InstallCheckStateColumn(self, column):
        """
        Configure the given column so that it shows the check state of each row in this
        control.

        This column's checkbox will be toggled when the user pressed space when a row is
        selected.

        `RepopulateList()` or `SetObjects()` must be called after a new check state column is
        installed for the check state column to be visible.

        Set to None to remove the check state column.
        """

        self.check_state_column = column
        if column is None:
            return

        if self.small_image_list is None or not self.small_image_list.HasName(self.NAME_CHECKED_IMAGE):
            self._initialize_check_box_images()

        # Is the column already configured to handle check state?
        if column.HasCheckState():
            return

        # The column isn't managing it's own check state, so install handlers
        # that will manage the state. This is useful when the checkedness is
        # related to the view and is not an attribute of the model.
        check_state = dict()

        def _handle_get_check_state(model_object):
            return check_state.get(
                model_object,
                False)  # objects are not checked by default

        def _handle_set_check_state(model_object, new_value):
            check_state[model_object] = new_value
            return new_value

        column.check_state_getter = _handle_get_check_state
        column.check_state_setter = _handle_set_check_state

    def RegisterSortIndicators(self, sort_up=None, sort_down=None):
        """
        Register the bitmaps that should be used to indicated which column is being sorted
        These bitmaps must be the same dimensions as the small image list (not sure
        why that should be so, but it is)

        If no parameters are given, 16x16 default images will be registered
        """

        self.AddNamedImages(self.NAME_DOWN_IMAGE, sort_down or _get_small_down_arrow_bitmap())
        self.AddNamedImages(self.NAME_UP_IMAGE, sort_up or _get_small_up_arrow_bitmap())

    def SetImageLists(self, small_image_list=None, normal_image_list=None):
        """
        Remember the image lists to be used for this control.

        Call this without parameters to create reasonable default image lists.

        Use this to change the size of images shown by the list control.
        """

        if isinstance(small_image_list, NamedImageList):
            self.small_image_list = small_image_list
        else:
            self.small_image_list = NamedImageList(small_image_list, 16)
        self.SetImageList(self.small_image_list.imageList, wx.IMAGE_LIST_SMALL)

        if isinstance(normal_image_list, NamedImageList):
            self.normal_image_list = normal_image_list
        else:
            self.normal_image_list = NamedImageList(normal_image_list, 32)
        self.SetImageList(self.normal_image_list.imageList, wx.IMAGE_LIST_NORMAL)

    # </editor-fold>

    # --------------------------------------------------------------#000000#FFFFFF
    # <editor-fold desc="Commands" >

    def AddImages(self, small_image=None, normal_image=None):
        """
        Add the given images (:class:`wx.Bitmap <wx:Bitmap>`) to the list of available images.
        Return the index of the image.
        """
        return self.AddNamedImages(None, small_image, normal_image)

    def AddObject(self, model_object):
        """
        Add the given object to our collection of objects.

        The object will appear at its sorted location, or at the end of the list if
        the list is unsorted
        """
        self.AddObjects([model_object])

    def AddObjects(self, model_objects):
        """
        Add the given collections of objects to our collection of objects.

        The objects will appear at their sorted locations, or at the end of the list if
        the list is unsorted
        """
        if len(self.inner_list) == 0 and len(self.model_objects) == 0:
            return self.SetObjects(model_objects)

        try:
            self.Freeze()
            original_size = len(self.inner_list)
            self.model_objects.extend(model_objects)
            self._build_inner_list()
            item = UltimateListItem()
            item.SetColumn(0)
            for i, x in enumerate(self.inner_list[original_size:]):
                item.Clear()
                self._insert_update_item(item, original_size + i, x, True)
            self._sort_items_now()
        finally:
            self.Thaw()

    def AddNamedImages(self, name, small_image=None, normal_image=None):
        """
        Add the given images (:class:`wx.Bitmap <wx:Bitmap>`) to the list of available images.
        Return the index of the image.

        If a name is given, that name can later be used to refer to the images rather
        than having to use the returned index.
        """
        if isinstance(small_image, str):
            small_image = wx.Bitmap(small_image)
        if isinstance(normal_image, str):
            normal_image = wx.Bitmap(normal_image)

        # We must have image lists for images to be added to them
        if self.small_image_list is None or self.normal_image_list is None:
            self.SetImageLists()

        # There must always be the same number of small and normal bitmaps,
        # so if we aren't given one, we have to make an empty one of the right size
        small_image = small_image or wx.Bitmap(*self.small_image_list.GetSize(0))
        normal_image = normal_image or wx.Bitmap(*self.normal_image_list.GetSize(0))

        self.small_image_list.AddNamedImage(name, small_image)
        return self.normal_image_list.AddNamedImage(name, normal_image)

    def AutoSizeColumns(self):
        """
        Resize our auto sizing columns to match the data
        """
        for (iCol, col) in enumerate(self.columns):
            if col.width == ULC_AUTOSIZE:
                self.SetColumnWidth(iCol, ULC_AUTOSIZE)

                # The new width must be within our minimum and maximum
                col_width = self.GetColumnWidth(iCol)
                bounded_width = col.CalcBoundedWidth(col_width)
                if col_width != bounded_width:
                    self.SetColumnWidth(iCol, bounded_width)

        self._resize_space_filling_columns()

    def Check(self, model_object):
        """
        Mark the given model object as checked.
        """
        self.SetCheckState(model_object, True)

    def ClearAll(self):
        """
        Remove all items and columns
        """
        UltimateListCtrl.ClearAll(self)
        self.SetObjects(list())

    def CopyObjectsToClipboard(self, objects):
        """
        Put a textual representation of the given objects onto the clipboard.

        This will be one line per object and tab-separated values per line.
        Under windows there will be a HTML table version put on the clipboard as well.
        """
        if objects is None or len(objects) == 0:
            return

        # Get all the values and format it for text and html
        cols = self.columns[:]
        if self.check_state_column is not None:
            cols.remove(self.check_state_column)

        text_header = ''
        html_header = '<tr>\n'
        for column in cols:
            text_header += f'{column.title}\t'
            html_header += f'<th style="text-align: {column.align}">{column.title}</th>'
        text_header += '\n'
        html_header += '</tr>\n'

        txt = ''
        rows = ''
        for obj in objects:
            line = ''
            row = ''
            for column in cols:
                value = column.GetStringValue(obj)
                line += f'{value}\t'
                row += f'<td style="text-align: {column.align}">{value}</td>'
            txt += f'{line}\n'
            rows += f'<tr>{row}</tr>\n'
        txt = text_header + txt
        html = f'<table>\n{html_header}{rows}</table>\n'
        data = wx.DataObjectComposite()
        data.Add(wx.HTMLDataObject(html), True)
        data.Add(wx.TextDataObject(txt))
        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(data)
            wx.TheClipboard.Close()

    def _get_values_as_multi_list(self, objects):
        """
        Return a list of lists of the string of the aspects of the given objects
        """
        cols = self.columns[:]
        if self.check_state_column is not None:
            cols.remove(self.check_state_column)
        return [[column.GetStringValue(x) for column in cols] for x in objects]

    def CopySelectionToClipboard(self):
        """
        Copy the selected objects to the clipboard
        """
        self.CopyObjectsToClipboard(self.GetSelectedObjects())

    def DeleteAllItems(self):
        """
        Remove all items
        """
        UltimateListCtrl.DeleteAllItems(self)
        self.SetObjects(list())

    def EnsureCellVisible(self, row_index, sub_item_index):
        """
        Make sure the user can see all of the given cell, scrolling if necessary.
        Return the bounds to the cell calculated after the cell has been made visible.
        Return None if the cell cannot be made visible (non-Windows platforms can't scroll
        the listview horizontally)

        If the cell is bigger than the ListView, the top left of the cell will be visible.
        """
        self.EnsureVisible(row_index)
        bounds = self.GetSubItemRect(row_index, sub_item_index, ULC_RECT_BOUNDS)
        bounds_right = bounds[0] + bounds[2]
        if bounds[0] < 0 or bounds_right > self.GetSize()[0]:
            if bounds[0] < 0:
                horiz_delta = bounds[0] - (self.GetSize()[0] / 4)
            else:
                horiz_delta = bounds_right - self.GetSize()[0] + (self.GetSize()[0] / 4)
            self.ScrollList(horiz_delta, 0)

        return self.GetSubItemRect(row_index, sub_item_index, ULC_RECT_LABEL)

    def _format_all_rows(self):
        """
        Set up the required formatting on all rows
        """
        for i in range(self.GetItemCount()):
            item = self.GetItem(i)
            self._format_one_item(item, i, self.GetObjectAt(i))
            self.SetItem(item)

    def _format_one_item(self, item, index, model):
        """
        Give the given row it's correct background color
        """
        if self.use_alternate_back_colors and self.InReportView():
            if index & 1:
                item.SetBackgroundColour(self.odd_rows_back_color)
            else:
                item.SetBackgroundColour(self.even_rows_back_color)

        if self.row_formatter is not None:
            self.row_formatter(item, model)

    def RepopulateList(self):
        """
        Completely rebuild the contents of the list control
        """
        self._sort_objects()
        self._build_inner_list()
        self.Freeze()
        try:
            UltimateListCtrl.DeleteAllItems(self)
            if len(self.inner_list) == 0 or len(self.columns) == 0:
                self.Refresh()
                self.stEmptyListMsg.Show()
                return

            self.stEmptyListMsg.Hide()

            # Insert all the rows
            item = UltimateListItem()
            item.SetColumn(0)
            for index, model in enumerate(self.inner_list):
                item.Clear()
                self._insert_update_item(item, index, model, True)

            # Auto-resize once all the data has been added
            self.AutoSizeColumns()
        finally:
            self.Thaw()

    def RefreshIndex(self, index, model_object):
        """
        Refresh the item at the given index with data associated with the given object
        """
        self._insert_update_item(self.GetItem(index), index, model_object, False)

    def _insert_update_item(self, list_item, index, model_object, is_insert):
        if is_insert:
            list_item.SetId(index)
            list_item.SetData(index)

        list_item.SetText(self.GetStringValueAt(model_object, 0))
        item_image = self.GetImageAt(model_object, 0)
        if item_image != -1:
            list_item.SetImage(item_image)
        self._format_one_item(list_item, index, model_object)

        if is_insert:
            self.InsertItem(list_item)
        else:
            self.SetItem(list_item)

        for col in self.columns:
            i_col = self.columns.index(col)

            item = UltimateListItem()
            item.SetId(index)
            item.SetColumn(i_col)
            item.SetText(self.GetStringValueAt(model_object, i_col))
            item_image = self.GetImageAt(model_object, i_col)
            if item_image != -1:
                item.SetImage(item_image)
            self.SetItem(item)

    def RefreshObject(self, model_object):
        """
        Refresh the display of the given model
        """
        idx = self.GetIndexOf(model_object)
        if idx != -1:
            index = self._map_model_index_to_list_index(idx)
            self.RefreshIndex(index, model_object)

    def RefreshObjects(self, objects_list):
        """
        Refresh all the objects in the given list
        """
        try:
            self.Freeze()
            for x in objects_list:
                self.RefreshObject(x)
        finally:
            self.Thaw()

    def RemoveObject(self, model_object):
        """
        Remove the given object from our collection of objects.
        """
        self.RemoveObjects([model_object])

    def RemoveObjects(self, model_objects):
        """
        Remove the given collections of objects from our collection of objects.
        """
        # Unlike AddObjects(), there is no clever way to do this -- we have to simply
        # remove the objects and rebuild the whole list. We can't just remove the rows
        # because every wxListItem holds the index of its matching model object. If we
        # remove the first model object, the index of every object will change.
        selection = self.GetSelectedObjects()

        # Use sets to quickly remove objects from self.model_objects
        # For large collections, this is MUCH faster.
        try:
            s1 = set(self.model_objects)
            s2 = set(model_objects)
            self.model_objects = list(s1 - s2)
        except TypeError:
            # Not every object can be hashed, so some model objects cannot be placed in sets.
            # For such objects, we have to resort to the slow method.
            for x in model_objects:
                self.model_objects.remove(x)

        self.RepopulateList()
        self.SelectObjects(selection)

    def _resize_space_filling_columns(self):
        """
        Change the width of space filling columns so that they fill the
        unoccupied width of the listview
        """
        # If the list isn't in report view or there are no space filling
        # columns, just return
        if not self.InReportView():
            return

        # Don't do anything if there are no space filling columns
        if True not in set(x.is_space_filling for x in self.columns):
            return

        # Calculate how much free space is available in the control
        total_fixed_width = sum(
            self.GetColumnWidth(i) for (
                i, x) in enumerate(
                self.columns) if not x.is_space_filling)

        free_space = max(0, self.GetClientSize()[0] - total_fixed_width)

        # Calculate the total number of slices the free space will be divided
        # into
        total_proportion = sum(
            x.free_space_proportion for x in self.columns if x.is_space_filling)

        # Space filling columns that would escape their boundary conditions
        # are treated as fixed size columns
        columns_to_resize = []
        for (i, col) in enumerate(self.columns):
            if col.is_space_filling:
                new_width = free_space * col.free_space_proportion / total_proportion
                bounded_width = col.CalcBoundedWidth(new_width)
                if new_width == bounded_width:
                    columns_to_resize.append((i, col))
                else:
                    free_space -= bounded_width
                    total_proportion -= col.free_space_proportion
                    if self.GetColumnWidth(i) != bounded_width:
                        self.SetColumnWidth(i, bounded_width)

        # Finally, give each remaining space filling column a proportion of the
        # free space
        for (i, col) in columns_to_resize:
            new_width = free_space * col.free_space_proportion / total_proportion
            bounded_width = col.CalcBoundedWidth(new_width)
            if self.GetColumnWidth(i) != bounded_width:
                self.SetColumnWidth(i, bounded_width)

    def SetCheckState(self, model_object, state):
        """
        Set the check state of the given model object.

        'state' can be True, False or None (which means undetermined)
        """
        if self.check_state_column is None:
            return None
        else:
            return self.check_state_column.SetCheckState(model_object, state)

    def SetColumnFixedWidth(self, col_index, width):
        """
        Make the given column to be fixed width
        """
        if 0 <= col_index < self.GetColumnCount():
            self.SetColumnWidth(col_index, width)
            self.columns[col_index].SetFixedWidth(width)

    def SetEmptyListMsg(self, msg):
        """
        When there are no objects in the list, show this message in the control
        """
        self.stEmptyListMsg.SetLabel(msg)

    def SetEmptyListMsgFont(self, font):
        """
        In what font should the empty list msg be rendered?
        """
        self.stEmptyListMsg.SetFont(font)

    def SetObjects(self, model_objects, preserve_selection=False):
        """
        Set the list of model_objects to be displayed by the control.
        """
        selection = []
        if preserve_selection:
            selection = self.GetSelectedObjects()

        if model_objects is None:
            self.model_objects = list()
        else:
            self.model_objects = model_objects[:]

        self.RepopulateList()

        if preserve_selection:
            self.SelectObjects(selection)

    # Synonym as per many wxWindows widgets
    SetValue = SetObjects

    def _build_inner_list(self):
        """
        Build the list that will actually populate the control
        """
        # This is normally just the list of model objects
        if self.filter:
            self.inner_list = self._handle_filter(self.model_objects)
        else:
            self.inner_list = self.model_objects

        # Our map isn't valid after doing this
        self.object_to_index_map = None

    def _handle_filter(self, model_objects):
        # fire a SortEvent that can be catched by a OLV-using developer
        # who Bind() to this event

        evt = BeginFilteringEvent()
        self.GetEventHandler().ProcessEvent(evt)

        if evt.IsVetoed():
            return self.model_objects

        filtered = self.filter(model_objects)

        evt = ListFilteredEvent(len(filtered), filtered)
        self.GetEventHandler().ProcessEvent(evt)

        return filtered

    def ToggleCheck(self, model_object):
        """
        Toggle the "checkedness" of the given model.

        Checked becomes unchecked; unchecked or undetermined becomes checked.
        """
        self.SetCheckState(model_object, not self.IsChecked(model_object))

    def Uncheck(self, model_object):
        """
        Mark the given model object as unchecked.
        """
        self.SetCheckState(model_object, False)

    def HideColumn(self, col_idx, hide=True):
        self.columns[col_idx].hidden = hide
        self.SetColumnShown(col_idx, not hide)

    def ShowColumn(self, col_idx, shown=True):
        self.columns[col_idx].hidden = not shown
        self.SetColumnShown(col_idx, shown)

    # </editor-fold>

    # --------------------------------------------------------------#000000#FFFFFF
    # <editor-fold desc="Accessing" >

    def GetCheckedObjects(self):
        """
        Return a collection of the model_objects that are checked in this control.
        """
        if self.check_state_column is None:
            return list()
        else:
            return [x for x in self.inner_list if self.IsChecked(x)]

    def GetCheckState(self, model_object):
        """
        Return the check state of the given model object.

        Returns a boolean or None (which means undetermined)
        """
        if self.check_state_column is None:
            return None
        else:
            return self.check_state_column.GetCheckState(model_object)

    def GetColumnDefn(self, col_idx):
        """
        Return the ColumnDefn of the given column.

        Returns a ColumnDefn or raises an IndexError.
        """
        return self.columns[col_idx]

    def GetColumnsDefn(self) -> List[ColumnDefn]:
        """
        Return the list of all ColumnDefn.
        """
        # TODO: return a copy of the ColumnDefn?
        return self.columns

    def GetFilter(self):
        """
        Return the filter that is currently operating on this control.
        """
        return self.filter

    def GetFilteredObjects(self):
        """
        Return the model objects that are actually displayed in the control.

        If no filter is in effect, this is the same as GetObjects().
        """
        return self.inner_list

    def GetFocusedRow(self):
        """
        Return the index of the row that has the focus. -1 means no focus
        """
        return self.GetNextItem(-1, ULC_NEXT_ALL, ULC_STATE_FOCUSED)

    def GetIndexOf(self, model_object):
        """
        Return the index of the given model_object in the list.

        This method works on the visible item in the control. If a filter
        is in place, not all model object given to SetObjects() are visible.
        """
        # Rebuild our index map if it has been invalidated. The TypeError
        # exceptions are for objects that cannot be hashed (like lists)
        if self.object_to_index_map is None:
            self.object_to_index_map = dict()
            for (i, x) in enumerate(self.inner_list):
                try:
                    self.object_to_index_map[x] = i
                except TypeError:
                    pass

        # Use our map to find the object (but fall back to simple search
        # for non-hashable objects)
        try:
            return self.object_to_index_map.get(model_object, -1)
        except TypeError:
            try:
                return self.inner_list.index(model_object)
            except ValueError:
                return -1

    def GetImageAt(self, model_object, column_index):
        """
        Return the index of the image that should be display at the given column of the given model_object
        """
        column = self.columns[column_index]

        # If the column is a checkbox column, return the image appropriate to the check
        # state
        if column.HasCheckState():
            name = {
                True: self.NAME_CHECKED_IMAGE,
                False: self.NAME_UNCHECKED_IMAGE,
                None: self.NAME_UNDETERMINED_IMAGE
            }.get(column.GetCheckState(model_object))
            return self.small_image_list.GetImageIndex(name)

        # Not a checkbox column, so just return the image
        image_index = column.GetImage(model_object)
        if isinstance(image_index, str):
            return self.small_image_list.GetImageIndex(image_index)
        else:
            return image_index

    def GetObjectAt(self, index):
        """
        Return the model object at the given row of the list.
        """
        # Because of sorting, index can't be used directly, which is
        # why we set the item data to be the real index
        return self.inner_list[self.GetItemData(index)]

    def __getitem__(self, index):
        """
        Synactic sugar over GetObjectAt()
        """
        return self.GetObjectAt(index)

    def GetObjects(self):
        """
        Return the model objects that are available to the control.

        If no filter is in effect, this is the same as GetFilteredObjects().
        """
        return self.model_objects

    def GetPrimaryColumn(self):
        """
        Return the primary column or None if there is no primary column.

        The primary column is the first column given by the user.
        This column is edited when F2 is pressed.
        """
        i = self.GetPrimaryColumnIndex()
        if i == -1:
            return None
        else:
            return self.columns[i]

    def GetPrimaryColumnIndex(self):
        """
        Return the index of the primary column. Returns -1 when there is no primary column.

        The primary column is the first column given by the user.
        This column is edited when F2 is pressed.
        """
        for (i, x) in enumerate(self.columns):
            if not x.is_internal:
                return i

        return -1

    def GetSelectedObject(self):
        """
        Return the selected model_object or None if nothing is selected or if more than one is selected.
        """
        model = None
        for (i, x) in enumerate(self.YieldSelectedObjects()):
            if i == 0:
                model = x
            else:
                model = None
                break
        return model

    def GetSelectedObjects(self):
        """
        Return a list of the selected model_objects
        """
        return list(self.YieldSelectedObjects())

    def GetSortColumn(self):
        """
        Return the column by which the rows of this control should be sorted
        """
        if self.sort_column_index < 0 or self.sort_column_index >= len(
                self.columns):
            return None
        else:
            return self.columns[self.sort_column_index]

    def GetStringValueAt(self, model_object, column_index):
        """
        Return a string representation of the value that should be display at the given column of the given model_object
        """
        column = self.columns[column_index]
        return column.GetStringValue(model_object)

    def GetValueAt(self, model_object, column_index):
        """
        Return the value that should be display at the given column of the given model_object
        """
        column = self.columns[column_index]
        return column.GetValue(model_object)

    def InReportView(self):
        """
        :return: Returns True if the control is currently using LC_REPORT style.
        :rtype: bool
        """
        return bool(self.GetAGWWindowStyleFlag() & ULC_REPORT)

    def IsCellEditing(self):
        """
        Is some cell currently being edited?
        """
        return self.cell_editor and self.cell_editor.IsShown()

    def IsChecked(self, model_object):
        """
        Return a boolean indicating if the given model_object is checked.
        """
        return self.GetCheckState(model_object)

    def IsObjectSelected(self, model_object):
        """
        Is the given model_object selected?
        """
        return model_object in self.GetSelectedObjects()

    def SetFilter(self, filter_callable):
        """
        Remember the filter that is currently operating on this control.
        Set this to None to clear the current filter.

        A filter is a object_getter that accepts one parameter: the original list
        of model objects. The filter chooses which of these model objects should
        be visible to the user, and returns a collection of only those objects.

        The Filter module has some useful standard filters.

        You must call RepopulateList() for changes to the filter to be visible.
        """
        self.filter = filter_callable

    def SetSortColumn(self, column, resort_now=False):
        """
        Set the column by which the rows should be sorted.

        'column' can be None (which makes the list be unsorted), a ColumnDefn,
        or the index of the column desired
        """
        if column is None:
            self.sort_column_index = -1
        elif isinstance(column, ColumnDefn):
            try:
                self.sort_column_index = self.columns.index(column)
            except ValueError:
                self.sort_column_index = -1
        else:
            self.sort_column_index = column
        if resort_now:
            self.SortBy(self.sort_column_index)
        else:
            self._update_column_sort_indicators()

    def YieldSelectedObjects(self):
        """
        Progressively yield the selected model_objects
        """
        i = self.GetNextItem(-1, ULC_NEXT_ALL, ULC_STATE_SELECTED)
        while i != -1:
            yield self.GetObjectAt(i)
            i = self.GetNextItem(i, ULC_NEXT_ALL, ULC_STATE_SELECTED)

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Calculating" >

    def HitTestSubItem(self, pt):
        """
        Return a tuple indicating which (item, subItem) the given pt (client coordinates) is over.

        :param pt: the mouse position

        :return: a tuple of values, representing the item hit, a hit flag and the sub item. The
         hit flag can be one of the following bits:

         =============================== ========= ================================
         HitTest Flag                    Hex Value Description
         =============================== ========= ================================
         ``ULC_HITTEST_ABOVE``                 0x1 Above the client area
         ``ULC_HITTEST_BELOW``                 0x2 Below the client area
         ``ULC_HITTEST_NOWHERE``               0x4 In the client area but below the last item
         ``ULC_HITTEST_ONITEM``              0x2a0 Anywhere on the item (text, icon, checkbox image)
         ``ULC_HITTEST_ONITEMICON``           0x20 On the bitmap associated with an item
         ``ULC_HITTEST_ONITEMLABEL``          0x80 On the label (string) associated with an item
         ``ULC_HITTEST_ONITEMSTATEICON``     0x200 On the state icon for a list view item that is in
                                                   a user-defined state
         ``ULC_HITTEST_TOLEFT``              0x400 To the left of the client area
         ``ULC_HITTEST_TORIGHT``             0x800 To the right of the client area
         ``ULC_HITTEST_ONITEMCHECK``        0x1000 On the item checkbox (if any)
         =============================== ========= ================================

        """

        (rowIndex, flags) = self.HitTest(pt)

        if rowIndex == wx.NOT_FOUND:
            return rowIndex, 0, -1

        # Did the point hit any item?
        if (flags & ULC_HITTEST_ONITEM) == 0:
            return -1, 0, -1

        # If it did hit an item and we are not in report mode, it must be the
        # primary cell
        if not self.InReportView():
            return rowIndex, ULC_HITTEST_ONITEM, 0

        # Find which subitem is hit
        right = 0
        scrolled_x = self.GetScrollPos(wx.HORIZONTAL) + pt.x
        for i in range(self.GetColumnCount()):
            left = right
            if not self.IsColumnShown(i):
                continue
            right += self.GetColumnWidth(i)
            if scrolled_x < right:
                if (scrolled_x - left) < self.small_image_list.GetSize(0)[0]:
                    flag = ULC_HITTEST_ONITEMICON
                else:
                    flag = ULC_HITTEST_ONITEMLABEL
                return rowIndex, flag, i

        return rowIndex, 0, -1

    # </editor-fold>

    # ----------------------------------------------------------------------
    # <editor-fold desc="Utilities" >

    @staticmethod
    def _is_printable(char):
        """
        Check if char is printable using unicodedata as string.isPrintable
        """
        cat = unicodedata.category(char)
        if cat[0] in ("L", "N"):
            return True
        else:
            return False

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Event handling" >

    def _handle_char(self, evt):
        if evt.GetKeyCode() == wx.WXK_F2 and not self.IsCellEditing():
            return self._possible_start_cell_edit(
                self.GetFocusedRow(),
                self.GetPrimaryColumnIndex())

        # We have to catch Return/Enter/Escape here since some types of controls
        # (e.g. ComboBox, UserControl) don't trigger key events that we can listen for.
        # Treat Return or Enter as committing the current edit operation unless the control
        # is a multiline text control, in which case we treat it as data
        if evt.GetKeyCode() in (
                wx.WXK_RETURN,
                wx.WXK_NUMPAD_ENTER) and self.IsCellEditing():
            if self.cell_editor and self.cell_editor.HasFlag(wx.TE_MULTILINE):
                return evt.Skip()
            else:
                return self.FinishCellEdit()

        # Treat Escape as cancel the current edit operation
        if evt.GetKeyCode() in (
                wx.WXK_ESCAPE,
                wx.WXK_CANCEL) and self.IsCellEditing():
            return self.CancelCellEdit()

        # Tab to the next editable column
        if evt.GetKeyCode() == wx.WXK_TAB and self.IsCellEditing():
            return self._handle_tab_key(evt.ShiftDown())

        # Space bar with a selection on a listview with checkboxes toggles the
        # checkboxes
        if (evt.GetKeyCode() == wx.WXK_SPACE and
                not self.IsCellEditing() and
                self.check_state_column is not None and
                self.GetSelectedItemCount() > 0):
            return self._toggle_check_box_for_selection()

        if not self.IsCellEditing():
            if self._handle_typing_event(evt):
                return

        if not self.IsCellEditing() and self.handle_standard_keys:
            # Copy selection on Ctrl-C
            # Why is Ctrl-C represented by 3?! Is this Windows only?
            if evt.GetKeyCode() == 3:
                self.CopySelectionToClipboard()
                return
            # Select All on Ctrl-A
            if evt.GetKeyCode() == 1:
                self.SelectAll()
                return

        evt.Skip()

    def _handle_typing_event(self, evt):
        """
        """
        if self.GetItemCount() == 0 or self.GetColumnCount() == 0:
            return False

        if evt.GetModifiers() != 0 and evt.GetModifiers() != wx.MOD_SHIFT:
            return False

        if evt.GetKeyCode() > wx.WXK_START:
            return False

        if evt.GetKeyCode() in (wx.WXK_BACK, wx.WXK_DELETE):
            self.search_prefix = ""
            return True

        # On which column are we going to compare values? If we should search on the
        # sorted column, and there is a sorted column and it is searchable, we use that
        # one, otherwise we fallback to the primary column
        if (
            self.typing_searches_sort_column
            and self.GetSortColumn()
            and self.GetSortColumn().is_searchable
        ):
            search_column = self.GetSortColumn()
        else:
            search_column = self.GetPrimaryColumn()

        uni_key = evt.UnicodeKey
        # on some versions of wxPython UnicodeKey returns the character
        # on others it is an integer
        if isinstance(uni_key, int):
            uni_char = chr(uni_key)
        else:
            uni_char = uni_key
        if not self._is_printable(uni_char):
            return False

        # On Linux, evt.GetTimestamp() isn't reliable so use time.time()
        # instead
        time_now = time.time()
        if (time_now - self.when_last_typing_event) > self.SEARCH_KEYSTROKE_DELAY:
            self.search_prefix = uni_char
        else:
            self.search_prefix += uni_char
        self.when_last_typing_event = time_now

        # self.__rows = 0
        self._find_by_typing(search_column, self.search_prefix)
        # print "Considered %d rows in %2f secs" % (self.__rows, time.time() -
        # time_now)

        return True

    def _find_by_typing(self, search_column, prefix):
        """
        Select the first row passed the currently focused row that has a string representation
        that begins with 'prefix' in the given column
        """
        start = max(self.GetFocusedRow(), 0)

        # If the user is starting a new search, we don't want to consider the
        # current row
        if len(prefix) == 1:
            start = (start + 1) % self.GetItemCount()

        # If we are searching on a sorted column, use a binary search
        if self._can_use_bisect(search_column):
            if self._find_by_bisect(
                    search_column,
                    prefix,
                    start,
                    self.GetItemCount()):
                return
            if self._find_by_bisect(search_column, prefix, 0, start):
                return
        else:
            # A binary search on a sorted column can handle any number of rows. A linear
            # search cannot. So we impose an arbitrary limit on the number of rows to
            # consider. Above that, we don't even try
            if self.GetItemCount() > self.MAX_ROWS_FOR_UNSORTED_SEARCH:
                self._select_and_focus(0)
                return

            # Do a linear, wrapping search to find the next match. To wrap, we consider
            # the rows in two partitions: start to the end of the collection, and then
            # from the beginning to the start position. Expressing this in other languages
            # is a pain, but it's elegant in Python. I just love Python :)
            for i in itertools.chain(range(start, self.GetItemCount()), range(0, start)):
                # self.__rows += 1
                model = self.GetObjectAt(i)
                if model is not None:
                    str_value = search_column.GetStringValue(model)
                    if str_value.lower().startswith(prefix):
                        self._select_and_focus(i)
                        return
        wx.Bell()

    def _can_use_bisect(self, search_column):
        """
        Return True if we can use binary search on the given column
        """
        # If the list isn't sorted or if it's sorted by some other column, we
        # can't
        if self.GetSortColumn() != search_column:
            return False

        # If the column doesn't knows whether it should or not, make a guess based on the
        # type of data in the column (strings and booleans are probably safe). We already
        # know that the list isn't empty.
        if search_column.use_binary_search is None:
            aspect = search_column.GetValue(self.GetObjectAt(0))
            search_column.use_binary_search = isinstance(
                aspect, (str, bool))

        return search_column.use_binary_search

    def _find_by_bisect(self, search_column, prefix, start, end):
        """
        Use a binary search to look for rows that match the given prefix between the rows given.

        If a match was found, select/focus/reveal that row and return True.
        """

        # If the sorting is ascending, we use less than to find the first match
        # If the sort is descending, we have to use greater-equal, and suffix the
        # search string to make sure we find the first match (without the suffix
        # we always find the last match)
        if self.sort_ascending:
            cmp_func = operator.lt
            search_for = prefix
        else:
            cmp_func = operator.ge
            search_for = prefix + "z"

        # Adapted from bisect std module
        lo = start
        hi = end
        while lo < hi:
            mid = (lo + hi) // 2
            str_value = search_column.GetStringValue(self.GetObjectAt(mid))
            if cmp_func(search_for, str_value.lower()):
                hi = mid
            else:
                lo = mid + 1

        if lo < start or lo >= end:
            return False

        str_value = search_column.GetStringValue(self.GetObjectAt(lo))
        if str_value.lower().startswith(prefix):
            self._select_and_focus(lo)
            return True

        return False

    def _select_and_focus(self, row_index):
        """
        Select and focus on the given row.
        """
        self.DeselectAll()
        self.Select(row_index)
        self.Focus(row_index)

    def _toggle_check_box_for_selection(self):
        """
        Toggles the checkedness of the selected model_objects.
        """
        selection = self.GetSelectedObjects()
        if not selection:
            return
        new_value = not self.IsChecked(selection[0])
        for x in selection:
            self.SetCheckState(x, new_value)
        self.RefreshObjects(selection)

    def _handle_column_begin_drag(self, evt):
        """
        Handle when the user begins to resize a column
        """
        self._possible_finish_cell_edit()
        col_index = evt.GetColumn()
        if 0 > col_index >= len(self.columns):
            evt.Skip()
        else:
            col = self.columns[col_index]
            if col.IsFixedWidth() or col.is_space_filling:
                evt.Veto()
            else:
                evt.Skip()

    def _handle_column_click(self, evt):
        """
        The user has clicked on a column title
        """
        evt.Skip()
        self._possible_finish_cell_edit()

        # Toggle the sort column on the second click
        if evt.GetColumn() == self.sort_column_index:
            self.sort_ascending = not self.sort_ascending
        else:
            self.sort_ascending = True

        self.SortBy(evt.GetColumn(), self.sort_ascending)

    @staticmethod
    def _handle_column_dragging(evt):
        """
        A column is being dragged
        """
        evt.Skip()

    def _handle_column_end_drag(self, evt):
        """
        The user has finished resizing a column. Make sure that it is not
        bigger than it should be, then resize any space filling columns.
        """
        col_index = evt.GetColumn()
        if 0 > col_index >= len(self.columns):
            evt.Skip()
        else:
            current_width = self.GetColumnWidth(col_index)
            col = self.columns[col_index]
            new_width = col.CalcBoundedWidth(current_width)
            if current_width != new_width:
                wx.CallAfter(self._set_column_width_and_resize, col_index, new_width)
            else:
                evt.Skip()
                wx.CallAfter(self._resize_space_filling_columns)

    def _set_column_width_and_resize(self, col_index, new_width):
        self.SetColumnWidth(col_index, new_width)
        self._resize_space_filling_columns()

    def _handle_left_down(self, evt):
        """
        Handle a left down on the ListView
        """
        evt.Skip()

        # Test for a mouse down on the image of the check box column
        if self.InReportView():
            (row, flags, subitem) = self.HitTestSubItem(evt.GetPosition())
        else:
            (row, flags) = self.HitTest(evt.GetPosition())
            subitem = 0

        if flags == ULC_HITTEST_ONITEMICON:
            self._handle_left_down_on_image(row, subitem)

    def _handle_left_down_on_image(self, row_index, sub_item_index):
        """
        Handle a left click on the image at the given cell
        """
        column = self.columns[sub_item_index]
        if not column.HasCheckState():
            return

        self._possible_finish_cell_edit()
        model_object = self.GetObjectAt(row_index)
        if model_object is not None:
            column.SetCheckState(
                model_object,
                not column.GetCheckState(model_object))
            self.RefreshIndex(row_index, model_object)

    def _handle_left_click_or_double_click(self, evt):
        """
        Handle a left click or left double click on the ListView
        """
        evt.Skip()

        # IF any modifiers are down, OR
        #    the listview isn't editable, OR
        #    we should edit on double click and this is a single click, OR
        #    we should edit on single click and this is a double click,
        # THEN we don't try to start a cell edit operation

        if evt.altDown or evt.controlDown or evt.shiftDown:
            return
        if self.cell_edit_mode == self.CELLEDIT_NONE:
            return
        if evt.LeftUp() and self.cell_edit_mode == self.CELLEDIT_DOUBLECLICK:
            return
        if evt.LeftDClick() and self.cell_edit_mode == self.CELLEDIT_SINGLECLICK:
            return

        # Which item did the user click?
        (rowIndex, flags, subItemIndex) = self.HitTestSubItem(evt.GetPosition())
        if (flags & ULC_HITTEST_ONITEM) == 0 or subItemIndex == -1:
            return

        # A single click on column 0 doesn't start an edit
        if subItemIndex == 0 and self.cell_edit_mode == self.CELLEDIT_SINGLECLICK:
            return

        self._possible_start_cell_edit(rowIndex, subItemIndex)

    def _handle_mouse_wheel(self, evt):
        """
        The user spun the mouse wheel
        """
        self._possible_finish_cell_edit()
        evt.Skip()

    def _handle_scroll(self, evt):
        """
        The ListView is being scrolled
        """
        self._possible_finish_cell_edit()
        evt.Skip()

    def _handle_size(self, evt):
        """
        The ListView is being resized
        """
        self._possible_finish_cell_edit()
        evt.Skip()
        self._resize_space_filling_columns()
        # Make sure our empty msg is reasonably positioned
        sz = self.GetClientSize()
        self.stEmptyListMsg.SetSize(
            0,
            round(sz.GetHeight() / 3),
            sz.GetWidth(),
            sz.GetHeight()
        )
        # self.stEmptyListMsg.Wrap(sz.GetWidth())

    def _handle_tab_key(self, is_shift_down):
        """
        Handle a Tab key during a cell edit operation
        """
        (rowBeingEdited, sub_item) = self.cell_being_edited

        # Prevent a nasty flicker when tabbing between fields where the selected rows
        # are restored at the end of one cell edit, and removed at the start of
        # the next
        shadow_selection = self.selection_before_cell_edit
        self.selection_before_cell_edit = []
        self.FinishCellEdit()

        # If we are in report view, move to the next (or previous) editable subitem,
        # wrapping at the edges
        if self.HasFlag(ULC_REPORT):
            column_count = self.GetColumnCount()
            for ignored in range(column_count - 1):
                if is_shift_down:
                    sub_item = (column_count + sub_item - 1) % column_count
                else:
                    sub_item = (sub_item + 1) % column_count
                if self.columns[sub_item].is_editable and self.GetColumnWidth(
                        sub_item) > 0:
                    self.StartCellEdit(rowBeingEdited, sub_item)
                    break

        self.selection_before_cell_edit = shadow_selection

    # </editor-fold>

    # --------------------------------------------------------------#000000#FFFFFF
    # <editor-fold desc="Sorting" >

    def EnableSorting(self):
        """
        Enable automatic sorting when the user clicks on a column title
        """
        self.Bind(wx.EVT_LIST_COL_CLICK, self._handle_column_click)

        # Install sort indicators if they don't already exist
        if self.small_image_list is None:
            self.SetImageLists()
        if (not self.small_image_list.HasName(self.NAME_DOWN_IMAGE) and
                self.small_image_list.GetSize(0) == (16, 16)):
            self.RegisterSortIndicators()

    def SortBy(self, new_column_index, ascending=True):
        """
        Sort the items by the given column
        """
        old_sort_column_index = self.sort_column_index
        self.sort_column_index = new_column_index
        self.sort_ascending = ascending

        # fire a SortEvent that can be catched by a OLV-using developer
        # who Bind() to this event
        evt = SortEvent(
            self,
            self.sort_column_index,
            self.sort_ascending,
            self.IsVirtual())
        self.GetEventHandler().ProcessEvent(evt)
        if evt.IsVetoed():
            return

        if not evt.wasHandled:
            self._sort_items_now()

        self._update_column_sort_indicators(
            self.sort_column_index,
            old_sort_column_index)

        # set the row background colour
        self._format_all_rows()

    def _sort_items_now(self):
        """
        Sort the actual items in the list now, according to the current column and order
        """
        sort_column = self.GetSortColumn()
        if not sort_column:
            return

        secondary_sort_column = None  # self.GetSecondarySortColumn()

        def _single_object_comparer(col: ColumnDefn, object1, object2):
            value1 = col.GetValue(object1)
            value2 = col.GetValue(object2)
            try:
                return locale.strcoll(value1.lower(), value2.lower())
            except AttributeError:
                return cmp(value1, value2)

        def _object_comparer(object1, object2):
            result = _single_object_comparer(sort_column, object1, object2)
            if secondary_sort_column and result == 0:
                # noinspection PyTypeChecker
                result = _single_object_comparer(
                    secondary_sort_column,
                    object1,
                    object2
                )
            return result

        self.SortListItemsBy(_object_comparer)

    def SortListItemsBy(self, cmp_func, ascending=None):
        """
        Sort the existing list items using the given comparison function.

        The comparison function must accept two model objects as parameters.

        The primary users of this method are handlers of the SORT event that want
        to sort the items by their own special function.
        """
        if ascending is None:
            ascending = self.sort_ascending

        def _sorter(key1, key2):
            cmp_val = cmp_func(self.inner_list[key1], self.inner_list[key2])
            if ascending:
                return cmp_val
            else:
                return -cmp_val

        self.SortItems(_sorter)

    def _sort_objects(self, model_objects=None, sort_column=None, secondary_sort_column=None):
        """
        Sort the given model_objects in place.

        This does not change the information shown in the control itself.
        """
        if model_objects is None:
            model_objects = self.model_objects
        if sort_column is None:
            sort_column = self.GetSortColumn()
        if secondary_sort_column == sort_column:
            secondary_sort_column = None

        # If we don't have a sort column, we can't sort -- duhh
        if sort_column is None:
            return

        # Let the world have a chance to sort the model objects
        evt = SortEvent(
            self,
            self.sort_column_index,
            self.sort_ascending,
            True)
        self.GetEventHandler().ProcessEvent(evt)
        if evt.IsVetoed() or evt.wasHandled:
            return

        # When sorting large groups, this is called a lot. Make it efficent.
        # It is more efficient (by about 30%) to try to call lower() and catch the
        # exception than it is to test for the class
        def _get_sort_value(x):
            primary = sort_column.GetValue(x)
            try:
                primary = primary.lower()
            except AttributeError:
                pass
            if secondary_sort_column:
                secondary = secondary_sort_column.GetValue(x)
                try:
                    secondary = secondary.lower()
                except AttributeError:
                    pass
                return primary, secondary
            else:
                return primary

        model_objects.sort(key=_get_sort_value, reverse=(not self.sort_ascending))

        # Sorting invalidates our object map
        self.object_to_index_map = None

    def _update_column_sort_indicators(self, sort_column_index=None, old_sort_column_index=-1):
        """
        Change the column that is showing a sort indicator
        """
        if sort_column_index is None:
            sort_column_index = self.sort_column_index
        # Remove the sort indicator from the old sort column
        if old_sort_column_index >= 0:
            header_image = self.columns[old_sort_column_index].header_image
            if isinstance(header_image, str) and self.small_image_list is not None:
                header_image = self.small_image_list.GetImageIndex(header_image)
            self.SetColumnImage(old_sort_column_index, header_image)

        if sort_column_index >= 0 and self.small_image_list is not None:
            if self.sort_ascending:
                image_index = self.small_image_list.GetImageIndex(self.NAME_UP_IMAGE)
            else:
                image_index = self.small_image_list.GetImageIndex(self.NAME_DOWN_IMAGE)

            if image_index != -1:
                self.SetColumnImage(sort_column_index, image_index)

    # </editor-fold>

    # --------------------------------------------------------------#000000#FFFFFF
    # <editor-fold desc="Selecting" >

    def SelectAll(self):
        """
        Selected all rows in the control
        """
        # -1 indicates 'all items'
        self.SetItemState(-1, ULC_STATE_SELECTED, ULC_STATE_SELECTED)

    def DeselectAll(self):
        """
        De-selected all rows in the control
        """
        # -1 indicates 'all items'
        self.SetItemState(-1, 0, ULC_STATE_SELECTED)

    def SelectObject(self, model_object, deselect_others=True, ensure_visible=False):
        """
        Select the given model_object. If deselect_others is True, all other rows will be deselected
        """
        i = self.GetIndexOf(model_object)
        if i == -1:
            return

        if deselect_others:
            self.DeselectAll()

        real_index = self._map_model_index_to_list_index(i)
        self.SetItemState(real_index, ULC_STATE_SELECTED, ULC_STATE_SELECTED)

        if ensure_visible:
            self.EnsureVisible(real_index)

    def SelectObjects(self, model_objects, deselect_others=True):
        """
        Select all of the given model_objects. If deselect_others is True, all other rows will be deselected
        """
        if deselect_others:
            self.DeselectAll()

        for x in model_objects:
            self.SelectObject(x, False)

    def _map_model_index_to_list_index(self, model_index):
        """
        Return the index in the list where the given model index lives
        """
        return self.FindItemData(-1, model_index)

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Cell editing" >

    def _possible_start_cell_edit(self, row_index, sub_item_index):
        """
        Start an edit operation on the given cell after performing some sanity checks
        """
        if 0 > row_index >= self.GetItemCount():
            return

        if 0 > sub_item_index >= self.GetColumnCount():
            return

        if self.cell_edit_mode == self.CELLEDIT_NONE:
            return

        if not self.columns[sub_item_index].is_editable:
            return

        if self.GetObjectAt(row_index) is None:
            return

        self.StartCellEdit(row_index, sub_item_index)

    def _possible_finish_cell_edit(self):
        """
        If a cell is being edited, finish and commit an edit operation on the given cell.
        """
        if self.IsCellEditing():
            self.FinishCellEdit()

    def _possible_cancel_cell_edit(self):
        """
        If a cell is being edited, cancel the edit operation.
        """
        if self.IsCellEditing():
            self.CancelCellEdit()

    def StartCellEdit(self, row_index, sub_item_index):
        """
        Begin an edit operation on the given cell.
        """

        # Collect the information we need for the StartingEditEvent
        model_object = self.GetObjectAt(row_index)
        cell_value = self.GetValueAt(model_object, sub_item_index)

        # Make sure the user can see where the editor is going to be. If the bounds are
        # null, this means we needed to scroll horizontally but were unable (this can only
        # happen on non-Windows platforms). In that case we can't let the edit happen
        # since the user won't be able to see the cell
        cell_bounds = self.EnsureCellVisible(row_index, sub_item_index)
        if cell_bounds is None:
            wx.Bell()
            return

        # Give the world the chance to veto the edit, or to change its
        # characteristics
        default_editor = self._make_default_cell_editor(
            row_index,
            sub_item_index,
            cell_value
        )
        evt = CellEditStartingEvent(
            self,
            row_index,
            sub_item_index,
            model_object,
            cell_value,
            cell_bounds,
            default_editor
        )
        self.GetEventHandler().ProcessEvent(evt)
        if evt.IsVetoed():
            default_editor.Destroy()
            return

        # Remember that we are editing something (and make sure we can see it)
        self.selection_before_cell_edit = self.GetSelectedObjects()
        self.DeselectAll()
        self.cell_editor = evt.newEditor or evt.editor
        self.cell_being_edited = (row_index, sub_item_index)

        # If we aren't using the default editor, destroy it
        if self.cell_editor != default_editor:
            default_editor.Destroy()

        # If the event handler hasn't already configured the editor, do it now.
        if evt.shouldConfigureEditor:
            self.cell_editor.SetFocus()
            self.cell_editor.SetValue(evt.cellValue)
            self._configure_cell_editor(
                self.cell_editor,
                evt.cellBounds,
                row_index,
            )

        # Let the world know the cell editing has started
        evt = CellEditStartedEvent(
            self,
            row_index,
            sub_item_index,
            model_object,
            cell_value,
            cell_bounds,
            default_editor
        )
        self.GetEventHandler().ProcessEvent(evt)

        self.cell_editor.Show()
        self.cell_editor.Raise()

    def _configure_cell_editor(self, editor, bounds, row_index):
        """
        Perform the normal configuration on the cell editor.
        """
        editor.SetSize(*bounds)

        colour = self.GetItemBackgroundColour(row_index)
        if colour.IsOk():
            editor.SetBackgroundColour(colour)
        else:
            editor.SetBackgroundColour(self.GetBackgroundColour())

        colour = self.GetItemTextColour(row_index)
        if colour.IsOk():
            editor.SetForegroundColour(colour)
        else:
            editor.SetForegroundColour(self.GetTextColour())

        font = self.GetItemFont(row_index)
        if font.IsOk():
            editor.SetFont(font)
        else:
            editor.SetFont(self.GetFont())

        if hasattr(self.cell_editor, "SelectAll"):
            self.cell_editor.SelectAll()

        editor.Bind(wx.EVT_CHAR, self._editor_on_char)
        editor.Bind(wx.EVT_COMMAND_ENTER, self._editor_on_char)
        editor.Bind(wx.EVT_KILL_FOCUS, self._editor_kill_focus)

    def _make_default_cell_editor(self, row_index, sub_item_index, value):
        """
        Return an editor that can edit the value of the given cell.
        """

        # The column could have editor creation function registered.
        # Otherwise, we have to guess the editor from the type of the value.
        # If the given cell actually holds None, we can't decide what editor to use.
        # So we try to find any non-null value in the same column.
        # If all else fails, we use a string editor.
        creator_function = self.columns[sub_item_index].cell_editor_creator
        if creator_function is None:
            value = value or self._calc_non_null_value(sub_item_index)
            creator_function = CellEditorRegistry().GetCreatorFunction(
                value)
            if creator_function is None:
                creator_function = CellEditorRegistry().GetCreatorFunction(
                    "")
        return creator_function(self, row_index, sub_item_index)

    def _calc_non_null_value(self, col_index, max_rows=1000):
        """
        Return the first non-null value in the given column, processing
        at most max_rows rows
        """
        column = self.columns[col_index]
        for i in range(min(self.GetItemCount(), max_rows)):
            model = self.GetObjectAt(i)
            if model is not None:
                value = column.GetValue(model)
                if value is not None:
                    return value
        return None

    def _editor_on_char(self, evt):
        """
        A character has been pressed in a cell editor
        """
        self._handle_char(evt)

    def _editor_kill_focus(self, evt):
        evt.Skip()

        # Some control trigger FocusLost events even when they still have focus
        focus_window = wx.Window.FindFocus()
        # if focus_window is not None and self.cell_editor != focus_window:
        if self.cell_editor != focus_window:
            self._possible_finish_cell_edit()

    def FinishCellEdit(self):
        """
        Finish and commit an edit operation on the given cell.
        """
        (rowIndex, subItemIndex) = self.cell_being_edited

        # Give the world the chance to veto the edit, or to change its
        # characteristics
        row_model = self.GetObjectAt(rowIndex)
        evt = CellEditFinishingEvent(
            self,
            rowIndex,
            subItemIndex,
            row_model,
            self.cell_editor.GetValue(),
            self.cell_editor,
            False
        )
        self.GetEventHandler().ProcessEvent(evt)
        if not evt.IsVetoed() and evt.cellValue is not None:
            self.columns[subItemIndex].SetValue(row_model, evt.cellValue)
            self.RefreshIndex(rowIndex, row_model)

        evt = CellEditFinishedEvent(
            self,
            rowIndex,
            subItemIndex,
            row_model,
            False
        )
        self.GetEventHandler().ProcessEvent(evt)

        self._cleanup_cell_edit()

    def CancelCellEdit(self):
        """
        Cancel an edit operation on the given cell.
        """
        # Tell the world that the user cancelled the edit
        (row_index, sub_item_index) = self.cell_being_edited
        row_model = self.GetObjectAt(row_index)
        evt = CellEditFinishingEvent(
            self, row_index, sub_item_index,
            row_model,
            self.cell_editor.GetValue(),
            self.cell_editor,
            True
        )
        self.GetEventHandler().ProcessEvent(evt)

        evt = CellEditFinishedEvent(
            self,
            row_index,
            sub_item_index,
            row_model,
            True
        )
        self.GetEventHandler().ProcessEvent(evt)

        self._cleanup_cell_edit()

    def _cleanup_cell_edit(self):
        """
        Cleanup after finishing a cell edit operation
        """
        self.SelectObjects(self.selection_before_cell_edit)
        if self.cell_editor:
            self.cell_editor.Hide()
            self.cell_editor = None
        self.cell_being_edited = None
        self.SetFocus()

    # </editor-fold>
