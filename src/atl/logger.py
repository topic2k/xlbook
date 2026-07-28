# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import inspect
import logging
import logging.handlers
import os
import sys
from functools import update_wrapper

import multiprocessing

from .cli import cli_args

if cli_args.debug:
    LOGLEVEL = logging.DEBUG
elif cli_args.verbose:
    LOGLEVEL = logging.INFO
else:
    LOGLEVEL = logging.WARNING


def set_loglevel(level):
    global LOGLEVEL
    LOGLEVEL = level
    logger = multiprocessing.get_logger()
    logger.setLevel(LOGLEVEL)
    # Logging für die GUI-App anpassen
    # if level == logging.DEBUG:
    #     logging.getLogger('tufup').setLevel(logging.DEBUG)


def get_logger():
    logger = multiprocessing.get_logger()
    if not logger.handlers:
        multiprocessing.log_to_stderr()
    logger.setLevel(LOGLEVEL)
    fmt = (
        '%(asctime)s - '
        '%(levelname)s - '
        # f'PID:{os.getpid()} - '
        '%(filename)s:%(lineno)d - '
        # '%(processName)s:%(threadName)s - '
        '%(message)s'
    )
    formatter = logging.Formatter(fmt)
    if logger.handlers:
        sh = logger.handlers[0]
        sh.setFormatter(formatter)

    return logger


def get_log_file_path():
    """Ermittelt den Pfad der ATLogger-Logdatei.

    Entspricht dem von :func:`init_file_logging` verwendeten Pfad: entweder der
    über ``--debug-log <pfad>`` explizit angegebene Pfad oder
    ``get_data_dir()\\ATLogger.log`` im lokalen Benutzer-Datenverzeichnis.
    """
    if isinstance(cli_args.debug_log, str):
        return cli_args.debug_log
    from .utils import get_data_dir
    return os.path.join(get_data_dir(), 'ATLogger.log')


def init_file_logging():
    if not cli_args.debug_log and LOGLEVEL not in (logging.DEBUG, logging.INFO):
        return
    logger = multiprocessing.get_logger()
    # Prüfen, ob bereits ein RotatingFileHandler vorhanden ist, um Dopplungen zu vermeiden
    if any(isinstance(h, logging.handlers.RotatingFileHandler) for h in logger.handlers):
        return

    fmt = (
        '%(asctime)s - '
        '%(levelname)s - '
        '%(filename)s:%(lineno)d - '
        '%(message)s'
    )
    formatter = logging.Formatter(fmt)

    try:
        log_file = get_log_file_path()
        # Maximal 5MB pro Datei, 3 Backups
        fh = logging.handlers.RotatingFileHandler(
            log_file, maxBytes=5*1024*1024, backupCount=3, encoding='utf-8'
        )
        fh.setFormatter(formatter)
        fh.setLevel(logging.DEBUG)  # Immer alles in die Datei loggen
        logger.addHandler(fh)
        # Auch tufup logging abfangen, falls möglich
        tufup_logger = logging.getLogger('tufup')
        tufup_logger.setLevel(logging.DEBUG)
        tufup_logger.addHandler(fh)
    except Exception as e:
        # Falls etwas schief geht, zumindest auf stderr loggen
        logger.error(f"Could not initialize file logging: {e}")


log = get_logger()


def debug(*args, **kwargs):
    kwargs.setdefault('stacklevel', 2)
    if len(args) > 1 and isinstance(args[0], str) and '%' not in args[0]:
        log.debug(' '.join(map(str, args)), **kwargs)
    else:
        log.debug(*args, **kwargs)


def info(*args, **kwargs):
    kwargs.setdefault('stacklevel', 2)
    if len(args) > 1 and isinstance(args[0], str) and '%' not in args[0]:
        log.info(' '.join(map(str, args)), **kwargs)
    else:
        log.info(*args, **kwargs)


def warning(*args, **kwargs):
    kwargs.setdefault('stacklevel', 2)
    if len(args) > 1 and isinstance(args[0], str) and '%' not in args[0]:
        log.warning(' '.join(map(str, args)), **kwargs)
    else:
        log.warning(*args, **kwargs)


def error(*args, **kwargs):
    kwargs.setdefault('stacklevel', 2)
    if len(args) > 1 and isinstance(args[0], str) and '%' not in args[0]:
        log.error(' '.join(map(str, args)), **kwargs)
    else:
        log.error(*args, **kwargs)


def critical(*args, **kwargs):
    kwargs.setdefault('stacklevel', 2)
    if len(args) > 1 and isinstance(args[0], str) and '%' not in args[0]:
        log.critical(' '.join(map(str, args)), **kwargs)
    else:
        log.critical(*args, **kwargs)


def exception(*args, **kwargs):
    kwargs.setdefault('stacklevel', 2)
    if len(args) > 1 and isinstance(args[0], str) and '%' not in args[0]:
        log.exception(' '.join(map(str, args)), **kwargs)
    else:
        log.exception(*args, **kwargs)


def get_my_representation(value):
    """
    Give a shorter representation of some wx-objects. Returns normal repr()
    for everything else. Also adds a "=" sign at the beginning to make it
    useful as a "formatvalue" function for inspect.formatargvalues().
    """
    type_string = repr(type(value))
    if type_string.startswith("<class 'wx._core."):
        return type_string[len("<class 'wx._core."): -2]
    if type_string.startswith("<class 'wx._controls."):
        return f'=<wx.{type_string[21:-2]}>'
    rpr = repr(value)
    if 'object at' in rpr:
        return f"={rpr[:rpr.find(' object at')]}>"
    return f"={repr(value)}"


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
    return fname, f"({', '.join(res)})"


def log_it(func):
    """
    Logs the function call.
    """
    def log_it_wrapper(*args, **kwargs):
        if LOGLEVEL <= logging.INFO:
            func_name, arg_string = get_func_arg_string(func, args, kwargs)
            if LOGLEVEL <= logging.DEBUG:
                log.debug(func_name + arg_string, stacklevel=2)
            else:
                log.info(func_name + arg_string, stacklevel=2)
        return func(*args, **kwargs)
    return update_wrapper(log_it_wrapper, func)


def log_it_with_return(func):
    """
    Logs the function call and return value.
    """
    def log_it_with_return_wrapper(*args, **kwargs):
        do_log = LOGLEVEL <= logging.INFO
        if do_log:
            func_name, arg_string = get_func_arg_string(func, args, kwargs)
            if LOGLEVEL <= logging.DEBUG:
                log.debug(func_name + arg_string, stacklevel=2)
            else:
                log.info(func_name + arg_string, stacklevel=2)
        
        result = func(*args, **kwargs)
        
        if do_log:
            if LOGLEVEL <= logging.DEBUG:
                log.debug(f"{func_name} => {repr(result)}", stacklevel=2)
            else:
                log.info(f"{func_name} => {repr(result)}", stacklevel=2)
        return result
    return update_wrapper(log_it_with_return_wrapper, func)
