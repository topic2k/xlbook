# -*- coding: utf-8 -*-
#
# Copyright (C) 2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Notebook-Seite "Komponenten".

Zeigt die BMA-Komponenten als Baum (``wx.lib.agw.customtreectrl``) auf der
linken Seite und die Eingabefelder zur ausgewählten Komponente auf der
rechten Seite (dynamisch erzeugt aus `FIELD_SCHEMA`).

Diese Seite ist nur im Quellcode-Modus (``not sys.frozen``) sichtbar
und wird vom :class:`atl.gui.mainbook.Mainbook` nur dann hinzugefügt.
"""

from __future__ import annotations

import importlib
import json
import re
import sqlite3
from pathlib import Path
from typing import Any, Optional, TYPE_CHECKING

import wx
import wx.adv
import wx.dataview as dv
import wx.grid

from ..components import (
    ComponentsDB,
    FIELD_SCHEMA,
    KIND_LABEL,
    MAINTENANCE_AUTO_ACTIONS,
    MAINTENANCE_MODES,
    MAINTENANCE_REQUIREMENTS,
    MaintenanceSyncClient,
    MaintenanceSyncStore,
    MODUL_TYPE_SPECS,
    component_preset_values,
    init_sample_database,
    modul_type_spec,
)
from .. import diagnostics, ids
from .. import const
from ..atlevents import EVT_NEW_ENTRY, NBPageChanged, NBPageUnchanged

if TYPE_CHECKING:
    from ..components.importers.nf3000 import BMZDiffRow, MergeChoice


# Labels für virtuelle Felder, die nicht im FIELD_SCHEMA stehen
# (werden im UI synthetisiert, z.B. zentral verwalteter Gruppentext).
_VIRTUAL_FIELD_LABELS: dict[str, str] = {
    'gruppentext': 'Gruppentext',
}

_IMPORT_DEVICE_BY_SUFFIX: dict[str, str] = {
    '.cpo': 'Morley',
    '.mdb': 'NF3000',
    '.udf': 'NF30',
    '.xml': 'IQ8',
}

_IMPORT_FILE_WILDCARD = (
    'Unterstützte Konfigurationsdateien (*.mdb;*.udf;*.cpo;*.xml)|*.mdb;*.udf;*.cpo;*.xml|'
    'Notifier NF3000 (*.mdb)|*.mdb|'
    'Notifier NF30 (*.udf)|*.udf|'
    'Morley IAS DXc (*.cpo)|*.cpo|'
    'Esser IQ8control Topologie (*.xml)|*.xml|'
    'Alle Dateien (*.*)|*.*'
)

_TEXT_COMBOBOX_KEYS = {const.KEY_HERSTELLER, const.KEY_MODELL, const.KEY_TYP, 'akku_hersteller', 'akku_typ'}
_DEPENDENT_TEXT_COMBOBOX_KEYS = {const.KEY_MODELL, const.KEY_TYP, 'akku_typ'}
_LINKED_NETZTEIL_BMZ_FIELDS = {const.KEY_HERSTELLER, const.KEY_MODELL, const.KEY_EINBAUDATUM, 'sicherung'}
_NETZTEIL_AKKU_SECTION_FIRST_KEY = 'anzahl_akkus'
_BMZ_ROOT_GROUP_NAME = "BMZ's"
_BMZ_ROOT_GROUP_KEY = "bmz's"
_SONSTIGES_ROOT_GROUP_NAME = 'Sonstiges'
_SONSTIGES_ROOT_GROUP_KEY = 'sonstiges'
_ROOT_GROUP_KEY_ALIASES = {
    'bmzs': _BMZ_ROOT_GROUP_KEY,
    'feuerwehr-peripherie': _SONSTIGES_ROOT_GROUP_KEY,
}
_ROOT_GROUP_CANONICAL_NAMES = {
    _BMZ_ROOT_GROUP_KEY: _BMZ_ROOT_GROUP_NAME,
    _SONSTIGES_ROOT_GROUP_KEY: _SONSTIGES_ROOT_GROUP_NAME,
}
_PROTECTED_ROOT_GROUP_NAMES = {'netzteile', _BMZ_ROOT_GROUP_KEY, _SONSTIGES_ROOT_GROUP_KEY}
_ROOT_ADDABLE_KINDS = [
    const.KIND_BMZ, const.KIND_NETZTEIL, const.KIND_HAUPTMELDER, const.KIND_FIBS,
    const.KIND_SCHLUESSELDEPOT, const.KIND_FREISCHALTELEMENT, const.KIND_WACHDIENST,
]
_ROOT_CONTAINER_BY_KIND = {
    const.KIND_BMZ: _BMZ_ROOT_GROUP_NAME,
    const.KIND_NETZTEIL: 'Netzteile',
    const.KIND_HAUPTMELDER: _SONSTIGES_ROOT_GROUP_NAME,
    const.KIND_FIBS: _SONSTIGES_ROOT_GROUP_NAME,
    const.KIND_SCHLUESSELDEPOT: _SONSTIGES_ROOT_GROUP_NAME,
    const.KIND_FREISCHALTELEMENT: _SONSTIGES_ROOT_GROUP_NAME,
    const.KIND_WACHDIENST: _SONSTIGES_ROOT_GROUP_NAME,
}
_FIRE_DEPARTMENT_PERIPHERIE_KINDS = {
    const.KIND_HAUPTMELDER, const.KIND_FIBS, const.KIND_SCHLUESSELDEPOT, const.KIND_FREISCHALTELEMENT, const.KIND_WACHDIENST,
}

def _maint_lock_debug(msg: str) -> None:
    """Debug-Logging für Wartung-Admin-Sperre (stderr, mit eindeutigem Prefix)."""
    import sys
    try:
        sys.stderr.write(f'[MAINT-LOCK] {msg}\n')
        sys.stderr.flush()
    except Exception:
        pass


def _maint_auto_debug(msg: str) -> None:
    """Debug-Logging für Wartungs-Auto-Regeln (stderr, mit eindeutigem Prefix)."""
    import sys
    try:
        sys.stderr.write(f'[MAINT-AUTO] {msg}\n')
        sys.stderr.flush()
    except Exception:
        pass


_MAINTENANCE_REQUIREMENT_LABELS = {
    'required': 'Pflichtfeld',
    'optional': 'Optional',
    'readonly': 'Nicht bearbeitbar',
}
_MAINTENANCE_AUTO_ACTION_LABELS = {
    'check': 'nur abhaken',
    'set_today': 'Datum setzen + abhaken',
    'copy_event_value': 'Ereigniswert übernehmen + abhaken',
}
_MAINTENANCE_TREE_COLOURS = {
    'complete': wx.Colour(205, 238, 205),
    'missing': wx.Colour(248, 205, 205),
    'partial': wx.Colour(250, 239, 185),
    'no_rules': wx.Colour(232, 232, 232),
    'optional_only': wx.Colour(210, 230, 250),
}
_MAINTENANCE_TREE_STATUS_PRIORITY = {
    'no_rules': 0,
    'optional_only': 1,
    'complete': 2,
    'partial': 3,
    'missing': 4,
}
_MAINTENANCE_TREE_TEXT = wx.Colour(30, 30, 30)


def _detect_import_device(path: str) -> Optional[str]:
    return _IMPORT_DEVICE_BY_SUFFIX.get(Path(path).suffix.lower())


# Label pro Feld -- aus FIELD_SCHEMA, key -> label
def _label_for(kind: str, key: str) -> str:
    for k, label, _dt, _ch in FIELD_SCHEMA.get(kind, []):
        if k == key:
            return label
    return _VIRTUAL_FIELD_LABELS.get(key, key)


def _maintenance_device_event_choices(device: str) -> list[str]:
    device = str(device or '').strip()
    if not device or device == '*':
        return []
    try:
        module = importlib.import_module(f'atl.devices.{device}')
    except Exception:
        return []
    events = getattr(module, 'DEVICE_EVENTS', None)
    if not isinstance(events, dict):
        return []
    choices: list[str] = []
    seen: set[str] = set()
    for value in events.values():
        label = value[0] if isinstance(value, (list, tuple)) and value else value
        text = str(label or '').strip()
        if text and text not in seen:
            seen.add(text)
            choices.append(text)
    return sorted(choices, key=str.casefold)


def _maintenance_device_column_choices(device: str) -> list[tuple[str, str]]:
    device = str(device or '').strip()
    if not device or device == '*':
        return []
    try:
        module = importlib.import_module(f'atl.devices.{device}')
    except Exception:
        return []
    columns = getattr(module, 'COLUMNS', None)
    if not columns:
        return []
    choices: list[tuple[str, str]] = []
    seen: set[str] = set()
    for column in columns:
        key = str(getattr(column, 'id', '') or '').strip()
        value_getter = getattr(column, 'value_getter', None)
        if not key and isinstance(value_getter, str):
            key = value_getter.strip()
        title = str(getattr(column, 'title', '') or '').strip()
        key = key or title
        if not key or key in seen:
            continue
        seen.add(key)
        label = title or key
        if label != key:
            label = f'{label} ({key})'
        choices.append((key, label))
    return choices


def _maintenance_device_column_label(device: str, source_column: str) -> str:
    source_column = str(source_column or '').strip()
    if not source_column:
        return ''
    for key, label in _maintenance_device_column_choices(device):
        if key == source_column:
            return label
    return source_column


def _maintenance_device_column_key(device: str, label_or_key: str) -> str:
    text = str(label_or_key or '').strip()
    if not text:
        return ''
    for key, label in _maintenance_device_column_choices(device):
        if text in (key, label):
            return key
    return text


def _root_group_key(name: str) -> str:
    key = str(name or '').strip().casefold().replace('’', "'")
    return _ROOT_GROUP_KEY_ALIASES.get(key, key)


# Erlaubte Kindarten je Eltern-`kind` (aus dem allgemeinen Schema).
# Für 'group' werden die zulässigen Kinder zusätzlich aus dem Gruppennamen
# bzw. aus bereits vorhandenen Geschwisterkindern abgeleitet.
_PARENT_KIND_TO_CHILD_KINDS: dict[Optional[str], list[str]] = {
    None: [const.KIND_GROUP, const.KIND_BMZ],
    const.KIND_BMZ: [const.KIND_RING],
    const.KIND_RING: [const.KIND_MELDER, const.KIND_MODUL],
    const.KIND_MODUL: [const.KIND_EINGANG, const.KIND_AUSGANG],
    # Leaf-Komponenten ohne sinnvolle Kinder:
    const.KIND_NETZTEIL: [],
    const.KIND_MELDER: [],
    const.KIND_EINGANG: [],
    const.KIND_AUSGANG: [],
    const.KIND_HAUPTMELDER: [],
    const.KIND_FIBS: [],
    const.KIND_SCHLUESSELDEPOT: [],
    const.KIND_FREISCHALTELEMENT: [],
    const.KIND_WACHDIENST: [],
}

# Fallback: Wenn der Gruppenname auf eine Komponentenart hindeutet.
_GROUP_NAME_TO_KINDS: dict[str, list[str]] = {
    'netzteile': [const.KIND_NETZTEIL],
    _BMZ_ROOT_GROUP_KEY: [const.KIND_BMZ],
    'melder': [const.KIND_MELDER],
    'module': [const.KIND_MODUL],
    _SONSTIGES_ROOT_GROUP_KEY: [
        const.KIND_HAUPTMELDER, const.KIND_FIBS, const.KIND_SCHLUESSELDEPOT, const.KIND_FREISCHALTELEMENT, const.KIND_WACHDIENST,
    ],
}


def _parse_linienbelegung(value: Optional[str]) -> list[tuple[str, str]]:
    text = (value or '').strip()
    if not text:
        return []
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        rows = []
        for line in text.splitlines():
            nr, sep, bezeichnung = line.partition(';')
            if not sep:
                nr, _sep, bezeichnung = line.partition('\t')
            nr = nr.strip()
            bezeichnung = bezeichnung.strip()
            if nr or bezeichnung:
                rows.append((nr, bezeichnung))
        return rows
    rows: list[tuple[str, str]] = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                nr = str(item.get('nr', '') or '').strip()
                bezeichnung = str(item.get('bezeichnung', '') or '').strip()
            elif isinstance(item, (list, tuple)) and len(item) >= 2:
                nr = str(item[0] or '').strip()
                bezeichnung = str(item[1] or '').strip()
            else:
                continue
            if nr or bezeichnung:
                rows.append((nr, bezeichnung))
    return rows


def _format_linienbelegung(rows: list[tuple[str, str]]) -> str:
    data = [
        {'nr': str(nr or '').strip(), 'bezeichnung': str(bezeichnung or '').strip()}
        for nr, bezeichnung in rows
        if str(nr or '').strip() or str(bezeichnung or '').strip()
    ]
    if not data:
        return ''
    return json.dumps(data, ensure_ascii=False)


class _LinienbelegungEditor(wx.Panel):
    def __init__(self, parent: wx.Window, value: Optional[str]):
        super().__init__(parent)
        self._on_change = None
        sizer = wx.BoxSizer(wx.VERTICAL)
        self._grid = wx.grid.Grid(self)
        self._grid.CreateGrid(0, 2)
        self._grid.SetColLabelValue(0, 'Nr')
        self._grid.SetColLabelValue(1, 'Bezeichnung')
        self._grid.SetRowLabelSize(28)
        self._grid.EnableEditing(True)
        self._grid.SetMinSize((-1, 140))
        try:
            self._grid.SetColSize(0, 70)
            self._grid.SetColSize(1, 220)
        except Exception:
            pass
        sizer.Add(self._grid, 1, wx.EXPAND | wx.BOTTOM, 4)

        button_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self._btn_add = wx.Button(self, label='Zeile hinzufügen')
        self._btn_cleanup = wx.Button(self, label='Leere Zeilen entfernen')
        button_sizer.Add(self._btn_add, 0, wx.RIGHT, 6)
        button_sizer.Add(self._btn_cleanup, 0)
        sizer.Add(button_sizer, 0)
        self.SetSizer(sizer)

        self.SetValue(value)
        self._grid.Bind(wx.grid.EVT_GRID_CELL_CHANGED, self._notify_changed)
        self._btn_add.Bind(wx.EVT_BUTTON, self._add_row)
        self._btn_cleanup.Bind(wx.EVT_BUTTON, self._cleanup_rows)

    def BindValueChanged(self, handler) -> None:
        self._on_change = handler

    def SetValue(self, value: Optional[str]) -> None:
        rows = _parse_linienbelegung(value)
        self._replace_rows(rows)

    def GetValue(self) -> str:
        rows: list[tuple[str, str]] = []
        for row in range(self._grid.GetNumberRows()):
            nr = self._grid.GetCellValue(row, 0).strip()
            bezeichnung = self._grid.GetCellValue(row, 1).strip()
            if nr or bezeichnung:
                rows.append((nr, bezeichnung))
        return _format_linienbelegung(rows)

    def _replace_rows(self, rows: list[tuple[str, str]]) -> None:
        current = self._grid.GetNumberRows()
        if current:
            self._grid.DeleteRows(0, current)
        count = max(len(rows), 1)
        self._grid.AppendRows(count)
        for idx, (nr, bezeichnung) in enumerate(rows):
            self._grid.SetCellValue(idx, 0, nr)
            self._grid.SetCellValue(idx, 1, bezeichnung)

    def _add_row(self, _event=None) -> None:
        self._grid.AppendRows(1)
        self._grid.SetGridCursor(self._grid.GetNumberRows() - 1, 0)
        self._notify_changed()

    def _cleanup_rows(self, _event=None) -> None:
        value = self.GetValue()
        self.SetValue(value)
        self._notify_changed()

    def _notify_changed(self, event=None) -> None:
        if event is not None and hasattr(event, 'Skip'):
            event.Skip()
        if self._on_change is not None:
            self._on_change()


class _StyledTreeItem:
    def __init__(self, parent: Optional['_StyledTreeItem'] = None):
        self.parent = parent
        self.children: list[_StyledTreeItem] = []
        self.data: Any = None
        self.texts: list[Any] = []
        self.background_colour: Optional[wx.Colour] = None
        self.text_colour: Optional[wx.Colour] = None

    def IsOk(self) -> bool:
        return True


class _StyledTreeEvent:
    def __init__(self, item: Optional[_StyledTreeItem]):
        self._item = item

    def GetItem(self):
        return self._item


class _StyledTreeModel(dv.PyDataViewModel):
    def __init__(self, root: _StyledTreeItem):
        super().__init__()
        self.root = root
        self.column_count = 0
        self.column_types: list[str] = []

    def set_column_count(self, column_count: int, column_type: str = 'string') -> None:
        self.column_count = max(self.column_count, column_count)
        while len(self.column_types) < column_count:
            self.column_types.append('string')
        if column_count:
            self.column_types[column_count - 1] = column_type

    def GetColumnCount(self) -> int:
        return self.column_count

    def GetColumnType(self, col: int) -> str:
        if 0 <= col < len(self.column_types):
            return self.column_types[col]
        return 'string'

    def GetChildren(self, item, children) -> int:
        node = self.root if not item else self.ItemToObject(item)
        for child in node.children:
            children.append(self.ObjectToItem(child))
        return len(node.children)

    def IsContainer(self, item) -> bool:
        if not item:
            return True
        node = self.ItemToObject(item)
        return bool(node.children)

    def GetParent(self, item):
        if not item:
            return dv.DataViewItem()
        node = self.ItemToObject(item)
        parent = node.parent
        if parent is None or parent is self.root:
            return dv.DataViewItem()
        return self.ObjectToItem(parent)

    def GetValue(self, item, col: int):
        node = self.ItemToObject(item)
        if col >= len(node.texts):
            return wx.NullBitmap if self.GetColumnType(col) == 'bitmap' else ''
        return node.texts[col]

    def SetValue(self, value: str, item, col: int) -> bool:
        node = self.ItemToObject(item)
        while len(node.texts) <= col:
            node.texts.append('')
        node.texts[col] = str(value or '')
        return True

    def GetAttr(self, item, _col: int, attr) -> bool:
        if not item:
            return False
        node = self.ItemToObject(item)
        changed = False
        if node.background_colour is not None:
            attr.SetBackgroundColour(node.background_colour)
            changed = True
        if node.text_colour is not None:
            attr.SetColour(node.text_colour)
            changed = True
        return changed


class _StyledTreeListCtrl(dv.DataViewCtrl):
    def __init__(self, parent: wx.Window, style: int = 0):
        dv_style = dv.DV_SINGLE | dv.DV_ROW_LINES
        super().__init__(parent, style=dv_style)
        self._root_item = _StyledTreeItem()
        self._model = _StyledTreeModel(self._root_item)
        self.AssociateModel(self._model)
        self._model.DecRef()
        self._set_alternate_row_colour()

    def _set_alternate_row_colour(self) -> None:
        """Setzt eine dezente systembasierte Streifenfarbe fuer Zeilen."""
        try:
            base_bg = self.GetBackgroundColour()
            lum = (0.2126 * base_bg.Red()
                   + 0.7152 * base_bg.Green()
                   + 0.0722 * base_bg.Blue())
            factor = 0.96 if lum < 128 else 0.94
            alt = wx.Colour(
                max(0, int(base_bg.Red() * factor)),
                max(0, int(base_bg.Green() * factor)),
                max(0, int(base_bg.Blue() * factor)),
            )
            self.SetAlternateRowColour(alt)
        except Exception:
            pass

    def AppendColumn(
        self, title: str, width: int = -1, align=wx.ALIGN_LEFT,
        flags: int = dv.DATAVIEW_COL_RESIZABLE,
        renderer_type: str = 'text', tooltip: str = '', expander: Optional[bool] = None,
    ):
        model_column = self.GetColumnCount()
        if renderer_type == 'bitmap':
            renderer = dv.DataViewBitmapRenderer(
                'bitmap', dv.DATAVIEW_CELL_INERT, align,
            )
            column_type = 'bitmap'
        else:
            renderer = dv.DataViewTextRenderer(
                'string', dv.DATAVIEW_CELL_INERT, align,
            )
            column_type = 'string'
        column = dv.DataViewColumn(
            title, renderer, model_column, width, align, flags,
        )
        if tooltip:
            try:
                column.SetTooltip(tooltip)
            except Exception:
                pass
        super().AppendColumn(column)
        self._model.set_column_count(model_column + 1, column_type)
        if expander is True or (expander is None and model_column == 0):
            self.SetExpanderColumn(column)
        return column

    def Bind(self, event, handler, *args, **kwargs):
        if event == dv.EVT_TREELIST_SELECTION_CHANGED:
            def on_selection_changed(dv_event):
                dv_item = dv_event.GetItem()
                item = self._model.ItemToObject(dv_item) if dv_item else None
                handler(_StyledTreeEvent(item))

            return super().Bind(
                dv.EVT_DATAVIEW_SELECTION_CHANGED,
                on_selection_changed,
                *args,
                **kwargs,
            )
        return super().Bind(event, handler, *args, **kwargs)

    def GetRootItem(self):
        return self._root_item

    def GetDataView(self):
        return self

    def DeleteAllItems(self) -> None:
        self._root_item.children.clear()
        self._model.Cleared()

    def AppendItem(self, parent, text: str):
        item = _StyledTreeItem(parent)
        item.texts.append(str(text or ''))
        parent.children.append(item)
        self._model.ItemAdded(
            self._data_view_item(parent),
            self._model.ObjectToItem(item),
        )
        return item

    def SetItemData(self, item, data) -> None:
        item.data = data

    def GetItemData(self, item):
        return item.data

    def SetItemText(self, item, column: int, text: str) -> None:
        while len(item.texts) <= column:
            item.texts.append('')
        item.texts[column] = str(text or '')
        self._model.ValueChanged(self._model.ObjectToItem(item), column)

    def SetItemBitmap(self, item, column: int, bitmap: wx.Bitmap) -> None:
        while len(item.texts) <= column:
            item.texts.append('')
        item.texts[column] = bitmap if bitmap and bitmap.IsOk() else wx.NullBitmap
        self._model.ValueChanged(self._model.ObjectToItem(item), column)

    def GetItemText(self, item, column: int = 0) -> str:
        if column >= len(item.texts):
            return ''
        return item.texts[column]

    def SetItemBackgroundColour(self, item, colour: wx.Colour) -> None:
        item.background_colour = colour
        self._model.ItemChanged(self._model.ObjectToItem(item))

    def SetItemTextColour(self, item, colour: wx.Colour) -> None:
        item.text_colour = colour
        self._model.ItemChanged(self._model.ObjectToItem(item))

    def GetFirstChild(self, item):
        return item.children[0] if item.children else None

    def GetNextSibling(self, item):
        parent = item.parent
        if parent is None:
            return None
        idx = parent.children.index(item) + 1
        if idx >= len(parent.children):
            return None
        return parent.children[idx]

    def Expand(self, item) -> None:
        super().Expand(self._data_view_item(item))

    def Collapse(self, item) -> None:
        super().Collapse(self._data_view_item(item))

    def IsExpanded(self, item) -> bool:
        return super().IsExpanded(self._data_view_item(item))

    def Select(self, item) -> None:
        super().Select(self._data_view_item(item))

    def EnsureVisible(self, item) -> None:
        super().EnsureVisible(self._data_view_item(item))

    def _data_view_item(self, item):
        if item is self._root_item:
            return dv.DataViewItem()
        return self._model.ObjectToItem(item)


class ComponentsPage(wx.Panel):
    """Notebook-Seite mit Tree links und Eingabe-Panel rechts."""

    def __init__(self, parent: wx.Window):
        super().__init__(parent, name='ComponentsPage')

        # DB sicherstellen + bei Bedarf mit Beispieldaten befüllen.
        self._db_path = init_sample_database()
        # Änderungen bleiben zunächst nur im Speicher (Transaktion offen);
        # sie werden erst durch den Speichern-Button persistiert.
        self._db = ComponentsDB(self._db_path, autocommit=False)

        # Aktuell selektierte Komponente
        self._current_id: Optional[int] = None
        self._current_kind: Optional[str] = None
        # Map: prop-key -> (wx.Window, dtype)
        self._editors: dict[str, tuple[wx.Window, str]] = {}
        # Dirty-Flag: True, sobald Daten geändert wurden und noch nicht
        # gespeichert sind.
        self._dirty: bool = False
        self._sort_column: Optional[int] = None
        self._sort_ascending: bool = True

        self._build_ui()
        self._load_tree()

        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)

    # ------------------------------------------------------------------
    # UI-Aufbau
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        # Oberes Panel: links Tree-Steuerung (Auf-/Zuklappen), Mitte zentriert
        # "Hinzufügen"/"Löschen", rechts "Speichern".
        self._top_panel = wx.Panel(self)
        self._btn_expand = wx.Button(
            self._top_panel, label='Alle aufklappen')
        self._btn_collapse = wx.Button(
            self._top_panel, label='Alle zuklappen')
        self._btn_default = wx.Button(
            self._top_panel, label='Standardansicht')
        self._btn_default.SetToolTip(
            'Nur die ersten beiden Ebenen aufklappen, Rest zuklappen')
        self._btn_add = wx.Button(self._top_panel, label='Hinzufügen')
        self._btn_del = wx.Button(self._top_panel, label='Löschen')
        self._btn_import = wx.Button(self._top_panel, label='Importieren…')
        self._btn_import.SetToolTip(
            'Komponenten aus einer Geräte-Programmierung importieren')
        self._btn_save = wx.Button(self._top_panel, label='Speichern')
        self._btn_save.Enable(False)
        self._btn_expand.Bind(wx.EVT_BUTTON, self._on_expand_all)
        self._btn_collapse.Bind(wx.EVT_BUTTON, self._on_collapse_all)
        self._btn_default.Bind(wx.EVT_BUTTON, self._on_expand_default)
        self._btn_add.Bind(wx.EVT_BUTTON, self._on_add)
        self._btn_del.Bind(wx.EVT_BUTTON, self._on_delete)
        self._btn_import.Bind(wx.EVT_BUTTON, self._on_import)
        self._btn_save.Bind(wx.EVT_BUTTON, self._on_save)

        top_szr = wx.BoxSizer(wx.HORIZONTAL)
        top_szr.Add(self._btn_expand, 0, wx.ALL, 6)
        top_szr.Add(self._btn_collapse, 0, wx.ALL, 6)
        top_szr.Add(self._btn_default, 0, wx.ALL, 6)
        top_szr.AddStretchSpacer(1)
        top_szr.Add(self._btn_add, 0, wx.ALL, 6)
        top_szr.Add(self._btn_del, 0, wx.ALL, 6)
        top_szr.AddStretchSpacer(1)
        top_szr.Add(self._btn_import, 0, wx.ALL, 6)
        top_szr.Add(self._btn_save, 0, wx.ALL, 6)
        self._top_panel.SetSizer(top_szr)

        self._splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE)

        # Tree mit Spalten (TreeListCtrl). Der Root ist versteckt; die
        # Top-Level-Items sind die Komponenten-Wurzeln (Gruppen wie
        # "Netzteile", "BMZ's", ...).
        self._tree = _StyledTreeListCtrl(
            self._splitter,
            style=dv.TL_SINGLE,
        )
        self._append_tree_columns()
        self._set_tree_sort_indicator()
        self._tree.Bind(
            dv.EVT_TREELIST_SELECTION_CHANGED, self._on_tree_select,
        )
        self._tree.Bind(
            dv.EVT_DATAVIEW_COLUMN_HEADER_CLICK,
            self._on_tree_column_header_click,
        )

        # Rechte Seite: ScrolledWindow mit FlexGridSizer für Felder
        self._form_panel = wx.ScrolledWindow(self._splitter, style=wx.VSCROLL)
        self._form_panel.SetScrollRate(0, 16)
        self._form_sizer = wx.BoxSizer(wx.VERTICAL)
        self._form_panel.SetSizer(self._form_sizer)
        # Bei Resize (Splitter/Fenster) komplettes Neuzeichnen erzwingen,
        # damit keine alten Pixel/Controls stehenbleiben (Ghosting).
        self._form_panel.Bind(wx.EVT_SIZE, self._on_form_panel_size)

        self._splitter.SplitVertically(self._tree, self._form_panel, 320)
        self._splitter.SetMinimumPaneSize(200)
        # Tree und Form sollen beim ersten Start im Verhältnis 3:2
        # aufgeteilt werden (Tree 3, Form 2). SashGravity hält das
        # Verhältnis beim Resize bei.
        self._splitter.SetSashGravity(0.6)
        # Sash so lange auf 3/5 setzen, bis sich die Splitter-Breite
        # stabilisiert hat (Notebook-Pages erhalten erst beim Zeigen ihre
        # endgültige Grösse). Danach hält SashGravity das Verhältnis.
        self._splitter_last_w = 0
        self._splitter_stable_count = 0
        self._splitter.Bind(wx.EVT_SIZE, self._on_splitter_size)
        self.Bind(wx.EVT_SHOW, self._on_show_center_sash)
        wx.CallAfter(self._center_sash_now)

        szr = wx.BoxSizer(wx.VERTICAL)
        szr.Add(self._top_panel, 0, wx.EXPAND)
        szr.Add(self._splitter, 1, wx.EXPAND)
        self.SetSizer(szr)

    def _append_tree_columns(self) -> None:
        self._tree.AppendColumn('Komponente', width=210)
        self._tree.AppendColumn(
            'Adr', width=60,
            align=wx.ALIGN_CENTER,
            flags=wx.COL_RESIZABLE,
        )
        self._tree.AppendColumn(
            'MG', width=60,
            align=wx.ALIGN_CENTER,
            flags=wx.COL_RESIZABLE,
        )
        self._tree.AppendColumn(
            'EM', width=60,
            align=wx.ALIGN_CENTER,
        )
        self._tree.AppendColumn('Typ', width=120)
        self._tree.AppendColumn('Meldertext', width=180)
        self._tree.AppendColumn('Gruppentext', width=180)
        # Spalten-Indizes als Konstanten für Lesbarkeit.
        self._COL_NAME = 0
        self._COL_ADR = 1
        self._COL_GNR = 2
        self._COL_MNR = 3
        self._COL_TYP = 4
        self._COL_MTEXT = 5
        self._COL_GTEXT = 6
        self._tree_column_titles = {
            self._COL_ADR: 'Adr',
            self._COL_GNR: 'MG',
            self._COL_TYP: 'Typ',
        }

    # ------------------------------------------------------------------
    # Tree
    # ------------------------------------------------------------------
    # Helper: prüfen, ob ein TreeListItem gültig ist.
    @staticmethod
    def _item_ok(item) -> bool:
        return item is not None and item.IsOk()

    def _iter_children(self, parent_item):
        """Iteriert alle direkten Kinder eines TreeListItem."""
        child = self._tree.GetFirstChild(parent_item)
        while self._item_ok(child):
            yield child
            child = self._tree.GetNextSibling(child)

    def _has_children(self, item) -> bool:
        return self._item_ok(self._tree.GetFirstChild(item))

    # ------------------------------------------------------------------
    # Layout-Helfer: Splitter 50:50; Tree-Spalten werden initial fix gesetzt.
    # ------------------------------------------------------------------
    def _on_splitter_size(self, event: wx.SizeEvent) -> None:
        event.Skip()
        self._center_sash_now()

    def _on_form_panel_size(self, event: wx.SizeEvent) -> None:
        """Erzwingt vollständiges Neuzeichnen des Form-ScrolledWindow bei
        Resize, damit keine alten Pixel (Ghosting) stehen bleiben.
        """
        event.Skip()
        try:
            self._form_panel.Refresh(eraseBackground=True)
        except Exception:
            pass

    def _on_show_center_sash(self, event: wx.ShowEvent) -> None:
        event.Skip()
        if event.IsShown():
            wx.CallAfter(self._center_sash_now)

    def _center_sash_now(self) -> None:
        """Setzt den Sash auf 3/5 der Splitter-Breite (Tree:Form = 3:2),
        solange die Breite noch nicht stabil ist. Notebook-Pages erhalten
        erst beim Zeigen ihre endgültige Grösse, daher mehrere Anläufe."""
        try:
            w = self._splitter.GetClientSize().width
        except Exception:
            return
        if w <= 0:
            return
        if w == self._splitter_last_w:
            self._splitter_stable_count += 1
        else:
            self._splitter_stable_count = 0
            self._splitter_last_w = w
        # Solange wir noch keine 3 gleichen Breiten in Folge gesehen haben
        # (oder der Sash deutlich vom Ziel abweicht), neu setzen.
        target = w * 3 // 5
        try:
            current = self._splitter.GetSashPosition()
        except Exception:
            current = target
        if (self._splitter_stable_count < 3
                or abs(current - target) > 4):
            self._splitter.SetSashPosition(target)


    def _load_tree(
        self, expanded_ids: Optional[set[int]] = None,
    ) -> None:
        self._tree.DeleteAllItems()
        root = self._tree.GetRootItem()
        for cid, kind, name, _pos in self._db.get_roots():
            item = self._tree.AppendItem(root, name)
            self._tree.SetItemData(item, (cid, kind))
            self._set_row_columns(item, cid, kind, name)
            self._add_children(item, cid)
        if expanded_ids is None:
            # Standardmässig nur die ersten zwei Ebenen aufgeklappt anzeigen.
            self._expand_to_depth(2)
        else:
            self._restore_expanded_component_ids(expanded_ids)

    def _expand_to_depth(self, max_depth: int) -> None:
        """Klappt alle Items bis ``max_depth`` (inkl.) auf, tiefere zu.

        Tiefen: 0 = (versteckter) Root, 1 = direkte Kinder des Roots, ...
        """
        root = self._tree.GetRootItem()
        if not self._item_ok(root):
            return

        def walk(item, depth: int) -> None:
            if not self._has_children(item):
                return
            if depth < max_depth:
                self._tree.Expand(item)
            else:
                self._tree.Collapse(item)
            for child in self._iter_children(item):
                walk(child, depth + 1)

        walk(root, 0)

    def _expanded_component_ids(self) -> set[int]:
        """Liefert die IDs aller aktuell aufgeklappten Komponenten."""
        root = self._tree.GetRootItem()
        if not self._item_ok(root):
            return set()
        expanded_ids: set[int] = set()

        def walk(item) -> None:
            for child in self._iter_children(item):
                data = self._tree.GetItemData(child)
                if data and self._has_children(child):
                    try:
                        if self._tree.IsExpanded(child):
                            expanded_ids.add(int(data[0]))
                    except Exception:
                        pass
                walk(child)

        walk(root)
        return expanded_ids

    def _restore_expanded_component_ids(self, expanded_ids: set[int]) -> None:
        """Stellt den Aufklappzustand nach einem Tree-Neuaufbau wieder her."""
        root = self._tree.GetRootItem()
        if not self._item_ok(root):
            return
        if self._has_children(root):
            self._tree.Expand(root)

        def walk(item) -> None:
            for child in self._iter_children(item):
                data = self._tree.GetItemData(child)
                if (data and data[0] in expanded_ids
                        and self._has_children(child)):
                    self._tree.Expand(child)
                walk(child)

        walk(root)

    def _on_expand_all(self, _event) -> None:
        # TreeListCtrl hat keine ExpandAll(); rekursiv expandieren.
        root = self._tree.GetRootItem()
        if not self._item_ok(root):
            return

        def expand_recursive(item) -> None:
            if not self._has_children(item):
                return
            self._tree.Expand(item)
            for child in self._iter_children(item):
                expand_recursive(child)

        expand_recursive(root)

    def _on_expand_default(self, _event) -> None:
        # Nur die ersten beiden Ebenen aufklappen, alles tiefere zuklappen.
        self._expand_to_depth(2)

    def _on_collapse_all(self, _event) -> None:
        root = self._tree.GetRootItem()
        if not self._item_ok(root):
            return

        def collapse_recursive(item) -> None:
            if not self._has_children(item):
                return
            for child in self._iter_children(item):
                collapse_recursive(child)
            self._tree.Collapse(item)

        for child in self._iter_children(root):
            collapse_recursive(child)

    @staticmethod
    def _sort_text_key(value: str) -> tuple[int, tuple[tuple[int, Any], ...]]:
        text = (value or '').strip()
        if not text or text == '—':
            return (1, ())
        parts: list[tuple[int, Any]] = []
        for part in re.findall(r'\d+|\D+', text):
            if part.isdigit():
                parts.append((0, int(part)))
            else:
                parts.append((1, part.casefold()))
        return (0, tuple(parts))

    def _component_sort_key(
        self, child: tuple[int, str, str, int]
    ) -> tuple[Any, ...]:
        cid, kind, _name, pos = child
        if kind not in (const.KIND_MELDER, const.KIND_MODUL):
            return (1, pos, cid)
        adr, gnr, mnr, typ, mtext, _gtext = self._row_values(cid, kind)
        if self._sort_column == self._COL_ADR:
            return (
                0,
                self._sort_text_key(adr),
                self._sort_text_key(gnr),
                self._sort_text_key(mnr),
                kind,
                typ.casefold(),
                mtext.casefold(),
                cid,
            )
        if self._sort_column == self._COL_GNR:
            return (
                0,
                self._sort_text_key(gnr),
                self._sort_text_key(mnr),
                self._sort_text_key(adr),
                kind,
                typ.casefold(),
                mtext.casefold(),
                cid,
            )
        if self._sort_column == self._COL_TYP:
            return (
                0,
                self._sort_text_key(typ),
                self._sort_text_key(gnr),
                self._sort_text_key(mnr),
                self._sort_text_key(adr),
                kind,
                mtext.casefold(),
                cid,
            )
        return (0, pos, cid)

    def _sort_children(
        self, children: list[tuple[int, str, str, int]], parent_kind: Optional[str]
    ) -> None:
        # Bei Modulen Eingänge vor Ausgängen anzeigen (sonstige Reihenfolge
        # bleibt durch position erhalten).
        if parent_kind == const.KIND_MODUL:
            kind_order = {const.KIND_EINGANG: 0, const.KIND_AUSGANG: 1}
            children.sort(key=lambda c: (kind_order.get(c[1], 99), c[3]))
            return
        if self._sort_column not in (self._COL_ADR, self._COL_GNR, self._COL_TYP):
            return
        if not any(c[1] in (const.KIND_MELDER, const.KIND_MODUL) for c in children):
            return
        children.sort(key=self._component_sort_key)
        if not self._sort_ascending:
            children.reverse()

    def _add_children(self, parent_item, parent_id: int) -> None:
        children = list(self._db.get_children(parent_id))
        parent_data = self._tree.GetItemData(parent_item)
        parent_kind = parent_data[1] if parent_data else None
        self._sort_children(children, parent_kind)
        for cid, kind, name, _pos in children:
            item = self._tree.AppendItem(parent_item, name)
            self._tree.SetItemData(item, (cid, kind))
            self._set_row_columns(item, cid, kind, name)
            self._add_children(item, cid)

    # ------------------------------------------------------------------
    # Spaltenwerte
    # ------------------------------------------------------------------
    @staticmethod
    def _format_nr(value: Optional[str], width: int) -> str:
        """Formatiert eine Nummer (Gruppen-/Melder-Nr.) optional mit Zero-Padding.

        Leere oder ungültige Werte werden als Em-Dash angezeigt.
        """
        if value in (None, ''):
            return '—'
        try:
            return f'{int(value):0{width}d}'
        except (TypeError, ValueError):
            return str(value)

    def _row_values(
        self, component_id: int, kind: str
    ) -> tuple[str, str, str, str, str, str]:
        """Liefert (adr, gnr, mnr, typ, meldertext, gruppentext) für eine Zeile.

        Für Netzteile mit Modul-Bindung werden die Werte des verknüpften
        Moduls gespiegelt.
        """
        # Netzteil mit Modul-Eingang-Bindung: Werte vom verknüpften
        # Eingang holen (gespiegelt).
        if kind == const.KIND_NETZTEIL:
            try:
                eid = self._db.get_linked_eingang_id(component_id)
            except Exception:
                eid = None
            if eid is not None:
                return self._row_values(eid, const.KIND_EINGANG)
            return ('', '', '', '', '', '')
        if kind not in (const.KIND_MELDER, const.KIND_MODUL, const.KIND_EINGANG, const.KIND_AUSGANG):
            return ('', '', '', '', '', '')
        try:
            props = self._db.get_props(component_id)
        except Exception:
            return ('', '—', '—', '', '', '')
        values = {p[0]: p[2] for p in props}
        adr = ''
        if kind in (const.KIND_MELDER, const.KIND_MODUL):
            adr = (values.get(const.KEY_HARDWAREADRESSE) or '').strip()
        gnr = self._format_nr(values.get(const.KEY_GRUPPENNUMMER), 0)
        mnr = self._format_nr(values.get(const.KEY_MELDERNUMMER), 2)
        typ = (values.get(const.KEY_TYP) or '').strip()
        mtext = (values.get(const.KEY_MELDERTEXT) or '').strip()
        gtext = ''
        if kind in (const.KIND_MELDER, const.KIND_MODUL):
            try:
                gtext = self._db.get_zone_text_for_component(component_id) or ''
            except Exception:
                gtext = ''
        return (adr, gnr, mnr, typ, mtext, gtext)

    def _set_row_columns(
        self, item, component_id: int, kind: str, name: str
    ) -> None:
        """Setzt die Spalten 0..6 für ein Tree-Item.

        Bei Meldern und Modulen wird die Tree-Spalte 0 bewusst leer
        gelassen — die Identifikation erfolgt über die Spalten Adr/MG/EM/Typ
        sowie Melder-/Gruppentext.
        """
        col0 = '' if kind in (const.KIND_MELDER, const.KIND_MODUL) else (name or '')
        self._tree.SetItemText(item, self._COL_NAME, col0)
        adr, gnr, mnr, typ, mtext, gtext = self._row_values(component_id, kind)
        self._tree.SetItemText(item, self._COL_ADR, adr)
        self._tree.SetItemText(item, self._COL_GNR, gnr)
        self._tree.SetItemText(item, self._COL_MNR, mnr)
        self._tree.SetItemText(item, self._COL_TYP, typ)
        self._tree.SetItemText(item, self._COL_MTEXT, mtext)
        self._tree.SetItemText(item, self._COL_GTEXT, gtext)

    def _refresh_tree_row(self, component_id: int, kind: str) -> None:
        """Aktualisiert alle Spalten eines Tree-Items anhand der DB."""
        item = self._find_tree_item(self._tree.GetRootItem(), component_id)
        if not self._item_ok(item):
            return
        try:
            row = self._db.get_component(component_id)
        except Exception:
            return
        name = row[3] if row else ''
        self._set_row_columns(item, component_id, kind, name)
        # Wenn dieser Eingang von einem Netzteil referenziert wird, Netzteil-
        # Zeile ebenfalls neu setzen (gespiegelte Werte).
        if kind == const.KIND_EINGANG:
            try:
                nid = self._db.get_linked_netzteil_id_for_eingang(
                    component_id
                )
            except Exception:
                nid = None
            if nid is not None:
                nitem = self._find_tree_item(
                    self._tree.GetRootItem(), nid
                )
                if self._item_ok(nitem):
                    ncomp = self._db.get_component(nid)
                    nname = ncomp[3] if ncomp else ''
                    self._set_row_columns(nitem, nid, const.KIND_NETZTEIL, nname)

    # Rückwärts-kompatibler Alias (wird intern noch verwendet).
    def _refresh_tree_label(self, component_id: int, kind: str) -> None:
        self._refresh_tree_row(component_id, kind)

    def _on_tree_select(self, event) -> None:
        item = event.GetItem()
        data = self._tree.GetItemData(item) if self._item_ok(item) else None
        if not data:
            self._show_form(None, None)
            return
        cid, kind = data
        self._show_form(cid, kind)

    def _set_tree_sort_indicator(self) -> None:
        """Aktualisiert die Sortiermarkierung rein textuell im Header."""
        titles = getattr(self, '_tree_column_titles', {
            self._COL_ADR: 'Adr',
            self._COL_GNR: 'MG',
            self._COL_TYP: 'Typ',
        })
        try:
            data_view = self._tree.GetDataView()
        except Exception:
            return
        for column, title in titles.items():
            marker = ''
            if column == self._sort_column:
                marker = ' ▲' if self._sort_ascending else ' ▼'
            try:
                data_view.GetColumn(column).SetTitle(f'{title}{marker}')
            except Exception:
                pass

    def _on_tree_column_header_click(self, event) -> None:
        column = event.GetColumn()
        if column not in (self._COL_ADR, self._COL_GNR, self._COL_TYP):
            event.Skip()
            return
        if self._sort_column == column:
            if self._sort_ascending:
                self._sort_ascending = False
            else:
                self._sort_column = None
                self._sort_ascending = True
        else:
            self._sort_column = column
            self._sort_ascending = True
        self._set_tree_sort_indicator()
        current_id = self._current_id
        wx.CallAfter(self._refresh_tree, current_id, True)

    def _on_tree_column_sorted(self, event) -> None:
        column = event.GetColumn()
        if column not in (self._COL_ADR, self._COL_GNR, self._COL_TYP):
            event.Skip()
            return
        self._sort_column = column
        self._set_tree_sort_indicator()
        current_id = self._current_id
        wx.CallAfter(self._refresh_tree, current_id, True)

    # ------------------------------------------------------------------
    # Formular rechts
    # ------------------------------------------------------------------
    def _clear_form(self) -> None:
        self._form_sizer.Clear(delete_windows=True)
        self._editors.clear()

    def _filter_props(self, kind: Optional[str], props: list,
                      component_id: Optional[int] = None) -> list:
        """Filtert Felder, die je nach Komponenten-Konfiguration ausgeblendet
        werden sollen.

        Bei Modulen wird die Sichtbarkeit von ``gruppennummer`` /
        ``meldernummer`` anhand der Modul-Typ-Spezifikation gesteuert
        (``MODUL_TYPE_SPECS[typ]['has_own_number']``). Hat der Modul-Typ
        keine eigene Nummer, werden die beiden Felder ausgeblendet.
        """
        if kind == const.KIND_BMZ:
            # Netzteil-Verknüpfung wird automatisch beim Anlegen einer BMZ
            # erzeugt und ist im Tree-Hyperlink sichtbar -- kein Editor nötig.
            props = [p for p in props if p[0] != 'netzteil_id']
        if kind == const.KIND_NETZTEIL:
            # 'eingang_id' nur anzeigen, wenn das Netzteil keiner BMZ
            # zugeordnet ist (Verknüpfung ist exklusiv).
            linked_bmz: Optional[int] = None
            if component_id is not None:
                try:
                    linked_bmz = self._db.get_linked_bmz_id(component_id)
                except Exception:
                    linked_bmz = None
            if linked_bmz is not None:
                props = [p for p in props if p[0] != 'eingang_id']
        if kind != const.KIND_MODUL:
            return list(props)
        # Aktuellen Modul-Typ aus den Properties auslesen.
        typ_value: Optional[str] = None
        for p in props:
            if p[0] == const.KEY_TYP:
                typ_value = p[2]
                break
        spec = modul_type_spec(typ_value)
        if spec.get('has_own_number', True):
            return list(props)
        return [p for p in props if p[0] not in (const.KEY_GRUPPENNUMMER, const.KEY_MELDERNUMMER)]

    @staticmethod
    def _sync_linked_netzteil_from_bmz(db: ComponentsDB, bmz_id: int) -> None:
        """Uebernimmt BMZ-Stammdaten in das verknuepfte Netzteil."""
        try:
            sync = getattr(db, 'sync_linked_netzteil_from_bmz')
        except Exception:
            sync = None
        if sync is not None:
            try:
                sync(bmz_id)
                return
            except Exception:
                pass
        try:
            nt_id = db.get_linked_netzteil_id(bmz_id)
        except Exception:
            return
        if nt_id is None:
            return
        try:
            bmz_props = {
                key: value
                for key, _dtype, value, _choices, _pos in db.get_props(bmz_id)
            }
        except Exception:
            return
        for key in _LINKED_NETZTEIL_BMZ_FIELDS:
            try:
                db.set_prop(nt_id, key, bmz_props.get(key, ''))
            except Exception:
                pass

    def _add_form_field_grid(
        self,
        parent_sizer: wx.Sizer,
        rows: int,
    ) -> wx.FlexGridSizer:
        grid = wx.FlexGridSizer(rows=rows, cols=3, vgap=6, hgap=10)
        grid.AddGrowableCol(1, 1)
        parent_sizer.Add(grid, 0, wx.EXPAND)
        return grid

    def _add_field_prefix(
        self,
        grid: wx.FlexGridSizer,
        component_id: int,
        kind: str,
        key: str,
    ) -> None:
        grid.Add((1, 1), 0)

    def _field_history_available(self, component_id: int, key: str) -> bool:
        try:
            return bool(self._db.list_field_history(component_id, key, limit=1))
        except Exception:
            return False

    def _add_field_history_button(
        self,
        grid: wx.FlexGridSizer,
        component_id: int,
        key: str,
    ) -> None:
        if not self._field_history_available(component_id, key):
            grid.Add((1, 1), 0)
            return
        btn = wx.Button(self._form_panel, label='...', size=(32, -1))
        btn.SetToolTip('Verlauf anzeigen')
        btn.Bind(
            wx.EVT_BUTTON,
            lambda _e, cid=component_id, k=key: self._show_field_history(cid, k),
        )
        grid.Add(btn, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 8)

    def _apply_field_rule(
        self,
        ctrl: wx.Window,
        component_id: int,
        kind: str,
        key: str,
    ) -> None:
        return

    def _show_field_history(self, component_id: int, key: str) -> None:
        rows = self._db.list_field_history(component_id, key, limit=12)
        dlg = wx.Dialog(self, title=f'Verlauf: {_label_for(self._current_kind or "", key)}')
        sizer = wx.BoxSizer(wx.VERTICAL)
        grid = wx.grid.Grid(dlg)
        grid.CreateGrid(max(1, len(rows)), 2)
        grid.SetColLabelValue(0, 'Datum')
        grid.SetColLabelValue(1, 'Wert')
        for row_idx, (changed_at, value, _source) in enumerate(rows or [('', '(keine Einträge)', None)]):
            grid.SetCellValue(row_idx, 0, changed_at or '')
            grid.SetCellValue(row_idx, 1, value or '')
        grid.AutoSizeColumns(False)
        sizer.Add(grid, 1, wx.EXPAND | wx.ALL, 8)
        btns = dlg.CreateButtonSizer(wx.OK)
        if btns:
            sizer.Add(btns, 0, wx.EXPAND | wx.ALL, 8)
        dlg.SetSizerAndFit(sizer)
        dlg.ShowModal()
        dlg.Destroy()

    def _linked_netzteil_disabled_fields(
        self,
        kind: Optional[str],
        component_id: Optional[int],
    ) -> set[str]:
        if kind != const.KIND_NETZTEIL or component_id is None:
            return set()
        try:
            linked_bmz = self._db.get_linked_bmz_id(component_id)
        except Exception:
            linked_bmz = None
        if linked_bmz is None:
            return set()
        self._sync_linked_netzteil_from_bmz(self._db, linked_bmz)
        return set(_LINKED_NETZTEIL_BMZ_FIELDS)

    def _show_form(self, component_id: Optional[int], kind: Optional[str]) -> None:
        # Freeze, damit beim Neuaufbau nicht zwischendurch gezeichnet wird
        # (sonst Ghosting/Doppelzeichnen im rechten ScrolledWindow).
        self._form_panel.Freeze()
        try:
            self._show_form_impl(component_id, kind)
        finally:
            self._form_panel.Thaw()
            # Komplett neu zeichnen, um alte Pixel zu entfernen.
            self._form_panel.Refresh()
            self._form_panel.Update()

    def _show_form_impl(self, component_id: Optional[int], kind: Optional[str]) -> None:
        self._clear_form()
        self._current_id = component_id
        self._current_kind = kind
        if component_id is None or kind is None:
            self._form_panel.Layout()
            self._form_panel.FitInside()
            return

        comp = self._db.get_component(component_id)
        name = comp[3] if comp else ''

        # Bei Meldern/Modulen ist der Titel ein read-only Aufbau
        # "[GruppenNr]-[MelderNr] [Meldertext]" und nicht editierbar
        # (Umbenennen ergibt hier keinen Sinn — die Identifikation erfolgt
        # über Gruppen-/Meldernummer + Meldertext).
        if kind in (const.KIND_MELDER, const.KIND_MODUL):
            _adr, gnr, mnr, _typ, mtext, _gtext = self._row_values(
                component_id, kind,
            )
            prefix = f'{gnr}-{mnr}'
            title = f'{prefix} {mtext}'.rstrip() if mtext else prefix
            editable_title = False
        else:
            title = name
            editable_title = True

        # Header-Zeile: Titel + (optional) Pencil-Icon zum Umbenennen.
        # Ein Klick auf das Icon blendet den Titel aus und das TextCtrl
        # an seiner Stelle ein; bei Enter / Fokusverlust wird
        # zurueckgewechselt.
        header_row = wx.BoxSizer(wx.HORIZONTAL)
        title_font = self._form_panel.GetFont()
        title_font = wx.Font(title_font)
        title_font.MakeBold()
        title_font.SetPointSize(title_font.GetPointSize() + 2)

        self._title_text = wx.StaticText(self._form_panel, label=title)
        self._title_text.SetFont(title_font)
        header_row.Add(
            self._title_text, 0,
            wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 8,
        )

        if editable_title:
            self._name_ctrl = wx.TextCtrl(
                self._form_panel, value=name,
                style=wx.TE_PROCESS_ENTER,
            )
            self._name_ctrl.SetFont(title_font)
            self._name_ctrl.Hide()
            self._name_ctrl.Bind(wx.EVT_TEXT, self._on_name_changed)
            self._name_ctrl.Bind(wx.EVT_TEXT_ENTER, self._on_name_edit_finish)
            self._name_ctrl.Bind(wx.EVT_KILL_FOCUS, self._on_name_edit_finish)
            header_row.Add(
                self._name_ctrl, 1,
                wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 8,
            )

            # Pencil-Icon (Unicode U+270F) in Blau, klickbar.
            self._title_edit_icon = wx.StaticText(
                self._form_panel, label='\u270F',
            )
            icon_font = wx.Font(title_font)
            icon_font.SetWeight(wx.FONTWEIGHT_NORMAL)
            icon_font.SetPointSize(max(6, title_font.GetPointSize() - 3))
            self._title_edit_icon.SetFont(icon_font)
            self._title_edit_icon.SetForegroundColour(
                wx.Colour(30, 110, 200)
            )
            self._title_edit_icon.SetCursor(wx.Cursor(wx.CURSOR_HAND))
            self._title_edit_icon.SetToolTip('Umbenennen')
            self._title_edit_icon.Bind(
                wx.EVT_LEFT_DOWN, self._on_title_edit_icon_click,
            )
            header_row.Add(
                self._title_edit_icon, 0,
                wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 4,
            )
        else:
            # Keine Edit-Controls fuer Melder/Modul.
            self._name_ctrl = None
            self._title_edit_icon = None
        header_row.AddStretchSpacer(1)

        self._form_sizer.Add(header_row, 0, wx.EXPAND | wx.TOP | wx.BOTTOM, 8)

        # Verknüpfungs-Hyperlinks: BMZ <-> Netzteil sowie Netzteil <-> Modul.
        # Pro Komponente können mehrere Links erscheinen (z.B. zeigt ein
        # Modul den Link auf das verknüpfte Netzteil).
        partners: list[tuple[int, str]] = []
        if kind == const.KIND_BMZ:
            nid = self._db.get_linked_netzteil_id(component_id)
            if nid is not None:
                partners.append((nid, 'Zum verknüpften Netzteil'))
        elif kind == const.KIND_NETZTEIL:
            bid = self._db.get_linked_bmz_id(component_id)
            if bid is not None:
                partners.append((bid, 'Zur verknüpften BMZ'))
            eid = self._db.get_linked_eingang_id(component_id)
            if eid is not None:
                partners.append((eid, 'Zum verknüpften Modul-Eingang'))
        elif kind == const.KIND_EINGANG:
            nid = self._db.get_linked_netzteil_id_for_eingang(component_id)
            if nid is not None:
                partners.append((nid, 'Zum verknüpften Netzteil'))
        for partner_id, partner_label in partners:
            pcomp = self._db.get_component(partner_id)
            pname = pcomp[3] if pcomp else ''
            link = wx.adv.HyperlinkCtrl(
                self._form_panel,
                label=f'→ {partner_label}: {pname}',
                url='',
            )
            link.Bind(
                wx.adv.EVT_HYPERLINK,
                lambda _e, pid=partner_id: self._goto_component(pid),
            )
            self._form_sizer.Add(link, 0, wx.LEFT | wx.BOTTOM, 12)

        disabled_fields = self._linked_netzteil_disabled_fields(kind, component_id)
        props = self._db.get_props(component_id)
        props = self._filter_props(kind, props, component_id)
        # Virtuelles Feld 'gruppentext' für Melder/Modul: Wert wird zentral
        # in zone_texts verwaltet (gemeinsam für alle Komponenten gleicher
        # Gruppe innerhalb der BMZ). Direkt nach 'gruppennummer' einsortieren.
        if kind in (const.KIND_MELDER, const.KIND_MODUL):
            try:
                gtext = self._db.get_zone_text_for_component(component_id) or ''
            except Exception:
                gtext = ''
            virtual = (const.KEY_GRUPPENTEXT, 'text', gtext, None, -1)
            inserted = False
            new_props = []
            for p in props:
                new_props.append(p)
                if not inserted and p[0] == const.KEY_GRUPPENNUMMER:
                    new_props.append(virtual)
                    inserted = True
            if not inserted:
                new_props.append(virtual)
            props = new_props
        props = self._visible_form_props(component_id, kind, props)
        if not props:
            info = wx.StaticText(
                self._form_panel,
                label='(Diese Kategorie hat keine Eingabefelder.)',
            )
            self._form_sizer.Add(info, 0, wx.ALL, 8)
        else:
            fields_sizer = wx.BoxSizer(wx.VERTICAL)
            grid = self._add_form_field_grid(fields_sizer, rows=0)

            for key, dtype, value, choices, _pos in props:
                if kind == const.KIND_NETZTEIL and key == _NETZTEIL_AKKU_SECTION_FIRST_KEY:
                    line = wx.StaticLine(self._form_panel)
                    fields_sizer.Add(line, 0, wx.EXPAND | wx.ALL, 16)
                    grid = self._add_form_field_grid(fields_sizer, rows=0)
                self._add_field_prefix(grid, component_id, kind, key)
                label = wx.StaticText(self._form_panel, label=_label_for(kind, key) + ':')
                ctrl = self._make_editor(self._form_panel, key, dtype, value, choices)
                if key in disabled_fields:
                    ctrl.Enable(False)
                    ctrl.SetToolTip(
                        'Wird automatisch von der verknüpften BMZ übernommen.',
                    )
                self._apply_field_rule(ctrl, component_id, kind, key)
                field_sizer = wx.BoxSizer(wx.HORIZONTAL)
                field_sizer.Add(label, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT | wx.RIGHT, 8)
                field_sizer.Add(ctrl, 1, wx.EXPAND | wx.RIGHT, 8)
                grid.Add(field_sizer, 1, wx.EXPAND)
                self._add_field_history_button(grid, component_id, key)
                self._editors[key] = (ctrl, dtype)

            self._form_sizer.Add(fields_sizer, 0, wx.EXPAND | wx.ALL, 4)

        # Statistik-Block je nach Komponente
        if kind == const.KIND_BMZ:
            self._add_bmz_statistics(component_id)
        elif kind == const.KIND_RING:
            self._add_subcomponent_statistics(
                component_id,
                title='Statistik',
                specs=self._ring_statistics_specs(component_id),
            )
        elif kind == const.KIND_GROUP:
            comp = self._db.get_component(component_id)
            gname = (comp[3] if comp else '') or ''
            gname_low = gname.strip().lower()
            if gname_low == const.KIND_MELDER:
                self._add_subcomponent_statistics(
                    component_id,
                    title='Statistik – Melder',
                    specs=[('Melder', const.KIND_MELDER, const.KEY_TYP)],
                )
            elif gname_low in ('module', const.KIND_MODUL):
                self._add_subcomponent_statistics(
                    component_id,
                    title='Statistik – Module',
                    specs=[('Module', const.KIND_MODUL, const.KEY_TYP)],
                )

        self._form_panel.Layout()
        self._form_panel.FitInside()

    def _visible_form_props(
        self,
        _component_id: int,
        _kind: str,
        props: list[tuple[str, str, str, Optional[str], int]],
    ) -> list[tuple[str, str, str, Optional[str], int]]:
        return list(props)

    # ------------------------------------------------------------------
    # Statistik für BMZ-Komponenten
    # ------------------------------------------------------------------
    def _collect_kind_with_typ(
        self, parent_id: int, target_kind: str,
        prop_key: str = const.KEY_TYP,
    ) -> list[tuple[int, Optional[str]]]:
        """Sammelt rekursiv alle Nachkommen mit ``kind == target_kind``.

        Liefert pro Treffer (id, prop-Wert von ``prop_key``) -- der Wert
        kann ``None`` sein, wenn die Property nicht gesetzt ist.
        """
        result: list[tuple[int, Optional[str]]] = []
        stack: list[int] = [parent_id]
        while stack:
            pid = stack.pop()
            for cid, ckind, _name, _pos in self._db.get_children(pid):
                if ckind == target_kind:
                    typ_value: Optional[str] = None
                    for k, _dt, v, _ch, _p in self._db.get_props(cid):
                        if k == prop_key:
                            typ_value = v or None
                            break
                    result.append((cid, typ_value))
                # auch tiefer suchen (z.B. melder/modul liegen unter
                # 'group'-Knoten innerhalb eines Rings)
                stack.append(cid)
        return result

    @staticmethod
    def _format_type_counts(items: list[tuple[int, Optional[str]]]) -> str:
        from collections import Counter
        counter: Counter = Counter()
        for _cid, typ in items:
            counter[typ if typ else '(ohne Typ)'] += 1
        if not counter:
            return ''
        parts = [f'{t}: {n}' for t, n in sorted(counter.items())]
        return ', '.join(parts)

    def _is_esser_bmz(self, bmz_id: int) -> bool:
        for key, _dt, value, _choices, _pos in self._db.get_props(bmz_id):
            if key == const.KEY_HERSTELLER:
                return str(value or '').strip().casefold() == 'esser'
        return False

    def _is_component_in_esser_bmz(self, component_id: int) -> bool:
        bmz_id = self._db.get_bmz_for_component(component_id)
        return bmz_id is not None and self._is_esser_bmz(bmz_id)

    def _ring_statistics_specs(self, ring_id: int) -> list[tuple[str, str, str]]:
        if self._is_component_in_esser_bmz(ring_id):
            return [('Teilnehmer', const.KIND_MELDER, const.KEY_TYP),
                    ('Teilnehmer', const.KIND_MODUL, const.KEY_TYP)]
        return [('Melder', const.KIND_MELDER, const.KEY_TYP),
                ('Module', const.KIND_MODUL, const.KEY_TYP)]

    def _build_bmz_statistics_data(
        self,
        bmz_id: int,
    ) -> tuple[list[str], list[tuple[str, str, int, list[int]]]]:
        """Erzeugt Spalten und Zeilen fuer die BMZ-Statistik."""
        # Direkte Ringe der BMZ (Reihenfolge erhalten).
        rings: list[tuple[int, str]] = [
            (cid, name)
            for cid, ckind, name, _pos in self._db.get_children(bmz_id)
            if ckind == const.KIND_RING
        ]

        # Pro Ring Melder/Modul (mit Typ) sammeln.
        per_ring_melder: list[list[tuple[int, Optional[str]]]] = []
        per_ring_modul: list[list[tuple[int, Optional[str]]]] = []
        for rid, _rname in rings:
            per_ring_melder.append(
                self._collect_kind_with_typ(rid, const.KIND_MELDER))
            per_ring_modul.append(
                self._collect_kind_with_typ(rid, const.KIND_MODUL))

        all_melder = [it for r in per_ring_melder for it in r]
        all_modul = [it for r in per_ring_modul for it in r]

        def _typ(t: Optional[str]) -> str:
            return t if t else '(ohne Typ)'

        # Spalten-Definition.
        ring_names = [name for _cid, name in rings]
        col_labels = ['Kategorie', 'Typ', 'Gesamt'] + ring_names

        # Zeilen aufbauen: (kategorie, typ, gesamt, [pro_ring-zähler]).
        rows: list[tuple[str, str, int, list[int]]] = []

        def _row_for(kategorie: str, typ_label: str,
                     all_items: list[tuple[int, Optional[str]]],
                     per_ring: list[list[tuple[int, Optional[str]]]],
                     match: Optional[str]) -> tuple[str, str, int, list[int]]:
            if match is None:
                gesamt = len(all_items)
                pr = [len(r) for r in per_ring]
            else:
                gesamt = sum(1 for _i, t in all_items if _typ(t) == match)
                pr = [
                    sum(1 for _i, t in r if _typ(t) == match)
                    for r in per_ring
                ]
            return (kategorie, typ_label, gesamt, pr)

        if self._is_esser_bmz(bmz_id):
            per_ring_teilnehmer = [
                melder + modul
                for melder, modul in zip(per_ring_melder, per_ring_modul)
            ]
            all_teilnehmer = [it for r in per_ring_teilnehmer for it in r]
            teilnehmer_types = sorted({_typ(t) for _i, t in all_teilnehmer})
            rows.append(_row_for('Teilnehmer', 'gesamt', all_teilnehmer,
                                 per_ring_teilnehmer, None))
            for tt in teilnehmer_types:
                rows.append(_row_for('Teilnehmer', tt, all_teilnehmer,
                                     per_ring_teilnehmer, tt))
            return col_labels, rows

        melder_types = sorted({_typ(t) for _i, t in all_melder})
        modul_types = sorted({_typ(t) for _i, t in all_modul})

        rows.append(_row_for('Melder', 'gesamt', all_melder,
                             per_ring_melder, None))
        for mt in melder_types:
            rows.append(_row_for('Melder', mt, all_melder,
                                 per_ring_melder, mt))
        rows.append(_row_for('Module', 'gesamt', all_modul,
                             per_ring_modul, None))
        for mt in modul_types:
            rows.append(_row_for('Module', mt, all_modul,
                                 per_ring_modul, mt))
        return col_labels, rows

    def _add_bmz_statistics(self, bmz_id: int) -> None:
        """Fügt eine Statistik-Tabelle mit Komponenten-Anzahlen hinzu.

        Aufbau:
          - Spalten: ``Kategorie | Typ | Gesamt | Ring 1 | Ring 2 | ...``
          - Zeilen: Summenzeilen und Typ-Zeilen je Kategorie.
            Esser-BMZ zählen Melder und Module gemeinsam als Teilnehmer.
        """
        col_labels, rows = self._build_bmz_statistics_data(bmz_id)

        box = wx.StaticBox(self._form_panel, label='Statistik')
        box_sizer = wx.StaticBoxSizer(box, wx.VERTICAL)

        if len(col_labels) == 3:
            box_sizer.Add(
                wx.StaticText(box, label='(Keine Ringe vorhanden.)'),
                0, wx.ALL, 6,
            )
            self._form_sizer.Add(box_sizer, 0, wx.EXPAND | wx.ALL, 8)
            return

        grid = wx.grid.Grid(box)
        grid.CreateGrid(len(rows), len(col_labels))
        grid.EnableEditing(False)
        grid.DisableDragRowSize()
        grid.DisableDragColSize()
        grid.SetRowLabelSize(0)
        # Markierungsrahmen der aktuellen Zelle unterbinden.
        try:
            grid.SetCellHighlightPenWidth(0)
            grid.SetCellHighlightROPenWidth(0)
        except Exception:
            pass
        # Auswahl von Zellen/Zeilen unterbinden.
        try:
            grid.SetSelectionMode(wx.grid.Grid.GridSelectNone)
        except AttributeError:
            # Fallback für ältere wxPython-Versionen ohne GridSelectNone.
            grid.SetSelectionMode(wx.grid.Grid.GridSelectRows)
            grid.Bind(
                wx.grid.EVT_GRID_RANGE_SELECT,
                lambda e: (e.GetEventObject().ClearSelection()
                           if e.Selecting() else None),
            )
            grid.Bind(
                wx.grid.EVT_GRID_SELECT_CELL,
                lambda e: e.GetEventObject().ClearSelection(),
            )

        for ci, label in enumerate(col_labels):
            grid.SetColLabelValue(ci, label)

        # Hervorhebung der "gesamt"-Zeilen.
        bold_font = grid.GetDefaultCellFont()
        bold_font = wx.Font(bold_font)
        bold_font.MakeBold()
        sum_bg = wx.Colour(235, 235, 245)

        for ri, (kategorie, typ_label, gesamt, pr) in enumerate(rows):
            grid.SetCellValue(ri, 0, kategorie)
            grid.SetCellValue(ri, 1, typ_label)
            grid.SetCellValue(ri, 2, str(gesamt))
            for i, v in enumerate(pr):
                grid.SetCellValue(ri, 3 + i, str(v))
            # rechtsbündig für Zahlen
            for ci in range(2, len(col_labels)):
                grid.SetCellAlignment(ri, ci,
                                      wx.ALIGN_RIGHT, wx.ALIGN_CENTRE)
            if typ_label == 'gesamt':
                for ci in range(len(col_labels)):
                    grid.SetCellFont(ri, ci, bold_font)
                    grid.SetCellBackgroundColour(ri, ci, sum_bg)

        grid.AutoSize()
        # Höhe anhand der tatsächlichen Zeilen begrenzen, damit das Form
        # bei vielen Typen nicht übermässig wächst.
        size = grid.GetBestSize()
        grid.SetMinSize(size)
        box_sizer.Add(grid, 0, wx.EXPAND | wx.ALL, 4)
        self._form_sizer.Add(box_sizer, 0, wx.EXPAND | wx.ALL, 8)

    # ------------------------------------------------------------------
    # Generische Statistik für Ring/Modul/Melder
    # ------------------------------------------------------------------
    def _add_subcomponent_statistics(
        self,
        component_id: int,
        title: str,
        specs: list[tuple[str, str, str]],
        empty_text: Optional[str] = None,
    ) -> None:
        """Fügt eine Statistik-Box für eine Einzelkomponente hinzu.

        ``specs`` ist eine Liste von Tripeln ``(kategorie_label,
        target_kind, prop_key)``. Pro Eintrag werden alle Nachkommen mit
        dem entsprechenden ``kind`` rekursiv gezählt und nach dem Wert
        der Property ``prop_key`` gruppiert. Wenn ``specs`` leer ist
        oder keine Treffer geliefert werden, erscheint ``empty_text``.
        """
        box = wx.StaticBox(self._form_panel, label=title)
        box_sizer = wx.StaticBoxSizer(box, wx.VERTICAL)

        rows = self._build_subcomponent_statistics_data(component_id, specs)

        if not rows:
            text = empty_text or '(Keine untergeordneten Komponenten.)'
            box_sizer.Add(
                wx.StaticText(box, label=text), 0, wx.ALL, 6,
            )
            self._form_sizer.Add(box_sizer, 0, wx.EXPAND | wx.ALL, 8)
            return

        col_labels = ['Kategorie', 'Typ', 'Anzahl']
        grid = wx.grid.Grid(box)
        grid.CreateGrid(len(rows), len(col_labels))
        grid.EnableEditing(False)
        grid.DisableDragRowSize()
        grid.DisableDragColSize()
        grid.SetRowLabelSize(0)
        try:
            grid.SetCellHighlightPenWidth(0)
            grid.SetCellHighlightROPenWidth(0)
        except Exception:
            pass
        try:
            grid.SetSelectionMode(wx.grid.Grid.GridSelectNone)
        except AttributeError:
            grid.SetSelectionMode(wx.grid.Grid.GridSelectRows)
            grid.Bind(
                wx.grid.EVT_GRID_RANGE_SELECT,
                lambda e: (e.GetEventObject().ClearSelection()
                           if e.Selecting() else None),
            )
            grid.Bind(
                wx.grid.EVT_GRID_SELECT_CELL,
                lambda e: e.GetEventObject().ClearSelection(),
            )
        for ci, label in enumerate(col_labels):
            grid.SetColLabelValue(ci, label)

        bold_font = wx.Font(grid.GetDefaultCellFont())
        bold_font.MakeBold()
        sum_bg = wx.Colour(235, 235, 245)

        for ri, (kategorie, typ_label, anzahl) in enumerate(rows):
            grid.SetCellValue(ri, 0, kategorie)
            grid.SetCellValue(ri, 1, typ_label)
            grid.SetCellValue(ri, 2, str(anzahl))
            grid.SetCellAlignment(ri, 2, wx.ALIGN_RIGHT, wx.ALIGN_CENTRE)
            if typ_label == 'gesamt':
                for ci in range(len(col_labels)):
                    grid.SetCellFont(ri, ci, bold_font)
                    grid.SetCellBackgroundColour(ri, ci, sum_bg)

        grid.AutoSize()
        size = grid.GetBestSize()
        grid.SetMinSize(size)
        box_sizer.Add(grid, 0, wx.EXPAND | wx.ALL, 4)
        self._form_sizer.Add(box_sizer, 0, wx.EXPAND | wx.ALL, 8)

    def _build_subcomponent_statistics_data(
        self,
        component_id: int,
        specs: list[tuple[str, str, str]],
    ) -> list[tuple[str, str, int]]:
        items_by_category: dict[str, list[tuple[int, Optional[str]]]] = {}
        category_order: list[str] = []
        for kategorie, target_kind, prop_key in specs:
            if kategorie not in items_by_category:
                items_by_category[kategorie] = []
                category_order.append(kategorie)
            items_by_category[kategorie].extend(
                self._collect_kind_with_typ(
                    component_id, target_kind, prop_key=prop_key))

        rows: list[tuple[str, str, int]] = []
        for kategorie in category_order:
            items = items_by_category[kategorie]
            rows.append((kategorie, 'gesamt', len(items)))
            from collections import Counter
            counter: Counter = Counter()
            for _cid, val in items:
                counter[val if val else '(ohne Typ)'] += 1
            for label, n in sorted(counter.items()):
                rows.append((kategorie, label, n))
        return rows

    def _text_combobox_choices(
        self,
        key: str,
        value: Optional[str],
        choices: Optional[str],
    ) -> list[str]:
        values: list[str] = []
        if choices:
            values.extend(choices.split('|'))
        presets = self._context_combobox_presets(key)
        values.extend(presets)
        if not self._combobox_choices_are_context_restricted(key):
            try:
                values.extend(self._db.list_prop_values(key))
            except Exception:
                pass
        if value:
            values.append(value)

        result: list[str] = []
        seen: set[str] = set()
        for item in values:
            text = str(item or '').strip()
            if not text or text in seen:
                continue
            seen.add(text)
            result.append(text)
        result.sort(key=str.casefold)
        return result

    def _prop_value_for_component(
        self,
        component_id: Optional[int],
        key: str,
    ) -> Optional[str]:
        if component_id is None:
            return None
        try:
            props = self._db.get_props(component_id)
        except Exception:
            return None
        for prop_key, _dtype, prop_value, _choices, _pos in props:
            if prop_key == key:
                return prop_value
        return None

    def _bmz_context_for_current_component(self) -> tuple[Optional[str], Optional[str]]:
        current_id = getattr(self, '_current_id', None)
        current_kind = getattr(self, '_current_kind', None)
        if current_kind == const.KIND_BMZ:
            bmz_id = current_id
        else:
            try:
                bmz_id = self._db.get_bmz_for_component(current_id)
            except Exception:
                bmz_id = None
        if bmz_id is None:
            return None, None
        return (
            self._prop_value_for_component(bmz_id, const.KEY_HERSTELLER),
            self._prop_value_for_component(bmz_id, const.KEY_MODELL),
        )

    def _context_combobox_presets(self, key: str) -> list[str]:
        current_id = getattr(self, '_current_id', None)
        current_kind = getattr(self, '_current_kind', None)
        hersteller: Optional[str] = None
        bmz_modell: Optional[str] = None
        if key == const.KEY_MODELL:
            hersteller = self._prop_value_for_component(current_id, const.KEY_HERSTELLER)
        elif key == const.KEY_TYP:
            hersteller, bmz_modell = self._bmz_context_for_current_component()
        elif key == 'akku_typ':
            hersteller = self._prop_value_for_component(current_id, 'akku_hersteller')
        return component_preset_values(
            key,
            current_kind,
            hersteller=hersteller,
            bmz_modell=bmz_modell,
        )

    def _combobox_choices_are_context_restricted(self, key: str) -> bool:
        if key not in _DEPENDENT_TEXT_COMBOBOX_KEYS:
            return False
        current_id = getattr(self, '_current_id', None)
        if key == const.KEY_MODELL:
            return bool(self._prop_value_for_component(current_id, const.KEY_HERSTELLER))
        if key == const.KEY_TYP:
            hersteller, bmz_modell = self._bmz_context_for_current_component()
            return bool(hersteller or bmz_modell)
        if key == 'akku_typ':
            return bool(self._prop_value_for_component(current_id, 'akku_hersteller'))
        return False

    def _refresh_text_combobox_choices(self, key: str) -> None:
        ctrl, dtype = self._editors.get(key, (None, ''))
        if dtype != 'text' or not isinstance(ctrl, wx.ComboBox):
            return
        value = ctrl.GetValue()
        ctrl.SetItems(self._text_combobox_choices(key, value, None))
        ctrl.SetValue(value)

    def _refresh_dependent_text_comboboxes(self, changed_key: str) -> None:
        dependent_keys: tuple[str, ...] = ()
        if changed_key == const.KEY_HERSTELLER:
            dependent_keys = (const.KEY_MODELL, const.KEY_TYP)
        elif changed_key == const.KEY_MODELL:
            dependent_keys = (const.KEY_TYP,)
        elif changed_key == 'akku_hersteller':
            dependent_keys = ('akku_typ',)
        for key in dependent_keys:
            self._refresh_text_combobox_choices(key)

    # ------------------------------------------------------------------
    # Editoren-Erzeugung pro dtype
    # ------------------------------------------------------------------
    def _make_editor(
        self,
        parent: wx.Window,
        key: str,
        dtype: str,
        value: Optional[str],
        choices: Optional[str],
    ) -> wx.Window:
        if dtype == 'bool':
            cb = wx.CheckBox(parent)
            cb.SetValue(_to_bool(value))
            cb.Bind(wx.EVT_CHECKBOX, lambda _e, k=key: self._on_editor_changed(k))
            return cb

        if dtype == 'int':
            sc = wx.SpinCtrl(parent, min=0, max=10_000_000, initial=_to_int(value))
            sc.Bind(wx.EVT_SPINCTRL, lambda _e, k=key: self._on_editor_changed(k))
            sc.Bind(wx.EVT_TEXT, lambda _e, k=key: self._on_editor_changed(k))
            return sc

        if dtype == 'float':
            tc = wx.TextCtrl(parent, value=value or '')
            tc.Bind(wx.EVT_TEXT, lambda _e, k=key: self._on_editor_changed(k))
            return tc

        if dtype == 'date':
            dp = _OptionalDatePicker(
                parent,
                on_change=lambda k=key: self._on_editor_changed(k),
            )
            dp.SetDateValue(_parse_date(value))
            return dp

        if dtype == 'choice':
            opts = (choices or '').split('|') if choices else []
            ch = wx.Choice(parent, choices=opts)
            if value and value in opts:
                ch.SetSelection(opts.index(value))
            ch.Bind(wx.EVT_CHOICE, lambda _e, k=key: self._on_editor_changed(k))
            return ch

        if dtype == 'combobox':
            cb = wx.ComboBox(
                parent,
                value=value or '',
                choices=self._text_combobox_choices(key, value, choices),
                style=wx.TE_PROCESS_ENTER,
            )
            cb.Bind(wx.EVT_TEXT, lambda _e, k=key: self._on_editor_changed(k))
            cb.Bind(wx.EVT_COMBOBOX, lambda _e, k=key: self._on_editor_changed(k))
            return cb

        if dtype == 'multiline':
            tc = wx.TextCtrl(
                parent,
                value=value or '',
                style=wx.TE_MULTILINE | wx.TE_PROCESS_ENTER,
            )
            tc.SetMinSize((-1, 90))
            tc.Bind(wx.EVT_TEXT, lambda _e, k=key: self._on_editor_changed(k))
            return tc

        if dtype == 'linienbelegung':
            editor = _LinienbelegungEditor(parent, value)
            editor.BindValueChanged(lambda k=key: self._on_editor_changed(k))
            return editor

        if dtype == 'text' and key in _TEXT_COMBOBOX_KEYS:
            cb = wx.ComboBox(
                parent,
                value=value or '',
                choices=self._text_combobox_choices(key, value, choices),
                style=wx.TE_PROCESS_ENTER,
            )
            cb.Bind(wx.EVT_TEXT, lambda _e, k=key: self._on_editor_changed(k))
            cb.Bind(wx.EVT_COMBOBOX, lambda _e, k=key: self._on_editor_changed(k))
            return cb

        if dtype == 'ref_netzteil':
            # Choice mit allen Netzteilen + Leerwert (kein Netzteil verlinkt).
            netzteile = self._db.list_netzteile()
            labels = ['— (kein Netzteil)']
            ids: list[Optional[int]] = [None]
            for nid, nname in netzteile:
                labels.append(nname)
                ids.append(int(nid))
            ch = wx.Choice(parent, choices=labels)
            ch._ref_ids = ids  # type: ignore[attr-defined]
            sel = 0
            try:
                cur_id = int(value) if value not in (None, '') else None
            except (TypeError, ValueError):
                cur_id = None
            if cur_id is not None and cur_id in ids:
                sel = ids.index(cur_id)
            ch.SetSelection(sel)
            ch.Bind(wx.EVT_CHOICE, lambda _e, k=key: self._on_editor_changed(k))
            return ch

        if dtype == 'ref_modul_eingang':
            # Choice mit allen Modul-Eingängen + Leerwert. Anzeige im
            # Format '[GruppenNr]-[MelderNr] [Meldertext]' (jeweils nur
            # wenn vorhanden).
            eingaenge = self._db.list_modul_eingaenge()
            labels = ['— (kein Modul-Eingang)']
            ids: list[Optional[int]] = [None]
            for eid, gnr, mnr, mtext, mname in eingaenge:
                if gnr is not None and mnr is not None:
                    prefix = f'{gnr:05d}-{mnr:02d} '
                else:
                    prefix = ''
                text = (mtext or '').strip() or mname
                labels.append(f'{prefix}{text}'.strip())
                ids.append(int(eid))
            ch = wx.Choice(parent, choices=labels)
            ch._ref_ids = ids  # type: ignore[attr-defined]
            sel = 0
            try:
                cur_id = int(value) if value not in (None, '') else None
            except (TypeError, ValueError):
                cur_id = None
            if cur_id is not None and cur_id in ids:
                sel = ids.index(cur_id)
            ch.SetSelection(sel)
            ch.Bind(wx.EVT_CHOICE, lambda _e, k=key: self._on_editor_changed(k))
            return ch

        # text / fallback
        tc = wx.TextCtrl(parent, value=value or '')
        tc.Bind(wx.EVT_TEXT, lambda _e, k=key: self._on_editor_changed(k))
        return tc

    # ------------------------------------------------------------------
    # Persistenz
    # ------------------------------------------------------------------
    def _on_title_edit_icon_click(self, _event) -> None:
        """Wechselt von der Title-Anzeige in den Edit-Modus."""
        text = getattr(self, '_title_text', None)
        ctrl = getattr(self, '_name_ctrl', None)
        icon = getattr(self, '_title_edit_icon', None)
        if text is None or ctrl is None:
            return
        ctrl.SetValue(text.GetLabel())
        text.Hide()
        if icon is not None:
            icon.Hide()
        ctrl.Show()
        try:
            ctrl.GetParent().Layout()
        except Exception:
            pass
        ctrl.SetFocus()
        ctrl.SelectAll()

    def _on_name_edit_finish(self, event) -> None:
        """Beendet den Edit-Modus (Enter / Fokusverlust) und zeigt den Titel."""
        # KillFocus-Event muessen wir weiterreichen, sonst beschwert sich wx.
        if hasattr(event, 'Skip'):
            event.Skip()
        text = getattr(self, '_title_text', None)
        ctrl = getattr(self, '_name_ctrl', None)
        icon = getattr(self, '_title_edit_icon', None)
        if text is None or ctrl is None or not ctrl.IsShown():
            return
        # Aktuellen Wert uebernehmen (Persistenz lief bereits via _on_name_changed
        # bei jedem EVT_TEXT) und Title-Label aktualisieren.
        new_name = ctrl.GetValue().strip()
        if new_name:
            text.SetLabel(new_name)
        else:
            # Leerer Name -> Wert verwerfen, alten Titel beibehalten.
            ctrl.ChangeValue(text.GetLabel())
        ctrl.Hide()
        text.Show()
        if icon is not None:
            icon.Show()
        try:
            text.GetParent().Layout()
        except Exception:
            pass

    def _on_name_changed(self, _event) -> None:
        if self._current_id is None:
            return
        ctrl = getattr(self, '_name_ctrl', None)
        if ctrl is None:
            return
        new_name = ctrl.GetValue().strip()
        if not new_name:
            return
        try:
            current = self._db.get_component(self._current_id)
        except Exception:
            current = None
        if current and current[3] == new_name:
            return
        try:
            self._db.rename_component(self._current_id, new_name)
        except Exception:
            return
        self._mark_dirty()
        # Tree-Zeile aktualisieren (Spalte 0 + ggf. abhaengige Werte).
        if self._current_kind:
            self._refresh_tree_row(self._current_id, self._current_kind)

    def _on_editor_changed(self, key: str) -> None:
        if self._current_id is None:
            return
        ctrl, dtype = self._editors.get(key, (None, ''))
        if ctrl is None:
            return
        value = self._read_editor(ctrl, dtype)

        # Virtuelles Feld 'gruppentext': zentral in zone_texts speichern,
        # damit alle Komponenten (Melder/Modul) gleicher Gruppe innerhalb
        # der BMZ den gleichen Text teilen.
        if (key == const.KEY_GRUPPENTEXT
                and self._current_kind in (const.KIND_MELDER, const.KIND_MODUL)):
            try:
                self._db.set_zone_text_for_component(self._current_id, value)
            except Exception:
                pass
            self._mark_dirty()
            # Tree-Spalte 'Gruppentext' aktualisieren (wirkt potenziell auf
            # alle Geschwister mit gleicher Gruppennummer; einfacher Reload
            # wäre teuer, daher nur die aktuelle Zeile).
            self._refresh_tree_row(self._current_id, self._current_kind)
            return

        # Sonderfall: Modul-Typ-Wechsel kann Eingänge/Ausgänge entfernen.
        if self._current_kind == const.KIND_MODUL and key == const.KEY_TYP:
            old_typ = self._modul_typ(self._current_id)
            if old_typ != value:
                if not self._confirm_modul_typ_change(value):
                    # Auswahl revertieren
                    if isinstance(ctrl, wx.Choice):
                        opts = [ctrl.GetString(i) for i in range(ctrl.GetCount())]
                        if old_typ in opts:
                            ctrl.SetSelection(opts.index(old_typ))
                        else:
                            ctrl.SetSelection(wx.NOT_FOUND)
                    elif isinstance(ctrl, wx.ComboBox):
                        ctrl.SetValue(old_typ or '')
                    return
                # Üerzählige Eingänge/Ausgänge entfernen und
                # fehlende automatisch ergänzen.
                self._adjust_modul_children(self._current_id, value)

        self._db.set_prop(self._current_id, key, value)
        self._refresh_dependent_text_comboboxes(key)
        if self._current_kind == const.KIND_BMZ and key in _LINKED_NETZTEIL_BMZ_FIELDS:
            self._sync_linked_netzteil_from_bmz(self._db, self._current_id)
        self._mark_dirty()
        # Bei Modulen: Änderung des Typs wirkt sich auf die Sichtbarkeit
        # von Gruppen-/Meldernummer aus -> Form neu aufbauen.
        if self._current_kind == const.KIND_MODUL and key == const.KEY_TYP:
            cid = self._current_id
            wx.CallAfter(self._refresh_tree, cid)
        # Live-Refresh der Tree-Zeile für Melder/Modul/Eingang/Ausgang,
        # wenn sich die an den Spalten beteiligten Properties ändern.
        elif (self._current_kind in (const.KIND_MELDER, const.KIND_MODUL, const.KIND_EINGANG, const.KIND_AUSGANG)
              and key in (const.KEY_TYP, const.KEY_GRUPPENNUMMER, const.KEY_MELDERNUMMER,
                          const.KEY_HARDWAREADRESSE, const.KEY_MELDERTEXT)):
            self._refresh_tree_row(self._current_id, self._current_kind)
            sort_relevant = (
                self._current_kind in (const.KIND_MELDER, const.KIND_MODUL)
                and self._sort_column in (self._COL_ADR, self._COL_GNR)
                and key in (const.KEY_HARDWAREADRESSE, const.KEY_GRUPPENNUMMER, const.KEY_MELDERNUMMER)
            )
            if sort_relevant:
                cid = self._current_id
                wx.CallAfter(self._refresh_tree, cid, True)
            # Bei Änderung der Gruppennummer den zentral gespeicherten
            # Gruppentext der neuen Gruppe in das Eingabefeld übernehmen.
            if key == const.KEY_GRUPPENNUMMER:
                cid = self._current_id
                ck = self._current_kind
                wx.CallAfter(self._show_form, cid, ck)
            # Title bei Melder/Modul live aktualisieren, da er aus
            # gruppennummer/meldernummer/meldertext gebaut wird.
            elif (self._current_kind in (const.KIND_MELDER, const.KIND_MODUL)
                  and key in (const.KEY_GRUPPENNUMMER, const.KEY_MELDERNUMMER,
                              const.KEY_MELDERTEXT)):
                _adr, gnr, mnr, _t, mtext, _g = self._row_values(
                    self._current_id, self._current_kind,
                )
                prefix = f'{gnr}-{mnr}'
                new_title = (
                    f'{prefix} {mtext}'.rstrip() if mtext else prefix
                )
                title_text = getattr(self, '_title_text', None)
                if title_text is not None:
                    title_text.SetLabel(new_title)
                    try:
                        title_text.GetParent().Layout()
                    except Exception:
                        pass
        # Änderung der Modul-Verknüpfung am Netzteil: Tree-Zeile des
        # Netzteils neu aufbauen (gespiegelte Modul-Werte) und Form neu
        # rendern, damit die Hyperlinks aktualisiert werden.
        elif self._current_kind == const.KIND_NETZTEIL and key == 'eingang_id':
            self._refresh_tree_row(self._current_id, const.KIND_NETZTEIL)
            cid = self._current_id
            wx.CallAfter(self._show_form, cid, const.KIND_NETZTEIL)
        # Änderung an einem Eingang (Spaltenwerte) -> Netzteil-Zeile, die
        # den Eingang spiegelt, ist bereits in _refresh_tree_row abgedeckt.

    # ------------------------------------------------------------------
    # Dirty-Tracking + Speichern
    # ------------------------------------------------------------------
    def _mark_dirty(self) -> None:
        if self._dirty:
            return
        self._dirty = True
        self._btn_save.Enable(True)
        try:
            self.QueueEvent(NBPageChanged(page=self, id=0))
        except Exception:
            pass

    def _clear_dirty(self) -> None:
        if not self._dirty:
            return
        self._dirty = False
        self._btn_save.Enable(False)
        try:
            self.QueueEvent(NBPageUnchanged(page=self, id=0))
        except Exception:
            pass

    @staticmethod
    def _is_unknown_preset_value(value: Optional[str], presets: list[str]) -> bool:
        text = str(value or '').strip()
        if not text:
            return False
        return text.casefold() not in {str(item or '').strip().casefold() for item in presets}

    def _component_props_dict(self, component_id: int) -> dict[str, str]:
        try:
            props = self._db.get_props(component_id)
        except Exception:
            return {}
        return {
            key: str(value or '').strip()
            for key, _dtype, value, _choices, _pos in props
            if str(value or '').strip()
        }

    @staticmethod
    def _component_diagnostic_context(kind: str) -> dict[str, str]:
        context: dict[str, str] = {
            'komponentenart': KIND_LABEL.get(kind, kind),
        }
        if kind == const.KIND_BMZ:
            context['komponentenbereich'] = 'BMZ'
        elif kind == const.KIND_NETZTEIL:
            context['komponentenbereich'] = 'Netzteil'
        elif kind in _FIRE_DEPARTMENT_PERIPHERIE_KINDS:
            context['komponentenbereich'] = _SONSTIGES_ROOT_GROUP_NAME
        return context

    def _unknown_component_props(self, component_id: int, kind: str) -> dict[str, str]:
        props = self._component_props_dict(component_id)
        unknown: dict[str, str] = {}

        hersteller = props.get(const.KEY_HERSTELLER)
        if hersteller and self._is_unknown_preset_value(
                hersteller,
                component_preset_values(const.KEY_HERSTELLER, kind)):
            unknown[const.KEY_HERSTELLER] = hersteller

        modell = props.get(const.KEY_MODELL)
        if modell and self._is_unknown_preset_value(
                modell,
                component_preset_values(const.KEY_MODELL, kind, hersteller=hersteller)):
            unknown[const.KEY_MODELL] = modell

        typ = props.get(const.KEY_TYP)
        bmz_hersteller: Optional[str]
        bmz_modell: Optional[str]
        if kind == const.KIND_BMZ:
            bmz_hersteller = hersteller
            bmz_modell = modell
        else:
            try:
                bmz_id = self._db.get_bmz_for_component(component_id)
            except Exception:
                bmz_id = None
            bmz_props = self._component_props_dict(bmz_id) if bmz_id is not None else {}
            bmz_hersteller = bmz_props.get(const.KEY_HERSTELLER)
            bmz_modell = bmz_props.get(const.KEY_MODELL)
        if typ and self._is_unknown_preset_value(
                typ,
                component_preset_values(
                    const.KEY_TYP, kind,
                    hersteller=bmz_hersteller,
                    bmz_modell=bmz_modell,
                )):
            unknown[const.KEY_TYP] = typ
            if bmz_hersteller:
                unknown['zugeordnet_hersteller'] = bmz_hersteller
            if bmz_modell:
                unknown['zugeordnet_modell'] = bmz_modell
        if unknown:
            unknown.update(self._component_diagnostic_context(kind))
        return unknown

    def _report_unknown_component_props(self) -> None:
        if self._current_id is None or self._current_kind is None:
            return
        unknown = self._unknown_component_props(self._current_id, self._current_kind)
        if unknown:
            diagnostics.report_unknown_component(self._current_kind, unknown)

    def _on_save(self, _event) -> None:
        try:
            self._db.commit()
        except Exception:
            wx.MessageBox(
                'Speichern fehlgeschlagen.', 'Speichern',
                wx.OK | wx.ICON_ERROR, self,
            )
            return
        self._report_unknown_component_props()
        self._clear_dirty()

    # ------------------------------------------------------------------
    # Import
    # ------------------------------------------------------------------
    def _on_import(self, _event) -> None:
        with wx.FileDialog(
            self,
            message='Konfigurationsdatei auswählen…',
            wildcard=_IMPORT_FILE_WILDCARD,
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
        ) as fdlg:
            if fdlg.ShowModal() != wx.ID_OK:
                return
            path = fdlg.GetPath()

        short = _detect_import_device(path)
        if short == 'NF3000':
            self._import_nf3000(path)
            return
        if short == 'NF30':
            self._import_nf30(path)
            return
        if short == 'Morley':
            self._import_morley(path)
            return
        if short == 'IQ8':
            self._import_iq8(path)
            return

        suffix = Path(path).suffix or '(keine Endung)'
        wx.MessageBox(
            f'Die Datei-Endung {suffix!r} wird nicht unterstützt.\n\n'
            'Unterstützt werden derzeit: .mdb (Notifier NF3000-NF5000) '
            '.udf (Notifier NF30), .cpo (Morley IAS DXc) und '
            '.xml (Esser IQ8control Topologie).',
            'Import fehlgeschlagen', wx.OK | wx.ICON_ERROR, self,
        )

    def _show_import_result(self, stats: dict) -> None:
        unchanged_count = stats.get('unchanged', 0)
        if not stats['bmz']:
            unchanged_names = stats.get('unchanged_names') or []
            if unchanged_count:
                names = '\n'.join(f'- {name}' for name in unchanged_names)
                message = 'Es wurde keine BMZ importiert.\n\n'
                if unchanged_count == 1:
                    message += (
                        'Die Anlage existiert bereits, die Daten sind gleich '
                        'und wurden deshalb nicht erneut importiert.'
                    )
                else:
                    message += (
                        'Die Anlagen existieren bereits, die Daten sind gleich '
                        'und wurden deshalb nicht erneut importiert.'
                    )
                if names:
                    message += f'\n\n{names}'
                wx.MessageBox(
                    message,
                    'Import', wx.OK | wx.ICON_INFORMATION, self,
                )
                return
            wx.MessageBox(
                'Es wurde keine BMZ importiert.',
                'Import', wx.OK | wx.ICON_INFORMATION, self,
            )
            return

        self._mark_dirty()
        self._refresh_tree()
        unchanged_line = ''
        if unchanged_count:
            unchanged_line = f'Identisch übersprungen: {unchanged_count}\n'

        wx.MessageBox(
            'Import abgeschlossen.\n\n'
            f'BMZ:    {stats["bmz"]} (überschrieben: {stats["replaced"]})\n'
            f'{unchanged_line}'
            f'Ringe:  {stats["ringe"]}\n'
            f'Melder: {stats["melder"]}\n'
            f'Module: {stats["module"]}\n\n'
            'Die Änderungen sind noch nicht gespeichert. '
            'Mit "Speichern" persistieren.',
            'Import', wx.OK | wx.ICON_INFORMATION, self,
        )

    def _import_nf3000(self, mdb: str) -> None:
        # Komponenten aus mdb auslesen (mit existierendem NF3000Config).
        try:
            from ..devices.Notifier_NF3000.db_reader import NF3000Config
        except Exception as exc:
            wx.MessageBox(
                f'NF3000-Reader konnte nicht geladen werden:\n{exc}',
                'Import fehlgeschlagen', wx.OK | wx.ICON_ERROR, self,
            )
            return

        sheets = NF3000Config().get_elements(mdb, show_one_sheet_choice=False)
        if not sheets or sheets == wx.ID_CANCEL or sheets == wx.NOT_FOUND:
            return

        from ..components.importers.nf3000 import import_panels

        def merge_callback(
            bmz_name: str,
            diff_rows: list['BMZDiffRow'],
        ) -> Optional[dict[tuple, 'MergeChoice']]:
            with _BMZImportDiffDialog(self, bmz_name, diff_rows) as dlg:
                if dlg.ShowModal() != wx.ID_OK:
                    return None
                return dlg.get_choices()

        try:
            stats = import_panels(self._db, sheets, merge_callback=merge_callback)
        except Exception as exc:
            wx.MessageBox(
                f'Beim Import ist ein Fehler aufgetreten:\n{exc}',
                'Import fehlgeschlagen', wx.OK | wx.ICON_ERROR, self,
            )
            return
        self._show_import_result(stats)

    def _import_nf30(self, udf: str) -> None:
        try:
            from ..components.importers.nf30 import import_udf
        except Exception as exc:
            wx.MessageBox(
                f'NF30-Importer konnte nicht geladen werden:\n{exc}',
                'Import fehlgeschlagen', wx.OK | wx.ICON_ERROR, self,
            )
            return

        def merge_callback(
            bmz_name: str,
            diff_rows: list['BMZDiffRow'],
        ) -> Optional[dict[tuple, 'MergeChoice']]:
            with _BMZImportDiffDialog(self, bmz_name, diff_rows) as dlg:
                if dlg.ShowModal() != wx.ID_OK:
                    return None
                return dlg.get_choices()

        try:
            stats = import_udf(self._db, udf, merge_callback=merge_callback)
        except Exception as exc:
            wx.MessageBox(
                f'Beim Import ist ein Fehler aufgetreten:\n{exc}',
                'Import fehlgeschlagen', wx.OK | wx.ICON_ERROR, self,
            )
            return
        self._show_import_result(stats)

    def _import_morley(self, cpo: str) -> None:
        try:
            from ..components.importers.morley import import_cpo
        except Exception as exc:
            wx.MessageBox(
                f'Morley-Importer konnte nicht geladen werden:\n{exc}',
                'Import fehlgeschlagen', wx.OK | wx.ICON_ERROR, self,
            )
            return

        def merge_callback(
            bmz_name: str,
            diff_rows: list['BMZDiffRow'],
        ) -> Optional[dict[tuple, 'MergeChoice']]:
            with _BMZImportDiffDialog(self, bmz_name, diff_rows) as dlg:
                if dlg.ShowModal() != wx.ID_OK:
                    return None
                return dlg.get_choices()

        try:
            stats = import_cpo(self._db, cpo, merge_callback=merge_callback)
        except Exception as exc:
            wx.MessageBox(
                f'Beim Import ist ein Fehler aufgetreten:\n{exc}',
                'Import fehlgeschlagen', wx.OK | wx.ICON_ERROR, self,
            )
            return
        self._show_import_result(stats)

    def _import_iq8(self, xml_file: str) -> None:
        try:
            from ..components.importers.iq8 import import_xml
        except Exception as exc:
            wx.MessageBox(
                f'IQ8-Importer konnte nicht geladen werden:\n{exc}',
                'Import fehlgeschlagen', wx.OK | wx.ICON_ERROR, self,
            )
            return

        def merge_callback(
            bmz_name: str,
            diff_rows: list['BMZDiffRow'],
        ) -> Optional[dict[tuple, 'MergeChoice']]:
            with _BMZImportDiffDialog(self, bmz_name, diff_rows) as dlg:
                if dlg.ShowModal() != wx.ID_OK:
                    return None
                return dlg.get_choices()

        try:
            stats = import_xml(self._db, xml_file, merge_callback=merge_callback)
        except Exception as exc:
            wx.MessageBox(
                f'Beim Import ist ein Fehler aufgetreten:\n{exc}',
                'Import fehlgeschlagen', wx.OK | wx.ICON_ERROR, self,
            )
            return
        self._show_import_result(stats)

    # ------------------------------------------------------------------
    # Modul-Typ-Wechsel-Helfer
    # ------------------------------------------------------------------
    def _confirm_modul_typ_change(self, new_typ: str) -> bool:
        """Fragt bei Modul-Typ-Wechsel zurück, falls dadurch Eingänge/
        Ausgänge entfernt würden. Liefert True, wenn fortgefahren werden
        soll.
        """
        spec = modul_type_spec(new_typ)
        cur_in = self._db.count_siblings_of_kind(self._current_id, const.KIND_EINGANG)
        cur_out = self._db.count_siblings_of_kind(self._current_id, const.KIND_AUSGANG)
        max_in = int(spec.get('max_inputs', 0))
        max_out = int(spec.get('max_outputs', 0))
        excess_in = max(0, cur_in - max_in)
        excess_out = max(0, cur_out - max_out)
        if not (excess_in or excess_out):
            return True
        parts = []
        if excess_in:
            parts.append(f'{excess_in} Eingang/Eingänge')
        if excess_out:
            parts.append(f'{excess_out} Ausgang/Ausgänge')
        msg = (f'Beim Wechsel auf Modul-Typ "{new_typ}" werden '
               + ' und '.join(parts)
               + ' entfernt.\n\nFortfahren?')
        return wx.MessageBox(
            msg, 'Modul-Typ ändern',
            wx.YES_NO | wx.ICON_WARNING, self,
        ) == wx.YES

    def _adjust_modul_children(self, modul_id: int, new_typ: str) -> None:
        """Passt Eingänge/Ausgänge eines Moduls an die Spec des neuen Typs
        an: überzählige werden gelöscht, fehlende neu angelegt.
        """
        spec = modul_type_spec(new_typ)
        max_in = int(spec.get('max_inputs', 0))
        max_out = int(spec.get('max_outputs', 0))
        children = self._db.get_children(modul_id)
        ins = [c for c in children if c[1] == const.KIND_EINGANG]
        outs = [c for c in children if c[1] == const.KIND_AUSGANG]
        # Trim: überzählige entfernen.
        for c in ins[max_in:]:
            self._db.delete_component(c[0])
        for c in outs[max_out:]:
            self._db.delete_component(c[0])
        # Fill: fehlende anlegen (mit Default-Props aus FIELD_SCHEMA).
        # Position fortlaufend nach bereits vorhandenen Kindern.
        next_pos = len(self._db.get_children(modul_id))
        for i in range(len(ins[:max_in]), max_in):
            self._db.add_component(
                const.KIND_EINGANG, f'Eingang {i + 1}',
                parent_id=modul_id, position=next_pos,
            )
            next_pos += 1
        for i in range(len(outs[:max_out]), max_out):
            self._db.add_component(
                const.KIND_AUSGANG, f'Ausgang {i + 1}',
                parent_id=modul_id, position=next_pos,
            )
            next_pos += 1

    @staticmethod
    def _read_editor(ctrl: wx.Window, dtype: str) -> Optional[str]:
        if dtype == 'bool':
            return '1' if ctrl.GetValue() else '0'
        if dtype == 'int':
            return str(int(ctrl.GetValue()))
        if dtype == 'date':
            if isinstance(ctrl, _OptionalDatePicker):
                return ctrl.GetDateString()
            dt = ctrl.GetValue()
            if isinstance(dt, wx.DateTime) and dt.IsValid():
                return dt.FormatISODate()
            return ''
        if dtype == 'choice':
            sel = ctrl.GetSelection()
            if sel == wx.NOT_FOUND:
                return ''
            return ctrl.GetString(sel)
        if dtype in ('ref_netzteil', 'ref_modul_eingang'):
            sel = ctrl.GetSelection()
            ids = getattr(ctrl, '_ref_ids', None)
            if sel == wx.NOT_FOUND or not ids or sel >= len(ids):
                return ''
            rid = ids[sel]
            return '' if rid is None else str(rid)
        if dtype == 'linienbelegung' and isinstance(ctrl, _LinienbelegungEditor):
            return ctrl.GetValue()
        # text / float
        return ctrl.GetValue()

    # ------------------------------------------------------------------
    # Hinzufügen / Löschen
    # ------------------------------------------------------------------
    def _modul_typ(self, modul_id: int) -> Optional[str]:
        for k, _dt, v, _ch, _p in self._db.get_props(modul_id):
            if k == const.KEY_TYP:
                return v
        return None

    def _modul_addable_kinds(self, modul_id: int) -> list[str]:
        """Liefert ['eingang', 'ausgang'] gefiltert nach Modul-Typ-Spec.

        Ist bereits die maximale Anzahl Eingänge/Ausgänge angelegt, wird
        die jeweilige Art aus der Liste entfernt.
        """
        spec = modul_type_spec(self._modul_typ(modul_id))
        max_in = int(spec.get('max_inputs', 0))
        max_out = int(spec.get('max_outputs', 0))
        cur_in = self._db.count_siblings_of_kind(modul_id, const.KIND_EINGANG)
        cur_out = self._db.count_siblings_of_kind(modul_id, const.KIND_AUSGANG)
        kinds: list[str] = []
        if cur_in < max_in:
            kinds.append(const.KIND_EINGANG)
        if cur_out < max_out:
            kinds.append(const.KIND_AUSGANG)
        return kinds

    def _max_addable_count(self, parent_id: Optional[int],
                           parent_kind: Optional[str], kind: str) -> Optional[int]:
        """Maximale Anzahl, die für ``kind`` an dieser Stelle hinzugefügt
        werden darf (None = unbeschränkt)."""
        if parent_kind == const.KIND_MODUL and parent_id is not None and kind in (const.KIND_EINGANG, const.KIND_AUSGANG):
            spec = modul_type_spec(self._modul_typ(parent_id))
            cap = int(spec.get('max_inputs' if kind == const.KIND_EINGANG else 'max_outputs', 0))
            current = self._db.count_siblings_of_kind(parent_id, kind)
            return max(0, cap - current)
        return None

    def _is_protected_root_group(self, comp) -> bool:
        """True fuer feste Hauptknoten, die nicht gelöscht werden duerfen."""
        if not comp:
            return False
        _cid, parent_id, kind, name, _pos = comp
        return (
            parent_id is None
            and kind == const.KIND_GROUP
            and _root_group_key(name) in _PROTECTED_ROOT_GROUP_NAMES
        )

    def _find_or_create_root_group(self, name: str) -> int:
        """Liefert die ID eines Hauptknotens und legt ihn bei Bedarf an."""
        target_key = _root_group_key(name)
        canonical_name = _ROOT_GROUP_CANONICAL_NAMES.get(target_key, name)
        roots = self._db.get_roots()
        for cid, kind, root_name, _pos in roots:
            if kind == const.KIND_GROUP and _root_group_key(root_name) == target_key:
                if root_name != canonical_name:
                    self._db.rename_component(int(cid), canonical_name)
                return int(cid)
        return self._db.add_component(const.KIND_GROUP, canonical_name, position=len(roots))

    def _parent_id_for_add(self, kind: str) -> Optional[int]:
        if self._current_id is not None:
            if self._current_kind == const.KIND_GROUP:
                root_group_name = _ROOT_CONTAINER_BY_KIND.get(kind)
                comp = self._db.get_component(self._current_id)
                if root_group_name and comp and comp[1] is None:
                    selected_key = _root_group_key(comp[3])
                    target_key = _root_group_key(root_group_name)
                    if selected_key == target_key:
                        return self._find_or_create_root_group(root_group_name)
            return self._current_id
        root_group_name = _ROOT_CONTAINER_BY_KIND.get(kind)
        if root_group_name:
            return self._find_or_create_root_group(root_group_name)
        return None

    def _allowed_kinds_for_selection(self) -> list[str]:
        """Liefert die zulässigen Kindarten für die aktuelle Auswahl."""
        parent_id = self._current_id
        parent_kind = self._current_kind  # None = Root-Ebene
        if parent_kind is None:
            return list(_ROOT_ADDABLE_KINDS)
        kinds = list(_PARENT_KIND_TO_CHILD_KINDS.get(parent_kind, []))
        if parent_kind == const.KIND_MODUL and parent_id is not None:
            # Anhand des Modul-Typs auf erlaubte Eingang-/Ausgang-Anzahl
            # beschränken.
            kinds = self._modul_addable_kinds(parent_id)
        elif parent_kind == const.KIND_GROUP:
            comp = self._db.get_component(parent_id) if parent_id else None
            gname = _root_group_key(comp[3] if comp else '')
            if comp and comp[1] is None and gname in _GROUP_NAME_TO_KINDS:
                return list(_GROUP_NAME_TO_KINDS[gname])
            # Aus existierenden Geschwistern ableiten
            existing = []
            if parent_id is not None:
                for _cid, ck, _n, _p in self._db.get_children(parent_id):
                    if ck not in existing:
                        existing.append(ck)
            if existing:
                kinds = existing
            else:
                # Fallback: anhand des Gruppennamens
                kinds = list(_GROUP_NAME_TO_KINDS.get(gname, []))
            # Für Gruppen mit Unterstruktur (z.B. Ring 1) erlauben wir
            # natürliche Untergruppen nicht automatisch -- 'group' wird nur
            # bei Bedarf angeboten.
        return kinds

    def _auto_create_linked_netzteil(self, bmz_id: int, bmz_name: str) -> int:
        """Legt automatisch ein leeres Netzteil unter der Wurzelgruppe
        ``Netzteile`` an und verknüpft es mit der BMZ über die Property
        ``netzteil_id``. Liefert die Netzteil-ID."""
        # Wurzelgruppe "Netzteile" suchen oder anlegen.
        g_nt: Optional[int] = None
        for cid, kind, name, _pos in self._db.get_roots():
            if kind == const.KIND_GROUP and name == 'Netzteile':
                g_nt = int(cid)
                break
        if g_nt is None:
            g_nt = self._db.add_component(const.KIND_GROUP, 'Netzteile', position=0)
        nt_pos = self._db.count_siblings_of_kind(g_nt, const.KIND_NETZTEIL)
        nt_id = self._db.add_component(
            const.KIND_NETZTEIL,
            f'Netzteil {bmz_name}',
            parent_id=g_nt,
            position=nt_pos,
        )
        self._db.set_prop(bmz_id, 'netzteil_id', str(nt_id))
        return nt_id

    def _on_add(self, _event) -> None:
        kinds = self._allowed_kinds_for_selection()
        if not kinds:
            wx.MessageBox(
                'An der ausgewählten Stelle kann keine Komponente hinzugefügt werden.',
                'Hinzufügen', wx.OK | wx.ICON_INFORMATION, self,
            )
            return
        with _AddComponentDialog(self, kinds) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            kind = dlg.get_kind()
            count = dlg.get_count()
            name_prefix = dlg.get_name()
            modul_typ = dlg.get_modul_typ() if kind == const.KIND_MODUL else None

        parent_id = self._parent_id_for_add(kind)  # None = Root
        # Bei Modulen die Anzahl auf das durch den Modul-Typ erlaubte
        # Maximum begrenzen.
        max_count = self._max_addable_count(parent_id, self._current_kind, kind)
        if max_count is not None:
            if max_count <= 0:
                wx.MessageBox(
                    f'Für diesen Modul-Typ können keine weiteren '
                    f'{KIND_LABEL.get(kind, kind)}-Einträge hinzugefügt werden.',
                    'Hinzufügen', wx.OK | wx.ICON_INFORMATION, self,
                )
                return
            if count > max_count:
                wx.MessageBox(
                    f'Anzahl auf {max_count} reduziert (Maximum für diesen '
                    f'Modul-Typ).',
                    'Hinzufügen', wx.OK | wx.ICON_INFORMATION, self,
                )
                count = max_count
        # Eltern-kind ist hier das aktuell selektierte; bei Root gibt es keine
        # parent_id. Ist die Auswahl eine Komponente mit eigener parent_id,
        # so legen wir die neuen Geschwister/Kinder unterhalb der Auswahl an.
        # Position ans Ende:
        existing = (self._db.get_children(parent_id)
                    if parent_id is not None else self._db.get_roots())
        base_pos = len(existing)
        # Startindex für Nummerierung anhand vorhandener Geschwister gleicher
        # Art bestimmen, damit "Melder 3" nicht "Melder 1" überschreibt.
        start_idx = self._db.count_siblings_of_kind(parent_id, kind) + 1

        new_first_id: Optional[int] = None
        for i in range(count):
            label = name_prefix.strip() if name_prefix else KIND_LABEL.get(kind, kind)
            name = f'{label} {start_idx + i}'
            cid = self._db.add_component(
                kind=kind, name=name, parent_id=parent_id,
                position=base_pos + i,
            )
            # Bei Modulen den gewählten Typ direkt persistieren und die
            # zum Typ passenden Eingänge/Ausgänge mit anlegen.
            if kind == const.KIND_MODUL and modul_typ:
                self._db.set_prop(cid, const.KEY_TYP, modul_typ)
                self._adjust_modul_children(cid, modul_typ)
            # Bei BMZ automatisch ein leeres Netzteil anlegen und fest
            # verknüpfen (kein expliziter Auswahl-Combobox in der UI nötig).
            if kind == const.KIND_BMZ:
                self._auto_create_linked_netzteil(cid, name)
            if new_first_id is None:
                new_first_id = cid

        self._mark_dirty()
        self._refresh_tree(select_id=new_first_id)

    def _on_delete(self, _event) -> None:
        if self._current_id is None:
            wx.MessageBox(
                'Keine Komponente ausgewählt.',
                'Löschen', wx.OK | wx.ICON_INFORMATION, self,
            )
            return
        comp = self._db.get_component(self._current_id)
        cname = comp[3] if comp else ''
        ckind = comp[2] if comp else ''
        if self._is_protected_root_group(comp):
            wx.MessageBox(
                f'Der Hauptknoten "{cname}" kann nicht gelöscht werden.',
                'Löschen', wx.OK | wx.ICON_INFORMATION, self,
            )
            return
        children = self._db.get_children(self._current_id)

        # BMZ <-> Netzteil sind verlinkt: beim Löschen wird der Partner
        # mitgelöscht (mit explizitem Warnhinweis).
        partner_id: Optional[int] = None
        partner_name: str = ''
        partner_kind: str = ''
        if ckind == const.KIND_BMZ:
            partner_id = self._db.get_linked_netzteil_id(self._current_id)
            if partner_id is not None:
                pcomp = self._db.get_component(partner_id)
                partner_name = pcomp[3] if pcomp else ''
                partner_kind = 'Netzteil'
        elif ckind == const.KIND_NETZTEIL:
            partner_id = self._db.get_linked_bmz_id(self._current_id)
            if partner_id is not None:
                pcomp = self._db.get_component(partner_id)
                partner_name = pcomp[3] if pcomp else ''
                partner_kind = 'BMZ'

        msg = f'Komponente "{cname}" wirklich löschen?'
        if children:
            msg += (f'\n\nDamit werden auch {len(children)} untergeordnete '
                    f'Eintrag(e) gelöscht.')
        if partner_id is not None:
            msg += (f'\n\nACHTUNG: Das verknüpfte {partner_kind} '
                    f'"{partner_name}" wird ebenfalls gelöscht (samt aller '
                    f'untergeordneten Einträge).')
        if wx.MessageBox(msg, 'Löschen',
                         wx.YES_NO | wx.ICON_QUESTION, self) != wx.YES:
            return
        # Vor dem Löschen: Netzteile, die auf diesen Eingang referenzieren,
        # vom Verweis lösen (keine FK-Kaskade für Property-basierte Links).
        # Beim Löschen eines Moduls werden auch dessen Eingänge entfernt --
        # daher für alle Eingang-Kinder die Netzteil-Referenz aufräumen.
        ids_to_unlink: list[int] = []
        if ckind == const.KIND_EINGANG:
            ids_to_unlink.append(self._current_id)
        elif ckind == const.KIND_MODUL:
            try:
                for c in self._db.get_children(self._current_id):
                    if c[1] == const.KIND_EINGANG:
                        ids_to_unlink.append(int(c[0]))
            except Exception:
                pass
        for eid in ids_to_unlink:
            try:
                ref_nid = self._db.get_linked_netzteil_id_for_eingang(eid)
                if ref_nid is not None:
                    self._db.set_prop(ref_nid, 'eingang_id', '')
            except Exception:
                pass
        self._db.delete_component(self._current_id)
        if partner_id is not None:
            try:
                self._db.delete_component(partner_id)
            except Exception:
                pass
        self._current_id = None
        self._current_kind = None
        self._mark_dirty()
        self._refresh_tree()

    def _refresh_tree(
        self, select_id: Optional[int] = None,
        preserve_expansion: bool = False,
    ) -> None:
        expanded_ids = (
            self._expanded_component_ids() if preserve_expansion else None
        )
        self._load_tree(expanded_ids)
        if select_id is None:
            self._show_form(None, None)
            return
        # Tree-Item mit passender id finden und selektieren
        target = self._find_tree_item(self._tree.GetRootItem(), select_id)
        if self._item_ok(target):
            self._tree.Select(target)
            self._tree.EnsureVisible(target)
            data = self._tree.GetItemData(target)
            if data:
                self._show_form(data[0], data[1])

    def _find_tree_item(self, parent_item, target_id: int):
        if not self._item_ok(parent_item):
            return None
        for child in self._iter_children(parent_item):
            data = self._tree.GetItemData(child)
            if data and data[0] == target_id:
                return child
            sub = self._find_tree_item(child, target_id)
            if sub is not None:
                return sub
        return None

    def _goto_component(self, component_id: int) -> None:
        """Selektiert das Tree-Item zur ``component_id`` und macht es sichtbar."""
        target = self._find_tree_item(self._tree.GetRootItem(), component_id)
        if self._item_ok(target):
            self._tree.EnsureVisible(target)
            self._tree.Select(target)
            data = self._tree.GetItemData(target)
            if data:
                self._show_form(data[0], data[1])
            self._tree.SetFocus()

    # ------------------------------------------------------------------
    def _on_destroy(self, event) -> None:
        event.Skip()
        if event.GetWindow() is not self:
            return
        try:
            # Ungespeicherte Änderungen verwerfen.
            self._db.rollback()
        except Exception:
            pass
        try:
            self._db.close()
        except Exception:
            pass


class MaintenancePage(ComponentsPage):
    """Wartungs-/Inspektionsseite auf Basis der Komponenten-Seite."""

    def __init__(self, parent: wx.Window):
        self._maintenance_session_id: Optional[int] = None
        self._maintenance_mode: str = const.MODE_WARTUNG
        self._maintenance_status: str = 'idle'
        self._maintenance_checkboxes: dict[tuple[int, str], wx.CheckBox] = {}
        self._maintenance_status_bitmaps: dict[tuple[str, str], wx.Bitmap] = {}
        self._sync_store = MaintenanceSyncStore()
        self._sync_client = MaintenanceSyncClient(online=False)
        self._sync_logged_in = False
        super().__init__(parent)
        self.SetName('MaintenancePage')
        self.Bind(EVT_NEW_ENTRY, self.on_new_entry)
        self._restore_maintenance_session()
        self._update_maintenance_buttons()
        self._update_sync_pending_ui()

    def _build_ui(self) -> None:
        super()._build_ui()
        self._tree.Bind(dv.EVT_DATAVIEW_ITEM_EXPANDED, self._on_tree_expand_state_changed)
        self._tree.Bind(dv.EVT_DATAVIEW_ITEM_COLLAPSED, self._on_tree_expand_state_changed)
        self._login_panel = wx.Panel(self)
        self._login_user = wx.TextCtrl(self._login_panel, size=(140, -1))
        self._login_password = wx.TextCtrl(self._login_panel, size=(140, -1), style=wx.TE_PASSWORD)
        self._btn_login = wx.Button(self._login_panel, label='Server-Login')
        self._login_info = wx.StaticText(
            self._login_panel,
            label='Server noch nicht konfiguriert – lokale Offline-Queue aktiv.',
        )
        self._btn_login.Bind(wx.EVT_BUTTON, self._on_sync_login)
        login_row = wx.BoxSizer(wx.HORIZONTAL)
        login_row.Add(wx.StaticText(self._login_panel, label='Techniker:'), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
        login_row.Add(self._login_user, 0, wx.RIGHT, 8)
        login_row.Add(wx.StaticText(self._login_panel, label='Passwort:'), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
        login_row.Add(self._login_password, 0, wx.RIGHT, 8)
        login_row.Add(self._btn_login, 0, wx.RIGHT, 12)
        login_row.Add(self._login_info, 0, wx.ALIGN_CENTER_VERTICAL)
        self._login_panel.SetSizer(login_row)
        self.GetSizer().Insert(0, self._login_panel, 0, wx.EXPAND | wx.ALL, 4)

        self._maintenance_panel = wx.Panel(self)
        self._mode_choice = wx.Choice(
            self._maintenance_panel,
            choices=['Wartung', 'Inspektion'],
        )
        self._mode_choice.SetSelection(0)
        self._btn_maintenance_start_stop = wx.Button(
            self._maintenance_panel,
            label='starten/stoppen',
        )
        self._btn_maintenance_resume = wx.Button(
            self._maintenance_panel,
            label='fortsetzen',
        )
        self._btn_maintenance_finish = wx.Button(
            self._maintenance_panel,
            label='beenden',
        )
        self._btn_upload_pending = wx.Button(
            self._maintenance_panel,
            label='Checklisten senden',
        )
        self._maintenance_info = wx.StaticText(self._maintenance_panel, label='Kein aktiver Modus')
        self._btn_maintenance_start_stop.Bind(wx.EVT_BUTTON, self._on_maintenance_start_stop)
        self._btn_maintenance_resume.Bind(wx.EVT_BUTTON, self._on_maintenance_resume)
        self._btn_maintenance_finish.Bind(wx.EVT_BUTTON, self._on_maintenance_finish)
        self._btn_upload_pending.Bind(wx.EVT_BUTTON, self._on_upload_pending_checklists)

        row = wx.BoxSizer(wx.HORIZONTAL)
        row.AddStretchSpacer(1)
        row.Add(wx.StaticText(self._maintenance_panel, label='Modus:'), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
        row.Add(self._mode_choice, 0, wx.RIGHT, 12)
        row.Add(self._btn_maintenance_start_stop, 0, wx.RIGHT, 6)
        row.Add(self._btn_maintenance_resume, 0, wx.RIGHT, 6)
        row.Add(self._btn_maintenance_finish, 0, wx.RIGHT, 12)
        row.Add(self._btn_upload_pending, 0, wx.RIGHT, 12)
        row.Add(self._maintenance_info, 0, wx.ALIGN_CENTER_VERTICAL)
        row.AddStretchSpacer(1)
        self._maintenance_panel.SetSizer(row)
        self.GetSizer().Insert(1, self._maintenance_panel, 0, wx.EXPAND)

        self._unchecked_panel = wx.Panel(self)
        urow = wx.BoxSizer(wx.VERTICAL)
        urow.Add(wx.StaticText(self._unchecked_panel, label='Noch nicht geprüfte Melder/Module im Prüfjahr'), 0, wx.ALL, 4)
        self._unchecked_list = wx.ListCtrl(
            self._unchecked_panel,
            style=wx.LC_REPORT | wx.BORDER_SUNKEN,
        )
        for idx, (title, width) in enumerate((('Komponente', 160), ('MG', 55), ('EM', 55), ('Text', 220))):
            self._unchecked_list.InsertColumn(idx, title, width=width)
        urow.Add(self._unchecked_list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
        self._unchecked_panel.SetSizer(urow)
        self.GetSizer().Add(self._unchecked_panel, 0, wx.EXPAND)
        self._unchecked_panel.Hide()

    def _append_tree_columns(self) -> None:
        self._tree.AppendColumn('Komponente', width=210, expander=True)
        self._tree.AppendColumn(
            'Adr', width=60,
            align=wx.ALIGN_CENTER,
            flags=wx.COL_RESIZABLE,
        )
        self._tree.AppendColumn(
            'MG', width=60,
            align=wx.ALIGN_CENTER,
            flags=wx.COL_RESIZABLE,
        )
        self._tree.AppendColumn(
            'EM', width=60,
            align=wx.ALIGN_CENTER,
        )
        self._tree.AppendColumn('Typ', width=120)
        self._tree.AppendColumn('Meldertext', width=180)
        self._tree.AppendColumn('Gruppentext', width=180)
        self._COL_STATUS = None
        self._COL_NAME = 0
        self._COL_ADR = 1
        self._COL_GNR = 2
        self._COL_MNR = 3
        self._COL_TYP = 4
        self._COL_MTEXT = 5
        self._COL_GTEXT = 6
        self._tree_column_titles = {
            self._COL_ADR: 'Adr',
            self._COL_GNR: 'MG',
            self._COL_TYP: 'Typ',
        }

    def _maintenance_status_column_width(self) -> int:
        try:
            return max(18, self._tree.GetCharHeight() + 8)
        except Exception:
            return 22

    def _on_destroy(self, event) -> None:
        if event.GetWindow() is self:
            try:
                self._sync_store.close()
            except Exception:
                pass
        super()._on_destroy(event)

    def _restore_maintenance_session(self) -> None:
        session = self._db.find_maintenance_session()
        if not session:
            return
        self._maintenance_session_id, self._maintenance_mode, self._maintenance_status, _bmz_ids = session
        if self._maintenance_mode in MAINTENANCE_MODES:
            self._mode_choice.SetSelection(MAINTENANCE_MODES.index(self._maintenance_mode))
        self._refresh_maintenance_tree_colours()
        self._refresh_unchecked_detectors()

    def _load_tree(
        self, expanded_ids: Optional[set[int]] = None,
    ) -> None:
        super()._load_tree(expanded_ids)
        self._refresh_maintenance_tree_colours()

    def _on_tree_expand_state_changed(self, event) -> None:
        event.Skip()
        if self._maintenance_session_id is not None:
            wx.CallAfter(self._refresh_maintenance_tree_colours)

    def _on_expand_all(self, event) -> None:
        super()._on_expand_all(event)
        self._refresh_maintenance_tree_colours()

    def _on_expand_default(self, event) -> None:
        super()._on_expand_default(event)
        self._refresh_maintenance_tree_colours()

    def _on_collapse_all(self, event) -> None:
        super()._on_collapse_all(event)
        self._refresh_maintenance_tree_colours()

    def _selected_bmz_scope(self) -> list[int]:
        if self._current_id is not None:
            comp = self._db.get_component(self._current_id)
            if comp and comp[2] == const.KIND_BMZ:
                return [self._current_id]
        return [cid for cid, _parent, kind, _name, _pos in self._db.list_components(const.KIND_BMZ)]

    def _on_maintenance_start_stop(self, _event) -> None:
        _maint_lock_debug(
            f'_on_maintenance_start_stop: enter session_id={self._maintenance_session_id} '
            f'status={self._maintenance_status}'
        )
        if self._maintenance_session_id and self._maintenance_status == 'running':
            self._db.set_maintenance_session_status(self._maintenance_session_id, 'paused')
            self._maintenance_status = 'paused'
        else:
            self._maintenance_mode = MAINTENANCE_MODES[self._mode_choice.GetSelection()]
            self._maintenance_session_id = self._db.start_maintenance_session(
                self._maintenance_mode,
                self._selected_bmz_scope(),
            )
            self._maintenance_status = 'running'
            self._load_tree()
        _maint_lock_debug(
            f'_on_maintenance_start_stop: before refresh session_id={self._maintenance_session_id} '
            f'status={self._maintenance_status}'
        )
        self._refresh_admin_lock_pages()
        self._refresh_unchecked_detectors()
        self._update_maintenance_buttons()
        if self._current_id is not None:
            self._show_form(self._current_id, self._current_kind)

    def _on_maintenance_resume(self, _event) -> None:
        if not self._maintenance_session_id:
            return
        self._db.set_maintenance_session_status(self._maintenance_session_id, 'running')
        self._maintenance_status = 'running'
        self._refresh_admin_lock_pages()
        self._update_maintenance_buttons()

    def _on_maintenance_finish(self, _event) -> None:
        if not self._maintenance_session_id:
            return
        session_id = self._maintenance_session_id
        try:
            self._db.finish_maintenance_session(session_id)
        except ValueError as exc:
            wx.MessageBox(str(exc), 'Wartung/Inspektion', wx.OK | wx.ICON_WARNING, self)
            return
        self._queue_or_upload_finished_checklist(session_id)
        self._maintenance_session_id = None
        self._maintenance_status = 'idle'
        self._maintenance_checkboxes.clear()
        self._load_tree()
        self._refresh_admin_lock_pages()
        self._refresh_unchecked_detectors()
        self._update_maintenance_buttons()
        if self._current_id is not None:
            self._show_form(self._current_id, self._current_kind)

    def _refresh_admin_lock_pages(self) -> None:
        try:
            _wxid = self.GetId()
        except Exception:
            _wxid = '?'
        _maint_lock_debug(
            f'_refresh_admin_lock_pages: enter on {type(self).__name__} '
            f'wxid={_wxid} '
            f'looking for ID_MAINTENANCE_ADMIN_PAGE={ids.ID_MAINTENANCE_ADMIN_PAGE}'
        )
        # Erst direkter Zugriff per ID — robust auch ohne Notebook-Parent.
        try:
            admin_page = self.FindWindowById(ids.ID_MAINTENANCE_ADMIN_PAGE)
        except Exception as exc:
            _maint_lock_debug(f'_refresh_admin_lock_pages: self.FindWindowById failed: {exc!r}')
            admin_page = None
        _maint_lock_debug(
            f'_refresh_admin_lock_pages: self.FindWindowById -> {admin_page!r}'
        )
        if admin_page is None:
            try:
                admin_page = wx.FindWindowById(ids.ID_MAINTENANCE_ADMIN_PAGE)
            except Exception as exc:
                _maint_lock_debug(f'_refresh_admin_lock_pages: wx.FindWindowById failed: {exc!r}')
                admin_page = None
            _maint_lock_debug(
                f'_refresh_admin_lock_pages: wx.FindWindowById -> {admin_page!r}'
            )
        if admin_page is not None and admin_page is not self:
            refresh = getattr(admin_page, '_refresh_admin_lock_state', None)
            _maint_lock_debug(
                f'_refresh_admin_lock_pages: direct refresh callable={callable(refresh)} '
                f'admin_page_type={type(admin_page).__name__}'
            )
            if callable(refresh):
                try:
                    refresh()
                except Exception as exc:
                    _maint_lock_debug(f'_refresh_admin_lock_pages: direct refresh raised: {exc!r}')
        roots = self._admin_lock_refresh_roots()
        seen: set[int] = set()
        refreshed: set[int] = set()
        if admin_page is not None:
            refreshed.add(id(admin_page))

        def visit(window) -> None:
            if window is None:
                return
            ident = id(window)
            if ident in seen:
                return
            seen.add(ident)
            if window is not self and ident not in refreshed:
                refresh = getattr(window, '_refresh_admin_lock_state', None)
                if callable(refresh):
                    refreshed.add(ident)
                    refresh()
            get_page_count = getattr(window, 'GetPageCount', None)
            get_page = getattr(window, 'GetPage', None)
            if callable(get_page_count) and callable(get_page):
                try:
                    for idx in range(get_page_count()):
                        visit(get_page(idx))
                except Exception:
                    pass
            get_children = getattr(window, 'GetChildren', None)
            if callable(get_children):
                try:
                    for child in get_children():
                        visit(child)
                except Exception:
                    pass

        _maint_lock_debug(
            f'_refresh_admin_lock_pages: fallback roots={[type(r).__name__ for r in roots]} '
            f'refreshed_so_far={len(refreshed)}'
        )
        for root in roots:
            visit(root)

    def _admin_lock_refresh_roots(self) -> list[Any]:
        roots: list[Any] = []
        seen: set[int] = set()

        def add(window) -> None:
            if window is None or id(window) in seen:
                return
            seen.add(id(window))
            roots.append(window)

        try:
            current = self.GetParent()
        except Exception:
            current = None
        while current is not None:
            add(current)
            get_parent = getattr(current, 'GetParent', None)
            if not callable(get_parent):
                break
            try:
                current = get_parent()
            except Exception:
                break
        try:
            add(wx.GetTopLevelParent(self))
        except Exception:
            pass
        try:
            app = wx.GetApp()
            if app is not None:
                get_top_window = getattr(app, 'GetTopWindow', None)
                if callable(get_top_window):
                    add(get_top_window())
        except Exception:
            pass
        return roots

    def _update_maintenance_buttons(self) -> None:
        running = self._maintenance_session_id is not None and self._maintenance_status == 'running'
        paused = self._maintenance_session_id is not None and self._maintenance_status == 'paused'
        self._mode_choice.Enable(self._maintenance_session_id is None)
        self._btn_maintenance_resume.Enable(paused)
        self._btn_maintenance_finish.Enable(self._maintenance_session_id is not None)
        label = 'Aktiv' if running else 'Pausiert' if paused else 'Kein aktiver Modus'
        if self._maintenance_session_id is not None:
            label = f'{label}: {self._maintenance_mode.title()} #{self._maintenance_session_id}'
        self._maintenance_info.SetLabel(label)
        self._update_sync_pending_ui()
        try:
            self._maintenance_panel.Layout()
        except Exception:
            pass

    def _status_bar(self):
        top = wx.GetTopLevelParent(self)
        get_status_bar = getattr(top, 'GetStatusBar', None)
        if callable(get_status_bar):
            try:
                return get_status_bar()
            except Exception:
                return None
        return None

    def _set_sync_status_text(self, text: str) -> None:
        bar = self._status_bar()
        if bar is None:
            return
        try:
            bar.SetStatusText(text, 0)
        except Exception:
            pass

    def _update_sync_pending_ui(self) -> None:
        store = getattr(self, '_sync_store', None)
        try:
            count = store.pending_count() if store is not None else 0
        except Exception:
            count = 0
        has_pending = count > 0
        btn = getattr(self, '_btn_upload_pending', None)
        if btn is not None:
            btn.Show(has_pending)
            btn.SetLabel(f'{count} Checkliste(n) senden' if has_pending else 'Checklisten senden')
        info = getattr(self, '_login_info', None)
        if info is not None and has_pending:
            info.SetLabel(f'{count} Checkliste(n) bereit zum Senden.')
        self._set_sync_status_text(f'{count} Checkliste(n) bereit zum Senden.' if has_pending else '')
        try:
            self.Layout()
        except Exception:
            pass

    def _on_sync_login(self, _event) -> None:
        user = self._login_user.GetValue().strip()
        password = self._login_password.GetValue()
        try:
            ok = self._sync_client.login(user, password)
        except ConnectionError as exc:
            self._sync_logged_in = False
            self._login_info.SetLabel(str(exc))
            self._update_sync_pending_ui()
            return
        self._sync_logged_in = bool(ok)
        if ok:
            self._login_panel.Hide()
            self._login_info.SetLabel('Server-Login erfolgreich.')
        else:
            self._login_info.SetLabel('Server-Login fehlgeschlagen.')
        self._update_sync_pending_ui()

    def _queue_or_upload_finished_checklist(self, session_id: int) -> None:
        payload = self._db.build_maintenance_checklist_payload(session_id)
        if getattr(self._sync_client, 'online', False) and self._sync_logged_in:
            try:
                self._sync_client.upload_checklist(payload)
                self._update_sync_pending_ui()
                return
            except ConnectionError:
                pass
        self._sync_store.enqueue(payload)
        self._update_sync_pending_ui()

    def _on_upload_pending_checklists(self, _event) -> None:
        if not self._sync_logged_in:
            wx.MessageBox(
                'Bitte zuerst am Wartungsserver anmelden. Der Server ist aktuell noch nicht konfiguriert.',
                'Checklisten senden',
                wx.OK | wx.ICON_INFORMATION,
                self,
            )
            self._update_sync_pending_ui()
            return
        for queue_id, _created_at, payload, _last_error in self._sync_store.list_pending():
            try:
                self._sync_client.upload_checklist(payload)
            except Exception as exc:
                self._sync_store.mark_failed(queue_id, str(exc))
                break
            self._sync_store.mark_sent(queue_id)
        self._update_sync_pending_ui()

    def on_new_entry(self, event) -> None:
        event.Skip()
        items = getattr(event, 'item', None)
        _maint_auto_debug(f'EVT_NEW_ENTRY empfangen: item={items!r}')
        changed = self.apply_maintenance_auto_rules_for_entries(items)
        _maint_auto_debug(f'EVT_NEW_ENTRY verarbeitet: changed={changed}')
        if not changed:
            return
        self._refresh_maintenance_tree_colours()
        self._refresh_unchecked_detectors()
        if self._current_id is not None:
            self._show_form(self._current_id, self._current_kind)

    def apply_maintenance_auto_rules_for_entries(self, items) -> int:
        if self._maintenance_session_id is None or self._maintenance_status != 'running':
            _maint_auto_debug(
                'Auto-Regeln übersprungen: keine laufende Wartung/Inspektion '
                f'(session_id={self._maintenance_session_id!r}, status={self._maintenance_status!r})'
            )
            return 0
        if isinstance(items, dict):
            entries = [items]
        elif isinstance(items, list):
            entries = [item for item in items if isinstance(item, dict)]
        else:
            _maint_auto_debug(f'Auto-Regeln übersprungen: item ist kein dict/list[dict] ({type(items).__name__})')
            return 0
        _maint_auto_debug(f'Auto-Regeln prüfen: entries={len(entries)}')
        changed = 0
        for entry in entries:
            changed += self._apply_maintenance_auto_rules_for_entry(entry)
        return changed

    def _apply_maintenance_auto_rules_for_entry(self, entry: dict[str, Any]) -> int:
        changed = 0
        device_key = self._maintenance_entry_device(entry)
        entry_event = self._maintenance_entry_event_text(entry, device_key)
        component_ids = set(self._maintenance_matching_component_ids(entry))
        _maint_auto_debug(
            'Logeintrag analysiert: '
            f'device={device_key!r}, event_text={entry_event!r}, component_ids={sorted(component_ids)!r}, entry={entry!r}'
        )
        if not component_ids:
            _maint_auto_debug('Keine passende Komponente gefunden (Gruppen-/Meldernummer prüfen).')
            return 0
        for component_id in component_ids:
            comp = self._db.get_component(component_id)
            if not comp:
                _maint_auto_debug(f'Komponente nicht gefunden: component_id={component_id}')
                continue
            _cid, _parent_id, kind, _name, _position = comp
            for key, _dtype, _value, _choices, _pos in self._db.get_props(component_id):
                rule = self._db.get_maintenance_rule(kind, key, self._maintenance_mode)
                if not rule or rule[0] == 'hidden':
                    _maint_auto_debug(
                        'Feld übersprungen: keine aktive Wartungsregel '
                        f'(component_id={component_id}, kind={kind!r}, key={key!r}, rule={rule!r})'
                    )
                    continue
                auto_rules = self._db.list_maintenance_auto_rules(kind, key, self._maintenance_mode)
                if not auto_rules:
                    _maint_auto_debug(
                        'Feld übersprungen: keine Auto-Regeln '
                        f'(component_id={component_id}, kind={kind!r}, key={key!r}, mode={self._maintenance_mode!r})'
                    )
                    continue
                for rule_id, rule_device, event_pattern, action, source_column, enabled, _position in auto_rules:
                    _maint_auto_debug(
                        'Auto-Regel prüfen: '
                        f'rule_id={rule_id}, component_id={component_id}, kind={kind!r}, key={key!r}, '
                        f'rule_device={rule_device!r}, event_pattern={event_pattern!r}, action={action!r}, '
                        f'source_column={source_column!r}, enabled={enabled!r}'
                    )
                    if not enabled:
                        _maint_auto_debug(f'Auto-Regel abgelehnt: deaktiviert (rule_id={rule_id})')
                        continue
                    if not self._maintenance_device_matches(device_key, rule_device):
                        _maint_auto_debug(
                            'Auto-Regel abgelehnt: Device passt nicht '
                            f'(rule_id={rule_id}, entry_device={device_key!r}, rule_device={rule_device!r})'
                        )
                        continue
                    if not self._maintenance_event_matches(entry_event, event_pattern):
                        _maint_auto_debug(
                            'Auto-Regel abgelehnt: Ereignis-Muster passt nicht '
                            f'(rule_id={rule_id}, entry_event={entry_event!r}, event_pattern={event_pattern!r})'
                        )
                        continue
                    value = self._maintenance_auto_rule_value(entry, action, source_column)
                    if action == 'check':
                        value = self._db.get_prop_value(component_id, key)
                    if value is None:
                        _maint_auto_debug(
                            'Auto-Regel abgelehnt: kein Wert ermittelbar '
                            f'(rule_id={rule_id}, action={action!r}, source_column={source_column!r})'
                        )
                        continue
                    _maint_auto_debug(
                        'Auto-Regel trifft: '
                        f'rule_id={rule_id}, component_id={component_id}, kind={kind!r}, key={key!r}, value={value!r}'
                    )
                    self._db.set_prop(component_id, key, value)
                    self._db.set_maintenance_field_state(
                        self._maintenance_session_id,
                        component_id,
                        key,
                        value,
                        True,
                    )
                    changed += 1
                    break
        return changed

    def _maintenance_entry_device(self, entry: dict[str, Any]) -> str:
        for key in ('device', 'geraet', 'gerät', 'device_key'):
            value = entry.get(key)
            if value:
                return str(value)
        fallback = getattr(self, '_maintenance_current_device', '')
        if fallback:
            return str(fallback)
        try:
            top = self.GetTopLevelParent()
        except Exception:
            top = None
        devices = getattr(top, 'devices', None)
        if devices:
            try:
                module_name = devices.get_module_name()
            except Exception:
                module_name = ''
            if module_name:
                return str(module_name)
        return ''

    @staticmethod
    def _maintenance_entry_event_text(entry: dict[str, Any], device: str = '') -> str:
        parts: list[str] = []
        for key in ('event', 'ereignis', 'Ereignis', 'meldung', 'Meldung', 'Meldungsart', 'typ', 'Typ'):
            value = entry.get(key)
            if value is not None:
                parts.append(str(value))
        if parts:
            raw_text = ' '.join(parts)
        else:
            raw_text = ' '.join(str(value) for value in entry.values() if value is not None)
        translated = MaintenancePage._maintenance_translated_event_text(raw_text, device)
        if translated and translated != raw_text:
            return f'{translated} {raw_text}'
        return raw_text

    @staticmethod
    def _maintenance_translated_event_text(raw_text: str, device: str) -> str:
        device = MaintenancePage._maintenance_normalize_device_key(device)
        if not device or device == '*':
            return ''
        try:
            module = importlib.import_module(f'atl.devices.{device}')
        except Exception:
            return ''
        events = getattr(module, 'DEVICE_EVENTS', None)
        if not isinstance(events, dict):
            return ''
        text = str(raw_text or '').strip()
        if not text:
            return ''
        lookup = text.casefold()
        for raw_event, value in events.items():
            raw_event_text = str(raw_event or '').strip()
            if not raw_event_text or raw_event_text.casefold() not in lookup:
                continue
            label = value[0] if isinstance(value, (list, tuple)) and value else value
            return str(label or '').strip()
        return ''

    @staticmethod
    def _maintenance_device_matches(entry_device: str, rule_device: str) -> bool:
        rule = MaintenancePage._maintenance_normalize_device_key(rule_device).casefold()
        if not rule or rule == '*':
            return True
        return rule == MaintenancePage._maintenance_normalize_device_key(entry_device).casefold()

    @staticmethod
    def _maintenance_normalize_device_key(device: str) -> str:
        text = str(device or '').strip()
        if not text or text == '*':
            return text
        text = text.replace('\\', '.')
        if text.startswith('atl.devices.'):
            text = text.rsplit('.', 1)[-1]
        return text

    @staticmethod
    def _maintenance_event_matches(entry_event: str, event_pattern: str) -> bool:
        pattern = (event_pattern or '').strip()
        if not pattern:
            return False
        if pattern == '*':
            return True
        return pattern.lower() in (entry_event or '').lower()

    @staticmethod
    def _maintenance_auto_rule_value(entry: dict[str, Any], action: str, source_column: str) -> Optional[str]:
        if action == 'check':
            return None
        if action == 'copy_event_value':
            value = MaintenancePage._maintenance_entry_value(entry, source_column)
            return '' if value is None else str(value)
        return wx.DateTime.Today().FormatISODate()

    @staticmethod
    def _maintenance_entry_value(entry: dict[str, Any], source_column: str):
        if source_column in entry:
            return entry.get(source_column)
        wanted = str(source_column or '').strip().lower()
        if not wanted:
            return None
        for key, value in entry.items():
            if str(key).strip().lower() == wanted:
                return value
        return None

    def _maintenance_matching_component_ids(self, entry: dict[str, Any]) -> list[int]:
        group_value = self._maintenance_entry_number(entry, ('mg', 'gruppe', 'Gruppe', 'gruppen_nr', 'gruppennummer'))
        detector_value = self._maintenance_entry_number(entry, ('em', 'melder', 'Melder', 'melder_nr', 'meldernummer'))
        if group_value is None:
            return []
        result: list[int] = []
        for cid, _parent_id, kind, _name, _pos in self._db.list_components():
            if kind not in (const.KIND_MELDER, const.KIND_MODUL, const.KIND_EINGANG, const.KIND_AUSGANG):
                continue
            comp_group = self._maintenance_component_number(cid, const.KEY_GRUPPENNUMMER)
            if comp_group != group_value:
                continue
            if detector_value is not None:
                comp_detector = self._maintenance_component_number(cid, const.KEY_MELDERNUMMER)
                if comp_detector != detector_value:
                    continue
            result.append(cid)
        return result

    @staticmethod
    def _maintenance_entry_number(entry: dict[str, Any], keys: tuple[str, ...]) -> Optional[str]:
        for key in keys:
            value = entry.get(key)
            norm = MaintenancePage._maintenance_normalize_number(value)
            if norm is not None:
                return norm
        return None

    def _maintenance_component_number(self, component_id: int, key: str) -> Optional[str]:
        return self._maintenance_normalize_number(self._db.get_prop_value(component_id, key))

    @staticmethod
    def _maintenance_normalize_number(value) -> Optional[str]:
        if value is None:
            return None
        text = str(value).strip()
        if not text or text == '—':
            return None
        try:
            return str(int(text))
        except ValueError:
            return text

    def _rule_for(self, kind: str, key: str) -> Optional[tuple[str, Optional[str], Optional[str]]]:
        if self._maintenance_session_id is None:
            return None
        return self._db.get_maintenance_rule(kind, key, self._maintenance_mode)

    def _visible_maintenance_props(
        self,
        _component_id: int,
        kind: str,
        props: list[tuple[str, str, str, Optional[str], int]],
    ) -> list[tuple[str, str, str, Optional[str], int]]:
        return [
            prop
            for prop in props
            if (self._rule_for(kind, prop[0]) or ('', None, None))[0] != 'hidden'
        ]

    def _visible_form_props(
        self,
        component_id: int,
        kind: str,
        props: list[tuple[str, str, str, Optional[str], int]],
    ) -> list[tuple[str, str, str, Optional[str], int]]:
        return self._visible_maintenance_props(component_id, kind, props)

    def _add_field_prefix(
        self,
        grid: wx.FlexGridSizer,
        component_id: int,
        kind: str,
        key: str,
    ) -> None:
        rule = self._rule_for(kind, key)
        if not rule or rule[0] != 'required':
            grid.Add((1, 1), 0)
            return
        state = self._db.get_maintenance_field_state(self._maintenance_session_id, component_id, key)
        cb = wx.CheckBox(self._form_panel)
        cb.SetToolTip('Pflichtfeld erledigt')
        cb.SetValue(bool(state and state[2]))
        cb.Enable(self._maintenance_status == 'running')
        cb.Bind(
            wx.EVT_CHECKBOX,
            lambda _e, cid=component_id, k=key, c=cb: self._on_required_checkbox(cid, k, c),
        )
        self._maintenance_checkboxes[(component_id, key)] = cb
        grid.Add(cb, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 4)

    def _apply_field_rule(
        self,
        ctrl: wx.Window,
        component_id: int,
        kind: str,
        key: str,
    ) -> None:
        rule = self._rule_for(kind, key)
        if not rule:
            return
        requirement, _auto_device, auto_event = rule
        state = self._db.get_maintenance_field_state(self._maintenance_session_id, component_id, key)
        if state:
            previous, _current, _checked = state
            ctrl.SetToolTip(f'voriger Wert: {previous or ""}')
        if requirement == 'readonly' or self._maintenance_status != 'running':
            ctrl.Enable(False)
        elif auto_event:
            ctrl.SetToolTip((ctrl.GetToolTipText() + '\n' if ctrl.GetToolTipText() else '') + f'Auto-Abhaken: {auto_event}')

    def _on_required_checkbox(self, component_id: int, key: str, cb: wx.CheckBox) -> None:
        if self._maintenance_session_id is None:
            return
        ctrl, dtype = self._editors.get(key, (None, ''))
        value = self._read_editor(ctrl, dtype) if ctrl is not None else self._db.get_prop_value(component_id, key)
        self._db.set_maintenance_field_state(
            self._maintenance_session_id,
            component_id,
            key,
            value,
            cb.GetValue(),
        )
        self._refresh_tree_row(component_id, self._db.get_component(component_id)[2])
        self._refresh_unchecked_detectors()

    def _on_editor_changed(self, key: str) -> None:
        super()._on_editor_changed(key)
        if self._maintenance_session_id is None or self._current_id is None or self._current_kind is None:
            return
        rule = self._rule_for(self._current_kind, key)
        if not rule:
            return
        ctrl, dtype = self._editors.get(key, (None, ''))
        if ctrl is None:
            return
        value = self._read_editor(ctrl, dtype)
        state = self._db.get_maintenance_field_state(self._maintenance_session_id, self._current_id, key)
        checked = bool(state and state[2])
        if rule[0] == 'required' and state:
            checked = (value or '') != (state[0] or '')
            cb = self._maintenance_checkboxes.get((self._current_id, key))
            if cb is not None:
                cb.SetValue(checked)
        self._db.set_maintenance_field_state(
            self._maintenance_session_id,
            self._current_id,
            key,
            value,
            checked,
        )
        self._refresh_tree_row(self._current_id, self._current_kind)
        self._refresh_unchecked_detectors()

    def _set_row_columns(self, item, component_id: int, kind: str, name: str) -> None:
        super()._set_row_columns(item, component_id, kind, name)
        if self._maintenance_session_id is None:
            return
        status = self._maintenance_item_status(item)
        self._apply_maintenance_item_colour(item, status)

    def _refresh_tree_row(self, component_id: int, kind: str) -> None:
        super()._refresh_tree_row(component_id, kind)
        item = self._find_tree_item(self._tree.GetRootItem(), component_id)
        if self._item_ok(item):
            self._refresh_maintenance_item_and_parents(item)

    def _maintenance_component_status(self, component_id: int) -> str:
        required, checked, has_any_rule = self._db.maintenance_component_progress(
            self._maintenance_session_id,
            component_id,
            self._maintenance_mode,
        )
        if not has_any_rule:
            return 'no_rules'
        elif required == 0:
            optional_total, optional_checked = self._maintenance_optional_progress(component_id)
            if optional_total and optional_checked:
                return 'complete'
            return 'optional_only'
        elif checked == 0:
            return 'missing'
        elif checked < required:
            return 'partial'
        return 'complete'

    def _maintenance_optional_progress(self, component_id: int) -> tuple[int, int]:
        comp = self._db.get_component(component_id)
        if not comp:
            return 0, 0
        total = 0
        checked = 0
        for key, _dtype, _value, _choices, _pos in self._db.get_props(component_id):
            rule = self._db.get_maintenance_rule(comp[2], key, self._maintenance_mode)
            if not rule or rule[0] != 'optional':
                continue
            total += 1
            state = self._db.get_maintenance_field_state(self._maintenance_session_id, component_id, key)
            if state and state[2]:
                checked += 1
        return total, checked

    @staticmethod
    def _higher_maintenance_status(current: str, candidate: str) -> str:
        if (_MAINTENANCE_TREE_STATUS_PRIORITY.get(candidate, 0)
                > _MAINTENANCE_TREE_STATUS_PRIORITY.get(current, 0)):
            return candidate
        return current

    def _maintenance_item_status(self, item, include_descendants: bool = False) -> str:
        data = self._tree.GetItemData(item) if self._item_ok(item) else None
        if data:
            status = self._maintenance_component_status(data[0])
        else:
            status = 'no_rules'
        inherit_children = include_descendants
        if not inherit_children and self._has_children(item):
            try:
                inherit_children = not self._tree.IsExpanded(item)
            except Exception:
                inherit_children = True
        if inherit_children:
            for child in self._iter_children(item):
                status = self._higher_maintenance_status(
                    status,
                    self._maintenance_item_status(child, include_descendants=True),
                )
        return status

    def _apply_maintenance_item_colour(self, item, status: str) -> None:
        self._tree.SetItemBackgroundColour(item, _MAINTENANCE_TREE_COLOURS[status])
        self._tree.SetItemTextColour(item, _MAINTENANCE_TREE_TEXT)
        col_status = getattr(self, '_COL_STATUS', None)
        if col_status is not None:
            self._tree.SetItemBitmap(
                item,
                col_status,
                self._maintenance_status_bitmap_for_item(item, status),
            )

    def _maintenance_status_bitmap_for_item(self, item, inherited_status: str) -> wx.Bitmap:
        data = self._tree.GetItemData(item) if self._item_ok(item) else None
        own_status = self._maintenance_component_status(data[0]) if data else inherited_status
        return self._maintenance_status_bitmap(own_status, inherited_status)

    def _maintenance_status_bitmap(self, own_status: str, inherited_status: str) -> wx.Bitmap:
        key = (own_status, inherited_status)
        bitmap = self._maintenance_status_bitmaps.get(key)
        if bitmap is not None and bitmap.IsOk():
            return bitmap
        size = self._maintenance_status_column_width()
        bitmap = wx.Bitmap(size, size)
        dc = wx.MemoryDC(bitmap)
        try:
            left = _MAINTENANCE_TREE_COLOURS.get(own_status, _MAINTENANCE_TREE_COLOURS['no_rules'])
            right = _MAINTENANCE_TREE_COLOURS.get(inherited_status, left)
            dc.SetPen(wx.Pen(wx.Colour(160, 160, 160)))
            dc.SetBrush(wx.Brush(left))
            dc.DrawRectangle(1, 1, size // 2, size - 2)
            dc.SetBrush(wx.Brush(right))
            dc.DrawRectangle(size // 2, 1, size - (size // 2) - 1, size - 2)
            dc.SetBrush(wx.TRANSPARENT_BRUSH)
            dc.DrawRectangle(0, 0, size, size)
        finally:
            dc.SelectObject(wx.NullBitmap)
        self._maintenance_status_bitmaps[key] = bitmap
        return bitmap

    def _refresh_maintenance_tree_colours(self) -> None:
        if self._maintenance_session_id is None:
            self._clear_maintenance_status_bitmaps()
            return
        root = self._tree.GetRootItem()
        if not self._item_ok(root):
            return
        for child in self._iter_children(root):
            self._refresh_maintenance_item_colour_recursive(child)

    def _clear_maintenance_status_bitmaps(self) -> None:
        root = self._tree.GetRootItem()
        if not self._item_ok(root):
            return
        for child in self._iter_children(root):
            self._clear_maintenance_status_bitmap_recursive(child)

    def _clear_maintenance_status_bitmap_recursive(self, item) -> None:
        col_status = getattr(self, '_COL_STATUS', None)
        if col_status is not None:
            self._tree.SetItemBitmap(item, col_status, wx.NullBitmap)
        for child in self._iter_children(item):
            self._clear_maintenance_status_bitmap_recursive(child)

    def _refresh_maintenance_item_colour_recursive(self, item) -> None:
        for child in self._iter_children(item):
            self._refresh_maintenance_item_colour_recursive(child)
        data = self._tree.GetItemData(item) if self._item_ok(item) else None
        if data:
            self._apply_maintenance_item_colour(item, self._maintenance_item_status(item))

    def _refresh_maintenance_item_and_parents(self, item) -> None:
        if self._maintenance_session_id is None:
            return
        current = item
        while self._item_ok(current):
            data = self._tree.GetItemData(current)
            if data:
                self._apply_maintenance_item_colour(
                    current,
                    self._maintenance_item_status(current),
                )
            current = getattr(current, 'parent', None)

    def _refresh_unchecked_detectors(self) -> None:
        if not hasattr(self, '_unchecked_list'):
            return
        self._unchecked_list.DeleteAllItems()
        show = self._maintenance_session_id is not None and self._maintenance_mode == const.MODE_WARTUNG
        self._unchecked_panel.Show(show)
        if show:
            for row_idx, (_cid, name, gnr, mnr, text) in enumerate(
                    self._db.list_unchecked_detectors(self._maintenance_session_id)):
                idx = self._unchecked_list.InsertItem(row_idx, name or '')
                self._unchecked_list.SetItem(idx, 1, gnr or '')
                self._unchecked_list.SetItem(idx, 2, mnr or '')
                self._unchecked_list.SetItem(idx, 3, text or '')
        try:
            self.Layout()
        except Exception:
            pass


class MaintenanceAdminPage(wx.Panel):
    """Admin-Seite für Wartungs-/Inspektions-Feldregeln."""

    def __init__(self, parent: wx.Window):
        super().__init__(parent, id=ids.ID_MAINTENANCE_ADMIN_PAGE, name='MaintenanceAdminPage')
        self._db_path = init_sample_database()
        self._db = ComponentsDB(self._db_path, autocommit=True)
        self._maintenance_admin_locked = False
        self._rule_editor_open_pending = False
        self._build_ui()
        self._load_rules()
        self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)

    def _build_ui(self) -> None:
        top = wx.BoxSizer(wx.HORIZONTAL)
        # 'group' ist ein reiner Container-Knoten (Gruppe) ohne eigene Felder
        # und wird in der Admin-Komponentenauswahl ausgeblendet.
        self._kind_keys = [k for k in FIELD_SCHEMA.keys() if k != const.KIND_GROUP]
        self._kind_choice = wx.Choice(self, choices=[KIND_LABEL.get(k, k) for k in self._kind_keys])
        self._kind_choice.SetSelection(0)
        self._kind_choice.Bind(wx.EVT_CHOICE, lambda _e: self._load_rules())
        self._btn_auto_rules = wx.Button(self, label='Auto-Regeln bearbeiten...')
        self._btn_auto_rules.Bind(wx.EVT_BUTTON, self._on_edit_auto_rules)
        top.Add(wx.StaticText(self, label='Komponente:'), 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 6)
        top.Add(self._kind_choice, 0, wx.ALL, 6)
        top.AddStretchSpacer(1)
        top.Add(self._btn_auto_rules, 0, wx.ALIGN_CENTER_VERTICAL | wx.ALL, 6)

        self._lock_notice = wx.StaticText(self, label='')
        self._lock_notice.SetForegroundColour(wx.Colour(150, 80, 0))
        self._lock_notice.Hide()

        self._grid = wx.grid.Grid(self)
        self._grid.CreateGrid(0, 5)
        for idx, title in enumerate(('Feld', 'Modus', 'Regel', 'Auto-Regeln', 'Label')):
            self._grid.SetColLabelValue(idx, title)
        self._grid.Bind(wx.grid.EVT_GRID_CELL_CHANGED, self._on_grid_changed)
        self._grid.Bind(wx.grid.EVT_GRID_CELL_LEFT_CLICK, self._on_grid_cell_left_click)
        self._grid.Bind(wx.grid.EVT_GRID_SELECT_CELL, self._on_grid_select_cell)
        self._grid.Bind(wx.grid.EVT_GRID_CELL_LEFT_DCLICK, self._on_grid_double_click)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(top, 0, wx.EXPAND)
        sizer.Add(self._lock_notice, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)
        sizer.Add(self._grid, 1, wx.EXPAND | wx.ALL, 6)
        self.SetSizer(sizer)

    def _current_kind(self) -> str:
        return self._kind_keys[self._kind_choice.GetSelection()]

    def _active_maintenance_session(self) -> Optional[tuple[int, str, str, list[int]]]:
        return self._db.find_maintenance_session(('running', 'paused'))

    def _is_database_locked_error(self, exc: Exception) -> bool:
        return isinstance(exc, sqlite3.OperationalError) and 'database is locked' in str(exc).lower()

    def _maintenance_admin_lock_message(self, session: tuple[int, str, str, list[int]]) -> str:
        _session_id, mode, status, _bmz_ids = session
        mode_label = 'Wartung' if mode == const.MODE_WARTUNG else 'Inspektion'
        status_label = 'aktiv' if status == 'running' else 'pausiert'
        return (
            f'Die Regelbearbeitung ist gesperrt, solange eine {mode_label} {status_label} ist. '
            'Bitte die Wartungs-/Inspektionssitzung zuerst beenden.'
        )

    def _refresh_admin_lock_state(self) -> bool:
        try:
            _wxid = self.GetId()
        except Exception:
            _wxid = '?'
        _maint_lock_debug(
            f'MaintenanceAdminPage._refresh_admin_lock_state: enter '
            f'wxid={_wxid} db_path={getattr(self, "_db_path", "?")}'
        )
        try:
            session = self._active_maintenance_session()
        except sqlite3.OperationalError as exc:
            if not self._is_database_locked_error(exc):
                raise
            self._apply_admin_lock_state(
                True,
                'Die Regelbearbeitung ist gesperrt, weil die Komponenten-Datenbank aktuell '
                'von einer Wartungs-/Inspektionssitzung verwendet wird.',
            )
            return True
        locked = session is not None
        _maint_lock_debug(
            f'MaintenanceAdminPage._refresh_admin_lock_state: session={session!r} locked={locked}'
        )
        self._apply_admin_lock_state(
            locked,
            self._maintenance_admin_lock_message(session) if session else '',
        )
        return locked

    def _apply_admin_lock_state(self, locked: bool, message: str = '') -> None:
        self._maintenance_admin_locked = locked
        _maint_lock_debug(
            f'MaintenanceAdminPage._apply_admin_lock_state: locked={locked} '
            f'msg={message!r}'
        )
        if hasattr(self, '_lock_notice'):
            self._lock_notice.SetLabel(message)
            self._lock_notice.Show(locked)
        for name in ('_kind_choice', '_btn_auto_rules', '_grid'):
            ctrl = getattr(self, name, None)
            _maint_lock_debug(
                f'  apply: {name} present={ctrl is not None} enabling={not locked}'
            )
            if ctrl is not None:
                ctrl.Enable(not locked)
        self._set_admin_grid_locked(locked)
        try:
            self.Layout()
        except Exception:
            pass

    def _set_admin_grid_locked(self, locked: bool) -> None:
        grid = getattr(self, '_grid', None)
        if grid is None or not hasattr(grid, 'GetNumberRows') or not hasattr(grid, 'SetReadOnly'):
            return
        for row in range(grid.GetNumberRows()):
            grid.SetReadOnly(row, 2, locked)

    def _handle_admin_database_lock(self, exc: sqlite3.OperationalError) -> bool:
        if not self._is_database_locked_error(exc):
            return False
        try:
            self._db.rollback()
        except Exception:
            pass
        self._apply_admin_lock_state(
            True,
            'Die Regeländerung wurde nicht gespeichert, weil die Komponenten-Datenbank aktuell '
            'durch eine aktive Wartungs-/Inspektionssitzung gesperrt ist. Bitte die Sitzung zuerst beenden.',
        )
        return True

    def _load_rules(self) -> None:
        kind = self._current_kind()
        rows = []
        for key, label, _dtype, _choices in FIELD_SCHEMA.get(kind, []):
            for mode in MAINTENANCE_MODES:
                rule = self._db.get_maintenance_rule(kind, key, mode)
                requirement, _auto_device, _auto_event = rule or ('readonly', None, None)
                rows.append((key, mode, requirement, self._auto_rule_summary(kind, key, mode), label))
        if self._grid.GetNumberRows():
            self._grid.DeleteRows(0, self._grid.GetNumberRows())
        if rows:
            self._grid.AppendRows(len(rows))
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                self._grid.SetCellValue(r, c, str(value))
            self._grid.SetReadOnly(r, 0, True)
            self._grid.SetReadOnly(r, 1, True)
            self._grid.SetReadOnly(r, 3, True)
            self._grid.SetReadOnly(r, 4, True)
            self._grid.SetCellEditor(r, 2, wx.grid.GridCellChoiceEditor(list(MAINTENANCE_REQUIREMENTS), False))
        self._grid.AutoSizeColumns(False)
        self._refresh_admin_lock_state()

    def _auto_rule_summary(self, kind: str, key: str, mode: str) -> str:
        rules = self._db.list_maintenance_auto_rules(kind, key, mode)
        active = [rule for rule in rules if rule[5]]
        if not rules:
            return 'keine'
        if len(active) == 1 and len(rules) == 1:
            return f'1 Regel: {rules[0][1]}'
        if len(active) != len(rules):
            return f'{len(active)} aktiv / {len(rules)} Regeln'
        return f'{len(rules)} Regeln'

    def _on_grid_changed(self, event) -> None:
        if self._refresh_admin_lock_state():
            return
        row = event.GetRow()
        kind = self._current_kind()
        key = self._grid.GetCellValue(row, 0)
        mode = self._grid.GetCellValue(row, 1)
        requirement = self._grid.GetCellValue(row, 2)
        if requirement not in MAINTENANCE_REQUIREMENTS:
            requirement = 'readonly'
            self._grid.SetCellValue(row, 2, requirement)
        try:
            self._db.set_maintenance_rule(
                kind,
                key,
                mode,
                requirement,
            )
        except sqlite3.OperationalError as exc:
            if self._handle_admin_database_lock(exc):
                return
            raise

    def _on_grid_cell_left_click(self, event) -> None:
        row = event.GetRow()
        col = event.GetCol()
        self._queue_rule_cell_editor(row, col)
        event.Skip()

    def _on_grid_select_cell(self, event) -> None:
        row = event.GetRow()
        col = event.GetCol()
        self._queue_rule_cell_editor(row, col)
        event.Skip()

    def _queue_rule_cell_editor(self, row: int, col: int) -> None:
        if col == 2 and not self._maintenance_admin_locked and not self._rule_editor_open_pending:
            self._rule_editor_open_pending = True
            wx.CallAfter(self._show_rule_cell_editor, row, col)

    def _show_rule_cell_editor(self, row: int, col: int) -> None:
        self._rule_editor_open_pending = False
        if col != 2 or self._maintenance_admin_locked:
            return
        if not (0 <= row < self._grid.GetNumberRows()):
            return
        if hasattr(self._grid, 'IsReadOnly') and self._grid.IsReadOnly(row, col):
            return
        self._grid.MakeCellVisible(row, col)
        self._grid.SetFocus()
        if hasattr(self._grid, 'GetGridCursorRow') and hasattr(self._grid, 'GetGridCursorCol'):
            if (self._grid.GetGridCursorRow(), self._grid.GetGridCursorCol()) != (row, col):
                self._grid.SetGridCursor(row, col)
        if hasattr(self._grid, 'EnableCellEditControl'):
            self._grid.EnableCellEditControl(True)
        else:
            self._grid.ShowCellEditControl()

    def _selected_rule_row(self) -> Optional[int]:
        row = self._grid.GetGridCursorRow()
        if 0 <= row < self._grid.GetNumberRows():
            return row
        selected = self._grid.GetSelectedRows()
        if selected:
            return selected[0]
        return None

    def _on_grid_double_click(self, event) -> None:
        if event.GetCol() == 3:
            self._edit_auto_rules_for_row(event.GetRow())
        else:
            event.Skip()

    def _on_edit_auto_rules(self, _event) -> None:
        if self._refresh_admin_lock_state():
            return
        row = self._selected_rule_row()
        if row is None:
            wx.MessageBox('Bitte zuerst eine Regelzeile auswählen.', 'Auto-Regeln', wx.OK | wx.ICON_INFORMATION, self)
            return
        self._edit_auto_rules_for_row(row)

    def _edit_auto_rules_for_row(self, row: int) -> None:
        if self._refresh_admin_lock_state():
            return
        kind = self._current_kind()
        key = self._grid.GetCellValue(row, 0)
        mode = self._grid.GetCellValue(row, 1)
        rules = self._db.list_maintenance_auto_rules(kind, key, mode)
        dlg = _MaintenanceAutoRulesDialog(
            self,
            KIND_LABEL.get(kind, kind),
            _label_for(kind, key),
            mode,
            rules,
        )
        try:
            if dlg.ShowModal() != wx.ID_OK:
                return
            try:
                self._db.set_maintenance_auto_rules(kind, key, mode, dlg.get_rules())
                self._grid.SetCellValue(row, 3, self._auto_rule_summary(kind, key, mode))
            except sqlite3.OperationalError as exc:
                if self._handle_admin_database_lock(exc):
                    return
                raise
        finally:
            dlg.Destroy()

    def _on_destroy(self, event) -> None:
        event.Skip()
        if event.GetWindow() is not self:
            return
        try:
            self._db.close()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class _MaintenanceAutoRulesDialog(wx.Dialog):
    """Dialog zum Pflegen mehrerer Auto-Abhak-Regeln fuer ein Feld."""

    def __init__(
        self,
        parent: wx.Window,
        kind_label: str,
        field_label: str,
        mode: str,
        rules: list[tuple[int, str, str, str, str, bool, int]],
    ):
        super().__init__(
            parent,
            title='Auto-Abhak-Regeln bearbeiten',
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        self._device_choices = self._known_devices(rules)
        self._actions = list(MAINTENANCE_AUTO_ACTIONS)

        intro = wx.StaticText(
            self,
            label=(
                f'{kind_label} / {field_label} / {mode}\n'
                'Je Zeile kann ein Device mit eigenem Ereignis-Muster hinterlegt werden.'
            ),
        )

        self._grid = wx.grid.Grid(self)
        self._grid.CreateGrid(len(rules), 5)
        for idx, title in enumerate(('Aktiv', 'Device', 'Ereignis-Muster', 'Aktion', 'Wert-Spalte')):
            self._grid.SetColLabelValue(idx, title)
        for row, rule in enumerate(rules):
            _rule_id, device, event_pattern, action, source_column, enabled, _position = rule
            self._set_row(row, device, event_pattern, action, source_column, enabled)
        self._grid.Bind(wx.grid.EVT_GRID_CELL_LEFT_DCLICK, self._on_grid_double_click)
        self._grid.Bind(wx.grid.EVT_GRID_CELL_CHANGED, self._on_grid_cell_changed)
        self._grid.AutoSizeColumns(False)

        row_buttons = wx.BoxSizer(wx.HORIZONTAL)
        btn_add = wx.Button(self, label='Hinzufügen')
        btn_remove = wx.Button(self, label='Entfernen')
        btn_events = wx.Button(self, label='Ereignisse wählen...')
        btn_add.Bind(wx.EVT_BUTTON, self._on_add)
        btn_remove.Bind(wx.EVT_BUTTON, self._on_remove)
        btn_events.Bind(wx.EVT_BUTTON, self._on_choose_events)
        row_buttons.Add(btn_add, 0, wx.RIGHT, 6)
        row_buttons.Add(btn_remove, 0, wx.RIGHT, 6)
        row_buttons.Add(btn_events, 0)
        row_buttons.AddStretchSpacer(1)

        buttons = self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)
        btn_ok = self.FindWindowById(wx.ID_OK)
        if btn_ok is not None:
            btn_ok.Bind(wx.EVT_BUTTON, self._on_ok)
        main = wx.BoxSizer(wx.VERTICAL)
        main.Add(intro, 0, wx.EXPAND | wx.ALL, 10)
        main.Add(self._grid, 1, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
        main.Add(row_buttons, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)
        main.Add(buttons, 0, wx.EXPAND | wx.ALL, 10)
        self.SetSizer(main)
        self.SetMinSize((760, 360))
        self.Fit()

    def _known_devices(self, rules: list[tuple[int, str, str, str, str, bool, int]]) -> list[str]:
        devices = {'*'}
        try:
            from ..devices import _discover_device_packages
            devices.update(_discover_device_packages())
        except Exception:
            pass
        for _rule_id, device, _event_pattern, _action, _source_column, _enabled, _position in rules:
            if device:
                devices.add(device)
        return sorted(devices, key=lambda value: (value != '*', value.lower()))

    def _available_actions(self, device: str) -> list[str]:
        actions = list(self._actions)
        if not str(device or '').strip() or str(device or '').strip() == '*':
            actions = [action for action in actions if action != 'copy_event_value']
        return actions

    def _action_from_label(self, action_label: str) -> str:
        label_to_action = {
            label: action for action, label in _MAINTENANCE_AUTO_ACTION_LABELS.items()
        }
        action = label_to_action.get(action_label, action_label)
        return action if action in MAINTENANCE_AUTO_ACTIONS else 'set_today'

    def _action_for_row(self, row: int) -> str:
        return self._action_from_label(self._grid.GetCellValue(row, 3).strip())

    def _set_action_cell(self, row: int, device: str, action: str) -> str:
        available_actions = self._available_actions(device)
        if action not in available_actions:
            action = 'set_today'
        self._grid.SetCellValue(row, 3, _MAINTENANCE_AUTO_ACTION_LABELS.get(action, action))
        self._grid.SetCellEditor(
            row,
            3,
            wx.grid.GridCellChoiceEditor([
                _MAINTENANCE_AUTO_ACTION_LABELS.get(value, value) for value in available_actions
            ], False),
        )
        return action

    def _set_source_column_cell(self, row: int, device: str, source_column: str) -> None:
        choices = _maintenance_device_column_choices(device)
        labels = [label for _key, label in choices]
        label = _maintenance_device_column_label(device, source_column)
        self._grid.SetCellValue(row, 4, label)
        self._grid.SetCellEditor(row, 4, wx.grid.GridCellChoiceEditor(labels, False))

    def _normalise_row(self, row: int) -> None:
        if not (0 <= row < self._grid.GetNumberRows()):
            return
        device = self._grid.GetCellValue(row, 1).strip() or '*'
        source_column = _maintenance_device_column_key(device, self._grid.GetCellValue(row, 4))
        action = self._set_action_cell(row, device, self._action_for_row(row))
        if action != 'copy_event_value':
            source_column = ''
        self._set_source_column_cell(row, device, source_column)

    def _set_row(
        self,
        row: int,
        device: str,
        event_pattern: str,
        action: str,
        source_column: str,
        enabled: bool,
    ) -> None:
        self._grid.SetCellValue(row, 0, '1' if enabled else '')
        self._grid.SetCellRenderer(row, 0, wx.grid.GridCellBoolRenderer())
        self._grid.SetCellEditor(row, 0, wx.grid.GridCellBoolEditor())
        self._grid.SetCellValue(row, 1, device or '*')
        self._grid.SetCellEditor(row, 1, wx.grid.GridCellChoiceEditor(self._device_choices, True))
        self._grid.SetCellValue(row, 2, event_pattern or '')
        action = self._set_action_cell(row, device, action)
        self._set_source_column_cell(row, device, source_column if action == 'copy_event_value' else '')

    def _on_add(self, _event) -> None:
        row = self._grid.GetNumberRows()
        self._grid.AppendRows(1)
        self._set_row(row, '*', '', 'set_today', '', True)
        self._grid.SetGridCursor(row, 1)

    def _on_grid_cell_changed(self, event) -> None:
        if event.GetCol() in (1, 3, 4):
            self._normalise_row(event.GetRow())
        event.Skip()

    def _on_remove(self, _event) -> None:
        rows = sorted(set(self._grid.GetSelectedRows()), reverse=True)
        if not rows:
            row = self._grid.GetGridCursorRow()
            rows = [row] if 0 <= row < self._grid.GetNumberRows() else []
        for row in rows:
            if self._grid.GetNumberRows() > 0:
                self._grid.DeleteRows(row, 1)

    def _selected_row(self) -> Optional[int]:
        row = self._grid.GetGridCursorRow()
        if 0 <= row < self._grid.GetNumberRows():
            return row
        selected = self._grid.GetSelectedRows()
        if selected:
            return selected[0]
        return None

    def _on_grid_double_click(self, event) -> None:
        if event.GetCol() == 2:
            self._choose_events_for_row(event.GetRow())
        else:
            event.Skip()

    def _on_choose_events(self, _event) -> None:
        row = self._selected_row()
        if row is None:
            self._on_add(None)
            row = self._selected_row()
        if row is not None:
            self._choose_events_for_row(row)

    def _choose_events_for_row(self, row: int) -> None:
        if not (0 <= row < self._grid.GetNumberRows()):
            return
        device = self._grid.GetCellValue(row, 1).strip()
        if not device or device == '*':
            wx.MessageBox(
                'Bitte zuerst in der Spalte "Device" eine konkrete Anlage auswählen.',
                'Ereignisse wählen',
                wx.OK | wx.ICON_INFORMATION,
                self,
            )
            return
        choices = _maintenance_device_event_choices(device)
        if not choices:
            wx.MessageBox(
                f'Für die Anlage "{device}" wurden keine Ereignisse gefunden.',
                'Ereignisse wählen',
                wx.OK | wx.ICON_INFORMATION,
                self,
            )
            return
        current = self._grid.GetCellValue(row, 2).strip()
        initial = [idx for idx, choice in enumerate(choices) if choice == current]
        dlg = wx.MultiChoiceDialog(
            self,
            f'Ereignisse für {device} auswählen:',
            'Ereignisse wählen',
            choices,
        )
        try:
            if initial:
                dlg.SetSelections(initial)
            if dlg.ShowModal() != wx.ID_OK:
                return
            selections = list(dlg.GetSelections())
        finally:
            dlg.Destroy()
        if not selections:
            return
        selected_events = [choices[idx] for idx in selections]
        self._apply_selected_events(row, selected_events)

    def _apply_selected_events(self, row: int, selected_events: list[str]) -> None:
        device = self._grid.GetCellValue(row, 1).strip() or '*'
        enabled = self._grid.GetCellValue(row, 0) == '1'
        action = self._action_for_row(row)
        source_column = _maintenance_device_column_key(device, self._grid.GetCellValue(row, 4))
        self._set_row(row, device, selected_events[0], action, source_column, enabled)
        insert_at = row + 1
        existing = {
            self._grid.GetCellValue(idx, 2).strip()
            for idx in range(self._grid.GetNumberRows())
            if idx != row and self._grid.GetCellValue(idx, 1).strip() == device
        }
        for event_pattern in selected_events[1:]:
            if event_pattern in existing:
                continue
            self._grid.InsertRows(insert_at, 1)
            self._set_row(insert_at, device, event_pattern, action, source_column, enabled)
            existing.add(event_pattern)
            insert_at += 1

    def _validate_rules_before_close(self) -> bool:
        for row in range(self._grid.GetNumberRows()):
            device = self._grid.GetCellValue(row, 1).strip()
            event_pattern = self._grid.GetCellValue(row, 2).strip()
            if not device or not event_pattern:
                continue
            action = self._action_for_row(row)
            if action != 'copy_event_value':
                continue
            if device == '*':
                wx.MessageBox(
                    '"Ereigniswert übernehmen" ist für Device "*" nicht möglich. '
                    'Bitte eine konkrete Anlage wählen.',
                    'Auto-Abhak-Regeln',
                    wx.OK | wx.ICON_WARNING,
                    self,
                )
                self._grid.SetGridCursor(row, 1)
                return False
            if not _maintenance_device_column_key(device, self._grid.GetCellValue(row, 4)):
                wx.MessageBox(
                    'Bitte für "Ereigniswert übernehmen" eine Wert-Spalte auswählen.',
                    'Auto-Abhak-Regeln',
                    wx.OK | wx.ICON_WARNING,
                    self,
                )
                self._grid.SetGridCursor(row, 4)
                return False
        return True

    def _on_ok(self, _event) -> None:
        if self._validate_rules_before_close():
            self.EndModal(wx.ID_OK)

    def get_rules(self) -> list[dict[str, object]]:
        rules: list[dict[str, object]] = []
        for row in range(self._grid.GetNumberRows()):
            device = self._grid.GetCellValue(row, 1).strip()
            event_pattern = self._grid.GetCellValue(row, 2).strip()
            if not device or not event_pattern:
                continue
            action = self._action_for_row(row)
            source_column = _maintenance_device_column_key(device, self._grid.GetCellValue(row, 4))
            if action == 'copy_event_value' and (device == '*' or not source_column):
                action = 'set_today'
                source_column = ''
            if action != 'copy_event_value':
                source_column = ''
            rules.append({
                'device': device,
                'event_pattern': event_pattern,
                'action': action,
                'source_column': source_column,
                'enabled': self._grid.GetCellValue(row, 0) == '1',
            })
        return rules


class _OptionalDatePicker(wx.Panel):
    """Datums-Picker, dessen Wert auch leer sein darf.

    Besteht aus einem :class:`wx.adv.DatePickerCtrl` und einem kleinen
    Lösch-Button (``✕``). Der interne Zustand ``_has_value`` merkt sich,
    ob ein Datum gesetzt wurde; ``GetDateString()`` liefert in diesem Fall
    das ISO-Datum, sonst einen leeren String.
    """

    def __init__(self, parent: wx.Window, on_change=None):
        super().__init__(parent)
        self._dp = wx.adv.DatePickerCtrl(self, style=wx.adv.DP_DROPDOWN)
        self._btn_clear = wx.Button(self, label='✕', size=(28, -1))
        self._btn_clear.SetToolTip('Datum löschen')

        # Platzhalter-Anzeige für den "leer"-Zustand
        self._lbl_empty = wx.StaticText(self, label='—')
        self._btn_set = wx.Button(self, label='Datum setzen…')
        self._btn_set.SetToolTip('Datum setzen')

        szr = wx.BoxSizer(wx.HORIZONTAL)
        szr.Add(self._dp, 1, wx.EXPAND)
        szr.Add(self._btn_clear, 0, wx.LEFT, 2)
        szr.Add(self._lbl_empty, 1, wx.ALIGN_CENTER_VERTICAL)
        szr.Add(self._btn_set, 0, wx.LEFT, 2)
        self.SetSizer(szr)

        self._has_value: bool = False
        self._on_change = on_change

        self._dp.Bind(wx.adv.EVT_DATE_CHANGED, self._on_picker_change)
        self._btn_clear.Bind(wx.EVT_BUTTON, self._on_clear)
        self._btn_set.Bind(wx.EVT_BUTTON, self._on_set)

        self._update_visibility()

    def _update_visibility(self) -> None:
        szr = self.GetSizer()
        szr.Show(self._dp, self._has_value)
        szr.Show(self._btn_clear, self._has_value)
        szr.Show(self._lbl_empty, not self._has_value)
        szr.Show(self._btn_set, not self._has_value)
        self.Layout()

    def SetDateValue(self, dt: Optional[wx.DateTime]) -> None:
        if dt is not None and dt.IsValid():
            self._dp.SetValue(dt)
            self._has_value = True
        else:
            self._has_value = False
        self._update_visibility()

    def GetDateString(self) -> str:
        if not self._has_value:
            return ''
        dt = self._dp.GetValue()
        if isinstance(dt, wx.DateTime) and dt.IsValid():
            return dt.FormatISODate()
        return ''

    def _on_picker_change(self, _event) -> None:
        self._has_value = True
        self._update_visibility()
        if self._on_change is not None:
            self._on_change()

    def _on_clear(self, _event) -> None:
        self._has_value = False
        self._update_visibility()
        if self._on_change is not None:
            self._on_change()

    def _on_set(self, _event) -> None:
        # Beim Setzen aus leerem Zustand: heutiges Datum vorbelegen
        today = wx.DateTime.Today()
        self._dp.SetValue(today)
        self._has_value = True
        self._update_visibility()
        if self._on_change is not None:
            self._on_change()


class _AddComponentDialog(wx.Dialog):
    """Dialog: Auswahl der Komponentenart, Anzahl und ggf. Modul-Typ."""

    def __init__(self, parent: wx.Window, kinds: list[str]):
        super().__init__(parent, title='Komponente hinzufügen',
                         style=wx.DEFAULT_DIALOG_STYLE)
        self._kinds = kinds
        labels = [KIND_LABEL.get(k, k) for k in kinds]

        self._cb_kind = wx.Choice(self, choices=labels)
        self._cb_kind.SetSelection(0)
        self._cb_kind.Bind(wx.EVT_CHOICE, self._on_kind_change)
        self._sc_count = wx.SpinCtrl(self, min=1, max=999, initial=1)
        self._tc_name = wx.TextCtrl(self)

        # Modul-Typ-Auswahl: nur sichtbar, wenn 'modul' gewählt ist.
        self._modul_types: list[str] = list(MODUL_TYPE_SPECS.keys())
        self._lbl_modul_typ = wx.StaticText(self, label='Modul-Typ:')
        self._cb_modul_typ = wx.Choice(self, choices=self._modul_types)
        self._cb_modul_typ.SetSelection(0)

        grid = wx.FlexGridSizer(cols=2, vgap=6, hgap=8)
        grid.AddGrowableCol(1, 1)
        grid.Add(wx.StaticText(self, label='Art:'),
                 0, wx.ALIGN_CENTER_VERTICAL)
        grid.Add(self._cb_kind, 1, wx.EXPAND)
        grid.Add(self._lbl_modul_typ, 0, wx.ALIGN_CENTER_VERTICAL)
        grid.Add(self._cb_modul_typ, 1, wx.EXPAND)
        grid.Add(wx.StaticText(self, label='Anzahl:'),
                 0, wx.ALIGN_CENTER_VERTICAL)
        grid.Add(self._sc_count, 0)
        grid.Add(wx.StaticText(self, label='Name (optional):'),
                 0, wx.ALIGN_CENTER_VERTICAL)
        grid.Add(self._tc_name, 1, wx.EXPAND)
        self._grid = grid

        btns = self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)

        szr = wx.BoxSizer(wx.VERTICAL)
        szr.Add(grid, 1, wx.EXPAND | wx.ALL, 10)
        szr.Add(btns, 0, wx.EXPAND | wx.ALL, 8)
        self.SetSizerAndFit(szr)
        self._update_modul_typ_visibility()

    def _on_kind_change(self, _event) -> None:
        self._update_modul_typ_visibility()

    def _update_modul_typ_visibility(self) -> None:
        show = (self.get_kind() == const.KIND_MODUL)
        self._grid.Show(self._lbl_modul_typ, show)
        self._grid.Show(self._cb_modul_typ, show)
        self.Layout()
        self.Fit()

    def get_kind(self) -> str:
        return self._kinds[self._cb_kind.GetSelection()]

    def get_count(self) -> int:
        return int(self._sc_count.GetValue())

    def get_name(self) -> str:
        return self._tc_name.GetValue()

    def get_modul_typ(self) -> Optional[str]:
        sel = self._cb_modul_typ.GetSelection()
        if sel == wx.NOT_FOUND:
            return None
        return self._modul_types[sel]


class _BMZImportDiffDialog(wx.Dialog):
    """Meld-artiger Diff-Dialog bei gleichnamiger BMZ im Komponentenimport.

    Zeigt Unterschiede zweispaltig (Import | Bestand) mit Farb-Highlighting:
    - Grün  (#c5efca): Wert nur im Import vorhanden (neu).
    - Rot   (#f8cdcd): Wert nur im Bestand vorhanden (entfernt).
    - Gelb  (#fff3b0): Wert in beiden vorhanden, aber unterschiedlich.
    Pro Zeile kann via RadioButton gewählt werden, welche Seite übernommen wird.
    """

    # Farben analog zu Meld (gedämpfte Pastelltöne)
    _COL_IMPORT_ONLY  = wx.Colour(197, 239, 202)   # grün  – nur Import
    _COL_EXISTING_ONLY = wx.Colour(248, 205, 205)  # rot   – nur Bestand
    _COL_CHANGED      = wx.Colour(255, 243, 176)   # gelb  – geändert
    _COL_NEUTRAL      = wx.Colour(232, 232, 232)   # grau  – Kopfzeile

    def __init__(self, parent: wx.Window, bmz_name: str, rows: list):
        super().__init__(
            parent,
            title=f'BMZ-Daten abgleichen: {bmz_name}',
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        from ..components.importers.nf3000 import MERGE_EXISTING, MERGE_IMPORT

        self._merge_import = MERGE_IMPORT
        self._merge_existing = MERGE_EXISTING
        self._rows = rows
        self._buttons: dict[tuple, tuple[wx.RadioButton, wx.RadioButton]] = {}

        main = wx.BoxSizer(wx.VERTICAL)

        # ── Beschreibungstext ──────────────────────────────────────────────
        info = wx.StaticText(
            self,
            label=(
                f'Eine BMZ mit dem Namen „{bmz_name}" existiert bereits.\n'
                'Es werden nur Unterschiede angezeigt. Wählen Sie je Zeile, '
                'ob die importierten oder die bestehenden Daten übernommen werden sollen.'
            ),
        )
        main.Add(info, 0, wx.EXPAND | wx.ALL, 10)

        # ── Legende ───────────────────────────────────────────────────────
        legend_sizer = wx.BoxSizer(wx.HORIZONTAL)
        for colour, text in (
            (self._COL_IMPORT_ONLY,   'nur im Import'),
            (self._COL_EXISTING_ONLY, 'nur im Bestand'),
            (self._COL_CHANGED,       'Wert geändert'),
        ):
            swatch = wx.Panel(self, size=wx.Size(14, 14))
            swatch.SetBackgroundColour(colour)
            lbl = wx.StaticText(self, label=text)
            legend_sizer.Add(swatch, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
            legend_sizer.Add(lbl,   0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 16)
        main.Add(legend_sizer, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        # ── Schnellauswahl ─────────────────────────────────────────────────
        quick = wx.BoxSizer(wx.HORIZONTAL)
        btn_import   = wx.Button(self, label='Alle: importierte übernehmen')
        btn_existing = wx.Button(self, label='Alle: bestehende behalten')
        btn_import.Bind(wx.EVT_BUTTON,   self._on_select_import)
        btn_existing.Bind(wx.EVT_BUTTON, self._on_select_existing)
        quick.Add(btn_import,   0, wx.RIGHT, 8)
        quick.Add(btn_existing, 0)
        main.Add(quick, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        # ── Scroll-Bereich mit Diff-Tabelle ───────────────────────────────
        scroll = wx.ScrolledWindow(self, style=wx.VSCROLL | wx.HSCROLL)
        scroll.SetScrollRate(10, 10)

        # 5 Spalten: [Import-Wert] [◉ Import] [Trennlinie] [◉ Bestand] [Bestand-Wert]
        grid = wx.FlexGridSizer(cols=5, vgap=2, hgap=6)
        grid.AddGrowableCol(0, 3)
        grid.AddGrowableCol(4, 3)

        # Kopfzeile
        for label in ('zu importierende Daten', '↑ Import', '', 'Bestand ↑', 'bestehende Daten'):
            hdr = wx.StaticText(scroll, label=label)
            font = hdr.GetFont()
            font.SetWeight(wx.FONTWEIGHT_BOLD)
            hdr.SetFont(font)
            hdr.SetBackgroundColour(self._COL_NEUTRAL)
            grid.Add(hdr, 0, wx.EXPAND | wx.BOTTOM, 6)

        for row in rows:
            # Diff-Typ bestimmen → Hintergrundfarbe
            has_import   = row.import_value   not in (None, '—', '')
            has_existing = row.existing_value not in (None, '—', '')
            if has_import and not has_existing:
                bg = self._COL_IMPORT_ONLY
            elif has_existing and not has_import:
                bg = self._COL_EXISTING_ONLY
            else:
                bg = self._COL_CHANGED

            import_lbl   = f'{row.label}\n{row.import_value}'
            existing_lbl = f'{row.label}\n{row.existing_value}'

            # Import-Zelle
            cell_imp = self._diff_cell(scroll, import_lbl, bg)
            grid.Add(cell_imp, 1, wx.EXPAND)

            # RadioButton: Import wählen
            rb_import = wx.RadioButton(scroll, label='', style=wx.RB_GROUP)
            rb_import.SetValue(True)
            rb_import.SetBackgroundColour(bg)
            rb_import.SetToolTip('Importierten Wert übernehmen')
            grid.Add(rb_import, 0, wx.ALIGN_CENTER)

            # Trennstrich (Linie)
            sep = wx.StaticLine(scroll, style=wx.LI_VERTICAL)
            grid.Add(sep, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 2)

            # RadioButton: Bestand behalten
            rb_existing = wx.RadioButton(scroll, label='')
            rb_existing.SetBackgroundColour(bg)
            rb_existing.SetToolTip('Bestehenden Wert behalten')
            grid.Add(rb_existing, 0, wx.ALIGN_CENTER)

            # Bestand-Zelle
            cell_ex = self._diff_cell(scroll, existing_lbl, bg)
            grid.Add(cell_ex, 1, wx.EXPAND)

            self._buttons[row.key] = (rb_import, rb_existing)

        scroll.SetSizer(grid)
        main.Add(scroll, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)

        btns = self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)
        main.Add(btns, 0, wx.EXPAND | wx.ALL, 10)
        self.SetSizer(main)
        self.SetMinSize(wx.Size(900, 520))
        self.SetSize(wx.Size(1100, 700))
        self.Layout()

    @staticmethod
    def _diff_cell(parent: wx.Window, value: str, bg: wx.Colour) -> wx.TextCtrl:
        """Erstellt eine schreibgeschützte, farbig hinterlegte Diff-Zelle."""
        ctrl = wx.TextCtrl(
            parent,
            value=value,
            style=wx.TE_READONLY | wx.TE_MULTILINE | wx.BORDER_SIMPLE,
        )
        ctrl.SetBackgroundColour(bg)
        ctrl.SetMinSize(wx.Size(280, 48))
        return ctrl

    def _on_select_import(self, _event) -> None:
        for rb_import, _rb_existing in self._buttons.values():
            rb_import.SetValue(True)

    def _on_select_existing(self, _event) -> None:
        for _rb_import, rb_existing in self._buttons.values():
            rb_existing.SetValue(True)

    def get_choices(self) -> dict[tuple, 'MergeChoice']:
        result = {}
        for key, (rb_import, _rb_existing) in self._buttons.items():
            result[key] = self._merge_import if rb_import.GetValue() else self._merge_existing
        return result


def _to_bool(value: Optional[str]) -> bool:
    if value is None:
        return False
    return str(value).strip().lower() in ('1', 'true', 'wahr', 'ja', 'yes')


def _to_int(value: Optional[str]) -> int:
    try:
        return int(value) if value not in (None, '') else 0
    except (TypeError, ValueError):
        return 0


def _parse_date(value: Optional[str]) -> Optional[wx.DateTime]:
    if not value:
        return None
    dt = wx.DateTime()
    # ISO: YYYY-MM-DD
    if dt.ParseISODate(value):
        return dt
    # DE: DD.MM.YYYY
    dt2 = wx.DateTime()
    if dt2.ParseFormat(value, '%d.%m.%Y'):
        return dt2
    return None
