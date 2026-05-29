# -*- coding: utf-8 -*-
#
# Custom Persist-Handler für FindReplaceDialog, der Position/Größe verlässlich
# speichert und wiederherstellt (inkl. On-Screen-Check) und unabhängig davon
# funktioniert, ob wx beim Anzeigen eine automatische Repositionierung vornimmt.

from __future__ import annotations

import wx
import wx.lib.agw.persist as persist
from wx.lib.agw.persist.persist_handlers import TLWHandler


class AtlFindReplaceHandler(TLWHandler):
    """Eigener Persist-Handler für `wx.FindReplaceDialog`.

    - Speichert TLW-Position/Größe via Basisklasse.
    - Speichert zusätzlich die Find/Replace-Daten wie der Standard-Handler.
    - Stellt Position/Größe IMMER wieder her (auch wenn `hasSize` fehlt),
      und prüft, ob die Position auf einem sichtbaren Monitor liegt.
    """

    def Save(self):
        find_dialog = self._window
        obj = self._pObject

        # Strings/Flags wie im Standard-Handler speichern
        data = find_dialog.GetData()
        obj.SaveValue(persist.persist_handlers.PERSIST_FINDREPLACE_FLAGS, data.GetFlags())
        obj.SaveValue(persist.persist_handlers.PERSIST_FINDREPLACE_SEARCH, data.GetFindString())
        obj.SaveValue(persist.persist_handlers.PERSIST_FINDREPLACE_REPLACE, data.GetReplaceString())

        # TLW-Pos/Size etc. via Basisklasse
        return TLWHandler.Save(self)

    def Restore(self):
        tlw = self._window
        obj = self._pObject

        # 1) Strings/Flags wie im Standard-Handler wiederherstellen
        flags = obj.RestoreValue(persist.persist_handlers.PERSIST_FINDREPLACE_FLAGS)
        search = obj.RestoreValue(persist.persist_handlers.PERSIST_FINDREPLACE_SEARCH)
        replace = obj.RestoreValue(persist.persist_handlers.PERSIST_FINDREPLACE_REPLACE)

        try:
            data = tlw.GetData()
            if flags is not None:
                data.SetFlags(flags)
            if search is not None:
                data.SetFindString(search)
            if replace is not None:
                data.SetReplaceString(replace)
        except Exception:
            # Falls der Dialog noch keine Daten hat, ignorieren wir das still
            pass

        # 2) TLW-Position/Größe robust wiederherstellen (ohne hasSize-Abhängigkeit)
        x, y = obj.RestoreValue(persist.persist_handlers.PERSIST_TLW_X), obj.RestoreValue(persist.persist_handlers.PERSIST_TLW_Y)
        w, h = obj.RestoreValue(persist.persist_handlers.PERSIST_TLW_W), obj.RestoreValue(persist.persist_handlers.PERSIST_TLW_H)

        def _is_on_screen(x0: int, y0: int, w0: int | None = None, h0: int | None = None) -> bool:
            try:
                if wx.Display.GetFromPoint(wx.Point(int(x0), int(y0))) != wx.NOT_FOUND:
                    return True
                if w0 and h0 and wx.Display.GetFromPoint(wx.Point(int(x0) + int(w0), int(y0) + int(h0))) != wx.NOT_FOUND:
                    return True
            except Exception:
                pass
            return False

        # Position zuerst anwenden (wenn plausibel)
        if x is not None and y is not None:
            if _is_on_screen(x, y, int(w or 10), int(h or 10)):
                try:
                    tlw.Move(wx.Point(int(x), int(y)), wx.SIZE_ALLOW_MINUS_ONE)
                except Exception:
                    pass

        # Größe anwenden, wenn sinnvoll
        if w is not None and h is not None:
            try:
                if int(w) > 50 and int(h) > 50:
                    tlw.SetSize(wx.Size(int(w), int(h)))
            except Exception:
                pass

        # Maximized/Iconized falls vorhanden
        maximized = obj.RestoreValue(persist.persist_handlers.PERSIST_TLW_MAXIMIZED)
        if maximized:
            try:
                tlw.Maximize()
            except Exception:
                pass

        iconized = obj.RestoreValue(persist.persist_handlers.PERSIST_TLW_ICONIZED)
        if iconized:
            try:
                tlw.Iconize()
            except Exception:
                pass

        # Erfolg, wenn wir irgendeine der Eigenschaften zurücksetzen konnten
        return any(v is not None for v in (x, y, w, h, flags, search, replace))
