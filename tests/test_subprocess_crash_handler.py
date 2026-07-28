# -*- coding: utf-8 -*-
"""Smoke-Test: Subprocess-Crash-Benachrichtigung via event_queue."""

import multiprocessing
import queue
import sys
import time

import pytest

from atl.crash_handler import (
    SubprocessCrashEvent,
    install_subprocess_crash_handler,
    send_subprocess_crash,
)


# ---------------------------------------------------------------------------
# Hilfsfunktionen für den Subprozess
# ---------------------------------------------------------------------------

def _crash_worker(q: multiprocessing.Queue) -> None:
    """Subprozess: nutzt try/except + send_subprocess_crash, wie es run() tut."""
    install_subprocess_crash_handler(q, 'TestWorker')
    try:
        raise RuntimeError("Absichtlicher Test-Crash")
    except Exception:
        send_subprocess_crash(q, 'TestWorker', sys.exc_info())
        raise


def _no_crash_worker(q: multiprocessing.Queue) -> None:
    """Subprozess: installiert den Crash-Handler, aber läuft normal durch."""
    install_subprocess_crash_handler(q, 'TestWorker')
    q.put('ok')


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestSubprocessCrashEvent:
    def test_attributes(self):
        evt = SubprocessCrashEvent(
            process_name='MyProc',
            traceback_text='Traceback ...',
            timestamp='2026-01-01T00:00:00',
        )
        assert evt.process_name == 'MyProc'
        assert evt.traceback_text == 'Traceback ...'
        assert evt.timestamp == '2026-01-01T00:00:00'

    def test_repr(self):
        evt = SubprocessCrashEvent('P', 'tb', 'ts')
        r = repr(evt)
        assert 'SubprocessCrashEvent' in r
        assert 'P' in r


class TestSendSubprocessCrash:
    """Direkte Unit-Tests für send_subprocess_crash – kein Subprozess nötig."""

    def test_sends_crash_event(self):
        q = multiprocessing.Queue()
        try:
            raise ValueError("Test-Fehler")
        except ValueError:
            send_subprocess_crash(q, 'UnitTestProc', sys.exc_info())
        # multiprocessing.Queue nutzt einen Hintergrund-Feeder-Thread; direkt nach
        # put_nowait() kann q.empty()/get_nowait() das Element noch nicht sehen.
        # Deshalb blockierend mit Timeout lesen (schlägt fehl, falls nichts ankommt).
        try:
            obj = q.get(timeout=5)
        except queue.Empty:
            pytest.fail("send_subprocess_crash hat kein SubprocessCrashEvent gesendet")
        assert isinstance(obj, SubprocessCrashEvent)
        assert obj.process_name == 'UnitTestProc'
        assert 'ValueError' in obj.traceback_text
        assert 'Test-Fehler' in obj.traceback_text

    def test_keyboard_interrupt_not_sent(self):
        q = multiprocessing.Queue()
        try:
            raise KeyboardInterrupt()
        except KeyboardInterrupt:
            send_subprocess_crash(q, 'UnitTestProc', sys.exc_info())
        assert q.empty(), "KeyboardInterrupt darf kein SubprocessCrashEvent erzeugen"

    def test_none_exc_type_not_sent(self):
        q = multiprocessing.Queue()
        send_subprocess_crash(q, 'UnitTestProc', (None, None, None))
        assert q.empty()


class TestInstallSubprocessCrashHandler:
    def test_crash_sends_event_to_queue(self):
        """Ein Crash im Subprozess muss ein SubprocessCrashEvent in die Queue legen."""
        ctx = multiprocessing.get_context('spawn')
        q = ctx.Queue()
        p = ctx.Process(target=_crash_worker, args=(q,))
        p.start()
        p.join(timeout=15)

        # Die Queue muss ein SubprocessCrashEvent enthalten. Blockierend mit
        # Timeout lesen, da der Feeder-Thread der Queue das Element evtl. noch
        # nicht vollständig übergeben hat, wenn join() zurückkehrt.
        try:
            obj = q.get(timeout=5)
        except queue.Empty:
            pytest.fail("Keine Nachricht in der Queue – Crash-Handler hat nicht funktioniert")
        assert isinstance(obj, SubprocessCrashEvent), f"Unerwarteter Typ: {type(obj)}"
        assert obj.process_name == 'TestWorker'
        assert 'RuntimeError' in obj.traceback_text
        assert 'Absichtlicher Test-Crash' in obj.traceback_text

    def test_no_crash_no_event(self):
        """Ohne Crash darf kein SubprocessCrashEvent gesendet werden."""
        ctx = multiprocessing.get_context('spawn')
        q = ctx.Queue()
        p = ctx.Process(target=_no_crash_worker, args=(q,))
        p.start()
        p.join(timeout=15)

        try:
            obj = q.get(timeout=5)
        except queue.Empty:
            pytest.fail("Keine Nachricht in der Queue – Subprozess hat nichts gesendet")
        # Es soll ein normales 'ok' ankommen, kein Crash-Event
        assert obj == 'ok'
        assert q.empty(), "Unerwartete weitere Nachrichten in der Queue"

    def test_keyboard_interrupt_not_captured(self):
        """send_subprocess_crash ignoriert KeyboardInterrupt."""
        q = multiprocessing.Queue()
        try:
            raise KeyboardInterrupt()
        except KeyboardInterrupt:
            send_subprocess_crash(q, 'DirectTest', sys.exc_info())
        time.sleep(0.05)
        assert q.empty(), "KeyboardInterrupt darf kein SubprocessCrashEvent erzeugen"
