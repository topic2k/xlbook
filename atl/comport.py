# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import multiprocessing
import os
import sys

import serial

try:
    from .logger import get_logger
except ImportError:
    # noinspection PyUnresolvedReferences,PyPackageRequirements
    from logger import get_logger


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
    # noinspection PyUnresolvedReferences
    import multiprocessing.forking as forking

if sys.platform.startswith('win'):
    # First define a modified version of Popen.
    class _Popen(forking.Popen):
        # noinspection PyUnresolvedReferences,PyProtectedMember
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


class SerialProcess(multiprocessing.Process):

    # ----- methods for process -----

    def __init__(self, serial_queue, cmd_queue):
        super().__init__(name='SerialProcess')
        self.__stop_process__ = None
        self.cmd_queue = cmd_queue
        self.com = None
        self.log = None
        self.serial_queue = serial_queue

    def run(self):
        self.log = log = get_logger()
        log.info(f'running serial process with PID {self.pid}')

        __stop_process__ = self.__stop_process__ = multiprocessing.Event()
        check_cmd_pipe = self.check_cmd_pipe
        serial_read = self.serial_read
        self.com = serial.Serial()

        log.info("starting main comport loop")
        while not __stop_process__.is_set():
            check_cmd_pipe()
            serial_read()
        self.close()
        log.info('serial process ended')

    def check_cmd_pipe(self):
        cmd_queue = self.cmd_queue
        if cmd_queue.poll():
            args = []
            cmd = cmd_queue.recv()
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
                # noinspection PyTypeChecker
                func = getattr(self, cmd, self.error)
            func(*args)

    def error(self):
        self.log.warning("Something is wrong")

    def serial_read(self):
        com = self.com
        try:
            if not com.inWaiting():
                return
            text = com.read(1)
        except (AttributeError, TypeError, serial.SerialException):
            # TODO: check for com error and give a message (dialog)
            pass
        else:
            if text:
                if com.inWaiting():
                    text += com.read(com.inWaiting())
                self.serial_queue.put_nowait(text)

    # ----- commands (executed through command pipe) -----

    def stop(self):
        self.log.info('stop serial process requested')
        self.__stop_process__.set()

    def close(self):
        self.log.info('close comport requested')
        if self.com and self.com.isOpen():
            self.com.close()
        self.cmd_queue.send(('on_comport_status', False))
        self.log.info('comport closed')

    def get_config(self, return_cmd: str):
        """

        :param str return_cmd: The command that will be called with the 
                               comport settings dict as parameter.
        """
        serialcfg = self.com.get_settings()
        serialcfg['port'] = self.com.port
        self.cmd_queue.send((return_cmd, serialcfg))

    def get_status(self):
        self.log.info("comport status requested")
        if self.com:
            self.cmd_queue.send(('on_comport_status', self.com.isOpen()))
        else:
            self.cmd_queue.send(('on_comport_status', False))

    def open(self):
        self.log.info('open comport requested')
        com = self.com
        if com and com.isOpen():
            self.cmd_queue.send(('on_comport_status', True))
            self.log.info('comport opened')
            return
        elif com and not com.isOpen():
            try:
                com.open()
            except serial.SerialException:
                # TODO: beep, info statusbar
                # import sys
                self.log.info(f'problem opening comport: {sys.exc_info()}')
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
            self.com = None
        else:
            if not com.isOpen():
                com.open()
                self.cmd_queue.send(('on_comport_status', True))
            self.log.info('comport opened')

    def set_config(self, serialcfg):
        """

        :param dict serialcfg:
        """
        self.com.apply_settings(serialcfg)
        self.com.setPort(serialcfg['port'])

    def set_status(self, status: bool) -> None:
        """

        :param bool status: 
        """
        if status:
            self.open()
        else:
            self.close()


# ### the following code is just for testing ### #

def tst():
    import os
    print("Test", os.getpid())


class Device:
    def __init__(self):
        import os
        print("new device", os.getpid())

    @staticmethod
    def prt():
        print("printing")


if __name__ == '__main__':
    logger = get_logger()
    logger.info(f"starting main")

    ser_queue = multiprocessing.Queue()
    cmd_main, cmd_comport = multiprocessing.Pipe()

    proc = SerialProcess(ser_queue, cmd_comport)
    proc.start()

    cmd_main.send("get_status")
    cmd_main.send(tst)
    cmd_main.send(Device)
    cmd_main.send("stop")

    while cmd_main.poll():
        cmmd = cmd_main.recv()
        print(cmmd)

    proc.join()
