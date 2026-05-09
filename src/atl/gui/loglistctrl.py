# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import csv
import datetime
import logging
from typing import Dict
from typing import List

import odfdo
import wx
import wx.lib.agw.ultimatelistctrl as ulc
import wx.dataview as dv
from openpyxl import Workbook
from wx.adv import DP_DROPDOWN
from wx.adv import DatePickerCtrl
from wx.adv import EVT_DATE_CHANGED
from wx.lib.agw import aui
from wx.lib.agw import persist
from wx.lib.agw.persist import AbstractHandler
from wx.lib.masked import EVT_TIMEUPDATE
from wx.lib.masked import TimeCtrl

from .dlg_loglist_columns import ColumnsDialog
from .dlg_pdf_meta import PdfMetaDialog, get_default_author
from .pdf_export import export_pdf
from .columns import ATLColumn
from .statusbar import CustomStatusBar
from .. import ids
from .. import logger
from ..atlevents import EVT_NEW_ENTRY
from ..atlevents import NBPageChanged
from ..atlevents import NBPageUnchanged

MAX_COUNT = 50000  # Default; wird zur Laufzeit aus Config überschrieben (config.max_log_entries)
SECONDS_BETWEEN_UPDATES = 1

ID_HIDE_COL = wx.NewIdRef()
ID_EDIT_COL = wx.NewIdRef()
ID_COPY_TABLE = wx.NewIdRef()
ID_COPY_ROW = wx.NewIdRef()
ID_COPY_COL = wx.NewIdRef()


# Modulweiter Helfer zum Kopieren in die Zwischenablage (unabhängig von LoglistCtrl)
_HTML_SIZE_LIMIT = 512 * 1024  # 512 KB – darüber crasht wx.HTMLDataObject auf Windows


def copy_to_clipboard(copy_text: str, copy_html: str | None = None):
    if wx.TheClipboard.Open():
        try:
            wx.TheClipboard.SetData(wx.TextDataObject(copy_text))
        finally:
            wx.TheClipboard.Close()
    return
ID_COPY_CELL = wx.NewIdRef()
ID_COPY_MARKED_ALL = wx.NewIdRef()
ID_COL_ALIGN_LEFT = wx.NewIdRef()
ID_COL_ALIGN_CENTER = wx.NewIdRef()
ID_COL_ALIGN_RIGHT = wx.NewIdRef()
ID_EXPORT_TABLE_CSV = wx.NewIdRef()
ID_EXPORT_TABLE_TSV = wx.NewIdRef()
ID_EXPORT_TABLE_XLSX = wx.NewIdRef()
ID_EXPORT_TABLE_ODS = wx.NewIdRef()
ID_EXPORT_MARKED_CSV = wx.NewIdRef()
ID_EXPORT_MARKED_TSV = wx.NewIdRef()
ID_EXPORT_MARKED_XLSX = wx.NewIdRef()
ID_EXPORT_MARKED_ODS = wx.NewIdRef()
ID_EXPORT_TABLE_PDF  = wx.NewIdRef()
ID_EXPORT_MARKED_PDF = wx.NewIdRef()

WILDCARD_SAVE = (
    "Komma-getrennte Liste (*.csv)|*.csv;*.CSV"
    "|Tab-getrennte Liste (*.tsv)|*.tsv;*.TSV"
    "|Excel 2007-2019 (*.xlsx)|*.xlsx;*.XLSX"
    "|ODF-Tabellendokument (*.ods)|*.ods;*.ODS"
    "|PDF-Dokument (*.pdf)|*.pdf;*.PDF"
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
        self.loglist = LoglistDV(self)
        self.loglist.SetFilter(self.do_filter)
        self.SetDropTarget(DropTarget())

        self.chk_autoscroll = wx.CheckBox(self, id=wx.ID_ANY, label='  Auto-Scroll', name='AutoScroll')
        self.chk_autoscroll.SetValue(True)
        self.chk_autoscroll.Bind(wx.EVT_CHECKBOX, self._on_autoscroll_toggle)

        sep = wx.StaticLine(self, style=wx.LI_VERTICAL)

        szr_top = wx.BoxSizer(wx.HORIZONTAL)
        szr_top.Add(self.chk_autoscroll, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 5)
        szr_top.Add(sep, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        szr_top.Add(self.dt_filter, 0, wx.ALIGN_CENTER_VERTICAL)

        szr = wx.BoxSizer(wx.VERTICAL)
        szr.Add(szr_top, 0, wx.ALL | wx.ALIGN_CENTER_HORIZONTAL, 5)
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
        self.dt_filter.Bind(wx.EVT_CHECKBOX, self.on_date_time_filter_toggle)
        self.Bind(EVT_DATE_CHANGED, self.on_date_time_filter_toggle)
        self.Bind(EVT_TIMEUPDATE, self.on_date_time_filter_toggle)
        self.Bind(wx.EVT_IDLE, self.on_idle)

    def _on_autoscroll_toggle(self, event):
        event.Skip()

    def _scroll_to_last(self):
        if self.chk_autoscroll.IsChecked():
            count = self.loglist.GetItemCount()
            if count > 0:
                self.loglist.EnsureVisible(self.loglist.RowToItem(count - 1))

    def on_idle(self, event):
        event.Skip()
        if self._dirty:
            self._dirty = False
            self.loglist.Freeze()
            self.loglist.RepopulateList()
            self.loglist.Thaw()
            self.loglist.update_statusbar()
            self._scroll_to_last()

    def set_column_for_event_filter(self, column_idx):
        # Versuche, die richtige Spalte für den Ereignistext robust zu finden.
        cols = self.loglist.GetColumnsDefn() if hasattr(self, 'loglist') else []
        target_idx = None
        # 1) Bevorzugt: über semantische Namen/Getter
        for i, c in enumerate(cols):
            name = getattr(c, 'id', '')
            getter = getattr(c, 'value_getter', '')
            title = getattr(c, 'title', '')
            if str(name).lower() in ('event', 'ereignis'):
                target_idx = i
                break
            if str(getter).lower() in ('event', 'ereignis'):
                target_idx = i
                break
            if str(title).lower() in ('ereignis', 'event'):
                target_idx = i
                break
        # 2) Fallback: der übergebene Index, wenn gültig
        if target_idx is None and isinstance(column_idx, int) and 0 <= column_idx < len(cols):
            target_idx = int(column_idx)
        # 3) Letzter Fallback: Spalte 0
        if target_idx is None:
            target_idx = 0
        self._event_filter_column = target_idx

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
        # Ausgangspunkt: ungefilterte Daten
        filtered = model_objects

        # Ereignis-Filter (inklusive-Filter):
        # Nur die im Ereignisfilter angehakten Einträge anzeigen.
        # Wenn keine Ereignisse angehakt sind → keine Einträge anzeigen.
        if self._event_filter_column is not None:
            filtered = self.__do_event_filter(filtered)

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


class LoglistDV(dv.DataViewListCtrl):
    @logger.log_it
    def __init__(self, parent):
        super().__init__(
            parent,
            id=ids.ID_LOGLIST,
            style=dv.DV_ROW_LINES | dv.DV_VERT_RULES | dv.DV_HORIZ_RULES | dv.DV_MULTIPLE
        )

        # Eindeutiger Name für Persistenz (vermeidet Warnung: default window id)
        try:
            self.SetName('LoglistDV')
        except Exception:
            pass

        self.parent: wx.Window = parent
        self._log = logging.getLogger('ATLogger.LoglistDV')
        self.dirty: bool = False
        self.new_objects: list = []
        self.statusbar: CustomStatusBar = wx.GetTopLevelParent(self).GetStatusBar()

        # Entfernt: stEmptyListMsg (OLV-Kompatibilität wird nicht mehr benötigt)

        self.all_data: List[dict] = []
        self.filtered_data: List[dict] = []
        # Eigene Spaltendefinitionen
        self.columns: List[ATLColumn] = []
        self._filter_fn = None
        self.model_objects = self.all_data

        try:
            self.EnableAlternateRowColours(True)
        except Exception:
            pass
        # Wunsch: Streifen eine Nuance dunkler gestalten (jetzt minimal heller als zuvor gewünscht)
        try:
            base_bg = self.GetBackgroundColour()
            # Ermittele Helligkeit und wähle einen leicht dunkleren Ton (~8%)
            lum = 0.2126 * base_bg.Red() + 0.7152 * base_bg.Green() + 0.0722 * base_bg.Blue()
            if lum < 128:
                # Bereits dunkel → vorher 0.90; jetzt einen Tick heller (0.93)
                alt = wx.Colour(max(0, int(base_bg.Red() * 0.93)),
                                 max(0, int(base_bg.Green() * 0.93)),
                                 max(0, int(base_bg.Blue() * 0.93)))
            else:
                # Hell → vorher 0.88; jetzt einen Tick heller (0.92)
                alt = wx.Colour(max(0, int(base_bg.Red() * 0.92)),
                                 max(0, int(base_bg.Green() * 0.92)),
                                 max(0, int(base_bg.Blue() * 0.92)))
            if hasattr(self, 'SetAlternateRowColour') and callable(self.SetAlternateRowColour):
                self.SetAlternateRowColour(alt)
        except Exception:
            pass

        # Kopfzeile farblich hervorheben (dezente Hintergrundfarbe)
        try:
            header = getattr(self, 'GetHeaderCtrl', None)
            hdr = header() if callable(header) else None
            if hdr is not None:
                # Wähle einen etwas dunkleren Ton als Basis für die Header-Zeile (~12%)
                hb = self.GetBackgroundColour()
                head_col = wx.Colour(max(0, int(hb.Red() * 0.88)),
                                     max(0, int(hb.Green() * 0.88)),
                                     max(0, int(hb.Blue() * 0.88)))
                if hasattr(hdr, 'SetBackgroundColour'):
                    hdr.SetBackgroundColour(head_col)
                # Schrift etwas heller für besseren Kontrast
                if hasattr(hdr, 'SetForegroundColour'):
                    txt_col = wx.SystemSettings.GetColour(wx.SYS_COLOUR_WINDOWTEXT)
                    # Bei dunklem Header ggf. eine hellere Schrift nehmen
                    if (0.2126 * head_col.Red() + 0.7152 * head_col.Green() + 0.0722 * head_col.Blue()) < 128:
                        txt_col = wx.Colour(240, 240, 240)
                    hdr.SetForegroundColour(txt_col)
                # Fett hatten wir beim ListCtrl – hier ggf. ebenfalls
                try:
                    fnt = hdr.GetFont()
                    fnt.MakeBold()
                    hdr.SetFont(fnt)
                except Exception:
                    pass
                hdr.Refresh()
        except Exception:
            pass

        aui.GetManager(self).Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)
        # WICHTIG: Neue Einträge aus dem Event-Thread entgegennehmen (wie zuvor bei LoglistCtrl)
        self.Bind(EVT_NEW_ENTRY, self.on_new_entry)
        self.Bind(wx.EVT_KEY_DOWN, self.on_key_down)

        wx.CallAfter(self._bind_key_to_children)

        # Kontextmenü (Zeilen/Zellen)
        try:
            self.Bind(dv.EVT_DATAVIEW_ITEM_CONTEXT_MENU, self.on_context_menu)
        except Exception:
            pass
        # Fallback: generisches Kontextmenü am Control (für Header-Klicks)
        try:
            self.Bind(wx.EVT_CONTEXT_MENU, self.on_control_context_menu)
        except Exception:
            pass
        # Header-Kontextmenü (falls verfügbar)
        try:
            header = getattr(self, 'GetHeaderCtrl', None)
            hdr = header() if callable(header) else None
            if hdr is not None and hasattr(wx, 'EVT_HEADER_RIGHT_CLICK'):
                hdr.Bind(wx.EVT_HEADER_RIGHT_CLICK, self.on_header_context_menu)
        except Exception:
            pass

    def on_key_down(self, event):
        keycode = event.GetKeyCode()
        if event.ControlDown() and keycode == ord('C'):
            self.on_copy_marked_all_columns(None)
        else:
            event.Skip()


    def _bind_key_to_children(self):
        """Bindet den Key-Handler rekursiv an alle Child-Windows (inkl. Enkel),
        da DataViewListCtrl intern ein eigenes Fenster mit Fokus verwendet."""
        self._drag_selecting = False
        self._drag_anchor_row = -1
        self._drag_last_row = -1
        self._drag_scroll_dir = 0  # -1 = hoch, +1 = runter, 0 = kein Scroll
        self._drag_scroll_timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_drag_scroll_timer, self._drag_scroll_timer)
        try:
            header = getattr(self, 'GetHeaderCtrl', None)
            hdr = header() if callable(header) else None

            try:
                self.Bind(wx.EVT_MOTION, self._on_drag_motion)
            except Exception:
                pass
            try:
                self.Bind(wx.EVT_LEFT_UP, self._on_drag_left_up)
            except Exception:
                pass
            try:
                self.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_mouse_capture_lost)
            except Exception:
                pass

            def _bind_recursive(win):
                try:
                    win.Bind(wx.EVT_KEY_DOWN, self.on_key_down)
                except Exception:
                    pass
                if win is hdr:
                    try:
                        win.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_mouse_capture_lost)
                    except Exception:
                        pass
                    try:
                        win.Bind(wx.EVT_MOTION, self._on_header_drag_motion)
                    except Exception:
                        pass
                    try:
                        win.Bind(wx.EVT_LEFT_UP, self._on_header_drag_left_up)
                    except Exception:
                        pass
                    return
                try:
                    win.Bind(wx.EVT_LEFT_DOWN, self._on_drag_left_down)
                except Exception:
                    pass
                try:
                    win.Bind(wx.EVT_MOTION, self._on_drag_motion)
                except Exception:
                    pass
                try:
                    win.Bind(wx.EVT_LEFT_UP, self._on_drag_left_up)
                except Exception:
                    pass
                try:
                    win.Bind(wx.EVT_MOUSE_CAPTURE_LOST, self._on_mouse_capture_lost)
                except Exception:
                    pass
                try:
                    for child in win.GetChildren():
                        _bind_recursive(child)
                except Exception:
                    pass
            for child in self.GetChildren():
                _bind_recursive(child)
        except Exception:
            pass

    def _is_header_event(self, event):
        try:
            header = getattr(self, 'GetHeaderCtrl', None)
            hdr = header() if callable(header) else None
            win = event.GetEventObject()
            while win is not None:
                if win is hdr:
                    return True
                win = win.GetParent()
            if hdr is not None:
                try:
                    screen_pos = event.GetEventObject().ClientToScreen(event.GetPosition())
                    header_rect = hdr.GetScreenRect()
                    if header_rect.Contains(screen_pos):
                        return True
                except Exception:
                    pass
        except Exception:
            pass
        return False

    def _event_position_in_self(self, event):
        return self.ScreenToClient(event.GetEventObject().ClientToScreen(event.GetPosition()))

    def _stop_drag_selection(self):
        self._drag_selecting = False
        self._drag_scroll_dir = 0
        try:
            if self._drag_scroll_timer.IsRunning():
                self._drag_scroll_timer.Stop()
        except Exception:
            pass
        try:
            if self.HasCapture():
                self.ReleaseMouse()
        except Exception:
            pass

    def _capture_drag_mouse(self):
        try:
            if not self.HasCapture():
                self.CaptureMouse()
        except Exception:
            pass

    def _on_mouse_capture_lost(self, event):
        self._drag_selecting = False
        self._drag_scroll_dir = 0
        try:
            if self._drag_scroll_timer.IsRunning():
                self._drag_scroll_timer.Stop()
        except Exception:
            pass

    def _is_mouse_over_header(self):
        try:
            header = getattr(self, 'GetHeaderCtrl', None)
            hdr = header() if callable(header) else None
            if hdr is None:
                return False
            return hdr.GetScreenRect().Contains(wx.GetMousePosition())
        except Exception:
            return False

    def _on_header_drag_motion(self, event):
        if self._drag_selecting:
            self._stop_drag_selection()
        event.Skip()

    def _on_header_drag_left_up(self, event):
        if self._drag_selecting:
            self._stop_drag_selection()
        event.Skip()

    def _on_drag_left_down(self, event):
        if self._is_header_event(event):
            self._stop_drag_selection()
            event.Skip()
            return
        self._drag_selecting = False
        self._drag_anchor_row = -1
        self._drag_last_row = -1
        self._drag_scroll_dir = 0
        try:
            if self._drag_scroll_timer.IsRunning():
                self._drag_scroll_timer.Stop()
        except Exception:
            pass
        try:
            pos = self._event_position_in_self(event)
            item, _ = self.HitTest(pos)
            if item.IsOk():
                row = self.ItemToRow(item)
                if row >= 0:
                    self._drag_anchor_row = row
                    self._drag_last_row = row
                    self._drag_selecting = True
                    self._capture_drag_mouse()
        except Exception:
            pass
        event.Skip()

    def _on_drag_motion(self, event):
        if self._is_header_event(event):
            self._stop_drag_selection()
            event.Skip()
            return
        if not self._drag_selecting:
            event.Skip()
            return
        if not event.LeftIsDown():
            self._stop_drag_selection()
            event.Skip()
            return
        try:
            pos = self._event_position_in_self(event)
            client_rect = self.GetClientRect()
            scroll_margin = 20  # Pixel-Abstand vom Rand, ab dem gescrollt wird

            if pos.y < scroll_margin:
                # Maus über dem oberen Rand → nach oben scrollen
                self._drag_scroll_dir = -1
                if not self._drag_scroll_timer.IsRunning():
                    self._drag_scroll_timer.Start(80)
            elif pos.y > client_rect.height - scroll_margin:
                # Maus unter dem unteren Rand → nach unten scrollen
                self._drag_scroll_dir = 1
                if not self._drag_scroll_timer.IsRunning():
                    self._drag_scroll_timer.Start(80)
            else:
                # Maus im normalen Bereich → Timer stoppen
                self._drag_scroll_dir = 0
                if self._drag_scroll_timer.IsRunning():
                    self._drag_scroll_timer.Stop()

            item, _ = self.HitTest(pos)
            if item.IsOk():
                row = self.ItemToRow(item)
                if row >= 0:
                    self._drag_last_row = row
                    self._apply_drag_selection(row)
        except Exception:
            pass
        event.Skip()

    def _apply_drag_selection(self, current_row):
        """Wendet die Drag-Selektion vom Anker bis current_row an."""
        try:
            lo = min(self._drag_anchor_row, current_row)
            hi = max(self._drag_anchor_row, current_row)
            self.UnselectAll()
            for r in range(lo, hi + 1):
                it = self.RowToItem(r)
                if it.IsOk():
                    self.Select(it)
        except Exception:
            pass

    def _on_drag_scroll_timer(self, _event):
        """Timer-Handler: scrollt die Liste und dehnt die Selektion aus."""
        if not self._drag_selecting:
            self._drag_scroll_timer.Stop()
            return
        try:
            if not wx.GetMouseState().LeftIsDown() or self._is_mouse_over_header():
                self._stop_drag_selection()
                return
        except Exception:
            pass
        try:
            row_count = self.GetItemCount()
            if row_count == 0:
                return
            if self._drag_scroll_dir == -1:
                # Nach oben scrollen: erste sichtbare Zeile ermitteln und eine höher
                new_row = max(0, self._drag_last_row - 1)
            elif self._drag_scroll_dir == 1:
                # Nach unten scrollen: letzte sichtbare Zeile ermitteln und eine tiefer
                new_row = min(row_count - 1, self._drag_last_row + 1)
            else:
                self._drag_scroll_timer.Stop()
                return
            self._drag_last_row = new_row
            # Zeile sichtbar machen
            it = self.RowToItem(new_row)
            if it.IsOk():
                self.EnsureVisible(it)
            self._apply_drag_selection(new_row)
        except Exception:
            pass

    def _on_drag_left_up(self, event):
        self._stop_drag_selection()
        event.Skip()

    # API-Teilmenge
    def SetFilter(self, fn):
        self._filter_fn = fn

    def GetColumnsDefn(self):
        return self.columns

    # Debug/Helper: erzeuge eine Vorschau-Struktur wie column_defn_infos aus self.columns
    def _preview_column_defn_infos(self):
        infos = []
        try:
            for c in (self.columns or []):
                try:
                    idx_val = getattr(c, 'list_index', None)
                    try:
                        idx_int = int(idx_val) if idx_val is not None else -1
                    except Exception:
                        idx_int = -1
                    infos.append({
                        'id': getattr(c, 'id', None),
                        'title': getattr(c, 'title', getattr(c, 'id', '')),
                        'align': getattr(c, 'align', 'left'),
                        'width': int(getattr(c, 'width', 100) or 100),
                        'hidden': bool(getattr(c, 'hidden', False)),
                        'list_index': idx_int,
                    })
                except Exception:
                    pass
        except Exception:
            pass
        return infos

    def _sync_from_header_to_columns(self):
        """Synchronisiere self.columns (ATLColumn.hidden/list_index) streng aus dem aktuellen Header.
        Nutze echte DataViewColumn-Titel. Spalten, die nicht im Header vorkommen, werden als hidden markiert."""
        try:
            header_titles: List[str] = []
            for i in range(int(self.GetColumnCount())):
                title = None
                try:
                    dvcol = super(LoglistDV, self).GetColumn(i)
                    try:
                        title = dvcol.GetTitle()
                    except Exception:
                        title = None
                except Exception:
                    title = None
                if not title:
                    # Fallback über Wrapper (sollte selten nötig sein)
                    try:
                        col_info = self.GetColumn(i)
                        try:
                            title = col_info.GetText()
                        except Exception:
                            title = None
                    except Exception:
                        title = None
                header_titles.append(str(title) if title is not None else str(i))

            # Baue Mapping Titel->ATLColumn-Liste (falls Titel doppelt wären)
            by_title: Dict[str, List[ATLColumn]] = {}
            for c in (self.columns or []):
                key = getattr(c, 'title', None) or getattr(c, 'id', None) or ''
                by_title.setdefault(key, []).append(c)

            # Setze sichtbare gemäß Header-Reihenfolge
            visible: List[ATLColumn] = []
            for pos, t in enumerate(header_titles):
                lst = by_title.get(t, [])
                if not lst:
                    continue
                c = lst.pop(0)
                try:
                    c.hidden = False
                    c.list_index = pos
                except Exception:
                    pass
                visible.append(c)

            # Reste sind verborgen
            for lst in by_title.values():
                for c in lst:
                    try:
                        c.hidden = True
                        c.list_index = -1
                    except Exception:
                        pass
            # Debug-Ausgabe des Ergebnisses
            try:
                self._log.debug('_sync_from_header_to_columns: header_titles=%s -> columns=%s',
                                header_titles, self._preview_column_defn_infos())
            except Exception:
                pass
        except Exception:
            # Im Zweifel nichts tun
            pass

    def SetColumns(self, columns: List[ATLColumn], repopulate=True):
        self._log.debug('SetColumns: incoming %d columns: %s', len(columns), [
            {'id': getattr(c,'id',None), 'title': getattr(c,'title',None), 'hidden': getattr(c,'hidden',None), 'list_index': getattr(c,'list_index',getattr(c,'list_column_index',None)), 'width': getattr(c,'width',None)}
            for c in columns
        ])
        # Übernehme neue Definitionen (Arbeitskopie, um Indizes/Hidden zu normalisieren)
        self.columns = list(columns)
        # Entferne existierende Spalten (robust, ohne stumm zu scheitern)
        self.Freeze()
        try:
            # In wx.dataview erwartet DeleteColumn ein DataViewColumn-Objekt, keinen Index.
            # Achtung: unsere eigene GetColumn() liefert einen Wrapper (_ColInfo).
            # Deshalb explizit die Basisklassen-Methode verwenden.
            while True:
                cnt = int(self.GetColumnCount())
                if cnt <= 0:
                    break
                col_obj = super(LoglistDV, self).GetColumn(cnt - 1)
                # Sicherheitsnetz: falls None zurückkommt, brechen wir ab
                if not col_obj:
                    break
                self.DeleteColumn(col_obj)
        except Exception as e:
            # Logge das Problem, damit keine unsichtbaren Doppel-Header entstehen
            try:
                self._log.warning('SetColumns: Fehler beim Entfernen vorhandener Spalten: %r (count=%s)', e, getattr(self, 'GetColumnCount', lambda: '?')())
            except Exception:
                pass

        align_map = {
            'left': wx.ALIGN_LEFT,
            'center': wx.ALIGN_CENTER,
            'centre': wx.ALIGN_CENTER,
            'right': wx.ALIGN_RIGHT,
        }
        # Master-Vorgabe: list_index entspricht IMMER der Listenposition (0..N-1) – unabhängig von hidden
        for idx, c in enumerate(self.columns):
            try:
                c.list_index = idx
            except Exception:
                pass
        # Sichtbare Spalten in gewünschter Reihenfolge einfügen
        visible_columns = [c for c in self.columns if not getattr(c, 'hidden', False)]
        # Reihenfolge = Master-Reihenfolge (list_index bleibt unverändert, wurde oben gesetzt)
        for vis_idx, c in enumerate(visible_columns):
            title = c.title or c.id or str(vis_idx)
            width = int(getattr(c, 'width', 100) or 100)
            align = getattr(c, 'align', 'left') or 'left'
            wx_align = align_map.get(align, wx.ALIGN_LEFT)
            col = self.AppendTextColumn(title, width=width)
            col.SetAlignment(wx_align)
            try:
                col.GetRenderer().SetAlignment(wx_align)
            except Exception:
                pass
        self._log.debug('SetColumns: built visible_count=%d, headers=%s', self.GetColumnCount(), [
            {'i': i, 'text': self.GetColumn(i).GetText(), 'w': self.GetColumn(i).GetWidth()} for i in range(self.GetColumnCount())
        ])

        if repopulate:
            self.RepopulateList()
        self.Thaw()

        # Nach dem Aufbau: Kopfzeile optisch hervorheben (fette Schrift)
        self._style_header()
        # Debug: aktueller Master-Zustand nach Aufbau
        try:
            self._log.debug('SetColumns: master columns now: %s', self._preview_column_defn_infos())
        except Exception:
            pass

    # Entfernt: SetEmptyListMsg (OLV-Kompatibilität)

    def _save_column_widths(self):
        """Liest die aktuellen Spaltenbreiten aus dem DataView-Header und speichert
        sie in den ATLColumn-Definitionen. Gibt geänderte Breiten per Debug aus."""
        for c in self.columns:
            if getattr(c, 'hidden', False):
                continue
            li = getattr(c, 'list_index', None)
            if li is None:
                continue
            try:
                if li >= super(LoglistDV, self).GetColumnCount():
                    continue
                dv_col = super(LoglistDV, self).GetColumn(li)
                if dv_col is None:
                    continue
                new_width = dv_col.GetWidth()
                old_width = getattr(c, 'width', None)
                if new_width != old_width:
                    self._log.debug('_save_column_widths: Spalte %r Breite %s -> %s',
                                    getattr(c, 'title', c.id), old_width, new_width)
                    c.width = new_width
            except Exception as e:
                self._log.warning('_save_column_widths: Fehler bei Spalte %r: %r',
                                  getattr(c, 'title', getattr(c, 'id', '?')), e)

    def RepopulateList(self):
        # Alle Items entfernen
        try:
            for i in range(self.GetItemCount() - 1, -1, -1):
                self.DeleteItem(i)
        except Exception:
            pass

        if self._filter_fn:
            self.filtered_data = list(self._filter_fn(self.all_data))
        else:
            self.filtered_data = list(self.all_data)

        if not self.columns:
            return

        # Sichtbare Spalten in Header-Reihenfolge sammeln (nur nicht-versteckte)
        vis = []  # Liste von (visible_pos, model_idx)
        for midx, c in enumerate(self.columns):
            if getattr(c, 'hidden', False):
                continue
            raw = getattr(c, 'list_index', -1)
            vpos = int(raw) if raw is not None else -1
            if vpos >= 0:
                vis.append((vpos, midx))
        vis.sort(key=lambda t: t[0])

        if len(vis) == 0:
            # self._log.debug('RepopulateList: no visible columns; filtered=%d', len(self.filtered_data))
            self.Refresh()
            self.update_statusbar()
            return

        # self._log.debug('RepopulateList: filtered=%d visible=%s', len(self.filtered_data), vis)
        for ridx, obj in enumerate(self.filtered_data):
            row_vals = [self.GetStringValueAt(obj, midx) for (_vpos, midx) in vis]
            try:
                self.AppendItem(row_vals)
            except Exception:
                # Defensive: bei Fehlformatierung eine leere Zeile anhängen
                self.AppendItem(["" for _ in row_vals])
            # if ridx < 3:
            #     self._log.debug(' row[%d]: %s', ridx, row_vals)

        self.Refresh()
        self.update_statusbar()

    def _style_header(self):
        """Versucht, die Kopfzeile per Fettschrift hervorzuheben.
        Je nach Plattform/Theme kann dies ignoriert werden.
        """
        try:
            header = getattr(self, 'GetHeaderCtrl', None)
            hdr = header() if callable(header) else None
            if hdr is None:
                return
            fnt = hdr.GetFont()
            # Vergrößere die Schrift leicht (+1 pt) und versuche zusätzlich Bold
            try:
                fnt.SetPointSize(max(1, fnt.GetPointSize() + 1))
            except Exception:
                pass
            try:
                fnt.MakeBold()
            except Exception:
                try:
                    fnt.SetWeight(wx.FONTWEIGHT_BOLD)
                except Exception:
                    pass
            hdr.SetFont(fnt)
            hdr.Refresh()
        except Exception:
            pass

    def _get_vis_columns(self):
        """Gibt sortierte Liste von (visible_pos, model_idx) für sichtbare Spalten zurück."""
        vis = []
        for midx, c in enumerate(self.columns):
            if getattr(c, 'hidden', False):
                continue
            raw = getattr(c, 'list_index', -1)
            vpos = int(raw) if raw is not None else -1
            if vpos >= 0:
                vis.append((vpos, midx))
        vis.sort(key=lambda t: t[0])
        return vis

    def _append_obj_to_view(self, obj, vis):
        """Hängt ein einzelnes Objekt direkt ans DataViewListCtrl an (kein Neuaufbau)."""
        if not vis:
            return
        row_vals = [self.GetStringValueAt(obj, midx) for (_vpos, midx) in vis]
        try:
            self.AppendItem(row_vals)
        except Exception:
            self.AppendItem(["" for _ in row_vals])

    def _trim_to_max_count(self):
        """Entfernt älteste Einträge wenn MAX_COUNT überschritten wird."""
        max_count = self._get_max_count()
        if len(self.all_data) <= max_count:
            return
        excess = len(self.all_data) - max_count
        removed = self.all_data[:excess]
        del self.all_data[:excess]
        # filtered_data ebenfalls bereinigen
        removed_set = set(id(o) for o in removed)
        new_filtered = [o for o in self.filtered_data if id(o) not in removed_set]
        if len(new_filtered) != len(self.filtered_data):
            self.filtered_data = new_filtered
            self.RepopulateList()
        else:
            self.filtered_data = new_filtered

    @staticmethod
    def _get_max_count():
        """Liest max_log_entries aus der App-Config (Fallback: MAX_COUNT)."""
        try:
            app = wx.GetApp()
            cfg = getattr(app, '_config', None)
            if cfg is not None:
                val = getattr(cfg, 'max_log_entries', None)
                if val is not None and int(val) > 0:
                    return int(val)
        except Exception:
            pass
        return MAX_COUNT

    def _autoscroll(self):
        """Scrollt zur letzten Zeile, wenn Auto-Scroll im Parent-Panel aktiviert ist."""
        try:
            panel = self.GetParent()
            chk = getattr(panel, 'chk_autoscroll', None)
            if chk is None or not chk.IsChecked():
                return
            count = self.GetItemCount()
            if count > 0:
                self.EnsureVisible(self.RowToItem(count - 1))
        except Exception:
            pass

    def AddObject(self, obj):
        self.all_data.append(obj)
        self.model_objects = self.all_data
        # Filter prüfen: nur anhängen wenn Objekt den Filter besteht
        if self._filter_fn:
            filtered = list(self._filter_fn([obj]))
            if not filtered:
                self.filtered_data = list(self._filter_fn(self.all_data))
                self._trim_to_max_count()
                self._autoscroll()
                return
        self.filtered_data.append(obj)
        self._trim_to_max_count()
        vis = self._get_vis_columns()
        self._append_obj_to_view(obj, vis)
        self._autoscroll()

    def AddObjects(self, objs):
        if not objs:
            return
        self.all_data.extend(objs)
        self.model_objects = self.all_data
        if self._filter_fn:
            self.filtered_data = list(self._filter_fn(self.all_data))
            self._trim_to_max_count()
            self.RepopulateList()
            self._autoscroll()
            return
        vis = self._get_vis_columns()
        for obj in objs:
            self.filtered_data.append(obj)
            self._append_obj_to_view(obj, vis)
        self._trim_to_max_count()
        self._autoscroll()

    def GetObjects(self):
        return list(self.filtered_data)

    def IsColumnShown(self, idx):
        try:
            c = self.columns[idx]
            return not c.hidden
        except Exception:
            return False

    class _ColInfo:
        def __init__(self, text, width, shown):
            self._t, self._w, self._s = text, width, shown
        def GetText(self):
            return self._t
        def GetWidth(self):
            return self._w
        def IsShown(self):
            return self._s

    def GetColumn(self, idx):
        if idx < 0 or idx >= self.GetColumnCount():
            return self._ColInfo(str(idx), 100, False)
        try:
            col = super().GetColumn(idx)
            title = col.GetTitle()
            width = int(col.GetWidth())
        except Exception:
            title, width = str(idx), 100
        return self._ColInfo(title, width, True)

    def GetTextValue(self, row, col):
        """Defensiver Wrapper um DataViewListCtrl.GetTextValue.
        Verhindert ungefangene Exceptions in nativen Callbacks (0xC000041D) und loggt Kontext."""
        try:
            return super().GetTextValue(row, col)
        except Exception as e:
            try:
                self._log.exception('GetTextValue failed: row=%s col=%s rows=%s cols=%s err=%r',
                                    row, col,
                                    getattr(self, 'GetItemCount', lambda: '?')(),
                                    getattr(self, 'GetColumnCount', lambda: '?')(),
                                    e)
            except Exception:
                pass
            return ''

    def SetColumnWidth(self, idx, width):
        try:
            col = super().GetColumn(idx)
            col.SetWidth(int(width))
        except Exception:
            pass

    def GetStringValueAt(self, obj, col_idx):
        if not (0 <= col_idx < len(self.columns)):
            try:
                self._log.warning('GetStringValueAt: col_idx out of range: %s (len(columns)=%s); obj keys=%s',
                                   col_idx, len(self.columns), list(obj.keys()) if isinstance(obj, dict) else type(obj))
            except Exception:
                pass
            return ''
        c = self.columns[col_idx]
        # Nur unsere eigene ATLColumn-Logik verwenden (kein OLV2-Fallback mehr)
        try:
            if hasattr(c, 'string_value') and callable(getattr(c, 'string_value')):
                val_s = str(c.string_value(obj))
                return val_s
            # Generische Auswertung analog zu LoglistCtrl.GetStringValueAt
            getter = getattr(c, 'value_getter', None)
            if callable(getter):
                val = getter(obj)
            elif isinstance(getter, str) and getter:
                if isinstance(obj, dict):
                    val = obj.get(getter)
                else:
                    val = getattr(obj, getter, None)
            else:
                key = getattr(c, 'id', None) or getattr(c, 'title', None)
                val = obj.get(key) if isinstance(obj, dict) else getattr(obj, key, obj)
        except Exception:
            val = None
        conv = getattr(c, 'string_converter', None)
        try:
            out = str(conv(val)) if callable(conv) else ('' if val is None else str(val))
            return out
        except Exception as e:
            try:
                self._log.exception('GetStringValueAt: conversion failed for col_idx=%s title=%s val=%r err=%r',
                                    col_idx, getattr(c, 'title', getattr(c, 'id', '')), val, e)
            except Exception:
                pass
            return '' if val is None else str(val)

    def get_header_strings(self, column_count):
        parts = []
        for colm in range(column_count):
            if self.IsColumnShown(colm):
                c = self.columns[colm]
                title = getattr(c, 'title', None) or getattr(c, 'id', '') or ''
                parts.append(title)
        return '\t'.join(parts)

    def get_html_table_header(self, column_count):
        header = '<tr>\n'
        for colm in range(column_count):
            if self.IsColumnShown(colm):
                column = self.GetColumn(colm)
                algn = getattr(self.columns[colm], 'align', 'left')
                header += f'<th style="text-align: {algn}">{column.GetText()}</th>'
        header += '</tr>\n'
        return header

    def on_copy_table(self, _):
        copy_text = ''
        column_count = len(self.columns)
        for obj in self.filtered_data:
            row_parts = []
            for col in range(column_count):
                if self.IsColumnShown(col):
                    row_parts.append(self.GetStringValueAt(obj, col))
            while row_parts and not row_parts[-1].strip():
                row_parts.pop()
            copy_text += '\t'.join(row_parts) + '\n'
        copy_text = f'{self.get_header_strings(column_count)}\n{copy_text}'
        copy_to_clipboard(copy_text)

    # --- Kontextmenü & Kopierhelfer --------------------------------------------------
    def _get_selected_rows(self):
        rows = []
        try:
            # Mehrfachauswahl – GetSelections() gibt die Items als Rückgabewert zurück
            items = self.GetSelections()
            for it in items:
                try:
                    r = self.ItemToRow(it)
                    if r not in rows:
                        rows.append(r)
                except Exception:
                    pass
        except Exception:
            # Einzelauswahl
            try:
                r = self.GetSelectedRow()
                if r is not None and r >= 0:
                    rows = [r]
            except Exception:
                rows = []
        return rows

    def on_copy_cell(self, row, col):
        try:
            txt = self.GetTextValue(row, col)
        except Exception:
            txt = ''
        copy_to_clipboard(txt)

    def on_copy_row(self, row):
        if 0 <= row < len(self.filtered_data):
            obj = self.filtered_data[row]
            parts = [
                self.GetStringValueAt(obj, col)
                for col in range(len(self.columns))
                if self.IsColumnShown(col)
            ]
            if parts:
                copy_to_clipboard('\t'.join(parts))

    def on_copy_column(self, col):
        copy_text = ''
        for obj in self.filtered_data:
            txt = self.GetStringValueAt(obj, col)
            copy_text += f'{txt}\n'
        column = self.GetColumn(col)
        copy_text = f'{column.GetText()}\n{copy_text}'
        copy_to_clipboard(copy_text)

    def on_copy_marked(self, _evt=None):
        rows = self._get_selected_rows()
        if not rows:
            return
        copy_text = ''
        column_count = len(self.columns)
        for row in rows:
            if 0 <= row < len(self.filtered_data):
                obj = self.filtered_data[row]
                row_parts = [
                    self.GetStringValueAt(obj, col)
                    for col in range(column_count)
                    if self.IsColumnShown(col)
                ]
                while row_parts and not row_parts[-1].strip():
                    row_parts.pop()
                copy_text += '\t'.join(row_parts) + '\n'
        copy_text = f'{self.get_header_strings(column_count)}\n{copy_text}'
        copy_to_clipboard(copy_text)

    def on_copy_marked_all_columns(self, _evt=None):
        """Markierte Zeilen kopieren – alle Spalten (auch ausgeblendete)."""
        self._log.debug('on_copy_marked_all_columns: selected rows=%s', self._get_selected_rows())
        rows = self._get_selected_rows()
        if not rows:
            return
        copy_text = ''
        column_count = len(self.columns)
        # Header aller Spalten
        header_text = '\t'.join(
            getattr(c, 'title', None) or getattr(c, 'id', '') or ''
            for c in self.columns
        )
        for row in rows:
            if 0 <= row < len(self.filtered_data):
                obj = self.filtered_data[row]
                row_parts = [
                    self.GetStringValueAt(obj, col)
                    for col in range(column_count)
                ]
                while row_parts and not row_parts[-1].strip():
                    row_parts.pop()
                copy_text += '\t'.join(row_parts) + '\n'
        copy_text = f'{header_text}\n{copy_text}'
        copy_to_clipboard(copy_text)

    def on_set_column_align(self, model_col_idx: int, align: str):
        """Setzt die Ausrichtung einer Spalte (left/center/right) und aktualisiert die Ansicht."""
        if not (0 <= model_col_idx < len(self.columns)):
            return
        try:
            # Spaltenbreiten aus dem Header sichern bevor SetColumns aufgerufen wird
            # vis_idx_map: model_idx → sichtbarer Index (Position in der sortierten Liste der nicht-versteckten Spalten)
            visible_sorted = sorted(
                [(midx, c) for midx, c in enumerate(self.columns) if not getattr(c, 'hidden', False)],
                key=lambda t: getattr(t[1], 'list_index', 0)
            )
            vis_idx_map = {midx: vis_pos for vis_pos, (midx, _c) in enumerate(visible_sorted)}
            for midx, c in enumerate(self.columns):
                vis_pos = vis_idx_map.get(midx)
                if vis_pos is not None:
                    try:
                        col_obj = super(LoglistDV, self).GetColumn(vis_pos)
                        w = int(col_obj.GetWidth())
                        if w > 0:
                            c.width = w
                    except Exception:
                        pass
        except Exception:
            pass
        self.columns[model_col_idx].align = align
        self.SetColumns(self.columns, repopulate=True)
        try:
            pm = persist.PersistenceManager.Get()
            pm.Save(self)
        except Exception:
            pass

    def _visible_to_model(self, idx_visible: int) -> int:
        # Akzeptiere sowohl int als auch dv.DataViewColumn
        try:
            if isinstance(idx_visible, dv.DataViewColumn):
                try:
                    idx_visible = int(self.GetColumnPosition(idx_visible))
                except Exception:
                    idx_visible = -1
        except Exception:
            pass
        if idx_visible is None:
            return -1
        try:
            if int(idx_visible) < 0:
                return -1
        except Exception:
            return -1
        # 1) Mapping: sichtbarer Index → Model-Index
        # Sichtbare Spalten nach list_index sortieren, dann Position = sichtbarer Index
        visible = sorted(
            [(midx, c) for midx, c in enumerate(self.columns) if not getattr(c, 'hidden', False)],
            key=lambda t: getattr(t[1], 'list_index', 0)
        )
        if 0 <= int(idx_visible) < len(visible):
            return visible[int(idx_visible)][0]
        # 2) Fallback über Spaltentitel-Vergleich
        try:
            col_info = self.GetColumn(int(idx_visible))
            title = col_info.GetText()
            for midx, c in enumerate(self.columns):
                if (c.title or c.id or '') == title:
                    return midx
        except Exception:
            pass
        self._log.warning('_visible_to_model: no map for visible=%s', idx_visible)
        return -1

    def on_header_context_menu(self, event):
        # Position → sichtbare Spalte bestimmen
        pos = event.GetPosition()
        # Header liefert Spaltenindex oft direkt
        try:
            visible_col = event.GetColumn()
        except Exception:
            # Fallback via HitTest nahe Headerbereich
            try:
                client = self.ScreenToClient(pos)
                _item, visible_col = self.HitTest(client)
            except Exception:
                visible_col = -1
        vc = self._normalize_visible_col(visible_col)
        self._log.debug('on_header_context_menu: pos=%s vis_col(raw)=%s -> vis_col=%s', tuple(pos), repr(visible_col), vc)
        self._show_header_menu(vc)

    def on_control_context_menu(self, event):
        # Generischer Kontextmenü-Handler: unterscheide Header-/Zellbereich via HitTest
        try:
            pos = event.GetPosition()
        except Exception:
            pos = wx.GetMousePosition()
        try:
            client = self.ScreenToClient(pos)
        except Exception:
            client = wx.Point(0, 0)
        try:
            item, col = self.HitTest(client)
        except Exception:
            item, col = (None, -1)
        try:
            is_ok = item.IsOk()
        except Exception:
            is_ok = False
        if not is_ok:
            vc = self._normalize_visible_col(col)
            self._log.debug('on_control_context_menu(Header): vis_col=%s', vc)
            self._show_header_menu(vc)
            return
        # Sonst normales Item-Menü aufrufen
        fake_evt = type('E', (), {'GetPosition': lambda self_: pos})()
        self.on_context_menu(fake_evt)

    def on_context_menu(self, event):
        self._log.debug('on_context_menu: pos=%s', tuple(event.GetPosition()))
        pos = event.GetPosition()
        # Zuerst Item direkt aus dem DataView-Event holen (EVT_DATAVIEW_ITEM_CONTEXT_MENU)
        item = None
        visible_col = -1
        try:
            item = event.GetItem()
        except Exception:
            item = None
        try:
            dvc = event.GetDataViewColumn()
            visible_col = self._normalize_visible_col(dvc)
        except Exception:
            visible_col = -1
        # Fallback: HitTest wenn kein Item aus Event
        try:
            is_ok = item.IsOk()
        except Exception:
            is_ok = False
        if not is_ok:
            try:
                client_pt = self.ScreenToClient(pos)
            except Exception:
                client_pt = wx.GetMousePosition()
                try:
                    client_pt = self.ScreenToClient(client_pt)
                except Exception:
                    client_pt = wx.Point(0, 0)
            try:
                item, visible_col = self.HitTest(client_pt)
            except Exception:
                item, visible_col = (None, -1)
            try:
                is_ok = item.IsOk()
            except Exception:
                is_ok = False
        # Wenn kein Item getroffen → Header-Menü
        if not is_ok:
            vc = self._normalize_visible_col(visible_col)
            self._log.debug('on_context_menu(Header): vis_col=%s', vc)
            self._show_header_menu(vc)
            return

        row = self.ItemToRow(item)
        model_col = self._visible_to_model(self._normalize_visible_col(visible_col))
        mn = wx.Menu()
        cp_tbl = mn.Append(ID_COPY_TABLE, 'Tabelle kopieren')
        cp_mkd_all = mn.Append(ID_COPY_MARKED_ALL, 'Markierte Zeilen kopieren')
        cp_cell = mn.Append(ID_COPY_CELL, 'Zelle kopieren')
        mn.AppendSeparator()
        exp_tbl_sub = wx.Menu()
        exp_tbl_sub.Append(ID_EXPORT_TABLE_CSV, 'CSV (Komma-getrennt)')
        exp_tbl_sub.Append(ID_EXPORT_TABLE_TSV, 'TSV (Tab-getrennt)')
        exp_tbl_sub.Append(ID_EXPORT_TABLE_XLSX, 'Excel (*.xlsx)')
        exp_tbl_sub.Append(ID_EXPORT_TABLE_ODS, 'ODF-Tabelle (*.ods)')
        exp_tbl_sub.Append(ID_EXPORT_TABLE_PDF,  'PDF-Dokument (*.pdf)')
        mn.AppendSubMenu(exp_tbl_sub, 'Tabelle exportieren')
        exp_mkd_sub = wx.Menu()
        exp_mkd_sub.Append(ID_EXPORT_MARKED_CSV, 'CSV (Komma-getrennt)')
        exp_mkd_sub.Append(ID_EXPORT_MARKED_TSV, 'TSV (Tab-getrennt)')
        exp_mkd_sub.Append(ID_EXPORT_MARKED_XLSX, 'Excel (*.xlsx)')
        exp_mkd_sub.Append(ID_EXPORT_MARKED_ODS, 'ODF-Tabelle (*.ods)')
        exp_mkd_sub.Append(ID_EXPORT_MARKED_PDF, 'PDF-Dokument (*.pdf)')
        mn.AppendSubMenu(exp_mkd_sub, 'Markierte Zeilen exportieren')
        mn.AppendSeparator()
        mn.Append(ID_EDIT_COL, 'Spalten bearbeiten...')
        hide = mn.Append(ID_HIDE_COL, 'Spalte ausblenden')
        align_sub = wx.Menu()
        align_sub.Append(ID_COL_ALIGN_LEFT, 'Linksbündig')
        align_sub.Append(ID_COL_ALIGN_CENTER, 'Zentriert')
        align_sub.Append(ID_COL_ALIGN_RIGHT, 'Rechtsbündig')
        align_item = mn.AppendSubMenu(align_sub, 'Spaltenausrichtung')

        if visible_col < 0:
            hide.Enable(False)
        if model_col < 0:
            align_item.Enable(False)

        self.Bind(wx.EVT_MENU, lambda evt: self.do_edit_columns(), id=ID_EDIT_COL)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_copy_cell(row, visible_col), id=ID_COPY_CELL)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_copy_table(None), id=ID_COPY_TABLE)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_copy_marked_all_columns(None), id=ID_COPY_MARKED_ALL)
        self.Bind(wx.EVT_MENU, lambda evt: self._on_hide_column_model(model_col), id=ID_HIDE_COL)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_set_column_align(model_col, 'left'), id=ID_COL_ALIGN_LEFT)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_set_column_align(model_col, 'center'), id=ID_COL_ALIGN_CENTER)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_set_column_align(model_col, 'right'), id=ID_COL_ALIGN_RIGHT)
        self.Bind(wx.EVT_MENU, lambda evt: self.export_table(0), id=ID_EXPORT_TABLE_CSV)
        self.Bind(wx.EVT_MENU, lambda evt: self.export_table(1), id=ID_EXPORT_TABLE_TSV)
        self.Bind(wx.EVT_MENU, lambda evt: self.export_table(2), id=ID_EXPORT_TABLE_XLSX)
        self.Bind(wx.EVT_MENU, lambda evt: self.export_table(3), id=ID_EXPORT_TABLE_ODS)
        self.Bind(wx.EVT_MENU, lambda evt: self.export_table(4), id=ID_EXPORT_TABLE_PDF)
        self.Bind(wx.EVT_MENU, lambda evt: self.export_marked(0), id=ID_EXPORT_MARKED_CSV)
        self.Bind(wx.EVT_MENU, lambda evt: self.export_marked(1), id=ID_EXPORT_MARKED_TSV)
        self.Bind(wx.EVT_MENU, lambda evt: self.export_marked(2), id=ID_EXPORT_MARKED_XLSX)
        self.Bind(wx.EVT_MENU, lambda evt: self.export_marked(3), id=ID_EXPORT_MARKED_ODS)
        self.Bind(wx.EVT_MENU, lambda evt: self.export_marked(4), id=ID_EXPORT_MARKED_PDF)
        self.PopupMenu(mn)
        mn.Destroy()

    def _show_header_menu(self, visible_col: int):
        self._log.debug('_show_header_menu: visible_col=%d', visible_col)
        model_col = self._visible_to_model(visible_col)
        has_data = self.GetItemCount() > 0
        mn = wx.Menu()
        if has_data:
            cp_tbl = mn.Append(ID_COPY_TABLE, 'Tabelle kopieren')
            cp_mkd_all = mn.Append(ID_COPY_MARKED_ALL, 'Markierte Zeilen kopieren')
            mn.AppendSeparator()
            exp_tbl_sub = wx.Menu()
            exp_tbl_sub.Append(ID_EXPORT_TABLE_CSV, 'CSV (Komma-getrennt)')
            exp_tbl_sub.Append(ID_EXPORT_TABLE_TSV, 'TSV (Tab-getrennt)')
            exp_tbl_sub.Append(ID_EXPORT_TABLE_XLSX, 'Excel (*.xlsx)')
            exp_tbl_sub.Append(ID_EXPORT_TABLE_ODS, 'ODF-Tabelle (*.ods)')
            exp_tbl_sub.Append(ID_EXPORT_TABLE_PDF,  'PDF-Dokument (*.pdf)')
            mn.AppendSubMenu(exp_tbl_sub, 'Tabelle exportieren')
            exp_mkd_sub = wx.Menu()
            exp_mkd_sub.Append(ID_EXPORT_MARKED_CSV, 'CSV (Komma-getrennt)')
            exp_mkd_sub.Append(ID_EXPORT_MARKED_TSV, 'TSV (Tab-getrennt)')
            exp_mkd_sub.Append(ID_EXPORT_MARKED_XLSX, 'Excel (*.xlsx)')
            exp_mkd_sub.Append(ID_EXPORT_MARKED_ODS, 'ODF-Tabelle (*.ods)')
            exp_mkd_sub.Append(ID_EXPORT_MARKED_PDF, 'PDF-Dokument (*.pdf)')
            mn.AppendSubMenu(exp_mkd_sub, 'Markierte Zeilen exportieren')
            mn.AppendSeparator()
        mn.Append(ID_EDIT_COL, 'Spalten bearbeiten...')
        hide = mn.Append(ID_HIDE_COL, 'Spalte ausblenden')
        align_sub = wx.Menu()
        align_sub.Append(ID_COL_ALIGN_LEFT, 'Linksbündig')
        align_sub.Append(ID_COL_ALIGN_CENTER, 'Zentriert')
        align_sub.Append(ID_COL_ALIGN_RIGHT, 'Rechtsbündig')
        align_item = mn.AppendSubMenu(align_sub, 'Spaltenausrichtung')
        if visible_col < 0:
            hide.Enable(False)
        if model_col < 0:
            align_item.Enable(False)
        self.Bind(wx.EVT_MENU, lambda evt: self.do_edit_columns(), id=ID_EDIT_COL)
        self.Bind(wx.EVT_MENU, lambda evt: self._on_hide_column_model(model_col), id=ID_HIDE_COL)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_set_column_align(model_col, 'left'), id=ID_COL_ALIGN_LEFT)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_set_column_align(model_col, 'center'), id=ID_COL_ALIGN_CENTER)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_set_column_align(model_col, 'right'), id=ID_COL_ALIGN_RIGHT)
        if has_data:
            self.Bind(wx.EVT_MENU, lambda evt: self.export_table(0), id=ID_EXPORT_TABLE_CSV)
            self.Bind(wx.EVT_MENU, lambda evt: self.export_table(1), id=ID_EXPORT_TABLE_TSV)
            self.Bind(wx.EVT_MENU, lambda evt: self.export_table(2), id=ID_EXPORT_TABLE_XLSX)
            self.Bind(wx.EVT_MENU, lambda evt: self.export_table(3), id=ID_EXPORT_TABLE_ODS)
            self.Bind(wx.EVT_MENU, lambda evt: self.export_table(4), id=ID_EXPORT_TABLE_PDF)
            self.Bind(wx.EVT_MENU, lambda evt: self.export_marked(0), id=ID_EXPORT_MARKED_CSV)
            self.Bind(wx.EVT_MENU, lambda evt: self.export_marked(1), id=ID_EXPORT_MARKED_TSV)
            self.Bind(wx.EVT_MENU, lambda evt: self.export_marked(2), id=ID_EXPORT_MARKED_XLSX)
            self.Bind(wx.EVT_MENU, lambda evt: self.export_marked(3), id=ID_EXPORT_MARKED_ODS)
            self.Bind(wx.EVT_MENU, lambda evt: self.export_marked(4), id=ID_EXPORT_MARKED_PDF)
            self.Bind(wx.EVT_MENU, lambda evt: self.on_copy_table(None), id=ID_COPY_TABLE)
            self.Bind(wx.EVT_MENU, lambda evt: self.on_copy_marked_all_columns(None), id=ID_COPY_MARKED_ALL)
        self.PopupMenu(mn)
        mn.Destroy()

    def _normalize_visible_col(self, col) -> int:
        """Normalisiert einen von Events gelieferten Spaltenbezug auf einen int-Index.
        Akzeptiert bereits-ints oder dv.DataViewColumn und gibt -1 bei Fehlern zurück."""
        try:
            if isinstance(col, int):
                return col
        except Exception:
            pass
        # dv.DataViewColumn → Position ermitteln
        try:
            if isinstance(col, dv.DataViewColumn):
                return int(self.GetColumnPosition(col))
        except Exception:
            pass
        return -1


    def _on_hide_column_model(self, model_idx: int):
        self._log.debug('_on_hide_column_model: model_idx=%s', model_idx)
        # Debug PRE: aktuelle Spalten-Infos vor der Änderung (Vorschau wie column_defn_infos)
        try:
            self._log.debug('[Hide.RClick] PRE column_defn_infos: %s', self._preview_column_defn_infos())
        except Exception:
            pass
        if 0 <= model_idx < len(self.columns):
            try:
                # Spaltenbreiten aus dem Header sichern bevor SetColumns aufgerufen wird
                visible_sorted = sorted(
                    [(midx, c) for midx, c in enumerate(self.columns) if not getattr(c, 'hidden', False)],
                    key=lambda t: getattr(t[1], 'list_index', 0)
                )
                vis_idx_map = {midx: vis_pos for vis_pos, (midx, _c) in enumerate(visible_sorted)}
                for midx, c in enumerate(self.columns):
                    vis_pos = vis_idx_map.get(midx)
                    if vis_pos is not None:
                        try:
                            col_obj = super(LoglistDV, self).GetColumn(vis_pos)
                            w = int(col_obj.GetWidth())
                            if w > 0:
                                c.width = w
                        except Exception:
                            pass
            except Exception:
                pass
            try:
                # Master-Ansatz: Reihenfolge bleibt erhalten, nur hidden toggeln
                self.columns[model_idx].hidden = True
            except Exception:
                pass
            self.SetColumns(self.columns, repopulate=True)
            # Debug MID: nach SetColumns, aber vor Persistenz
            try:
                self._log.debug('[Hide.RClick] MID column_defn_infos: %s', self._preview_column_defn_infos())
            except Exception:
                pass
            # Persistenz anstoßen
            try:
                pm = persist.PersistenceManager.Get()
                pm.Save(self)
            except Exception:
                pass
        # Debug POST: nach Persist.Save() (Save loggt zusätzlich die finalen Infos)
        try:
            self._log.debug('[Hide.RClick] POST (after Save) column_defn_infos: %s', self._preview_column_defn_infos())
        except Exception:
            pass

    # --- Spalten-Dialog (angepasst) ---------------------------------------------------
    def do_edit_columns(self):
        # self.columns ist bereits in Master-Reihenfolge (SetColumns pflegt sie)
        dlg = ColumnsDialog(self)
        pm = persist.PersistenceManager.Get()
        pm.RegisterAndRestore(dlg)
        rc = dlg.ShowModal()
        pm.SaveAndUnregister(dlg)
        dlg.Destroy()
        if rc != wx.ID_OK:
            return
        column_defs = dlg.get_column_defs()
        self.SetColumns(column_defs, repopulate=True)
        # Persistieren
        try:
            pm.Save(self)
        except Exception:
            pass

    def on_clear(self, event=None):
        if event:
            event.Skip()
        try:
            for i in range(self.GetItemCount() - 1, -1, -1):
                self.DeleteItem(i)
        except Exception:
            pass
        self.all_data.clear()
        self.filtered_data.clear()
        self.model_objects = self.all_data
        self.dirty = False
        self.update_statusbar()
        self.mark_page_unchanged()

    def on_new_entry(self, event):
        if isinstance(event.item, list):
            self.AddObjects(event.item)
        else:
            self.AddObject(event.item)
        self.update_statusbar()
        if not self.dirty:
            self.dirty = True
            self.mark_page_changed()
        event.Skip()

    def update_statusbar(self):
        try:
            self.statusbar.SetStatusText(f'{self.GetItemCount()} / {len(self.model_objects)}', 1)
        except Exception:
            pass

    def mark_page_unchanged(self):
        self.QueueEvent(NBPageUnchanged(page=self.parent, id=0))

    def mark_page_changed(self):
        self.QueueEvent(NBPageChanged(page=self.parent, id=0))

    def _all_columns_data(self, data_objects):
        """Gibt Header und Zeilen für alle Spalten zurück."""
        column_count = len(self.columns)
        header = [
            getattr(c, 'title', None) or getattr(c, 'id', '') or ''
            for c in self.columns
        ]
        rows = [
            [self.GetStringValueAt(obj, col) for col in range(column_count)]
            for obj in data_objects
        ]
        return header, rows

    def _pdf_columns_data(self, data_objects, pdf_columns):
        """Gibt Header und Zeilen für die PDF-Export-Spalten zurück.
        pdf_columns ist eine eigene Kopie der Spalten aus PdfMetaDialog.
        Nur nicht-versteckte Spalten werden exportiert.
        Die Reihenfolge der pdf_columns wird respektiert (inkl. Verschiebungen im Dialog)."""
        visible = [
            c for c in pdf_columns
            if not getattr(c, 'hidden', False)
        ]
        header = [
            getattr(c, 'title', None) or getattr(c, 'id', '') or ''
            for c in visible
        ]
        rows = [
            [c.string_value(obj) for c in visible]
            for obj in data_objects
        ]
        return header, rows

    def _write_export(self, path, filter_idx, header, rows, meta=None):
        """Schreibt header+rows in das durch filter_idx gewählte Format."""
        if filter_idx == 0:  # CSV
            with open(path, 'w', newline='', encoding='utf-8-sig') as fh:
                writer = csv.writer(fh, delimiter=',', quoting=csv.QUOTE_ALL)
                writer.writerow(header)
                writer.writerows(rows)
        elif filter_idx == 1:  # TSV
            with open(path, 'w', newline='', encoding='utf-8-sig') as fh:
                writer = csv.writer(fh, delimiter='\t', quoting=csv.QUOTE_ALL)
                writer.writerow(header)
                writer.writerows(rows)
        elif filter_idx == 2:  # XLSX
            wb = Workbook()
            ws = wb.active
            ws.append(header)
            for row in rows:
                ws.append(row)
            wb.save(path)
        elif filter_idx == 3:  # ODS
            doc = odfdo.Document('spreadsheet')
            table = odfdo.Table('Ereignisliste')
            doc.body.clear()
            doc.body.append(table)
            for data_row in [header] + rows:
                odf_row = odfdo.Row()
                for cell_val in data_row:
                    odf_row.append(odfdo.Cell(cell_val))
                table.append(odf_row)
            doc.save(path)
        elif filter_idx == 4:  # PDF
            export_pdf(path, header, rows,
                       meta_title=meta.get('title', ''),
                       meta_subject=meta.get('subject', ''),
                       meta_author=meta.get('author', ''),
                       pdf_columns=meta.get('pdf_columns'))

    def _ask_export_path(self, filter_idx):
        """Zeigt FileDialog und gibt (path, filter_idx) zurück oder (None, None) bei Abbruch."""
        exts = ['.csv', '.tsv', '.xlsx', '.ods', '.pdf']
        dlg = wx.FileDialog(
            parent=None,
            message='Ereignisliste exportieren',
            wildcard=WILDCARD_SAVE,
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT
        )
        dlg.SetFilterIndex(filter_idx)
        rc = dlg.ShowModal()
        path = dlg.GetPath()
        chosen_idx = dlg.GetFilterIndex()
        dlg.Destroy()
        if rc != wx.ID_OK:
            return None, None
        chosen_ext = exts[chosen_idx]
        if not path.lower().endswith(chosen_ext):
            path += chosen_ext
        return path, chosen_idx

    def _read_ui_col_widths(self):
        """Sichert die aktuellen UI-Spaltenbreiten ins Model und gibt ein
        Dict {col_name: width_px} für alle sichtbaren Spalten zurück."""
        self._save_column_widths()
        return {
            getattr(c, 'id', ''): c.width
            for c in self.columns
            if not getattr(c, 'hidden', False) and getattr(c, 'id', '') and getattr(c, 'width', None)
        }

    def _ask_pdf_meta(self):
        """Zeigt PdfMetaDialog und gibt meta-Dict zurück oder None bei Abbruch."""
        cfg = wx.GetApp().GetTopWindow().config
        author = getattr(cfg, 'pdf_author', '') or get_default_author()
        title = getattr(cfg, 'pdf_title', '')
        subject = getattr(cfg, 'pdf_subject', '')
        # Aktuelle UI-Spaltenbreiten lesen (vor dem Dialog)
        ui_widths = self._read_ui_col_widths()
        # Device-Key und gespeicherte Hidden-Flags laden
        devices = wx.GetApp().GetTopWindow().devices
        device_key = devices.get_name() or ''
        col_order = getattr(cfg, 'pdf_columns_hidden', {}).get(device_key, None)
        dlg = PdfMetaDialog(self, self, title=title, subject=subject, author=author,
                            device_key=device_key, hidden_map=col_order, ui_widths=ui_widths)
        rc = dlg.ShowModal()
        if rc == wx.ID_OK:
            meta = {
                'title':      dlg.meta_title,
                'subject':    dlg.meta_subject,
                'author':     dlg.meta_author,
                'pdf_columns': dlg.pdf_columns,
            }
            cfg.pdf_author = meta['author']
            # Spaltenreihenfolge und Hidden-Flags pro Device speichern
            # Breite: UI-Breite bevorzugen (aktuelle Loglist-Spaltenbreite), Fallback auf ATLColumn.width
            if device_key:
                col_order = [
                    {'id': getattr(c, 'id', ''), 'hidden': getattr(c, 'hidden', False),
                     'width': ui_widths.get(getattr(c, 'id', ''), getattr(c, 'width', None))}
                    for c in dlg.pdf_columns
                    if getattr(c, 'id', '')
                ]
                if not hasattr(cfg, 'pdf_columns_hidden') or not isinstance(cfg.pdf_columns_hidden, dict):
                    cfg.pdf_columns_hidden = {}
                cfg.pdf_columns_hidden[device_key] = col_order
            cfg.save()
        else:
            meta = None
        dlg.Destroy()
        return meta

    def export_table(self, filter_idx: int):
        """Exportiert die gesamte (gefilterte) Tabelle – alle Spalten."""
        meta = {}
        if filter_idx == 4:
            meta = self._ask_pdf_meta()
            if meta is None:
                return
        path, chosen_idx = self._ask_export_path(filter_idx)
        if path is None:
            return
        if chosen_idx == 4 and meta and 'pdf_columns' in meta:
            header, rows = self._pdf_columns_data(self.filtered_data, meta['pdf_columns'])
        else:
            header, rows = self._all_columns_data(self.filtered_data)
        self._write_export(path, chosen_idx, header, rows, meta=meta)

    def export_marked(self, filter_idx: int):
        """Exportiert die markierten Zeilen – alle Spalten."""
        selected_rows = self._get_selected_rows()
        if not selected_rows:
            return
        meta = {}
        if filter_idx == 4:
            meta = self._ask_pdf_meta()
            if meta is None:
                return
        path, chosen_idx = self._ask_export_path(filter_idx)
        if path is None:
            return
        data_objects = [
            self.filtered_data[r]
            for r in selected_rows
            if 0 <= r < len(self.filtered_data)
        ]
        if chosen_idx == 4 and meta and 'pdf_columns' in meta:
            header, rows = self._pdf_columns_data(data_objects, meta['pdf_columns'])
        else:
            header, rows = self._all_columns_data(data_objects)
        self._write_export(path, chosen_idx, header, rows, meta=meta)

    def save_as(self):
        """Speichert die gesamte Tabelle (alle Spalten) – öffnet FileDialog."""
        self.export_table(0)


class ObjectListViewHandler(AbstractHandler):
    """ Persistance Handler for an ObjectListView. """

    def __init__(self, persistent_object):
        super().__init__(persistent_object)

    def Save(self):
        list_ctrl = self._window

        columns = list_ctrl.GetColumnsDefn()
        if not columns:
            return True

        # Wenn aktuell noch keine Header-Spalten existieren (z. B. früher
        # Aufruf während der Initialisierung), NICHT speichern, um einen
        # fehlerhaften "alles versteckt"-Zustand zu vermeiden.
        try:
            if int(list_ctrl.GetColumnCount()) == 0:
                return True
        except Exception:
            pass

        visible: List = []
        hidden: List = []
        for c in columns:
            try:
                if not getattr(c, 'hidden', False):
                    visible.append(c)
                else:
                    hidden.append(c)
            except Exception:
                pass
        try:
            list_ctrl._dbg('[Persist.Save] sichtbare=%s, versteckte=%s',
                           [getattr(c, 'id', '?') for c in visible],
                           [getattr(c, 'id', '?') for c in hidden])
        except Exception:
            pass

        # Sicherheitsnetz: Wenn aus irgendeinem Grund keine sichtbaren Spalten
        # erkannt werden, Persistenz nicht mit "alles versteckt" überschreiben.
        # In diesem Fall speichern wir gar nicht und behalten den letzten guten
        # Stand bei.
        if len(visible) == 0 and len(columns) > 0:
            return True

        # Reihenfolge aus columns-Liste beibehalten (Master-Reihenfolge)
        col_order = {id(c): i for i, c in enumerate(columns)}
        ordered_for_save = sorted(visible + hidden, key=lambda c: col_order.get(id(c), 9999))

        column_defn_info: List[Dict] = []

        # vis_idx_map: model_idx → sichtbarer Index (Position in der sortierten Liste der nicht-versteckten Spalten)
        _visible_sorted_save = sorted(
            [(midx, col) for midx, col in enumerate(columns) if not getattr(col, 'hidden', False)],
            key=lambda t: getattr(t[1], 'list_index', 0)
        )
        _vis_idx_map_save = {midx: vis_pos for vis_pos, (midx, _col) in enumerate(_visible_sorted_save)}

        for c_defn in ordered_for_save:
            # Hidden-Status strikt aus Master übernehmen
            is_hidden = bool(getattr(c_defn, 'hidden', False))
            # Titel bevorzugt aus Master
            column_title = getattr(c_defn, 'title', getattr(c_defn, 'id', ''))
            # Breite: wenn sichtbar, versuche Header-Breite anhand sichtbarer Position; sonst Master-Breite
            column_width = int(getattr(c_defn, 'width', 100) or 100)
            if not is_hidden:
                midx_of_cdefn = next((i for i, col in enumerate(columns) if col is c_defn), None)
                vis_pos = _vis_idx_map_save.get(midx_of_cdefn, -1)
                if vis_pos is not None and vis_pos >= 0:
                    # Direkt am Control lesen (ListCtrl: GetColumnWidth, DataView: GetColumn(...).GetWidth())
                    w_val = None
                    try:
                        w_val = int(getattr(list_ctrl, 'GetColumnWidth')(vis_pos))
                    except Exception:
                        pass
                    if w_val is None:
                        try:
                            col_info = getattr(list_ctrl, 'GetColumn')(vis_pos)
                            # DataView-Wrapper hat GetWidth(); echte DV‑Column ggf. auch
                            try:
                                w_val = int(col_info.GetWidth())
                            except Exception:
                                w_val = None
                        except Exception:
                            w_val = None
                    if isinstance(w_val, int) and w_val > 0:
                        column_width = w_val

            d = c_defn.to_dict()
            d['title'] = column_title
            d['width'] = column_width
            column_defn_info.append(d)

        try:
            list_ctrl._dbg('[Persist.Save] Speichere column_defn_infos: %s', column_defn_info)
        except Exception:
            pass
        self._pObject.SaveValue('column_defn_infos', column_defn_info)
        return True

    def Restore(self):
        list_ctrl = self._window

        column_defn_infos: List[Dict] = self._pObject.RestoreValue('column_defn_infos')
        if not column_defn_infos:
            return False
        try:
            list_ctrl._dbg('[Persist.Restore] Gelesene column_defn_infos: %s', column_defn_infos)
        except Exception:
            pass

        # Map bestehender Definitionen nach Name (ATLColumn bevorzugt)
        current_columns = list_ctrl.GetColumnsDefn()
        by_name = {getattr(c, 'id', None): c for c in current_columns}

        ordered_columns: List = []
        seen = set()
        for c_info in column_defn_infos:
            name = c_info.get('id')
            c = by_name.get(name)
            if not c:
                # Neue Spalte anlegen
                c = ATLColumn(id=name or 'col', title=c_info.get('title', name or 'col'))
            seen.add(name)
            # Felder übernehmen
            c.title = c_info.get('title', c.title)
            c.align = c_info.get('align', c.align)
            c.width = int(c_info.get('width', c.width) or c.width)
            c.hidden = bool(c_info.get('hidden', c.hidden))
            c.list_index = int(c_info.get('list_index', -1 if c.hidden else c.list_index))
            c.min_width = int(c_info.get('minimum_width', c_info.get('min_width', getattr(c, 'min_width', -1))))
            c.max_width = int(c_info.get('maximum_width', c_info.get('max_width', getattr(c, 'max_width', -1))))
            vg = c_info.get('value_getter', None)
            if isinstance(vg, str):
                c.value_getter = vg
            sc = c_info.get('string_converter', None)
            if isinstance(sc, str):
                c.string_converter = sc
            ordered_columns.append(c)

        # Nicht gespeicherte Spalten anhängen
        for c in current_columns:
            name = getattr(c, 'id', None)
            if name and name not in seen:
                ordered_columns.append(c)

        # Sicherheitsnetz: Falls alle Spalten als "hidden" markiert sind,
        # ist die Persistenz offensichtlich korrupt bzw. aus leerem Header
        # entstanden. In diesem Fall alle Spalten sichtbar machen, damit die
        # Anwendung wieder nutzbar ist.
        try:
            if ordered_columns and all(getattr(c, 'hidden', False) for c in ordered_columns):
                for c in ordered_columns:
                    c.hidden = False
        except Exception:
            pass

        try:
            list_ctrl._dbg('[Persist.Restore] Anwenden von ordered_columns: %s',
                           [
                               {
                                   'id': getattr(c,'id','?'),
                                   'title': getattr(c,'title',''),
                                   'hidden': bool(getattr(c,'hidden', False)),
                                   'width': int(getattr(c,'width',-1) or -1)
                               } for c in ordered_columns
                           ])
        except Exception:
            pass
        list_ctrl.SetColumns(ordered_columns, repopulate=True)
        # Erzwinge die gespeicherten Breiten explizit, da wx beim Einfügen
        # Breiten anpassen kann. Wir setzen nach dem Aufbau jede sichtbare Spalte
        # erneut auf die definierte Breite.
        try:
            visible_defs = [c for c in ordered_columns if getattr(c, 'hidden', False) is False]
            # vis_idx_map: model_idx → sichtbarer Index (Position in der sortierten Liste der nicht-versteckten Spalten)
            visible_sorted_r = sorted(
                [(midx, col) for midx, col in enumerate(ordered_columns) if not getattr(col, 'hidden', False)],
                key=lambda t: getattr(t[1], 'list_index', 0)
            )
            vis_idx_map_r = {midx: vis_pos for vis_pos, (midx, _col) in enumerate(visible_sorted_r)}
            for c in visible_defs:
                midx_r = next((i for i, col in enumerate(ordered_columns) if col is c), None)
                vi = vis_idx_map_r.get(midx_r, -1)
                if vi is not None and vi >= 0:
                    w = int(getattr(c, 'width', 100) or 100)
                    # Optional: Mindest-/Maximalbreite beachten
                    try:
                        mn = int(getattr(c, 'minimum_width', -1))
                        if mn > 0:
                            w = max(w, mn)
                    except Exception:
                        pass
                    try:
                        mx = int(getattr(c, 'maximum_width', -1))
                        if mx > 0:
                            w = min(w, mx)
                    except Exception:
                        pass
                    try:
                        list_ctrl.SetColumnWidth(vi, w)
                    except Exception:
                        pass
        except Exception:
            pass
        try:
            list_ctrl._dump_header_state('persist.restore/after_setcolumns')
        except Exception:
            pass
        return True

    def GetKind(self):
        return 'LoglistDV'
