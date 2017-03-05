# -*- coding: utf-8 -*-

import logging
import multiprocessing

import serial

logger = logging.getLogger('atl.comport')
logger.setLevel(logging.DEBUG)


class SerialProcess(object):
    def __init__(self, serial_queue):
        self.__stop_serial = multiprocessing.Event()
        self.__close_comport = multiprocessing.Event()
        self.__open_comport = multiprocessing.Event()
        self.process = multiprocessing.Process(
            target=self.serial_process,
            name='SerialProcess',
            args=(serial_queue,),
        )
        self.process.start()

    def serial_process(self, serqueue):
        logger.info('running serial process')

        stop_serial = self.__stop_serial
        __close_comport = self.__close_comport
        __open_comport = self.__open_comport

        def open_com():
            # TODO: load settings from file
            try:
                com = serial.Serial(
                    port='COM4:',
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
                logger.info('comport opened: {}'.format(sys.exc_info()))
                com = None
            else:
                if not com.isOpen():
                    com.open()
                logger.info('comport opened')
            return com
        comport = open_com()

        while not stop_serial.is_set():
            if __close_comport.is_set():
                __close_comport.clear()
                if comport:
                    comport.close()
                    logger.info('comport closed')
            if __open_comport.is_set():
                __open_comport.clear()
                comport = open_com()
                logger.info('comport opened')

            if comport and not comport.isOpen():
                continue

            try:
                text = comport.read(1)
            except (AttributeError, TypeError, serial.SerialException):
                pass
            else:
                if text:
                    if comport.inWaiting():
                        text += comport.read(comport.inWaiting())
                    serqueue.put_nowait(text)

        if comport and comport.isOpen():
            comport.close()
            logger.info('comport closed')
        logger.info('serial process ended')

    def stop(self):
        logger.info('stop serial process requested')
        self.__stop_serial.set()

    def close_comport(self):
        logger.info('close comport requested')
        self.__close_comport.set()

    def open_comport(self):
        logger.info('open comport requested')
        self.__open_comport.set()
