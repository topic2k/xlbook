# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import json
import logging
import socket
import sys
import threading
from dataclasses import dataclass
from typing import Callable, Iterable
from urllib.parse import parse_qsl, urlsplit


log = logging.getLogger(__name__)

IPC_HOST = '127.0.0.1'
# Außerhalb des Windows-Ephemeralport-Bereichs (49152–65535), damit der Port
# nicht zufällig von Windows für ausgehende Verbindungen anderer Prozesse
# belegt wird.
IPC_PORT = 47105
IPC_MAGIC = 'ATLOGGER4-TUF7-IPC-1'
IPC_TIMEOUT = 1.5
FROZEN_URL_SCHEME = 'atlogger-tuf7'
SOURCE_URL_SCHEME = 'atlog-tuf7'


@dataclass(frozen=True)
class AppUrl:
    raw: str
    scheme: str
    action: str
    path: str
    params: tuple[tuple[str, str], ...]
    fragment: str


@dataclass(frozen=True)
class SingleInstanceResult:
    is_primary: bool
    server: 'SingleInstanceServer | None' = None
    forwarded: bool = False


def is_frozen() -> bool:
    return bool(getattr(sys, 'frozen', False))


def expected_url_scheme(frozen: bool | None = None) -> str:
    if frozen is None:
        frozen = is_frozen()
    return FROZEN_URL_SCHEME if frozen else SOURCE_URL_SCHEME


def parse_app_url(url: str, frozen: bool | None = None) -> AppUrl | None:
    raw = str(url).strip()
    parts = urlsplit(raw)
    if parts.scheme.lower() != expected_url_scheme(frozen):
        return None

    action = parts.netloc or parts.path.lstrip('/').split('/', 1)[0]
    return AppUrl(
        raw=raw,
        scheme=parts.scheme.lower(),
        action=action,
        path=parts.path,
        params=tuple(parse_qsl(parts.query, keep_blank_values=True)),
        fragment=parts.fragment,
    )


def collect_app_urls(argv: Iterable[str] | None = None, frozen: bool | None = None) -> list[AppUrl]:
    if argv is None:
        current_argv = getattr(sys, 'argv', None) or []
        argv = current_argv[1:]
    urls = []
    for arg in argv:
        app_url = parse_app_url(arg, frozen=frozen)
        if app_url is not None:
            urls.append(app_url)
    return urls


class SingleInstanceServer:
    def __init__(self, on_message: Callable[[list[str]], None] | None = None):
        self._on_message = on_message
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._pending_messages: list[list[str]] = []
        self._message_lock = threading.Lock()

    def start(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind((IPC_HOST, IPC_PORT))
        sock.listen(5)
        sock.settimeout(0.25)
        self._sock = sock
        self._thread = threading.Thread(target=self._serve, name='ATLoggerSingleInstanceIPC', daemon=True)
        self._thread.start()

    def set_message_handler(self, on_message: Callable[[list[str]], None] | None):
        with self._message_lock:
            self._on_message = on_message
            pending_messages = self._pending_messages
            self._pending_messages = []
        if on_message is not None:
            for argv in pending_messages:
                on_message(argv)

    def close(self):
        self._stop_event.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=0.5)

    def _serve(self):
        while not self._stop_event.is_set():
            try:
                conn, _addr = self._sock.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            with conn:
                self._handle_connection(conn)

    def _handle_connection(self, conn: socket.socket):
        try:
            data = conn.recv(65536)
            message = json.loads(data.decode('utf-8'))
            if message.get('magic') != IPC_MAGIC:
                return
            argv = message.get('argv') or []
            if not isinstance(argv, list) or not all(isinstance(arg, str) for arg in argv):
                return
            conn.sendall(b'OK')
        except Exception as exc:
            log.warning('Single-Instance-Nachricht konnte nicht gelesen werden: %s', exc)
            return

        with self._message_lock:
            on_message = self._on_message
            if on_message is None:
                self._pending_messages.append(argv)
                return

        if on_message is not None:
            try:
                on_message(argv)
            except Exception:
                log.exception('Single-Instance-Nachricht konnte nicht verarbeitet werden')


def forward_to_primary_instance(argv: Iterable[str] | None = None) -> bool:
    if argv is None:
        current_argv = getattr(sys, 'argv', None) or []
        argv = current_argv[1:]
    payload = json.dumps({'magic': IPC_MAGIC, 'argv': list(argv)}, ensure_ascii=False).encode('utf-8')
    try:
        with socket.create_connection((IPC_HOST, IPC_PORT), timeout=IPC_TIMEOUT) as sock:
            sock.sendall(payload)
            sock.shutdown(socket.SHUT_WR)
            sock.settimeout(IPC_TIMEOUT)
            return sock.recv(2) == b'OK'
    except OSError as exc:
        log.warning('Laufende ATLogger-Instanz konnte nicht angesprochen werden: %s', exc)
        return False


def acquire_single_instance(argv: Iterable[str] | None = None, bypass: bool = False) -> SingleInstanceResult:
    if bypass:
        return SingleInstanceResult(is_primary=True)

    server = SingleInstanceServer()
    try:
        server.start()
    except OSError as exc:
        # Bind fehlgeschlagen — meistens läuft tatsächlich eine andere
        # Instanz, manchmal hält aber auch ein fremder Prozess (oder ein
        # TIME_WAIT-Socket) den Port. Erst Forwarding versuchen.
        if forward_to_primary_instance(argv):
            return SingleInstanceResult(is_primary=False, forwarded=True)
        # Keine antwortende Primärinstanz erreichbar — der Port ist
        # offenbar von etwas anderem belegt. Wir starten ohne IPC-Server
        # als Primärinstanz, damit der Benutzer die Anwendung trotzdem
        # öffnen kann.
        log.warning(
            'Single-Instance-Bind fehlgeschlagen (%s) und keine antwortende '
            'Instanz erreichbar — starte ohne IPC-Server als Primärinstanz.',
            exc,
        )
        return SingleInstanceResult(is_primary=True)
    return SingleInstanceResult(is_primary=True, server=server)
