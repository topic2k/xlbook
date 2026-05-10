# -*- coding: utf-8 -*-
import os
import tempfile
from types import SimpleNamespace

import pytest

from atl.components.db import ComponentsDB
from atl.components.importers.morley import build_import_snapshot, import_config
from atl.devices.Morley_IAS.db_reader import MorleyDXcConfig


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


def _config(valid=True):
    return SimpleNamespace(
        is_valid=lambda: valid,
        projekt='Projekt Morley',
        objekt='Objekt A',
        ort='',
        DEVICE_TYPES=MorleyDXcConfig.DEVICE_TYPES,
        INPUT_ACTION=MorleyDXcConfig.INPUT_ACTION,
        gruppentexte={3: 'Büro', 4: 'Technik'},
        devices=[
            {
                'loop': 1,
                'adr': 5,
                'cat': 0,
                'type': 2,
                'label': '',
                'inputs': [
                    {'group': 3, 'ref': 1, 'label': 'Rauchmelder Büro'},
                ],
                'outputs': [],
            },
            {
                'loop': 1,
                'adr': 10,
                'cat': 1,
                'type': 5,
                'label': 'AUX Modul',
                'inputs': [
                    {'group': 4, 'ref': 2, 'label': 'Eingang Sprinkler', 'action': 3},
                ],
                'outputs': [
                    {'group': 4, 'ref': 3, 'label': 'Ausgang Sirene'},
                ],
            },
        ],
    )


def _bmz_id(db, name='Projekt Morley, Objekt A'):
    bmz_group = next(cid for cid, kind, n, _pos in db.get_roots()
                     if kind == 'group' and n == "BMZ's")
    return next(cid for cid, kind, n, _pos in db.get_children(bmz_group)
                if kind == 'bmz' and n == name)


def _child_group(db, parent_id, name):
    return next(cid for cid, kind, n, _pos in db.get_children(parent_id)
                if kind == 'group' and n == name)


def _props(db, component_id):
    return {key: value for key, _dtype, value, _choices, _pos in db.get_props(component_id)}


def test_build_import_snapshot_maps_morley_devices_and_io():
    root, zones = build_import_snapshot(_config())

    assert root.name == 'Projekt Morley, Objekt A'
    assert root.props['hersteller'] == ('text', 'Morley IAS', None)
    assert root.props['modell'] == ('text', 'DXc', None)
    ring = root.children[0]
    melder_group = ring.children[0]
    modul_group = ring.children[1]
    melder = melder_group.children[0]
    modul = modul_group.children[0]

    assert ring.name == 'Ring 1'
    assert melder.name == 'Rauchmelder Büro'
    assert melder.props['typ'] == ('text', 'OPT', None)
    assert melder.props['hardwareadresse'] == ('int', '5', None)
    assert modul.name == 'Eingang Sprinkler'
    assert modul.props['typ'] == ('text', 'AUX', None)
    assert modul.children[0].kind == 'eingang'
    assert modul.children[0].name == 'Eingang Sprinkler'
    assert modul.children[0].props['funktion'] == ('text', 'Alarm', None)
    assert modul.children[1].kind == 'ausgang'
    assert modul.children[1].name == 'Ausgang Sirene'
    assert zones == {
        ('melder', 3): 'Büro',
        ('melder', 4): 'Technik',
        ('modul', 3): 'Büro',
        ('modul', 4): 'Technik',
    }


def test_import_config_writes_morley_components(db):
    stats = import_config(db, _config())

    bmz = _bmz_id(db)
    ring = next(cid for cid, kind, _n, _pos in db.get_children(bmz)
                if kind == 'ring')
    melder_group = _child_group(db, ring, 'Melder')
    modul_group = _child_group(db, ring, 'Module')
    first_melder = next(row for row in db.get_children(melder_group) if row[1] == 'melder')
    first_modul = next(row for row in db.get_children(modul_group) if row[1] == 'modul')
    modul_children = db.get_children(first_modul[0])

    assert stats['bmz'] == 1
    assert stats['ringe'] == 1
    assert stats['melder'] == 1
    assert stats['module'] == 1
    assert _props(db, first_melder[0])['meldertext'] == 'Rauchmelder Büro'
    assert _props(db, first_modul[0])['hardwareadresse'] == '10'
    assert [row[1] for row in modul_children] == ['eingang', 'ausgang']
    assert db.get_zone_text(bmz, 'melder', 3) == 'Büro'
    assert db.get_zone_text(bmz, 'modul', 4) == 'Technik'


def test_import_config_ignores_invalid_morley_config(db):
    stats = import_config(db, _config(valid=False))

    assert stats['bmz'] == 0
    assert stats['melder'] == 0
    assert not any(row[1] == 'bmz' for row in db.get_roots())