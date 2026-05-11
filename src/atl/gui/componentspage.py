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

import re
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
    MODUL_TYPE_SPECS,
    component_preset_values,
    init_sample_database,
    modul_type_spec,
)
from .. import diagnostics
from ..atlevents import NBPageChanged, NBPageUnchanged

if TYPE_CHECKING:
    from atl.components.importers.nf3000 import BMZDiffRow, MergeChoice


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

_TEXT_COMBOBOX_KEYS = {'hersteller', 'modell', 'typ', 'akku_hersteller', 'akku_typ'}
_DEPENDENT_TEXT_COMBOBOX_KEYS = {'modell', 'typ', 'akku_typ'}
_LINKED_NETZTEIL_BMZ_FIELDS = {'hersteller', 'modell', 'einbaudatum', 'sicherung'}
_NETZTEIL_AKKU_SECTION_FIRST_KEY = 'anzahl_akkus'
_PROTECTED_ROOT_GROUP_NAMES = {'netzteile', "bmz's", 'bmzs', 'feuerwehr-peripherie'}
_ROOT_ADDABLE_KINDS = [
    'bmz', 'netzteil', 'hauptmelder', 'fibs',
    'schluesseldepot', 'freischaltelement',
]
_ROOT_CONTAINER_BY_KIND = {
    'bmz': "BMZ's",
    'netzteil': 'Netzteile',
    'hauptmelder': 'Feuerwehr-Peripherie',
    'fibs': 'Feuerwehr-Peripherie',
    'schluesseldepot': 'Feuerwehr-Peripherie',
    'freischaltelement': 'Feuerwehr-Peripherie',
}
_FIRE_DEPARTMENT_PERIPHERIE_KINDS = {
    'hauptmelder', 'fibs', 'schluesseldepot', 'freischaltelement',
}


def _detect_import_device(path: str) -> Optional[str]:
    return _IMPORT_DEVICE_BY_SUFFIX.get(Path(path).suffix.lower())


# Label pro Feld -- aus FIELD_SCHEMA, key -> label
def _label_for(kind: str, key: str) -> str:
    for k, label, _dt, _ch in FIELD_SCHEMA.get(kind, []):
        if k == key:
            return label
    return _VIRTUAL_FIELD_LABELS.get(key, key)


def _root_group_key(name: str) -> str:
    return str(name or '').strip().casefold().replace('’', "'")


# Erlaubte Kindarten je Eltern-`kind` (aus dem allgemeinen Schema).
# Für 'group' werden die zulässigen Kinder zusätzlich aus dem Gruppennamen
# bzw. aus bereits vorhandenen Geschwisterkindern abgeleitet.
_PARENT_KIND_TO_CHILD_KINDS: dict[Optional[str], list[str]] = {
    None: ['group', 'bmz'],
    'bmz': ['ring'],
    'ring': ['melder', 'modul'],
    'modul': ['eingang', 'ausgang'],
    # Leaf-Komponenten ohne sinnvolle Kinder:
    'netzteil': [],
    'melder': [],
    'eingang': [],
    'ausgang': [],
    'hauptmelder': [],
    'fibs': [],
    'schluesseldepot': [],
    'freischaltelement': [],
}

# Fallback: Wenn der Gruppenname auf eine Komponentenart hindeutet.
_GROUP_NAME_TO_KINDS: dict[str, list[str]] = {
    'netzteile': ['netzteil'],
    "bmz's": ['bmz'],
    'bmzs': ['bmz'],
    'melder': ['melder'],
    'module': ['modul'],
    'feuerwehr-peripherie': [
        'hauptmelder', 'fibs', 'schluesseldepot', 'freischaltelement',
    ],
}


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
        self._tree = dv.TreeListCtrl(
            self._splitter,
            style=dv.TL_SINGLE,
        )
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
        if kind not in ('melder', 'modul'):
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
        if parent_kind == 'modul':
            kind_order = {'eingang': 0, 'ausgang': 1}
            children.sort(key=lambda c: (kind_order.get(c[1], 99), c[3]))
            return
        if self._sort_column not in (self._COL_ADR, self._COL_GNR, self._COL_TYP):
            return
        if not any(c[1] in ('melder', 'modul') for c in children):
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
        if kind == 'netzteil':
            try:
                eid = self._db.get_linked_eingang_id(component_id)
            except Exception:
                eid = None
            if eid is not None:
                return self._row_values(eid, 'eingang')
            return ('', '', '', '', '', '')
        if kind not in ('melder', 'modul', 'eingang', 'ausgang'):
            return ('', '', '', '', '', '')
        try:
            props = self._db.get_props(component_id)
        except Exception:
            return ('', '—', '—', '', '', '')
        values = {p[0]: p[2] for p in props}
        adr = ''
        if kind in ('melder', 'modul'):
            adr = (values.get('hardwareadresse') or '').strip()
        gnr = self._format_nr(values.get('gruppennummer'), 0)
        mnr = self._format_nr(values.get('meldernummer'), 2)
        typ = (values.get('typ') or '').strip()
        mtext = (values.get('meldertext') or '').strip()
        gtext = ''
        if kind in ('melder', 'modul'):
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
        col0 = '' if kind in ('melder', 'modul') else (name or '')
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
        if kind == 'eingang':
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
                    self._set_row_columns(nitem, nid, 'netzteil', nname)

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
        if kind == 'bmz':
            # Netzteil-Verknüpfung wird automatisch beim Anlegen einer BMZ
            # erzeugt und ist im Tree-Hyperlink sichtbar -- kein Editor nötig.
            props = [p for p in props if p[0] != 'netzteil_id']
        if kind == 'netzteil':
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
        if kind != 'modul':
            return list(props)
        # Aktuellen Modul-Typ aus den Properties auslesen.
        typ_value: Optional[str] = None
        for p in props:
            if p[0] == 'typ':
                typ_value = p[2]
                break
        spec = modul_type_spec(typ_value)
        if spec.get('has_own_number', True):
            return list(props)
        return [p for p in props if p[0] not in ('gruppennummer', 'meldernummer')]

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
        grid = wx.FlexGridSizer(rows=rows, cols=2, vgap=6, hgap=10)
        grid.AddGrowableCol(1, 1)
        parent_sizer.Add(grid, 0, wx.EXPAND)
        return grid

    def _linked_netzteil_disabled_fields(
        self,
        kind: Optional[str],
        component_id: Optional[int],
    ) -> set[str]:
        if kind != 'netzteil' or component_id is None:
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
        if kind in ('melder', 'modul'):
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
        if kind == 'bmz':
            nid = self._db.get_linked_netzteil_id(component_id)
            if nid is not None:
                partners.append((nid, 'Zum verknüpften Netzteil'))
        elif kind == 'netzteil':
            bid = self._db.get_linked_bmz_id(component_id)
            if bid is not None:
                partners.append((bid, 'Zur verknüpften BMZ'))
            eid = self._db.get_linked_eingang_id(component_id)
            if eid is not None:
                partners.append((eid, 'Zum verknüpften Modul-Eingang'))
        elif kind == 'eingang':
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
        if kind in ('melder', 'modul'):
            try:
                gtext = self._db.get_zone_text_for_component(component_id) or ''
            except Exception:
                gtext = ''
            virtual = ('gruppentext', 'text', gtext, None, -1)
            inserted = False
            new_props = []
            for p in props:
                new_props.append(p)
                if not inserted and p[0] == 'gruppennummer':
                    new_props.append(virtual)
                    inserted = True
            if not inserted:
                new_props.append(virtual)
            props = new_props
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
                if kind == 'netzteil' and key == _NETZTEIL_AKKU_SECTION_FIRST_KEY:
                    line = wx.StaticLine(self._form_panel)
                    fields_sizer.Add(line, 0, wx.EXPAND | wx.ALL, 16)
                    grid = self._add_form_field_grid(fields_sizer, rows=0)
                label = wx.StaticText(self._form_panel, label=_label_for(kind, key) + ':')
                grid.Add(label, 0, wx.ALIGN_CENTER_VERTICAL | wx.LEFT, 8)
                ctrl = self._make_editor(self._form_panel, key, dtype, value, choices)
                if key in disabled_fields:
                    ctrl.Enable(False)
                    ctrl.SetToolTip(
                        'Wird automatisch von der verknüpften BMZ übernommen.',
                    )
                grid.Add(ctrl, 1, wx.EXPAND | wx.RIGHT, 8)
                self._editors[key] = (ctrl, dtype)

            self._form_sizer.Add(fields_sizer, 0, wx.EXPAND | wx.ALL, 4)

        # Statistik-Block je nach Komponente
        if kind == 'bmz':
            self._add_bmz_statistics(component_id)
        elif kind == 'ring':
            self._add_subcomponent_statistics(
                component_id,
                title='Statistik',
                specs=self._ring_statistics_specs(component_id),
            )
        elif kind == 'group':
            comp = self._db.get_component(component_id)
            gname = (comp[3] if comp else '') or ''
            gname_low = gname.strip().lower()
            if gname_low == 'melder':
                self._add_subcomponent_statistics(
                    component_id,
                    title='Statistik – Melder',
                    specs=[('Melder', 'melder', 'typ')],
                )
            elif gname_low in ('module', 'modul'):
                self._add_subcomponent_statistics(
                    component_id,
                    title='Statistik – Module',
                    specs=[('Module', 'modul', 'typ')],
                )

        self._form_panel.Layout()
        self._form_panel.FitInside()

    # ------------------------------------------------------------------
    # Statistik für BMZ-Komponenten
    # ------------------------------------------------------------------
    def _collect_kind_with_typ(
        self, parent_id: int, target_kind: str,
        prop_key: str = 'typ',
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
            if key == 'hersteller':
                return str(value or '').strip().casefold() == 'esser'
        return False

    def _is_component_in_esser_bmz(self, component_id: int) -> bool:
        bmz_id = self._db.get_bmz_for_component(component_id)
        return bmz_id is not None and self._is_esser_bmz(bmz_id)

    def _ring_statistics_specs(self, ring_id: int) -> list[tuple[str, str, str]]:
        if self._is_component_in_esser_bmz(ring_id):
            return [('Teilnehmer', 'melder', 'typ'),
                    ('Teilnehmer', 'modul', 'typ')]
        return [('Melder', 'melder', 'typ'),
                ('Module', 'modul', 'typ')]

    def _build_bmz_statistics_data(
        self,
        bmz_id: int,
    ) -> tuple[list[str], list[tuple[str, str, int, list[int]]]]:
        """Erzeugt Spalten und Zeilen fuer die BMZ-Statistik."""
        # Direkte Ringe der BMZ (Reihenfolge erhalten).
        rings: list[tuple[int, str]] = [
            (cid, name)
            for cid, ckind, name, _pos in self._db.get_children(bmz_id)
            if ckind == 'ring'
        ]

        # Pro Ring Melder/Modul (mit Typ) sammeln.
        per_ring_melder: list[list[tuple[int, Optional[str]]]] = []
        per_ring_modul: list[list[tuple[int, Optional[str]]]] = []
        for rid, _rname in rings:
            per_ring_melder.append(
                self._collect_kind_with_typ(rid, 'melder'))
            per_ring_modul.append(
                self._collect_kind_with_typ(rid, 'modul'))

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
        if current_kind == 'bmz':
            bmz_id = current_id
        else:
            try:
                bmz_id = self._db.get_bmz_for_component(current_id)
            except Exception:
                bmz_id = None
        if bmz_id is None:
            return None, None
        return (
            self._prop_value_for_component(bmz_id, 'hersteller'),
            self._prop_value_for_component(bmz_id, 'modell'),
        )

    def _context_combobox_presets(self, key: str) -> list[str]:
        current_id = getattr(self, '_current_id', None)
        current_kind = getattr(self, '_current_kind', None)
        hersteller: Optional[str] = None
        bmz_modell: Optional[str] = None
        if key == 'modell':
            hersteller = self._prop_value_for_component(current_id, 'hersteller')
        elif key == 'typ':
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
        if key == 'modell':
            return bool(self._prop_value_for_component(current_id, 'hersteller'))
        if key == 'typ':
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
        if changed_key == 'hersteller':
            dependent_keys = ('modell', 'typ')
        elif changed_key == 'modell':
            dependent_keys = ('typ',)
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
        if (key == 'gruppentext'
                and self._current_kind in ('melder', 'modul')):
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
        if self._current_kind == 'modul' and key == 'typ':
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
        if self._current_kind == 'bmz' and key in _LINKED_NETZTEIL_BMZ_FIELDS:
            self._sync_linked_netzteil_from_bmz(self._db, self._current_id)
        self._mark_dirty()
        # Bei Modulen: Änderung des Typs wirkt sich auf die Sichtbarkeit
        # von Gruppen-/Meldernummer aus -> Form neu aufbauen.
        if self._current_kind == 'modul' and key == 'typ':
            cid = self._current_id
            wx.CallAfter(self._refresh_tree, cid)
        # Live-Refresh der Tree-Zeile für Melder/Modul/Eingang/Ausgang,
        # wenn sich die an den Spalten beteiligten Properties ändern.
        elif (self._current_kind in ('melder', 'modul', 'eingang', 'ausgang')
              and key in ('typ', 'gruppennummer', 'meldernummer',
                          'hardwareadresse', 'meldertext')):
            self._refresh_tree_row(self._current_id, self._current_kind)
            sort_relevant = (
                self._current_kind in ('melder', 'modul')
                and self._sort_column in (self._COL_ADR, self._COL_GNR)
                and key in ('hardwareadresse', 'gruppennummer', 'meldernummer')
            )
            if sort_relevant:
                cid = self._current_id
                wx.CallAfter(self._refresh_tree, cid, True)
            # Bei Änderung der Gruppennummer den zentral gespeicherten
            # Gruppentext der neuen Gruppe in das Eingabefeld übernehmen.
            if key == 'gruppennummer':
                cid = self._current_id
                ck = self._current_kind
                wx.CallAfter(self._show_form, cid, ck)
            # Title bei Melder/Modul live aktualisieren, da er aus
            # gruppennummer/meldernummer/meldertext gebaut wird.
            elif (self._current_kind in ('melder', 'modul')
                  and key in ('gruppennummer', 'meldernummer',
                              'meldertext')):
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
        elif self._current_kind == 'netzteil' and key == 'eingang_id':
            self._refresh_tree_row(self._current_id, 'netzteil')
            cid = self._current_id
            wx.CallAfter(self._show_form, cid, 'netzteil')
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
        if kind == 'bmz':
            context['komponentenbereich'] = 'BMZ'
        elif kind == 'netzteil':
            context['komponentenbereich'] = 'Netzteil'
        elif kind in _FIRE_DEPARTMENT_PERIPHERIE_KINDS:
            context['komponentenbereich'] = 'Feuerwehr-Peripherie'
        return context

    def _unknown_component_props(self, component_id: int, kind: str) -> dict[str, str]:
        props = self._component_props_dict(component_id)
        unknown: dict[str, str] = {}

        hersteller = props.get('hersteller')
        if hersteller and self._is_unknown_preset_value(
                hersteller,
                component_preset_values('hersteller', kind)):
            unknown['hersteller'] = hersteller

        modell = props.get('modell')
        if modell and self._is_unknown_preset_value(
                modell,
                component_preset_values('modell', kind, hersteller=hersteller)):
            unknown['modell'] = modell

        typ = props.get('typ')
        bmz_hersteller: Optional[str]
        bmz_modell: Optional[str]
        if kind == 'bmz':
            bmz_hersteller = hersteller
            bmz_modell = modell
        else:
            try:
                bmz_id = self._db.get_bmz_for_component(component_id)
            except Exception:
                bmz_id = None
            bmz_props = self._component_props_dict(bmz_id) if bmz_id is not None else {}
            bmz_hersteller = bmz_props.get('hersteller')
            bmz_modell = bmz_props.get('modell')
        if typ and self._is_unknown_preset_value(
                typ,
                component_preset_values(
                    'typ', kind,
                    hersteller=bmz_hersteller,
                    bmz_modell=bmz_modell,
                )):
            unknown['typ'] = typ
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
            from atl.devices.Notifier_NF3000.db_reader import NF3000Config
        except Exception as exc:
            wx.MessageBox(
                f'NF3000-Reader konnte nicht geladen werden:\n{exc}',
                'Import fehlgeschlagen', wx.OK | wx.ICON_ERROR, self,
            )
            return

        sheets = NF3000Config().get_elements(mdb, show_one_sheet_choice=False)
        if not sheets or sheets == wx.ID_CANCEL or sheets == wx.NOT_FOUND:
            return

        from atl.components.importers.nf3000 import import_panels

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
            from atl.components.importers.nf30 import import_udf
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
            from atl.components.importers.morley import import_cpo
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
            from atl.components.importers.iq8 import import_xml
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
        cur_in = self._db.count_siblings_of_kind(self._current_id, 'eingang')
        cur_out = self._db.count_siblings_of_kind(self._current_id, 'ausgang')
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
        ins = [c for c in children if c[1] == 'eingang']
        outs = [c for c in children if c[1] == 'ausgang']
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
                'eingang', f'Eingang {i + 1}',
                parent_id=modul_id, position=next_pos,
            )
            next_pos += 1
        for i in range(len(outs[:max_out]), max_out):
            self._db.add_component(
                'ausgang', f'Ausgang {i + 1}',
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
        # text / float
        return ctrl.GetValue()

    # ------------------------------------------------------------------
    # Hinzufügen / Löschen
    # ------------------------------------------------------------------
    def _modul_typ(self, modul_id: int) -> Optional[str]:
        for k, _dt, v, _ch, _p in self._db.get_props(modul_id):
            if k == 'typ':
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
        cur_in = self._db.count_siblings_of_kind(modul_id, 'eingang')
        cur_out = self._db.count_siblings_of_kind(modul_id, 'ausgang')
        kinds: list[str] = []
        if cur_in < max_in:
            kinds.append('eingang')
        if cur_out < max_out:
            kinds.append('ausgang')
        return kinds

    def _max_addable_count(self, parent_id: Optional[int],
                           parent_kind: Optional[str], kind: str) -> Optional[int]:
        """Maximale Anzahl, die für ``kind`` an dieser Stelle hinzugefügt
        werden darf (None = unbeschränkt)."""
        if parent_kind == 'modul' and parent_id is not None and kind in ('eingang', 'ausgang'):
            spec = modul_type_spec(self._modul_typ(parent_id))
            cap = int(spec.get('max_inputs' if kind == 'eingang' else 'max_outputs', 0))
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
            and kind == 'group'
            and _root_group_key(name) in _PROTECTED_ROOT_GROUP_NAMES
        )

    def _find_or_create_root_group(self, name: str) -> int:
        """Liefert die ID eines Hauptknotens und legt ihn bei Bedarf an."""
        target_key = _root_group_key(name)
        roots = self._db.get_roots()
        for cid, kind, root_name, _pos in roots:
            if kind == 'group' and _root_group_key(root_name) == target_key:
                return int(cid)
        return self._db.add_component('group', name, position=len(roots))

    def _parent_id_for_add(self, kind: str) -> Optional[int]:
        if self._current_id is not None:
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
        if parent_kind == 'modul' and parent_id is not None:
            # Anhand des Modul-Typs auf erlaubte Eingang-/Ausgang-Anzahl
            # beschränken.
            kinds = self._modul_addable_kinds(parent_id)
        elif parent_kind == 'group':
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
                comp = self._db.get_component(parent_id) if parent_id else None
                gname = (comp[3] if comp else '').strip().lower()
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
            if kind == 'group' and name == 'Netzteile':
                g_nt = int(cid)
                break
        if g_nt is None:
            g_nt = self._db.add_component('group', 'Netzteile', position=0)
        nt_pos = self._db.count_siblings_of_kind(g_nt, 'netzteil')
        nt_id = self._db.add_component(
            'netzteil',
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
            modul_typ = dlg.get_modul_typ() if kind == 'modul' else None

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
            if kind == 'modul' and modul_typ:
                self._db.set_prop(cid, 'typ', modul_typ)
                self._adjust_modul_children(cid, modul_typ)
            # Bei BMZ automatisch ein leeres Netzteil anlegen und fest
            # verknüpfen (kein expliziter Auswahl-Combobox in der UI nötig).
            if kind == 'bmz':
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
        if ckind == 'bmz':
            partner_id = self._db.get_linked_netzteil_id(self._current_id)
            if partner_id is not None:
                pcomp = self._db.get_component(partner_id)
                partner_name = pcomp[3] if pcomp else ''
                partner_kind = 'Netzteil'
        elif ckind == 'netzteil':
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
        if ckind == 'eingang':
            ids_to_unlink.append(self._current_id)
        elif ckind == 'modul':
            try:
                for c in self._db.get_children(self._current_id):
                    if c[1] == 'eingang':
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


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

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
        show = (self.get_kind() == 'modul')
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
    """Diff-Auswahl bei gleichnamiger BMZ im Komponentenimport."""

    def __init__(self, parent: wx.Window, bmz_name: str, rows: list):
        super().__init__(
            parent,
            title=f'BMZ-Daten abgleichen: {bmz_name}',
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
        )
        from atl.components.importers.nf3000 import MERGE_EXISTING, MERGE_IMPORT

        self._merge_import = MERGE_IMPORT
        self._merge_existing = MERGE_EXISTING
        self._rows = rows
        self._buttons: dict[tuple, tuple[wx.RadioButton, wx.RadioButton]] = {}

        main = wx.BoxSizer(wx.VERTICAL)
        main.Add(
            wx.StaticText(
                self,
                label=(
                    f'Eine BMZ mit dem Namen „{bmz_name}“ existiert bereits.\n'
                    'Es werden nur Unterschiede angezeigt. Wählen Sie je Änderung, '
                    'ob die importierten oder die bestehenden Daten übernommen werden sollen.'
                ),
            ),
            0, wx.EXPAND | wx.ALL, 10,
        )

        quick = wx.BoxSizer(wx.HORIZONTAL)
        btn_import = wx.Button(self, label='importierte übernehmen')
        btn_existing = wx.Button(self, label='bestehende behalten')
        btn_import.Bind(wx.EVT_BUTTON, self._on_select_import)
        btn_existing.Bind(wx.EVT_BUTTON, self._on_select_existing)
        quick.Add(btn_import, 0, wx.RIGHT, 8)
        quick.Add(btn_existing, 0)
        main.Add(quick, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        scroll = wx.ScrolledWindow(self, style=wx.VSCROLL | wx.HSCROLL)
        scroll.SetScrollRate(10, 10)
        grid = wx.FlexGridSizer(cols=4, vgap=4, hgap=8)
        grid.AddGrowableCol(0, 1)
        grid.AddGrowableCol(3, 1)
        self._add_header(scroll, grid, 'zu importierende Daten')
        self._add_header(scroll, grid, 'Import')
        self._add_header(scroll, grid, 'Bestand')
        self._add_header(scroll, grid, 'bestehende Daten')

        for row in rows:
            import_text = f'{row.label}: {row.import_value}'
            existing_text = f'{row.label}: {row.existing_value}'
            grid.Add(self._readonly_cell(scroll, import_text), 1, wx.EXPAND)

            rb_import = wx.RadioButton(scroll, label='', style=wx.RB_GROUP)
            rb_import.SetValue(True)
            grid.Add(rb_import, 0, wx.ALIGN_CENTER | wx.LEFT | wx.RIGHT, 4)

            rb_existing = wx.RadioButton(scroll, label='')
            grid.Add(rb_existing, 0, wx.ALIGN_CENTER | wx.LEFT | wx.RIGHT, 4)

            grid.Add(self._readonly_cell(scroll, existing_text), 1, wx.EXPAND)
            self._buttons[row.key] = (rb_import, rb_existing)

        scroll.SetSizer(grid)
        main.Add(scroll, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)

        btns = self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)
        main.Add(btns, 0, wx.EXPAND | wx.ALL, 10)
        self.SetSizer(main)
        self.SetMinSize(wx.Size(900, 500))
        self.SetSize(wx.Size(1000, 650))
        self.Layout()

    @staticmethod
    def _add_header(parent: wx.Window, grid: wx.FlexGridSizer, label: str) -> None:
        txt = wx.StaticText(parent, label=label)
        font = txt.GetFont()
        font.SetWeight(wx.FONTWEIGHT_BOLD)
        txt.SetFont(font)
        grid.Add(txt, 0, wx.EXPAND | wx.BOTTOM, 4)

    @staticmethod
    def _readonly_cell(parent: wx.Window, value: str) -> wx.TextCtrl:
        ctrl = wx.TextCtrl(
            parent,
            value=value,
            style=wx.TE_READONLY | wx.TE_MULTILINE | wx.BORDER_SIMPLE,
        )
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
