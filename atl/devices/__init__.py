# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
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

logger = get_logger()
dev_modules = [Nf3000, ]  # Nf30, IQ8csv, Complex, Comfire, ABIcsv, IntegralRevi, IntegralLog]
# dev_modules.sort()


class Devices(dict):
    def __init__(self, parent):
        super(Devices, self).__init__()
        self.current = None

        device = 'NF 300-5000'
        for dev in dev_modules:
            logger.debug(f'setup device: {str(dev)}')
            device = dev(parent)
            device.PostInit()
            self.update({str(device): device})
        self.activate(device)

    # def keys(self):
    #     l = list(dict.keys(self))
    #     l.sort(key=str.lower)
    #     return l

    def get_parser(self):
        return self.current.parser

    def enable(self, menubar=None):
        if self.current:
            self.current.Enable(menubar)

    def disable(self):
        if self.current:
            self.current.disable()

    def activate(self, device, menubar=None):
        """
        Set current Device. Disable previous device and enable the new.
        
        :param device: The device to set as current device
        :type device: str, Device
        :param menubar: Menubar where optional menu with device dependend 
                        menues should be added to
        :type menubar: wx.Menu
        """
        if self.current:
            self.disable()
        if isinstance(device, str):
            self.current = self[device]
        else:
            self.current = device
        self.enable(menubar=menubar)

    def get_columns(self):
        return self.current.columns
    # def GetCurrentDevice(self):
    #     return self.current
    #
    # def GetCurrentDeviceStr(self):
    #     return str(self.current)
    #
    # def DecodeStr(self, text):
    #     return self.current.DecodeStr(text)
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
    # def OpenLog(self, logfile, codec='utf16'):
    #     self.current.OpenLog(logfile, codec)
    #
    # def CreateServiceFile(self, *args, **kw):
    #     return self.current.CreateServiceFile(*args, **kw)
    #
    # def FillServiceFile(self, *args, **kw):
    #     return self.current.FillServiceFile(*args, **kw)
    #
    # def ReviewerReport(self, *args, **kw):
    #     return self.current.ReviewerReport(*args, **kw)
