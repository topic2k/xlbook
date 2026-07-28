# -*- coding: utf-8 -*-
import logging
import os

import pytest

from atl import tray_app, __app__


def test_tray_log_path_uses_localappdata(monkeypatch, tmp_path):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    path = tray_app._tray_log_path()
    assert path == os.path.join(str(tmp_path), __app__, f'{__app__}Tray.log')


def test_configure_logging_debug_creates_file(monkeypatch, tmp_path):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    # Root-Handler vor dem Test entfernen, damit basicConfig wirkt.
    root = logging.getLogger()
    old_handlers = root.handlers[:]
    old_level = root.level
    for h in old_handlers:
        root.removeHandler(h)
    try:
        log_path = tray_app._configure_logging(True)
        assert log_path is not None
        assert os.path.exists(log_path)
        assert root.level == logging.DEBUG
        assert any(
            isinstance(h, logging.handlers.RotatingFileHandler)
            for h in root.handlers
        )
    finally:
        for h in root.handlers[:]:
            try:
                h.close()
            except Exception:
                pass
            root.removeHandler(h)
        for h in old_handlers:
            root.addHandler(h)
        root.setLevel(old_level)


def test_open_log_folder_selects_file_on_windows(monkeypatch, tmp_path):
    log_path = os.path.join(str(tmp_path), 'x.log')
    with open(log_path, 'w', encoding='utf-8'):
        pass
    calls = []
    monkeypatch.setattr(tray_app.sys, 'platform', 'win32')
    monkeypatch.setattr(tray_app.subprocess, 'Popen', lambda args, **kw: calls.append(args))
    tray_app._open_log_folder(log_path)
    assert calls
    assert calls[0][0] == 'explorer'
    assert calls[0][1] == '/select,'


def test_configure_logging_info_no_file(monkeypatch, tmp_path):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    root = logging.getLogger()
    old_handlers = root.handlers[:]
    old_level = root.level
    for h in old_handlers:
        root.removeHandler(h)
    try:
        log_path = tray_app._configure_logging(False)
        assert log_path is None
        assert root.level == logging.INFO
    finally:
        for h in root.handlers[:]:
            root.removeHandler(h)
        for h in old_handlers:
            root.addHandler(h)
        root.setLevel(old_level)
