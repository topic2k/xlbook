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

_log = logging.getLogger(__name__)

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
ID_COL_FILTER = wx.NewIdRef()
ID_COL_FILTER_CLEAR = wx.NewIdRef()
ID_COL_FILTER_CLEAR_ALL = wx.NewIdRef()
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


class FilterBarPanel(wx.Panel):
    """Schmale Leiste über der LogList mit pro sichtbarer Spalte einem
    Filter-Button (▾) und einer Checkbox „Filter aktiv“.

    - Button öffnet den AutoFilter-Dialog der zugehörigen Modell-Spalte.
    - Checkbox ist nur angehakt, wenn ein Filter aktiv ist; beim Abhaken
      wird der Filter für diese Spalte gelöscht (kein Merken des letzten
      Filterzustands).
    - Spaltenpositionen/-breiten werden aus `LoglistDV` gespiegelt und
      bei `EVT_SCROLLWIN` der LogList sowie über IDLE synchron gehalten.
    """

    BAR_HEIGHT = 26

    def __init__(self, parent, loglist):
        super().__init__(parent, name='FilterBarPanel')
        self._loglist = loglist
        # Pro sichtbarer Spalten-Position: (panel_cell, btn, chk, model_idx)
        self._cells: list = []
        self.SetMinSize((-1, self.BAR_HEIGHT))
        self.SetBackgroundColour(loglist.GetBackgroundColour())
        # X-Offset durch horizontales Scrollen der LogList
        self._x_offset = 0
        # Zuletzt vom EVT_SCROLLWIN gemeldete H-Scroll-Position (Scroll-Units).
        # Auf wxMSW liefert weder mw.GetPosition() noch mw.GetScrollPos()
        # einen brauchbaren Wert — die Event-Position ist die einzig
        # zuverlässige Quelle.
        self._scroll_pos = 0
        # Größter je gesehener EVT_SCROLLWIN-Pos-Wert; dient als Anker für
        # die Pixel-pro-Unit-Skalierung in `_pixels_per_unit()`.
        self._scroll_max = 0
        # Letzter Sync-Hash, um unnötige Rebuilds zu vermeiden
        self._last_sync_sig = None
        self.SetToolTip('Autofilter')

        # Sync-Hooks an LogList (DataViewCtrl) und sein inneres MainWindow.
        # Wichtig: bei `wx.dataview.DataViewCtrl` scrollt das innere
        # MainWindow horizontal; der DV-Ctrl selbst feuert nicht zuverlässig
        # `EVT_SCROLLWIN`. Daher zusätzlich am MainWindow lauschen.
        for target in self._sync_event_targets():
            try:
                target.Bind(wx.EVT_SCROLLWIN, self._on_loglist_scroll)
            except Exception:
                pass
            try:
                target.Bind(wx.EVT_SIZE, self._on_loglist_size)
            except Exception:
                pass
            try:
                target.Bind(wx.EVT_MOUSEWHEEL, self._on_loglist_wheel)
            except Exception:
                pass
        self.Bind(wx.EVT_PAINT, self._on_paint)

    def _sync_event_targets(self):
        targets = [self._loglist]
        try:
            mw = self._loglist.GetMainWindow()
            if mw is not None and mw is not self._loglist:
                targets.append(mw)
        except Exception:
            pass
        return targets

    def _pixels_per_unit(self) -> float:
        """Schätzt Pixel pro Scroll-Unit für horizontalen Scrollbereich.

        Strategie: ppu = (Σ Spaltenbreiten − Client-Breite) / max_scroll_pos,
        wobei `max_scroll_pos` der größte je vom EVT_SCROLLWIN gemeldete
        Wert ist. So skaliert die Filterbar exakt zum tatsächlichen
        Scrollbereich, unabhängig vom `wx.ScrolledWindow`-Unit-Mapping.
        Fallback: 10 px/Unit (wxScrolled-Default).
        """
        try:
            ll = self._loglist
            total_cols_width = 0
            n = int(ll.GetColumnCount())
            for i in range(n):
                col = ll.GetColumnAt(i) if hasattr(ll, 'GetColumnAt') else ll.GetColumn(i)
                if col is not None:
                    total_cols_width += int(col.GetWidth())
            mw = ll.GetMainWindow()
            client_w = int(mw.GetClientSize().width) if mw is not None else int(ll.GetClientSize().width)
            scrollable_px = max(0, total_cols_width - client_w)
            max_pos = int(getattr(self, '_scroll_max', 0))
            if scrollable_px > 0 and max_pos > 0:
                return float(scrollable_px) / float(max_pos)
            return 10.0
        except Exception:
            return 10.0

    def _current_x_offset(self) -> int:
        """X-Offset (Pixel) der LogList beim horizontalen Scrollen (>=0).

        Auf wxMSW liefern weder `mw.GetPosition().x` noch
        `mw.GetScrollPos(H)` brauchbare Werte für das DV-Ctrl-interne
        Scrollen. Daher wird die zuletzt vom EVT_SCROLLWIN gemeldete
        Position (Scroll-Units) gespeichert und hier mit Pixel/Unit
        multipliziert. Als Fallback wird zusätzlich `mw.GetPosition().x`
        ausgewertet.
        """
        try:
            mw = self._loglist.GetMainWindow()
            mw_pos = mw.GetPosition() if mw is not None else wx.Point(0, 0)
            off = -int(mw_pos.x) if mw is not None else 0
            # 1) CalcUnscrolledPosition (zuverlässig, wenn mw ein ScrolledWindow ist)
            if off <= 0 and mw is not None:
                try:
                    unscrolled = mw.CalcUnscrolledPosition(wx.Point(0, 0))
                    off = int(unscrolled.x)
                except Exception:
                    pass
            # 2) GetViewStart * scrollPixelsPerUnit
            if off <= 0 and mw is not None:
                try:
                    vs = mw.GetViewStart()
                    sppu = mw.GetScrollPixelsPerUnit()
                    off = int(vs[0]) * int(sppu[0] if sppu else 1)
                except Exception:
                    pass
            # 3) Fallback: gemerkte Event-Position * geschätzte ppu
            if off <= 0:
                off = int(round(int(self._scroll_pos) * self._pixels_per_unit()))
            if off < 0:
                off = 0
            return off
        except Exception:
            return 0

    # ---- Rebuild / Sync ---------------------------------------------------
    def rebuild(self):
        """Baut die Zellen neu auf gemäß aktueller sichtbarer Spalten."""
        # Alte Widgets entfernen
        for cell, btn, chk, _midx in self._cells:
            try:
                btn.Destroy()
            except Exception:
                pass
            try:
                chk.Destroy()
            except Exception:
                pass
            try:
                cell.Destroy()
            except Exception:
                pass
        self._cells = []

        ll = self._loglist
        try:
            vis = ll._get_vis_columns()  # list of (vpos, model_idx)
        except Exception:
            vis = []

        for vpos, model_idx in vis:
            cell = wx.Panel(self)
            cell.SetBackgroundColour(self.GetBackgroundColour())
            btn = wx.Button(cell, label='\u25be', style=wx.BU_EXACTFIT)
            btn.SetToolTip('Autofilter')
            try:
                # Pfeilgröße beibehalten, aber Button flacher machen
                f = btn.GetFont()
                f.SetPointSize(f.GetPointSize() + 3)
                f.SetWeight(wx.FONTWEIGHT_BOLD)
                btn.SetFont(f)
            except Exception:
                pass
            try:
                # Button-Höhe reduzieren (flacher), Breite automatisch
                bw, _bh = btn.GetBestSize()
                btn.SetMinSize((bw, 16))
                btn.SetSize((bw, 16))
            except Exception:
                pass
            chk = wx.CheckBox(cell, label='')
            chk.SetToolTip('Autofilter')
            mi = model_idx  # closure-capture
            btn.Bind(wx.EVT_BUTTON, lambda _e, m=mi: self._on_btn(m))
            chk.Bind(wx.EVT_CHECKBOX, lambda _e, m=mi, c=chk: self._on_chk(m, c))
            # Initialer Checkbox-Zustand
            try:
                chk.SetValue(ll.has_column_filter(model_idx))
                chk.Enable(ll.has_column_filter(model_idx))
            except Exception:
                pass

            sz = wx.BoxSizer(wx.HORIZONTAL)
            sz.Add(btn, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 2)
            sz.Add(chk, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 4)
            cell.SetSizer(sz)
            self._cells.append((cell, btn, chk, model_idx))

        self.sync_geometry(force=True)

    def sync_geometry(self, force: bool = False):
        """Setzt Position und Breite jeder Zelle gemäß DV-Spaltenbreiten."""
        ll = self._loglist
        # X-Offset (Scrollposition) live aus dem inneren MainWindow lesen –
        # zuverlässiger als `GetScrollPos(wx.HORIZONTAL)` auf wxMSW.
        self._x_offset = self._current_x_offset()
        # Breiten in der **angezeigten** Reihenfolge ermitteln (GetColumnAt(pos)),
        # damit Spalten-Reorder im Header korrekt gespiegelt wird.
        widths = []
        try:
            n = int(super(LoglistDV, ll).GetColumnCount() if isinstance(ll, LoglistDV) else ll.GetColumnCount())
        except Exception:
            try:
                n = int(ll.GetColumnCount())
            except Exception:
                n = 0
        for pos in range(n):
            col = None
            try:
                col = ll.GetColumnAt(pos)
            except Exception:
                try:
                    col = super(LoglistDV, ll).GetColumn(pos) if isinstance(ll, LoglistDV) else ll.GetColumn(pos)
                except Exception:
                    col = None
            try:
                widths.append(int(col.GetWidth()) if col is not None else 0)
            except Exception:
                widths.append(0)
        sig = (tuple(widths), self._x_offset, self.GetSize().width)
        if not force and sig == self._last_sync_sig:
            return
        self._last_sync_sig = sig

        x = -int(self._x_offset)
        height = self.GetClientSize().height
        # Anzahl der Zellen sollte zur Spaltenanzahl passen; ansonsten Minimum
        ncells = min(len(self._cells), len(widths))
        for i in range(ncells):
            cell, _btn, _chk, _midx = self._cells[i]
            w = max(0, widths[i])
            try:
                cell.SetSize(wx.Rect(x, 0, w, height))
            except Exception:
                pass
            x += w
        # Überzählige Zellen verstecken
        for i in range(ncells, len(self._cells)):
            cell, _btn, _chk, _midx = self._cells[i]
            try:
                cell.SetSize(wx.Rect(0, 0, 0, height))
            except Exception:
                pass
        self.Refresh()

    def refresh_states(self):
        """Aktualisiert die Checkbox-Zustände gemäß aktiven Filtern."""
        ll = self._loglist
        for _cell, _btn, chk, midx in self._cells:
            try:
                active = ll.has_column_filter(midx)
                if chk.GetValue() != active:
                    chk.SetValue(active)
                chk.Enable(active)
            except Exception:
                pass

    # ---- Event-Handler ----------------------------------------------------
    def _on_btn(self, model_idx: int):
        try:
            self._loglist._show_column_filter(model_idx)
        except Exception:
            pass
        self.refresh_states()

    def _on_chk(self, model_idx: int, chk: wx.CheckBox):
        if not chk.GetValue():
            # Filter dieser Spalte löschen
            try:
                self._loglist._clear_column_filter(model_idx)
            except Exception:
                pass
            chk.Enable(False)

    def _on_loglist_scroll(self, event):
        event.Skip()
        try:
            is_h = (event.GetOrientation() == wx.HORIZONTAL)
        except Exception:
            is_h = False
        try:
            pos = int(event.GetPosition())
        except Exception:
            pos = 0
        # Bei THUMBTRACK/THUMBRELEASE liefert event.GetPosition() die Ziel-
        # Position. Bei PAGEUP/PAGEDOWN/LINEUP/LINEDOWN/TOP/BOTTOM hingegen
        # nur die Trigger-Position (häufig 0) — daher die wahre Scrollbar-
        # Position verzögert beim Event-Sender abfragen.
        evt_type = event.GetEventType()
        try:
            track_types = (wx.wxEVT_SCROLLWIN_THUMBTRACK, wx.wxEVT_SCROLLWIN_THUMBRELEASE)
        except Exception:
            track_types = ()
        is_tracking = evt_type in track_types
        src = event.GetEventObject()
        if is_h:
            if is_tracking:
                self._scroll_pos = pos
            # _scroll_max aus Scrollbar des Event-Senders (i.d.R. das innere
            # MainWindow) ableiten — liefert den tatsächlichen Pos-Range.
            try:
                rng = int(src.GetScrollRange(wx.HORIZONTAL))
                thumb = int(src.GetScrollThumb(wx.HORIZONTAL))
                hi = max(0, rng - thumb)
                if hi > self._scroll_max:
                    self._scroll_max = hi
            except Exception:
                pass
            if self._scroll_pos > self._scroll_max:
                self._scroll_max = self._scroll_pos

        # Bei Nicht-Track-Events nach dem Skip die tatsächliche Scrollbar-
        # Position abfragen (sie ist erst aktualisiert, nachdem das Default-
        # Handling lief).
        if is_h and not is_tracking:
            def _refresh_pos(src=src):
                try:
                    new_pos = int(src.GetScrollPos(wx.HORIZONTAL))
                except Exception:
                    new_pos = self._scroll_pos
                self._scroll_pos = new_pos
                if new_pos > self._scroll_max:
                    self._scroll_max = new_pos
                self.sync_geometry(force=True)
            wx.CallAfter(_refresh_pos)
            wx.CallAfter(self._delayed_sync)
            return

        # Offset wird in sync_geometry live neu berechnet; hier nur triggern.
        wx.CallAfter(self.sync_geometry)
        wx.CallAfter(self._delayed_sync)

    def _delayed_sync(self):
        # Zweiter Sync nach kurzer Verzögerung — fängt Fälle ab, in denen das
        # MainWindow erst nach dem ersten CallAfter seine Position aktualisiert.
        try:
            wx.CallLater(15, self.sync_geometry, True)
        except Exception:
            pass

    def _on_loglist_wheel(self, event):
        event.Skip()
        wx.CallAfter(self.sync_geometry)
        wx.CallAfter(self._delayed_sync)

    def _on_loglist_size(self, event):
        event.Skip()
        wx.CallAfter(self.sync_geometry)

    def _on_paint(self, event):
        # Hintergrund + trennende Linien zwischen Zellen zeichnen
        dc = wx.PaintDC(self)
        try:
            dc.SetBackground(wx.Brush(self.GetBackgroundColour()))
            dc.Clear()
        except Exception:
            pass


class LoglistPanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, id=ids.ID_LOGLIST_PANEL, name='LoglistPanel')
        self.dt_filter = DateTimeFilterPanel(self)
        self.loglist = LoglistDV(self)
        self.loglist.SetFilter(self.do_filter)
        self.SetDropTarget(DropTarget())

        # Filterleiste über der LogList (initial ausgeblendet)
        self.filterbar = FilterBarPanel(self, self.loglist)
        self.filterbar.Hide()
        # Querverweis, damit LoglistDV die Filterleiste bei Bedarf updaten kann
        self.loglist._filterbar = self.filterbar

        self.chk_filterbar = wx.CheckBox(self, id=wx.ID_ANY, label='  Filterleiste', name='FilterBar')
        self.chk_filterbar.SetValue(False)
        self.chk_filterbar.Bind(wx.EVT_CHECKBOX, self._on_filterbar_toggle)

        self.chk_autoscroll = wx.CheckBox(self, id=wx.ID_ANY, label='  Auto-Scroll', name='AutoScroll')
        self.chk_autoscroll.SetValue(True)
        self.chk_autoscroll.Bind(wx.EVT_CHECKBOX, self._on_autoscroll_toggle)

        sep = wx.StaticLine(self, style=wx.LI_VERTICAL)
        sep2 = wx.StaticLine(self, style=wx.LI_VERTICAL)

        szr_top = wx.BoxSizer(wx.HORIZONTAL)
        szr_top.Add(self.chk_filterbar, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 5)
        szr_top.Add(sep2, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        szr_top.Add(self.chk_autoscroll, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 5)
        szr_top.Add(sep, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 8)
        szr_top.Add(self.dt_filter, 0, wx.ALIGN_CENTER_VERTICAL)

        szr = wx.BoxSizer(wx.VERTICAL)
        szr.Add(szr_top, 0, wx.ALL | wx.ALIGN_CENTER_HORIZONTAL, 5)
        szr.Add(self.filterbar, 0, wx.EXPAND)
        szr.Add(self.loglist, 1, wx.EXPAND)
        self.SetSizer(szr)

        self.statusbar: CustomStatusBar = wx.GetTopLevelParent(self).GetStatusBar()
        self._dirty = False
        self._date_from = wx.DateTime()
        self._date_to = wx.DateTime()
        self._time_from = wx.DateTime()
        self._time_to = wx.DateTime()
        self._filter_date = False
        self._filter_time = False
        self.__get_dt_filter_values()

        self.dt_filter.Bind(wx.EVT_CHECKBOX, self.on_date_time_filter_toggle)
        self.Bind(EVT_DATE_CHANGED, self.on_date_time_filter_toggle)
        self.Bind(EVT_TIMEUPDATE, self.on_date_time_filter_toggle)
        self.Bind(wx.EVT_IDLE, self.on_idle)

    def _on_autoscroll_toggle(self, event):
        event.Skip()

    def _on_filterbar_toggle(self, event):
        event.Skip()
        show = self.chk_filterbar.IsChecked()
        if show:
            # Debug-Logging der FilterBar aktivieren, damit Scroll-Sync
            # Probleme nachvollziehbar sind (siehe atlevents-AppLog).
            try:
                _log.setLevel(logging.DEBUG)
            except Exception:
                pass
            try:
                self.filterbar.rebuild()
            except Exception:
                pass
        self.filterbar.Show(show)
        self.Layout()
        if show:
            wx.CallAfter(self.filterbar.sync_geometry, True)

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
        # Filterleiste mit ggf. geänderten Spaltenbreiten synchron halten
        try:
            if self.filterbar.IsShown():
                self.filterbar.sync_geometry()
        except Exception:
            pass

    def do_filter(self, model_objects):
        # Ausgangspunkt: ungefilterte Daten
        filtered = model_objects

        if self._filter_date:
            if self._date_from.IsValid() and self._date_to.IsValid():
                filtered = self.__do_date_filter(filtered)

        if self._filter_time:
            if self._time_from.IsValid() and self._time_to.IsValid():
                filtered = self.__do_time_filter(filtered)

        # Spalten-AutoFilter (UND-verknüpft über alle aktiven Spalten)
        try:
            filtered = self.loglist.apply_column_filters(filtered)
        except Exception:
            pass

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
        # Sortierung: Liste von (model_col_idx, ascending: bool); max. MAX_SORT_KEYS Einträge
        # Position 0 = Primärsortierung, weitere = Sekundär/Tertiär/... (Shift-Klick)
        self._sort_keys: list = []

        # AutoFilter pro Modell-Spalte: model_idx -> set[str] erlaubter Werte (lower-case).
        # Fehlt der Schlüssel oder ist die Menge leer → kein Filter für diese Spalte.
        self._col_filters: Dict[int, set] = {}
        # Aktivierte User-Substrings pro Modell-Spalte: model_idx -> set[str] (lower-case).
        # Nicht persistent (Zustand). Nur die Liste verfügbarer Substrings ist persistent.
        self._col_filter_subs: Dict[int, set] = {}
        # Persistente, vom Benutzer hinzugefügte Substring-Filter pro Spalte.
        # Key = Spalten-ID (sprach-/positionsunabhängig), Value = Liste original-cased Substrings.
        self._col_user_substrings: Dict[str, list] = {}
        # Cache der eindeutigen Werte pro Modell-Spalte (Anzeige-Strings, original-cased)
        self._col_unique_cache: Dict[int, list] = {}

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
        # Sortierung per Klick auf Spalten-Header (Shift = Sekundärsortierung)
        try:
            self.Bind(dv.EVT_DATAVIEW_COLUMN_HEADER_CLICK, self._on_header_click_sort)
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
            'center': wx.ALIGN_CENTER_HORIZONTAL,
            'centre': wx.ALIGN_CENTER_HORIZONTAL,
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
                col.GetRenderer().SetAlignment(wx_align | wx.ALIGN_CENTER_VERTICAL)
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
        # Filterleiste neu aufbauen, falls vorhanden und sichtbar
        try:
            fb = getattr(self, '_filterbar', None)
            if fb is not None and fb.IsShown():
                fb.rebuild()
        except Exception:
            pass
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

    # ------------------------------------------------------------------
    # Sortierung per Klick auf Spalten-Header
    # ------------------------------------------------------------------
    _DATE_FMTS = ('%d.%m.%Y', '%Y-%m-%d', '%d.%m.%y', '%d/%m/%Y', '%m/%d/%Y')
    _TIME_FMTS = ('%H:%M:%S', '%H:%M', '%X')
    # Maximale Anzahl gleichzeitig aktiver Sortier-Spalten (Primary + bis zu 3 Sekundäre)
    MAX_SORT_KEYS = 4
    # Hochgestellte Ziffern für die Reihenfolge-Anzeige im Spaltentitel (Index 1..9)
    _SUPERSCRIPT_DIGITS = {1: '\u00b9', 2: '\u00b2', 3: '\u00b3', 4: '\u2074',
                            5: '\u2075', 6: '\u2076', 7: '\u2077', 8: '\u2078', 9: '\u2079'}

    def _column_sort_key(self, model_idx: int):
        """Liefert eine Funktion obj -> Sortier-Schlüssel für die Modell-Spalte.

        Heuristik:
        - Datum/Uhrzeit: string_converter ist ein strftime-Pattern → versucht
          den Rohwert direkt zu nutzen (datetime/wx.DateTime → Tuple), sonst
          Parsing der Stringdarstellung.
        - Numerisch: wenn alle nicht-leeren Werte als int/float parsbar sind
          (ohne führende Nullen), wird numerisch sortiert.
        - Sonst: case-insensitiver String-Vergleich.
        """
        if not (0 <= model_idx < len(self.columns)):
            return lambda _o: ''
        col = self.columns[model_idx]
        conv = getattr(col, 'string_converter', None)
        # Datum/Zeit-Erkennung anhand string_converter
        is_date = isinstance(conv, str) and any(tok in conv for tok in ('%Y', '%y', '%d', '%m')) and '%H' not in conv and '%X' not in conv
        is_time = isinstance(conv, str) and ('%H' in conv or '%X' in conv) and '%Y' not in conv
        is_datetime = isinstance(conv, str) and (('%Y' in conv or '%y' in conv) and ('%H' in conv or '%X' in conv))

        def _raw_value(obj):
            getter = getattr(col, 'value_getter', None)
            try:
                if callable(getter):
                    return getter(obj)
                if isinstance(getter, str) and getter:
                    if isinstance(obj, dict):
                        return obj.get(getter)
                    return getattr(obj, getter, None)
                key = getattr(col, 'id', None) or getattr(col, 'title', None)
                if isinstance(obj, dict):
                    return obj.get(key)
                return getattr(obj, key, None)
            except Exception:
                return None

        def _to_datetime_key(val, s):
            # datetime.datetime / .date / .time
            if isinstance(val, datetime.datetime):
                return val.timestamp()
            if isinstance(val, datetime.date):
                return datetime.datetime(val.year, val.month, val.day).timestamp()
            if isinstance(val, datetime.time):
                return val.hour * 3600 + val.minute * 60 + val.second + val.microsecond / 1e6
            # wx.DateTime
            try:
                if hasattr(val, 'GetTicks'):
                    return float(val.GetTicks())
            except Exception:
                pass
            # Stringparsing
            if not s:
                return float('inf')
            fmts = []
            if is_datetime:
                for df in self._DATE_FMTS:
                    for tf in self._TIME_FMTS:
                        fmts.append(df + ' ' + tf)
            elif is_date:
                fmts = list(self._DATE_FMTS)
            elif is_time:
                fmts = list(self._TIME_FMTS)
            for fmt in fmts:
                try:
                    return datetime.datetime.strptime(s, fmt).timestamp()
                except Exception:
                    continue
            return float('inf')

        def _to_number_key(s):
            if s is None or s == '':
                return None
            t = s.strip()
            if not t:
                return None
            # Vorzeichen abtrennen
            sign = 1
            if t[0] in '+-':
                if t[0] == '-':
                    sign = -1
                t = t[1:]
            # Führende Nullen entfernen; Dezimaltrenner sowohl . als auch ,
            t_norm = t.replace(',', '.')
            try:
                if '.' in t_norm:
                    return sign * float(t_norm)
                # int: lstrip zeros aber '0' beibehalten
                stripped = t_norm.lstrip('0') or '0'
                return sign * int(stripped)
            except Exception:
                return None

        if is_date or is_time or is_datetime:
            def key_fn(obj):
                v = _raw_value(obj)
                try:
                    s = self.GetStringValueAt(obj, model_idx)
                except Exception:
                    s = ''
                return (0, _to_datetime_key(v, s))
            return key_fn

        # Numerisch vs. String entscheiden auf Basis aller aktuellen Daten
        all_numeric = True
        has_value = False
        for obj in self.filtered_data:
            try:
                s = self.GetStringValueAt(obj, model_idx)
            except Exception:
                s = ''
            if s is None or s == '':
                continue
            has_value = True
            if _to_number_key(s) is None:
                all_numeric = False
                break

        if has_value and all_numeric:
            def key_fn_num(obj):
                try:
                    s = self.GetStringValueAt(obj, model_idx)
                except Exception:
                    s = ''
                n = _to_number_key(s)
                # leere Werte ans Ende
                return (1, float('inf')) if n is None else (0, n)
            return key_fn_num

        def key_fn_str(obj):
            try:
                s = self.GetStringValueAt(obj, model_idx)
            except Exception:
                s = ''
            return (1, '') if not s else (0, s.casefold())
        return key_fn_str

    def _apply_sort(self, data: list) -> list:
        """Sortiert eine Liste anhand `self._sort_keys` (stabil)."""
        if not self._sort_keys:
            return data
        result = list(data)
        # Stabile Sortierung: zuerst die niederrangigen, zuletzt die höchste
        for model_idx, ascending in reversed(self._sort_keys):
            try:
                kf = self._column_sort_key(model_idx)
                result.sort(key=kf, reverse=not ascending)
            except Exception:
                pass
        return result

    def _model_idx_from_dv_column(self, dv_col) -> int:
        """Mappt eine wx.dataview-Spalte auf den Model-Index in self.columns."""
        try:
            # Sichtbare wx-Spalten in Reihenfolge entsprechen den sichtbaren ATLColumns
            # (nach Master-Reihenfolge / list_index). Suche per Position.
            cnt = super(LoglistDV, self).GetColumnCount()
            visible_pos = -1
            for i in range(cnt):
                if super(LoglistDV, self).GetColumn(i) is dv_col:
                    visible_pos = i
                    break
            if visible_pos < 0:
                return -1
            return self._visible_to_model(visible_pos)
        except Exception:
            return -1

    def _base_title_for_model(self, model_idx: int) -> str:
        """Original-Titel einer Modell-Spalte (ohne Sortier-Suffix)."""
        try:
            c = self.columns[model_idx]
            return (c.title or c.id or '')
        except Exception:
            return ''

    def _update_sort_indicators(self):
        """Setzt die Sort-Indikator-Pfeile in den wx-Header-Spalten und
        ergänzt für Sekundär-/Tertiär-/Quartärsortierung eine kleine
        hochgestellte Ziffer (²/³/⁴) rechts oben im Spaltentitel.
        """
        try:
            cnt = super(LoglistDV, self).GetColumnCount()
            # Map: model_idx -> Rang (1-basiert) in den Sortier-Schlüsseln
            rank_by_model = {midx: (rank + 1) for rank, (midx, _asc) in enumerate(self._sort_keys)}
            for i in range(cnt):
                dv_col = super(LoglistDV, self).GetColumn(i)
                if dv_col is None:
                    continue
                model_idx = self._visible_to_model(i)
                base = self._base_title_for_model(model_idx) if model_idx >= 0 else ''
                rank = rank_by_model.get(model_idx)
                # Sort-Pfeil zurücksetzen
                try:
                    if hasattr(dv_col, 'UnsetAsSortKey'):
                        dv_col.UnsetAsSortKey()
                except Exception:
                    pass
                # Titel aktualisieren (Suffix mit hochgestellter Zahl ab Rang 2)
                new_title = base
                if rank and rank >= 2:
                    sup = self._SUPERSCRIPT_DIGITS.get(rank, str(rank))
                    new_title = f'{base}  {sup}'
                # AutoFilter-Indikator (▾) als Präfix, wenn Spalte gefiltert
                try:
                    if model_idx >= 0 and self.has_column_filter(model_idx):
                        new_title = f'▾ {new_title}'
                except Exception:
                    pass
                try:
                    if hasattr(dv_col, 'SetTitle'):
                        dv_col.SetTitle(new_title)
                except Exception:
                    pass
            # Primärsortierung: nativen Pfeil setzen
            if self._sort_keys:
                model_idx, ascending = self._sort_keys[0]
                for i in range(cnt):
                    if self._visible_to_model(i) == model_idx:
                        dv_col = super(LoglistDV, self).GetColumn(i)
                        try:
                            dv_col.SetSortOrder(bool(ascending))
                        except Exception:
                            pass
                        break
        except Exception:
            pass

    def _on_header_click_sort(self, event):
        """Header-Klick: Primärsortierung. Mit Shift: Sekundärsortierung."""
        try:
            dv_col = event.GetDataViewColumn()
        except Exception:
            dv_col = None
        if dv_col is None:
            event.Skip()
            return
        model_idx = self._model_idx_from_dv_column(dv_col)
        if model_idx < 0:
            event.Skip()
            return
        shift_down = bool(wx.GetKeyState(wx.WXK_SHIFT))
        self._mutate_sort_keys(model_idx, shift_down)
        self._update_sort_indicators()
        self.RepopulateList()

    def _mutate_sort_keys(self, model_idx: int, shift_down: bool):
        """Reine Logik: ändert `self._sort_keys` gemäß Klick-Verhalten.

        - Klick ohne Shift: Sortierung zyklisch durchschalten:
          aufsteigend → absteigend → deaktiviert (Originalreihenfolge,
          wie die Daten empfangen wurden). Bestehende Sekundärschlüssel
          werden dabei immer verworfen.
        - Shift-Klick auf eine Spalte, die bereits in der Reihenfolge ist:
          Spalte aus der Sortier-Reihenfolge entfernen (Lücken schließen
          sich durch `del` automatisch); bei nur noch einer Spalte bleibt
          diese als Primärsortierung übrig.
        - Shift-Klick auf eine noch nicht enthaltene Spalte: anhängen
          (max. MAX_SORT_KEYS; bei Limit wird der letzte Eintrag ersetzt).
        """
        if shift_down and self._sort_keys:
            existing_pos = -1
            for i, (midx, _asc) in enumerate(self._sort_keys):
                if midx == model_idx:
                    existing_pos = i
                    break
            if existing_pos >= 0:
                del self._sort_keys[existing_pos]
            else:
                if len(self._sort_keys) >= self.MAX_SORT_KEYS:
                    self._sort_keys[-1] = (model_idx, True)
                else:
                    self._sort_keys.append((model_idx, True))
        else:
            # Direkt-Klick: zyklus asc → desc → off (alle Sekundärschlüssel gehen verloren)
            if self._sort_keys and self._sort_keys[0][0] == model_idx:
                ascending = self._sort_keys[0][1]
                if ascending:
                    # asc → desc (Sekundärschlüssel verwerfen)
                    self._sort_keys = [(model_idx, False)]
                else:
                    # desc → deaktiviert (Originalreihenfolge)
                    self._sort_keys = []
            else:
                self._sort_keys = [(model_idx, True)]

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
        # Sortierung anwenden (falls aktiv)
        if self._sort_keys:
            self.filtered_data = self._apply_sort(self.filtered_data)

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
        self._col_unique_cache.clear()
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
        self._col_unique_cache.clear()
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
            visible_col = self._normalize_visible_col(visible_col)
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
        # AutoFilter (Excel-artig) pro Spalte
        flt_item = mn.Append(ID_COL_FILTER, 'Filter…')
        flt_clear_item = mn.Append(ID_COL_FILTER_CLEAR, 'Filter dieser Spalte entfernen')
        flt_clear_all_item = mn.Append(ID_COL_FILTER_CLEAR_ALL, 'Alle Spalten-Filter entfernen')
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
            flt_item.Enable(False)
            flt_clear_item.Enable(False)
        else:
            if not self.has_column_filter(model_col):
                flt_clear_item.Enable(False)
        if not self._col_filters and not getattr(self, '_col_filter_subs', {}):
            flt_clear_all_item.Enable(False)

        self.Bind(wx.EVT_MENU, lambda evt: self._show_column_filter(model_col), id=ID_COL_FILTER)
        self.Bind(wx.EVT_MENU, lambda evt: self._clear_column_filter(model_col), id=ID_COL_FILTER_CLEAR)
        self.Bind(wx.EVT_MENU, lambda evt: self._clear_all_column_filters(), id=ID_COL_FILTER_CLEAR_ALL)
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

    def _collect_unique_values(self, model_idx: int):
        """Liefert sortierte Liste eindeutiger Anzeigewerte (Strings) für eine Modell-Spalte.
        Basis sind ALLE Daten (`self.all_data`), nicht nur die gefilterten — damit der
        AutoFilter-Dialog auch nach aktiviertem Filter alle wählbaren Werte zeigt."""
        if not (0 <= model_idx < len(self.columns)):
            return []
        cached = self._col_unique_cache.get(model_idx)
        if cached is not None:
            return cached
        seen = set()
        values = []
        for obj in self.all_data:
            try:
                s = self.GetStringValueAt(obj, model_idx)
            except Exception:
                s = ''
            if s is None:
                s = ''
            s = str(s)
            key = s.lower()
            if key in seen:
                continue
            seen.add(key)
            values.append(s)
        # Stabile, case-insensitive Sortierung; leere Werte zuerst
        values.sort(key=lambda v: (v != '', v.lower()))
        self._col_unique_cache[model_idx] = values
        return values

    def _get_user_substrings(self, model_idx: int) -> list:
        """Liefert die persistente Liste eigener Substring-Filter für eine Modell-Spalte
        (Original-Schreibweise, Reihenfolge wie eingegeben)."""
        if not (0 <= model_idx < len(self.columns)):
            return []
        store = getattr(self, '_col_user_substrings', None)
        if not store:
            return []
        col_id = getattr(self.columns[model_idx], 'id', None)
        if not col_id:
            return []
        return list(store.get(col_id, []))

    def _set_user_substrings(self, model_idx: int, substrings):
        """Speichert die Liste eigener Substring-Filter für eine Modell-Spalte (persistent)."""
        if not (0 <= model_idx < len(self.columns)):
            return
        col_id = getattr(self.columns[model_idx], 'id', None)
        if not col_id:
            return
        if not hasattr(self, '_col_user_substrings') or self._col_user_substrings is None:
            self._col_user_substrings = {}
        # Doppelte (case-insensitive) entfernen, Reihenfolge erhalten
        seen = set()
        out = []
        for s in substrings:
            s = (s or '').strip()
            if not s:
                continue
            key = s.lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(s)
        if out:
            self._col_user_substrings[col_id] = out
        else:
            self._col_user_substrings.pop(col_id, None)
        # Aktive Substring-Auswahl auf die noch existierenden Einträge zuschneiden
        try:
            active = self._col_filter_subs.get(model_idx)
            if active:
                allowed = {s.lower() for s in out}
                self._col_filter_subs[model_idx] = {s for s in active if s in allowed}
                if not self._col_filter_subs[model_idx]:
                    del self._col_filter_subs[model_idx]
        except Exception:
            pass

    def apply_column_filters(self, objects):
        """Wendet die aktiven Spalten-AutoFilter an.

        Regeln (pro Spalte ODER, über alle Spalten UND):
          - Pro Spalte gilt: Werte-Auswahl-Match ODER Substring-Match.
          - Spalten, in denen weder Werte-Filter noch Substring-Filter aktiv sind,
            werden ignoriert (keine Einschränkung).
          - Sind in einer Spalte ausschließlich Substring-Filter aktiv (Werte-Auswahl
            leer/deaktiv), entscheidet allein der Substring — es werden NICHT
            automatisch alle Werte zugelassen.
        """
        col_filters = getattr(self, '_col_filters', {}) or {}
        col_subs = getattr(self, '_col_filter_subs', {}) or {}
        if not col_filters and not col_subs:
            return objects

        # Pro Spalte zusammenführen: (midx, allowed_set_or_None, subs_list_or_None)
        per_col = {}
        for midx, allowed in col_filters.items():
            if not (0 <= midx < len(self.columns)):
                continue
            if allowed:
                per_col.setdefault(midx, [None, None])[0] = allowed
        for midx, subs in col_subs.items():
            if not (0 <= midx < len(self.columns)):
                continue
            if subs:
                per_col.setdefault(midx, [None, None])[1] = subs

        if not per_col:
            return objects

        active = list(per_col.items())

        def _passes(obj):
            for midx, (allowed, subs) in active:
                try:
                    val = self.GetStringValueAt(obj, midx)
                except Exception:
                    val = ''
                vl = (val or '').lower()
                ok = False
                if allowed and vl in allowed:
                    ok = True
                if not ok and subs:
                    for s in subs:
                        if s and s in vl:
                            ok = True
                            break
                if not ok:
                    return False
            return True

        return [o for o in objects if _passes(o)]

    def has_column_filter(self, model_idx: int) -> bool:
        allowed = getattr(self, '_col_filters', {}).get(model_idx)
        subs = getattr(self, '_col_filter_subs', {}).get(model_idx)
        return bool(allowed) or bool(subs)

    def _clear_column_filter(self, model_idx: int):
        changed = False
        if model_idx in self._col_filters:
            del self._col_filters[model_idx]
            changed = True
        subs_state = getattr(self, '_col_filter_subs', None)
        if subs_state is not None and model_idx in subs_state:
            del subs_state[model_idx]
            changed = True
        if changed:
            self._update_sort_indicators()
            self._request_refilter()

    def _clear_all_column_filters(self):
        has_any = bool(self._col_filters) or bool(getattr(self, '_col_filter_subs', {}))
        if not has_any:
            return
        self._col_filters.clear()
        try:
            self._col_filter_subs.clear()
        except Exception:
            pass
        self._update_sort_indicators()
        self._request_refilter()

    def _request_refilter(self):
        """Sagt dem LoglistPanel, dass neu gefiltert werden muss."""
        try:
            panel = self.GetParent()
            if panel is not None:
                # Bevorzugt: über das dirty-Flag den nächsten IDLE triggern
                if hasattr(panel, '_dirty'):
                    panel._dirty = True
                else:
                    self.RepopulateList()
        except Exception:
            try:
                self.RepopulateList()
            except Exception:
                pass
        # Filterleisten-Checkboxen aktualisieren
        try:
            fb = getattr(self, '_filterbar', None)
            if fb is not None and fb.IsShown():
                fb.refresh_states()
        except Exception:
            pass

    def _show_column_filter(self, model_idx: int):
        """Öffnet einen Dialog zur Werte-Auswahl + eigenen Substring-Filtern für eine
        Modell-Spalte (AutoFilter). Die Liste eigener Substrings ist persistent;
        der Aktiv-Zustand (Häkchen) ist es nicht."""
        if not (0 <= model_idx < len(self.columns)):
            return
        values = self._collect_unique_values(model_idx)
        title = self._base_title_for_model(model_idx) or 'Filter'
        has_current = model_idx in self._col_filters
        current = self._col_filters.get(model_idx)
        if not has_current:
            # Noch kein fester Filter aktiv → alle ausgewählt
            checked_keys = {v.lower() for v in values}
        else:
            # Auch leeres Set wird explizit übernommen (= alle Häkchen aus,
            # i. d. R. weil nur Substring-Filter aktiv sind).
            checked_keys = set(current) if current is not None else set()

        # Persistente Substrings + aktive Substring-Auswahl
        user_subs = list(self._get_user_substrings(model_idx))
        active_subs = set(getattr(self, '_col_filter_subs', {}).get(model_idx, set()))

        dlg = wx.Dialog(self, title=f'Filter: {title}',
                        size=(360, 520),
                        style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        szr = wx.BoxSizer(wx.VERTICAL)
        txt_search = wx.TextCtrl(dlg, value='', style=wx.TE_PROCESS_ENTER)
        txt_search.SetHint('Suchen…')
        szr.Add(txt_search, 0, wx.EXPAND | wx.ALL, 5)

        chk_all = wx.CheckBox(dlg, label='(Alle auswählen)')
        szr.Add(chk_all, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 5)

        clb = wx.CheckListBox(dlg, choices=[(v if v != '' else '(leer)') for v in values])
        szr.Add(clb, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 5)

        # --- Eigene Substring-Filter (persistent) ---
        szr.Add(wx.StaticLine(dlg), 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 6)
        lbl_subs = wx.StaticText(dlg, label='Eigene Filter (enthält-Suche, persistent):')
        szr.Add(lbl_subs, 0, wx.LEFT | wx.RIGHT, 5)
        clb_subs = wx.CheckListBox(dlg, choices=list(user_subs))
        szr.Add(clb_subs, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.TOP, 5)
        # Initial-Checks der Substring-Liste
        for i, s in enumerate(user_subs):
            if s.lower() in active_subs:
                clb_subs.Check(i, True)

        # Reihe: Textfeld + Hinzufügen + Entfernen
        row_subs = wx.BoxSizer(wx.HORIZONTAL)
        txt_new_sub = wx.TextCtrl(dlg, value='', style=wx.TE_PROCESS_ENTER)
        txt_new_sub.SetHint('Neuer Filtertext…')
        btn_add_sub = wx.Button(dlg, wx.ID_ANY, 'Hinzufügen')
        btn_del_sub = wx.Button(dlg, wx.ID_ANY, 'Entfernen')
        row_subs.Add(txt_new_sub, 1, wx.EXPAND | wx.RIGHT, 4)
        row_subs.Add(btn_add_sub, 0, wx.RIGHT, 4)
        row_subs.Add(btn_del_sub, 0)
        szr.Add(row_subs, 0, wx.EXPAND | wx.ALL, 5)

        btns = wx.StdDialogButtonSizer()
        btn_ok = wx.Button(dlg, wx.ID_OK, 'OK')
        btn_cancel = wx.Button(dlg, wx.ID_CANCEL, 'Abbrechen')
        btn_clear = wx.Button(dlg, wx.ID_ANY, 'Filter löschen')
        btns.AddButton(btn_ok)
        btns.AddButton(btn_cancel)
        btns.Realize()
        bottom = wx.BoxSizer(wx.HORIZONTAL)
        bottom.Add(btn_clear, 0, wx.ALL, 5)
        bottom.AddStretchSpacer()
        bottom.Add(btns, 0, wx.ALL, 5)
        szr.Add(bottom, 0, wx.EXPAND)
        dlg.SetSizer(szr)

        # Mapping clb-Index → original value
        index_to_value = list(values)

        # Initial-Checks setzen
        for i, v in enumerate(index_to_value):
            clb.Check(i, v.lower() in checked_keys)

        def _update_all_checkbox():
            total = clb.GetCount()
            n_checked = sum(1 for i in range(total) if clb.IsChecked(i))
            if n_checked == 0:
                chk_all.Set3StateValue(wx.CHK_UNCHECKED) if hasattr(chk_all, 'Set3StateValue') else chk_all.SetValue(False)
            elif n_checked == total:
                chk_all.Set3StateValue(wx.CHK_CHECKED) if hasattr(chk_all, 'Set3StateValue') else chk_all.SetValue(True)
            else:
                if hasattr(chk_all, 'Set3StateValue'):
                    chk_all.Set3StateValue(wx.CHK_UNCHECKED)
                chk_all.SetValue(False)

        _update_all_checkbox()

        def _on_search(_evt):
            needle = txt_search.GetValue().strip().lower()
            # Aktuelle Checked-States merken
            current_checked = {index_to_value[i].lower() for i in range(clb.GetCount()) if clb.IsChecked(i)}
            clb.Clear()
            nonlocal_index = []
            for v in values:
                if not needle or needle in v.lower():
                    nonlocal_index.append(v)
            for v in nonlocal_index:
                clb.Append(v if v != '' else '(leer)')
            # index_to_value komplett ersetzen
            index_to_value[:] = nonlocal_index
            for i, v in enumerate(index_to_value):
                clb.Check(i, v.lower() in current_checked)
            _update_all_checkbox()

        def _on_all(_evt):
            val = chk_all.GetValue()
            for i in range(clb.GetCount()):
                clb.Check(i, val)

        def _on_item_check(_evt):
            _update_all_checkbox()

        def _on_clear(_evt):
            self._clear_column_filter(model_idx)
            dlg.EndModal(wx.ID_CANCEL)

        def _on_add_sub(_evt):
            txt = txt_new_sub.GetValue().strip()
            if not txt:
                return
            # Aktuelle Liste rekonstruieren (Original-Reihenfolge inkl. Checked-Stand)
            existing = [clb_subs.GetString(i) for i in range(clb_subs.GetCount())]
            existing_lower = {e.lower() for e in existing}
            if txt.lower() in existing_lower:
                # Schon vorhanden → nur fokussieren/auswählen
                for i, e in enumerate(existing):
                    if e.lower() == txt.lower():
                        clb_subs.Check(i, True)
                        clb_subs.SetSelection(i)
                        break
            else:
                clb_subs.Append(txt)
                new_idx = clb_subs.GetCount() - 1
                clb_subs.Check(new_idx, True)
                clb_subs.SetSelection(new_idx)
            txt_new_sub.SetValue('')
            txt_new_sub.SetFocus()

        def _on_del_sub(_evt):
            # Entfernt: aktuell ausgewählter Eintrag; Fallback: alle angehakten.
            sel = clb_subs.GetSelection()
            if sel != wx.NOT_FOUND:
                clb_subs.Delete(sel)
                return
            # Fallback
            to_delete = [i for i in range(clb_subs.GetCount()) if clb_subs.IsChecked(i)]
            for i in reversed(to_delete):
                clb_subs.Delete(i)

        txt_search.Bind(wx.EVT_TEXT, _on_search)
        chk_all.Bind(wx.EVT_CHECKBOX, _on_all)
        clb.Bind(wx.EVT_CHECKLISTBOX, _on_item_check)
        btn_clear.Bind(wx.EVT_BUTTON, _on_clear)
        btn_add_sub.Bind(wx.EVT_BUTTON, _on_add_sub)
        btn_del_sub.Bind(wx.EVT_BUTTON, _on_del_sub)
        txt_new_sub.Bind(wx.EVT_TEXT_ENTER, _on_add_sub)

        if dlg.ShowModal() == wx.ID_OK:
            # --- Werte-Auswahl auswerten (wie bisher) ---
            new_allowed = set(checked_keys)
            visible_values_lower = {v.lower() for v in index_to_value}
            new_allowed -= visible_values_lower
            for i in range(clb.GetCount()):
                if clb.IsChecked(i):
                    new_allowed.add(index_to_value[i].lower())
            all_values_lower = {v.lower() for v in values}

            # --- Eigene Substrings: persistente Liste + Aktiv-State auswerten ---
            new_user_subs = [clb_subs.GetString(i) for i in range(clb_subs.GetCount())]
            new_active_subs = {clb_subs.GetString(i).lower() for i in range(clb_subs.GetCount())
                               if clb_subs.IsChecked(i)}
            # Persistente Liste speichern (vor State-Bereinigung)
            self._set_user_substrings(model_idx, new_user_subs)

            # Aktive Substrings übernehmen
            if new_active_subs:
                self._col_filter_subs[model_idx] = new_active_subs
            else:
                if model_idx in self._col_filter_subs:
                    del self._col_filter_subs[model_idx]

            # Werte-Filter wie zuvor: ALLES gewählt → Filter entfernen.
            # Bei aktiven Substrings dürfen wir bei „nichts gewählt“ den Eintrag
            # nicht setzen (das würde alle Zeilen verwerfen) — Substrings fungieren
            # dann allein als Filter.
            if new_allowed == all_values_lower:
                if model_idx in self._col_filters:
                    del self._col_filters[model_idx]
            elif not new_allowed:
                # Bei aktiven Substrings die leere Werte-Auswahl ebenfalls
                # explizit als leeres Set merken, damit beim erneuten Öffnen
                # nicht wieder "alle Häkchen aktiv" angezeigt wird.
                self._col_filters[model_idx] = new_allowed
            else:
                self._col_filters[model_idx] = new_allowed

            self._update_sort_indicators()
            self._request_refilter()
        dlg.Destroy()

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
        # AutoFilter (Excel-artig) pro Spalte
        flt_item = mn.Append(ID_COL_FILTER, 'Filter…')
        flt_clear_item = mn.Append(ID_COL_FILTER_CLEAR, 'Filter dieser Spalte entfernen')
        flt_clear_all_item = mn.Append(ID_COL_FILTER_CLEAR_ALL, 'Alle Spalten-Filter entfernen')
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
            flt_item.Enable(False)
            flt_clear_item.Enable(False)
        else:
            if not self.has_column_filter(model_col):
                flt_clear_item.Enable(False)
        if not self._col_filters and not getattr(self, '_col_filter_subs', {}):
            flt_clear_all_item.Enable(False)
        self.Bind(wx.EVT_MENU, lambda evt: self.do_edit_columns(), id=ID_EDIT_COL)
        self.Bind(wx.EVT_MENU, lambda evt: self._on_hide_column_model(model_col), id=ID_HIDE_COL)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_set_column_align(model_col, 'left'), id=ID_COL_ALIGN_LEFT)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_set_column_align(model_col, 'center'), id=ID_COL_ALIGN_CENTER)
        self.Bind(wx.EVT_MENU, lambda evt: self.on_set_column_align(model_col, 'right'), id=ID_COL_ALIGN_RIGHT)
        self.Bind(wx.EVT_MENU, lambda evt: self._show_column_filter(model_col), id=ID_COL_FILTER)
        self.Bind(wx.EVT_MENU, lambda evt: self._clear_column_filter(model_col), id=ID_COL_FILTER_CLEAR)
        self.Bind(wx.EVT_MENU, lambda evt: self._clear_all_column_filters(), id=ID_COL_FILTER_CLEAR_ALL)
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
        self._col_unique_cache.clear()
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
                       meta_keywords=meta.get('keywords', ''),
                       meta_creator=meta.get('creator', ''),
                       pdf_columns=meta.get('pdf_columns'),
                       row_colors=meta.get('row_colors'),
                       fonts=meta.get('fonts'))

    def _service_events(self) -> set:
        """Ereignis-Namen, die auch zum Ausfüllen der Wartungstabelle
        verwendet werden (``config.service_filter[str(device)]``)."""
        try:
            xlbook = wx.FindWindowByName('xlBook')
            device = getattr(xlbook, 'devices', None)
            if device is None:
                return set()
            config = wx.GetApp().get_config()
            return set(config.service_filter[str(device)])
        except Exception:
            return set()

    def _service_row_indices(self, data_objects) -> list:
        """0-basierte Indizes der Zeilen, deren Ereignis im Service-Filter liegt."""
        events = self._service_events()
        if not events:
            return []
        return [
            i for i, obj in enumerate(data_objects)
            if isinstance(obj, dict) and obj.get('event') in events
        ]

    def _device_events(self) -> list:
        """Sortierte Liste aller Ereignisnamen des aktuellen Geräts."""
        try:
            devices = wx.GetApp().GetTopWindow().devices
            if getattr(devices, 'current', None) is None:
                return []
            return list(devices.get_list_of_events())
        except Exception:
            return []

    def _row_colors_for(self, data_objects, event_colors) -> dict:
        """Bildet Datenzeilen auf ihre Hintergrundfarbe ab (nach Ereignis).

        ``event_colors`` ist eine Zuordnung ``{Ereignisname: '#RRGGBB'}``.
        Rückgabe: ``{Zeilenindex: '#RRGGBB'}`` bzw. ``None``, wenn keine Farbe
        zutrifft.
        """
        if not event_colors:
            return None
        result = {
            i: event_colors[obj.get('event')]
            for i, obj in enumerate(data_objects)
            if isinstance(obj, dict) and obj.get('event') in event_colors
        }
        return result or None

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

    def _pdf_preview_provider(self, data_objects, max_rows=None):
        """Erzeugt eine Callable für die WYSIWYG-Vorschau im PdfMetaDialog.

        Die zurückgegebene Funktion liefert für eine gegebene Spaltenauswahl
        (``pdf_columns``) und die Ereignis-Farbzuordnung (``event_colors``) ein
        Tupel ``(header, rows, row_colors)``. Standardmäßig (``max_rows=None``)
        werden ALLE Zeilen berücksichtigt, damit die Vorschau die tatsächliche
        Anzahl Seiten widerspiegelt. Wird ``max_rows`` gesetzt, begrenzt es die
        Anzahl der Beispielzeilen (z. B. für Tests).
        """
        sample = list(data_objects if max_rows is None else data_objects[:max_rows])

        def provider(pdf_columns, event_colors):
            header, rows = self._pdf_columns_data(sample, pdf_columns)
            row_colors = self._row_colors_for(sample, event_colors)
            return header, rows, row_colors

        return provider

    def _ask_pdf_meta(self, data_objects=None):
        """Zeigt PdfMetaDialog und gibt meta-Dict zurück oder None bei Abbruch."""
        cfg = wx.GetApp().GetTopWindow().config
        author = getattr(cfg, 'pdf_author', '') or get_default_author()
        title = getattr(cfg, 'pdf_title', '')
        subject = getattr(cfg, 'pdf_subject', '')
        keywords = getattr(cfg, 'pdf_keywords', '')
        creator = getattr(cfg, 'pdf_creator', '')
        # Aktuelle UI-Spaltenbreiten lesen (vor dem Dialog)
        ui_widths = self._read_ui_col_widths()
        # Device-Key und gespeicherte Hidden-Flags laden
        devices = wx.GetApp().GetTopWindow().devices
        device_key = devices.get_name() or ''
        col_order = getattr(cfg, 'pdf_columns_hidden', {}).get(device_key, None)
        # Ereignisnamen des aktuellen Geräts und gespeicherte Farben je Ereignis.
        event_names = self._device_events()
        event_colors = dict(getattr(cfg, 'pdf_event_colors', {}).get(device_key, {}) or {})
        fonts = {
            'header':       (getattr(cfg, 'pdf_font_header', 'DejaVu'),
                             getattr(cfg, 'pdf_font_size_header', 7),
                             getattr(cfg, 'pdf_font_bold_header', False),
                             getattr(cfg, 'pdf_font_italic_header', False)),
            'table_header': (getattr(cfg, 'pdf_font_table_header', 'DejaVu'),
                             getattr(cfg, 'pdf_font_size_table_header', 7),
                             getattr(cfg, 'pdf_font_bold_table_header', True),
                             getattr(cfg, 'pdf_font_italic_table_header', False)),
            'table_body':   (getattr(cfg, 'pdf_font_table_body', 'DejaVu'),
                             getattr(cfg, 'pdf_font_size_table_body', 7),
                             getattr(cfg, 'pdf_font_bold_table_body', False),
                             getattr(cfg, 'pdf_font_italic_table_body', False)),
        }
        if data_objects is None:
            data_objects = self.filtered_data
        preview_provider = self._pdf_preview_provider(data_objects)
        # Getrennt gespeicherte Fenstergeometrie/Zoom des PDF-Export-Dialogs.
        geom_hidden = getattr(cfg, 'pdf_dlg_geom_hidden', None)
        geom_visible = getattr(cfg, 'pdf_dlg_geom_visible', None)
        preview_zoom = getattr(cfg, 'pdf_preview_zoom', 1.0)
        dlg = PdfMetaDialog(self, self, title=title, subject=subject, author=author,
                            device_key=device_key, hidden_map=col_order, ui_widths=ui_widths,
                            event_names=event_names, event_colors=event_colors,
                            fonts=fonts, preview_provider=preview_provider,
                            geom_hidden=geom_hidden, geom_visible=geom_visible,
                            preview_zoom=preview_zoom, keywords=keywords, creator=creator)
        rc = dlg.ShowModal()
        # Fenstergeometrie und Zoom immer sichern (auch bei Abbruch).
        cfg.pdf_dlg_geom_hidden = list(dlg.geom_hidden)
        cfg.pdf_dlg_geom_visible = list(dlg.geom_visible)
        cfg.pdf_preview_zoom = float(dlg.preview_zoom)
        if rc == wx.ID_OK:
            meta = {
                'title':      dlg.meta_title,
                'subject':    dlg.meta_subject,
                'author':     dlg.meta_author,
                'keywords':   dlg.meta_keywords,
                'creator':    dlg.meta_creator,
                'pdf_columns': dlg.pdf_columns,
                'event_colors': dlg.event_colors,
                'fonts': dlg.fonts,
            }
            cfg.pdf_author = meta['author']
            cfg.pdf_title = meta['title']
            cfg.pdf_subject = meta['subject']
            cfg.pdf_keywords = meta['keywords']
            cfg.pdf_creator = meta['creator']
            # Ereignis-Farben pro Device speichern.
            if device_key:
                if not hasattr(cfg, 'pdf_event_colors') or not isinstance(cfg.pdf_event_colors, dict):
                    cfg.pdf_event_colors = {}
                cfg.pdf_event_colors[device_key] = dict(meta['event_colors'])
            _fonts = meta['fonts']
            (cfg.pdf_font_header, cfg.pdf_font_size_header,
             cfg.pdf_font_bold_header, cfg.pdf_font_italic_header) = _fonts['header']
            (cfg.pdf_font_table_header, cfg.pdf_font_size_table_header,
             cfg.pdf_font_bold_table_header, cfg.pdf_font_italic_table_header) = _fonts['table_header']
            (cfg.pdf_font_table_body, cfg.pdf_font_size_table_body,
             cfg.pdf_font_bold_table_body, cfg.pdf_font_italic_table_body) = _fonts['table_body']
            # Spaltenreihenfolge und Hidden-Flags pro Device speichern
            # Breite: die im Dialog gesetzte Breite (inkl. per Drag&Drop in der
            # Vorschau geänderter Spaltenbreiten) hat Vorrang; Fallback auf die
            # aktuelle UI-Breite der Loglist.
            if device_key:
                col_order = [
                    {'id': getattr(c, 'id', ''), 'hidden': getattr(c, 'hidden', False),
                     'title': getattr(c, 'title', ''),
                     'width': getattr(c, 'width', None) if getattr(c, 'width', None) is not None
                              else ui_widths.get(getattr(c, 'id', ''), None)}
                    for c in dlg.pdf_columns
                    if getattr(c, 'id', '')
                ]
                if not hasattr(cfg, 'pdf_columns_hidden') or not isinstance(cfg.pdf_columns_hidden, dict):
                    cfg.pdf_columns_hidden = {}
                cfg.pdf_columns_hidden[device_key] = col_order
            cfg.save()
        else:
            meta = None
            # Geometrie/Zoom auch bei Abbruch persistieren.
            cfg.save()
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
        if chosen_idx == 4:
            meta = dict(meta or {})
            meta['row_colors'] = self._row_colors_for(
                self.filtered_data, meta.get('event_colors'))
        self._write_export(path, chosen_idx, header, rows, meta=meta)

    def export_marked(self, filter_idx: int):
        """Exportiert die markierten Zeilen – alle Spalten."""
        selected_rows = self._get_selected_rows()
        if not selected_rows:
            return
        data_objects = [
            self.filtered_data[r]
            for r in selected_rows
            if 0 <= r < len(self.filtered_data)
        ]
        meta = {}
        if filter_idx == 4:
            # Vorschau soll die markierten Zeilen zeigen -> data_objects übergeben
            meta = self._ask_pdf_meta(data_objects=data_objects)
            if meta is None:
                return
        path, chosen_idx = self._ask_export_path(filter_idx)
        if path is None:
            return
        if chosen_idx == 4 and meta and 'pdf_columns' in meta:
            header, rows = self._pdf_columns_data(data_objects, meta['pdf_columns'])
        else:
            header, rows = self._all_columns_data(data_objects)
        if chosen_idx == 4:
            meta = dict(meta or {})
            meta['row_colors'] = self._row_colors_for(
                data_objects, meta.get('event_colors'))
        self._write_export(path, chosen_idx, header, rows, meta=meta)

    def save_as(self):
        """Speichert die gesamte Tabelle (alle Spalten) – öffnet FileDialog."""
        self.export_table(0)


class LoglistDVHandler(AbstractHandler):
    """ Persistance Handler for an LoglistDV. """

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
        # Persistente eigene Substring-Filter (Key = Spalten-ID)
        try:
            user_subs = getattr(list_ctrl, '_col_user_substrings', None)
            if user_subs is not None:
                # Nur dicts mit nicht-leeren Listen speichern, sortiert nach Key
                payload = {k: list(v) for k, v in user_subs.items() if v}
                self._pObject.SaveValue('col_user_substrings', payload)
        except Exception:
            pass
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
        # Persistente eigene Substring-Filter wiederherstellen
        try:
            stored = self._pObject.RestoreValue('col_user_substrings')
            if isinstance(stored, dict):
                clean: Dict[str, list] = {}
                for k, v in stored.items():
                    if not isinstance(k, str) or not v:
                        continue
                    if isinstance(v, (list, tuple)):
                        items = [str(s) for s in v if str(s).strip()]
                    else:
                        items = []
                    if items:
                        clean[k] = items
                list_ctrl._col_user_substrings = clean
        except Exception:
            pass
        return True

    def GetKind(self):
        return 'LoglistDV'
