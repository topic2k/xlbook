# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

# Getestet mit Konfigurationdatei
# Version   Subversion
#    3         12

import codecs


# noinspection DuplicatedCode
class MorleyDXcConfig:

    projekt = ''
    objekt = ''
    telefon = ''
    ort = ''
    devices = []
    gruppentexte = None

    # device_types = {loopdevices['cat']: loopdevices['type']: Description}
    device_types = {
        0: {
            1: (u"Allgemein Thermomelder", 'TH'),
            2: (u"Allgemein Optischer Rauchmelder", 'OPT'),
            3: (u"Allgemein Ionisationsmelder", 'ION'),
        },
        1: {
            4: (u"Allgemein Überwachungsmodul/Handfeuermelder", 'DKM'),
            5: (u"Allgemein AUX-Modul", 'AUX'),
            6: (u"Allgemein Überwachungsmodul", 'UBW'),
            7: (u"Allgemein Alarmgeber", 'AK'),
        },
        2: {
            8: (u"Allgemein Relaismodul", 'REL'),
            9: (u"Allgemein Steuermodul", 'CTL'),
            10: (u"Allgemein Grenzwertmeldermodul", 'ZONE'),
            11: (u"Allgemein Mehrfachsensormelder", 'MLT'),
        },
        4: {
            17: (u"Allgemein Lasermelder", 'LPX'),
            18: (u"Allgemein E/A-Einheit", 'IO'),
        },
        8: {
            1: (u"Allgemein S200 Thermomelder", 'TH'),
            2: (u"Allgemein S200A optischer Rauchmelder", 'OPT'),
        },
        9: {
            4: (u"Allgemein S200A Überwachungsmodul/Handfeuermelder", 'DKM'),
            7: (u"Allgemein S200A Alarmgeber", 'AK'),
        },
        10: {
            8: (u"Allgemein S200A Relaismodul", 'REL'),
            9: (u"Allgemein S200A Steuermodul", 'CTL'),
            10: (u"Allgemein S200A Grenzwertmeldermodul", 'ZONE'),
            11: (u"Allgemein S200A Mehrfachsensor", 'MLT'),
        },
        17: {7: (u"Allgemein AP-Alarmgeber", 'AK')},
        21: {22: (u"Allgemein FAAST LT Channel", 'FLT')}
    }

    # Input Action types:
    INPUT_ACTION = {
        0: u"<keine Aktion>",
        2: u"<UNKNOWN>",
        3: u"Alarm",
        4: u"Bombenalarm",
        6: u"Störung",
        8: u"Sicherheit",
        10: u"Technischer Alarm",
        11: u"Technischer Alarm",
        12: u"Akustik Ab",
        14: u"Rücksetzen",
        16: u"Evakuieren",
        18: u"Transparent",
        20: u"Ebene 2 Zugriff",
        22: u"Klassenwechsel",
        24: u"Erkennungsmodus",
        26: u"Störung externes Netzteil",
        28: u"Zelle 1 abschalten",
        30: u"Zelle 2 abschalten",
        32: u"Alles gelöscht",
        34: u"Systemtest",
        36: u"Störung FAT/FBF",
        38: u"ÜE ab",
        40: u"Alle Relais abschalten",
        44: u"IDS_FIRE_TX_FAULT",
    }

    # Output Flags:
    OUTPUT_FLAG_AKUSTIK = 1
    OUTPUT_FLAG_AKUSTIK_AB = 2
    OUTPUT_FLAG_EVAK = 4
    OUTPUT_FLAG_PULS = 8
    OUTPUT_FLAG_UBW = 16

    # noinspection PyUnusedLocal
    def __init__(self, cpo_file):
        try:
            with codecs.open(cpo_file, encoding='iso-8859-1') as self.fh:
                self.read_general()
                self.read_binary()
                self.read_panelsettings()
                self.read_loopdevices()
                self.read_inputs()
                self.read_outputs()
                self.read_zonetext()
                self.read_type_b_settings()
                self.read_patterns()
                self.read_timers()
                self.read_access()
                self.read_network_settings()
                self.read_event_logic()
        except (
            IOError, ValueError, KeyError, EOFError, OSError,
            UnicodeDecodeError, UnicodeEncodeError, UnicodeError
        ):
            self._valid = False
        else:
            self._valid = True

    def __len__(self):
        cnt = 0
        for dvc in self.devices:
            cnt += len(dvc['inputs'])
            cnt += len(dvc['outputs'])
        return cnt

    def is_valid(self):
        return self._valid

    def get_device_list(self):
        items = []
        for dvc in self.devices:
            for inp in dvc['inputs']:
                if not inp.get('label', None):
                    inp.pop('label')
                item = dvc.copy()
                item.update(inp)
                items.append(item)
            for out in dvc['outputs']:
                if not out.get('label', None):
                    out.pop('label')
                item = dvc.copy()
                item.update(out)
                items.append(item)
        return sorted(items, key=lambda x: (x['group'], x['ref']))

    def readstr(self):
        fh = self.fh
        c = fh.read(1)
        t = ''
        while ord(c) != 10:
            t += c
            c = fh.read(1)
        return t

    def read_general(self):
        self.readstr()  # [section header]
        self.readstr()  # application
        self.readstr()  # version
        self.readstr()  # subversion
        self.readstr()  # alphaversion

    def read_binary(self):
        self.readstr()  # [section header]

    def read_panelsettings(self):
        fh = self.fh
        self.readstr()  # [section header]
        fh.read(1)
        self.projekt = self.readstr()
        self.objekt = self.readstr()
        self.telefon = self.readstr()
        self.ort = self.readstr()
        int(fh.read(4))  # year
        ord(fh.read(1))  # month
        ord(fh.read(1))  # day
        fh.read(1)
        self.readstr()  # firmware version
        settings = ''
        while True:
            c = fh.read(1)
            if ord(c) == 255:
                break
            settings += c
        fh.read(1)

    def read_loopdevices(self):
        fh = self.fh
        self.readstr()  # [section header]
        fh.read(4)
        elements = []
        while True:
            d = ord(fh.read(1))
            if d == 255:
                fh.read(1)
                break
            lbl_cnt = (d - 10) if d else 0
            item = dict(
                loop=ord(fh.read(1)),
                adr=ord(fh.read(1)),
                dd1=ord(fh.read(1)),
                cat=ord(fh.read(1)),
                dd2=ord(fh.read(1)),
                dd3=ord(fh.read(1)),
                type=ord(fh.read(1)),
                in_cnt=ord(fh.read(1)),
                out_cnt=ord(fh.read(1)),
                label=fh.read(lbl_cnt)
            )
            elements.append(item)
        self.devices = elements

    def read_inputs(self):
        fh = self.fh
        self.readstr()  # [section header]

        def read_inp():
            elem = dict(
                loop=ord(fh.read(1)),
                adr=ord(fh.read(1)),
                in_nr=ord(fh.read(1)),
                group=ord(fh.read(1)),
                action=ord(fh.read(1)),
                di1=ord(fh.read(1)),
                inp_grp=ord(fh.read(1)),
                day_pre=ord(fh.read(1)),
                day_al=ord(fh.read(1)),
                night_pre=ord(fh.read(1)),
                night_al=ord(fh.read(1)),
                ref=ord(fh.read(1)),
                di2=ord(fh.read(1)),
                more=fh.read(1),
            )
            if elem['more']:
                c = elem['more']
                lbl = ''
                while ord(c) != 0:
                    lbl += c
                    c = fh.read(1)
                elem.update({'label': lbl.strip()})
            return elem

        for i in range(16):
            read_inp()

        for dev in self.devices:
            dev['inputs'] = []
            for cnt in range(dev['in_cnt']):
                item = read_inp()
                dev['inputs'].append(item)
        fh.read(2)

    def read_outputs(self):
        fh = self.fh
        self.readstr()  # [section header]

        def read_outp():
            elem = dict(
                loop=ord(fh.read(1)),
                adr=ord(fh.read(1)),
                out_nr=ord(fh.read(1)),
                group=ord(fh.read(1)),
                pattern=ord(fh.read(1)),
                cell=ord(fh.read(1)),  # 0: N/A, 1: 1, 2: 2, 3: 1+2
                flags=ord(fh.read(1)),
                level=ord(fh.read(1)),
                mode=ord(fh.read(1)),
                do1=ord(fh.read(1)),
                do2=ord(fh.read(1)),
                ref=ord(fh.read(1)),
                more=fh.read(1),
            )
            if elem['more']:
                c = elem['more']
                lbl = ''
                while ord(c) != 0:
                    lbl += c
                    c = fh.read(1)
                elem.update({'label': lbl.strip()})
            return elem

        for i in range(9):
            read_outp()
        for dev in self.devices:
            dev['outputs'] = []
            for cnt in range(dev['out_cnt']):
                item = read_outp()
                dev['outputs'].append(item)
        fh.read(2)

    def read_zonetext(self):
        fh = self.fh
        self.readstr()  # [section header]
        elements = dict()
        while True:
            cnt = ord(fh.read(1)) - 2
            if cnt == 253:
                break
            group = ord(fh.read(1))
            label = fh.read(cnt)
            elements[group] = label
        self.gruppentexte = elements

    def read_type_b_settings(self):
        self.read_and_discard()

    def read_patterns(self):
        self.read_and_discard()

    def read_timers(self):
        self.read_and_discard()

    def read_access(self):
        self.read_and_discard()

    def read_network_settings(self):
        self.read_and_discard()

    def read_event_logic(self):
        self.read_and_discard()

    def read_and_discard(self):
        fh = self.fh
        self.readstr()  # [section header]
        while True:
            x = ord(fh.read(1))
            if x == 255:
                break
