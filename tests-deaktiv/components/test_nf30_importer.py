# -*- coding: utf-8 -*-
import os
import tempfile
from types import SimpleNamespace
from typing import cast

import pytest

from atl.components.db import ComponentsDB
from atl.components.importers.nf30 import build_import_snapshot, import_config
from atl.devices.Notifier_NF30.db_reader import NF30Config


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
        object_name='Objekt NF30',
        bmz_type='NF30(-S)',
        group_text=['Gruppe 1', '', 'Gruppe 3'],
        sensors=[
            {'Adresse': 1, 'Beschreibung': 'Rauchmelder Büro', 'Gruppe': 1, 'Typ': 'OPT'},
            {'Adresse': 2, 'Beschreibung': '', 'Gruppe': 3, 'Typ': 'TH'},
        ],
        modules=[
            {'Adresse': 10, 'Beschreibung': 'Eingangsmodul', 'Gruppe': 3, 'Typ': 'AUX'},
        ],
    )


def _bmz_id(db, name='Objekt NF30'):
    bmz_group = next(cid for cid, kind, n, _pos in db.get_roots()
                     if kind == 'group' and n == "BMZ's")
    return next(cid for cid, kind, n, _pos in db.get_children(bmz_group)
                if kind == 'bmz' and n == name)


def _child_group(db, parent_id, name):
    return next(cid for cid, kind, n, _pos in db.get_children(parent_id)
                if kind == 'group' and n == name)


def _props(db, component_id):
    return {key: value for key, _dtype, value, _choices, _pos in db.get_props(component_id)}


def test_build_import_snapshot_maps_nf30_sensors_and_modules():
    root, zones = build_import_snapshot(_config())

    assert root.name == 'Objekt NF30'
    assert root.props['modell'] == ('text', 'NF30(-S)', None)
    ring = root.children[0]
    melder_group = ring.children[0]
    modul_group = ring.children[1]
    assert melder_group.name == 'Melder'
    assert modul_group.name == 'Module'
    assert melder_group.children[0].name == 'Rauchmelder Büro'
    assert melder_group.children[0].props['hardwareadresse'] == ('int', '1', None)
    assert melder_group.children[1].name == 'Melder 2'
    assert modul_group.children[0].props['typ'] == ('text', 'AUX', None)
    assert zones == {
        ('melder', 1): 'Gruppe 1',
        ('melder', 3): 'Gruppe 3',
        ('modul', 1): 'Gruppe 1',
        ('modul', 3): 'Gruppe 3',
    }


def test_import_config_writes_nf30_components(db):
    stats = import_config(db, _config())

    bmz = _bmz_id(db)
    ring = next(cid for cid, kind, _n, _pos in db.get_children(bmz)
                if kind == 'ring')
    melder_group = _child_group(db, ring, 'Melder')
    modul_group = _child_group(db, ring, 'Module')
    first_melder = next(row for row in db.get_children(melder_group) if row[1] == 'melder')
    first_modul = next(row for row in db.get_children(modul_group) if row[1] == 'modul')

    assert stats['bmz'] == 1
    assert stats['ringe'] == 1
    assert stats['melder'] == 2
    assert stats['module'] == 1
    assert _props(db, first_melder[0])['meldertext'] == 'Rauchmelder Büro'
    assert _props(db, first_modul[0])['hardwareadresse'] == '10'
    assert db.get_zone_text(bmz, 'melder', 1) == 'Gruppe 1'
    assert db.get_zone_text(bmz, 'modul', 3) == 'Gruppe 3'


def test_import_config_ignores_invalid_nf30_config(db):
    stats = import_config(db, _config(valid=False))

    assert stats['bmz'] == 0
    assert stats['melder'] == 0
    assert not any(row[1] == 'bmz' for row in db.get_roots())


def test_nf30_reader_byte_value_accepts_python3_bytes():
    reader = cast(NF30Config, object.__new__(NF30Config))
    reader.sensors = []
    reader.update_sensors([{
        'Adresse': 1,
        'Beschreibung': 'Melder',
        'Gruppe': 1,
        'Typ': b'\x02',
        'Feuer': b'\x32',
        'Tag': b'\x28',
        'WA': b'\x00',
        'WT': b'\x00',
        'Steuerm.-Eintrag': b'\x00' * 8,
        'Protokoll': b'\x00',
        'App.Num.': 0,
        'Parallelanz.': '-',
    }])

    assert reader.sensors[0]['Typ'] == 'OPT'
    assert reader.sensors[0]['Feuer'] == '50%'
    assert reader.sensors[0]['Tag'] == '40%'