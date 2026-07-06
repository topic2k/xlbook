# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
from __future__ import annotations

import importlib
import multiprocessing
import sys
import time

import serialx as serial

from . import logger
from .config import DEFAULT_TIMEOUT
from .crash_handler import install_subprocess_crash_handler, send_subprocess_crash


class SerialProcess(multiprocessing.Process):

    # ----- methods for process -----

    @logger.log_it
    def __init__(self, raw_queue: multiprocessing.Queue, serial_queue: multiprocessing.Queue, cmd_queue,
                 event_queue: multiprocessing.Queue | None = None) -> None:
        """
        :param raw_queue: Queue receiving decoded text for the raw-log view.
        :param serial_queue: Queue for forwarding decoded text to ParserProcess.
        :param cmd_queue: Pipe end for receiving commands from the main process.
        :param event_queue: Optional queue for sending crash events to the main process.
        """
        super().__init__(name='SerialProcess')
        self.reader = None
        self.raw_queue = raw_queue
        self.serial_queue = serial_queue
        self.cmd_queue = cmd_queue
        self.event_queue = event_queue
        self.codepage = 'cp850'
        # Standard-Lese-Funktionen setzen; können durch set_device() überschrieben werden
        self.readline = self.read_line
        self.read = self.read_n
        self.__stop_process__ = None
        self.com = None
        # Logger sofort initialisieren, damit Aufrufe auch außerhalb von run() (z. B. in Tests)
        # nicht auf ein None-Objekt treffen. In run() wird er erneut gesetzt.
        self.log = logger.get_logger()
        # Noch nicht angewendete serielle Konfiguration puffern, bis eine Instanz existiert
        self._pending_serialcfg = None

    @logger.log_it
    def run(self):
        self.log = log = logger.get_logger()
        if self.event_queue is not None:
            install_subprocess_crash_handler(self.event_queue, self.name)
        log.info(f'running serial process with PID {self.pid}')

        try:
            __stop_process__ = self.__stop_process__ = multiprocessing.Event()
            check_cmd_pipe = self.check_cmd_pipe
            self.com = serial.Serial()

            log.info("starting comport loop")
            while not __stop_process__.is_set():
                check_cmd_pipe()
                self.serial_read()
            self.close()
            log.info('serial process ended')
        except Exception:
            if self.event_queue is not None:
                send_subprocess_crash(self.event_queue, self.name, sys.exc_info())
            raise

    def check_cmd_pipe(self) -> None:
        """Process one pending command from the main process pipe, if any."""
        cmd_queue = self.cmd_queue
        try:
            if cmd_queue.poll():
                args = []
                try:
                    cmd = cmd_queue.recv()
                except EOFError:
                    return
                if not cmd:
                    return
                if isinstance(cmd, (list, tuple)):
                    cmd, args = cmd[0], cmd[1:]
                if callable(cmd):
                    if type(cmd) == type:
                        # cmd is a class
                        return
                    else:
                        # cmd is a function
                        func = cmd
                else:
                    func = getattr(self, cmd, None)
                if func:
                    func(*args)
                else:
                    self.error()
        except BrokenPipeError:
            return

    @logger.log_it
    def error(self):
        self.log.warning("Something is wrong")

    def serial_read(self) -> None:
        """Read available bytes from the serial port, decode, and enqueue."""
        com = self.com
        # Nur lesen, wenn eine geöffnete Schnittstelle vorhanden ist
        if not com or not getattr(com, 'is_open', False):
            # kurze Pause, um Busy-Loop zu vermeiden, bis der Port geöffnet wird
            time.sleep(0.02)
            return
        try:
            # Bytes lesen
            raw = self.readline(com)
        except (AttributeError, TypeError, TimeoutError, OSError, serial.SerialException):
            # TODO: check for com error and give a message (dialog)
            return

        if raw:
            # Hinweis: Im Zeilenmodus KEINE zusätzlichen 'pending' Bytes anhängen.
            # Der URL-Tester gibt pro Iteration genau eine Zeile aus; das Nachladen
            # von Restbytes würde Zeilengrenzen zerstören und zu vermischten Ausgaben führen.
            try:
                # Immer mit Fehlerstrategie 'replace' decodieren, damit Parser stets str erhält
                decoded = raw.decode(self.codepage, errors='replace')
            except Exception:
                # Letzte Rückfallebene: latin-1 ist verlustarm (1:1 Mapping für 0..255)
                try:
                    decoded = raw.decode('latin-1', errors='replace')
                except Exception:
                    # Sollte praktisch nie passieren; in dem Fall nichts enqueuen
                    return

            # Parser- und Raw-Log-Pfade: beide erhalten den decodierten Text
            self.serial_queue.put_nowait(decoded)
            self.raw_queue.put_nowait(decoded)

    @staticmethod
    def read_line(com):
        return com.readline()

    @staticmethod
    def read_n(com, n):
        return com.read(n)

    # ----- commands (executed through command pipe) -----

    @logger.log_it
    def stop(self):
        self.__stop_process__.set()

    @logger.log_it
    def close(self):
        if self.com and self.com.is_open:
            try:
                self.com.close()
            except Exception:
                self.log.warning('Fehler beim Schließen des COM-Ports (ignoriert)', exc_info=True)
        self.cmd_queue.send(('on_comport_status', False))

    @logger.log_it
    def get_status(self):
        if self.com:
            self.cmd_queue.send(('on_comport_status', self.com.is_open))
        else:
            self.cmd_queue.send(('on_comport_status', False))

    @logger.log_it
    def open(self):
        com = self.com
        if com and com.is_open:
            self.cmd_queue.send(('on_comport_status', True))
            return
        elif com and not com.is_open:
            # SerialX: Pfad/URL muss beim Erzeugen angegeben werden – Eigenschaften sind i. d. R. read-only.
            # Daher hier ggf. NEUE Instanz anhand des (pending) Pfads erstellen.
            try:
                pending = getattr(self, '_pending_serialcfg', None) or {}
                path = (pending.get('path') or pending.get('port') or
                        getattr(com, 'path', None) or getattr(com, 'port', None))
                try:
                    logger.debug("open(): applying pending serial configuration (existing instance)")
                    logger.debug(f"open(): effective path={path!r}")
                except Exception:
                    pass
                if not path:
                    self.log.warning('cannot open serial port: no path/port configured')
                    self.cmd_queue.send('on_comport_error')
                    self.get_status()
                    return
                # Erzeuge passende Instanz je nach Schema
                if isinstance(path, str) and '://' in path:
                    try:
                        self.log.debug(f"creating URL-based serial for {path}")
                        new_com = serial.serial_for_url(
                            path,
                            read_timeout=DEFAULT_TIMEOUT,
                            write_timeout=None,
                        )
                        self.com = com = new_com
                    except (OSError, TimeoutError, serial.SerialException):
                        self.log.warning('problem creating url-port', exc_info=True)
                        self.cmd_queue.send('on_comport_error')
                        return
                else:
                    try:
                        self.log.debug(f"creating Serial(path={path!r})")
                        self.com = com = serial.Serial(
                            path=path,
                            read_timeout=DEFAULT_TIMEOUT,
                            write_timeout=None,
                        )
                    except (OSError, TimeoutError, serial.SerialException):
                        self.log.warning('problem creating serial instance', exc_info=True)
                        self.cmd_queue.send('on_comport_error')
                        return
                # Restliche (nicht-Pfad) Parameter der pending-Config anwenden
                if pending:
                    self.set_config(pending)
                # Öffnen, falls nicht bereits offen
                if not com.is_open:
                    com.open()
            except (OSError, TimeoutError, serial.SerialException):
                self.log.warning('problem opening comport', exc_info=True)
                self.cmd_queue.send('on_comport_error')
                pass
            self.get_status()
            return
        try:
            self.log.debug("new Serial instance (no prior instance)")
            # Falls bereits ein pending-Pfad existiert, direkt mit Pfad instanziieren
            pending = getattr(self, '_pending_serialcfg', None) or {}
            path = pending.get('path') or pending.get('port')
            if path and isinstance(path, str) and '://' in path:
                self.log.debug(f"creating URL-based serial for {path}")
                self.com = com = serial.serial_for_url(
                    path,
                    read_timeout=DEFAULT_TIMEOUT,
                    write_timeout=None,
                )
            else:
                # Ohne/mit normalem Pfad: Standard-Serial erstellen (path kann None sein)
                self.com = com = serial.Serial(
                    path=path,
                    read_timeout=DEFAULT_TIMEOUT,
                    write_timeout=None,
                )
        except (OSError, TimeoutError, serial.SerialException):
            self.log.error(f'ERROR on comport open: {sys.exc_info()}')
            self.cmd_queue.send('on_comport_error')
            self.com = None
        else:
            # Nach Erstellung einer neuen Instanz ggf. ausstehende Konfiguration anwenden
            if getattr(self, '_pending_serialcfg', None):
                try:
                    logger.debug("open(): applying pending serial configuration")
                except Exception:
                    pass
                # set_config übernimmt Normalisierung und Setzen von Pfad/Eigenschaften
                self.set_config(self._pending_serialcfg)
            if not com.is_open:
                # Instanz öffnen (Pfad wurde bereits im Konstruktor gesetzt)
                try:
                    com.open()
                except (OSError, TimeoutError, serial.SerialException):
                    self.log.warning('problem opening comport', exc_info=True)
                    self.cmd_queue.send('on_comport_error')
                    return
                self.cmd_queue.send(('on_comport_status', True))

    @logger.log_it
    def set_config(self, serialcfg):
        """

        :param dict serialcfg:
        """
        # Immer die letzte Konfiguration puffern (auch wenn noch keine Instanz existiert)
        if not isinstance(serialcfg, dict):
            return
        try:
            self._pending_serialcfg = serialcfg.copy()
            logger.debug(f"set_config: pending path={(serialcfg.get('path') or serialcfg.get('port'))!r}")
        except Exception:
            self._pending_serialcfg = serialcfg

        com = self.com
        if not com:
            # Wird beim nächsten open() angewendet
            return
        # --- Helper conversions for SerialX enums / property names ---
        def _to_parity(val):
            # Accept SerialX Parity enum directly
            if isinstance(val, getattr(serial, 'Parity')):
                return val
            # Accept pyserial compatibility constants from serialx.compat
            try:
                if val == getattr(serial, 'PARITY_NONE'):
                    return serial.Parity.NONE
                if val == getattr(serial, 'PARITY_EVEN'):
                    return serial.Parity.EVEN
                if val == getattr(serial, 'PARITY_ODD'):
                    return serial.Parity.ODD
                if val == getattr(serial, 'PARITY_MARK'):
                    return serial.Parity.MARK
                if val == getattr(serial, 'PARITY_SPACE'):
                    return serial.Parity.SPACE
            except Exception:
                pass
            # Accept short/long string forms
            if isinstance(val, str):
                c = val.strip().upper()[:1]
                if c == 'N':
                    return serial.Parity.NONE
                if c == 'E':
                    return serial.Parity.EVEN
                if c == 'O':
                    return serial.Parity.ODD
                if c == 'M':
                    return serial.Parity.MARK
                if c == 'S':
                    return serial.Parity.SPACE
            # Fallback: return as-is; SerialX may coerce or reject
            return val

        def _to_stopbits(val):
            # Accept SerialX StopBits enum directly
            if isinstance(val, getattr(serial, 'StopBits')):
                return val
            # Accept pyserial compatibility constants
            try:
                if val == getattr(serial, 'STOPBITS_ONE'):
                    return serial.StopBits.ONE
                if val == getattr(serial, 'STOPBITS_ONE_POINT_FIVE'):
                    return serial.StopBits.ONE_POINT_FIVE
                if val == getattr(serial, 'STOPBITS_TWO'):
                    return serial.StopBits.TWO
            except Exception:
                pass
            # Accept numeric forms 1, 1.5, 2
            try:
                if isinstance(val, (int, float)):
                    if float(val) == 1.0:
                        return serial.StopBits.ONE
                    if float(val) == 1.5:
                        return serial.StopBits.ONE_POINT_FIVE
                    if float(val) == 2.0:
                        return serial.StopBits.TWO
            except Exception:
                pass
            return val

        def _to_byte_size(val):
            # Accept pyserial-style constants
            try:
                if val == getattr(serial, 'FIVEBITS'):
                    return 5
                if val == getattr(serial, 'SIXBITS'):
                    return 6
                if val == getattr(serial, 'SEVENBITS'):
                    return 7
                if val == getattr(serial, 'EIGHTBITS'):
                    return 8
            except Exception:
                pass
            # Coerce string numerals
            if isinstance(val, str) and val.isdigit():
                try:
                    return int(val)
                except ValueError:
                    return val
            return val

        # Pfad/Port setzen – serialx bevorzugt 'path'; erlauben Fallback 'port'
        if 'path' in serialcfg and serialcfg['path'] is not None:
            val = serialcfg['path']
            try:
                setattr(com, 'path', val)
            except Exception:
                # Fallback: versuche 'port'
                try:
                    setattr(com, 'port', val)
                except Exception:
                    pass
        elif 'port' in serialcfg and serialcfg['port'] is not None:
            val = serialcfg['port']
            # zuerst path versuchen, dann port
            try:
                setattr(com, 'path', val)
            except Exception:
                try:
                    setattr(com, 'port', val)
                except Exception:
                    pass
        # Übrige Einstellungen anwenden – Schlüssel/Werte für SerialX normalisieren
        for key, value in serialcfg.items():
            if key in ('path', 'port'):
                continue
            norm_key = key
            norm_val = value
            # Schlüssel-Mappings (pyserial → serialx)
            if key in ('bytesize', 'byte_size', 'data_bits'):
                norm_key = 'byte_size'
                norm_val = _to_byte_size(value)
            elif key in ('stop_bits', 'stopbits'):
                norm_key = 'stopbits'
                norm_val = _to_stopbits(value)
            elif key == 'parity':
                norm_val = _to_parity(value)
            elif key == 'timeout':
                # pyserial alias → serialx read_timeout
                norm_key = 'read_timeout'

            try:
                setattr(com, norm_key, norm_val)
            except Exception:
                # Ignorieren: serialx kann von pyserial abweichende Eigenschaftsnamen verwenden
                pass
        try:
            logger.debug(f"set_config: applied to instance path={(getattr(com,'path',None) or getattr(com,'port',None))!r}")
        except Exception:
            pass

    @logger.log_it
    def set_status(self, status: bool) -> None:
        """

        :param bool status: 
        """
        if status:
            self.open()
        else:
            self.close()

    def set_device(self, device_mod_name: str, codepage: str = 'cp850') -> None:
        """Load the readline module for the given device package and set the codepage."""
        self.codepage = codepage
        try:
            self.reader = importlib.import_module(f'{device_mod_name}.readline')
        except ModuleNotFoundError:
            self.readline = self.read_line
            self.read = self.read_n
            self.reader = None
        else:
            self.readline = self.reader.readline
            self.read = self.reader.read_n

    def clear_log(self) -> None:
        """Clear the readline history buffer in the active device reader."""
        if self.reader:
            self.reader.History.log = list()
