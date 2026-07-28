# -*- coding: utf-8 -*-
import os

from atl import logger as atl_logger


def test_get_log_file_path_uses_explicit_debug_log(monkeypatch, tmp_path):
    explicit = os.path.join(str(tmp_path), 'custom.log')
    monkeypatch.setattr(atl_logger.cli_args, 'debug_log', explicit, raising=False)
    assert atl_logger.get_log_file_path() == explicit


def test_get_log_file_path_defaults_to_data_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(atl_logger.cli_args, 'debug_log', None, raising=False)
    import atl.utils as utils
    monkeypatch.setattr(utils, 'get_data_dir', lambda: str(tmp_path))
    assert atl_logger.get_log_file_path() == os.path.join(str(tmp_path), 'ATLogger.log')
