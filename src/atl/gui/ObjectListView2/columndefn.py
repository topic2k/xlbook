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


import datetime
import time

import wx
import wx.lib.agw.ultimatelistctrl as ulc

from .celleditor import MakeAutoCompleteComboBox
from .celleditor import MakeAutoCompleteTextBox
from .olvevent import ItemCheckedEvent


# noinspection PyPep8Naming
class ColumnDefn(object):

    """
    A ColumnDefn controls how one column of information is sourced and formatted.

    Much of the intelligence and ease of use of an ObjectListView comes from the column
    definitions. It is worthwhile gaining an understanding of the capabilities of this class.

    Public Attributes (alphabetically):

    * align
        How will the title and the cells of the this column be aligned. Possible
        values: 'left', 'centre', 'right'

    * cell_editor_creator
        This is a object_getter that will be invoked to create an editor for value in this
        column. The object_getter should accept three parameters: the object_list_view starting
        the edit, the row_index and the sub_item_index. It should create and return a Control
        that is capable of editing the value.

        If this is None, a cell editor will be chosen based on the type of objects in this
        column (See CellEditor.EditorRegistry).

    * free_space_proportion
        If the column is space filling, this attribute controls what proportion of the
        space should be given to this column. By default, all spacing filling column share
        the free space equally. By changing this attribute, a column can be given a larger
        proportion of the space.

    * group_key_converter
        The group_key_converter converts a group key into the string that can be presented
        to the user. This string will be used as part of the title for the group.

        Its behaviour is the same as "string_converter."

    * group_key_getter
        When this column is used to group the model objects, what group_key_getter extracts
        the value from each model that will be used to partition the model objects into
        groups.

        Its behaviour is the same as "value_getter."

        If this is None, the value returned by value_getter will be used.

    * group_title_single_item
        When a group is created that contains a single item, and the GroupListView
        has "show_item_counts" turned on, this string will be used to create the title
        of the group. The string should contain two placeholder: %(title)s and %(count)d.
        Example: "%(title)s [only %(count)d song]"

    * group_title_plural_items
        When a group is created that contains 0 items or >1 items, and the GroupListView
        has "show_item_counts" turned on, this string will be used to create the title
        of the group. The string should contain two placeholder: %(title)s and %(count)d.
        Example: "%(title)s [%(count)d songs]"

    * header_image
        The index or name of the image that will be shown against the column header.
        Remember, a column header can only show one image at a time, so if the column
        is the sort column, it will show the sort indicator -- not this header_image.

    * image_getter
        A string, object_getter or integer that is used to get a index of the image to be
        shown in a cell.

        Strings and object_getter are used as for the `value_getter` attribute.

        Integers are treated as constants (that is, all rows will have the same
        image).

    * is_editable
        Can the user edit cell values in this column? Default is True

    * is_searchable
        If this column is the sort column, when the user types into the ObjectListView,
        will a match be looked for using values from this column? If this is False,
        values from column 0 will be used.
        Default is True.

    * is_space_filling
        Is this column a space filler? Space filling columns resize to occupy free
        space within the listview. As the listview is expanded, space filling columns
        expand as well. Conversely, as the control shrinks these columns shrink too.

        Space filling columns can disappear (i.e. have a width of 0) if the control
        becomes too small. You can set `minimum_width` to prevent them from
        disappearing.

    * maximum_width
        An integer indicate the number of pixels above which this column will not resize.
        Default is -1, which means there is no limit.

    * minimum_width
        An integer indicate the number of pixels below which this column will not resize.
        Default is -1, which means there is no limit.

    * use_binary_search
        If is_searchable and use_binary_search are both True, the ObjectListView will use a
        binary search algorithm to locate a match. If use_binary_search is False, a simple
        linear search will be done.

        The binary search can quickly search large numbers of rows (10,000,000 in about 25
        comparisons), which makes them ideal for virtual lists. However, there are two
        constraints:

            - the ObjectListView must be sorted by this column

            - sorting by string representation must give the same ordering as sorting
              by the aspect itself.

        The second constraint is necessary because the user types characters expecting
        them to match the string representation of the data. The binary search will make
        its decisions using the string representation, but the rows ordered
        by aspect value. This will only work if sorting by string representation
        would give the same ordering as sorting by the aspect value.

        In general, binary searches work with strings, YYYY-MM-DD dates, and booleans.
        They do not work with numerics or other date formats.

        If either of these constrains are not true, you must set
        use_binary_search to False and be content with linear searches. Otherwise, the
        searching will not work correctly.

    * string_converter
        A string or a object_getter that will used to convert a cells value into a presentation
        string.

        If it is a callble, it will be called with the value for the cell and must return
        a string.

        If it is a string, it will be used as a format string with the % operator, e.g.
        "self.string_converter % value." For dates and times, the string_converter will be
        passed as the first parameter to the strftime() method on the date/time.

    * title
        A string that will be used as the title of the column in the listview

    * value_getter
        A string, object_getter or integer that is used to get the value to be displayed in
        a cell. See _munge() for details on how this attribute is used.

        A object_getter is simply called and the result is the value for the cell.

        The string can be the name of a method to be invoked, the name of an attribute
        to be fetched, or (for dictionary like objects) an index into the dictionary.

        An integer can only be used for list-like objects and is used as an index into
        the list.

    * value_setter
        A string, object_getter or integer that is used to write an edited value back into the
        model object.

        A object_getter is called with the model object and the new value. Example::

            myCol.value_setter(model_object, newValue)

        An integer can only be used if the model object is a mutable sequence. The integer
        is used as an index into the list. Example::

            model_object[myCol.value_setter] = newValue

        The string can be:

        * the name of a method to be invoked, in which case the method should accept the
          new value as its parameter. Example::

            method = getattr(model_object, myCol.value_setter)
            method(newValue)

        * the name of an attribute to be updated. This attribute will not be created: it
          must already exist. Example::

            setattr(model_object, myCol.value_setter, newValue)

        * for dictionary like model objects, an index into the dictionary. Example::

            model_object[myCol.value_setter] = newValue

    * use_initial_letter_for_group_key
        When this is true and the group key for a row is a string, only the first letter of
        the string will be considered as the group key. This is often useful for grouping
        row when the column contains a name.

    * width
        How many pixels wide will the column be? -1 means auto size to contents. For a list with
        thousands of items, autosize can be noticably slower than specifically setting the size.


    The `title`, `align` and `width` attributes are only references when the column definition is given to the
    ObjectListView via the `SetColumns()` or `AddColumnDefn()` methods. The other attributes are referenced
    intermittently -- changing them will change the behaviour of the `ObjectListView`.

    Without a string converter, None will be converted to an empty string. Install a string converter ('%s'
    will suffice) if you want to see the 'None' instead.

    BUG: Double-clicking on a divider (under Windows) can resize a column beyond its minimum and maximum widths.
    """

    def __init__(
            self,
            title="title",
            align="left",
            width=-1,
            value_getter=None,
            image_getter=None,
            string_converter=None,
            value_setter=None,
            is_editable=True,
            fixed_width=None,
            minimum_width=-1,
            maximum_width=-1,
            is_space_filling=False,
            cell_editor_creator=None,
            auto_complete_cell_editor=False,
            auto_complete_combo_box_cell_editor=False,
            check_state_getter=None,
            check_state_setter=None,
            is_searchable=True,
            use_binary_search=None,
            header_image=-1,
            group_key_getter=None,
            group_key_converter=None,
            use_initial_letter_for_group_key=False,
            group_title_single_item=None,
            group_title_plural_items=None,
            font=None,
            hidden=False,
            name=None
    ):
        """
        Create a new ColumnDefn using the given attributes.

        The attributes behave as described in the class documentation, except for:

        * fixed_width
            An integer which indicates that this column has the given width and is not resizable.
            Useful for column that always display fixed with data (e.g. a single icon). Setting this
            parameter overrides the width, minimum_width and maximum_width parameters.

        * auto_complete_cell_editor
            If this is True, the column will use an autocomplete TextCtrl when
            values of this column are edited. This overrules the cell_editor_creator parameter.

        * auto_complete_combo_box_cell_editor
            If this is True, the column will use an autocomplete ComboBox when
            values of this column are edited. This overrules the cell_editor_creator parameter.
        """
        self.list_column_index = -1
        self.title = title
        self.align = align
        self.value_getter = value_getter
        self.image_getter = image_getter
        self.string_converter = string_converter
        self.value_setter = value_setter
        self.is_space_filling = is_space_filling
        self.cell_editor_creator = cell_editor_creator
        self.free_space_proportion = 1
        self.is_editable = is_editable
        self.is_searchable = is_searchable
        self.use_binary_search = use_binary_search
        self.header_image = header_image
        self.group_key_getter = group_key_getter
        self.group_key_converter = group_key_converter
        self.use_initial_letter_for_group_key = use_initial_letter_for_group_key
        self.group_title_single_item = group_title_single_item or "%(title)s (%(count)d item)"
        self.group_title_plural_items = group_title_plural_items or "%(title)s (%(count)d items)"
        self.font = font
        self.hidden = hidden
        self.name = name or title
        # was this column created internally by ObjectListView?
        self.is_internal = False
        self._event_handler = None

        self.minimum_width = minimum_width
        self.maximum_width = maximum_width
        self.width = self.CalcBoundedWidth(width)

        if fixed_width is not None:
            self.SetFixedWidth(fixed_width)

        if auto_complete_cell_editor:
            self.cell_editor_creator = lambda olv, row, col: MakeAutoCompleteTextBox(
                olv, col)

        if auto_complete_combo_box_cell_editor:
            self.cell_editor_creator = lambda olv, row, col: MakeAutoCompleteComboBox(
                olv, col)

        self.check_state_getter = check_state_getter
        self.check_state_setter = check_state_setter

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Column properties" >

    def GetAlignment(self):
        """
        Return the alignment that this column uses
        """
        alignment = {
            "l": ulc.ULC_FORMAT_LEFT,
            "c": ulc.ULC_FORMAT_CENTRE,
            "r": ulc.ULC_FORMAT_RIGHT
        }.get(self.align[:1], ulc.ULC_FORMAT_LEFT)

        return alignment

    def GetAlignmentForText(self):
        """
        Return the alignment of this column in a form that can be used as
        a style flag on a text control
        """
        return {
            "l": wx.TE_LEFT,
            "c": wx.TE_CENTRE,
            "r": wx.TE_RIGHT,
        }.get(self.align[:1], wx.TE_LEFT)

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Value accessing" >

    def GetValue(self, model_object):
        """
        Return the value for this column from the given model_object
        """
        return self._munge(model_object, self.value_getter)

    def GetStringValue(self, model_object):
        """
        Return a string representation of the value for this column from the given model_object
        """
        value = self.GetValue(model_object)
        return self._string_to_value(value, self.string_converter)

    def _string_to_value(self, value, converter):
        """
        Convert the given value to a string, using the given converter
        """
        try:
            return converter(value)
        except TypeError:
            pass

        if converter and isinstance(
            value,
            (datetime.datetime,
             datetime.date,
             datetime.time)):
            return value.strftime(self.string_converter)
        elif isinstance(value, time.struct_time):
            return time.strftime(converter, value)
        elif converter and isinstance(value, wx.DateTime):
            return value.Format(self.string_converter)
        elif not converter and value is None:
            # By default, None is changed to an empty string.
            return ""

        fmt = converter or "%s"
        try:
            # Prevent crash if an empty string is passed to a numeric formatter
            if isinstance(value, str) and not value and "%" in fmt and any(x in fmt for x in "diouxXeEfFgG"):
                return ""
            return fmt % value
        except TypeError:
            print(self.title)
            print(self.value_getter),
            print(value)
            print(fmt)
            raise

    def GetGroupKey(self, model_object):
        """
        Return the group key for this column from the given model_object
        """
        if self.group_key_getter is None:
            key = self.GetValue(model_object)
        else:
            key = self._munge(model_object, self.group_key_getter)
        if self.use_initial_letter_for_group_key:
            try:
                return key[:1].upper()
            except TypeError:
                return key
        else:
            return key

    def GetGroupKeyAsString(self, group_key):
        """
        Return the given group key as a human readable string
        """
        # If there is no group key getter, we must have the normal aspect value. So if
        # there isn't a special key converter, use the normal aspect to string
        # converter.
        if self.group_key_getter is None and self.group_key_converter is None:
            return self._string_to_value(group_key, self.string_converter)
        else:
            return self._string_to_value(group_key, self.group_key_converter)

    def GetGroupTitle(self, group, use_item_count):
        """
        Return a title of the group
        """
        title = self.GetGroupKeyAsString(group.key)
        if use_item_count:
            object_count = len(group.modelObjects)
            if object_count == 1:
                fmt = self.group_title_single_item
            else:
                fmt = self.group_title_plural_items
            title = fmt % {"title": title, "count": object_count}
        return title

    def GetImage(self, model_object):
        """
        Return the image index for this column from the given model_object. -1 means no image.
        """
        if self.image_getter is None:
            return -1

        if isinstance(self.image_getter, int):
            return self.image_getter

        idx = self._munge(model_object, self.image_getter)
        if idx is None:
            return -1
        else:
            return idx

    def SetValue(self, model_object, value):
        """
        Set this columns aspect of the given model_object to have the given value.
        """
        if self.value_setter is None:
            return self._set_value_using_munger(
                model_object,
                value,
                self.value_getter,
                False)
        else:
            return self._set_value_using_munger(
                model_object,
                value,
                self.value_setter,
                True)

    @staticmethod
    def _set_value_using_munger(
            model_object,
            value,
            munger,
            should_invoke_callable):
        """
        Look for ways to update model_object with value using munger. If munger finds a
        object_getter, it will be called if should_invoke_callable == True.
        """
        # If there isn't a munger, we can't do anything
        if munger is None:
            return

        # Is munger a function?
        if callable(munger):
            if should_invoke_callable:
                munger(model_object, value)
            return

        # Try indexed access for dictionary or list like objects
        try:
            model_object[munger] = value
            return
        except (IndexError, KeyError, TypeError):
            pass

        # Is munger the name of some slot in the model_object?
        try:
            attr = getattr(model_object, munger)
        except TypeError:
            return
        except AttributeError:
            return

        # Is munger the name of a method?
        if callable(attr):
            if should_invoke_callable:
                attr(value)
            return

        # If we get to here, it seems that munger is the name of an attribute or
        # property on model_object. Try to set, realising that many things could
        # still go wrong.
        try:
            setattr(model_object, munger, value)
        except AttributeError:
            pass

    @staticmethod
    def _munge(model_object, munger):
        """
        Wrest some value from the given model_object using the munger.
        With a description like that, you know this method is going to be obscure :-)

        'munger' can be:

        1) a object_getter.
           This method will return the result of executing 'munger' with 'model_object' as its parameter.

        2) the name of an attribute of the model_object.
           If that attribute is object_getter, this method will return the result of executing that attribute.
           Otherwise, this method will return the value of that attribute.

        3) an index (string or integer) onto the model_object.
           This allows dictionary-like objects and list-like objects to be used directly.
        """
        if munger is None:
            return None

        # THINK: The following code treats an instance variable with the value of None
        # as if it doesn't exist. Is that best?

        # Try attribute access
        try:
            attr = getattr(model_object, munger, None)
            if attr is not None:
                try:
                    return attr()
                except TypeError:
                    return attr
        except TypeError:
            # Happens when munger is not a string
            pass

        # Use the object_getter directly, if possible.
        # In accordance with Guido's rules for Python 3, we just call it and catch the
        # exception
        try:
            return munger(model_object)
        except TypeError:
            pass

        # Try dictionary-like indexing
        try:
            return model_object[munger]
        except (IndexError, KeyError, TypeError):
            pass

        return ''

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Width management" >

    def CalcBoundedWidth(self, width):
        """
        Calculate the given width bounded by the (optional) minimum and maximum column widths
        """

        # Values of < 0 have special meanings, so just return them
        if width < 0:
            return width

        if self.maximum_width >= 0:
            width = min(self.maximum_width, width)
        return max(self.minimum_width, width)

    def IsFixedWidth(self):
        """
        Is this column fixed width?
        """
        return self.minimum_width != -1 and \
            self.maximum_width != -1 and \
            (self.minimum_width >= self.maximum_width)

    def SetFixedWidth(self, width):
        """
        Make this column fixed width
        """
        self.width = self.minimum_width = self.maximum_width = width

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Check state" >

    def HasCheckState(self):
        """
        Return if this column is showing a check box?
        """
        return self.check_state_getter is not None

    def GetCheckState(self, model_object):
        """
        Return the check state of the given model object
        """
        if self.check_state_getter is None:
            return None
        else:
            return self._munge(model_object, self.check_state_getter)

    def SetCheckState(self, model_object, state):
        """
        Set the check state of the given model object
        """
        # Let the world know the check state
        evt = ItemCheckedEvent(self, model_object, state)
        # Is there a shorter way to get at the EventHandler?
        if self._event_handler:
            wx.CallAfter(self._event_handler.ProcessEvent, evt)
        else:
            wx.CallAfter(wx.GetApp().GetTopWindow().GetEventHandler().ProcessEvent, evt)

        if self.check_state_setter is None:
            return self._set_value_using_munger(
                model_object,
                state,
                self.check_state_getter,
                False)
        else:
            return self._set_value_using_munger(
                model_object,
                state,
                self.check_state_setter,
                True)

        # </editor-fold>
