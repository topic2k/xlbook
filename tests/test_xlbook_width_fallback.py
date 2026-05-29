# -*- coding: utf-8 -*-
from pathlib import Path

import pytest
import wx

from atl.devices.Notifier_NF3000.device import ADR
from atl.devices.Notifier_NF3000.device import EM
from atl.devices.Notifier_NF3000.device import EM_TEXT
from atl.devices.Notifier_NF3000.device import LOOP
from atl.devices.Notifier_NF3000.device import MG
from atl.devices.Notifier_NF3000.device import TYP
from atl.devices.Notifier_NF3000.device import UGRP
from atl.devices.Notifier_NF3000.device import Device
from xlbook import utils
from xlbook.book import Book


def test_ch_px_uses_excel_default_width_without_wx_text_metrics(monkeypatch):
    def raise_wx_assertion(*_args, **_kwargs):
        raise wx.wxAssertionError("native DC unavailable")

    monkeypatch.setattr(utils, "get_text_metrics", raise_wx_assertion)
    monkeypatch.setattr(utils, "get_screen_dpi", lambda: (96, 96))

    assert utils.ch_px(8.43) == 64
    assert utils.ch_px(64, unit="px") == 8.428571428571429


def test_attached_servicefile_loads_without_wx_text_metrics(monkeypatch):
    filename = Path(r"V:\ATLogger4\.Sammler\Wartungs-Mode\aaa.xlsx")
    if not filename.exists():
        pytest.skip("angehängte Servicefile-Testdatei ist lokal nicht vorhanden")

    def raise_wx_assertion(*_args, **_kwargs):
        raise wx.wxAssertionError("native DC unavailable")

    monkeypatch.setattr(utils, "get_text_metrics", raise_wx_assertion)
    monkeypatch.setattr(utils, "get_screen_dpi", lambda: (96, 96))

    app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    book = Book(frame)
    try:
        book.load(str(filename))

        assert book.is_loaded()
        assert book.GetPageCount() > 0
    finally:
        book.Destroy()
        frame.Destroy()
        app.ProcessPendingEvents()


def test_nf3000_created_servicefile_reloads_without_wx_text_metrics(monkeypatch, tmp_path):
    def raise_wx_assertion(*_args, **_kwargs):
        raise wx.wxAssertionError("native DC unavailable")

    sheets = {
        "NF3000": (
            [
                [1, 1, "", "Optisch", 1, 101, "Melder Büro"],
                [1, 2, "", "THERMO", 1, 102, "Melder Flur"],
            ],
            {1: "Gruppe 1"},
        )
    }
    filename = tmp_path / "nf3000_servicefile.xlsx"

    app = wx.App.Get() or wx.App(False)
    frame = wx.Frame(None)
    book = Book(frame)
    try:
        Device.do_create_servicefile(book, sheets)
        book.save(str(filename))
        book.close()

        monkeypatch.setattr(utils, "get_text_metrics", raise_wx_assertion)
        monkeypatch.setattr(utils, "get_screen_dpi", lambda: (96, 96))

        book.load(str(filename))

        assert book.is_loaded()
        assert book.GetPageCount() == 1
        assert book.GetPageText(0) == "NF3000"
        assert book.GetPage(0).GetCellValue(0, MG) == "MG"
        assert book.GetPage(0).GetCellValue(1, EM) == "1"
        assert book.GetPage(0).GetCellValue(1, UGRP) == ""
        assert book.GetPage(0).GetCellValue(1, TYP) == "Optisch"
        assert book.GetPage(0).GetCellValue(1, LOOP) == "1"
        assert book.GetPage(0).GetCellValue(1, ADR) == "101"
        assert book.GetPage(0).GetCellValue(1, 6) == "Gruppe 1"
        assert book.GetPage(0).GetCellValue(1, EM_TEXT + 1) == "Melder Büro"
    finally:
        book.Destroy()
        frame.Destroy()
        app.ProcessPendingEvents()