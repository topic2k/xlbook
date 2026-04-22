# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import csv
import datetime
from typing import Dict
from typing import List

import odfdo
import wx
import wx.lib.agw.ultimatelistctrl as ulc
from openpyxl import Workbook
from wx.adv import DP_DROPDOWN
from wx.adv import DatePickerCtrl
from wx.adv import EVT_DATE_CHANGED
from wx.lib.agw import aui
from wx.lib.agw import persist
from wx.lib.agw.persist import AbstractHandler
from wx.lib.masked import EVT_TIMEUPDATE
from wx.lib.masked import TimeCtrl

from .ObjectListView2 import ObjectListView
from .dlg_loglist_columns import ColumnsDialog
from .statusbar import CustomStatusBar
from .. import ids
from .. import logger
from ..atlevents import EVT_NEW_ENTRY
from ..atlevents import NBPageChanged
from ..atlevents import NBPageUnchanged

# TODO: make MAX_COUNT configurable (respecting os max length)
MAX_COUNT = 10000  # Maximum number printout_items in list before oldest will be removed
SECONDS_BETWEEN_UPDATES = 1

ID_HIDE_COL = wx.NewIdRef()
ID_EDIT_COL = wx.NewIdRef()
ID_COPY_TABLE = wx.NewIdRef()
ID_COPY_ROW = wx.NewIdRef()
ID_COPY_COL = wx.NewIdRef()
ID_COPY_MARKED = wx.NewIdRef()
ID_COPY_CELL = wx.NewIdRef()

WILDCARD_SAVE = (
    "Komma-getrennte Liste (*.csv)|*.csv;*.CSV"
    "|Tab-getrennte Liste (*.tsv)|*.tsv;*.TSV"
    "|Excel 2007-2019 (*.xlsx)|*.xlsx;*.XLSX"
    "|ODF-Tabellendokument (*.ods)|*.ods;*.ODS"
)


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
        self._event_filter_column = 4  # Spalte 'Ereignis'/'event'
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
            if 'datum' in model_object:
                return self.is_date_time_between(
                    model_object['datum'],
                    self._date_from,
                    self._date_to
                )
            return False
        return [item for item in filtered if _is_between(item)]

    def __do_time_filter(self, filtered):
        def _is_between(model_object):
            if 'uhrzeit' in model_object:
                return self.is_time_between(
                    model_object['uhrzeit'],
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
            agwStyle=ulc.ULC_REPORT | ulc.ULC_NO_ITEM_DRAG  # | ulc.ULC_VIRTUAL,
            # getter=self.get_object
        )
        # self.all_events = list()
        # self.autoscroll = True  # parent.GetTopLevelParent().config.autoscroll
        self.parent: wx.Window = parent
        self.dirty: bool = False
        self.new_objects: list = list()
        self.statusbar: CustomStatusBar = wx.GetTopLevelParent(self).GetStatusBar()
        mb: wx.MenuBar = self.GetTopLevelParent().GetMenuBar()

        # self.Bind(wx.EVT_IDLE, self.on_idle)
        mb.Bind(wx.EVT_MENU, self.on_save_as, id=ids.ID_SAVE_LOGLIST_AS)
        mb.Bind(wx.EVT_MENU, self.on_edit_columns, id=ids.ID_LOGLIST_COLUMNS)
        self.Bind(wx.EVT_MENU, self.on_edit_columns, id=ID_EDIT_COL)
        self.Bind(wx.EVT_MENU, self.on_copy_table, id=ID_COPY_TABLE)
        self.Bind(wx.EVT_MENU, self.on_copy_marked, id=ID_COPY_MARKED)
        self.Bind(EVT_NEW_ENTRY, self.on_new_entry)
        self.Bind(ulc.EVT_LIST_COL_RIGHT_CLICK, self.on_right_click)
        self.Bind(ulc.EVT_LIST_ITEM_RIGHT_CLICK, self.on_right_click)
        aui.GetManager(self).Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)
        wx.GetTopLevelParent(self).Bind(aui.EVT_AUINOTEBOOK_PAGE_CHANGED, self.on_notebook_changed)

    def on_notebook_changed(self, event):
        event.Skip()
        if event.EventObject.GetCurrentPage() is self.parent:
            self.dirty = False
            self.QueueEvent(NBPageUnchanged(page=self.parent, id=0))

    def on_right_click(self, event):
        selected_count = self.GetSelectedItemCount()
        index = event.GetIndex()
        column = event.GetColumn()
        item_count = self.GetItemCount()
        e_typ = event.GetEventType()

        mn = wx.Menu()
        mn.Append(ID_EDIT_COL, 'Spalten bearbeiten...')
        hide: wx.MenuItem = mn.Append(ID_HIDE_COL, 'Spalte ausblenden')
        mn.AppendSeparator()
        cp_cell: wx.MenuItem = mn.Append(ID_COPY_CELL, 'Kopieren')
        cp_tbl: wx.MenuItem = mn.Append(ID_COPY_TABLE, 'Tabelle kopieren')
        cp_mkd: wx.MenuItem = mn.Append(ID_COPY_MARKED, 'Markierte kopieren')
        cp_row: wx.MenuItem = mn.Append(ID_COPY_ROW, 'Zeile kopieren')
        cp_col: wx.MenuItem = mn.Append(ID_COPY_COL, 'Spalte kopieren')
        if e_typ == ulc.wxEVT_COMMAND_LIST_COL_RIGHT_CLICK:
            cp_cell.Enable(False)
            cp_row.Enable(False)
        if item_count < 1:
            cp_tbl.Enable(False)
            cp_row.Enable(False)
            cp_col.Enable(False)
            cp_mkd.Enable(False)
            cp_cell.Enable(False)
        if selected_count < 1:
            cp_mkd.Enable(False)
        if index < 0:
            hide.Enable(False)
            cp_col.Enable(False)
            cp_cell.Enable(False)
            cp_row.Enable(False)
        if column < 0:
            cp_col.Enable(False)
            cp_cell.Enable(False)
            hide.Enable(False)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_copy_cell(event.GetText()), source=cp_cell, id=ID_COPY_CELL)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_copy_row(index), source=cp_row, id=ID_COPY_ROW)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_copy_column(column), source=cp_col, id=ID_COPY_COL)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_hide_column(column), source=hide, id=ID_HIDE_COL)
        self.PopupMenu(mn)
        self.Unbind(wx.EVT_MENU, source=hide, id=ID_HIDE_COL)
        self.Unbind(wx.EVT_MENU, source=cp_col, id=ID_COPY_COL)
        self.Unbind(wx.EVT_MENU, source=cp_row, id=ID_COPY_ROW)
        self.Unbind(wx.EVT_MENU, source=cp_cell, id=ID_COPY_CELL)

    def get_header_strings(self, column_count):
        header = ''
        for colm in range(column_count):
            if self.IsColumnShown(colm):
                column = self.GetColumn(colm)
                header += f'{column.GetText()}\t'
        return header

    def get_html_table_header(self, column_count):
        header = '<tr>\n'
        for colm in range(column_count):
            if self.IsColumnShown(colm):
                column = self.GetColumn(colm)
                algn = self.columns[colm]
                header += f'<th style="text-align: {algn}">{column.GetText()}</th>'
        header += '</tr>\n'
        return header

    def on_copy_cell(self, text):
        self.copy_to_clipboard(text)

    def on_copy_table(self, _):
        copy_text = ''
        t_body = ''
        column_count = self.GetColumnCount()

        for row in range(self.GetItemCount()):
            row_text = ''
            row_html = ''
            for col in range(column_count):
                if self.IsColumnShown(col):
                    item = self.GetItem(row, col)
                    align = self.columns[col]
                    row_text += f'{item.GetText()}\t'
                    row_html += f'<td style="text-align: {align}">{item.GetText()}</td>\n'
            copy_text += f'{row_text}\n'
            t_body += f'<tr>{row_html}</tr>\n'

        copy_text = f'{self.get_header_strings(column_count)}\n{copy_text}'
        copy_html = f'<table>\n{self.get_html_table_header(column_count)}\n{t_body}\n</table>\n'
        self.copy_to_clipboard(copy_text, copy_html)

    def on_copy_column(self, col):
        copy_text = ''
        for row in range(self.GetItemCount()):
            item = self.GetItem(row, col)
            copy_text += f'{item.GetText()}\n'
        column = self.GetColumn(col)
        copy_text = f'{column.GetText()}\n{copy_text}'
        self.copy_to_clipboard(copy_text)

    def on_copy_row(self, row):
        copy_text = ''
        for col in range(self.GetColumnCount()):
            if self.IsColumnShown(col):
                item = self.GetItem(row, col)
                copy_text += f'{item.GetText()}\t'
        if copy_text:
            self.copy_to_clipboard(copy_text)

    def on_copy_marked(self, _):
        if not self.GetSelectedItemCount():
            return
        copy_text = ''
        t_body = ''
        column_count = self.GetColumnCount()
        row = self.GetFirstSelected()
        while row != wx.NOT_FOUND:
            row_text = u''
            row_html = u''
            for col in range(column_count):
                if self.IsColumnShown(col):
                    item = self.GetItem(row, col)
                    align = self.columns[col]
                    row_text += f'{item.GetText()}\t'
                    row_html += f'<td style="text-align: {align}">{item.GetText()}</td>\n'
            copy_text += f'{row_text}\n'
            t_body += f'<tr>{row_html}</tr>\n'
            row = self.GetNextSelected(row)

        copy_text = f'{self.get_header_strings(column_count)}\n{copy_text}'
        copy_html = f'<table>\n{self.get_html_table_header(column_count)}\n{t_body}\n</table>\n'
        self.copy_to_clipboard(copy_text, copy_html)

    @staticmethod
    def copy_to_clipboard(copy_text, copy_html=None):
        data = wx.DataObjectComposite()
        if copy_html:
            data.Add(wx.HTMLDataObject(copy_html), True)
        data.Add(wx.TextDataObject(copy_text))

        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(data)
            wx.TheClipboard.Close()
        return

    @logger.log_it
    def on_clear(self, event=None):
        if event:
            event.Skip()
        self.DeleteAllItems()
        self.dirty = False
        self.update_statusbar()
        self.mark_page_unchanged()

    def on_hide_column(self, column):
        self.HideColumn(column)

    def on_edit_columns(self, _):
        wx.CallAfter(self.do_edit_columns)

    def do_edit_columns(self):
        dlg = ColumnsDialog(self)
        persist_mgr = persist.PersistenceManager.Get()
        persist_mgr.RegisterAndRestore(dlg)
        rc = dlg.ShowModal()
        persist_mgr.SaveAndUnregister(dlg)
        if rc != wx.ID_OK:
            return
        column_defs = dlg.get_column_defs()
        self.SetColumns(column_defs, repopulate=True)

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
            self.mark_page_changed()
        wx.CallAfter(self.scroll_to_end)
        event.Skip()

    def scroll_to_end(self):
        count = self.GetItemCount()
        if count > 0:
            self.EnsureVisible(count - 1)
        self.Update()

    def update_statusbar(self):
        self.statusbar.SetStatusText(f'{self.GetItemCount()} / {len(self.model_objects)}', 1)

    def on_save_as(self, evt):
        evt.Skip()
        wx.CallAfter(self.save_as)

    def save_as(self):
        config = wx.GetTopLevelParent(self).config
        dlg = wx.FileDialog(
            parent=None,
            message='Ereignisspeicher speichern',
            defaultDir=config.last_path,
            wildcard=WILDCARD_SAVE,
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )
        rc = dlg.ShowModal()
        pth = dlg.GetPath()
        config.last_path = dlg.GetDirectory()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return
        wx.CallAfter(self.save, pth)

    def save(self, filename):
        ext = filename.rsplit('.', 1)[-1].lower()
        match ext:
            case 'csv':
                self.save_csv(filename)
            case 'tsv':
                self.save_tsv(filename)
            case 'xlsx':
                self.save_xlsx(filename)
            case 'ods':
                self.save_ods(filename)
            case _:
                self.save_csv(filename)
        self.mark_page_unchanged()

    def save_csv(self, filename, sep=','):
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            csv_writer = csv.writer(
                csvfile,
                dialect='unix',
                delimiter=sep
            )
            column_count = len(self.columns)
            csv_writer.writerow([column.title for column in self.columns])
            for obj in self.GetObjects():
                csv_writer.writerow(
                    [self.GetStringValueAt(obj, idx) for idx in range(column_count)]
                )

    def save_tsv(self, filename):
        self.save_csv(filename, sep='\t')

    def save_xlsx(self, filename):
        wb = Workbook()
        ws = wb.active
        column_count = len(self.columns)
        ws.append([column.title for column in self.columns])
        for obj in self.GetObjects():
            ws.append(
                [self.GetStringValueAt(obj, idx) for idx in range(column_count)]
            )
        wb.save(filename)

    def save_ods(self, filename):
        document = odfdo.Document("spreadsheet")
        meta = document.get_part('meta.xml')
        from .. import __app__, __version__, __author__, __vendor_full__
        meta.set_generator(f'{__app__}_{__version__}')
        meta.set_creator(f'{__author__} & {__vendor_full__}')
        meta.set_comments("https://www.ALARM-TEC.de\nhttps://www.atlogger.de\n")
        meta.set_creation_date(datetime.datetime.now())

        body = document.body
        body.clear()
        n_rows = len(self.GetObjects())
        n_columns = len(self.columns)
        table = odfdo.Table("Ereignisliste", width=n_columns, height=n_rows + 1)
        body.append(table)
        for column, value in enumerate([column.title for column in self.columns]):
            table.set_value((column, 0), value)
        for row_n, obj in enumerate(self.GetObjects()):
            for col_n in range(n_columns):
                table.set_value((col_n, row_n+1), self.GetStringValueAt(obj, col_n))
        document.save(filename)

    def mark_page_unchanged(self):
        self.QueueEvent(NBPageUnchanged(page=self.parent, id=0))

    def mark_page_changed(self):
        self.QueueEvent(NBPageChanged(page=self.parent, id=0))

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


class ObjectListViewHandler(AbstractHandler):
    """ Persistance Handler for an ObjectListView. """

    def __init__(self, persistent_object):
        super().__init__(persistent_object)

    def Save(self):
        list_ctrl: LoglistCtrl = self._window

        columns = list_ctrl.GetColumnsDefn()
        if not columns:
            return True

        column_defn_info: List[Dict] = []
        for c_defn in columns:
            column: ulc.UltimateListItem = list_ctrl.GetColumn(c_defn.list_column_index)
            column_defn_info.append({
                'name': c_defn.name,
                'title': column.GetText(),
                'align': c_defn.align,
                'width': column.GetWidth(),
                'hidden': not column.IsShown(),
                'value_getter': c_defn.value_getter,
                'string_converter': c_defn.string_converter,
                'minimum_width': c_defn.minimum_width,
                'maximum_width': c_defn.maximum_width,
                'is_space_filling': c_defn.is_space_filling,
                # "image_getter": c_defn.image_getter,
                # "value_setter": c_defn.value_setter,
                # "is_editable": c_defn.is_editable,
                # "fixed_width": c_defn.fixed_width,
                # "cell_editor_creator": c_defn.cell_editor_creator,
                # "auto_complete_cell_editor": c_defn.auto_complete_cell_editor,
                # "auto_complete_combo_box_cell_editor": c_defn.auto_complete_combo_box_cell_editor,
                # "check_state_getter": c_defn.check_state_getter,
                # "check_state_setter": c_defn.check_state_setter,
                # "is_searchable": c_defn.is_searchable,
                # "use_binary_search": c_defn.use_binary_search,
                # "header_image": c_defn.header_image,
                # "group_key_getter": c_defn.group_key_getter,
                # "group_key_converter": c_defn.group_key_converter,
                # "use_initial_letter_for_group_key": c_defn.use_initial_letter_for_group_key,
                # "group_title_single_item": c_defn.group_title_single_item,
                # "group_title_plural_items": c_defn.group_title_plural_items,
            })

        self._pObject.SaveValue('column_defn_infos', column_defn_info)
        return True

    def Restore(self):
        list_ctrl: LoglistCtrl = self._window

        column_defn_infos: List[Dict] = self._pObject.RestoreValue('column_defn_infos')
        if not column_defn_infos:
            return False

        columns = list_ctrl.GetColumnsDefn()
        for c_info in column_defn_infos:
            for c_defn in columns:
                if c_info['name'] == c_defn.name:
                    c_defn.title = c_info['title']
                    c_defn.align = c_info['align']
                    c_defn.width = c_info['width']
                    c_defn.value_getter = c_info['value_getter']
                    c_defn.string_converter = c_info['string_converter']
                    c_defn.minimum_width = c_info['minimum_width']
                    c_defn.maximum_width = c_info['maximum_width']
                    c_defn.is_space_filling = c_info['is_space_filling']
                    c_defn.hidden = c_info['hidden']
                    # c_defn.image_getter=c_info['image_getter']
                    # c_defn.value_setter=c_info['value_setter']
                    # c_defn.is_editable=c_info['is_editable']
                    # c_defn.fixed_width=c_info['fixed_width']
                    # c_defn.cell_editor_creator=c_info['cell_editor_creator']
                    # c_defn.auto_complete_cell_editor=c_info['auto_complete_cell_editor']
                    # c_defn.auto_complete_combo_box_cell_editor=c_info['auto_complete_combo_box_cell_editor']
                    # c_defn.check_state_getter=c_info['check_state_getter']
                    # c_defn.check_state_setter=c_info['check_state_setter']
                    # c_defn.is_searchable=c_info['is_searchable']
                    # c_defn.use_binary_search=c_info['use_binary_search']
                    # c_defn.header_image=c_info['header_image']
                    # c_defn.group_key_getter=c_info['group_key_getter']
                    # c_defn.group_key_converter=c_info['group_key_converter']
                    # c_defn.use_initial_letter_for_group_key=c_info['use_initial_letter_for_group_key']
                    # c_defn.group_title_single_item=c_info['group_title_single_item']
                    # c_defn.group_title_plural_items=c_info['group_title_plural_items']

        list_ctrl.SetColumns(columns, repopulate=True)
        return True

    def GetKind(self):
        return 'LoglistCtrl'
