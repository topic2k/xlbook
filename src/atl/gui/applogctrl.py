# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging
import os
import subprocess

import wx

from .. import ids
from .. import logger
from ..atlevents import NBPageChanged, NBPageUnchanged
from wx.lib.agw import aui


class _AppLogHandler(logging.Handler):
    """ Logging-Handler, der Log-Records (WARNING+) an ein wx.TextCtrl
    weiterleitet. Die Ausgabe erfolgt thread-safe via ``wx.CallAfter``. """

    # Farben pro Log-Level
    LEVEL_COLOURS = {
        logging.WARNING: wx.Colour(200, 120, 0),    # Orange
        logging.ERROR: wx.Colour(200, 0, 0),        # Rot
        logging.CRITICAL: wx.Colour(160, 0, 0),     # Dunkelrot
    }

    def __init__(self, ctrl):
        super().__init__(level=logging.WARNING)
        self.ctrl = ctrl
        self.setFormatter(logging.Formatter(
            '%(asctime)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
        ))

    def emit(self, record):
        try:
            msg = self.format(record)
        except Exception:  # pragma: no cover
            self.handleError(record)
            return
        colour = self.LEVEL_COLOURS.get(record.levelno)
        wx.CallAfter(self._append, msg + '\n', colour)

    def _append(self, text, colour):
        ctrl = self.ctrl
        if not ctrl:
            return
        try:
            if colour is not None:
                ctrl.SetDefaultStyle(wx.TextAttr(colour))
            else:
                ctrl.SetDefaultStyle(wx.TextAttr(ctrl.GetForegroundColour()))
            ctrl.append_text(text)
        except RuntimeError:
            # Control bereits zerstört
            pass


class AppLogCtrl(wx.TextCtrl):
    @logger.log_it
    def __init__(self, parent):
        super().__init__(
            parent=parent,
            id=ids.ID_APP_LOG,
            style=wx.TE_MULTILINE
            | wx.TE_READONLY
            | wx.TE_NOHIDESEL
            | wx.TE_DONTWRAP
            | wx.TE_RICH2
            | wx.TE_AUTO_URL,
            name='AppLog'
        )
        self.dirty = False
        self._url_ranges: list[tuple[int, int, str]] = []  # (start, end, url)
        self._mouse_down_pos: wx.Point | None = None  # für Klick-vs-Drag-Erkennung

        # self.toplevel = parent.GetTopLevelParent()
        # tb = self.toplevel.FindWindowById(id=ids.ID_TB_LOGBOOK)
        aui_mgr = aui.GetManager(parent)
        aui_mgr.Bind(wx.EVT_TOOL, self.on_clear, id=ids.ID_CLEAR_LOG)
        wx.GetTopLevelParent(self).Bind(aui.EVT_AUINOTEBOOK_PAGE_CHANGED, self.on_notebook_changed)

        # Logger-Handler für Warnungen/Fehler registrieren, damit diese
        # auf der Notebook-Seite "Programm-Meldungen" sichtbar werden.
        self._log_handler = _AppLogHandler(self)
        logger.log.addHandler(self._log_handler)
        # Auch tufup-Logger einbinden (gleicher Stil wie in init_file_logging)
        logging.getLogger('tufup').addHandler(self._log_handler)
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)
        self.Bind(wx.EVT_TEXT_URL, self._on_url_click)
        self.Bind(wx.EVT_LEFT_DOWN, self._on_left_down)
        self.Bind(wx.EVT_LEFT_UP, self._on_left_up)
        self.Bind(wx.EVT_MOTION, self._on_mouse_motion)

    def _on_destroy(self, event):
        event.Skip()
        if event.GetEventObject() is not self:
            return
        try:
            logger.log.removeHandler(self._log_handler)
            logging.getLogger('tufup').removeHandler(self._log_handler)
        except Exception:
            pass

    def on_notebook_changed(self, event):
        event.Skip()
        if event.EventObject.GetCurrentPage() is self:
            self.dirty = False
            self.QueueEvent(NBPageUnchanged(page=self, id=0))

    def append_text(self, txt):
        self.AppendText(txt)
        if not self.dirty:
            self.dirty = True
            self.QueueEvent(NBPageChanged(page=self, id=0))

    @logger.log_it
    def on_clear(self, event=None):
        if event:
            event.Skip()
        self.Clear()
        self._url_ranges.clear()
        self.dirty = False
        self.QueueEvent(NBPageUnchanged(page=self, id=0))

    def show_crash_dir_link(self, crash_dir: str) -> None:
        """Hängt einen klickbaren Ordner-Link an den AppLog-Text an.

        Der Link wird blau und unterstrichen dargestellt. Ein Klick öffnet
        den Ordner im Windows-Explorer (via ``EVT_TEXT_URL``).
        """
        try:
            label = f'📁 Crash-Dump-Ordner öffnen: {crash_dir}\n'
            attr = wx.TextAttr(
                wx.Colour(0, 0, 200),
                wx.NullColour,
                wx.Font(
                    self.GetFont().GetPointSize(),
                    wx.FONTFAMILY_DEFAULT,
                    wx.FONTSTYLE_NORMAL,
                    wx.FONTWEIGHT_NORMAL,
                    underline=True,
                ),
            )
            attr.SetURL(crash_dir)
            start = self.GetLastPosition()
            self.append_text(label)
            end = self.GetLastPosition()
            self.SetStyle(start, end, attr)
            self._url_ranges.append((start, end, crash_dir))
        except Exception:
            pass

    def _on_url_click(self, event: wx.TextUrlEvent) -> None:
        """Öffnet den verknüpften Ordner im Windows-Explorer (via TE_AUTO_URL, nur für http-URLs)."""
        if not event.MouseEvent.LeftUp:
            event.Skip()
            return
        url = self.GetRange(event.GetURLStart(), event.GetURLEnd())
        self._open_url(url)

    def _on_mouse_motion(self, event: wx.MouseEvent) -> None:
        """Ändert den Mauszeiger auf Hand-Cursor wenn über einem Link."""
        event.Skip()
        try:
            pos = self.HitTestPos(event.GetPosition())
            if pos is None or len(pos) < 2:
                self.SetCursor(wx.NullCursor)
                return
            char_pos = pos[1]
            over_link = any(start <= char_pos < end for start, end, _ in self._url_ranges)
            if not over_link:
                attr = wx.TextAttr()
                over_link = self.GetStyle(char_pos, attr) and attr.HasURL()
            self.SetCursor(wx.Cursor(wx.CURSOR_HAND) if over_link else wx.NullCursor)
        except Exception:
            pass

    def _on_left_down(self, event: wx.MouseEvent) -> None:
        """Merkt sich die Mausposition beim Drücken der linken Taste."""
        event.Skip()
        self._mouse_down_pos = event.GetPosition()

    def _on_left_up(self, event: wx.MouseEvent) -> None:
        """Öffnet einen per SetURL markierten Pfad beim Linksklick (nicht bei Drag)."""
        event.Skip()
        try:
            # Drag erkennen: wenn die Maus seit MouseDown mehr als 4 Pixel bewegt wurde,
            # handelt es sich um eine Textauswahl – kein Link-Klick.
            down_pos = self._mouse_down_pos
            self._mouse_down_pos = None
            if down_pos is not None:
                dx = abs(event.GetX() - down_pos.x)
                dy = abs(event.GetY() - down_pos.y)
                if dx > 4 or dy > 4:
                    return
            pos = self.HitTestPos(event.GetPosition())
            if pos is None or len(pos) < 2:
                return
            char_pos = pos[1]
            # Zuerst eigene URL-Map prüfen (funktioniert auch bei TE_READONLY)
            for start, end, url in self._url_ranges:
                if start <= char_pos < end:
                    self._open_url(url)
                    return
            # Fallback: GetStyle (falls SetURL korrekt gespeichert wurde)
            attr = wx.TextAttr()
            if self.GetStyle(char_pos, attr) and attr.HasURL():
                self._open_url(attr.GetURL())
        except Exception:
            pass

    def _open_url(self, url: str) -> None:
        """Öffnet einen Pfad im Explorer oder eine URL im Browser."""
        try:
            if os.path.isdir(url):
                subprocess.Popen(['explorer', url])
            elif os.path.isfile(url):
                subprocess.Popen(['explorer', '/select,', url])
            else:
                wx.LaunchDefaultBrowser(url)
        except Exception:
            pass
