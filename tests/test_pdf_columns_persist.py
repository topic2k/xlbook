# -*- coding: utf-8 -*-
#
# Regressionstest: Die für den PDF-Export gewählten Spalten (Reihenfolge,
# Hidden-Flags und Breiten) werden pro Gerät in der Config persistiert und
# beim erneuten Laden korrekt wiederhergestellt ("Spalten merken").

from atl.config import Config


def test_pdf_columns_hidden_roundtrip(tmp_path):
    # Config ohne __init__ erzeugen (dieses benötigt eine laufende wx.App via
    # wx.StandardPaths); für den reinen Serialisierungs-Round-Trip genügt es,
    # config_file_path selbst zu setzen.
    cfg = Config.__new__(Config)
    cfg.config_file_path = str(tmp_path / 'config4.toml')

    cfg.pdf_columns_hidden = {}
    cfg.pdf_columns_hidden['Testgerät'] = [
        {'id': 'event', 'hidden': False, 'width': 200},
        {'id': 'date', 'hidden': True, 'width': None},
        {'id': 'time', 'hidden': False, 'width': 80},
    ]
    cfg.save()

    cfg2 = Config.__new__(Config)
    cfg2.config_file_path = cfg.config_file_path
    cfg2.load()

    saved = cfg2.pdf_columns_hidden.get('Testgerät')
    assert saved is not None
    # Reihenfolge bleibt erhalten.
    assert [e['id'] for e in saved] == ['event', 'date', 'time']
    # Hidden-Flags bleiben erhalten (auch False).
    hidden = {e['id']: e.get('hidden', False) for e in saved}
    assert hidden['date'] is True
    assert hidden['event'] is False
    assert hidden['time'] is False
    # Vorhandene Breiten bleiben erhalten.
    widths = {e['id']: e.get('width') for e in saved}
    assert widths['event'] == 200
    assert widths['time'] == 80
