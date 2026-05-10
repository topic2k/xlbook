# -*- coding: utf-8 -*-
"""Smoke-Tests fuer Netzteil <-> Modul-Eingang-Verknuepfung."""
import os
import tempfile

import pytest

from atl.components.db import ComponentsDB, FIELD_SCHEMA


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


def test_schema_uses_eingang_id(db):
    keys = [k for (k, _l, _t, _c) in FIELD_SCHEMA['netzteil']]
    assert 'eingang_id' in keys
    assert 'modul_id' not in keys


def test_link_netzteil_to_modul_eingang(db):
    bmz = db.add_component('bmz', 'BMZ 1')
    nt = db.add_component('netzteil', 'NT 1')
    modul = db.add_component('modul', 'Modul 1', parent_id=bmz)
    eingang = db.add_component('eingang', 'Eingang 1',
                               parent_id=modul, position=0)
    db.set_prop(eingang, 'gruppennummer', '14')
    db.set_prop(eingang, 'meldernummer', '1')

    db.set_prop(nt, 'eingang_id', str(eingang))
    assert db.get_linked_eingang_id(nt) == eingang
    assert db.get_linked_netzteil_id_for_eingang(eingang) == nt

    rows = db.list_modul_eingaenge()
    ids = [r[0] for r in rows]
    assert eingang in ids
    row = next(r for r in rows if r[0] == eingang)
    # meldertext ist im Eingang-Schema nicht vorhanden -> ''.
    assert row == (eingang, 14, 1, '', 'Modul 1')


def test_eingang_outside_modul_not_listed(db):
    # Eingang direkt unter BMZ (kein Modul-Parent) -> nicht verlinkbar.
    bmz = db.add_component('bmz', 'BMZ 1')
    e = db.add_component('eingang', 'Lose', parent_id=bmz, position=0)
    rows = db.list_modul_eingaenge()
    assert all(r[0] != e for r in rows)
    # Auch get_linked_eingang_id darf solche IDs nicht akzeptieren.
    nt = db.add_component('netzteil', 'NT')
    db.set_prop(nt, 'eingang_id', str(e))
    assert db.get_linked_eingang_id(nt) is None
