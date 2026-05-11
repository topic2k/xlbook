# -*- coding: utf-8 -*-
"""Regressionstests fuer Komponenten-Tree-Navigation."""

from atl.components.db import ComponentsDB, FIELD_SCHEMA, component_preset_values
from atl.gui.componentspage import ComponentsPage, _detect_import_device, _label_for


def test_detect_import_device_for_mdb_case_insensitive():
    assert _detect_import_device(r'C:\Import\anlage.MDB') == 'NF3000'


def test_detect_import_device_for_unknown_suffix():
    assert _detect_import_device(r'C:\Import\anlage.xlsx') is None


class _TreeItem:
    def __init__(self, data=None, children=None):
        self.data = data
        self.children = children or []
        self.expanded = False
        self.texts = {}
        for child in self.children:
            child.parent = self
        self.parent = None

    def IsOk(self):
        return True


class _Tree:
    def __init__(self, root):
        self.root = root
        self.root.parent = None
        self.ensured = []
        self.selected = []
        self.focus_count = 0

    def GetRootItem(self):
        return self.root

    def DeleteAllItems(self):
        self.root.children.clear()

    def AppendItem(self, parent, _name):
        item = _TreeItem()
        item.parent = parent
        parent.children.append(item)
        return item

    def SetItemData(self, item, data):
        item.data = data

    def GetFirstChild(self, item):
        return item.children[0] if item.children else None

    def GetNextSibling(self, item):
        parent = item.parent or self._find_parent(self.root, item)
        if parent is None:
            return None
        idx = parent.children.index(item) + 1
        if idx >= len(parent.children):
            return None
        return parent.children[idx]

    def GetItemData(self, item):
        return item.data

    def SetItemText(self, item, column, text):
        item.texts[column] = text

    def Expand(self, item):
        item.expanded = True

    def Collapse(self, item):
        item.expanded = False

    def IsExpanded(self, item):
        return item.expanded

    def EnsureVisible(self, item):
        self.ensured.append(item)

    def Select(self, item):
        self.selected.append(item)

    def SetFocus(self):
        self.focus_count += 1

    def _find_parent(self, parent, item):
        if item in parent.children:
            return parent
        for child in parent.children:
            found = self._find_parent(child, item)
            if found is not None:
                return found
        return None


class _ComponentsDB:
    def __init__(self, props_by_id, roots=None, children_by_id=None,
                 prop_values=None, bmz_by_id=None):
        self.props_by_id = props_by_id
        self.roots = roots or []
        self.children_by_id = children_by_id or {}
        self.prop_values = prop_values or {}
        self.bmz_by_id = bmz_by_id or {}

    def get_props(self, component_id):
        props = self.props_by_id.get(component_id, {})
        return [
            (key, 'text', value, None, idx)
            for idx, (key, value) in enumerate(props.items())
        ]

    def get_zone_text_for_component(self, _component_id):
        return ''

    def get_linked_eingang_id(self, _component_id):
        return None

    def get_roots(self):
        return list(self.roots)

    def get_children(self, component_id):
        return list(self.children_by_id.get(component_id, []))

    def list_prop_values(self, key):
        return list(self.prop_values.get(key, []))

    def get_bmz_for_component(self, component_id):
        return self.bmz_by_id.get(component_id)


def _components_page(props_by_id):
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB(props_by_id)
    page._current_id = None
    page._current_kind = None
    page._COL_NAME = 0
    page._COL_ADR = 1
    page._COL_GNR = 2
    page._COL_MNR = 3
    page._COL_TYP = 4
    page._COL_MTEXT = 5
    page._COL_GTEXT = 6
    page._sort_column = None
    page._sort_ascending = True
    return page


def test_unknown_component_type_includes_assigned_bmz_context():
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB(
        {
            1: {'hersteller': 'Notifier', 'modell': 'NF3000'},
            100: {'typ': 'NEUER_TYP'},
        },
        bmz_by_id={100: 1},
    )

    unknown = page._unknown_component_props(100, 'melder')

    assert unknown == {
        'typ': 'NEUER_TYP',
        'zugeordnet_hersteller': 'Notifier',
        'zugeordnet_modell': 'NF3000',
        'komponentenart': 'Melder',
    }


def test_unknown_fire_periphery_manufacturer_includes_component_context():
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB({100: {'hersteller': 'Neuer Hersteller'}})

    unknown = page._unknown_component_props(100, 'schluesseldepot')

    assert unknown == {
        'hersteller': 'Neuer Hersteller',
        'komponentenart': 'Schlüsseldepot',
        'komponentenbereich': 'Feuerwehr-Peripherie',
    }


def test_esser_bmz_statistics_count_melder_and_modules_as_teilnehmer():
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB(
        {
            1: {'hersteller': 'Esser', 'modell': 'IQ8Control'},
            100: {'typ': 'IQ8Quad O'},
            101: {'typ': 'M710'},
            102: {'typ': 'IQ8Quad O'},
            103: {'typ': 'M720'},
        },
        children_by_id={
            1: [(10, 'ring', 'Ring 1', 0), (11, 'ring', 'Ring 2', 1)],
            10: [
                (100, 'melder', 'Melder 1', 0),
                (101, 'modul', 'Modul 1', 1),
            ],
            11: [
                (102, 'melder', 'Melder 2', 0),
                (103, 'modul', 'Modul 2', 1),
            ],
        },
    )

    columns, rows = page._build_bmz_statistics_data(1)

    assert columns == ['Kategorie', 'Typ', 'Gesamt', 'Ring 1', 'Ring 2']
    assert rows == [
        ('Teilnehmer', 'gesamt', 4, [2, 2]),
        ('Teilnehmer', 'IQ8Quad O', 2, [1, 1]),
        ('Teilnehmer', 'M710', 1, [1, 0]),
        ('Teilnehmer', 'M720', 1, [0, 1]),
    ]


def test_non_esser_bmz_statistics_keep_melder_and_modules_separate():
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB(
        {
            1: {'hersteller': 'Notifier', 'modell': 'NF3000'},
            100: {'typ': 'OPT'},
            101: {'typ': 'AUX'},
        },
        children_by_id={
            1: [(10, 'ring', 'Ring 1', 0)],
            10: [
                (100, 'melder', 'Melder 1', 0),
                (101, 'modul', 'Modul 1', 1),
            ],
        },
    )

    _columns, rows = page._build_bmz_statistics_data(1)

    assert rows == [
        ('Melder', 'gesamt', 1, [1]),
        ('Melder', 'OPT', 1, [1]),
        ('Module', 'gesamt', 1, [1]),
        ('Module', 'AUX', 1, [1]),
    ]


def test_esser_ring_statistics_count_melder_and_modules_as_teilnehmer():
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB(
        {
            1: {'hersteller': 'Esser', 'modell': 'IQ8Control'},
            100: {'typ': 'IQ8Quad O'},
            101: {'typ': 'M710'},
            102: {'typ': 'IQ8Quad O'},
        },
        children_by_id={
            10: [
                (100, 'melder', 'Melder 1', 0),
                (101, 'modul', 'Modul 1', 1),
                (102, 'melder', 'Melder 2', 2),
            ],
        },
        bmz_by_id={10: 1},
    )

    rows = page._build_subcomponent_statistics_data(
        10,
        page._ring_statistics_specs(10),
    )

    assert rows == [
        ('Teilnehmer', 'gesamt', 3),
        ('Teilnehmer', 'IQ8Quad O', 2),
        ('Teilnehmer', 'M710', 1),
    ]


def test_non_esser_ring_statistics_keep_melder_and_modules_separate():
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB(
        {
            1: {'hersteller': 'Notifier', 'modell': 'NF3000'},
            100: {'typ': 'OPT'},
            101: {'typ': 'AUX'},
        },
        children_by_id={
            10: [
                (100, 'melder', 'Melder 1', 0),
                (101, 'modul', 'Modul 1', 1),
            ],
        },
        bmz_by_id={10: 1},
    )

    rows = page._build_subcomponent_statistics_data(
        10,
        page._ring_statistics_specs(10),
    )

    assert rows == [
        ('Melder', 'gesamt', 1),
        ('Melder', 'OPT', 1),
        ('Module', 'gesamt', 1),
        ('Module', 'AUX', 1),
    ]


def test_root_add_selection_lists_real_components_not_group():
    page = _components_page({})

    assert page._allowed_kinds_for_selection() == [
        'bmz',
        'netzteil',
        'hauptmelder',
        'fibs',
        'schluesseldepot',
        'freischaltelement',
    ]
    assert 'group' not in page._allowed_kinds_for_selection()


def test_root_add_uses_matching_main_group(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        g_nt = db.add_component('group', 'Netzteile', position=0)
        g_bmz = db.add_component('group', "BMZ's", position=1)
        g_fw = db.add_component('group', 'Feuerwehr-Peripherie', position=2)
        page = ComponentsPage.__new__(ComponentsPage)
        page._db = db
        page._current_id = None
        page._current_kind = None

        assert page._parent_id_for_add('bmz') == g_bmz
        assert page._parent_id_for_add('netzteil') == g_nt
        assert page._parent_id_for_add('hauptmelder') == g_fw
        assert page._parent_id_for_add('fibs') == g_fw
        assert page._parent_id_for_add('schluesseldepot') == g_fw
        assert page._parent_id_for_add('freischaltelement') == g_fw
    finally:
        db.close()


def test_protected_main_groups_are_not_deleted(tmp_path, monkeypatch):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        protected_ids = [
            db.add_component('group', 'Netzteile', position=0),
            db.add_component('group', "BMZ's", position=1),
            db.add_component('group', 'Feuerwehr-Peripherie', position=2),
        ]
        nested_group = db.add_component(
            'group', 'Netzteile', parent_id=protected_ids[1], position=0,
        )
        page = ComponentsPage.__new__(ComponentsPage)
        page._db = db
        page._current_kind = 'group'
        calls = []

        def message_box(message, title, *_args):
            calls.append((message, title))
            return 0

        monkeypatch.setattr(
            'atl.gui.componentspage.wx.MessageBox', message_box,
        )

        for component_id in protected_ids:
            page._current_id = component_id
            assert page._is_protected_root_group(db.get_component(component_id))
            page._on_delete(None)
            assert db.get_component(component_id) is not None

        assert not page._is_protected_root_group(db.get_component(nested_group))
        assert len(calls) == 3
        assert all(title == 'Löschen' for _message, title in calls)
    finally:
        db.close()


def test_combobox_choices_for_text_fields_include_known_values():
    page = _components_page({})
    page._db = _ComponentsDB(
        {},
        prop_values={
            'typ': ['Optisch', 'M701', ''],
            'hersteller': ['Esser', 'Notifier'],
            'akku_hersteller': ['Yuasa'],
            'akku_typ': ['NP7-12'],
        },
    )

    typ_choices = page._text_combobox_choices('typ', 'Custom-Typ', None)
    hersteller_choices = page._text_combobox_choices(
        'hersteller', 'Bosch', None,
    )

    assert 'Custom-Typ' in typ_choices
    assert 'M701' in typ_choices
    assert 'Optisch' in typ_choices
    assert typ_choices.count('M701') == 1
    assert hersteller_choices == [
        'Bosch', 'Esser', 'FG', 'Morley IAS', 'Notifier', 'Telenot',
    ]
    assert page._text_combobox_choices('akku_hersteller', 'Fiamm', None) == [
        'Fiamm', 'Panasonic', 'Yuasa',
    ]
    assert 'NP7-12' in page._text_combobox_choices('akku_typ', None, None)


def test_dependent_preset_values_are_filtered_by_context():
    assert component_preset_values('modell', 'bmz', hersteller='Notifier') == [
        'NF30', 'NF300', 'NF3000', 'NF50', 'NF500', 'NF5000',
    ]
    assert component_preset_values('modell', 'bmz', hersteller='Esser') == [
        'BMC-8000-C', 'BMC-8000-M', 'FlexES Control', 'IQ8Control',
    ]
    assert component_preset_values(
        'typ', 'modul', hersteller='Notifier', bmz_modell='NF3000',
    ) == ['AKUSTIK', 'AUX', 'BOOSTER', 'DKM', 'Steuer', 'ZMX', 'ÜBW']
    assert component_preset_values(
        'typ', 'melder', hersteller='Notifier', bmz_modell='NF3000',
    ) == ['ION', 'MULTI', 'OPT', 'SMT2', 'SMT3', 'SMT4', 'THERMO', 'VIEW']


def test_dependent_combobox_choices_do_not_include_global_db_values():
    page = _components_page({
        1: {'hersteller': 'Notifier', 'modell': 'NF30'},
        2: {'typ': 'Optisch'},
        3: {'akku_hersteller': 'Yuasa', 'akku_typ': 'NP7-12'},
    })
    page._db = _ComponentsDB(
        page._db.props_by_id,
        prop_values={
            'modell': ['IQ8Control', 'FlexES Control'],
            'typ': ['IQ8Quad O', 'M701'],
            'akku_typ': ['LC-R127R2PG'],
        },
        bmz_by_id={2: 1},
    )

    page._current_id = 1
    page._current_kind = 'bmz'
    bmz_models = page._text_combobox_choices('modell', 'NF30', None)

    assert 'NF30' in bmz_models
    assert 'NF3000' in bmz_models
    assert 'IQ8Control' not in bmz_models
    assert 'FlexES Control' not in bmz_models

    page._current_id = 2
    page._current_kind = 'melder'
    melder_types = page._text_combobox_choices('typ', 'Optisch', None)

    assert melder_types == ['Multi', 'Optisch', 'Thermo']

    page._current_id = 3
    page._current_kind = 'netzteil'
    akku_types = page._text_combobox_choices('akku_typ', 'NP7-12', None)

    assert 'NP7-12' in akku_types
    assert 'LC-R127R2PG' not in akku_types


def test_dependent_combobox_choices_refresh_after_context_change(monkeypatch):
    page = _components_page({1: {'hersteller': 'Notifier', 'modell': 'NF30'}})
    page._current_id = 1
    page._current_kind = 'bmz'

    class FakeComboBox:
        def __init__(self, value):
            self.value = value
            self.items = []

        def GetValue(self):
            return self.value

        def SetItems(self, items):
            self.items = list(items)

        def SetValue(self, value):
            self.value = value

    modell_ctrl = FakeComboBox('NF30')
    page._editors = {'modell': (modell_ctrl, 'text')}
    monkeypatch.setattr('atl.gui.componentspage.wx.ComboBox', FakeComboBox)

    page._db.props_by_id[1]['hersteller'] = 'Esser'
    page._refresh_dependent_text_comboboxes('hersteller')

    assert 'IQ8Control' in modell_ctrl.items
    assert 'NF3000' not in modell_ctrl.items


def test_list_prop_values_returns_non_empty_sorted_unique_values(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        fibs_id = db.add_component('fibs', 'FIBS')
        depot_id = db.add_component('schluesseldepot', 'Depot')
        db.set_prop(bmz_id, 'hersteller', 'Notifier')
        db.set_prop(fibs_id, 'hersteller', 'Esser')
        db.set_prop(depot_id, 'hersteller', 'Notifier')
        db.set_prop(depot_id, 'modell', '')

        assert db.list_prop_values('hersteller') == ['Esser', 'Notifier']
        assert db.list_prop_values('modell') == []
    finally:
        db.close()


def test_netzteil_schema_uses_modell_instead_of_typ():
    netzteil_keys = [key for key, _label, _dtype, _choices in FIELD_SCHEMA['netzteil']]

    assert 'modell' in netzteil_keys
    assert 'typ' not in netzteil_keys
    assert _label_for('netzteil', 'modell') == 'Modell'


def test_netzteil_schema_places_battery_fields_before_ruhestrom():
    netzteil_keys = [key for key, _label, _dtype, _choices in FIELD_SCHEMA['netzteil']]

    assert netzteil_keys[netzteil_keys.index('einbaudatum') + 1:netzteil_keys.index('ruhestrom')] == [
        'sicherung',
        'eingang_id',
        'anzahl_akkus',
        'akku_hersteller',
        'akku_typ',
        'akku_datum',
    ]
    assert _label_for('netzteil', 'sicherung') == 'Sicherung'
    assert _label_for('netzteil', 'eingang_id') == 'verknüpft mit Modul-Eingang'
    assert _label_for('netzteil', 'akku_hersteller') == 'Akku-Hersteller'
    assert _label_for('netzteil', 'akku_typ') == 'Akku-Typ'
    assert _label_for('netzteil', 'akku_datum') == 'Akku-Datum'


def test_bmz_schema_places_sicherung_after_einbaudatum():
    bmz_keys = [key for key, _label, _dtype, _choices in FIELD_SCHEMA['bmz']]

    assert bmz_keys[bmz_keys.index('einbaudatum') + 1] == 'sicherung'
    assert _label_for('bmz', 'sicherung') == 'Sicherung'


def test_fire_periphery_schema_has_no_vorhanden_field():
    for kind in ('hauptmelder', 'fibs', 'schluesseldepot', 'freischaltelement'):
        keys = [key for key, _label, _dtype, _choices in FIELD_SCHEMA[kind]]

        assert 'vorhanden' not in keys


def test_existing_bmz_props_are_reordered_to_schema_after_migration(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        db._conn.execute(
            "DELETE FROM component_props "
            "WHERE component_id = ? AND key = 'sicherung'",
            (bmz_id,),
        )
        db.commit()
    finally:
        db.close()

    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        props = [key for key, _dtype, _value, _choices, _pos in db.get_props(bmz_id)]

        assert props[props.index('einbaudatum') + 1] == 'sicherung'
        assert props[props.index('sicherung') + 1] == 'vernetzt'
    finally:
        db.close()


def test_old_netzteil_typ_is_migrated_to_modell(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        nt_id = db.add_component('netzteil', 'Netzteil')
        db._conn.execute(
            "UPDATE component_props SET key = 'typ', value = 'PSU-1' "
            "WHERE component_id = ? AND key = 'modell'",
            (nt_id,),
        )
        db.commit()
    finally:
        db.close()

    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        props = {key: value for key, _dtype, value, _choices, _pos in db.get_props(nt_id)}

        assert props['modell'] == 'PSU-1'
        assert 'typ' not in props
    finally:
        db.close()


def test_linked_netzteil_model_fields_are_synced_from_bmz(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        nt_id = db.add_component('netzteil', 'Netzteil')
        db.set_prop(bmz_id, 'netzteil_id', str(nt_id))
        db.set_prop(bmz_id, 'hersteller', 'Notifier')
        db.set_prop(bmz_id, 'modell', 'NF3000')
        db.set_prop(bmz_id, 'einbaudatum', '2026-05-10')
        db.set_prop(bmz_id, 'sicherung', 'F1')
        db.set_prop(nt_id, 'hersteller', 'Alt')
        db.set_prop(nt_id, 'modell', 'Altmodell')
        db.set_prop(nt_id, 'einbaudatum', '2020-01-01')
        db.set_prop(nt_id, 'sicherung', 'Alt-F')

        db.set_prop(bmz_id, 'sicherung', 'F2')
        props = {key: value for key, _dtype, value, _choices, _pos in db.get_props(nt_id)}

        assert props['hersteller'] == 'Notifier'
        assert props['modell'] == 'NF3000'
        assert props['einbaudatum'] == '2026-05-10'
        assert props['sicherung'] == 'F2'
    finally:
        db.close()


def test_linked_netzteil_bmz_fields_are_disabled_in_form_model(tmp_path):
    db = ComponentsDB(str(tmp_path / 'components.db'))
    try:
        bmz_id = db.add_component('bmz', 'BMZ')
        nt_id = db.add_component('netzteil', 'Netzteil')
        db.set_prop(bmz_id, 'netzteil_id', str(nt_id))
        page = ComponentsPage.__new__(ComponentsPage)
        page._db = db

        assert page._linked_netzteil_disabled_fields('netzteil', nt_id) == {
            'hersteller',
            'modell',
            'einbaudatum',
            'sicherung',
        }
    finally:
        db.close()


def test_goto_component_updates_form_after_programmatic_selection():
    target = _TreeItem((2, 'netzteil'))
    root = _TreeItem(children=[
        _TreeItem((1, 'bmz')),
        _TreeItem((3, 'modul'), children=[target]),
    ])
    tree = _Tree(root)
    page = ComponentsPage.__new__(ComponentsPage)
    page._tree = tree

    shown = []

    def show_form(component_id, kind):
        shown.append((component_id, kind))

    page._show_form = show_form

    page._goto_component(2)

    assert tree.ensured == [target]
    assert tree.selected == [target]
    assert tree.focus_count == 1
    assert shown == [(2, 'netzteil')]


def test_row_values_show_hardware_address_only_for_melder_and_modul():
    page = _components_page({
        1: {
            'hardwareadresse': '10',
            'gruppennummer': '00003',
            'meldernummer': '4',
            'typ': 'Optisch',
            'meldertext': 'Büro',
        },
        2: {
            'hardwareadresse': '11',
            'gruppennummer': '00003',
            'meldernummer': '5',
            'typ': 'Eingang',
            'meldertext': 'Netzteil',
        },
    })

    assert page._row_values(1, 'melder') == (
        '10', '3', '04', 'Optisch', 'Büro', '',
    )
    assert page._row_values(2, 'eingang') == (
        '', '3', '05', 'Eingang', 'Netzteil', '',
    )


def test_sort_children_by_address_then_group_and_melder_number():
    page = _components_page({
        1: {'hardwareadresse': '10', 'gruppennummer': '2', 'meldernummer': '3'},
        2: {'hardwareadresse': '2', 'gruppennummer': '1', 'meldernummer': '10'},
        3: {'hardwareadresse': '2', 'gruppennummer': '1', 'meldernummer': '2'},
        4: {'hardwareadresse': '1', 'gruppennummer': '1', 'meldernummer': '1'},
    })
    page._sort_column = page._COL_ADR
    children = [
        (1, 'melder', '', 0),
        (2, 'melder', '', 1),
        (3, 'modul', '', 2),
        (4, 'melder', '', 3),
    ]

    page._sort_children(children, 'ring')

    assert [child[0] for child in children] == [4, 3, 2, 1]


def test_sort_children_by_group_and_melder_number():
    page = _components_page({
        1: {'hardwareadresse': '10', 'gruppennummer': '23', 'meldernummer': '1'},
        2: {'hardwareadresse': '2', 'gruppennummer': '16', 'meldernummer': '3'},
        3: {'hardwareadresse': '3', 'gruppennummer': '16', 'meldernummer': '1'},
        4: {'hardwareadresse': '4', 'gruppennummer': '23', 'meldernummer': '2'},
        5: {'hardwareadresse': '5', 'gruppennummer': '16', 'meldernummer': '2'},
        6: {'hardwareadresse': '6', 'gruppennummer': '2', 'meldernummer': '10'},
        7: {'hardwareadresse': '7', 'gruppennummer': '2', 'meldernummer': '2'},
        8: {'hardwareadresse': '8', 'gruppennummer': '10', 'meldernummer': '1'},
    })
    page._sort_column = page._COL_GNR
    children = [
        (1, 'melder', '', 0),
        (2, 'melder', '', 1),
        (3, 'modul', '', 2),
        (4, 'melder', '', 3),
        (5, 'melder', '', 4),
        (6, 'melder', '', 5),
        (7, 'melder', '', 6),
        (8, 'melder', '', 7),
    ]

    page._sort_children(children, 'ring')

    assert [child[0] for child in children] == [7, 6, 8, 3, 5, 2, 1, 4]


def test_sort_children_by_type_then_group_and_melder_number():
    page = _components_page({
        1: {
            'typ': 'Optisch',
            'hardwareadresse': '10',
            'gruppennummer': '2',
            'meldernummer': '3',
            'meldertext': 'Büro',
        },
        2: {
            'typ': 'MCP',
            'hardwareadresse': '2',
            'gruppennummer': '1',
            'meldernummer': '2',
            'meldertext': 'Eingang B',
        },
        3: {
            'typ': 'MCP',
            'hardwareadresse': '3',
            'gruppennummer': '1',
            'meldernummer': '1',
            'meldertext': 'Eingang A',
        },
        4: {
            'typ': 'M701',
            'hardwareadresse': '4',
            'gruppennummer': '3',
            'meldernummer': '1',
            'meldertext': 'Modul',
        },
    })
    page._sort_column = page._COL_TYP
    children = [
        (1, 'melder', '', 0),
        (2, 'melder', '', 1),
        (3, 'melder', '', 2),
        (4, 'modul', '', 3),
    ]

    page._sort_children(children, 'ring')

    assert [child[0] for child in children] == [4, 3, 2, 1]


def test_sort_children_matches_nf3000_address_order_from_view():
    page = _components_page({
        1: {'hardwareadresse': '1', 'gruppennummer': '8', 'meldernummer': '2'},
        2: {'hardwareadresse': '10', 'gruppennummer': '8', 'meldernummer': '14'},
        3: {'hardwareadresse': '11', 'gruppennummer': '8', 'meldernummer': '16'},
        4: {'hardwareadresse': '12', 'gruppennummer': '8', 'meldernummer': '13'},
        5: {'hardwareadresse': '2', 'gruppennummer': '8', 'meldernummer': '1'},
        6: {'hardwareadresse': '20', 'gruppennummer': '7', 'meldernummer': '5'},
        7: {'hardwareadresse': '3', 'gruppennummer': '8', 'meldernummer': '4'},
    })
    page._sort_column = page._COL_ADR
    children = [(cid, 'melder', '', idx) for idx, cid in enumerate(
        [1, 2, 3, 4, 5, 6, 7],
    )]

    page._sort_children(children, 'ring')

    assert [child[0] for child in children] == [1, 5, 7, 2, 3, 4, 6]


def test_sort_children_matches_nf3000_group_and_melder_order_from_view():
    page = _components_page({
        1: {'hardwareadresse': '30', 'gruppennummer': '6', 'meldernummer': '12'},
        2: {'hardwareadresse': '23', 'gruppennummer': '7', 'meldernummer': '8'},
        3: {'hardwareadresse': '35', 'gruppennummer': '7', 'meldernummer': '5'},
        4: {'hardwareadresse': '28', 'gruppennummer': '7', 'meldernummer': '13'},
        5: {'hardwareadresse': '17', 'gruppennummer': '7', 'meldernummer': '2'},
        6: {'hardwareadresse': '16', 'gruppennummer': '7', 'meldernummer': '1'},
        7: {'hardwareadresse': '11', 'gruppennummer': '8', 'meldernummer': '16'},
    })
    page._sort_column = page._COL_GNR
    children = [(cid, 'melder', '', idx) for idx, cid in enumerate(
        [1, 2, 3, 4, 5, 6, 7],
    )]

    page._sort_children(children, 'ring')

    assert [child[0] for child in children] == [1, 6, 5, 3, 2, 4, 7]


def test_header_click_uses_manual_sorting_without_native_text_sort(monkeypatch):
    page = _components_page({})
    page._current_id = 42

    class Column:
        def __init__(self):
            self.title = ''

        def SetTitle(self, title):
            self.title = title

    class DataView:
        def __init__(self):
            self.columns = {
                page._COL_ADR: Column(),
                page._COL_GNR: Column(),
                page._COL_TYP: Column(),
            }

        def GetColumn(self, column):
            return self.columns[column]

    class Tree:
        def __init__(self):
            self.data_view = DataView()

        def SetSortColumn(self, column, ascending):
            raise AssertionError('native sort column must not be used')

        def GetDataView(self):
            return self.data_view

    page._tree = Tree()

    calls = []
    monkeypatch.setattr(
        'atl.gui.componentspage.wx.CallAfter',
        lambda func, *args: calls.append((func.__name__, args)),
    )

    class Event:
        def GetColumn(self):
            return page._COL_TYP

        def Skip(self):
            raise AssertionError('native text sorting must not run')

    page._on_tree_column_header_click(Event())

    assert page._sort_column == page._COL_TYP
    assert page._sort_ascending is True
    assert page._tree.data_view.columns[page._COL_ADR].title == 'Adr'
    assert page._tree.data_view.columns[page._COL_GNR].title == 'MG'
    assert page._tree.data_view.columns[page._COL_TYP].title == 'Typ ▲'
    assert calls == [('_refresh_tree', (42, True))]


def test_header_click_toggles_sort_indicator(monkeypatch):
    page = _components_page({})
    page._current_id = 42
    page._sort_column = page._COL_GNR
    page._sort_ascending = True

    class Column:
        def __init__(self):
            self.title = ''

        def SetTitle(self, title):
            self.title = title

    class DataView:
        def __init__(self):
            self.columns = {page._COL_ADR: Column(), page._COL_GNR: Column()}

        def GetColumn(self, column):
            return self.columns[column]

    class Tree:
        def __init__(self):
            self.data_view = DataView()

        def SetSortColumn(self, column, ascending):
            raise AssertionError('native sort column must not be used')

        def GetDataView(self):
            return self.data_view

    page._tree = Tree()
    monkeypatch.setattr(
        'atl.gui.componentspage.wx.CallAfter',
        lambda *_args: None,
    )

    class Event:
        def GetColumn(self):
            return page._COL_GNR

        def Skip(self):
            raise AssertionError('native text sorting must not run')

    page._on_tree_column_header_click(Event())

    assert page._sort_column == page._COL_GNR
    assert page._sort_ascending is False
    assert page._tree.data_view.columns[page._COL_ADR].title == 'Adr'
    assert page._tree.data_view.columns[page._COL_GNR].title == 'MG ▼'


def test_header_click_disables_sorting_after_descending(monkeypatch):
    page = _components_page({})
    page._current_id = 42
    page._sort_column = page._COL_GNR
    page._sort_ascending = False

    class Column:
        def __init__(self):
            self.title = ''

        def SetTitle(self, title):
            self.title = title

    class DataView:
        def __init__(self):
            self.columns = {page._COL_ADR: Column(), page._COL_GNR: Column()}

        def GetColumn(self, column):
            return self.columns[column]

    class Tree:
        def __init__(self):
            self.data_view = DataView()

        def SetSortColumn(self, column, ascending):
            raise AssertionError('native sort column must not be used')

        def GetDataView(self):
            return self.data_view

    page._tree = Tree()
    calls = []
    monkeypatch.setattr(
        'atl.gui.componentspage.wx.CallAfter',
        lambda func, *args: calls.append((func.__name__, args)),
    )

    class Event:
        def GetColumn(self):
            return page._COL_GNR

        def Skip(self):
            raise AssertionError('native text sorting must not run')

    page._on_tree_column_header_click(Event())

    assert page._sort_column is None
    assert page._sort_ascending is True
    assert page._tree.data_view.columns[page._COL_ADR].title == 'Adr'
    assert page._tree.data_view.columns[page._COL_GNR].title == 'MG'
    assert calls == [('_refresh_tree', (42, True))]


def test_header_click_clears_previous_sort_indicator(monkeypatch):
    page = _components_page({})
    page._current_id = 42
    page._sort_column = page._COL_ADR
    page._sort_ascending = True

    class Column:
        def __init__(self):
            self.title = ''

        def SetTitle(self, title):
            self.title = title

    class DataView:
        def __init__(self):
            self.columns = {page._COL_ADR: Column(), page._COL_GNR: Column()}

        def GetColumn(self, column):
            return self.columns[column]

    class Tree:
        def __init__(self):
            self.data_view = DataView()

        def SetSortColumn(self, column, ascending):
            raise AssertionError('native sort column must not be used')

        def GetDataView(self):
            return self.data_view

    page._tree = Tree()
    monkeypatch.setattr(
        'atl.gui.componentspage.wx.CallAfter',
        lambda *_args: None,
    )

    class Event:
        def GetColumn(self):
            return page._COL_GNR

        def Skip(self):
            raise AssertionError('native text sorting must not run')

    page._on_tree_column_header_click(Event())

    assert page._sort_column == page._COL_GNR
    assert page._sort_ascending is True
    assert page._tree.data_view.columns[page._COL_ADR].title == 'Adr'
    assert page._tree.data_view.columns[page._COL_GNR].title == 'MG ▲'


def test_refresh_tree_preserves_expanded_state_when_requested():
    page = _components_page({})
    page._db = _ComponentsDB(
        {},
        roots=[(1, 'bmz', 'BMZ', 0)],
        children_by_id={
            1: [(2, 'ring', 'Ring 1', 0)],
            2: [(3, 'melder', '', 0)],
        },
    )
    page._tree = _Tree(_TreeItem())

    shown = []
    page._show_form = lambda component_id, kind: shown.append(
        (component_id, kind),
    )
    page._load_tree()
    bmz = page._find_tree_item(page._tree.GetRootItem(), 1)
    ring = page._find_tree_item(page._tree.GetRootItem(), 2)
    page._tree.Expand(bmz)
    page._tree.Expand(ring)

    page._refresh_tree(3, preserve_expansion=True)

    bmz = page._find_tree_item(page._tree.GetRootItem(), 1)
    ring = page._find_tree_item(page._tree.GetRootItem(), 2)
    assert page._tree.IsExpanded(bmz)
    assert page._tree.IsExpanded(ring)
    assert page._tree.GetItemData(page._tree.selected[-1]) == (3, 'melder')