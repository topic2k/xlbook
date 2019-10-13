# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import multiprocessing
import time

import serial

from . import logger


class SerialProcess(multiprocessing.Process):

    # ----- methods for process -----

    @logger.log_it
    def __init__(self, raw_queue, serial_queue, cmd_queue):
        super().__init__(name='SerialProcess')
        self.raw_queue = raw_queue
        self.serial_queue = serial_queue
        self.cmd_queue = cmd_queue
        self.__stop_process__ = None
        self.com = None
        self.log = None

    @logger.log_it
    def run(self):
        self.log = log = logger.get_logger()
        log.info(f'running serial process with PID {self.pid}')

        __stop_process__ = self.__stop_process__ = multiprocessing.Event()
        check_cmd_pipe = self.check_cmd_pipe
        serial_read = self.serial_read
        self.com = serial.Serial()

        log.info("starting comport loop")
        while not __stop_process__.is_set():
            check_cmd_pipe()
            serial_read()
            time.sleep(.2)
        self.close()
        log.info('serial process ended')

    def check_cmd_pipe(self):
        cmd_queue = self.cmd_queue
        try:
            if cmd_queue.poll():
                args = []
                try:
                    cmd = cmd_queue.recv()
                except EOFError:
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

    def serial_read(self):
        com = self.com
        try:
            text = com.readline()
            # if not com.inWaiting():
            #     return
            # text = com.read(1)
        except (AttributeError, TypeError, serial.SerialException):
            # TODO: check for com error and give a message (dialog)
            return

        if text:
            if com.inWaiting():
                text += com.read(com.inWaiting())
            self.serial_queue.put_nowait(text)
            self.raw_queue.put_nowait(text)

    # ----- commands (executed through command pipe) -----

    @logger.log_it
    def stop(self):
        self.__stop_process__.set()

    @logger.log_it
    def close(self):
        if self.com and self.com.isOpen():
            self.com.close()
        self.cmd_queue.send(('on_comport_status', False))

    @logger.log_it
    def get_status(self):
        if self.com:
            self.cmd_queue.send(('on_comport_status', self.com.isOpen()))
        else:
            self.cmd_queue.send(('on_comport_status', False))

    @logger.log_it
    def open(self):
        com = self.com
        if com and com.isOpen():
            self.cmd_queue.send(('on_comport_status', True))
            return
        elif com and not com.isOpen():
            try:
                com.open()
            except serial.SerialException:
                # TODO: beep, info statusbar
                import sys
                self.log.info(f'problem opening comport: {sys.exc_info()}')
                self.cmd_queue.send('on_comport_error')
                pass
            self.get_status()
            return
        try:
            self.log.info("######## new Serial instance")
            self.com = com = serial.Serial(
                port='COM4',
                baudrate=9600,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=0.5,
                rtscts=False,
                write_timeout=None,
                dsrdtr=False,
                inter_byte_timeout=None,
            )
        except serial.SerialException:
            import sys
            self.log.error(f'ERROR on comport open: {sys.exc_info()}')
            self.cmd_queue.send('on_comport_error')
            self.com = None
        else:
            if not com.isOpen():
                com.open()
                self.cmd_queue.send(('on_comport_status', True))

    @logger.log_it
    def set_config(self, serialcfg):
        """

        :param dict serialcfg:
        """
        self.com.apply_settings(serialcfg)
        self.com.setPort(serialcfg['port'])

    @logger.log_it
    def set_status(self, status: bool) -> None:
        """

        :param bool status: 
        """
        if status:
            self.open()
        else:
            self.close()
