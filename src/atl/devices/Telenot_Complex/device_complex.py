# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#


class Device:
    def __init__(self):

        # Daten die aus dem Ereignisspeicher ausgelesen werden können
        # TODO: default Zuordnungen
        self.extra_info_items = dict({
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
