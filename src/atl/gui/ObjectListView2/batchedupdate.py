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


import time

import wx


# noinspection PyPep8Naming
class BatchedUpdate(object):

    """
    This class is an *Adapter* around an ``ObjectListView`` which ensure that the list is updated, at most,
    once every *N* seconds.

    Usage::

        self.olv2 = BatchedUpdate(self.olv, 3)
        # Now use olv2 in place of olv, and the list will only be updated at most once
        # every 3 second, no many how many calls are made to it.

    This is useful for a certain class of problem where model objects are update frequently -- more
    frequently than you wish to update the control. A backup program may be able to backup several
    files a second, but does not wish to update the list ctrl that often. A packet sniffer will
    receive hundreds of packets per second, but should not try to update the list ctrl for each
    packet. A batched update adapter solves situations like these in a trivial manner.

    This class only intercepts the following messages:
        * ``AddObject()``, ``AddObjects()``
        * ``RefreshObject()``, ``RefreshObjects()``
        * ``RemoveObject()``, ``RemoveObjects()``
        * ``RepopulateList()``
        * ``SetObjects()``

    All other message are passed directly to the ``ObjectListView`` and are thus unbatched. This means
    that sorting and changes to columns are unbatched and will take effect immediately.

    You need to be a little careful when using batched updates. There are at least two things
    you need to avoid, or at least be careful about:

    1) Don't mix batched and unbatched updates. If you go behind the back of the batched update
       wrapper and make direct changes to the underlying control, you will probably get bitten by
       difficult-to-reproduce bugs. For example::

            self.olvBatched.SetObjects(objects) # Batched update
            self.olvBatched.objectlistView.AddObject(aModel) # unbatched update

       This will almost certainly not do what you expect, or at best, will only sometimes do
       what you want.

    2) You cannot assume that objects will immediately appear in the list and
       thus be available for further operations. For example::

            self.olv.AddObject(aModel)
            self.olv.Check(aModel)

       If *self.olv* is a batched update adapter, this code *may* not work since the
       ``AddObject()`` might not have yet taken effect, so the ``Check()`` will not find
       *aModel* in the control. Worse, it may work most of the time and fail only occassionally.

       If you need to be able to do further processing on objects just added, it would be better
       not to use a batched adapter.

    """

    # For SetObjects(), None and empty list are both possible valid values so we need a
    # non-valid value that indicates that SetObjects() has not been called
    NOT_SET = -1

    def __init__(self, object_list_view, update_period=0):
        self.objectListView = object_list_view  # Must not be None
        self.updatePeriod = update_period

        self.objectListView.Bind(wx.EVT_IDLE, self._handle_idle)

        self.newModelObjects = BatchedUpdate.NOT_SET
        self.objectsToAdd = list()
        self.objectsToRefresh = list()
        self.objectsToRemove = list()
        self.freezeUntil = 0

    def __getattr__(self, name):
        """
        Forward any unknown references to the original object_list_view.

        This is what allows us to pretend to be an ObjectListView.
        """
        return getattr(self.objectListView, name)

    def RepopulateList(self):
        """
        Remember the given model objects so that they can be displayed when the next update cycle occurs
        """
        if self.freezeUntil < time.clock():
            self.objectListView.RepopulateList()
            self.freezeUntil = time.clock() + self.updatePeriod
            return

        self.newModelObjects = self.objectListView.modelObjects
        self.objectsToRefresh = list()

        # Unlike SetObjects(), refreshing the list does NOT invalidate the
        # objects to be added/removed

    def SetObjects(self, model_objects):
        """
        Remember the given model objects so that they can be displayed when the next update cycle occurs
        """
        if self.freezeUntil < time.clock():
            self.objectListView.SetObjects(model_objects)
            self.freezeUntil = time.clock() + self.updatePeriod
            return

        self.newModelObjects = model_objects
        # Explicitly setting the objects to be shown renders void any previous
        # Add/Refresh/Remove commands
        self.objectsToAdd = list()
        self.objectsToRefresh = list()
        self.objectsToRemove = list()

    def AddObject(self, model_object):
        """
        Add the given object to our collection of objects.

        The object will appear at its sorted location, or at the end of the list if
        the list is unsorted
        """
        self.AddObjects([model_object])

    def AddObjects(self, model_objects):
        """
        Remember the given model objects so that they can be added when the next update cycle occurs
        """
        if self.freezeUntil < time.clock():
            self.objectListView.AddObjects(model_objects)
            self.freezeUntil = time.clock() + self.updatePeriod
            return

        # TODO: We should check that none of the model objects is already in
        # the list
        self.objectsToAdd.extend(model_objects)

        # Since we are adding these objects, we must no longer remove them
        if self.objectsToRemove:
            for x in model_objects:
                self.objectsToRemove.remove(x)

    def RefreshObject(self, model_object):
        """
        Refresh the display of the given model
        """
        self.RefreshObjects([model_object])

    def RefreshObjects(self, model_objects):
        """
        Refresh the information displayed about the given model objects
        """
        if self.freezeUntil < time.clock():
            self.objectListView.RefreshObjects(model_objects)
            self.freezeUntil = time.clock() + self.updatePeriod
            return

        self.objectsToRefresh.extend(model_objects)

    def RemoveObject(self, model_object):
        """
        Remember the given model objects so that they can be removed when the next update cycle occurs
        """
        self.RemoveObjects([model_object])

    def RemoveObjects(self, model_objects):
        """
        Remember the given model objects so that they can be removed when the next update cycle occurs
        """
        if self.freezeUntil < time.clock():
            self.objectListView.RemoveObjects(model_objects)
            self.freezeUntil = time.clock() + self.updatePeriod
            return

        self.objectsToRemove.extend(model_objects)

        # Since we are removing these objects, we must no longer add them
        if self.objectsToAdd:
            for x in model_objects:
                self.objectsToAdd.remove(x)

    # </editor-fold>

    # -------------------------------------------------------------------------
    # <editor-fold desc="Event processing" >

    def _handle_idle(self, evt):
        """
        The app is idle. Process any outstanding requests
        """
        if (self.newModelObjects != BatchedUpdate.NOT_SET or
                self.objectsToAdd or
                self.objectsToRefresh or
                self.objectsToRemove):
            if self.freezeUntil < time.clock():
                self._apply_changes()
            else:
                evt.RequestMore()

    def _apply_changes(self):
        """
        Apply any batched changes to the list
        """
        if self.newModelObjects != BatchedUpdate.NOT_SET:
            self.objectListView.SetObjects(self.newModelObjects)

        if self.objectsToAdd:
            self.objectListView.AddObjects(self.objectsToAdd)

        if self.objectsToRemove:
            self.objectListView.RemoveObjects(self.objectsToRemove)

        if self.objectsToRefresh:
            self.objectListView.RefreshObjects(self.objectsToRefresh)

        self.newModelObjects = BatchedUpdate.NOT_SET
        self.objectsToAdd = list()
        self.objectsToRemove = list()
        self.objectsToRefresh = list()
        self.freezeUntil = time.clock() + self.updatePeriod

    # </editor-fold>
