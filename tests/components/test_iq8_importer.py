# -*- coding: utf-8 -*-
import os
import tempfile

import pytest

from atl.components.db import ComponentsDB
from atl.components.importers.iq8 import build_import_snapshots, import_xml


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


@pytest.fixture
def iq8_xml(tmp_path):
    path = tmp_path / 'Testanlage_Topologie.xml'
    path.write_text(
        '''<?xml version="1.0" encoding="utf-8"?>
<TopologyImportExport>
  <PanelData Type="IQ8controlC">
    <PanelNumber>1</PanelNumber>
    <Device>
      <Type>DO</Type>
      <Label>Rauchmelder Büro</Label>
      <SerialNumber>12345</SerialNumber>
      <DetectorZone>
        <Number>2</Number>
        <DeviceNumber>4</DeviceNumber>
      </DetectorZone>
      <LoopNumber>3</LoopNumber>
      <PositionOnLoop>7</PositionOnLoop>
    </Device>
    <Device>
      <Type>T4G2R</Type>
      <Label>Koppler Technik</Label>
      <SerialNumber>67890</SerialNumber>
      <DetectorZone>
        <Number>300</Number>
        <DeviceNumber>1</DeviceNumber>
      </DetectorZone>
      <LoopNumber>3</LoopNumber>
      <PositionOnLoop>8</PositionOnLoop>
      <InputZones>
        <InputZone>
          <Number>100</Number>
          <InputNumber>1</InputNumber>
          <Label>NT Sammelstörung</Label>
        </InputZone>
      </InputZones>
      <ControlZones>
        <ControlZone>
          <Number>400</Number>
          <OutputNumber>2</OutputNumber>
          <Label>Abschaltung Klima</Label>
        </ControlZone>
      </ControlZones>
    </Device>
  </PanelData>
  <DetectorZones>
    <Zone>
      <Number>2</Number>
      <Label>Büro</Label>
    </Zone>
    <Zone>
      <Number>300</Number>
      <Label>Koppler Ring 13</Label>
    </Zone>
  </DetectorZones>
</TopologyImportExport>
''',
        encoding='utf-8',
    )
    return path


def _bmz_id(db, name='Testanlage_Topologie Zentrale 1'):
    bmz_group = next(cid for cid, kind, n, _pos in db.get_roots()
                     if kind == 'group' and n == "BMZ's")
    return next(cid for cid, kind, n, _pos in db.get_children(bmz_group)
                if kind == 'bmz' and n == name)


def _props(db, component_id):
    return {key: value for key, _dtype, value, _choices, _pos in db.get_props(component_id)}


def test_build_import_snapshots_maps_iq8_topology(iq8_xml):
    snapshots = build_import_snapshots(str(iq8_xml))

    assert len(snapshots) == 1
    root, zones = snapshots[0]
    assert root.name == 'Testanlage_Topologie Zentrale 1'
    assert root.props['hersteller'] == ('text', 'Esser', None)
    assert root.props['modell'] == ('text', 'IQ8controlC', None)
    ring = root.children[0]
    assert ring.name == 'Ring 13'
    melder = ring.children[0]
    modul = ring.children[1]
    assert melder.kind == 'melder'
    assert melder.props['typ'] == ('text', 'OPT', None)
    assert melder.props['hardwareadresse'] == ('int', '7', None)
    assert modul.kind == 'modul'
    assert modul.props['typ'] == ('text', 'eK 4G2R', None)
    assert modul.children[0].kind == 'eingang'
    assert modul.children[0].props['funktion'] == ('text', 'NT Sammelstörung', None)
    assert modul.children[1].kind == 'ausgang'
    assert modul.children[1].props['meldernummer'] == ('int', '2', None)
    assert zones == {
        ('melder', 2): 'Büro',
        ('modul', 300): 'Koppler Ring 13',
    }


def test_import_xml_writes_iq8_components(db, iq8_xml):
    stats = import_xml(db, str(iq8_xml))

    bmz = _bmz_id(db)
    ring = next(cid for cid, kind, _n, _pos in db.get_children(bmz)
                if kind == 'ring')
    ring_children = list(db.get_children(ring))
    first_melder = next(row for row in ring_children if row[1] == 'melder')
    first_modul = next(row for row in ring_children if row[1] == 'modul')
    modul_children = list(db.get_children(first_modul[0]))

    assert stats['bmz'] == 1
    assert stats['ringe'] == 1
    assert stats['melder'] == 1
    assert stats['module'] == 1
    assert [row[1] for row in ring_children] == ['melder', 'modul']
    assert _props(db, first_melder[0])['meldertext'] == 'Rauchmelder Büro'
    assert _props(db, first_modul[0])['hardwareadresse'] == '8'
    assert [row[1] for row in modul_children] == ['eingang', 'ausgang']
    assert _props(db, modul_children[0][0])['gruppennummer'] == '100'
    assert _props(db, modul_children[1][0])['funktion'] == 'Abschaltung Klima'
    assert db.get_zone_text(bmz, 'melder', 2) == 'Büro'
    assert db.get_zone_text(bmz, 'modul', 300) == 'Koppler Ring 13'