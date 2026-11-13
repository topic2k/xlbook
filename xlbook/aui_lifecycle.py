# -*- coding: utf-8 -*-
# Copyright (C) 2023 Torsten Pieper <t.pieper@alarm-tec.de>

"""AGW AUI Notebook teardown that releases callback and window references."""

import wx
from wx.lib.agw import aui
from wx.lib.agw.aui import auibook, framemanager


_AUI_MANAGER_BINDINGS = (
    (wx.EVT_PAINT, 'OnPaint', None),
    (wx.EVT_ERASE_BACKGROUND, 'OnEraseBackground', None),
    (wx.EVT_SIZE, 'OnSize', None),
    (wx.EVT_SET_CURSOR, 'OnSetCursor', None),
    (wx.EVT_LEFT_DOWN, 'OnLeftDown', None),
    (wx.EVT_LEFT_DCLICK, 'OnLeftDClick', None),
    (wx.EVT_LEFT_UP, 'OnLeftUp', None),
    (wx.EVT_MOTION, 'OnMotion', None),
    (wx.EVT_LEAVE_WINDOW, 'OnLeaveWindow', None),
    (wx.EVT_CHILD_FOCUS, 'OnChildFocus', None),
    (wx.EVT_MOUSE_CAPTURE_LOST, 'OnCaptureLost', None),
    (wx.EVT_TIMER, 'OnHintFadeTimer', '_hint_fadetimer'),
    (wx.EVT_TIMER, 'SlideIn', '_preview_timer'),
    (wx.EVT_WINDOW_DESTROY, 'OnDestroy', None),
    (wx.EVT_WINDOW_CREATE, 'DoUpdateEvt', None),
    (wx.EVT_MOVE, 'OnMove', None),
    (wx.EVT_SYS_COLOUR_CHANGED, 'OnSysColourChanged', None),
    (framemanager.EVT_AUI_PANE_BUTTON, 'OnPaneButton', None),
    (framemanager.EVT_AUI_RENDER, 'OnRender', None),
    (framemanager.EVT_AUI_FIND_MANAGER, 'OnFindManager', None),
    (framemanager.EVT_AUI_PANE_MIN_RESTORE, 'OnRestoreMinimizedPane', None),
    (framemanager.EVT_AUI_PANE_DOCKED, 'OnPaneDocked', None),
    (auibook.EVT_AUINOTEBOOK_BEGIN_DRAG, 'OnTabBeginDrag', None),
    (auibook.EVT_AUINOTEBOOK_END_DRAG, 'OnTabEndDrag', None),
    (auibook.EVT_AUINOTEBOOK_PAGE_CLOSE, 'OnTabPageClose', None),
    (auibook.EVT_AUINOTEBOOK_PAGE_CHANGED, 'OnTabSelected', None),
)


def _shutdown_aui_manager(manager, *, already_uninitialized=False):
    if manager is None or getattr(manager, '_aui_shutdown_complete', False):
        return
    manager._aui_shutdown_complete = True

    if not already_uninitialized:
        managed_window = manager.GetManagedWindow()
        if managed_window is not None:
            managed_window.Unbind(wx.EVT_CLOSE, handler=manager.OnClose)
        manager.UnInit()

    for timer_name in ('_hint_fadetimer', '_preview_timer'):
        timer = getattr(manager, timer_name, None)
        if timer is not None and timer.IsRunning():
            timer.Stop()

    manager.DestroyHintWindow()
    manager.DestroyGuideWindows()

    bindings = getattr(manager, '_managed_bindings', None)
    if bindings is not None:
        for event, handler, source, event_id, event_id2 in reversed(bindings):
            manager.Unbind(
                event,
                source=source,
                id=event_id,
                id2=event_id2,
                handler=handler,
            )
        bindings.clear()
    else:
        notebook_handler = getattr(manager, '_aui_notebook_destroy_handler', None)
        if notebook_handler is not None:
            manager.Unbind(wx.EVT_WINDOW_DESTROY, handler=notebook_handler)
            manager._aui_notebook_destroy_handler = None
        for event, handler_name, source_name in _AUI_MANAGER_BINDINGS:
            kwargs = {'handler': getattr(manager, handler_name)}
            if source_name:
                kwargs['source'] = getattr(manager, source_name)
            manager.Unbind(event, **kwargs)

    manager._frame = None
    manager._panes.clear()
    manager._docks.clear()
    manager._uiparts.clear()
    manager._notebooks.clear()
    manager._guides.clear()
    manager._lastknowndocks.clear()
    manager._active_pane = None
    manager._action_window = None
    manager._sliding_frame = None
    manager._masterManager = None
    manager._art = None
    manager._autoNBTabArt = None
    manager._hint_fadetimer = None
    manager._preview_timer = None


class ManagedAuiNotebook(aui.AuiNotebook):
    """AUI notebook that releases its private manager on explicit or parent destroy."""

    def __init__(self, *args, **kwargs):
        self._aui_manager_shutdown = False
        super().__init__(*args, **kwargs)
        self._aui_window_id = self.GetId()
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_notebook_destroy)

        manager = self._mgr
        if not manager.Unbind(wx.EVT_WINDOW_DESTROY, handler=manager.OnDestroy):
            manager.Unbind(wx.EVT_WINDOW_DESTROY)
        manager._aui_notebook_destroy_handler = self._on_notebook_destroy
        manager.Bind(wx.EVT_WINDOW_DESTROY, self._on_notebook_destroy)

    def Destroy(self):
        if self._mgr is None:
            return False
        self._shutdown_manager()
        result = wx.Panel.Destroy(self)
        self._mgr = None
        return result

    def _shutdown_manager(self):
        if self._aui_manager_shutdown:
            return
        self._aui_manager_shutdown = True
        _shutdown_aui_manager(getattr(self, '_mgr', None))

    def _on_notebook_destroy(self, event):
        if event.GetId() != self._aui_window_id:
            event.Skip()
            return

        manager = self._mgr
        if manager is None or self._aui_manager_shutdown:
            event.Skip()
            return
        managed_window = manager.GetManagedWindow()
        if managed_window is not None:
            managed_window.Unbind(wx.EVT_CLOSE, handler=manager.OnClose)
        self._aui_manager_shutdown = True
        manager.UnInit()
        wx.CallAfter(self._finish_notebook_destroy, manager)

    def _finish_notebook_destroy(self, manager):
        _shutdown_aui_manager(manager, already_uninitialized=True)
        self._mgr = None