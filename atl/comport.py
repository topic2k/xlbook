# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import multiprocessing
import serial


try:
    from .logger import get_logger
except ImportError:
    from logger import get_logger


class SerialProcess(multiprocessing.Process):
    def __init__(self, serial_queue, cmd_queue=None):
        super().__init__(name='SerialProcess')
        self.serial_queue = serial_queue
        self.cmd_queue = cmd_queue
        self.com = None
        self.__stop_serial = multiprocessing.Event()

    def error(self):
        self.log.warning("Something is wrong")

    def open_comport(self):
        self.log.info('open comport requested')
        #self.cmd_queue.send(('on_comport_status', False))
        # TODO: load settings from file
        com = self.com
        if com and com.isOpen():
            self.cmd_queue.send(('on_comport_status', True))
            return
        elif com and not com.isOpen():
            com.open()
            self.cmd_queue.send(('on_comport_status', True))
            return
        try:
            self.com = com = serial.Serial(
                port='COM6:',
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
            self.com = None
        else:
            if not com.isOpen():
                com.open()
                self.cmd_queue.send(('on_comport_status', True))
            self.log.info('comport opened')
        return

    def run(self):
        self.log = log = get_logger()
        log.info(f'running serial process with PID {self.pid}')
        
        cmd_queue = self.cmd_queue
        stop_serial = self.__stop_serial
        serial_read = self.serial_read
        self.open_comport()

        log.info("starting main comport loop")
        while not stop_serial.is_set():
            if cmd_queue.poll():
                cmd = cmd_queue.recv()
                if isinstance(cmd, (list, tuple)):
                    cmd, args = cmd[0], cmd[1:]
                else:
                    args = []
                func = getattr(self, cmd, self.error)
                func(*args)
            serial_read()
        self.close_comport()
        log.info('serial process ended')

    def serial_read(self):
        com = self.com
        try:
            text = com.read(1)
        except (AttributeError, TypeError, serial.SerialException):
            # TODO: check for com error and give a message (dialog)
            pass
        else:
            if text:
                if com.inWaiting():
                    text += com.read(com.inWaiting())
                self.serial_queue.put_nowait(text)

    def stop(self):
        self.log.info('stop serial process requested')
        self.__stop_serial.set()

    def close_comport(self):
        self.log.info('close comport requested')
        if self.com and self.com.isOpen():
            self.com.close()
            self.cmd_queue.send(('on_comport_status', False))
            self.log.info('comport closed')

    def get_comport_status(self):
        self.log.info("comport status requested")
        if self.com:
            self.cmd_queue.send(('on_comport_status', self.com.isOpen()))
        else:
            self.cmd_queue.send(('on_comport_status', False))


if __name__ == '__main__':
    #multiprocessing.log_to_stderr()
    logger = get_logger()
    logger.info(f"starting main")

    serial_queue = multiprocessing.Queue()
    cmd_main, cmd_comport = multiprocessing.Pipe()

    proc = SerialProcess(serial_queue, cmd_comport)
    proc.start()
    cmd_main.send("get_comport_status")
    cmd_main.send("stop")
    proc.join()
    while cmd_main.poll():
        cmd = cmd_main.recv()
        print(cmd)
