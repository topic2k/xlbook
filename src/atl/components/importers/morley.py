# -*- coding: utf-8 -*-
#
# Copyright (C) 2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Importer fuer Komponenten aus Morley-IAS-DXc-`*.cpo`-Dateien."""

from __future__ import annotations

from typing import Callable, Optional

from ..db import ComponentsDB
from ... import const
from ...devices.Morley_IAS.db_reader import MorleyDXcConfig

from .nf3000 import (
    BMZDiffRow,
    ComponentSnapshot,
    MergeChoice,
    build_existing_snapshot,
    diff_snapshots,
    merge_snapshots,
    _find_child,
    _prop_map,
    _props,
    _root_group,
    _write_snapshot,
)


_MELDER_TYPES = {'TH', 'OPT', 'ION', 'MLT', 'LPX', 'FLT'}


def _text(value) -> str:
    return str(value or '').strip()


def _int_or_none(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _bmz_name(config: object, fallback: str = 'Morley DXc') -> str:
    parts = []
    for key in ('projekt', 'objekt', 'ort'):
        text = _text(getattr(config, key, ''))
        if text:
            parts.append(text)
    return ', '.join(parts) or fallback


def _device_type(config: object, device: dict) -> tuple[str, str]:
    try:
        device_types = getattr(config, 'DEVICE_TYPES', {})
        description, short_type = device_types[device['cat']][device['type']]
    except (AttributeError, KeyError, TypeError):
        return '', ''
    return _text(description), _text(short_type)


def _kind_for_device(config: object, device: dict) -> str:
    _description, short_type = _device_type(config, device)
    if short_type in _MELDER_TYPES:
        return const.KIND_MELDER
    return const.KIND_MODUL


def _element_name(item: dict, kind: str, position: int) -> str:
    label = _text(item.get('label'))
    if label:
        return label
    return f'{"Melder" if kind == const.KIND_MELDER else "Modul"} {position + 1}'


def _io_name(kind: str, item: dict, position: int) -> str:
    label = _text(item.get('label'))
    if label:
        return label
    return f'{"Eingang" if kind == const.KIND_EINGANG else "Ausgang"} {position + 1}'


def _zone_texts(config: object, kind: str) -> dict[tuple[str, int], str]:
    result: dict[tuple[str, int], str] = {}
    for group, text in (getattr(config, 'gruppentexte', None) or {}).items():
        number = _int_or_none(group)
        text = _text(text)
        if number is not None and text:
            result[(kind, number)] = text
    return result


def _devices(config: object) -> list[dict]:
    return sorted(
        list(getattr(config, 'devices', []) or []),
        key=lambda x: (
            _int_or_none(x.get('loop')) or 0,
            _int_or_none(x.get('adr')) or 0,
        ),
    )


def _first_numbered_item(device: dict) -> dict:
    for item in (device.get('inputs', []) or []) + (device.get('outputs', []) or []):
        if _int_or_none(item.get('group')) is not None or _int_or_none(item.get('ref')) is not None:
            return item
    return {}


def build_import_snapshot(
    config: object,
    label: str = '',
) -> tuple[ComponentSnapshot, dict[tuple[str, int], str]]:
    """Erzeugt einen Komponenten-Snapshot aus einem `MorleyDXcConfig`-Objekt."""
    root = ComponentSnapshot(
        const.KIND_BMZ, _bmz_name(config, label or 'Morley DXc'), props=_prop_map(const.KIND_BMZ, {
            const.KEY_HERSTELLER: 'Morley IAS',
            const.KEY_MODELL: 'DXc',
        })
    )

    zone_texts = _zone_texts(config, const.KIND_MELDER)
    zone_texts.update(_zone_texts(config, const.KIND_MODUL))

    per_ring: dict[int, list[dict]] = {}
    for device in _devices(config):
        ring_no = _int_or_none(device.get('loop')) or 1
        per_ring.setdefault(ring_no, []).append(device)

    for ring_pos, ring_no in enumerate(sorted(per_ring.keys())):
        ring = ComponentSnapshot(const.KIND_RING, f'Ring {ring_no}', position=ring_pos)
        root.children.append(ring)
        groups: dict[str, ComponentSnapshot] = {}
        counters = {const.KIND_MELDER: 0, const.KIND_MODUL: 0}

        for device in per_ring[ring_no]:
            kind = _kind_for_device(config, device)
            group = groups.get(kind)
            if group is None:
                group = ComponentSnapshot(
                    const.KIND_GROUP, 'Melder' if kind == const.KIND_MELDER else 'Module',
                    position=0 if kind == const.KIND_MELDER else 1,
                )
                groups[kind] = group
                ring.children.append(group)

            position = counters[kind]
            description, short_type = _device_type(config, device)
            address = _int_or_none(device.get('adr')) or (position + 1)
            item = _first_numbered_item(device)
            group_no = _int_or_none(item.get('group'))
            detector_no = _int_or_none(item.get('ref')) or address
            label = _text(item.get('label')) or _text(device.get('label'))
            type_text = short_type or description

            props = {
                const.KEY_TYP: type_text,
                const.KEY_HARDWAREADRESSE: address,
                const.KEY_GRUPPENNUMMER: group_no,
                const.KEY_MELDERNUMMER: detector_no,
                const.KEY_MELDERTEXT: label,
            }
            node = ComponentSnapshot(
                kind, _element_name({'label': label}, kind, position), position=position,
                props=_prop_map(kind, props),
            )
            if kind == const.KIND_MODUL:
                for inp_pos, inp in enumerate(device.get('inputs', []) or []):
                    function = _text(getattr(config, 'INPUT_ACTION', {}).get(inp.get('action'), ''))
                    node.children.append(ComponentSnapshot(
                        const.KIND_EINGANG, _io_name(const.KIND_EINGANG, inp, inp_pos), position=inp_pos,
                        props=_prop_map(const.KIND_EINGANG, {
                            const.KEY_FUNKTION: function,
                            const.KEY_GRUPPENNUMMER: _int_or_none(inp.get('group')),
                            const.KEY_MELDERNUMMER: _int_or_none(inp.get('ref')),
                        })
                    ))
                for out_pos, out in enumerate(device.get('outputs', []) or []):
                    node.children.append(ComponentSnapshot(
                        const.KIND_AUSGANG, _io_name(const.KIND_AUSGANG, out, out_pos), position=out_pos,
                        props=_prop_map(const.KIND_AUSGANG, {
                            const.KEY_FUNKTION: _text(description),
                            const.KEY_GRUPPENNUMMER: _int_or_none(out.get('group')),
                            const.KEY_MELDERNUMMER: _int_or_none(out.get('ref')),
                        })
                    ))
            group.children.append(node)
            counters[kind] += 1

        ring.children.sort(key=lambda node: node.position)

    return root, zone_texts


def import_config(
    db: ComponentsDB,
    config: object,
    mode: str = 'append',
    merge_callback: Optional[Callable[[str, list[BMZDiffRow]], Optional[dict[tuple, MergeChoice]]]] = None,
) -> dict:
    """Importiert eine bereits gelesene Morley-DXc-Konfiguration in die Komponenten-DB."""
    stats = {
        const.KIND_BMZ: 0, 'ringe': 0, const.KIND_MELDER: 0, 'module': 0,
        'replaced': 0, 'unchanged': 0, 'unchanged_names': [],
    }
    if hasattr(config, 'is_valid') and not config.is_valid():
        return stats

    import_snapshot, import_zones = build_import_snapshot(config)
    bmz_name = import_snapshot.name
    g_nt = _root_group(db, 'Netzteile', position=0)
    g_bmz = _root_group(db, "BMZ's", position=1)
    panel_mode = mode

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
                return stats
            choices = merge_callback(bmz_name, diff_rows)
            if choices is None:
                return stats
            import_snapshot, import_zones = merge_snapshots(
                import_snapshot, import_zones, existing_snapshot, existing_zones, choices,
            )
            bmz_name = import_snapshot.name
            panel_mode = 'overwrite'
        if panel_mode == 'overwrite':
            nt_id = db.get_linked_netzteil_id(existing_bmz)
            db.delete_component(existing_bmz)
            if nt_id is not None:
                try:
                    db.delete_component(nt_id)
                except Exception:
                    pass
            stats['replaced'] += 1
        else:
            idx = 2
            while _find_child(db, g_bmz, const.KIND_BMZ, f'{bmz_name} ({idx})') is not None:
                idx += 1
            bmz_name = f'{bmz_name} ({idx})'
            import_snapshot.name = bmz_name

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


def import_cpo(
    db: ComponentsDB,
    cpo_file: str,
    mode: str = 'append',
    merge_callback: Optional[Callable[[str, list[BMZDiffRow]], Optional[dict[tuple, MergeChoice]]]] = None,
) -> dict:
    """Liest und importiert eine Morley-IAS-DXc-`*.cpo`-Datei."""
    config = MorleyDXcConfig(cpo_file)
    return import_config(db, config, mode=mode, merge_callback=merge_callback)