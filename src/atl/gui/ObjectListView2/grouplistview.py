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


from typing import Any

import wx
import wx.lib.agw.ultimatelistctrl as ulc

from .abstractlistview import FastObjectListView
from .columndefn import ColumnDefn
from .objectlistview import ObjectListView
from .olvevent import ExpandedCollapsedEvent
from .olvevent import ExpandingCollapsingEvent
from .olvevent import GroupCreationEvent
from .olvevent import SortGroupsEvent


# noinspection PyPep8Naming
class ListGroup(object):

    """
    A ListGroup is a partition of model objects that can be presented
    under a collapsible heading in a GroupListView.
    """

    def __init__(self, key, title, is_expanded=True):
        self.key = key
        self.title = title

        self.isExpanded = is_expanded
        self.modelObjects = list()

    def Add(self, model):
        """
        Add the given model to those that belong to this group.
        """
        self.modelObjects.append(model)


# noinspection PyPep8Naming
class GroupListView(FastObjectListView):

    """
    An ObjectListView that allows model objects to be organised into collapsable groups.

    GroupListView only work in report view.

    The appearance of the group headers are controlled by the 'groupFont', 'groupTextColour',
    and 'groupBackgroundColour' public variables.

    The images used for expanded and collapsed groups can be controlled by changing
    the images name 'ObjectListView.NAME_EXPANDED_IMAGE' and 'ObjectListView.NAME_COLLAPSED_IMAGE'
    respectfully. Like this::

        self.AddNamedImages(ObjectListView.NAME_EXPANDED_IMAGE, myOtherImage1)
        self.AddNamedImages(ObjectListView.NAME_COLLAPSED_IMAGE, myOtherImage2)

    Public variables:

    * putBlankLineBetweenGroups
        When this is True (the default), the list will be built so there is a blank
        line between groups.

    """

    # -------------------------------------------------------------------------
    # <editor-fold desc="Creation" >

    def __init__(self, *args, **kwargs):
        """
        Create a GroupListView.

        Parameters:

        * show_item_counts

            If this is True (the default) Group title will include the count of the items
            that are within that group.

        * useExpansionColumn

            If this is True (the default), the expansion/contraction icon will have its
            own column at position 0. If this is false, the expand/contract icon will be
            in the first user specified column. This must be set before SetColumns() is called.
            If it is changed, SetColumns() must be called again.
        """
        self.groups = list()
        self.showGroups = True
        self.putBlankLineBetweenGroups = True
        self.alwaysGroupByColumnIndex = -1
        self.useExpansionColumn = kwargs.pop("useExpansionColumn", True)
        self.showItemCounts = kwargs.pop("show_item_counts", True)
        super().__init__(*args, **kwargs)

        # Setup default group characteristics
        font = self.GetFont()
        self.groupFont = wx.FFont(
            font.GetPointSize(),
            font.GetFamily(),
            wx.FONTFLAG_BOLD,
            font.GetFaceName())
        self.groupTextColour = wx.Colour(33, 33, 33, 255)
        self.groupBackgroundColour = wx.Colour(159, 185, 250, 249)

        self._initialize_images()

    def _initialize_images(self):
        """
        Initialize the images used to indicate expanded/collapsed state of groups.
        """
        def _make_bitmap(state, bmp_size):
            bitmap = wx.Bitmap(bmp_size, bmp_size)
            dc = wx.MemoryDC(bitmap)
            dc.SetBackground(wx.Brush(self.groupBackgroundColour))
            dc.Clear()
            (x, y) = (0, 0)
            # The image under Linux is smaller and needs to be offset somewhat
            # to look reasonable
            if wx.Platform == "__WXGTK__":
                (x, y) = (4, 4)
            wx.RendererNative.Get().DrawTreeItemButton(
                self, dc, (x, y, bmp_size, bmp_size),
                state)
            dc.SelectObject(wx.NullBitmap)
            return bitmap

        # If there isn't a small image list, make one
        if self.small_image_list is None:
            self.SetImageLists()

        size = self.small_image_list.GetSize()[0]
        self.AddNamedImages(
            self.NAME_EXPANDED_IMAGE,
            _make_bitmap(wx.CONTROL_EXPANDED, size)
        )
        self.AddNamedImages(
            self.NAME_COLLAPSED_IMAGE,
            _make_bitmap(0, size)
        )

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Accessing" >

    def GetShowGroups(self):
        """
        Return whether or not this control is showing groups of objects or a straight list
        """
        return self.showGroups

    def SetShowGroups(self, show_groups=True):
        """
        Set whether or not this control is showing groups of objects or a straight list
        """
        if show_groups == self.showGroups:
            return

        self.showGroups = show_groups
        if not len(self.columns):
            return

        if show_groups:
            self.SetColumns(self.columns, False)
        else:
            if self.useExpansionColumn:
                self.SetColumns(self.columns[1:], False)

        self.SetObjects(self.model_objects)

    def GetShowItemCounts(self):
        """
        Return whether or not the number of items in a groups should be included in the title
        """
        return self.showItemCounts

    def SetShowItemCounts(self, show_item_counts=True):
        """
        Set whether or not the number of items in a groups should be included in the title
        """
        if show_item_counts != self.showItemCounts:
            self.showItemCounts = show_item_counts
            self._build_group_titles(self.groups, self.GetGroupByColumn())
            self._set_groups(self.groups)

    def GetGroupByColumn(self):
        """
        Return the column by which the rows should be grouped
        """
        if self.alwaysGroupByColumnIndex >= 0:
            return self.GetAlwaysGroupByColumn()
        elif self.GetSortColumn() is None:
            return self.GetPrimaryColumn()
        else:
            return self.GetSortColumn()

    def GetAlwaysGroupByColumn(self):
        """
        Get the column by which the rows should be always be grouped.
        """
        try:
            return self.columns[self.alwaysGroupByColumnIndex]
        except IndexError:
            return None

    def SetAlwaysGroupByColumn(self, column):
        """
        Set the column by which the rows should be always be grouped.

        'column' can be None (which clears the setting), a ColumnDefn,
        or the index of the column desired
        """
        if column is None:
            self.alwaysGroupByColumnIndex = -1
        elif isinstance(column, ColumnDefn):
            try:
                self.alwaysGroupByColumnIndex = self.columns.index(column)
            except ValueError:
                self.alwaysGroupByColumnIndex = -1
        else:
            self.alwaysGroupByColumnIndex = column

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Commands" >

    def AddObjects(self, model_objects):
        """
        Add the given collections of objects to our collection of objects.
        """
        self.groups = None
        super().AddObjects(model_objects)

    def CreateCheckStateColumn(self, column_index=0):
        """
        Create a fixed width column at the given index to show the checkedness
        of objects in this list.
        """
        # If the control is configured to have a separate expansion column,
        # the check state column has to come after that
        if self.useExpansionColumn and column_index == 0:
            column_index = 1
        super().CreateCheckStateColumn(column_index)

    def RemoveObjects(self, model_objects):
        """
        Remove the given collections of objects from our collection of objects.
        """
        self.groups = None
        super().RemoveObjects(model_objects)

    def SetColumns(self, columns, repopulate=True):
        """
        Set the columns for this control.
        """
        new_columns = columns[:]
        # Insert the column used for expansion and contraction (if one isn't
        # already there)
        if self.showGroups and self.useExpansionColumn and len(new_columns) > 0:
            if not isinstance(new_columns[0], ColumnDefn) or not new_columns[0].is_internal:
                new_columns.insert(0, ColumnDefn("", fixed_width=24, is_editable=False))
                new_columns[0].is_internal = True

        super().SetColumns(new_columns, repopulate)

    def SetGroups(self, groups):
        """
        Present the collection of ListGroups in this control.

        Calling this automatically put the control into ShowGroup mode
        """
        self.model_objects = list()
        self.SetShowGroups(True)
        self._set_groups(groups)

    def SetObjects(self, model_objects, preserve_selection=False):
        """
        Set the list of model_objects to be displayed by the control.
        """
        # Force our groups to be rebuilt, if we are supposd to be showing them
        if self.showGroups:
            self.groups = None
        else:
            self.groups = list()
        super().SetObjects(model_objects, preserve_selection)

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Building" >

    def _set_groups(self, groups):
        """
        Present the collection of ListGroups in this control.
        """
        self.groups = groups
        self.RepopulateList()

    def RebuildGroups(self):
        """
        Completely rebuild our groups from our current list of model objects.

        Only use this if SetObjects() has been called. If you have specifically created
        your groups and called SetGroups(), do not use this method.
        """
        groups = self._build_groups()
        self.SortGroups(groups)
        self._set_groups(groups)

    def _build_groups(self, model_objects=None):
        """
        Partition the given list of objects into ListGroups depending on the given groupBy column.

        Returns the created collection of ListGroups
        """
        if model_objects is None:
            model_objects = self.model_objects
        if self.filter:
            model_objects = self._handle_filter(model_objects)

        grouping_column = self.GetGroupByColumn()

        group_map = {}
        for model in model_objects:
            key = grouping_column.GetGroupKey(model)
            group = group_map.get(key)
            if group is None:
                group_map[key] = group = ListGroup(
                    key,
                    grouping_column.GetGroupKeyAsString(key))
            group.Add(model)

        groups = group_map.values()

        if self.GetShowItemCounts():
            self._build_group_titles(groups, grouping_column)

        # Let the world know that we are creating the given groups
        evt = GroupCreationEvent(self, groups)
        self.GetEventHandler().ProcessEvent(evt)

        return evt.groups

    def _build_group_titles(self, groups, grouping_column):
        """
        Rebuild the titles of the given groups
        """
        for x in groups:
            x.title = grouping_column.GetGroupTitle(x, self.GetShowItemCounts())

    def _build_inner_list(self):
        """
        Build the list that will be used to populate the ListCtrl.

        This internal list is an amalgum of model objects, ListGroups
        and None (which are blank rows).
        """
        self.objectToIndexMap = None
        if not self.showGroups:
            return super()._build_inner_list()

        if not self.model_objects:
            self.groups = list()
            self.innerList = list()
            return

        if self.groups is None:
            self.groups = self._build_groups()
            self.SortGroups()

        self.innerList = list()
        for grp in self.groups:
            if len(self.innerList) and self.putBlankLineBetweenGroups:
                self.innerList.append(None)
            self.innerList.append(grp)
            if grp.isExpanded:
                self.innerList.extend(grp.modelObjects)

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Virtual list callbacks" >
    # These are called a lot! Keep them efficient

    def OnGetItemText(self, item_idx, col_idx):
        """
        Return the text that should be shown at the given cell
        """
        model_object = self.innerList[item_idx]

        if model_object is None:
            return ""

        if isinstance(model_object, ListGroup):
            if self.GetPrimaryColumnIndex() == col_idx:
                return model_object.title
            else:
                return ""

        return self.GetStringValueAt(model_object, col_idx)

    def OnGetItemImage(self, item_idx):
        """
        Return the image index that should be shown on the primary column of the given item
        """
        # I don't think this method is ever called. Maybe in non-details views.
        model_object = self.innerList[item_idx]

        if model_object is None:
            return -1

        if isinstance(model_object, ListGroup):
            if model_object.isExpanded:
                image_key = self.NAME_EXPANDED_IMAGE
            else:
                image_key = self.NAME_COLLAPSED_IMAGE
            return self.small_image_list.GetImageIndex(image_key)

        return self.GetImageAt(model_object, 0)

    def OnGetItemColumnImage(self, item_idx, col_idx):
        """
        Return the image index at should be shown at the given cell
        """
        model_object = self.innerList[item_idx]

        if model_object is None:
            return -1

        if isinstance(model_object, ListGroup):
            if col_idx == 0:
                if model_object.isExpanded:
                    image_key = self.NAME_EXPANDED_IMAGE
                else:
                    image_key = self.NAME_COLLAPSED_IMAGE
                return self.small_image_list.GetImageIndex(image_key)
            else:
                return -1

        return self.GetImageAt(model_object, col_idx)

    def OnGetItemAttr(self, item_idx):
        """
        Return the display attributes that should be used for the given row
        """
        self.listItemAttr = ulc.UltimateListItemAttr()

        model_object = self.innerList[item_idx]

        if model_object is None:
            return self.listItemAttr

        if isinstance(model_object, ListGroup):
            # We have to keep a reference to the ListItemAttr or the garbage collector
            # will clear it up immeditately, before the ListCtrl has time to
            # process it.
            if self.groupFont is not None:
                self.listItemAttr.SetFont(self.groupFont)
            if self.groupTextColour is not None:
                self.listItemAttr.SetTextColour(self.groupTextColour)
            if self.groupBackgroundColour is not None:
                self.listItemAttr.SetBackgroundColour(
                    self.groupBackgroundColour)
            return self.listItemAttr

        return super().OnGetItemAttr(item_idx)

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Commands" >

    def ToggleExpansion(self, group):
        """
        Toggle the expanded/collapsed state of the given group and redisplay the list
        """
        self._do_expand_collapse([group], not group.isExpanded)

    def Expand(self, group):
        """
        Expand the given group and redisplay the list
        """
        self._do_expand_collapse([group], True)

    def Collapse(self, group):
        """
        Collapse the given group and redisplay the list
        """
        self._do_expand_collapse([group], False)

    def ExpandAll(self, groups=None):
        """
        Expand the given groups (or all groups) and redisplay the list
        """
        if groups is None:
            groups = self.groups
        self._do_expand_collapse(groups, True)

    def CollapseAll(self, groups=None):
        """
        Collapse the given groups (or all groups) and redisplay the list
        """
        if groups is None:
            groups = self.groups
        self._do_expand_collapse(groups, False)

    def _do_expand_collapse(self, groups, is_expanding):
        """
        Do the real work of expanding/collapsing the given groups
        """
        # Cull groups that aren't going to change
        groups = [x for x in groups if x.isExpanded != is_expanding]
        if not groups:
            return

        # Let the world know that the given groups are about to be
        # expanded/collapsed
        evt = ExpandingCollapsingEvent(self, groups, is_expanding)
        self.GetEventHandler().ProcessEvent(evt)
        if evt.IsVetoed():
            return

        # Expand/contract the groups, then put those changes into effect
        for x in evt.groups:
            x.isExpanded = is_expanding
        self._build_inner_list()
        self.SetItemCount(len(self.innerList))

        # Refresh eveything from the first group down
        i = min([self.GetIndexOf(x) for x in evt.groups])
        self.RefreshItems(i, len(self.innerList) - 1)

        # Let the world know that the given groups have been expanded/collapsed
        evt = ExpandedCollapsedEvent(self, evt.groups, is_expanding)
        self.GetEventHandler().ProcessEvent(evt)

    def Reveal(self, model_object):
        """
        Ensure that the given model_object is visible, expanding the group it belongs to,
        if necessary
        """
        # If it is already there, just make sure it is visible
        i = self.GetIndexOf(model_object)
        if i != -1:
            self.EnsureVisible(i)
            return True

        # Find which group (if any) the object belongs to, and
        # expand it and then try to reveal it again
        for group in self.groups:
            if not group.isExpanded and model_object in group.modelObjects:
                self.Expand(group)
                return self.Reveal(model_object)

        return False

    def SelectAll(self):
        """
        Selected all model objects in the control.

        In a GroupListView, this does not select blank lines or groups
        """
        self.SetItemState(-1, ulc.ULC_STATE_SELECTED, ulc.ULC_STATE_SELECTED)

        for (i, x) in enumerate(self.innerList):
            if x is None or isinstance(x, ListGroup):
                self.SetItemState(i, 0, ulc.ULC_STATE_SELECTED)

    # With the current implemetation, these are synonyms
    SelectGroup = ObjectListView.SelectObject
    SelectGroups = ObjectListView.SelectObjects

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Accessing" >

    def FindGroupFor(self, model_object):
        """
        Return the group that contains the given object or None if the given
        object is not found
        """
        for group in self.groups:
            if model_object in group.modelObjects:
                return group
        return None

    def GetSelectedGroups(self):
        """
        Return a list of the groups that are selected
        """
        selected_groups = list()
        i = self.GetNextItem(-1, ulc.ULC_NEXT_ALL, ulc.ULC_STATE_SELECTED)
        while i != -1:
            model = self.innerList[i]
            if isinstance(model, ListGroup):
                selected_groups.append(model)
            i = self.GetNextItem(i, ulc.ULC_NEXT_ALL, ulc.ULC_STATE_SELECTED)
        return selected_groups

    def GetFilteredObjects(self):
        """
        Return the model objects that are actually displayed in the control.
        """
        objects = list()
        for x in self.groups:
            objects.extend(x.modelObjects)
        return objects

    def GetObjectAt(self, index) -> Any:
        """
        Return the model object at the given row of the list.

        With GroupListView, this method can return None, since the given
        index may be a blank row or a group header. These do not have
        corresponding model objects.
        """
        try:
            model = self.innerList[index]
            if isinstance(model, ListGroup):
                model = None
        except IndexError:
            model = None

        return model

    def YieldSelectedObjects(self):
        """
        Progressively yield the selected model_objects.

        Only return model objects, not blank lines or ListGroups
        """
        i = self.GetNextItem(-1, ulc.ULC_NEXT_ALL, ulc.ULC_STATE_SELECTED)
        while i != -1:
            model = self.GetObjectAt(i)
            if model is not None:
                yield model
            i = self.GetNextItem(i, ulc.ULC_NEXT_ALL, ulc.ULC_STATE_SELECTED)

    def _can_use_bisect(self, search_column):
        """
        Return True if we can use binary search on the given column.

        A GroupListView can never use binary search since its rows aren't sorted.
        """
        return not self.showGroups

    def _get_values_as_multi_list(self, objects):
        """
        Return a list of lists of the string of the aspects of the given objects
        """
        cols = self.columns[
            self.GetPrimaryColumnIndex():]  # We don't want to copy the expand icon columns
        objects = [
            x for x in objects if x is not None and not isinstance(
                x,
                ListGroup)]
        return [[column.GetStringValue(x) for column in cols] for x in objects]

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Event handlers" >

    def _handle_char(self, evt):

        if not self.IsCellEditing() and self.handle_standard_keys:
            if evt.GetKeyCode() == wx.WXK_LEFT:
                self.CollapseAll(self.GetSelectedGroups())
                return
            if evt.GetKeyCode() == wx.WXK_RIGHT:
                self.ExpandAll(self.GetSelectedGroups())
                return

        super()._handle_char(evt)

    def _handle_column_click(self, evt):
        """
        The user has clicked on a column title
        """

        # If they click on a new column, we have to rebuild our groups
        if evt.GetColumn() != self.sort_column_index:
            self.groups = None

        super()._handle_column_click(evt)

    def _handle_left_down_on_image(self, row_index, sub_item_index):
        """
        Handle a left click on the image at the given cell
        """
        self._possible_finish_cell_edit()

        list_object = self.innerList[row_index]
        if sub_item_index == 0 and isinstance(list_object, ListGroup):
            self.ToggleExpansion(list_object)
        else:
            super()._handle_left_down_on_image(row_index, sub_item_index)

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Sorting" >

    def SortGroups(self, groups=None, ascending=None):
        """
        Sort the given collection of groups in the given direction (defaults to ascending).

        The model objects within each group will be sorted as well
        """
        if groups is None:
            groups = self.groups
        if ascending is None:
            ascending = self.sort_ascending

        # If the groups are locked, we sort by the sort column, otherwise by the grouping column.
        # The primary column is always used as a secondary sort key.
        if self.GetAlwaysGroupByColumn():
            sort_col = self.GetSortColumn()
        else:
            sort_col = self.GetGroupByColumn()

        # Let the world have a change to sort the items
        evt = SortGroupsEvent(self, groups, sort_col, ascending)
        self.GetEventHandler().ProcessEvent(evt)
        if evt.wasHandled:
            return

        # Sorting event wasn't handled, so we do the default sorting
        def _get_lower_case_key(group):
            try:
                return group.key.lower()
            except AttributeError:
                return group.key

        groups = sorted(groups, key=_get_lower_case_key, reverse=(not ascending))
        # update self.groups which is used e.g. in _set_groups
        self.groups = groups

        # Sort the model objects within each group.
        for x in groups:
            self._sort_objects(x.modelObjects, sort_col, self.GetPrimaryColumn())

    def _sort_items_now(self):
        """
        Sort the items by our current settings.

        GroupListViews don't sort the items directly. We have to sort the groups
        and then rebuild the list.
        """
        if not self.showGroups:
            return super()._sort_items_now()

        if self.groups is None:
            self.groups = self._build_groups()
        self.SortGroups(self.groups)
        self._set_groups(self.groups)

    # def _format_all_rows(self):
    #    """
    #    GroupListViews don't need this method.
    #    """
    #    pass

    # </editor-fold>
