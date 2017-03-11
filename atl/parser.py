# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging
import threading

logger = logging.getLogger('atl.parser')
#logger.setLevel(logging.DEBUG)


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

    def run(self):
        serqueue = self.queue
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
                logger.debug(line)
                self.device.GetEventEntry(line)
        logger.info('parser thread ended')

    def stop(self):
        logger.info('stop parser thread requested')
        self.__stop_parser.set()

    def set_device(self, device):
        if self.device:
            self.device.Disable()
        self.device = device
        self.device.Enable()
