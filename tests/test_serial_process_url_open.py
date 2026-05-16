# -*- coding: utf-8 -*-
import types

import pytest


class DummyCmdQueue:
    def __init__(self):
        self.sent = []

    def send(self, item):
        self.sent.append(item)

    # Compatibility for SerialProcess.check_cmd_pipe (not used in this test)
    def poll(self):
        return False

    def recv(self):
        raise EOFError


class FakePort:
    def __init__(self, **kwargs):
        self.is_open = False
        self.path = kwargs.get('path')
        self.port = kwargs.get('port')
        self.read_timeout = kwargs.get('read_timeout')
        self.write_timeout = kwargs.get('write_timeout')
        self.inter_byte_timeout = kwargs.get('inter_byte_timeout')

    # methods used by SerialProcess
    def open(self):
        self.is_open = True

    def close(self):
        self.is_open = False

    def readline(self):
        return b""

    def read(self, n):
        return b""

    def num_unread_bytes(self):
        return 0


class FakeSerialModule(types.SimpleNamespace):
    class Parity:
        NONE = 'N'
        EVEN = 'E'
        ODD = 'O'
        MARK = 'M'
        SPACE = 'S'

    class StopBits:
        ONE = 1
        ONE_POINT_FIVE = 1.5
        TWO = 2

    class SerialException(Exception):
        pass

    def Serial(self, **kwargs):
        return FakePort(**kwargs)

    def serial_for_url(self, url, **kwargs):
        # Simuliere URL-basierte Instanz
        return FakePort(path=url, **kwargs)


@pytest.fixture
def fake_serial(monkeypatch):
    import atl.serial_process as sp
    fake = FakeSerialModule()
    monkeypatch.setattr(sp, 'serial', fake, raising=True)
    return fake


def test_open_uses_pending_url_config(fake_serial):
    from atl.serial_process import SerialProcess

    url = 'socket://127.0.0.1:5000'

    # SerialProcess nicht starten, nur Methoden direkt aufrufen
    q = DummyCmdQueue()
    sp = SerialProcess(raw_queue=DummyCmdQueue(), serial_queue=DummyCmdQueue(), cmd_queue=q)

    # set_config vor open: soll gepuffert und beim open angewendet werden
    sp.set_config({
        'path': url,
        'baudrate': 9600,
        'bytesize': 8,
        'parity': 'N',
        'stopbits': 1,
        'read_timeout': 1.0,
    })

    # Öffnen erzwingen
    sp.set_status(True)

    # Erwartung: URL-Instanz wurde erstellt und geöffnet
    assert sp.com is not None
    assert isinstance(sp.com, FakePort)
    assert sp.com.is_open is True
    assert sp.com.path == url

    # UND: Status wurde an die UI gemeldet
    assert ('on_comport_status', True) in q.sent
