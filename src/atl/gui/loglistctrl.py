# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx
from .ObjectListView2 import ObjectListView
from wx.adv import DP_DROPDOWN, DatePickerCtrl, EVT_DATE_CHANGED
from wx.lib.agw import aui
from wx.lib.masked import TimeCtrl, EVT_TIMEUPDATE
import wx.lib.agw.ultimatelistctrl as ulc

from .dlg_loglist_columns import ColumnsDialog
from .. import ids
from .. import logger
from ..atlevents import EVT_NEW_ENTRY, NBPageChanged, NBPageUnchanged
from .statusbar import CustomStatusBar

# TODO: make MAX_COUNT configurable (respecting os max length)
MAX_COUNT = 10000  # Maximum number printout_items in list before oldest will be removed
SECONDS_BETWEEN_UPDATES = 1


class DropTarget(wx.FileDropTarget):
    def OnDropFiles(self, x, y, filenames):
        # --- Workaround for (possible) DoubleCmd bug
        # doubleCmd doesn't put the filenames in a list, instead a str in format
        # /home/user/filename-1.txt\nfile:///home/user/filename-2.txt\nfile:///home/user/filename-3.txt
        if len(filenames) == 1 and '\n' in filenames[0]:
            filenames = filenames[0].split('\n')
            for idx in range(len(filenames)):
                if filenames[idx].startswith('file://'):
                    filenames[idx] = filenames[idx][7:]
        # ------

        wx.CallAfter(
            wx.GetApp().GetTopWindow().on_drop_files,
            filenames
        )
        return True


class DateTimeFilterPanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=wx.ID_ANY,
            name='DateTimeFilterPanel'
        )
        self.chk_date_filter = wx.CheckBox(
            parent=self,
            id=ids.ID_FILTER_DATE,
            label='  Filter Datum vom',
            name='EnableDateFilter'
        )
        self.chk_time_filter = wx.CheckBox(
            parent=self,
            id=ids.ID_FILTER_TIME,
            label='  in der Zeit zwischen',
            name='EnableTimeFilter'
        )
        self.filter_date_from = DatePickerCtrl(
            parent=self,
            id=ids.ID_FILTER_DATE_FROM,
            style=DP_DROPDOWN,
            name='filter_date_from'
        )
        self.filter_date_to = DatePickerCtrl(
            parent=self,
            id=ids.ID_FILTER_DATE_TO,
            style=DP_DROPDOWN,
            name='FilterDateTo'
        )
        self.filter_time_from = TimeCtrl(
            parent=self,
            id=ids.ID_FILTER_TIME_FROM,
            name='FilterTimeFrom',
            fmt24hr=True,
            displaySeconds=True
        )
        self.filter_time_to = TimeCtrl(
            parent=self,
            id=ids.ID_FILTER_TIME_TO,
            name='FilterTimeTo',
            fmt24hr=True,
            displaySeconds=True
        )
        h = self.filter_time_from.GetSize().height
        self.spinFrom = wx.SpinButton(
            parent=self,
            id=wx.ID_ANY,
            style=wx.SP_VERTICAL,
            size=(-1, h)
        )
        h = self.filter_time_to.GetSize().height
        self.spinTo = wx.SpinButton(
            parent=self,
            id=wx.ID_ANY,
            style=wx.SP_VERTICAL,
            size=(-1, h)
        )
        self.filter_time_from.BindSpinButton(self.spinFrom)
        self.filter_time_to.BindSpinButton(self.spinTo)
        to_date_txt = wx.StaticText(self, wx.ID_ANY, 'bis')
        to_time_txt = wx.StaticText(self, wx.ID_ANY, 'und')

        today = wx.DateTime().Today()
        self.filter_date_from.SetValue(today - wx.DateSpan(weeks=1))
        self.filter_date_to.SetValue(today)
        self.filter_time_from.SetValue('00:00:00')
        self.filter_time_to.SetValue('23:59:59')

        self.filter_date_from.Disable()
        self.filter_date_to.Disable()
        self.filter_time_from.Disable()
        self.filter_time_to.Disable()

        szr_filter = wx.BoxSizer(wx.HORIZONTAL)
        szr_filter.AddMany((
            (wx.Size(10, 0)),
            (self.chk_date_filter, 0, wx.ALIGN_CENTER_VERTICAL),
            (self.filter_date_from, 0, wx.ALIGN_CENTER_VERTICAL),
            (wx.Size(10, 0)),
            (to_date_txt, 0, wx.ALIGN_CENTER_VERTICAL),
            (wx.Size(10, 0)),
            (self.filter_date_to, 0, wx.ALIGN_CENTER_VERTICAL),
            (wx.Size(40, 0)),
            (self.chk_time_filter, 0, wx.ALIGN_CENTER_VERTICAL),
            (self.filter_time_from, 0, wx.ALIGN_CENTER_VERTICAL),
            (self.spinFrom, 0, wx.ALIGN_CENTER_VERTICAL),
            (wx.Size(10, 0)),
            (to_time_txt, 0, wx.ALIGN_CENTER_VERTICAL),
            (wx.Size(10, 0)),
            (self.filter_time_to, 0, wx.ALIGN_CENTER_VERTICAL),
            (self.spinTo, 0, wx.ALIGN_CENTER_VERTICAL),
        ))

        self.SetSizer(szr_filter)
        self.chk_date_filter.Bind(wx.EVT_CHECKBOX, self.on_date_filter)
        self.chk_time_filter.Bind(wx.EVT_CHECKBOX, self.on_time_filter)

    def on_date_filter(self, event):
        event.Skip()
        self.filter_date_from.Enable(event.IsChecked())
        self.filter_date_to.Enable(event.IsChecked())

    def on_time_filter(self, event):
        event.Skip()
        self.Freeze()
        self.filter_time_from.Enable(event.IsChecked())
        self.spinFrom.Enable(event.IsChecked())
        self.filter_time_to.Enable(event.IsChecked())
        self.spinTo.Enable(event.IsChecked())
        self.Thaw()


class LoglistPanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, id=ids.ID_LOGLIST_PANEL, name='LoglistPanel')
        self.dt_filter = DateTimeFilterPanel(self)
        self.loglist = LoglistCtrl(self)
        self.loglist.SetFilter(self.do_filter)
        self.SetDropTarget(DropTarget())

        szr = wx.BoxSizer(wx.VERTICAL)
        szr.Add(self.dt_filter, 0, wx.ALL | wx.ALIGN_CENTER_HORIZONTAL, 5)
        szr.Add(self.loglist, 1, wx.EXPAND)
        self.SetSizer(szr)

        self.statusbar: CustomStatusBar = wx.GetTopLevelParent(self).GetStatusBar()
        self._dirty = False
        self._event_filter = []
        self._event_filter_column = 4  # Spalte 'Ereignis'/'Event'
        self._user_filter = []
        self._date_from = wx.DateTime()
        self._date_to = wx.DateTime()
        self._time_from = wx.DateTime()
        self._time_to = wx.DateTime()
        self._filter_date = False
        self._filter_time = False
        self.__get_dt_filter_values()

        self.user_filter = wx.FindWindowById(id=ids.ID_QUICKFILTER_USR)
        self.user_filter.Bind(ulc.EVT_LIST_COL_CHECKED, self._on_user_filter)
        self.user_filter.Bind(ulc.EVT_LIST_ITEM_CHECKED, self._on_user_filter)
        self.user_filter.Bind(ulc.EVT_LIST_DELETE_ITEM, self._on_user_filter)
        self.user_filter.Bind(ulc.EVT_LIST_DELETE_ALL_ITEMS, self._on_user_filter)
        self.user_filter.Bind(ulc.EVT_LIST_INSERT_ITEM, self._on_user_filter)
        self.user_filter.Bind(ulc.EVT_LIST_INSERT_ITEM, self._on_user_filter)

        self.event_filter = wx.FindWindowById(id=ids.ID_QUICKFILTER_DEV)
        self.event_filter.Bind(ulc.EVT_LIST_COL_CHECKED, self._on_event_filter)
        self.event_filter.Bind(ulc.EVT_LIST_ITEM_CHECKED, self._on_event_filter)
        self.Bind(wx.EVT_CHECKBOX, self.on_date_time_filter_toggle)
        self.Bind(EVT_DATE_CHANGED, self.on_date_time_filter_toggle)
        self.Bind(EVT_TIMEUPDATE, self.on_date_time_filter_toggle)
        self.Bind(wx.EVT_IDLE, self.on_idle)

    def on_idle(self, event):
        event.Skip()
        if self._dirty:
            self._dirty = False
            self.loglist.Freeze()
            self.loglist.RepopulateList()
            self.loglist.Thaw()
            self.loglist.update_statusbar()

    def set_column_for_event_filter(self, column_idx):
        self._event_filter_column = column_idx

    def refresh_filters(self):
        self._on_event_filter()
        self._on_user_filter()

    def _on_user_filter(self, event=None):
        if event:
            event.Skip()
        items = self.user_filter.GetChecked()
        self._user_filter = [i.lower() for i in items]
        self._dirty = True

    def _on_event_filter(self, event=None):
        if event:
            event.Skip()
        items = self.event_filter.GetChecked()
        self._event_filter = [i.lower() for i in items]
        self._dirty = True

    def update_filters(self):
        items = self.user_filter.GetChecked()
        self._user_filter = [i.lower() for i in items]
        items = self.event_filter.GetChecked()
        self._event_filter = [i.lower() for i in items]

    def do_filter(self, model_objects):
        if self._event_filter_column:
            filtered = self.__do_event_filter(model_objects)
        else:
            filtered = model_objects

        if self._user_filter:
            filtered = self.__do_quick_filter(filtered)

        if self._filter_date:
            if self._date_from.IsValid() and self._date_to.IsValid():
                filtered = self.__do_date_filter(filtered)

        if self._filter_time:
            if self._time_from.IsValid() and self._time_to.IsValid():
                filtered = self.__do_time_filter(filtered)

        return filtered

    def on_date_time_filter_toggle(self, event):
        event.Skip()
        self.__get_dt_filter_values()
        self.Freeze()
        self.loglist.RepopulateList()
        self.Thaw()

    def __get_dt_filter_values(self):
        self._filter_date = self.dt_filter.chk_date_filter.IsChecked()
        self._filter_time = self.dt_filter.chk_time_filter.IsChecked()
        self._date_from = self.dt_filter.filter_date_from.GetValue()
        self._date_to = self.dt_filter.filter_date_to.GetValue()
        self._time_from = self.dt_filter.filter_time_from.GetWxDateTime()
        self._time_to = self.dt_filter.filter_time_to.GetWxDateTime()

    def __do_event_filter(self, model_objects):
        loglist = self.loglist
        col = self._event_filter_column
        fltr = self._event_filter

        def _is_in_filterlist(model_object):
            value = loglist.GetStringValueAt(model_object, col)
            if value.lower() in fltr:
                return True
            return False

        return [x for x in model_objects if _is_in_filterlist(x)]

    def __do_quick_filter(self, filtered):
        # TODO: beschränken auf ausgewählte Spalten
        loglist = self.loglist

        def _contains_text(model_object, fltr_txt):
            colum_cnt = loglist.GetColumnCount()
            for col_nr in range(colum_cnt):
                # if loglist.IsColumnShown(col_nr):
                value = loglist.GetStringValueAt(model_object, col_nr)
                if fltr_txt in value.lower():
                    return True
            return False

        for filter_text in self._user_filter:
            filtered = [item for item in filtered if
                        _contains_text(item, filter_text.lower())]
        return filtered

    def __do_date_filter(self, filtered):
        def _is_between(model_object):
            if 'Datum' in model_object:
                return self.is_date_time_between(
                    model_object['Datum'],
                    self._date_from,
                    self._date_to
                )
            return False
        return [item for item in filtered if _is_between(item)]

    def __do_time_filter(self, filtered):
        def _is_between(model_object):
            if 'Uhrzeit' in model_object:
                return self.is_time_between(
                    model_object['Uhrzeit'],
                    self._time_from,
                    self._time_to
                )
            return False
        return [item for item in filtered if _is_between(item)]

    @staticmethod
    def is_time_between(cmp_t, from_t, to_t):
        from_dt = wx.DateTime().Today()
        from_dt.ParseTime(from_t.FormatTime())
        to_dt = wx.DateTime().Today()
        to_dt.ParseTime(to_t.FormatTime())
        cmp_dt = wx.DateTime().Today()
        cmp_dt.ParseTime(cmp_t.FormatTime())
        return cmp_dt.IsBetween(from_dt, to_dt)

    @staticmethod
    def is_date_time_between(cmp_dt, from_dt, to_d):
        """ only compare date, ignore time """
        from_dt = wx.DateTime(from_dt)
        from_dt.ParseTime('00:00:00')
        to_dt = wx.DateTime(to_d)
        to_dt.ParseTime('23:59:59')
        return cmp_dt.IsBetween(from_dt, to_dt)


class LoglistCtrl(ObjectListView):
    @logger.log_it
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=ids.ID_LOGLIST,
            name='Loglist',
            agwStyle=ulc.ULC_REPORT | ulc.ULC_NO_DRAG
        )
        self.parent: wx.Window = parent
        self.dirty: bool = False
        # self.autoscroll = True  # parent.GetTopLevelParent().config.autoscroll
        self.new_objects: list = list()
        self.statusbar: CustomStatusBar = wx.GetTopLevelParent(self).GetStatusBar()
        mb: wx.MenuBar = self.GetTopLevelParent().GetMenuBar()

        # mb.Bind(wx.EVT_MENU, self.save_loglist_as, id=ids.ID_SAVE_LOGLIST_AS)
        mb.Bind(wx.EVT_MENU, self.on_edit_columns, id=ids.ID_LOGLIST_COLUMNS)
        # self.Bind(wx.EVT_IDLE, self.on_idle)
        self.Bind(EVT_NEW_ENTRY, self.on_new_entry)
        aui.GetManager(self).Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)

    @logger.log_it
    def on_clear(self, event=None):
        if event:
            event.Skip()
        self.DeleteAllItems()
        self.dirty = False
        self.update_statusbar()
        wx.QueueEvent(self, NBPageUnchanged(page=self.parent, id=0))

    def on_edit_columns(self, event):
        dlg = ColumnsDialog(self)
        rc = dlg.ShowModal()
        if rc != wx.ID_OK:
            return
        column_defs = dlg.get_column_defs()
        self.SetColumns(column_defs)

    def on_new_entry(self, event):
        if isinstance(event.item, list):
            self.AddObjects(event.item)
            self.stEmptyListMsg.Hide()
            self.SetEmptyListMsg(self.stEmptyListMsg.GetName())
        else:
            self.AddObject(event.item)
        self.update_statusbar()
        if not self.dirty:
            self.dirty = True
            wx.QueueEvent(self, NBPageChanged(page=self.parent, id=0))
        event.Skip()

    # def ensure_visible_last_item(self):
    #     if self.GetItemCount() > 1:
    #         self.EnsureVisible(self.GetItemCount()-1)

    # def on_idle(self, event):
    #     event.Skip()
    #     cnt = self.GetItemCount()
    #     vis = True
    #     try:
    #         if cnt > 1:
    #             vis = self.IsVisible(
    #                 cnt-1
    #             )
    #     except ValueError:
    #         vis = True
    #     if self.autoscroll and not vis:
    #         wx.CallAfter(self.ensure_visible_last_item)
    #     if cnt <= MAX_COUNT:
    #         return
    #     diff = cnt - MAX_COUNT
    #     items = self.GetObjects()
    #     self.SetObjects(items[diff:])
    #     if self.autoscroll:
    #         # TODO: get current position and try to keep it in view
    #         wx.CallAfter(self.ensure_visible_last_item)

    def update_statusbar(self):
        self.statusbar.SetStatusText(f'{self.GetItemCount()} / {len(self.model_objects)}', 1)
