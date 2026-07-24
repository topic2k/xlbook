# -*- coding: utf-8 -*-

import time
import socket

import atl.single_instance as single_instance
from atl.single_instance import (
    SingleInstanceServer,
    collect_app_urls,
    expected_url_scheme,
    forward_to_primary_instance,
    parse_app_url,
)
from atl.url_protocol import build_protocol_command


def test_expected_url_scheme_depends_on_frozen_mode():
    assert expected_url_scheme(True) == 'atlogger-tuf7'
    assert expected_url_scheme(False) == 'atlog-tuf7'


def test_parse_source_url_with_parameters():
    app_url = parse_app_url('atlog-tuf7://open?anlage=42&name=Test%20Anlage&empty=', frozen=False)

    assert app_url is not None
    assert app_url.scheme == 'atlog-tuf7'
    assert app_url.action == 'open'
    assert app_url.params == (
        ('anlage', '42'),
        ('name', 'Test Anlage'),
        ('empty', ''),
    )


def test_parse_frozen_url_rejects_source_scheme():
    assert parse_app_url('atlog-tuf7://open?anlage=42', frozen=True) is None


def test_collect_app_urls_filters_by_current_mode():
    urls = collect_app_urls(
        ['--debug', 'atlogger-tuf7://open?anlage=1', 'atlog-tuf7://open?anlage=2'],
        frozen=True,
    )

    assert [url.raw for url in urls] == ['atlogger-tuf7://open?anlage=1']


def test_build_protocol_command_for_source_mode():
    command = build_protocol_command(
        executable=r'C:\Python\python.exe',
        script=r'V:\ATLogger4\src\ATLogger.py',
        frozen=False,
    )

    assert command == r'"C:\Python\python.exe" "V:\ATLogger4\src\ATLogger.py" "%1"'


def test_build_protocol_command_for_frozen_mode():
    command = build_protocol_command(
        executable=r'C:\Program Files\ATLogger4\ATLogger.exe',
        frozen=True,
    )

    assert command == r'"C:\Program Files\ATLogger4\ATLogger.exe" "%1"'


def test_single_instance_server_receives_forwarded_arguments(monkeypatch):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    monkeypatch.setattr(single_instance, 'IPC_PORT', port)

    received = []
    server = SingleInstanceServer(lambda argv: received.append(argv))
    server.start()
    try:
        assert forward_to_primary_instance(['atlog-tuf7://open?anlage=7']) is True

        deadline = time.time() + 2
        while not received and time.time() < deadline:
            time.sleep(0.01)
    finally:
        server.close()

    assert received == [['atlog-tuf7://open?anlage=7']]
