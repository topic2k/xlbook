# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import importlib
import multiprocessing
import queue
import time

from . import logger


class ParserProcess(multiprocessing.Process):

    # ----- methods for process -----

    def __init__(self, serial_queue, event_queue, mcp_cmd_pipe):
        super().__init__(name='ParserProcess')
        self.serial_queue = serial_queue
        self.event_queue = event_queue
        self.mcp_cmd_pipe = mcp_cmd_pipe

        self.device_parser = None
        self.buffer = ''
        self.__stop_process__ = None
        self.log = None

    def run(self):
        self.log = logger.get_logger()

        self.__stop_process__ = multiprocessing.Event()
        __stop_process__ = self.__stop_process__
        check_cmd_pipe = self.check_cmd_pipe
        check_serial_queue = self.check_serial_queue

        while not __stop_process__.is_set():
            check_cmd_pipe()
            check_serial_queue()

    def check_cmd_pipe(self):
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
        self.log.warning(f"Parser says: Something is wrong (args={args}, kwargs={kwargs}")

    def stop(self):
        self.__stop_process__.set()

    def check_serial_queue(self):
        try:
            text = self.serial_queue.get_nowait()
        except queue.Empty:
            return
        if text:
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

    def set_device(self, device_mod_name):
        parser = importlib.import_module(f'{device_mod_name}.parser')
        self.device_parser = parser.Parser(self.mcp_cmd_pipe, self.event_queue)

    def clear_log(self):
        self.device_parser.clear_log()