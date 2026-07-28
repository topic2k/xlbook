# -*- coding: utf-8 -*-

# Copyright (C) 2023 Torsten Pieper <t.pieper@alarm-tec.de>

import datetime
import logging

import wx
import wx.adv
import wx.grid

from .defs import *
from .celldlg import CellFormatDialog
from .gridmisc import XLCellRenderer, XLValidator
from .gridtable import XLTable, cell_type_from_format_type
from .undo import (
    UndoManager, CellRegionCommand, snapshot_cells,
    snapshot_row, snapshot_col,
    InsertRowsCommand, AppendRowsCommand, DeleteRowsCommand,
    InsertColsCommand, AppendColsCommand, DeleteColsCommand,
    MergeCellsCommand, UnmergeCellsCommand,
    ResizeCommand,
)


logger = logging.getLogger('xlbook.sheet')


# Sentinel-Einträge für die Werteliste des Autofilters.
# Diese Strings stehen in der Filtermenge stellvertretend für "Zelle ist leer"
# bzw. "Zelle ist nicht leer" und werden im Dialog als zusätzliche Einträge
# am Anfang der CheckListBox angezeigt.
AUTOFILTER_EMPTY = '<leere Zelle>'
AUTOFILTER_NON_EMPTY = '<nicht leere Zelle>'
# Aktions-Einträge: in der CheckListBox als Listeneinträge angeboten (statt
# als Buttons) und beim Anklicken als Aktion ausgeführt; sie landen niemals
# im Ergebnis-Filter.
AUTOFILTER_ALL = '<Alle>'
AUTOFILTER_NONE = '<Keine>'
# Visueller Trenner zwischen Spezial-Einträgen und realen Werten.
AUTOFILTER_SEPARATOR = '─' * 30


# noinspection PyPep8Naming
class Sheet(wx.grid.Grid):

    def __init__(self, parent, xlgrid_style=0, nrows=0, ncols=0):
        super().__init__(parent=parent, name='Sheet')
        self._xlgridStyle = xlgrid_style

        self._table = XLTable(parent)
        self.SetTable(self._table)

        self.SetDefaultCellOverflow(True)
        self.EnableGridLines(False)

        self.Bind(wx.EVT_KEY_UP, self.OnKeyUp)
        if xlgrid_style & XLBOOK_ENABLE_POPUPMENU:
            self.Bind(wx.grid.EVT_GRID_CELL_RIGHT_CLICK, self.OnGridPopupMenu)
            self.Bind(wx.grid.EVT_GRID_LABEL_RIGHT_CLICK, self.OnGridPopupMenu)
            wx.GetTopLevelParent(self).Bind(wx.EVT_CLOSE, self.delete)

        if nrows > 0 or ncols > 0:
            wx.CallAfter(self.AddCell, nrows, ncols)

        self.SetDefaultRenderer(XLCellRenderer())
        self.GetGridWindow().SetValidator(XLValidator())

        self.merged_cells = {}  # (row, col) -> (num_rows, num_cols)

        # Undo-/Redo-Historie (pro Sheet).
        self.undo_manager = UndoManager(owner=self)
        # Zwischenspeicher für den Vorher-Schnappschuss einer Inline-Bearbeitung.
        self._pending_edit_before = None
        self.Bind(wx.grid.EVT_GRID_CELL_CHANGING, self.OnCellChanging)
        self.Bind(wx.grid.EVT_GRID_CELL_CHANGED, self.OnCellChanged)

        # Autofilter state
        self._autofilter_enabled = False
        self._autofilter_row = 0  # Zeile, in der die Filter-Buttons erscheinen
        # col -> set(allowed_string_values) | None (None = alle erlaubt)
        self._col_filters = {}
        self._autofilter_hidden_rows = set()  # durch Filter ausgeblendete Zeilen
        self._released_attrs = []

        self.Bind(wx.grid.EVT_GRID_CELL_LEFT_CLICK, self._on_left_click_autofilter)

        # Größenänderung einer markierten Spalte/Zeile auf alle markierten
        # Spalten/Zeilen übertragen (analog zu Excel).
        self.Bind(wx.grid.EVT_GRID_COL_SIZE, self.OnColSize)
        self.Bind(wx.grid.EVT_GRID_ROW_SIZE, self.OnRowSize)

        # Vor dem Ziehen einer Zeilen-/Spaltengrenze wird beim Mausklick auf die
        # Kopfleiste ein Schnappschuss der aktuellen Größen abgelegt. Das
        # EVT_GRID_*_SIZE-Event liefert nur die neue Größe; die alte Größe wird
        # so für den Undo-Schritt zwischengespeichert.
        self._col_sizes_before = None
        self._row_sizes_before = None
        self.GetGridColLabelWindow().Bind(wx.EVT_LEFT_DOWN, self._on_col_label_left_down)
        self.GetGridRowLabelWindow().Bind(wx.EVT_LEFT_DOWN, self._on_row_label_left_down)


    def delete(self, event=None):
        try:
            wx.GetTopLevelParent(self).Unbind(wx.EVT_CLOSE, handler=self.delete)
        except Exception:
            pass
        try:
            self.Unbind(wx.EVT_KEY_UP, handler=self.OnKeyUp)
            self.Unbind(wx.grid.EVT_GRID_CELL_RIGHT_CLICK, handler=self.OnGridPopupMenu)
            self.Unbind(wx.grid.EVT_GRID_LABEL_RIGHT_CLICK, handler=self.OnGridPopupMenu)
            self.Unbind(wx.grid.EVT_GRID_CELL_LEFT_CLICK, handler=self._on_left_click_autofilter)
            self.Unbind(wx.grid.EVT_GRID_COL_SIZE, handler=self.OnColSize)
            self.Unbind(wx.grid.EVT_GRID_ROW_SIZE, handler=self.OnRowSize)
            self.Unbind(wx.grid.EVT_GRID_CELL_CHANGING, handler=self.OnCellChanging)
            self.Unbind(wx.grid.EVT_GRID_CELL_CHANGED, handler=self.OnCellChanged)
        except Exception:
            pass
        # Undo-/Redo-Historie freigeben, damit keine XLCell-/XLCellAttr-Kopien
        # das zerstörte Grid überleben.
        try:
            self._pending_edit_before = None
            if getattr(self, 'undo_manager', None) is not None:
                self.undo_manager.clear()
        except Exception:
            pass
        try:
            if self.IsCellEditControlEnabled():
                # DisableCellEditControl beendet den aktiven Editor sauber
                # (inkl. RemoveEventHandler in den XL*Editor.Destroy()-Methoden);
                # HideCellEditControl allein lässt pushed Event-Handler stehen
                # und führt beim anschließenden Window-Destroy zur Assertion
                # "any pushed event handlers must have been removed".
                self.DisableCellEditControl()
        except RuntimeError:
            pass
        # Gecachte Zell-Editoren rechtzeitig und sauber zerstören, SOLANGE das
        # Grid und die Editor-Controls noch leben. wxGrid cached pro Attribut
        # einen Editor samt Control (z. B. das DatePickerCtrl des XLDateEditor);
        # der beim Editieren gepushte Event-Handler bleibt dabei am Control
        # hängen. Wird das Grid anschließend über die Fensterhierarchie zerstört
        # (DeletePage -> wnd.Destroy()), wird das Control-Kindfenster zerstört,
        # OHNE dass wxGrid den gepushten Handler vorher entfernt -> Assertion
        # "any pushed event handlers must have been removed" bzw. – wenn der
        # Editor erst danach aufgelöst wird und dann auf das bereits zerstörte
        # Control zugreift – eine Access Violation. Indem wir die Editoren hier
        # über wxGrids eigene Maschinerie (editor.Destroy() -> DestroyControl)
        # zerstören, wird der Handler genau einmal entfernt und das Control
        # sauber freigegeben, bevor die Fensterhierarchie abgebaut wird.
        try:
            self._destroy_cached_editors()
        except Exception:
            pass
        # Etwaige zusätzlich auf dem Grid selbst liegende (gepushte) Event-
        # Handler entfernen – defensiv, für den seltenen Fall eines
        # zurückgebliebenen Fremd-Handlers. Der interne wxGrid-Handler (direkt
        # oberhalb des Grids selbst) muss erhalten bleiben, weil wxGrid ihn
        # selbst in seinem Destruktor entfernt. Bewusst NICHT über Identität
        # (nxt is self) prüfen: wxPython umhüllt dasselbe C++-Objekt bei jedem
        # Aufruf in ein neues Proxy-Objekt, wodurch "is" fehlschlägt.
        try:
            while True:
                top = self.GetEventHandler()
                nxt = top.GetNextHandler()
                if nxt is None:
                    break
                if nxt.GetNextHandler() is None:
                    break
                self.PopEventHandler(False)
        except Exception:
            pass
        # Defensiv: etwaige verbliebene gepushte Handler auf Kind-Fenstern
        # entfernen (Editor-Controls sind zu diesem Zeitpunkt bereits über
        # _destroy_cached_editors() sauber zerstört, sodass hier nur noch
        # Fremd-Handler auf sonstigen Kindfenstern behandelt werden).
        try:
            self._pop_child_pushed_handlers(self)
        except Exception:
            pass
        # Autofilter zurücksetzen: ausgeblendete Zeilen wieder einblenden,
        # damit der Grid in einem konsistenten Zustand zerstört wird.
        try:
            if self._autofilter_enabled or self._autofilter_hidden_rows:
                self._show_all_filtered_rows()
                self._col_filters.clear()
                self._autofilter_enabled = False
        except RuntimeError:
            pass
        if event:
            event.Skip()

    def _pop_child_pushed_handlers(self, window):
        # Rekursiv alle gepushten Event-Handler von den Kindfenstern entfernen.
        # Für das übergebene Fenster selbst wird NICHTS gepop't (dessen Handler
        # werden – falls nötig – von der aufrufenden Logik bzw. von wxGrid
        # behandelt); nur bei den Nachfahren wird der Handler-Stack bis auf das
        # Fenster selbst zurückgesetzt.
        try:
            children = list(window.GetChildren())
        except Exception:
            children = []
        for child in children:
            try:
                while True:
                    top = child.GetEventHandler()
                    # Das unterste Handler-Objekt des Stacks ist das Fenster
                    # selbst; es hat keinen Next-Handler. NICHT über die
                    # Identität (top is child) prüfen: wxPython umhüllt dasselbe
                    # C++-Objekt bei jedem Aufruf in ein NEUES Proxy-Objekt, so
                    # dass "is" fehlschlägt und PopEventHandler dann das Fenster
                    # selbst zu poppen versucht (Assertion "cannot pop the
                    # wxWindow itself"). Deshalb über GetNextHandler() == None
                    # abbrechen.
                    if top.GetNextHandler() is None:
                        break
                    child.PopEventHandler(False)
            except Exception:
                pass
            self._pop_child_pushed_handlers(child)

    def _destroy_cached_editors(self):
        # Zerstört alle gecachten Zell-Editoren, die aktuell ein lebendes
        # Control besitzen, über wxGrids eigene Maschinerie (editor.Destroy()
        # -> DestroyControl). Dadurch wird der beim Editieren gepushte Event-
        # Handler genau EINMAL vom Control entfernt und das Control-Kindfenster
        # sauber zerstört, SOLANGE das Grid noch lebt. Wird das erst beim Abbau
        # der Fensterhierarchie erledigt, schlägt der Fenster-Destruktor mit
        # "any pushed event handlers must have been removed" fehl bzw. es kommt
        # später beim Zugriff auf ein bereits zerstörtes Control zu einer
        # Access Violation.
        try:
            nrows = self.GetNumberRows()
            ncols = self.GetNumberCols()
        except Exception:
            return
        if nrows <= 0 or ncols <= 0:
            return
        # Schnell-Test: Nur wenn überhaupt ein Editor-Control als (Nachfahren-)
        # Kindfenster existiert, lohnt sich das (potenziell teure) Durchlaufen
        # aller Zellen. Ohne vorheriges Editieren gibt es keine Editor-Controls.
        if not self._has_live_editor_controls():
            return
        seen = set()
        for row in range(nrows):
            for col in range(ncols):
                try:
                    editor = self.GetCellEditor(row, col)
                except Exception:
                    continue
                if editor is None:
                    continue
                try:
                    if id(editor) not in seen:
                        ctrl = None
                        try:
                            ctrl = editor.GetControl()
                        except Exception:
                            ctrl = None
                        if ctrl is not None:
                            seen.add(id(editor))
                            try:
                                editor.Destroy()
                            except Exception:
                                pass
                finally:
                    try:
                        editor.DecRef()
                    except Exception:
                        pass

    def _has_live_editor_controls(self):
        # True, sobald irgendwo unterhalb des Grids ein Editor-Control (z. B.
        # DatePickerCtrl, CheckBox, TimeCtrl, NumCtrl) als Fenster existiert.
        editor_types = (wx.adv.DatePickerCtrl, wx.CheckBox)
        editor_type_names = ('TimeCtrl', 'NumCtrl')

        def scan(window):
            try:
                children = list(window.GetChildren())
            except Exception:
                return False
            for child in children:
                if isinstance(child, editor_types):
                    return True
                if child.__class__.__name__ in editor_type_names:
                    return True
                if scan(child):
                    return True
            return False

        try:
            return scan(self)
        except Exception:
            return False

    def release_data(self, dec_ref=True):
        try:
            if dec_ref:
                attrs = self._released_attrs
                self._released_attrs = []
                for attr in attrs:
                    if attr:
                        try:
                            while attr.GetRefCount() > 0:
                                attr.DecRef()
                        except Exception:
                            pass
                return

            # Undo-/Redo-Historie freigeben, bevor die Zell-Attribute abgeräumt
            # werden – die Kopien im Verlauf halten sonst XLCellAttr am Leben.
            self._pending_edit_before = None
            if getattr(self, 'undo_manager', None) is not None:
                self.undo_manager.clear()

            if self._table:
                released = set()
                for attr in self._table._orphan_attrs:
                    if attr and id(attr) not in released:
                        released.add(id(attr))
                        self._released_attrs.append(attr)
                self._table._orphan_attrs.clear()
                for row in self._table.cells:
                    for cell in row:
                        attr = getattr(cell, 'attr', None)
                        cell.attr = None
                        if attr and id(attr) not in released:
                            released.add(id(attr))
                            try:
                                while attr.GetRefCount() > 1:
                                    attr.DecRef()
                            except Exception:
                                pass
                            self._released_attrs.append(attr)
                self._table.cells.clear()
                self._table._attr_pool.clear()
                self._table._attr_owners.clear()
                self._table.book = None
        except Exception:
            pass

    def OnCellChanging(self, event):
        """Erfasst vor einer Inline-Bearbeitung den Zustand der Zelle."""
        row = event.GetRow()
        col = event.GetCol()
        try:
            self._pending_edit_before = snapshot_cells(self.GetTable(), [(row, col)])
        except Exception:
            self._pending_edit_before = None
        event.Skip()

    def OnCellChanged(self, event):
        """Legt nach einer Inline-Bearbeitung ein Undo-Kommando ab."""
        row = event.GetRow()
        col = event.GetCol()
        before = self._pending_edit_before
        self._pending_edit_before = None
        if before is not None:
            after = snapshot_cells(self.GetTable(), [(row, col)])
            self.undo_manager.push(
                CellRegionCommand(self.GetTable(), before, after, label='Wert ändern')
            )
        event.Skip()

    def do_undo(self, _event=None):
        """Macht die letzte Änderung rückgängig und stellt den Cursor wieder her."""
        if not self.undo_manager.can_undo():
            return
        self.undo_manager.undo()
        self.ForceRefresh()

    def do_redo(self, _event=None):
        """Wiederholt die zuletzt rückgängig gemachte Änderung."""
        if not self.undo_manager.can_redo():
            return
        self.undo_manager.redo()
        self.ForceRefresh()

    def OnKeyUp(self, event):
        if not event.ControlDown():
            event.Skip()
            return
        keycode = event.GetKeyCode()
        if keycode == 67:
            # Strg-C
            self.OnCopy(event)
        elif keycode == ord('Z'):
            # Strg-Z = Rückgängig, Strg-Umschalt-Z = Wiederholen
            if event.ShiftDown():
                self.do_redo()
            else:
                self.do_undo()
        elif keycode == ord('Y'):
            # Strg-Y = Wiederholen
            self.do_redo()
        else:
            event.Skip()

    def OnCopy(self, _):

        class Selection:
            cells = self.GetSelectedCells()
            blocksTL = self.GetSelectionBlockTopLeft()
            blocksBR = self.GetSelectionBlockBottomRight()
            rows = self.GetSelectedRows()
            cols = self.GetSelectedCols()

        h_align_to_str = {
            XLBOOK_ALIGN_INVALID: 'inherit',
            XLBOOK_ALIGN_LEFT: 'left',
            XLBOOK_ALIGN_RIGHT: 'right',
            XLBOOK_ALIGN_CENTER: 'middle',
            XLBOOK_ALIGN_BLOCK: 'justify',
            XLBOOK_ALIGN_FILLED: 'middle'
        }
        v_align_to_str = {
            XLBOOK_ALIGN_TOP: 'top',
            XLBOOK_ALIGN_CENTER: 'middle',
            XLBOOK_ALIGN_BOTTOM: 'bottom',
        }

        block_cnt = len(Selection.blocksTL)
        cell_cnt = len(Selection.cells)
        if block_cnt > 1 or cell_cnt > 1:
            dlg = wx.MessageDialog(
                parent=self,
                message="Es kann nur ein/e einzelne/r Block/Zelle kopiert werden.",
                caption="Hinweis",
                style=wx.ICON_INFORMATION
            )
            dlg.ShowModal()
            return

        copy_text = ''
        copy_html = '<html>\n<body>\n'
        t_body = ''
        if not self.IsSelection():
            row_start = row_end = self.GetGridCursorRow()
            col_start = col_end = self.GetGridCursorCol()
        elif len(Selection.rows) > 0:
            row_start, row_end = min(Selection.rows), max(Selection.rows)
            col_start, col_end = 0, self.GetNumberCols() - 1
        elif len(Selection.cols) > 0:
            row_start, row_end = 0, self.GetNumberRows() - 1
            col_start, col_end = min(Selection.cols), max(Selection.cols)
        elif block_cnt == 1:
            row_start, col_start = Selection.blocksTL[0]
            row_end, col_end = Selection.blocksBR[0]
        elif cell_cnt == 1:
            row_start, col_start = Selection.cells[0]
            row_end, col_end = Selection.cells[0]
        else:
            return

        for row in range(row_start, row_end + 1):
            row_text = ''
            row_html = ''
            for col in range(col_start, col_end + 1):
                h, v = self.GetCellAlignment(row, col)
                alignh = h_align_to_str.get(h, 'inherit')
                alignv = v_align_to_str.get(v, 'inherit')
                text = self.GetCellValueAsString(row, col)
                row_text += '%s' % text
                row_html += '\t<td style="text-align: %s; vertical-align: %s">%s</td>' % (alignh, alignv, text)
            copy_text += '%s\n' % row_text
            t_body += '<tr>%s</tr>\n' % row_html
        copy_html += '<table>\n%s</table>' % t_body
        copy_html += '\n</body>\n</html>'

        self.CopyToClipboard(copy_text, copy_html)

    @staticmethod
    def CopyToClipboard(copy_text, copy_html=None):
        data = wx.DataObjectComposite()
        data.Add(wx.TextDataObject(text=copy_text))
        if copy_html:
            data.Add(wx.HTMLDataObject(html=copy_html), preferred=True)

        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(data)
            wx.TheClipboard.Close()

    def OnGridPopupMenu(self, event):
        rows = self.GetNumberRows()
        if rows == 0:
            return

        rc_row = event.GetRow()
        rc_col = event.GetCol()

        selected_rows = self.GetSelectedRows()
        selected_cols = self.GetSelectedCols()
        selected_rows_count = len(selected_rows)
        selected_cols_count = len(selected_cols)

        row_label = self.GetRowLabelValue(rc_row)
        col_label = self.GetColLabelValue(rc_col)

        menu = wx.Menu()

        # Rückgängig / Wiederholen ganz oben im Menü.
        undo_label = self.undo_manager.undo_label()
        redo_label = self.undo_manager.redo_label()
        mn_undo = menu.Append(
            wx.ID_ANY,
            ('Rückgängig: %s' % undo_label) if undo_label else 'Rückgängig'
        )
        mn_undo.Enable(self.undo_manager.can_undo())
        self.Bind(wx.EVT_MENU, self.do_undo, mn_undo)
        mn_redo = menu.Append(
            wx.ID_ANY,
            ('Wiederholen: %s' % redo_label) if redo_label else 'Wiederholen'
        )
        mn_redo.Enable(self.undo_manager.can_redo())
        self.Bind(wx.EVT_MENU, self.do_redo, mn_redo)
        menu.AppendSeparator()

        if rc_row > -1:  # im Bereich von Zeilen
            if selected_rows_count > 1:  # mehr als eine Zeile markiert
                mn1 = menu.Append(wx.ID_ANY, f"{selected_rows_count} Zeilen vor dieser (Zeile {row_label}) einfügen")
                mn2 = menu.Append(wx.ID_ANY, f"{selected_rows_count} Zeilen am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, f"{selected_rows_count} markierte Zeilen löschen")
            else:  # keine oder nur eine Zeile markiert bzw. auf einer geklickt
                mn1 = menu.Append(wx.ID_ANY, f"eine Zeile vor dieser (Zeile {row_label}) einfügen")
                mn2 = menu.Append(wx.ID_ANY, "eine Zeile am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, f"Zeile {row_label} löschen")
            self.Bind(wx.EVT_MENU, lambda func: self.OnInsertRow(rc_row, selected_rows_count), mn1)
            self.Bind(wx.EVT_MENU, lambda func: self.OnAppendRow(selected_rows_count), mn2)
            self.Bind(wx.EVT_MENU, lambda func: self.OnDeleteRow(rc_row), mn3)
        # else:   # oberhalb der ersten Zeile (im Spaltenheader)
        #    pass

        if rc_col > -1:  # im Bereich von Spalten
            if selected_cols_count > 1:
                mn1 = menu.Append(wx.ID_ANY, f"{selected_cols_count} Spalten vor dieser (Spalte {col_label}) einfügen")
                mn2 = menu.Append(wx.ID_ANY, f"{selected_cols_count} Spalten am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, f"{selected_cols_count} Spalten löschen")
            else:
                mn1 = menu.Append(wx.ID_ANY, f"eine Spalte vor dieser (Spalte {col_label}) einfügen")
                mn2 = menu.Append(wx.ID_ANY, "eine Spalte am Ende anhängen")
                mn3 = menu.Append(wx.ID_ANY, f"Spalte {col_label} löschen")
            self.Bind(wx.EVT_MENU, lambda func: self.OnInsertCol(rc_col, selected_cols_count), mn1)
            self.Bind(wx.EVT_MENU, lambda func: self.OnAppendCol(selected_cols_count), mn2)
            self.Bind(wx.EVT_MENU, lambda func: self.OnDeleteCol(rc_col), mn3)
        # else:   # links von der ersten Spalte (im Zeilenheader)
        #    pass

        # Merged cells menu items
        menu.AppendSeparator()
        # "Zellen verbinden" – nur bei genau einem zusammenhängenden Block
        block_tl = self.GetSelectionBlockTopLeft()
        block_br = self.GetSelectionBlockBottomRight()
        cursor_row = self.GetGridCursorRow()
        cursor_col = self.GetGridCursorCol()
        can_merge = (
            len(block_tl) == 1
            and len(self.GetSelectedCells()) == 0
            and len(self.GetSelectedRows()) == 0
            and len(self.GetSelectedCols()) == 0
        )
        mn_merge = menu.Append(wx.ID_ANY, "Zellen verbinden")
        mn_merge.Enable(can_merge)
        if can_merge:
            merge_r1, merge_c1 = block_tl[0]
            merge_r2, merge_c2 = block_br[0]
            self.Bind(wx.EVT_MENU, lambda e, r1=merge_r1, c1=merge_c1, r2=merge_r2, c2=merge_c2: self.OnMergeCells(r1, c1, r2, c2), mn_merge)

        # "Verbindung aufheben" – wenn Cursor oder Selektion eine verbundene Zelle berührt
        def _find_merge_origin(row, col):
            """Gibt (r, c) der Ursprungszelle zurück, wenn (row, col) Teil eines Merge ist, sonst None."""
            if (row, col) in self.merged_cells:
                return row, col
            # Prüfe ob diese Zelle von einer anderen Zelle überdeckt wird
            nr, nc, kind = self.GetCellSize(row, col)
            if nr < 0 or nc < 0:
                # Überdeckte Zelle – suche Ursprung
                for (mr, mc), (mnr, mnc) in self.merged_cells.items():
                    if mr <= row < mr + mnr and mc <= col < mc + mnc:
                        return mr, mc
            return None

        merge_origin = _find_merge_origin(cursor_row, cursor_col)
        mn_unmerge = menu.Append(wx.ID_ANY, "Verbindung aufheben")
        mn_unmerge.Enable(merge_origin is not None)
        if merge_origin is not None:
            self.Bind(wx.EVT_MENU, lambda e, orig=merge_origin: self.OnUnmergeCells(*orig), mn_unmerge)

        menu.AppendSeparator()
        mn = menu.Append(wx.ID_ANY, "Kopieren")
        self.Bind(wx.EVT_MENU, self.OnCopy, mn)
        mn = menu.Append(wx.ID_ANY, f"Einfügen (in Zelle {col_label}:{row_label})")
        self.Bind(wx.EVT_MENU, lambda func: self.OnPaste(rc_row, rc_col, text), mn)

        text = ''
        if wx.TheClipboard.Open():
            data = wx.TextDataObject()
            clipboard_has_data = wx.TheClipboard.GetData(data)
            mn.Enable(clipboard_has_data)
            if clipboard_has_data:
                text = data.GetText()
            wx.TheClipboard.Close()

        if rc_col > -1 or rc_row > -1:
            menu.AppendSeparator()
        if rc_col == -1:
            mn = menu.Append(wx.ID_ANY, "Optimale Spaltenbreite (alle)")
        else:
            mn = menu.Append(wx.ID_ANY, f"Optimale Spaltenbreite (Spalte {col_label})")
        self.Bind(wx.EVT_MENU, lambda func: self.OnColAutosize(rc_col), mn)
        if rc_row == -1:
            mn = menu.Append(wx.ID_ANY, "Optimale Zeilenhöhe (alle)")
        else:
            mn = menu.Append(wx.ID_ANY, f"Optimale Zeilenhöhe (Zeile {row_label})")
        self.Bind(wx.EVT_MENU, lambda func: self.OnRowAutosize(rc_row), mn)

        menu.AppendSeparator()
        mn_fmt = menu.Append(wx.ID_ANY, "Zelle(n) formatieren...")
        self.Bind(wx.EVT_MENU, lambda e: self.OnFormatCells(rc_row, rc_col), mn_fmt)

        self.PopupMenu(menu)
        menu.Destroy()

    def OnFormatCells(self, rc_row, rc_col):
        """Öffnet den Dialog 'Zelle(n) formatieren' und wendet die Einstellungen an."""
        # Referenzzelle für Vorschau: Cursor oder angeklickte Zelle
        cursor_row = self.GetGridCursorRow()
        cursor_col = self.GetGridCursorCol()
        if rc_row >= 0:
            cursor_row = rc_row
        if rc_col >= 0:
            cursor_col = rc_col

        cell = self.GetCell(cursor_row, cursor_col)
        attr = cell.attr if cell else None

        dlg = CellFormatDialog(self, cell, attr)
        if dlg.ShowModal() != wx.ID_OK:
            dlg.Destroy()
            return

        fmt_type = dlg.get_format_type()
        fmt_str = dlg.get_format_str()
        font = dlg.get_font()
        txt_colour = dlg.get_text_colour()
        font_changed = dlg.is_font_changed()
        colour_changed = dlg.is_colour_changed()
        halign = dlg.get_halign()
        valign = dlg.get_valign()
        wrap = dlg.get_wrap()
        border_state = dlg.get_border_state()
        line_style = dlg.get_line_style()
        line_colour = dlg.get_line_colour()
        # Pristine-/Dirty-Flags der einzelnen Felder. Bei Mehrfachauswahl werden
        # nur die Felder auf alle Zielzellen angewendet, die der Benutzer
        # tatsächlich angefasst hat — andere Zell-Eigenschaften bleiben
        # unverändert (vermeidet ungewollte Vereinheitlichung).
        fmt_type_changed = dlg.is_format_type_changed()
        fmt_str_changed = dlg.is_format_str_changed()
        halign_changed = dlg.is_halign_changed()
        valign_changed = dlg.is_valign_changed()
        wrap_changed = dlg.is_wrap_changed()
        border_changed = dlg.is_border_changed()
        dlg.Destroy()

        # Alle betroffenen Zellen ermitteln
        cols = self.GetSelectedCols()
        rows = self.GetSelectedRows()
        cells = self.GetSelectedCells()
        block_tl = self.GetSelectionBlockTopLeft()
        block_br = self.GetSelectionBlockBottomRight()
        col_cnt = self.GetNumberCols()
        row_cnt = self.GetNumberRows()

        target_cells = set()
        for col in cols:
            for row in range(row_cnt):
                target_cells.add((row, col))
        for row in rows:
            for col in range(col_cnt):
                target_cells.add((row, col))
        for row, col in cells:
            target_cells.add((row, col))
        for nr in range(len(block_tl)):
            r1, c1 = block_tl[nr]
            r2, c2 = block_br[nr]
            for row in range(r1, r2 + 1):
                for col in range(c1, c2 + 1):
                    target_cells.add((row, col))
        if not target_cells:
            target_cells.add((cursor_row, cursor_col))

        # Vorher-Schnappschuss aller betroffenen Zellen für die Undo-Historie.
        undo_before = snapshot_cells(self.GetTable(), target_cells)

        def _snapshot(row, col):
            """Erfasst die für den Format-Dialog relevanten Attribute einer
            Zelle als vergleichbares Tuple."""
            c = self.GetCell(row, col)
            if c is None:
                return None
            a = c.attr
            fnt = self.GetCellFont(row, col)
            fnt_desc = fnt.GetNativeFontInfoDesc() if fnt and fnt.IsOk() else ''
            txt = self.GetCellTextColour(row, col)
            txt_t = tuple(txt.Get()) if txt and txt.IsOk() else None

            def _b(border):
                s, col_ = a.GetBorder(border)
                col_t = tuple(col_.Get()) if col_ and col_.IsOk() else None
                return s, col_t

            diag_col = a.border_diag_line_colour
            diag_col_t = tuple(diag_col.Get()) if diag_col and diag_col.IsOk() else None
            return (
                c.format_type, c.format_str, c.type,
                fnt_desc, txt_t,
                a.align_h, a.align_v, a.text_wrapped,
                _b(XLBOOK_BORDER_TOP),
                _b(XLBOOK_BORDER_RIGHT),
                _b(XLBOOK_BORDER_BOTTOM),
                _b(XLBOOK_BORDER_LEFT),
                a.border_diag_up, a.border_diag_down,
                a.border_diag_line_style, diag_col_t,
            )

        changed_cells = []
        for row, col in target_cells:
            # Zelle ggf. anlegen
            c = self.GetCell(row, col)
            if c is None:
                self.AddCell(row, col)
                c = self.GetCell(row, col)
            if c is None:
                continue

            before = _snapshot(row, col)
            c.attr = self.GetTable().EnsureOwnAttr(row, col)

            # Format – nur schreiben, wenn der Benutzer das Feld angefasst hat.
            if fmt_type_changed:
                self.GetTable().SetFormatType(row, col, fmt_type)
                # Zelltyp konsistent zum gewaehlten Format nachziehen. Frueher
                # wurde der Typ nur bei Datum/Uhrzeit gesetzt, wodurch z.B. eine
                # von Datum auf Text zurueckgestellte Zelle weiterhin den
                # Datepicker oeffnete und der Datumswert nicht in Text gewandelt
                # wurde. cell_type_from_format_type() liefert None, wenn der Typ
                # unveraendert bleiben soll.
                new_cell_type = cell_type_from_format_type(fmt_type, fmt_str)
                if new_cell_type is not None:
                    self.GetTable().SetType(row, col, new_cell_type)
            if fmt_str_changed:
                self.GetTable().SetFormatStr(row, col, fmt_str)

            # Schrift – nur schreiben, wenn der Benutzer den Font tatsächlich
            # angefasst hat oder die Zelle bereits einen explizit gesetzten
            # Font hatte (sonst würde die System-GUI-Default-Font implizit
            # gesetzt).
            if font_changed and font.IsOk():
                self.SetCellFont(row, col, font)
            # Textfarbe analog zur Schrift behandeln
            if colour_changed:
                self.SetCellTextColour(row, col, txt_colour)

            # Ausrichtung – pro Achse nur schreiben, wenn vom Benutzer geändert.
            cur_h = c.attr.align_h
            cur_v = c.attr.align_v
            new_h = halign if halign_changed else cur_h
            new_v = valign if valign_changed else cur_v
            if halign_changed or valign_changed:
                self.SetCellAlignment(row, col, new_h, new_v)
                c.attr.align_h = new_h
                c.attr.align_v = new_v
            if wrap_changed:
                c.attr.text_wrapped = 1 if wrap else 0

            # Rahmen – nur anwenden, wenn der Benutzer den Border-Tab angefasst
            # hat. Pro Rahmen vergleichen wir den aktuellen mit dem gewünschten
            # Zustand und schreiben nur bei tatsächlicher Änderung, damit
            # bestehende line_style/line_colour-Werte erhalten bleiben.
            if border_changed:
                a = c.attr
                _no = XLBOOK_LINE_STYLE_NO_LINE

                def _set(border, active):
                    cur_active = a.HasBorder(border)
                    cur_style, cur_col = a.GetBorder(border)
                    if active:
                        # Wenn Rahmen schon aktiv war UND Stil + Farbe identisch
                        # mit der Dialog-Vorgabe sind → nichts ändern
                        same_col = (cur_col is not None and cur_col.IsOk()
                                    and tuple(cur_col.Get()) == tuple(line_colour.Get()))
                        if cur_active and cur_style == line_style and same_col:
                            return
                        a.SetBorder(border, line_style, line_colour)
                    else:
                        if not cur_active:
                            return
                        # Rahmen löschen: direkt Attribut setzen
                        if border == XLBOOK_BORDER_TOP:
                            a.border_top_line_style = _no
                        elif border == XLBOOK_BORDER_RIGHT:
                            a.border_right_line_style = _no
                        elif border == XLBOOK_BORDER_BOTTOM:
                            a.border_bottom_line_style = _no
                        elif border == XLBOOK_BORDER_LEFT:
                            a.border_left_line_style = _no
                        elif border == XLBOOK_BORDER_DIAG_UP:
                            a.border_diag_up = False
                        elif border == XLBOOK_BORDER_DIAG_DOWN:
                            a.border_diag_down = False

                _set(XLBOOK_BORDER_TOP,       border_state['outer_top'])
                _set(XLBOOK_BORDER_RIGHT,     border_state['outer_right'])
                _set(XLBOOK_BORDER_BOTTOM,    border_state['outer_bottom'])
                _set(XLBOOK_BORDER_LEFT,      border_state['outer_left'])
                _set(XLBOOK_BORDER_DIAG_UP,   border_state['diag_up'])
                _set(XLBOOK_BORDER_DIAG_DOWN, border_state['diag_down'])

            # Nur als geändert vermerken, wenn sich der Snapshot tatsächlich
            # unterscheidet.
            after = _snapshot(row, col)
            if after != before:
                changed_cells.append((row, col))

        # EVT_XLBOOK_CELL_CHANGED nur für tatsächlich geänderte Zellen posten,
        # damit Listener (z.B. Property-Grid) auf Format-/Attribut-Änderungen reagieren können.
        if changed_cells:
            xlgrid = self.GetParent()
            for row, col in changed_cells:
                evt = GridXlCellChanged(row=row, col=col, value=self.GetCell(row, col).value, id=0)
                evt.SetEventObject(xlgrid)
                wx.PostEvent(xlgrid, evt)

            # Änderung als ein einzelnen Undo-Schritt ablegen.
            undo_before_subset = {rc: undo_before[rc] for rc in changed_cells}
            undo_after = snapshot_cells(self.GetTable(), changed_cells)
            self.undo_manager.push(
                CellRegionCommand(
                    self.GetTable(), undo_before_subset, undo_after,
                    label='Zellen formatieren'
                )
            )

        self.Refresh()

    def OnPaste(self, row, col, text):
        before = snapshot_cells(self.GetTable(), [(row, col)])
        self.SetCellValue(row, col, text)
        after = snapshot_cells(self.GetTable(), [(row, col)])
        self.undo_manager.push(
            CellRegionCommand(self.GetTable(), before, after, label='Einfügen')
        )

    def OnInsertRow(self, rc_row, selected_rows):
        new_rows = selected_rows if selected_rows > 0 else 1
        self.InsertRows(rc_row, new_rows)
        self.undo_manager.push(InsertRowsCommand(self, rc_row, new_rows))

    def OnAppendRow(self, selected_rows):
        new_rows = selected_rows if selected_rows > 0 else 1
        pos = self.GetNumberRows()
        self.AppendRows(new_rows)
        self.undo_manager.push(AppendRowsCommand(self, pos, new_rows))

    def OnDeleteRow(self, rc_row):
        if rc_row == -1:
            return
        delrows = self.GetSelectedRows()
        if not delrows:
            delrows = [rc_row]
        # Inhalt der zu löschenden Zeilen sichern (aufsteigend nach Index),
        # damit Undo sie mit ihrem ursprünglichen Inhalt wiederherstellen kann.
        table = self.GetTable()
        ncols = self.GetNumberCols()
        delrows = sorted(set(delrows))
        deleted = [(row, snapshot_row(table, row, ncols)) for row in delrows]
        removed = []
        for row in sorted(delrows, reverse=True):
            try:
                self.DeleteRows(row, 1)
                removed.append(row)
            except IndexError:
                continue
        if removed:
            deleted = [(row, content) for row, content in deleted if row in removed]
            self.undo_manager.push(DeleteRowsCommand(self, deleted))

    def OnInsertCol(self, rc_col, selected_cols):
        newcols = selected_cols if selected_cols > 0 else 1
        self.InsertCols(rc_col, newcols)
        self.undo_manager.push(InsertColsCommand(self, rc_col, newcols))

    def OnAppendCol(self, selected_cols):
        newcols = selected_cols if selected_cols > 0 else 1
        pos = self.GetNumberCols()
        self.AppendCols(newcols)
        self.undo_manager.push(AppendColsCommand(self, pos, newcols))

    def OnDeleteCol(self, rc_col):
        if rc_col == -1:
            return
        delcols = self.GetSelectedCols()
        if not delcols:
            delcols = [rc_col]
        # Inhalt der zu löschenden Spalten sichern (aufsteigend nach Index).
        table = self.GetTable()
        nrows = self.GetNumberRows()
        delcols = sorted(set(delcols))
        deleted = [(col, snapshot_col(table, col, nrows)) for col in delcols]
        removed = []
        for col in sorted(delcols, reverse=True):
            try:
                self.DeleteCols(col, 1)
                removed.append(col)
            except IndexError:
                continue
        if removed:
            deleted = [(col, content) for col, content in deleted if col in removed]
            self.undo_manager.push(DeleteColsCommand(self, deleted))

    def OnColAutosize(self, rc_col):
        if rc_col > -1:
            cols = self.GetSelectedCols()
            if not cols:
                cols = [rc_col]
        else:
            cols = list(range(self.GetNumberCols()))
        before = {c: self.GetColSize(c) for c in cols}
        if rc_col > -1:
            for col in cols:
                self.AutoSizeColumn(col, setAsMin=False)
        else:
            self.AutoSizeColumns(setAsMin=False)
        after = {c: self.GetColSize(c) for c in cols}
        self._push_resize_command('col', before, after, 'Spaltenbreite anpassen')

    def OnRowAutosize(self, rc_row):
        if rc_row > -1:
            rows = self.GetSelectedRows()
            if not rows:
                rows = [rc_row]
        else:
            rows = list(range(self.GetNumberRows()))
        before = {r: self.GetRowSize(r) for r in rows}
        if rc_row > -1:
            for row in rows:
                self.AutoSizeRow(row, setAsMin=False)
        else:
            self.AutoSizeRows(setAsMin=False)
        after = {r: self.GetRowSize(r) for r in rows}
        self._push_resize_command('row', before, after, 'Zeilenhöhe anpassen')

    def _on_col_label_left_down(self, event):
        """Legt beim Mausklick auf die Spaltenkopfleiste einen Schnappschuss der
        aktuellen Spaltenbreiten ab (Vorher-Zustand für den Undo-Schritt)."""
        try:
            self._col_sizes_before = {
                c: self.GetColSize(c) for c in range(self.GetNumberCols())
            }
        except Exception:
            self._col_sizes_before = None
        event.Skip()

    def _on_row_label_left_down(self, event):
        """Legt beim Mausklick auf die Zeilenkopfleiste einen Schnappschuss der
        aktuellen Zeilenhöhen ab (Vorher-Zustand für den Undo-Schritt)."""
        try:
            self._row_sizes_before = {
                r: self.GetRowSize(r) for r in range(self.GetNumberRows())
            }
        except Exception:
            self._row_sizes_before = None
        event.Skip()

    def _push_resize_command(self, axis, before, after, label):
        """Legt aus Vorher-/Nachher-Größen einen Undo-Schritt ab.

        Nur tatsächlich geänderte Zeilen/Spalten werden aufgenommen; ist nichts
        geändert, wird kein Kommando erzeugt.
        """
        changed_before = {}
        changed_after = {}
        for index, old in before.items():
            new = after.get(index)
            if new is not None and new != old:
                changed_before[index] = old
                changed_after[index] = new
        if changed_before:
            self.undo_manager.push(
                ResizeCommand(self, axis, changed_before, changed_after, label=label)
            )

    def _record_size_change(self, axis, indices):
        """Zeichnet eine per Maus ausgelöste Größenänderung als Undo-Schritt auf.

        Die Vorher-Größen stammen aus dem beim Mausklick auf die Kopfleiste
        abgelegten Schnappschuss.
        """
        before_all = self._col_sizes_before if axis == 'col' else self._row_sizes_before
        # Schnappschuss nur einmal je Ziehvorgang verwenden.
        if axis == 'col':
            self._col_sizes_before = None
        else:
            self._row_sizes_before = None
        if not before_all:
            return
        get_size = self.GetColSize if axis == 'col' else self.GetRowSize
        before = {idx: before_all[idx] for idx in indices if idx in before_all}
        after = {idx: get_size(idx) for idx in indices}
        label = 'Spaltenbreite ändern' if axis == 'col' else 'Zeilenhöhe ändern'
        self._push_resize_command(axis, before, after, label)

    def OnColSize(self, event):
        """Überträgt eine geänderte Spaltenbreite auf alle markierten Spalten.

        Wird eine Spalte, die Teil der aktuellen Spaltenauswahl ist, in der
        Breite geändert, erhalten alle übrigen markierten Spalten dieselbe
        Breite (analog zu Excel). Die Änderung wird als ein Undo-Schritt
        aufgezeichnet.
        """
        col = event.GetRowOrCol()
        selected_cols = self.GetSelectedCols()
        if col in selected_cols and len(selected_cols) > 1:
            new_size = self.GetColSize(col)
            affected = list(selected_cols)
            for c in selected_cols:
                if c != col:
                    self.SetColSize(c, new_size)
            self.ForceRefresh()
        else:
            affected = [col]
        self._record_size_change('col', affected)
        event.Skip()

    def OnRowSize(self, event):
        """Überträgt eine geänderte Zeilenhöhe auf alle markierten Zeilen.

        Wird eine Zeile, die Teil der aktuellen Zeilenauswahl ist, in der Höhe
        geändert, erhalten alle übrigen markierten Zeilen dieselbe Höhe (analog
        zu Excel). Die Änderung wird als ein Undo-Schritt aufgezeichnet.
        """
        row = event.GetRowOrCol()
        selected_rows = self.GetSelectedRows()
        if row in selected_rows and len(selected_rows) > 1:
            new_size = self.GetRowSize(row)
            affected = list(selected_rows)
            for r in selected_rows:
                if r != row:
                    self.SetRowSize(r, new_size)
            self.ForceRefresh()
        else:
            affected = [row]
        self._record_size_change('row', affected)
        event.Skip()

    def OnMergeCells(self, r1, c1, r2, c2):
        nr = r2 - r1 + 1
        nc = c2 - c1 + 1
        self.SetCellSize(r1, c1, nr, nc)
        self.merged_cells[(r1, c1)] = (nr, nc)
        self.Refresh()
        self.undo_manager.push(MergeCellsCommand(self, r1, c1, nr, nc))

    def OnUnmergeCells(self, row, col):
        if (row, col) not in self.merged_cells:
            return
        nr, nc = self.merged_cells.pop((row, col))
        self.SetCellSize(row, col, 1, 1)
        self.Refresh()
        self.undo_manager.push(UnmergeCellsCommand(self, row, col, nr, nc))

    def AddCell(self, row, col):
        self.GetTable().AddCell(row, col)

    def GetCell(self, row, col):
        return self.GetTable().GetCell(row, col)

    def GetCellBorder(self, row, col, border):
        attr = self.GetTable().GetAttr(row, col)
        return attr.GetBorder(border)

    def SetCellValue(self, row, col, value):
        self.GetTable().SetValue(row, col, value)

    def SetValueAutoType(self, row, col, value):
        """ Set cell value and automaticaly set the cell type. """
        self.GetTable().SetValueAutoType(row, col, value)

    def SetCellType(self, row, col, cell_typ):
        self.GetTable().SetType(row, col, cell_typ)
        
    def SetCellFormatStr(self, row, col, format_str):
        self.GetTable().SetFormatStr(row, col, format_str)

    def SetCellDtFormatStr(self, row, col, format_str):
        self.GetTable().SetDtFormatStr(row, col, format_str)

    def SetCellBackgroundColour(self, row, col, colour):
        attr = self.GetTable().EnsureOwnAttr(row, col)
        attr.SetBackgroundColour(colour)

    def SetRowBackgroundColour(self, row, colour):
        nrows = self.GetNumberRows()
        if row > nrows:
            raise ValueError

        table = self.GetTable()
        for col in range(self.GetNumberCols()):
            attr = table.EnsureOwnAttr(row, col)
            attr.SetBackgroundColour(colour)

    def GetCellValueAsString(self, row, col):
        return self.GetTable().GetValueAsString(row, col)

    def GetCellValueAsCustom(self, row, col, type_name):
        return self.GetTable().GetValueAsCustom(row, col, type_name)

    def SetColAlignment(self, col, horiz, vert):
        for row in range(self.GetNumberRows()):
            self.SetCellAlignment(row, col, horiz, vert)

    def SetRowAlignment(self, row, horiz, vert):
        for col in range(self.GetNumberCols()):
            self.SetCellAlignment(row, col, horiz, vert)

    def GetTable(self) -> XLTable:
        """
        GetTable() -> GridTableBase

        Returns a base pointer to the current table object.
        """
        return self._table

    # --- Autofilter ----------------------------------------------------------

    def is_autofilter_enabled(self):
        return self._autofilter_enabled

    def get_autofilter_row(self):
        return self._autofilter_row

    def enable_autofilter(self, enabled=True, row=0):
        """De-/aktiviert den Autofilter für dieses Sheet.

        Bei Aktivierung wird in der angegebenen Zeile (Default: erste Zeile)
        ein Dropdown-Dreieck pro Spalte gezeichnet, über das eine
        Filter-Auswahl per Popup möglich ist.

        Bei Deaktivierung werden alle durch den Filter ausgeblendeten Zeilen
        wieder eingeblendet und sämtliche Filterkriterien verworfen.
        """
        if enabled:
            self._autofilter_enabled = True
            self._autofilter_row = row
        else:
            self._autofilter_enabled = False
            self._col_filters.clear()
            self._show_all_filtered_rows()
        self.ForceRefresh()

    def toggle_autofilter(self, row=0):
        self.enable_autofilter(not self._autofilter_enabled, row=row)

    def clear_autofilter(self):
        """Hebt alle gesetzten Filterkriterien auf, ohne den Autofilter
        zu deaktivieren."""
        self._col_filters.clear()
        self._show_all_filtered_rows()
        self.ForceRefresh()

    def get_column_filter(self, col):
        """Liefert den aktuellen Filter der Spalte ``col`` oder ``None``,
        wenn kein Filter gesetzt ist.

        Rückgabewerte:
        - ``None``: kein Filter aktiv
        - ``set`` von Strings: Werteliste-Filter (sichtbare Werte)
        - ``dict`` mit Schlüssel ``kind``
          (``'date_range'``/``'time_range'``/``'datetime_range'``),
          ``from`` und ``to``: Bereichsfilter
        """
        return self._col_filters.get(col)

    def get_filtered_columns(self):
        """Liefert eine Liste der Spalten-Indizes mit aktiv gesetztem
        Filter."""
        return list(self._col_filters.keys())

    def set_column_filter(self, col, values):
        """Setzt einen Werteliste-Filter für die Spalte ``col``.

        ``values`` ist ein Iterable der sichtbar zu haltenden Stringwerte.
        Werte, die nicht in ``values`` enthalten sind, werden ausgeblendet.
        ``None`` oder eine leere Auswahl, die alle Spaltenwerte umfasst,
        entfernt den Filter (siehe ``clear_column_filter``).
        Aktiviert den Autofilter automatisch, falls noch nicht aktiv.
        """
        if values is None:
            self.clear_column_filter(col)
            return
        allowed = {str(v) for v in values}
        # Sentinel-Behandlung: enthält ``values`` einen leeren String,
        # interpretieren wir das als "leere Zellen sichtbar". Sentinels
        # werden ergänzt, damit das Match in ``_row_matches_filter`` greift.
        if '' in allowed:
            allowed.discard('')
            allowed.add(AUTOFILTER_EMPTY)
        # nicht-leere Zellen sind sichtbar, sobald irgendein konkreter Wert
        # in der Auswahl steht -> NON_EMPTY-Sentinel automatisch setzen.
        if any(v not in (AUTOFILTER_EMPTY, AUTOFILTER_NON_EMPTY)
               for v in allowed):
            allowed.add(AUTOFILTER_NON_EMPTY)
        unique = set(self._column_unique_values(col))
        # wenn alle Werte (inkl. evtl. leerer Zelle) erlaubt sind,
        # ist der Filter überflüssig.
        all_visible = True
        for u in unique:
            if u == '':
                if AUTOFILTER_EMPTY not in allowed:
                    all_visible = False
                    break
            else:
                if AUTOFILTER_NON_EMPTY not in allowed or u not in allowed:
                    all_visible = False
                    break
        if unique and all_visible:
            self.clear_column_filter(col)
            return
        if not self._autofilter_enabled:
            self.enable_autofilter(True)
        self._col_filters[col] = allowed
        self._apply_filters()
        self.ForceRefresh()

    def set_column_empty_filter(self, col):
        """Setzt den Spezialfilter "nur leere Zellen anzeigen" für die
        Spalte ``col`` (entspricht dem Listen-Eintrag ``<leere Zelle>``
        im Filter-Dialog).

        Aktiviert den Autofilter automatisch, falls noch nicht aktiv.
        Enthält die Spalte keinerlei leere Zellen, werden nach Anwendung
        alle Datenzeilen ausgeblendet.
        """
        if not self._autofilter_enabled:
            self.enable_autofilter(True)
        self._col_filters[col] = {AUTOFILTER_EMPTY}
        self._apply_filters()
        self.ForceRefresh()

    def set_column_non_empty_filter(self, col):
        """Setzt den Spezialfilter "nur nicht-leere Zellen anzeigen" für
        die Spalte ``col`` (entspricht dem Button ``nicht leere Zellen``
        bzw. dem Sentinel ``<nicht leere Zelle>`` im Filter-Dialog).

        Aktiviert den Autofilter automatisch, falls noch nicht aktiv.
        """
        if not self._autofilter_enabled:
            self.enable_autofilter(True)
        self._col_filters[col] = {AUTOFILTER_NON_EMPTY}
        self._apply_filters()
        self.ForceRefresh()

    def set_column_hide_all_filter(self, col):
        """Setzt den Spezialfilter "alle Zeilen ausblenden" für die
        Spalte ``col`` (entspricht dem Button ``Keine`` im
        Filter-Dialog: keine Werte gewählt → keine Zeile sichtbar).

        Aktiviert den Autofilter automatisch, falls noch nicht aktiv.
        """
        if not self._autofilter_enabled:
            self.enable_autofilter(True)
        # Leeres Set → weder leere noch nicht-leere Zellen werden
        # akzeptiert → alle Datenzeilen werden ausgeblendet.
        self._col_filters[col] = set()
        self._apply_filters()
        self.ForceRefresh()

    def set_column_show_all_filter(self, col):
        """Hebt den Filter der Spalte ``col`` auf (entspricht dem Button
        ``Alle`` im Filter-Dialog). Synonym für ``clear_column_filter``."""
        self.clear_column_filter(col)

    def set_column_date_range_filter(self, col, date_from=None, date_to=None):
        """Setzt einen Datumsbereich-Filter für die Spalte ``col``.

        ``date_from``/``date_to`` sind ``datetime.date``/``datetime.datetime``
        oder ``None`` (offene Schranke). Sind beide ``None``, wird der
        Filter entfernt. Aktiviert den Autofilter automatisch.
        """
        self._set_range_filter(col, 'date_range', date_from, date_to)

    def set_column_time_range_filter(self, col, time_from=None, time_to=None):
        """Setzt einen Zeitbereich-Filter für die Spalte ``col``.

        ``time_from``/``time_to`` sind ``datetime.time`` oder ``None``.
        Sind beide ``None``, wird der Filter entfernt. Aktiviert den
        Autofilter automatisch.
        """
        self._set_range_filter(col, 'time_range', time_from, time_to)

    def set_column_datetime_range_filter(self, col, dt_from=None, dt_to=None):
        """Setzt einen Datum-/Zeitbereich-Filter für die Spalte ``col``.

        ``dt_from``/``dt_to`` sind ``datetime.datetime`` oder ``None``.
        Sind beide ``None``, wird der Filter entfernt. Aktiviert den
        Autofilter automatisch.
        """
        self._set_range_filter(col, 'datetime_range', dt_from, dt_to)

    def _set_range_filter(self, col, kind, lo, hi):
        # Normalisierung passend zu _row_matches_filter
        def _norm(v):
            if v is None:
                return None
            if kind == 'date_range':
                if isinstance(v, datetime.datetime):
                    return v.date()
                if isinstance(v, datetime.date):
                    return v
                if isinstance(v, wx.DateTime) and v.IsValid():
                    return datetime.date(v.GetYear(), v.GetMonth() + 1, v.GetDay())
            elif kind == 'time_range':
                if isinstance(v, datetime.datetime):
                    return v.time().replace(microsecond=0)
                if isinstance(v, datetime.time):
                    return v.replace(microsecond=0)
                if isinstance(v, wx.DateTime) and v.IsValid():
                    return datetime.time(v.GetHour(), v.GetMinute(), v.GetSecond())
            else:  # datetime_range
                if isinstance(v, datetime.datetime):
                    return v
                if isinstance(v, datetime.date):
                    return datetime.datetime(v.year, v.month, v.day)
                if isinstance(v, wx.DateTime) and v.IsValid():
                    return datetime.datetime(
                        v.GetYear(), v.GetMonth() + 1, v.GetDay(),
                        v.GetHour(), v.GetMinute(), v.GetSecond()
                    )
            raise TypeError(
                "Unsupported value type for %s: %r" % (kind, type(v))
            )

        lo_n = _norm(lo)
        hi_n = _norm(hi)
        if lo_n is None and hi_n is None:
            self.clear_column_filter(col)
            return
        if not self._autofilter_enabled:
            self.enable_autofilter(True)
        self._col_filters[col] = {'kind': kind, 'from': lo_n, 'to': hi_n}
        self._apply_filters()
        self.ForceRefresh()

    def clear_column_filter(self, col):
        """Entfernt den Filter der Spalte ``col`` (ohne den Autofilter
        insgesamt zu deaktivieren). Zuvor durch diesen Filter ausgeblendete
        Zeilen werden ggf. wieder eingeblendet (sofern keine andere Spalte
        sie noch ausschließt)."""
        if self._col_filters.pop(col, None) is None:
            return
        self._apply_filters()
        self.ForceRefresh()

    def _show_all_filtered_rows(self):
        for r in list(self._autofilter_hidden_rows):
            try:
                self.ShowRow(r)
            except Exception:
                pass
        self._autofilter_hidden_rows.clear()

    def _column_unique_values(self, col):
        """Liefert eine sortierte Liste eindeutiger Stringwerte der Spalte
        unterhalb der Filter-Zeile."""
        values = set()
        nrows = self.GetNumberRows()
        first = self._autofilter_row + 1
        for r in range(first, nrows):
            try:
                v = self.GetTable().GetValueAsString(r, col)
            except Exception:
                v = ''
            if v is None:
                v = ''
            values.add(str(v))
        return sorted(values, key=lambda s: (s == '', s.lower()))

    def _column_temporal_kind(self, col):
        """Liefert 'date', 'time', 'datetime' oder ``None``.

        Auswertung erfolgt über die Zellen unterhalb der Filter-Zeile:
        sind alle nicht-leeren Zellen vom Typ DATE, wird anhand des
        ``format_type`` bzw. ``dt_format_str`` zwischen Datum, Uhrzeit
        und Datum+Uhrzeit unterschieden.
        """
        nrows = self.GetNumberRows()
        first = self._autofilter_row + 1
        table = self.GetTable()
        any_date = False
        any_non_date = False
        has_date_part = False
        has_time_part = False
        for r in range(first, nrows):
            try:
                cell = table.GetCell(r, col)
            except Exception:
                continue
            if cell is None:
                continue
            if cell.type in (XLBOOK_CELL_EMPTY, XLBOOK_CELL_BLANK):
                continue
            if cell.value in (None, ''):
                continue
            if cell.type == XLBOOK_CELL_DATE:
                any_date = True
                fmt_type = getattr(cell, 'format_type', XLBOOK_FORMAT_UNKNOWN)
                dt_fmt = getattr(cell, 'dt_format_str', '') or ''
                if fmt_type == XLBOOK_FORMAT_TIME:
                    has_time_part = True
                elif fmt_type == XLBOOK_FORMAT_DATE:
                    has_date_part = True
                    if any(tok in dt_fmt for tok in ('%H', '%I', '%M', '%S', '%p')):
                        has_time_part = True
                else:
                    # Heuristik anhand dt_format_str
                    if any(tok in dt_fmt for tok in ('%Y', '%m', '%d', '%y', '%b', '%B', '%a', '%A', '%x')):
                        has_date_part = True
                    if any(tok in dt_fmt for tok in ('%H', '%I', '%M', '%S', '%p', '%X')):
                        has_time_part = True
            else:
                any_non_date = True
        if not any_date or any_non_date:
            return None
        if has_date_part and has_time_part:
            return 'datetime'
        if has_time_part and not has_date_part:
            return 'time'
        return 'date'

    @staticmethod
    def _value_to_pydatetime(value):
        """Konvertiert Zellwerte (``wx.DateTime``/``datetime``) in
        ``datetime.datetime``. Liefert ``None``, wenn nicht konvertierbar."""
        if value is None or value == '':
            return None
        if isinstance(value, datetime.datetime):
            return value
        if isinstance(value, datetime.date):
            return datetime.datetime(value.year, value.month, value.day)
        if isinstance(value, datetime.time):
            return datetime.datetime(1970, 1, 1, value.hour, value.minute, value.second)
        if isinstance(value, wx.DateTime):
            if not value.IsValid():
                return None
            return datetime.datetime(
                value.GetYear(), value.GetMonth() + 1, value.GetDay(),
                value.GetHour(), value.GetMinute(), value.GetSecond()
            )
        return None

    def _row_matches_filter(self, row, col, flt):
        """Prüft, ob ``row`` den Filter ``flt`` der Spalte ``col`` erfüllt."""
        if flt is None:
            return True
        # Bereichsfilter (dict)
        if isinstance(flt, dict) and flt.get('kind') in ('date_range', 'time_range', 'datetime_range'):
            try:
                cell = self.GetTable().GetCell(row, col)
            except Exception:
                return False
            if cell is None:
                return False
            dt = self._value_to_pydatetime(cell.value)
            if dt is None:
                return False
            kind = flt['kind']
            if kind == 'date_range':
                v = dt.date()
            elif kind == 'time_range':
                v = dt.time().replace(microsecond=0)
            else:
                v = dt
            lo = flt.get('from')
            hi = flt.get('to')
            if lo is not None and v < lo:
                return False
            if hi is not None and v > hi:
                return False
            return True
        # Werteliste (set)
        try:
            v = self.GetTable().GetValueAsString(row, col)
        except Exception:
            v = ''
        if v is None:
            v = ''
        v = str(v)
        if v == '':
            # leere Zelle: nur sichtbar, wenn der Sentinel-Eintrag gesetzt ist
            return AUTOFILTER_EMPTY in flt
        # nicht-leere Zelle: sichtbar, wenn der konkrete Wert in der Auswahl
        # enthalten ist ODER ausschließlich der NON_EMPTY-Sentinel gesetzt ist
        # (Master-Toggle "alle nicht-leeren Zellen anzeigen", ohne dass
        # einzelne Werte explizit ausgewählt wurden).
        if v in flt:
            return True
        if AUTOFILTER_NON_EMPTY in flt:
            # nur sentinel(s) gesetzt -> alle nicht-leeren sichtbar
            real = [x for x in flt
                    if x not in (AUTOFILTER_EMPTY, AUTOFILTER_NON_EMPTY)]
            if not real:
                return True
        return False

    def _apply_filters(self):
        """Wendet die aktuellen Filterkriterien an, indem nicht passende
        Zeilen ausgeblendet werden."""
        if not self._autofilter_enabled:
            return
        nrows = self.GetNumberRows()
        first = self._autofilter_row + 1
        # Zuerst zuvor ausgeblendete Zeilen wieder einblenden, neu bewerten
        self._show_all_filtered_rows()
        if not self._col_filters:
            return
        for r in range(first, nrows):
            visible = True
            for col, flt in self._col_filters.items():
                if not self._row_matches_filter(r, col, flt):
                    visible = False
                    break
            if not visible:
                try:
                    self.HideRow(r)
                    self._autofilter_hidden_rows.add(r)
                except Exception:
                    pass

    def _on_left_click_autofilter(self, event):
        if not self._autofilter_enabled:
            event.Skip()
            return
        row = event.GetRow()
        col = event.GetCol()
        if row != self._autofilter_row or col < 0:
            event.Skip()
            return
        # Treffer auf Filter-Button (rechtes Cell-Ende) prüfen
        rect = self.CellToRect(row, col)
        gw = self.GetGridWindow()
        try:
            mx, my = gw.ScreenToClient(wx.GetMousePosition())
            x, _y = self.CalcUnscrolledPosition(mx, my)
        except Exception:
            event.Skip()
            return
        btn_w = XLBOOK_AUTOFILTER_BTN_WIDTH
        if rect.x + rect.width - btn_w <= x <= rect.x + rect.width:
            self._show_autofilter_popup(col)
            # Auswahl/Edit verhindern
            try:
                event.Veto()
            except Exception:
                pass
            return
        event.Skip()

    def _show_autofilter_popup(self, col):
        values = self._column_unique_values(col)
        current = self._col_filters.get(col)
        kind = self._column_temporal_kind(col)
        dlg = _AutofilterDialog(self, values, current, temporal_kind=kind)
        try:
            if dlg.ShowModal() == wx.ID_OK:
                result = dlg.get_filter_result()
                if result is None:
                    # kein Filter
                    self._col_filters.pop(col, None)
                else:
                    self._col_filters[col] = result
                self._apply_filters()
                self.ForceRefresh()
        finally:
            dlg.Destroy()


# noinspection PyPep8Naming
class _AutofilterDialog(wx.Dialog):
    """Filterauswahl-Dialog: Werteliste plus optional Datums-/Zeitbereich.

    Für Spalten, die nur Datums-/Zeitwerte enthalten, wird zusätzlich ein
    Tab ``Bereich`` angeboten, der je nach Spaltentyp Datum-, Zeit- oder
    Datum+Zeit-Picker (von/bis) enthält. Der zuletzt aktive Tab beim OK
    bestimmt den resultierenden Filter.
    """

    def __init__(self, parent, values, current_filter, temporal_kind=None):
        super().__init__(
            parent,
            title="Autofilter",
            size=(400, 440),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        # In der Liste erscheint nur der Sentinel <leere Zelle> als zusätzlicher
        # Eintrag oberhalb der realen Spaltenwerte. Die Aktionen
        # "Alle"/"Keine"/"nicht leere Zellen" werden als Buttons unterhalb
        # der Liste angeboten.
        real_values = [v for v in values if v != '']
        self._values = [AUTOFILTER_EMPTY]
        self._values.extend(real_values)
        self._temporal_kind = temporal_kind

        sizer = wx.BoxSizer(wx.VERTICAL)

        self._notebook = wx.Notebook(self)
        # --- Tab Werte ---
        values_panel = wx.Panel(self._notebook)
        v_sizer = wx.BoxSizer(wx.VERTICAL)
        self._lb = wx.CheckListBox(values_panel, choices=list(self._values))
        # Bei dict-Filter (Bereich) sind alle Werte sichtbar markiert
        is_set_filter = isinstance(current_filter, set) or current_filter is None
        for i, v in enumerate(self._values):
            if current_filter is None or not is_set_filter:
                # ohne aktiven Werteliste-Filter: alle Werte markiert
                self._lb.Check(i)
            elif v in current_filter:
                self._lb.Check(i)
        v_sizer.Add(self._lb, 1, wx.EXPAND | wx.ALL, 4)

        # Aktions-Buttons unterhalb der Liste
        btn_row = wx.BoxSizer(wx.HORIZONTAL)
        self._btn_all = wx.Button(values_panel, label="Alle")
        self._btn_none = wx.Button(values_panel, label="Keine")
        self._btn_non_empty = wx.Button(values_panel, label="nicht leere Zellen")
        self._btn_empty = wx.Button(values_panel, label="leere Zellen")
        btn_row.Add(self._btn_all, 0, wx.RIGHT, 4)
        btn_row.Add(self._btn_none, 0, wx.RIGHT, 4)
        btn_row.Add(self._btn_non_empty, 0, wx.RIGHT, 4)
        btn_row.Add(self._btn_empty, 0)
        v_sizer.Add(btn_row, 0, wx.ALL, 4)
        self._btn_all.Bind(wx.EVT_BUTTON, lambda e: self._check_all(True))
        self._btn_none.Bind(wx.EVT_BUTTON, lambda e: self._check_all(False))
        self._btn_non_empty.Bind(wx.EVT_BUTTON, self._on_btn_non_empty)
        self._btn_empty.Bind(wx.EVT_BUTTON, self._on_btn_empty)

        values_panel.SetSizer(v_sizer)
        self._notebook.AddPage(values_panel, "Werte")

        # --- Tab Bereich (optional) ---
        self._range_panel = None
        self._range_kind = None
        self._chk_from = None
        self._chk_to = None
        self._date_from = None
        self._date_to = None
        self._time_from = None
        self._time_to = None
        if temporal_kind in ('date', 'time', 'datetime'):
            self._range_panel = self._build_range_panel(
                self._notebook, temporal_kind, current_filter
            )
            label = {
                'date': "Datumsbereich",
                'time': "Zeitbereich",
                'datetime': "Datum-/Zeitbereich",
            }[temporal_kind]
            self._notebook.AddPage(self._range_panel, label)
            # Wenn aktueller Filter ein Bereichsfilter ist, diesen Tab aktivieren
            if isinstance(current_filter, dict) and current_filter.get('kind') in (
                    'date_range', 'time_range', 'datetime_range'):
                self._notebook.SetSelection(1)

        sizer.Add(self._notebook, 1, wx.EXPAND | wx.ALL, 4)
        btn_sizer = self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)
        sizer.Add(btn_sizer, 0, wx.EXPAND | wx.ALL, 4)
        self.SetSizer(sizer)

    def _build_range_panel(self, parent, kind, current_filter):
        panel = wx.Panel(parent)
        self._range_kind = kind

        cur_from = None
        cur_to = None
        if isinstance(current_filter, dict):
            cur_from = current_filter.get('from')
            cur_to = current_filter.get('to')

        self._chk_from = wx.CheckBox(panel, label="von:")
        self._chk_to = wx.CheckBox(panel, label="bis:")
        self._chk_from.SetValue(cur_from is not None)
        self._chk_to.SetValue(cur_to is not None)

        def _wxdt_from_py(d):
            if d is None:
                return wx.DateTime.Now()
            if isinstance(d, datetime.datetime):
                return wx.DateTime(d.day, d.month - 1, d.year, d.hour, d.minute, d.second)
            if isinstance(d, datetime.date):
                return wx.DateTime(d.day, d.month - 1, d.year)
            if isinstance(d, datetime.time):
                now = wx.DateTime.Now()
                now.SetHour(d.hour)
                now.SetMinute(d.minute)
                now.SetSecond(d.second)
                return now
            return wx.DateTime.Now()

        if kind in ('date', 'datetime'):
            self._date_from = wx.adv.DatePickerCtrl(
                panel, dt=_wxdt_from_py(cur_from),
                style=wx.adv.DP_DROPDOWN | wx.adv.DP_SHOWCENTURY)
            self._date_to = wx.adv.DatePickerCtrl(
                panel, dt=_wxdt_from_py(cur_to),
                style=wx.adv.DP_DROPDOWN | wx.adv.DP_SHOWCENTURY)
        if kind in ('time', 'datetime'):
            self._time_from = wx.adv.TimePickerCtrl(panel, dt=_wxdt_from_py(cur_from))
            self._time_to = wx.adv.TimePickerCtrl(panel, dt=_wxdt_from_py(cur_to))

        # Layout: Zeile pro Picker (von/bis); bei datetime: Datum + Uhrzeit nebeneinander
        rows = []
        if kind == 'date':
            rows.append((self._chk_from, self._date_from, None))
            rows.append((self._chk_to, self._date_to, None))
        elif kind == 'time':
            rows.append((self._chk_from, self._time_from, None))
            rows.append((self._chk_to, self._time_to, None))
        else:  # datetime
            rows.append((self._chk_from, self._date_from, self._time_from))
            rows.append((self._chk_to, self._date_to, self._time_to))

        # FlexGridSizer mit 3 Spalten
        grid = wx.FlexGridSizer(rows=2, cols=3, vgap=6, hgap=6)
        for chk, c1, c2 in rows:
            grid.Add(chk, 0, wx.ALIGN_CENTER_VERTICAL)
            if c1 is not None:
                grid.Add(c1, 0, wx.EXPAND)
            else:
                grid.AddSpacer(0)
            if c2 is not None:
                grid.Add(c2, 0, wx.EXPAND)
            else:
                grid.AddSpacer(0)

        outer = wx.BoxSizer(wx.VERTICAL)
        outer.Add(grid, 0, wx.EXPAND | wx.ALL, 8)
        panel.SetSizer(outer)
        return panel

    def _check_all(self, state):
        """Setzt alle Einträge der Liste auf den gegebenen Status."""
        for i in range(len(self._values)):
            self._lb.Check(i, state)

    def _on_btn_non_empty(self, _event):
        """Aktion "nicht leere Zellen": markiert alle realen Werte und
        entmarkiert den Sentinel <leere Zelle>."""
        for i, v in enumerate(self._values):
            self._lb.Check(i, v != AUTOFILTER_EMPTY)

    def _on_btn_empty(self, _event):
        """Aktion "leere Zellen": markiert nur den Sentinel <leere Zelle> und
        entmarkiert alle realen Werte."""
        for i, v in enumerate(self._values):
            self._lb.Check(i, v == AUTOFILTER_EMPTY)

    @staticmethod
    def _wxdt_to_pydate(wxdt):
        if wxdt is None or not wxdt.IsValid():
            return None
        return datetime.date(wxdt.GetYear(), wxdt.GetMonth() + 1, wxdt.GetDay())

    @staticmethod
    def _wxdt_to_pytime(wxdt):
        if wxdt is None or not wxdt.IsValid():
            return None
        return datetime.time(wxdt.GetHour(), wxdt.GetMinute(), wxdt.GetSecond())

    def get_filter_result(self):
        """Liefert das Filterergebnis basierend auf dem aktiven Tab.

        - aktiver Tab "Werte": ``set`` der gewählten Strings, oder ``None``
          wenn alle Werte gewählt sind (= kein Filter).
        - aktiver Tab "Bereich": ``dict`` mit ``kind``/``from``/``to`` oder
          ``None``, wenn weder Von noch Bis aktiv ist.
        """
        sel = self._notebook.GetSelection()
        if sel == 0 or self._range_panel is None:
            checked = {self._values[i] for i in range(self._lb.GetCount())
                       if self._lb.IsChecked(i)}
            if len(checked) == len(self._values):
                return None
            # NON_EMPTY-Sentinel ergänzen, sobald irgendein realer Wert
            # markiert ist — konsistent zu set_column_filter und damit
            # _row_matches_filter "alle nicht-leeren anzeigen" liefern kann.
            if any(v != AUTOFILTER_EMPTY for v in checked):
                checked.add(AUTOFILTER_NON_EMPTY)
            return checked
        # Bereichs-Tab
        kind = self._range_kind
        use_from = self._chk_from.GetValue()
        use_to = self._chk_to.GetValue()
        if not use_from and not use_to:
            return None
        lo = None
        hi = None
        if kind == 'date':
            if use_from:
                lo = self._wxdt_to_pydate(self._date_from.GetValue())
            if use_to:
                hi = self._wxdt_to_pydate(self._date_to.GetValue())
            return {'kind': 'date_range', 'from': lo, 'to': hi}
        if kind == 'time':
            if use_from:
                lo = self._wxdt_to_pytime(self._time_from.GetValue())
            if use_to:
                hi = self._wxdt_to_pytime(self._time_to.GetValue())
            return {'kind': 'time_range', 'from': lo, 'to': hi}
        # datetime
        if use_from:
            d = self._wxdt_to_pydate(self._date_from.GetValue())
            t = self._wxdt_to_pytime(self._time_from.GetValue()) or datetime.time(0, 0, 0)
            if d is not None:
                lo = datetime.datetime.combine(d, t)
        if use_to:
            d = self._wxdt_to_pydate(self._date_to.GetValue())
            t = self._wxdt_to_pytime(self._time_to.GetValue()) or datetime.time(23, 59, 59)
            if d is not None:
                hi = datetime.datetime.combine(d, t)
        return {'kind': 'datetime_range', 'from': lo, 'to': hi}
