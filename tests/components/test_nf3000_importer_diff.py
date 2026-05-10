# -*- coding: utf-8 -*-
import os
import tempfile

import pytest

from atl.components.db import ComponentsDB
from atl.components.importers.nf3000 import (
    BMZDiffRow,
    ComponentSnapshot,
    MERGE_EXISTING,
    MERGE_IMPORT,
    MergeChoice,
    diff_snapshots,
    import_panels,
)


@pytest.fixture
def db():
    fd, path = tempfile.mkstemp(suffix='.sqlite3')
    os.close(fd)
    d = ComponentsDB(path)
    yield d
    d.close()
    try:
        os.unlink(path)
    except OSError:
        pass


def _sheet(meldertext: str, gruppentext: str):
    return [[(1, 1, None, 'Optisch', 1, 1, meldertext)], {1: gruppentext}]


def _bmz_id(db, name='BMZ 1'):
    bmz_group = next(cid for cid, kind, n, _pos in db.get_roots()
                     if kind == 'group' and n == "BMZ's")
    return next(cid for cid, kind, n, _pos in db.get_children(bmz_group)
                if kind == 'bmz' and n == name)


def _first_melder(db, bmz_id):
    ring = next(cid for cid, kind, _n, _pos in db.get_children(bmz_id)
                if kind == 'ring')
    melder_group = next(cid for cid, kind, n, _pos in db.get_children(ring)
                        if kind == 'group' and n == 'Melder')
    return next(row for row in db.get_children(melder_group)
                if row[1] == 'melder')


def _first_modul(db, bmz_id):
    ring = next(cid for cid, kind, _n, _pos in db.get_children(bmz_id)
                if kind == 'ring')
    modul_group = next(cid for cid, kind, n, _pos in db.get_children(ring)
                       if kind == 'group' and n == 'Module')
    return next(row for row in db.get_children(modul_group)
                if row[1] == 'modul')


def _props(db, component_id):
    return {key: value for key, _dtype, value, _choices, _pos in db.get_props(component_id)}


def test_import_stores_hardware_address_for_melder_and_module(db):
    sheet = [
        [
            (1, 7, None, 'Optisch', 1, 42, 'Melder HW'),
            (2, 8, None, 'AUX', 1, 43, 'Modul HW'),
        ],
        {},
    ]

    import_panels(db, {'BMZ 1': sheet})

    bmz = _bmz_id(db)
    melder = _first_melder(db, bmz)
    modul = _first_modul(db, bmz)
    assert _props(db, melder[0])['hardwareadresse'] == '42'
    assert _props(db, modul[0])['hardwareadresse'] == '43'


def test_duplicate_bmz_can_keep_existing_values(db):
    import_panels(db, {'BMZ 1': _sheet('Alter Melder', 'Alte Gruppe')})
    captured = []

    def merge_callback(_bmz_name: str, rows: list[BMZDiffRow]) -> dict[tuple, MergeChoice]:
        captured.extend(rows)
        choices: dict[tuple, MergeChoice] = {}
        for row in rows:
            choices[row.key] = MERGE_EXISTING
        return choices

    stats = import_panels(
        db,
        {'BMZ 1': _sheet('Neuer Melder', 'Neue Gruppe')},
        merge_callback=merge_callback,
    )

    bmz = _bmz_id(db)
    melder = _first_melder(db, bmz)
    assert stats['bmz'] == 1
    assert stats['replaced'] == 1
    assert captured
    assert melder[2] == 'Alter Melder'
    assert db.get_zone_text(bmz, 'melder', 1) == 'Alte Gruppe'


def test_duplicate_bmz_can_take_imported_values(db):
    import_panels(db, {'BMZ 1': _sheet('Alter Melder', 'Alte Gruppe')})

    def merge_callback(_bmz_name: str, rows: list[BMZDiffRow]) -> dict[tuple, MergeChoice]:
        choices: dict[tuple, MergeChoice] = {}
        for row in rows:
            choices[row.key] = MERGE_IMPORT
        return choices

    stats = import_panels(
        db,
        {'BMZ 1': _sheet('Neuer Melder', 'Neue Gruppe')},
        merge_callback=merge_callback,
    )

    bmz = _bmz_id(db)
    melder = _first_melder(db, bmz)
    assert stats['bmz'] == 1
    assert stats['replaced'] == 1
    assert melder[2] == 'Neuer Melder'
    assert db.get_zone_text(bmz, 'melder', 1) == 'Neue Gruppe'


def test_duplicate_bmz_with_equal_data_is_counted_as_unchanged(db):
    import_panels(db, {'BMZ 1': _sheet('Melder', 'Gruppe')})

    def merge_callback(_bmz_name: str, _rows: list[BMZDiffRow]) -> dict[tuple, MergeChoice]:
        raise AssertionError('Bei gleichen Daten darf kein Merge-Dialog angefordert werden')

    stats = import_panels(
        db,
        {'BMZ 1': _sheet('Melder', 'Gruppe')},
        merge_callback=merge_callback,
    )

    bmz_group = next(cid for cid, kind, n, _pos in db.get_roots()
                     if kind == 'group' and n == "BMZ's")
    bmz_children = [row for row in db.get_children(bmz_group) if row[1] == 'bmz']
    assert stats['bmz'] == 0
    assert stats['replaced'] == 0
    assert stats['unchanged'] == 1
    assert stats['unchanged_names'] == ['BMZ 1']
    assert len(bmz_children) == 1


def test_diff_ignores_internal_component_positions():
    imported = ComponentSnapshot('bmz', 'Biebelhausen', position=0)
    existing = ComponentSnapshot('bmz', 'Biebelhausen', position=3)

    rows = diff_snapshots(imported, {}, existing, {})

    assert rows == []


def test_diff_matches_detectors_by_ring_and_hardware_address():
    imported = ComponentSnapshot('bmz', 'BMZ 1')
    imported_ring = ComponentSnapshot('ring', 'Ring 1', position=0)
    imported_group = ComponentSnapshot('group', 'Melder', position=0)
    imported_group.children.extend([
        ComponentSnapshot(
            'melder', 'Melder A', position=0,
            props={'hardwareadresse': ('int', '5', None), 'meldertext': ('text', 'Import 5', None)},
        ),
        ComponentSnapshot(
            'melder', 'Melder B', position=1,
            props={'hardwareadresse': ('int', '6', None), 'meldertext': ('text', 'Import 6', None)},
        ),
    ])
    imported_ring.children.append(imported_group)
    imported.children.append(imported_ring)

    existing = ComponentSnapshot('bmz', 'BMZ 1')
    existing_ring = ComponentSnapshot('ring', 'Ring 1', position=0)
    existing_group = ComponentSnapshot('group', 'Melder', position=0)
    existing_group.children.extend([
        ComponentSnapshot(
            'melder', 'Alter Melder B', position=0,
            props={'hardwareadresse': ('int', '6', None), 'meldertext': ('text', 'Bestand 6', None)},
        ),
        ComponentSnapshot(
            'melder', 'Alter Melder A', position=1,
            props={'hardwareadresse': ('int', '5', None), 'meldertext': ('text', 'Bestand 5', None)},
        ),
    ])
    existing_ring.children.append(existing_group)
    existing.children.append(existing_ring)

    rows = diff_snapshots(imported, {}, existing, {})

    row_by_label = {row.label: row for row in rows}
    label = 'BMZ 1 > Ring 1 > Melder > Hardwareadresse 5 > meldertext'
    assert label in row_by_label
    assert row_by_label[label].import_value == 'Import 5'
    assert row_by_label[label].existing_value == 'Bestand 5'
    assert not any(row.key[0] == 'component' for row in rows)