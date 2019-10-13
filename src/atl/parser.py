# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import importlib
import multiprocessing
import queue
import time

from . import logger


class ParserProcess(multiprocessing.Process):

    # ----- methods for process -----

    @logger.log_it
    def __init__(self, serial_queue, event_queue, mcp_cmd_pipe):
        super().__init__(name='ParserProcess')
        self.serial_queue = serial_queue
        self.event_queue = event_queue
        self.mcp_cmd_pipe = mcp_cmd_pipe

        self.device_parser = None
        self.buffer = ''
        self.__stop_process__ = None
        self.log = None

    @logger.log_it
    def run(self):
        self.log = log = logger.get_logger()
        log.info(f'running parser process with PID {self.pid}')

        self.__stop_process__ = multiprocessing.Event()
        __stop_process__ = self.__stop_process__
        check_cmd_pipe = self.check_cmd_pipe
        check_serial_queue = self.check_serial_queue

        log.info("starting parser loop")
        while not __stop_process__.is_set():
            check_cmd_pipe()
            check_serial_queue()
            time.sleep(0.2)

        log.info('parser process ended')

    def check_cmd_pipe(self):
        try:
            if self.mcp_cmd_pipe.poll():
                try:
                    cmd = self.mcp_cmd_pipe.recv()
                except EOFError:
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
                    func = getattr(self, func, None)
                    if func:
                        func(*args)
                    else:
                        self.error()
        except BrokenPipeError:
            return

    @logger.log_it
    def error(self):
        self.log.warning("Something is wrong")

    @logger.log_it
    def stop(self):
        self.log.info('stop parser process requested')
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
        start = time.process_time()
        self.device_parser.parse_list(lines)
        t = time.process_time() - start
        print("processed in ", t)

        # with Pool() as pool:
        #     r = pool.imap(f, range(60000))

    @logger.log_it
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

    @logger.log_it
    def set_device(self, device_mod_name):
        parser = importlib.import_module(f'{device_mod_name}.parser')
        self.device_parser = parser.Parser(self.mcp_cmd_pipe, self.event_queue)
