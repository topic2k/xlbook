# -*- coding: utf-8 -*-
#
# Copyright (C) 2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Importer fuer Komponenten aus Esser-IQ8-Topologie-`*.xml`-Dateien."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from lxml import etree

from ..db import ComponentsDB
from ... import const
from ...devices.Esser_IQ8 import DEVICE_TYPES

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


_IQ8_MODUL_PREFIXES = ('eK ',)
_IQ8_MODUL_TYPES = {'TAL'}


def _text(element: Optional[etree._Element], xpath: str, default: str = '') -> str:
    if element is None:
        return default
    value = element.findtext(xpath)
    if value is None:
        return default
    return str(value).strip()


def _int_or_none(value):
    try:
        text = str(value).strip()
        if not text:
            return None
        return int(text)
    except (TypeError, ValueError):
        return None


def _device_type(raw_type: str) -> str:
    raw_type = (raw_type or '').strip()
    return DEVICE_TYPES.get(raw_type, raw_type)


def _is_module(raw_type: str, typ: str, device: etree._Element) -> bool:
    if device.find('InputZones') is not None or device.find('ControlZones') is not None:
        return True
    if raw_type in _IQ8_MODUL_TYPES:
        return True
    return typ.startswith(_IQ8_MODUL_PREFIXES)


def _panel_ring_number(panel_number: Optional[int], loop_number: Optional[int]) -> int:
    if panel_number is not None and loop_number is not None:
        return _int_or_none(f'{panel_number}{loop_number}') or loop_number
    return loop_number or 1


def _group_labels(root: etree._Element) -> dict[int, str]:
    labels: dict[int, str] = {}
    groups = root.find('DetectorZones')
    if groups is None:
        return labels
    for item in groups:
        number = _int_or_none(item.findtext('Number'))
        label = _text(item, 'Label')
        if number is not None and label:
            labels[number] = label
    return labels


def _bmz_name(panel: etree._Element, fallback_label: str = '') -> str:
    panel_number = _text(panel, 'PanelNumber') or '1'
    if fallback_label:
        return f'{fallback_label} Zentrale {panel_number}'
    panel_type = str(panel.get('Type') or 'IQ8control').strip() or 'IQ8control'
    return f'{panel_type} {panel_number}'


def _channel_snapshot(kind: str, item: etree._Element, number_tag: str, position: int) -> ComponentSnapshot:
    channel_number = _int_or_none(item.findtext(number_tag))
    zone_number = _int_or_none(item.findtext('Number'))
    label = _text(item, 'Label')
    fallback = 'Eingang' if kind == const.KIND_EINGANG else 'Ausgang'
    name = label or f'{fallback} {channel_number or position + 1}'
    return ComponentSnapshot(
        kind, name, position=position,
        props=_prop_map(kind, {
            const.KEY_FUNKTION: label,
            const.KEY_GRUPPENNUMMER: zone_number,
            const.KEY_MELDERNUMMER: channel_number,
        })
    )


def build_import_snapshot(
    panel: etree._Element,
    zone_labels: Optional[dict[int, str]] = None,
    fallback_label: str = '',
) -> tuple[ComponentSnapshot, dict[tuple[str, int], str]]:
    """Erzeugt einen Komponenten-Snapshot aus einem IQ8-`PanelData`-Knoten."""
    panel_type = str(panel.get('Type') or 'IQ8control').strip() or 'IQ8control'
    panel_number = _int_or_none(_text(panel, 'PanelNumber'))
    root = ComponentSnapshot(
        const.KIND_BMZ, _bmz_name(panel, fallback_label), props=_prop_map(const.KIND_BMZ, {
            const.KEY_HERSTELLER: 'Esser',
            const.KEY_MODELL: panel_type,
        })
    )
    zones = zone_labels or {}
    zone_texts: dict[tuple[str, int], str] = {}
    per_ring: dict[int, list[etree._Element]] = {}

    for device in panel.findall('Device'):
        loop_number = _int_or_none(_text(device, 'LoopNumber'))
        ring_number = _panel_ring_number(panel_number, loop_number)
        per_ring.setdefault(ring_number, []).append(device)

    for ring_pos, ring_number in enumerate(sorted(per_ring)):
        ring = ComponentSnapshot(const.KIND_RING, f'Ring {ring_number}', position=ring_pos)
        root.children.append(ring)

        devices = sorted(
            per_ring[ring_number],
            key=lambda d: (_int_or_none(_text(d, 'PositionOnLoop')) or 0),
        )
        for device_pos, device in enumerate(devices):
            raw_type = _text(device, 'Type')
            typ = _device_type(raw_type)
            detector_zone = device.find('DetectorZone')
            group_number = _int_or_none(_text(detector_zone, 'Number'))
            detector_number = _int_or_none(_text(detector_zone, 'DeviceNumber'))
            address = _int_or_none(_text(device, 'PositionOnLoop'))
            label = _text(device, 'Label')
            is_module = _is_module(raw_type, typ, device)

            if is_module:
                name = label or f'Modul {address or device_pos + 1}'
                node = ComponentSnapshot(
                    const.KIND_MODUL, name, position=device_pos,
                    props=_prop_map(const.KIND_MODUL, {
                        const.KEY_TYP: typ,
                        const.KEY_HARDWAREADRESSE: address,
                        const.KEY_GRUPPENNUMMER: group_number,
                        const.KEY_MELDERNUMMER: detector_number if detector_number else address,
                        const.KEY_MELDERTEXT: label,
                    })
                )
                inputs = device.find('InputZones')
                if inputs is not None:
                    for pos, item in enumerate(inputs):
                        node.children.append(_channel_snapshot(const.KIND_EINGANG, item, 'InputNumber', pos))
                controls = device.find('ControlZones')
                if controls is not None:
                    offset = len(node.children)
                    for pos, item in enumerate(controls):
                        node.children.append(_channel_snapshot(const.KIND_AUSGANG, item, 'OutputNumber', offset + pos))
                ring.children.append(node)
                if group_number is not None and zones.get(group_number):
                    zone_texts[(const.KIND_MODUL, group_number)] = zones[group_number]
                continue

            name = label or f'Melder {address or device_pos + 1}'
            ring.children.append(ComponentSnapshot(
                const.KIND_MELDER, name, position=device_pos,
                props=_prop_map(const.KIND_MELDER, {
                    const.KEY_TYP: typ,
                    const.KEY_HARDWAREADRESSE: address,
                    const.KEY_GRUPPENNUMMER: group_number,
                    const.KEY_MELDERNUMMER: detector_number if detector_number else address,
                    const.KEY_MELDERTEXT: label,
                })
            ))
            if group_number is not None and zones.get(group_number):
                zone_texts[(const.KIND_MELDER, group_number)] = zones[group_number]

        ring.children.sort(key=lambda child: child.position)
    return root, zone_texts


def build_import_snapshots(xml_file: str) -> list[tuple[ComponentSnapshot, dict[tuple[str, int], str]]]:
    """Liest eine IQ8-Topologie-XML und erzeugt Snapshots fuer alle Zentralen."""
    topo = etree.parse(xml_file)
    root = topo.getroot()
    if root.tag != 'TopologyImportExport':
        raise ValueError('Die Datei enthält keine IQ8-Topologiedaten.')
    labels = _group_labels(root)
    fallback = Path(xml_file).stem
    panels = root.findall('PanelData')
    return [build_import_snapshot(panel, labels, fallback) for panel in panels]


def import_xml(
    db: ComponentsDB,
    xml_file: str,
    mode: str = 'append',
    merge_callback: Optional[Callable[[str, list[BMZDiffRow]], Optional[dict[tuple, MergeChoice]]]] = None,
) -> dict:
    """Importiert eine Esser-IQ8-Topologie-`*.xml` in die Komponenten-DB."""
    stats = {
        const.KIND_BMZ: 0, 'ringe': 0, const.KIND_MELDER: 0, 'module': 0,
        'replaced': 0, 'unchanged': 0, 'unchanged_names': [],
    }
    snapshots = build_import_snapshots(xml_file)
    if not snapshots:
        return stats

    g_nt = _root_group(db, 'Netzteile', position=0)
    g_bmz = _root_group(db, "BMZ's", position=1)

    for import_snapshot, import_zones in snapshots:
        bmz_name = import_snapshot.name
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