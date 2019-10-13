# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import collections

from .base import DeviceBase


class Common:
    def __str__(self):
        return 'Complex'

    def __repr__(self):
        return 'Telenot Complex 400(H)'


class Device(Common, DeviceBase):
    def post_init(self):

        # Daten die aus dem Ereignisspeicher ausgelesen werden können
        # TODO: default Zuordnungen
        self.extra_info_items = collections.OrderedDict({
            # Spaltenkey: Bezeichnung
            "Ort": "Ort",
            "Bereich": "Bereich",
            "Meldebereich": "Meldebereich"
        })

        # TODO: default_service_filter
        # self.default_service_filter = [
        #     'Alarm',
        #     'FEUER',
        #     'Test-Feuer',
        #     'THERMO-ALARM',
        #     'Voralarm abgeschalteter Melder',
        #     'VORALARM',
        # ]
