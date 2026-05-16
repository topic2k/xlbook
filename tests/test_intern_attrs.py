# -*- coding: utf-8 -*-
# Copyright (C) 2024 Junie

import wx
import pytest
from xlbook import Book, XLCell, XLCellAttr

@pytest.fixture(scope='module')
def wx_app():
    app = wx.App()
    yield app

def test_intern_selection_attrs(wx_app):
    frame = wx.Frame(None)
    book = Book(frame)
    book.add_sheet("Test", 10, 10)
    grid = book.GetCurrentPage()
    table = grid.GetTable()

    # 1. Mehrere Zellen haben das gleiche Attribut (Default)
    # Beachte: XLTable initialisiert Zellen mit neuen XLCell Instanzen, die jeweils eigene XLCellAttr haben
    # außer sie werden gepoolt.
    attr00 = table.cells[0][0].attr
    attr01 = table.cells[0][1].attr
    
    # Stellen wir sicher, dass sie gepoolt sind
    table.InternAttr(0, 0)
    table.InternAttr(0, 1)
    
    attr00_p = table.cells[0][0].attr
    attr01_p = table.cells[0][1].attr
    assert attr00_p is attr01_p

    # 2. EnsureOwnAttr aufrufen -> Attribute sollten nun unterschiedlich sein
    table.EnsureOwnAttr(0, 0)
    table.EnsureOwnAttr(0, 1)
    
    attr00_new = table.cells[0][0].attr
    attr01_new = table.cells[0][1].attr
    
    assert attr00_new is not attr01_new
    assert attr00_new is not attr00
    assert attr01_new is not attr01
    
    # Sicherstellen, dass sie den gleichen Stil haben
    assert attr00_new.style_key() == attr01_new.style_key()

    # 3. intern_selection_attrs aufrufen (für die erste Zeile)
    # Wir simulieren eine Auswahl
    grid.SelectRow(0)
    book.intern_selection_attrs()

    # 4. Überprüfen, ob sie nun wieder das gleiche Objekt teilen
    attr00_final = table.cells[0][0].attr
    attr01_final = table.cells[0][1].attr
    
    assert attr00_final is attr01_final
    # Es sollte eines der gepoolten Attribute sein
    assert id(attr00_final) in table._attr_owners

    frame.Close()
