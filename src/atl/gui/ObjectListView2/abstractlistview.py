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


import wx
from wx.lib.agw.ultimatelistctrl import ULC_VIRTUAL, ULC_REPORT, UltimateListItemAttr, UltimateListCtrl

from .objectlistview import ObjectListView


# noinspection PyPep8Naming
class AbstractVirtualObjectListView(ObjectListView):

    """
    This class holds the behaviour that is common to all virtual lists.

    A virtual list must be given an "object getter", which is a object_getter that accepts the
    index of the model object required and returns the model. This can be set via the
    SetObjectGetter() method, or passed into the constructor as the "getter" parameter.

    Due to the vagarities of virtual lists, rowFormatters must operate in a slightly
    different manner for virtual lists. Instead of being passed a ListItem, rowFormatters
    are passed a ListItemAttr instance. This supports the same formatting methods as a
    ListItem -- SetBackgroundColour(), SetTextColour(), SetFont() -- but no other ListItem
    methods. Obviously, being a virtual list, the row_formatter cannot call any SetItem*
    method on the ListView itself.

    """

    def __init__(self, *args, **kwargs):
        self.lastGetObjectIndex = -1
        self.lastGetObject = None
        self.objectGetter = None
        self.listItemAttr = None
        # self.cacheHit = 0
        # self.cacheMiss = 0

        self.SetObjectGetter(kwargs.pop("getter", None))

        # We have to set the item count after the list has been created
        if "count" in kwargs:
            wx.CallAfter(self.SetItemCount, kwargs.pop("count"))

        # Virtual lists have to be in report format
        kwargs["style"] = kwargs.get("style", 0) | ULC_REPORT | ULC_VIRTUAL

        super().__init__(*args, **kwargs)

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Commands" >

    def ClearAll(self):
        """
        Remove all items and columns
        """
        super().ClearAll()
        self.lastGetObjectIndex = -1
        # Should this call SetItemCount()?

    def DeleteAllItems(self):
        """
        Remove all items
        """
        UltimateListCtrl.DeleteAllItems(self)
        self.lastGetObjectIndex = -1
        # Should this call SetItemCount()?

    def RefreshIndex(self, index, model_object):
        """
        Refresh the item at the given index with data associated with the given model_object
        """
        self.lastGetObjectIndex = -1
        self.RefreshItem(index)

    def RefreshObject(self, model_object):
        """
        Refresh the display of the given model_object
        """
        # We only have a hammer so everything looks like a nail
        self.RefreshObjects([model_object])

    def RefreshObjects(self, a_list=None):
        """
        Refresh all the objects in the given list
        """
        # We can only refresh everything
        self.lastGetObjectIndex = -1
        self.RefreshItems(0, max(0, self.GetItemCount() - 1))
        # self.Refresh()

    def RepopulateList(self):
        """
        Completely rebuild the contents of the list control
        """
        # Virtual lists never need to rebuild -- they simply redraw
        self.RefreshObjects()

    def SetItemCount(self, count):
        """
        Change the number of items visible in the list
        """
        UltimateListCtrl.SetItemCount(self, count)
        self.stEmptyListMsg.Show(count == 0)
        self.lastGetObjectIndex = -1

    def SetObjectGetter(self, object_getter):
        """
        Remember the callback that will be used to fetch the objects being displayed in
        this list
        """
        self.objectGetter = object_getter

    def _format_all_rows(self):
        """
        Set up the required formatting on all rows
        """
        # This is handled within OnGetItemAttr()
        pass

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Virtual list callbacks" >
    # These are called a lot! Keep them efficient

    def OnGetItemText(self, item_idx, col_idx):
        """
        Return the text that should be shown at the given cell
        """
        return self.GetStringValueAt(self.GetObjectAt(item_idx), col_idx)

    def OnGetItemImage(self, item_idx):
        """
        Return the image index that should be shown on the primary column of the given item
        """
        return self.GetImageAt(self.GetObjectAt(item_idx), 0)

    # noinspection PyMethodOverriding
    def OnGetItemColumnImage(self, item_idx, col_idx):
        """
        Return the image index that should be shown at the given cell
        """
        return self.GetImageAt(self.GetObjectAt(item_idx), col_idx)

    def OnGetItemAttr(self, item_idx):
        """
        Return the display attributes that should be used for the given row
        """
        if not self.use_alternate_back_colors and self.row_formatter is None:
            return None

        # We have to keep a reference to the ListItemAttr or the garbage collector
        # will clear it up immeditately, before the ListCtrl has time to
        # process it.
        self.listItemAttr = UltimateListItemAttr()
        self._format_one_item(
            self.listItemAttr,
            item_idx,
            self.GetObjectAt(item_idx)
        )

        return self.listItemAttr

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Accessing" >

    def GetObjectAt(self, index):
        """
        Return the model model_object at the given row of the list.

        This method is called a lot! Keep it as efficient as possible.
        """

        # For reasons of performance, it may even be worthwhile removing this test and
        # ensure/assume that objectGetter is never None
        # if self.objectGetter is None:
        #     return None

        # if index == self.lastGetObjectIndex:
        #    self.cacheHit += 1
        # else:
        #    self.cacheMiss += 1
        # print "hit: %d / miss: %d" % (self.cacheHit, self.cacheMiss)

        # Cache the last result (the hit rate is normally good: 5-10 hits to 1
        # miss)
        if index != self.lastGetObjectIndex:
            self.lastGetObjectIndex = index
            self.lastGetObject = self.objectGetter(index)

        return self.lastGetObject

    # </editor-fold>


class VirtualObjectListView(AbstractVirtualObjectListView):

    """
    A virtual object list displays various aspects of an unlimited numbers of objects in a
    multi-column list control.

    By default, a VirtualObjectListView cannot sort its rows when the user click on a header.
    If you have a back store that can sort the data represented in the virtual list, you
    can listen for the EVT_SORT events, and then order your model objects accordingly.

    Due to the vagarities of virtual lists, rowFormatters must operate in a slightly
    different manner for virtual lists. Instead of being passed a ListItem, rowFormatters
    are passed a ListItemAttr instance. This supports the same formatting methods as a
    ListItem -- SetBackgroundColour(), SetTextColour(), SetFont() -- but no other ListItem
    methods. Obviously, being a virtual list, the row_formatter cannot call any SetItem*
    method on the ListView itself.

    """

    def __init__(self, *args, **kwargs):

        # By default, virtual lists aren't sortable
        if "sortable" not in kwargs:
            kwargs["sortable"] = False

        super().__init__(*args, **kwargs)

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Commands" >

    def AddObjects(self, model_objects):
        """
        Add the given collections of objects to our collection of objects.

        This cannot work for virtual lists since the source of model objects is not
        under the control of the VirtualObjectListView.
        """
        pass

    def RemoveObjects(self, model_objects):
        """
        Remove the given collections of objects from our collection of objects.

        This cannot work for virtual lists since the source of model objects is not
        under the control of the VirtualObjectListView.
        """
        pass

    # noinspection PyMethodOverriding
    def SelectObject(self, model_object, deselect_others=True):
        """
        Select the given model_object. If deselect_others is True, all other objects will be deselected

        This doesn't work for virtual lists, since the virtual list has no way
        of knowing where 'model_object' is within the list.
        """
        pass

    def SelectObjects(self, model_objects, deselect_others=True):
        """
        Select all of the given model_objects. If deselect_others is True, all other model_objects will be deselected

        This doesn't work for virtual lists, since the virtual list has no way
        of knowing where any of the model_objects are within the list.
        """
        pass

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Sorting" >

    def _sort_items_now(self):
        """
        Sort the items by our current settings.

        VirtualObjectListView can't sort anything by themselves, so this is a no-op.
        """
        pass

    # </editor-fold>


class FastObjectListView(AbstractVirtualObjectListView):

    """
    A fast object list view is a nice compromise between the functionality of an ObjectListView
    and the speed of a VirtualObjectListView.

    This class codes around the limitations of a virtual list. Specifically, it allows
    sorting and selection by object.
    """

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        self.SetObjectGetter(lambda index: self.inner_list[index])

    # -------------------------------------------------------------------------
    # <editor-fold desc="Commands" >

    def AddObjects(self, model_objects):
        """
        Add the given collections of objects to our collection of objects.
        """
        self.model_objects.extend(model_objects)
        # We don't want to call RepopulateList() here since that makes the whole
        # control redraw, which flickers slightly, which I *really* hate! So we
        # most of the work of RepopulateList() but only redraw from the first
        # added object down.
        self._sort_objects()
        self._build_inner_list()
        self.SetItemCount(len(self.inner_list))

        # Find where the first added object appears and make that and everything
        # after it redraw
        first = self.GetItemCount()
        for x in model_objects:
            # Because of filtering the added objects may not be in the list
            idx = self.GetIndexOf(x)
            if idx != -1:
                first = min(first, idx)
                if first == 0:
                    break

        if first < self.GetItemCount():
            self.RefreshItems(first, self.GetItemCount() - 1)

    def RepopulateList(self):
        """
        Completely rebuild the contents of the list control
        """
        self.lastGetObjectIndex = -1
        self.Freeze()
        try:
            self._sort_objects()
            self._build_inner_list()
            UltimateListCtrl.DeleteAllItems(self)
            self.SetItemCount(len(self.inner_list))
            self.RefreshObjects()

            # Auto-resize once all the data has been added
            self.AutoSizeColumns()
        finally:
            self.Thaw()

    def RefreshObjects(self, a_list=None):
        """
        Refresh all the objects in the given list
        """
        self.lastGetObjectIndex = -1
        # If no list is given, refresh everything
        if a_list:
            for x in a_list:
                idx = self.GetIndexOf(x)
                if idx != -1:
                    self.RefreshItem(idx)
        else:
            if self.GetItemCount():
                # only do this if list has items
                self.RefreshItems(0, self.GetItemCount() - 1)

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Accessing" >

    def _map_model_index_to_list_index(self, model_index):
        """
        Return the index in the list where the given model index lives
        """

        # In a FastListView, the model index is the same as the list index
        return model_index

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Sorting" >

    def _sort_items_now(self):
        """
        Sort the items by our current settings.

        FastObjectListView don't sort the items, they sort the model objects themselves.
        """
        selection = self.GetSelectedObjects()
        self._sort_objects()

        self.SelectObjects(selection)
        self.RefreshObjects()

    # </editor-fold>
