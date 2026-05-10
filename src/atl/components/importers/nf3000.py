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

from typing import Optional

from ..db import ComponentsDB, FIELD_SCHEMA

# Konstanten der Tupel aus NF3000Config.get_elements_from_panel:
# (mg, em, untergruppe, typ, ring, adr, em_text)
_MG = 0
_EM = 1
_UGRP = 2
_TYP = 3
_LOOP = 4
_ADR = 5
_TEXT = 6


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
        return 'melder'
    t = physical_type.strip().lower()
    for h in _MELDER_HINTS:
        if h in t:
            return 'melder'
    for h in _MODUL_HINTS:
        if h in t:
            return 'modul'
    # Default: als Melder behandeln (haeufiger in NF3000-Daten).
    return 'melder'  # TODO: Einen Fehler melden und Benutzer darauf hinweisen.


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
        if kind == 'group' and n == name:
            return int(cid)
    return db.add_component('group', name, position=position)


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


def import_panels(db: ComponentsDB, sheets: dict, mode: str = 'append') -> dict:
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
    stats = {'bmz': 0, 'ringe': 0, 'melder': 0, 'module': 0, 'replaced': 0}

    g_nt = _root_group(db, 'Netzteile', position=0)
    g_bmz = _root_group(db, "BMZ's", position=1)

    for label, payload in sheets.items():
        elements, zones = payload
        bmz_name = label or 'BMZ'

        # Modus-spezifische Behandlung bei Namenskollision.
        existing_bmz = _find_child(db, g_bmz, 'bmz', bmz_name)
        if existing_bmz is not None:
            if mode == 'overwrite':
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
                while _find_child(db, g_bmz, 'bmz', f'{bmz_name} ({idx})') is not None:
                    idx += 1
                bmz_name = f'{bmz_name} ({idx})'

        # Leeres Netzteil anlegen und mit der BMZ verlinken.
        nt_pos = db.count_siblings_of_kind(g_nt, 'netzteil')
        nt_id = db.add_component(
            'netzteil',
            f'Netzteil {bmz_name}',
            parent_id=g_nt,
            position=nt_pos,
            props=_props('netzteil', {}),
        )

        # BMZ anlegen.
        bmz_pos = db.count_siblings_of_kind(g_bmz, 'bmz')
        bmz_id = db.add_component(
            'bmz',
            bmz_name,
            parent_id=g_bmz,
            position=bmz_pos,
            props=_props('bmz', {
                'hersteller': 'Notifier',
                'modell': 'NF3000',
                'netzteil_id': nt_id,
            }),
        )
        stats['bmz'] += 1

        # Elemente nach Ring gruppieren.
        per_ring: dict[int, list] = {}
        for el in elements:
            try:
                ring_no = int(el[_LOOP])
            except (TypeError, ValueError):
                ring_no = 1
            per_ring.setdefault(ring_no, []).append(el)

        for ring_no in sorted(per_ring.keys()):
            ring_id = db.add_component(
                'ring', f'Ring {ring_no}',
                parent_id=bmz_id,
                position=ring_no - 1,
                props=[],
            )
            stats['ringe'] += 1

            g_melder_id: Optional[int] = None
            g_modul_id: Optional[int] = None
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

                if kind == 'melder':
                    if g_melder_id is None:
                        g_melder_id = db.add_component(
                            'group', 'Melder', parent_id=ring_id, position=0,
                        )
                    name = em_text.strip() or f'Melder {melder_pos + 1}'
                    db.add_component(
                        'melder', name,
                        parent_id=g_melder_id, position=melder_pos,
                        props=_props('melder', {
                            'typ': phys,
                            'gruppennummer': mg,
                            'meldernummer': em if em else adr,
                            'meldertext': em_text,
                        }),
                    )
                    if gruppentext:
                        try:
                            db.set_zone_text(bmz_id, 'melder', int(mg), gruppentext)
                        except (TypeError, ValueError):
                            pass
                    melder_pos += 1
                    stats['melder'] += 1
                else:
                    if g_modul_id is None:
                        g_modul_id = db.add_component(
                            'group', 'Module', parent_id=ring_id, position=1,
                        )
                    name = em_text.strip() or f'Modul {modul_pos + 1}'
                    norm_typ = _normalize_modul_typ(phys)
                    db.add_component(
                        'modul', name,
                        parent_id=g_modul_id, position=modul_pos,
                        props=_props('modul', {
                            'typ': norm_typ,
                            'gruppennummer': mg,
                            'meldernummer': em if em else adr,
                            'meldertext': em_text,
                        }),
                    )
                    if gruppentext:
                        try:
                            db.set_zone_text(bmz_id, 'modul', int(mg), gruppentext)
                        except (TypeError, ValueError):
                            pass
                    modul_pos += 1
                    stats['module'] += 1

    return stats
