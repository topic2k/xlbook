# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#


import multiprocessing
import os
import sys
import threading

from .logger import get_logger


# ----------------------------------------------------------------------------
# The following code is needed for pyinstaller --onefile
# https://github.com/pyinstaller/pyinstaller/wiki/Recipe-Multiprocessing
#
# Module multiprocessing is organized differently in Python 3.4+
try:
    # Python 3.4+
    if sys.platform.startswith('win'):
        import multiprocessing.popen_spawn_win32 as forking
    else:
        import multiprocessing.popen_fork as forking
except ImportError:
    import multiprocessing.forking as forking

if sys.platform.startswith('win'):
    # First define a modified version of Popen.
    class _Popen(forking.Popen):
        def __init__(self, *args, **kw):
            if hasattr(sys, 'frozen'):
                # We have to set original _MEIPASS2 value from sys._MEIPASS
                # to get --onefile mode working.
                os.putenv('_MEIPASS2', sys._MEIPASS)
            try:
                super(_Popen, self).__init__(*args, **kw)
            finally:
                if hasattr(sys, 'frozen'):
                    # On some platforms (e.g. AIX) 'os.unsetenv()' is not
                    # available. In those cases we cannot delete the variable
                    # but only set it to the empty string. The bootloader
                    # can handle this case.
                    if hasattr(os, 'unsetenv'):
                        os.unsetenv('_MEIPASS2')
                    else:
                        os.putenv('_MEIPASS2', '')

    # Second override 'Popen' class with our modified version.
    forking.Popen = _Popen
# ----------------------------------------------------------------------------


class ParserProcess(multiprocessing.Process):

    # ----- methods for process -----

    def __init__(self, serial_queue, cmd_pipe, event_queue):
        super().__init__(name='ParserProcess')
        self.serial_queue = serial_queue
        self.cmd_pipe = cmd_pipe
        self.event_queue = event_queue
        self.device = None
        self.buffer = ''
        self.__stop_process__ = None
        self.logger = None

    def run(self):
        self.logger = log = get_logger()
        log.info(f'running parser process with PID {self.pid}')

        self.__stop_process__ = multiprocessing.Event()
        __stop_process__ = self.__stop_process__
        check_cmd_pipe = self.check_cmd_pipe
        parser = self.parser

        log.info("starting parser loop")
        while not __stop_process__.is_set():
            check_cmd_pipe()
            parser()

        log.info('parser process ended')

    def check_cmd_pipe(self):
        try:
            if self.cmd_pipe.poll():
                try:
                    cmd = self.cmd_pipe.recv()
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

    def error(self, *args):
        self.logger.warning("Something is wrong")

    def stop(self):
        self.logger.info('stop parser process requested')
        self.__stop_process__.set()

    def parser(self):
        serqueue = self.serial_queue
        device = self.device
        logger = self.logger
        if not device or serqueue.empty():
            return

        text = serqueue.get_nowait()
        if not text:
            return

        buffer = self.buffer
        text = device.decode_text(text)
        buffer += text
        pos = buffer.find('\n')
        while pos != -1:
            line = buffer[:pos]
            buffer = buffer[pos + 1:]
            pos = buffer.find('\n')
            logger.debug(line)
            device.parse_line(line)
        self.buffer = buffer

    # ----- commands (executed through command pipe) -----

    def set_device(self, device):
        self.device = device(self.event_queue, self.cmd_pipe)


class ParserThread(threading.Thread):
    """
        Thread that parses the incoming traffic.
    """

    def __init__(self, serqueue):
        super().__init__(name='ParserThread')
        self.queue = serqueue
        self.device = None
        self.__stop_parser = threading.Event()
        self.buffer = ''
        self.logger = get_logger()

    def run(self):
        serqueue = self.queue
        logger = self.logger
        logger.info('running parser thread')
        __stop_parser = self.__stop_parser

        while not __stop_parser.isSet():
            if not self.device:
                continue
            if serqueue.empty():
                continue
            text = serqueue.get_nowait()
            if not text:
                continue
            text = self.device.DecodeStr(text)
            self.buffer += text
            pos = self.buffer.find('\n')
            while pos != -1:
                line = self.buffer[:pos]
                self.buffer = self.buffer[pos + 1:]
                pos = self.buffer.find('\n')
                self.logger.debug(line)
                self.device.GetEventEntry(line)
        logger.info('parser thread ended')

    def stop(self):
        self.logger.info('stop parser thread requested')
        self.__stop_parser.set()

    def set_device(self, device):
        if self.device:
            self.device.Disable()
        self.device = device
        self.device.Enable()
