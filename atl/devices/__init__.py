# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from ..logger import get_logger
from .device_NF3000 import Device as Nf3000
# from .device_NF30 import Device as Nf30
# from .device_IQ8control_CSV import Device as IQ8csv
# from .device_complex import Device as Complex
# from .device_comfire import Device as Comfire
# from .device_ABI_CSV import Device as ABIcsv
# from .device_integral_revi import Device as IntegralRevi
# from .device_integral_log import Device as IntegralLog
# from .device_integral_v6 import Device as IntegralV6

logger = get_logger()
dev_modules = [
    # ABIcsv,
    # Comfire,
    # Complex,
    # IntegralLog,
    # IntegralRevi,
    # IQ8csv,
    # Nf30,
    Nf3000,
    # IntegralV6
]
# dev_modules.sort()


class Devices(dict):
    def __init__(self, parent, raw_queue, serial_queue, cmd_pipe):
        super().__init__()
        self.current = None

        for dev in dev_modules:
            logger.debug(f'setup device_parser: {str(dev)}')
            device = dev(parent, raw_queue, serial_queue, cmd_pipe)
            device.post_init()
            self.update({str(device): device})

    def __getitem__(self, item):
        if isinstance(item, str):
            return self.get(item)
        return self.get(list(self.keys())[item])

    def __getattr__(self, item):
        return getattr(self.current, item)

    def __str__(self):
        return str(self.current) if self.current else ''

    def __repr__(self):
        return repr(self.current) if self.current else ''

    # def get_parser(self):
    #         return self.current.parser

    def activate(self, device):
        """
        Set current Device. Disable previous device_parser and enable the new.

        :param device: The device_parser to set as current device_parser
        :type device: str, Device
        """
        if self.current:
            self.current.disable()
        if isinstance(device, str):
            self.current = self[device]
        else:
            self.current = device
        if self.current:
            self.current.enable()

    def do_cmd(self, cmd, args):
        func = getattr(self.current, cmd)
        func(args)

    #
    # @property
    # def has_fill_service(self):
    #     return self.current.has_fill_service
    #
    # @property
    # def has_reviewer_report(self):
    #     return self.current.has_reviewer_report
    #
    # @property
    # def has_seriell_support(self):
    #     return self.current.has_seriell_support
    #
    # @property
    # def can_create_servicefile(self):
    #     return self.current.can_create_servicefile
    #
    # def open_log(self, logfile, codec='utf16'):
    #     self.current.open_log(logfile, codec)
    #
    # def create_service_file(self, *args, **kw):
    #     return self.current.create_service_file(*args, **kw)
    #
    # def FillServiceFile(self, *args, **kw):
    #     return self.current.FillServiceFile(*args, **kw)
    #
    # def ReviewerReport(self, *args, **kw):
    #     return self.current.ReviewerReport(*args, **kw)
