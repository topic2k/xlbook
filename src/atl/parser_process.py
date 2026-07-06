# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import importlib
import multiprocessing
import queue
import sys
import time

from . import logger
from .crash_handler import install_subprocess_crash_handler, send_subprocess_crash


class ParserProcess(multiprocessing.Process):

    # ----- methods for process -----

    def __init__(self, serial_queue: multiprocessing.Queue, event_queue: multiprocessing.Queue, mcp_cmd_pipe) -> None:
        """
        :param serial_queue: Queue receiving decoded text lines from SerialProcess.
        :param event_queue: Queue for sending parsed events to the GUI process.
        :param mcp_cmd_pipe: Pipe end for receiving commands from the main process.
        """
        super().__init__(name='ParserProcess')
        self.serial_queue = serial_queue
        self.event_queue = event_queue
        self.mcp_cmd_pipe = mcp_cmd_pipe

        self.device_parser = None
        self.buffer = ''
        self.__stop_process__ = None
        self.log = None

    def run(self) -> None:
        """Main loop: alternately drains the command pipe and the serial text queue."""
        self.log = logger.get_logger()
        install_subprocess_crash_handler(self.event_queue, self.name)

        try:
            self.__stop_process__ = multiprocessing.Event()
            __stop_process__ = self.__stop_process__

            while not __stop_process__.is_set():
                try:
                    self.check_cmd_pipe()
                    self.check_serial_queue()
                    # Brief sleep to avoid 100% CPU when idle
                    time.sleep(0.01)
                except Exception as e:
                    self.log.exception(f"Exception in ParserProcess: {e}")
                    # Optional: Decide if we want to continue or stop
                    # For now, let's continue to be resilient
                    time.sleep(1)
        except Exception:
            send_subprocess_crash(self.event_queue, self.name, sys.exc_info())
            raise

    def check_cmd_pipe(self) -> None:
        """Process one pending command from the main process pipe, if any."""
        try:
            if self.mcp_cmd_pipe.poll():
                try:
                    cmd = self.mcp_cmd_pipe.recv()
                except EOFError:
                    return
                if not cmd:
                    return
                if isinstance(cmd, (list, tuple)):
                    func, args = cmd[0], cmd[1:]
                elif isinstance(cmd, str):
                    func = getattr(self, cmd, self.error)
                    func()
                    return
                else:
                    return
                if callable(func):
                    if type(func) == type:
                        # func is a class
                        pass
                    else:
                        # func is a function
                        func(*args)
                else:
                    func = getattr(self, func, self.error)
                    func(*args)
        except BrokenPipeError:
            return

    def error(self, *args, **kwargs):
        self.log.warning(f"Parser says: Something is wrong (args={args}, kwargs={kwargs})")

    def stop(self) -> None:
        """Signal the main loop to exit cleanly."""
        self.__stop_process__.set()

    def check_serial_queue(self) -> None:
        """Dequeue one text item from the serial queue and dispatch to the device parser."""
        try:
            text = self.serial_queue.get_nowait()
        except queue.Empty:
            return
        if text:
            self.log.info(f"ParserProcess: Received from serial_queue: {repr(text)}")
            if isinstance(text, list):
                self.parse_list(text)
            else:
                self.parser(text)

    def parse_list(self, lines):
        self.device_parser.parse_list(lines)

    def parser(self, text):
        if not self.device_parser:
            return
        buffer = self.buffer
        buffer += text
        pos = buffer.find('\n')
        while pos != -1:
            line = buffer[:pos]
            self.device_parser.parse_line(line)
            buffer = buffer[pos + 1:]
            pos = buffer.find('\n')
        self.buffer = buffer

    # ----- commands (executed through command pipe) -----

    def set_device(self, device_mod_name: str) -> None:
        """Load and instantiate the parser module for the given device package."""
        parser = importlib.import_module(f'{device_mod_name}.parser')
        self.device_parser = parser.Parser(self.mcp_cmd_pipe, self.event_queue)
        self.log.info(f'ParserProcess: Gerät geladen: {device_mod_name}')

    def set_ntfy_config(self, config) -> None:
        """Übergibt die ntfy-Config an den aktiven Parser."""
        if self.device_parser:
            self.device_parser.set_ntfy_config(config)

    def set_synochat_config(self, config) -> None:
        """Übergibt die Synology Chat-Config an den aktiven Parser."""
        if self.device_parser:
            self.device_parser.set_synochat_config(config)

    def clear_log(self) -> None:
        """Delegate log-clear to the active device parser."""
        self.device_parser.clear_log()