# -*- coding: utf-8 -*-
#
# Copyright (C) 2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Importer fuer Komponenten aus Notifier-NF30-`*.UDF`-Dateien."""

from __future__ import annotations

from typing import Callable, Optional

from ..db import ComponentsDB
from ... import const
from ...devices.Notifier_NF30.db_reader import NF30Config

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


def _text(value) -> str:
    return str(value or '').strip()


def _int_or_none(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _group_texts(config: object, kind: str) -> dict[tuple[str, int], str]:
    zone_texts: dict[tuple[str, int], str] = {}
    for idx, text in enumerate(getattr(config, 'group_text', []) or [], start=1):
        text = _text(text)
        if text:
            zone_texts[(kind, idx)] = text
    return zone_texts


def _bmz_name(config: object, fallback: str = 'NF30') -> str:
    return _text(getattr(config, 'object_name', '')) or fallback


def _element_name(item: dict, prefix: str, address) -> str:
    return _text(item.get('Beschreibung')) or f'{prefix} {address}'


def build_import_snapshot(
    config: object,
    label: str = '',
) -> tuple[ComponentSnapshot, dict[tuple[str, int], str]]:
    """Erzeugt einen Komponenten-Snapshot aus einem `NF30Config`-Objekt."""
    bmz_name = _bmz_name(config, label or 'NF30')
    modell = _text(getattr(config, 'bmz_type', '')) or 'NF30'
    root = ComponentSnapshot(
        const.KIND_BMZ, bmz_name, props=_prop_map(const.KIND_BMZ, {
            const.KEY_HERSTELLER: 'Notifier',
            const.KEY_MODELL: modell,
        })
    )
    ring = ComponentSnapshot(const.KIND_RING, 'Ring 1', position=0)
    root.children.append(ring)

    sensors = list(getattr(config, 'sensors', []) or [])
    modules = list(getattr(config, 'modules', []) or [])
    zone_texts = _group_texts(config, const.KIND_MELDER)
    zone_texts.update(_group_texts(config, const.KIND_MODUL))

    if sensors:
        melder_group = ComponentSnapshot(const.KIND_GROUP, 'Melder', position=0)
        ring.children.append(melder_group)
        for pos, item in enumerate(sensors):
            address = _int_or_none(item.get('Adresse')) or (pos + 1)
            gruppe = _int_or_none(item.get('Gruppe'))
            melder_group.children.append(ComponentSnapshot(
                const.KIND_MELDER, _element_name(item, 'Melder', address), position=pos,
                props=_prop_map(const.KIND_MELDER, {
                    const.KEY_TYP: _text(item.get('Typ')),
                    const.KEY_HARDWAREADRESSE: address,
                    const.KEY_GRUPPENNUMMER: gruppe,
                    const.KEY_MELDERNUMMER: address,
                    const.KEY_MELDERTEXT: _text(item.get('Beschreibung')),
                })
            ))

    if modules:
        modul_group = ComponentSnapshot(const.KIND_GROUP, 'Module', position=1)
        ring.children.append(modul_group)
        for pos, item in enumerate(modules):
            address = _int_or_none(item.get('Adresse')) or (pos + 1)
            gruppe = _int_or_none(item.get('Gruppe'))
            modul_group.children.append(ComponentSnapshot(
                const.KIND_MODUL, _element_name(item, 'Modul', address), position=pos,
                props=_prop_map(const.KIND_MODUL, {
                    const.KEY_TYP: _text(item.get('Typ')),
                    const.KEY_HARDWAREADRESSE: address,
                    const.KEY_GRUPPENNUMMER: gruppe,
                    const.KEY_MELDERNUMMER: address,
                    const.KEY_MELDERTEXT: _text(item.get('Beschreibung')),
                })
            ))

    return root, zone_texts


def import_config(
    db: ComponentsDB,
    config: object,
    mode: str = 'append',
    merge_callback: Optional[Callable[[str, list[BMZDiffRow]], Optional[dict[tuple, MergeChoice]]]] = None,
) -> dict:
    """Importiert eine bereits gelesene NF30-Konfiguration in die Komponenten-DB."""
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


def import_udf(
    db: ComponentsDB,
    udf_file: str,
    mode: str = 'append',
    merge_callback: Optional[Callable[[str, list[BMZDiffRow]], Optional[dict[tuple, MergeChoice]]]] = None,
) -> dict:
    """Liest und importiert eine Notifier-NF30-`*.UDF`-Datei."""
    config = NF30Config(udf_file)
    return import_config(db, config, mode=mode, merge_callback=merge_callback)