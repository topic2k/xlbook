# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging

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
            | wx.TE_RICH2,
            name='AppLog'
        )
        self.dirty = False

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
        self.dirty = False
        self.QueueEvent(NBPageUnchanged(page=self, id=0))
