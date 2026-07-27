# -*- coding: utf-8 -*-
#
# Copyright (C) 2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Importiert Komponenten aus einer Notifier NF3000-Programmierung
(Microsoft-Access-Datei) in die Komponenten-Datenbank.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Callable, Literal, Optional

from ... import const
from ..db import ComponentsDB, FIELD_SCHEMA

MergeChoice = Literal['import', 'existing']

MERGE_IMPORT: MergeChoice = 'import'
MERGE_EXISTING: MergeChoice = 'existing'

# Konstanten der Tupel aus NF3000Config.get_elements_from_panel:
# (mg, em, untergruppe, typ, ring, adr, em_text)
_MG = 0
_EM = 1
_UGRP = 2
_TYP = 3
_LOOP = 4
_ADR = 5
_TEXT = 6


@dataclass
class ComponentSnapshot:
    kind: str
    name: str
    position: int = 0
    props: dict[str, tuple[str, Optional[str], Optional[str]]] = field(default_factory=dict)
    children: list['ComponentSnapshot'] = field(default_factory=list)


@dataclass(frozen=True)
class BMZDiffRow:
    key: tuple
    label: str
    import_value: str
    existing_value: str


# Detektor-Typstrings (Kleinbuchstaben-Match auf PhysicalDevType-Anfang).
_MELDER_HINTS = (
    'optisch', 'ion', 'view', 'thermo', 'multi', 'smt',
     'rauch', 'waerme', 'flame', 'flamm',
)
# Typische Modul-Hinweise (Kleinbuchstaben-Match).
_MODUL_HINTS = (
    'modul', 'steuer', 'aux', 'ueb', 'übw', 'akustik',
    'dkm', 'monitor', 'eingang', 'ausgang', 'relais', 'control',
)


def _classify(physical_type: str) -> str:
    """Liefert 'melder' oder 'modul' anhand des PhysicalDevType."""
    if not physical_type:
        return const.KIND_MELDER
    t = physical_type.strip().lower()
    for h in _MELDER_HINTS:
        if h in t:
            return const.KIND_MELDER
    for h in _MODUL_HINTS:
        if h in t:
            return const.KIND_MODUL
    # Default: als Melder behandeln (haeufiger in NF3000-Daten).
    return const.KIND_MELDER  # TODO: Einen Fehler melden und Benutzer darauf hinweisen.


def _normalize_modul_typ(physical_type: str) -> str:
    """Normalisiert den Modul-Typ-String fuer MODUL_TYPE_SPECS-Lookup."""
    t = (physical_type or '').strip()
    low = t.lower()
    if 'üb' in low or 'ueb' in low:
        return 'UEBW'
    if low.startswith('aux'):
        return 'AUX'
    if 'steuer' in low:
        return 'Steuer'
    return t


def _root_group(db: ComponentsDB, name: str, position: int) -> int:
    """Liefert die Wurzel-Gruppe `name` (legt sie bei Bedarf an)."""
    for cid, kind, n, _pos in db.get_roots():
        if kind == const.KIND_GROUP and n == name:
            return int(cid)
    return db.add_component(const.KIND_GROUP, name, position=position)


def _find_child(db: ComponentsDB, parent_id: int, kind: str, name: str) -> Optional[int]:
    for cid, k, n, _pos in db.get_children(parent_id):
        if k == kind and n == name:
            return int(cid)
    return None


def _props(kind: str, values: dict) -> list:
    """Baut die Property-Liste fuer add_component aus FIELD_SCHEMA + values."""
    result = []
    for key, _label, dtype, choices in FIELD_SCHEMA.get(kind, []):
        v = values.get(key)
        if v is None or v == '':
            value = None
        else:
            value = str(v)
        result.append((key, dtype, value, choices))
    return result


def _prop_map(kind: str, values: dict) -> dict[str, tuple[str, Optional[str], Optional[str]]]:
    result = {}
    for key, _label, dtype, choices in FIELD_SCHEMA.get(kind, []):
        if kind == const.KIND_BMZ and key == 'netzteil_id':
            continue
        v = values.get(key)
        value = None if v is None or v == '' else str(v)
        result[key] = (dtype, value, choices)
    return result


def _props_from_snapshot(node: ComponentSnapshot) -> list:
    result = []
    used = set()
    for key, _label, dtype, choices in FIELD_SCHEMA.get(node.kind, []):
        if node.kind == const.KIND_BMZ and key == 'netzteil_id':
            continue
        _dtype, value, _choices = node.props.get(key, (dtype, None, choices))
        result.append((key, dtype, value, choices))
        used.add(key)
    for key in sorted(set(node.props.keys()) - used):
        dtype, value, choices = node.props[key]
        result.append((key, dtype, value, choices))
    return result


def _path_label(path: tuple) -> str:
    labels = []
    for kind, name, occurrence in path:
        label = str(name) if name else kind
        if occurrence:
            label = f'{label} #{occurrence + 1}'
        labels.append(label)
    return ' > '.join(labels)


def _prop_value(node: ComponentSnapshot, key: str) -> Optional[str]:
    _dtype, value, _choices = node.props.get(key, ('text', None, None))
    return value


def _compare_path_part(node: ComponentSnapshot) -> tuple[str, str]:
    if node.kind == const.KIND_RING:
        return node.kind, f'Ring {node.position + 1}'
    if node.kind in (const.KIND_MELDER, const.KIND_MODUL):
        hardwareadresse = _prop_value(node, const.KEY_HARDWAREADRESSE)
        if hardwareadresse not in (None, ''):
            return node.kind, f'Hardwareadresse {hardwareadresse}'
    return node.kind, node.name


def _value_label(value) -> str:
    if value is None:
        return '—'
    if isinstance(value, tuple):
        return _path_label(value)
    if isinstance(value, ComponentSnapshot):
        return 'vorhanden'
    text = str(value)
    return text if text else '—'


def _component_maps(root: ComponentSnapshot) -> tuple[dict[tuple, ComponentSnapshot], dict[int, tuple]]:
    components: dict[tuple, ComponentSnapshot] = {}
    id_to_path: dict[int, tuple] = {}

    def visit(node: ComponentSnapshot, parent_path: tuple) -> None:
        counters: dict[tuple[str, str], int] = {}
        for child in sorted(node.children, key=lambda c: (c.position, c.kind, c.name)):
            base = _compare_path_part(child)
            occurrence = counters.get(base, 0)
            counters[base] = occurrence + 1
            path = parent_path + ((*base, occurrence),)
            components[path] = child
            id_to_path[id(child)] = path
            visit(child, path)

    root_path = ((root.kind, root.name, 0),)
    components[root_path] = root
    id_to_path[id(root)] = root_path
    visit(root, root_path)
    return components, id_to_path


def build_import_snapshot(label: str, payload: list) -> tuple[ComponentSnapshot, dict[tuple[str, int], str]]:
    elements, zones = payload
    bmz_name = label or 'BMZ'
    root = ComponentSnapshot(
        const.KIND_BMZ, bmz_name, props=_prop_map(const.KIND_BMZ, {
            const.KEY_HERSTELLER: 'Notifier',
            const.KEY_MODELL: 'NF3000',
        })
    )
    zone_texts: dict[tuple[str, int], str] = {}

    per_ring: dict[int, list] = {}
    for el in elements:
        try:
            ring_no = int(el[_LOOP])
        except (TypeError, ValueError):
            ring_no = 1
        per_ring.setdefault(ring_no, []).append(el)

    for ring_no in sorted(per_ring.keys()):
        ring = ComponentSnapshot(const.KIND_RING, f'Ring {ring_no}', position=ring_no - 1)
        root.children.append(ring)
        melder_group: Optional[ComponentSnapshot] = None
        modul_group: Optional[ComponentSnapshot] = None
        melder_pos = 0
        modul_pos = 0

        for el in per_ring[ring_no]:
            phys = el[_TYP] or ''
            kind = _classify(phys)
            em_text = el[_TEXT] or ''
            mg = el[_MG]
            em = el[_EM]
            adr = el[_ADR]
            gruppentext = (zones.get(mg) or '') if isinstance(zones, dict) else ''

            if kind == const.KIND_MELDER:
                if melder_group is None:
                    group = ComponentSnapshot(const.KIND_GROUP, 'Melder', position=0)
                    melder_group = group
                    ring.children.append(group)
                else:
                    group = melder_group
                name = em_text.strip() or f'Melder {melder_pos + 1}'
                group.children.append(ComponentSnapshot(
                    const.KIND_MELDER, name, position=melder_pos,
                    props=_prop_map(const.KIND_MELDER, {
                        const.KEY_TYP: phys,
                        const.KEY_HARDWAREADRESSE: adr,
                        const.KEY_GRUPPENNUMMER: mg,
                        const.KEY_MELDERNUMMER: em if em else adr,
                        const.KEY_MELDERTEXT: em_text,
                    })
                ))
                if gruppentext:
                    try:
                        zone_texts[(const.KIND_MELDER, int(mg))] = str(gruppentext)
                    except (TypeError, ValueError):
                        pass
                melder_pos += 1
            else:
                if modul_group is None:
                    group = ComponentSnapshot(const.KIND_GROUP, 'Module', position=1)
                    modul_group = group
                    ring.children.append(group)
                else:
                    group = modul_group
                name = em_text.strip() or f'Modul {modul_pos + 1}'
                group.children.append(ComponentSnapshot(
                    const.KIND_MODUL, name, position=modul_pos,
                    props=_prop_map(const.KIND_MODUL, {
                        const.KEY_TYP: _normalize_modul_typ(phys),
                        const.KEY_HARDWAREADRESSE: adr,
                        const.KEY_GRUPPENNUMMER: mg,
                        const.KEY_MELDERNUMMER: em if em else adr,
                        const.KEY_MELDERTEXT: em_text,
                    })
                ))
                if gruppentext:
                    try:
                        zone_texts[(const.KIND_MODUL, int(mg))] = str(gruppentext)
                    except (TypeError, ValueError):
                        pass
                modul_pos += 1
    return root, zone_texts


def build_existing_snapshot(db: ComponentsDB, bmz_id: int) -> tuple[ComponentSnapshot, dict[tuple[str, int], str]]:
    row = db.get_component(bmz_id)
    if row is None:
        raise ValueError('BMZ existiert nicht mehr.')

    def read_node(component_id: int) -> ComponentSnapshot:
        _cid, _parent_id, kind, name, position = db.get_component(component_id)
        props = {}
        for key, dtype, value, choices, _pos in db.get_props(component_id):
            if kind == const.KIND_BMZ and key == 'netzteil_id':
                continue
            props[key] = (dtype, value, choices)
        node = ComponentSnapshot(kind, name, int(position), props)
        for child_id, _kind, _name, _pos in db.get_children(component_id):
            node.children.append(read_node(int(child_id)))
        return node

    root = read_node(bmz_id)
    zone_texts: dict[tuple[str, int], str] = {}
    comp_map, _id_to_path = _component_maps(root)
    for node in comp_map.values():
        if node.kind not in (const.KIND_MELDER, const.KIND_MODUL):
            continue
        _dtype, number, _choices = node.props.get(const.KEY_GRUPPENNUMMER, ('int', None, None))
        try:
            nummer = int(number) if number not in (None, '') else None
        except (TypeError, ValueError):
            nummer = None
        if nummer is None:
            continue
        text = db.get_zone_text(bmz_id, node.kind, nummer)
        if text:
            zone_texts[(node.kind, nummer)] = text
    return root, zone_texts


def diff_snapshots(
    import_snapshot: ComponentSnapshot,
    import_zones: dict[tuple[str, int], str],
    existing_snapshot: ComponentSnapshot,
    existing_zones: dict[tuple[str, int], str],
) -> list[BMZDiffRow]:
    import_components, _import_id_to_path = _component_maps(import_snapshot)
    existing_components, _existing_id_to_path = _component_maps(existing_snapshot)
    rows: list[BMZDiffRow] = []

    for path in sorted(set(import_components) | set(existing_components), key=_path_label):
        imp = import_components.get(path)
        old = existing_components.get(path)
        label = _path_label(path)
        if imp is None or old is None:
            rows.append(BMZDiffRow(
                ('component', path), label,
                _value_label(imp), _value_label(old)
            ))
            continue
        if imp.name != old.name:
            rows.append(BMZDiffRow(
                ('name', path), f'{label} > Name',
                _value_label(imp.name), _value_label(old.name)
            ))
        for key in sorted(set(imp.props) | set(old.props)):
            imp_value = imp.props.get(key, ('text', None, None))[1]
            old_value = old.props.get(key, ('text', None, None))[1]
            if imp_value != old_value:
                rows.append(BMZDiffRow(
                    ('prop', path, key), f'{label} > {key}',
                    _value_label(imp_value), _value_label(old_value)
                ))

    for zone_key in sorted(set(import_zones) | set(existing_zones)):
        imp_value = import_zones.get(zone_key)
        old_value = existing_zones.get(zone_key)
        if imp_value == old_value:
            continue
        kind_class, nummer = zone_key
        rows.append(BMZDiffRow(
            ('zone', kind_class, nummer),
            f'Gruppentext {kind_class} {nummer}',
            _value_label(imp_value), _value_label(old_value)
        ))
    return rows


def merge_snapshots(
    import_snapshot: ComponentSnapshot,
    import_zones: dict[tuple[str, int], str],
    existing_snapshot: ComponentSnapshot,
    existing_zones: dict[tuple[str, int], str],
    choices: dict[tuple, MergeChoice],
) -> tuple[ComponentSnapshot, dict[tuple[str, int], str]]:
    import_components, import_id_to_path = _component_maps(import_snapshot)
    existing_components, existing_id_to_path = _component_maps(existing_snapshot)

    def include_path(path: tuple) -> bool:
        if path in import_components and path in existing_components:
            return True
        key = ('component', path)
        if path in import_components:
            return choices.get(key, MERGE_IMPORT) == MERGE_IMPORT
        return choices.get(key, MERGE_EXISTING) == MERGE_EXISTING

    def merge_node(import_node: Optional[ComponentSnapshot], existing_node: Optional[ComponentSnapshot]) -> Optional[ComponentSnapshot]:
        source = import_node or existing_node
        if source is None:
            return None
        path = (import_id_to_path.get(id(source)) if import_node is not None
                else existing_id_to_path.get(id(source)))
        if path is None or not include_path(path):
            return None
        if import_node is not None and existing_node is not None:
            node = ComponentSnapshot(
                import_node.kind,
                import_node.name,
                import_node.position,
                props=deepcopy(import_node.props),
            )
            if choices.get(('name', path), MERGE_IMPORT) == MERGE_EXISTING:
                node.name = existing_node.name
            if choices.get(('position', path), MERGE_IMPORT) == MERGE_EXISTING:
                node.position = existing_node.position
            for key in set(import_node.props) | set(existing_node.props):
                choice = choices.get(('prop', path, key), MERGE_IMPORT)
                if choice == MERGE_EXISTING and key in existing_node.props:
                    node.props[key] = existing_node.props[key]
                elif key in import_node.props:
                    node.props[key] = import_node.props[key]
                elif key in existing_node.props:
                    node.props[key] = existing_node.props[key]
        else:
            node = deepcopy(source)
            node.children = []

        import_child_map = {}
        existing_child_map = {}
        if import_node is not None:
            for child in import_node.children:
                import_child_map[import_id_to_path[id(child)]] = child
        if existing_node is not None:
            for child in existing_node.children:
                existing_child_map[existing_id_to_path[id(child)]] = child
        for child_path in sorted(set(import_child_map) | set(existing_child_map), key=_path_label):
            child = merge_node(import_child_map.get(child_path), existing_child_map.get(child_path))
            if child is not None:
                node.children.append(child)
        node.children.sort(key=lambda c: (c.position, c.kind, c.name))
        return node

    merged = merge_node(import_snapshot, existing_snapshot)
    if merged is None:
        merged = deepcopy(existing_snapshot)
    merged_zones = dict(import_zones)
    for zone_key in set(import_zones) | set(existing_zones):
        if choices.get(('zone', zone_key[0], zone_key[1]), MERGE_IMPORT) == MERGE_EXISTING:
            if zone_key in existing_zones:
                merged_zones[zone_key] = existing_zones[zone_key]
            else:
                merged_zones.pop(zone_key, None)
    return merged, merged_zones


def _write_snapshot(
    db: ComponentsDB,
    root: ComponentSnapshot,
    zones: dict[tuple[str, int], str],
    netzteil_id: Optional[int],
    parent_id: Optional[int],
) -> tuple[dict, int]:
    stats = {const.KIND_BMZ: 0, 'ringe': 0, const.KIND_MELDER: 0, 'module': 0, 'replaced': 0}

    def add_node(node: ComponentSnapshot, node_parent_id: Optional[int]) -> int:
        props = _props_from_snapshot(node)
        if node.kind == const.KIND_BMZ and netzteil_id is not None:
            props.append(('netzteil_id', 'ref_netzteil', str(netzteil_id), None))
        component_id = db.add_component(
            node.kind, node.name, parent_id=node_parent_id,
            position=node.position, props=props,
        )
        if node.kind == const.KIND_BMZ:
            stats[const.KIND_BMZ] += 1
        elif node.kind == const.KIND_RING:
            stats['ringe'] += 1
        elif node.kind == const.KIND_MELDER:
            stats[const.KIND_MELDER] += 1
        elif node.kind == const.KIND_MODUL:
            stats['module'] += 1
        for child in node.children:
            add_node(child, component_id)
        return component_id

    bmz_id = add_node(root, parent_id)
    for (kind_class, nummer), text in zones.items():
        db.set_zone_text(bmz_id, kind_class, nummer, text)
    return stats, bmz_id


def import_panels(
    db: ComponentsDB,
    sheets: dict,
    mode: str = 'append',
    merge_callback: Optional[Callable[[str, list[BMZDiffRow]], Optional[dict[tuple, MergeChoice]]]] = None,
) -> dict:
    """Importiert die von `NF3000Config.get_elements()` gelieferten `sheets`.

    `sheets` hat die Form ``{panel_label: [elements, zones]}``, wobei
    `elements` Liste von Tupeln (mg, em, ugrp, typ, ring, adr, text) ist.

    `mode`:
      - 'append'    : neue BMZ anlegen; existiert eine BMZ gleichen Namens,
                      wird der Importname mit Suffix versehen.
      - 'overwrite' : bestehende BMZ gleichen Namens (samt Netzteil) wird vor
                      Import geloescht.

    Rueckgabe: Statistik-Dict mit Zaehlern.
    """
    stats = {
        const.KIND_BMZ: 0, 'ringe': 0, const.KIND_MELDER: 0, 'module': 0,
        'replaced': 0, 'unchanged': 0, 'unchanged_names': [],
    }

    g_nt = _root_group(db, 'Netzteile', position=0)
    g_bmz = _root_group(db, "BMZ's", position=1)

    for label, payload in sheets.items():
        import_snapshot, import_zones = build_import_snapshot(label, payload)
        bmz_name = import_snapshot.name
        panel_mode = mode

        # Modus-spezifische Behandlung bei Namenskollision.
        existing_bmz = _find_child(db, g_bmz, const.KIND_BMZ, bmz_name)
        if existing_bmz is not None:
            if merge_callback is not None:
                existing_snapshot, existing_zones = build_existing_snapshot(db, existing_bmz)
                diff_rows = diff_snapshots(
                    import_snapshot, import_zones, existing_snapshot, existing_zones,
                )
                if not diff_rows:
                    stats['unchanged'] += 1
                    stats['unchanged_names'].append(bmz_name)
                    continue
                choices = merge_callback(bmz_name, diff_rows)
                if choices is None:
                    continue
                import_snapshot, import_zones = merge_snapshots(
                    import_snapshot, import_zones, existing_snapshot, existing_zones, choices,
                )
                bmz_name = import_snapshot.name
                panel_mode = 'overwrite'
            if panel_mode == 'overwrite':
                # Verlinktes Netzteil ebenfalls entfernen.
                nt_id = db.get_linked_netzteil_id(existing_bmz)
                db.delete_component(existing_bmz)
                if nt_id is not None:
                    try:
                        db.delete_component(nt_id)
                    except Exception:
                        pass
                stats['replaced'] += 1
            else:
                # 'append' -> Suffix anhaengen
                idx = 2
                while _find_child(db, g_bmz, const.KIND_BMZ, f'{bmz_name} ({idx})') is not None:
                    idx += 1
                bmz_name = f'{bmz_name} ({idx})'
                import_snapshot.name = bmz_name

        # Leeres Netzteil anlegen und mit der BMZ verlinken.
        nt_pos = db.count_siblings_of_kind(g_nt, const.KIND_NETZTEIL)
        nt_id = db.add_component(
            const.KIND_NETZTEIL,
            f'Netzteil {bmz_name}',
            parent_id=g_nt,
            position=nt_pos,
            props=_props(const.KIND_NETZTEIL, {}),
        )

        import_snapshot.position = db.count_siblings_of_kind(g_bmz, const.KIND_BMZ)
        written, _bmz_id = _write_snapshot(
            db, import_snapshot, import_zones, nt_id, parent_id=g_bmz,
        )
        for key, value in written.items():
            stats[key] += value

    return stats
