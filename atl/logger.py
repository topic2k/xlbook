# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import inspect
import logging
import multiprocessing.util
import os
from functools import update_wrapper

from .cli import cli_args

if cli_args.debug:
    LOGLEVEL = logging.DEBUG
elif cli_args.verbose:
    LOGLEVEL = logging.INFO
else:
    LOGLEVEL = logging.NOTSET


def get_logger():
    logger = multiprocessing.util.get_logger()
    if not logger.handlers:
        multiprocessing.util.log_to_stderr()
    logger.setLevel(LOGLEVEL)
    fmt = (
        '%(asctime)s - '
        '%(levelname)s - '
        f'PID:{os.getpid()} - '
        #'%(filename)s:%(lineno)d - '
        '%(processName)s:%(threadName)s - '
        '%(message)s'
    )
    formatter = logging.Formatter(fmt)
    sh = logger.handlers[0]
    sh.setFormatter(formatter)
    return logger

log = get_logger()


def debug(*args):
    log.debug(*args)


def info(*args):
    log.info(*args)


def warning(*args):
    log.warning(*args)


def get_my_representation(value):
    """
    Give a shorter representation of some wx-objects. Returns normal repr()
    for everything else. Also adds a "=" sign at the beginning to make it
    useful as a "formatvalue" function for inspect.formatargvalues().
    """
    type_string = repr(type(value))
    if type_string.startswith("<class 'wx._core."):
        return "=<wx.%s>" % type_string[len("<class 'wx._core."): -2]
    if type_string.startswith("<class 'wx._controls."):
        return "=<wx.%s>" % type_string[len("<class 'wx._controls."): -2]
    rpr = repr(value)
    if 'object at' in rpr:
        return "=" + rpr[:rpr.find(" object at")] + ">"
    return "=" + repr(value)


def get_func_arg_string(func, args, kwargs):
    classname = ""
    sign = inspect.signature(func)
    argnames = list(sign.parameters)
    start = 0
    if argnames:
        if argnames[0] == "self":
            classname = args[0].__class__.__name__ + "."
            start = 1
    res = []
    append = res.append
    for key, value in list(zip(argnames, args))[start:]:
        append(str(key) + get_my_representation(value))
    for key, value in kwargs.items():
        append(str(key) + get_my_representation(value))
    fname = classname + func.__name__
    return fname, "(" + ", ".join(res) + ")"


def log_it(func):
    """
    Logs the function call.
    """
    if not cli_args.verbose and not cli_args.debug:
        return func

    if inspect.isgeneratorfunction(func) or inspect.isgenerator(func):
        raise TypeError("Can't wrap generator function")

    def log_it_wrapper(*args, **kwargs):
        func_name, arg_string = get_func_arg_string(func, args, kwargs)
        if cli_args.verbose:
            log.info(func_name + arg_string)
        else:
            log.debug(func_name + arg_string)
        return func(*args, **kwargs)
    return update_wrapper(log_it_wrapper, func)


def log_it_with_return(func):
    """
    Logs the function call and return value.
    """
    if not cli_args.verbose and not cli_args.debug:
        return func

    def log_it_with_return_wrapper(*args, **kwargs):
        func_name, arg_string = get_func_arg_string(func, args, kwargs)
        if cli_args.verbose:
            log.info(func_name + arg_string)
        else:
            log.debug(func_name + arg_string)
        result = func(*args, **kwargs)
        if not cli_args.verbose:
            log.info(func_name + " => " + repr(result))
        else:
            log.debug(func_name + " => " + repr(result))
        return result
    return update_wrapper(log_it_with_return_wrapper, func)
