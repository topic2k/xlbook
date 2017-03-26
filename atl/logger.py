# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import logging

import multiprocessing
import os
import sys


if hasattr(sys, 'frozen'):
    LOGLEVEL = logging.NOTSET
else:
    LOGLEVEL = logging.INFO


def get_logger():
    logger = multiprocessing.get_logger()
    if not logger.handlers:
        multiprocessing.log_to_stderr()
    logger.setLevel(LOGLEVEL)
    pid = f'PID:{os.getpid()}'
    fmt = '%(asctime)s - %(filename)s:%(lineno)d - ' + pid
    fmt += ' - %(processName)s:%(threadName)s - %(levelname)s - %(message)s'
    formatter = logging.Formatter(fmt)
    sh = logger.handlers[0]
    sh.setFormatter(formatter)
    return logger
