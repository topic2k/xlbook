# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import importlib
import multiprocessing
import sys
import time

import serial

from . import logger
from .config import DEFAULT_TIMEOUT


class SerialProcess(multiprocessing.Process):

    # ----- methods for process -----

    @logger.log_it
    def __init__(self, raw_queue: multiprocessing.Queue, serial_queue: multiprocessing.Queue, cmd_queue) -> None:
        """
        :param raw_queue: Queue receiving raw (undecoded) bytes for the raw-log view.
        :param serial_queue: Queue for forwarding decoded text to ParserProcess.
        :param cmd_queue: Pipe end for receiving commands from the main process.
        """
        super().__init__(name='SerialProcess')
        self.reader = None
        self.raw_queue = raw_queue
        self.serial_queue = serial_queue
        self.cmd_queue = cmd_queue
        self.codepage = 'cp850'
        self.readline = None
        self.read = None
        self.__stop_process__ = None
        self.com = None
        self.log = None

    @logger.log_it
    def run(self):
        self.log = log = logger.get_logger()
        log.info(f'running serial process with PID {self.pid}')

        __stop_process__ = self.__stop_process__ = multiprocessing.Event()
        check_cmd_pipe = self.check_cmd_pipe
        self.com = serial.Serial()

        log.info("starting comport loop")
        while not __stop_process__.is_set():
            check_cmd_pipe()
            self.serial_read()
        self.close()
        log.info('serial process ended')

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
        try:
            text = self.readline(com)
        except (AttributeError, TypeError, serial.SerialException):
            # TODO: check for com error and give a message (dialog)
            return

        if text:
            if com.in_waiting:
                text += self.read(com, com.in_waiting)
            try:
                decoded = text.decode(self.codepage)
            except UnicodeDecodeError:
                self.log.warning(f'UnicodeDecodeError beim Lesen vom COM-Port (codepage={self.codepage!r}): {text!r}')
                decoded = text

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
            self.com.close()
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
            try:
                com.open()
            except serial.SerialException:
                self.log.warning(f'problem opening comport: {sys.exc_info()}')
                self.cmd_queue.send('on_comport_error')
                pass
            self.get_status()
            return
        try:
            self.log.debug("new Serial instance")
            self.com = com = serial.Serial(
                timeout=DEFAULT_TIMEOUT,
                write_timeout=None,
                inter_byte_timeout=None,
            )
        except serial.SerialException:
            self.log.error(f'ERROR on comport open: {sys.exc_info()}')
            self.cmd_queue.send('on_comport_error')
            self.com = None
        else:
            if not com.is_open:
                com.open()
                self.cmd_queue.send(('on_comport_status', True))

    @logger.log_it
    def set_config(self, serialcfg):
        """

        :param dict serialcfg:
        """
        self.com.apply_settings(serialcfg)
        self.com.port = serialcfg['port']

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
