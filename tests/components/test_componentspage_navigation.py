# -*- coding: utf-8 -*-
"""Regressionstests fuer Komponenten-Tree-Navigation."""

from atl.gui.componentspage import ComponentsPage, _detect_import_device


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
    def __init__(self, props_by_id, roots=None, children_by_id=None):
        self.props_by_id = props_by_id
        self.roots = roots or []
        self.children_by_id = children_by_id or {}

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


def _components_page(props_by_id):
    page = ComponentsPage.__new__(ComponentsPage)
    page._db = _ComponentsDB(props_by_id)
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
            'gruppennummer': '3',
            'meldernummer': '4',
            'typ': 'Optisch',
            'meldertext': 'Büro',
        },
        2: {
            'hardwareadresse': '11',
            'gruppennummer': '3',
            'meldernummer': '5',
            'typ': 'Eingang',
            'meldertext': 'Netzteil',
        },
    })

    assert page._row_values(1, 'melder') == (
        '10', '00003', '04', 'Optisch', 'Büro', '',
    )
    assert page._row_values(2, 'eingang') == (
        '', '00003', '05', 'Eingang', 'Netzteil', '',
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

    calls = []
    monkeypatch.setattr(
        'atl.gui.componentspage.wx.CallAfter',
        lambda func, *args: calls.append((func.__name__, args)),
    )

    class Event:
        def GetColumn(self):
            return page._COL_ADR

        def Skip(self):
            raise AssertionError('native text sorting must not run')

    page._on_tree_column_header_click(Event())

    assert page._sort_column == page._COL_ADR
    assert page._sort_ascending is True
    assert calls == [('_refresh_tree', (42, True))]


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