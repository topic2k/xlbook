# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Regressionstest: Die im Spaltendialog für den PDF-Export vergebenen
Spaltentitel werden geräteabhängig persistiert und beim erneuten Öffnen des
Dialogs wieder angewendet.

Teil 1 (immer): Config-Round-Trip erhält den ``title``-Eintrag je Gerät.

Teil 2 (nur mit wx/GUI): ``PdfMetaDialog`` wendet die gemerkten Titel aus der
übergebenen ``hidden_map`` auf seine ``pdf_columns`` an.
"""

import pytest

from atl.config import Config


def test_pdf_column_titles_roundtrip(tmp_path):
    cfg = Config.__new__(Config)
    cfg.config_file_path = str(tmp_path / 'config4.toml')

    cfg.pdf_columns_hidden = {}
    cfg.pdf_columns_hidden['Testgerät'] = [
        {'id': 'event', 'hidden': False, 'title': 'Ereignis', 'width': 200},
        {'id': 'lognr', 'hidden': False, 'title': 'Nr', 'width': 72},
    ]
    cfg.save()

    cfg2 = Config.__new__(Config)
    cfg2.config_file_path = cfg.config_file_path
    cfg2.load()

    saved = cfg2.pdf_columns_hidden.get('Testgerät')
    assert saved is not None
    titles = {e['id']: e.get('title') for e in saved}
    assert titles['event'] == 'Ereignis'
    assert titles['lognr'] == 'Nr'


# ---------------------------------------------------------------------------
# GUI-Test (nur wenn wx verfuegbar)
# ---------------------------------------------------------------------------
wx = pytest.importorskip('wx')

from atl.gui.dlg_pdf_meta import PdfMetaDialog


class _FakeColumn:
    def __init__(self, cid, title, width=80):
        self.id = cid
        self.title = title
        self.width = width
        self.hidden = False
        self.align = 'left'

    def string_value(self, obj):
        return str(obj.get(self.id, ''))


class _FakeCtrl:
    def __init__(self):
        self.columns = [
            _FakeColumn('lognr', 'LogNr', width=72),
            _FakeColumn('event', 'Ereignis', width=160),
        ]


@pytest.fixture(scope='module')
def app():
    try:
        application = wx.App()
    except Exception as exc:  # pragma: no cover - kein GUI-Backend
        pytest.skip('wx.App konnte nicht erstellt werden: %s' % exc)
    yield application


def test_dialog_applies_stored_titles(app):
    # Gemerkte, geräteabhängige Titel via hidden_map (Listen-Format) übergeben.
    stored = [
        {'id': 'lognr', 'hidden': False, 'title': 'Nr', 'width': 72},
        {'id': 'event', 'hidden': False, 'title': 'Vorfall', 'width': 160},
    ]
    dlg = PdfMetaDialog(None, _FakeCtrl(), device_key='Testgerät', hidden_map=stored)
    try:
        titles = {c.id: c.title for c in dlg.pdf_columns}
        assert titles['lognr'] == 'Nr'
        assert titles['event'] == 'Vorfall'
    finally:
        dlg._cleanup_preview()
        dlg.Destroy()
