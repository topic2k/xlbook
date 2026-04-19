# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

# Getestet mit Konfigurationdatei
# Version   Subversion
#    3         12


import codecs
from ...logger import debug, log_it, log_it_with_return


class MorleyDXcConfig:

    version = ''
    sub_version = ''
    projekt = ''
    objekt = ''
    telefon = ''
    ort = ''
    devices = []
    gruppentexte = None

    # device_types = {loopdevices['cat']: loopdevices['type']: Description}
    DEVICE_TYPES = {
        0: {
            1: ("Allgemein Thermomelder", 'TH'),
            2: ("Allgemein Optischer Rauchmelder", 'OPT'),
            3: ("Allgemein Ionisationsmelder", 'ION'),
        },
        1: {
            4: ("Allgemein Überwachungsmodul/Handfeuermelder", 'DKM'),
            5: ("Allgemein AUX-Modul", 'AUX'),
            6: ("Allgemein Überwachungsmodul", 'UBW'),
            7: ("Allgemein Alarmgeber", 'AK'),
        },
        2: {
            8: ("Allgemein Relaismodul", 'REL'),
            9: ("Allgemein Steuermodul", 'CTL'),
            10: ("Allgemein Grenzwertmeldermodul", 'ZONE'),
            11: ("Allgemein Mehrfachsensormelder", 'MLT'),
        },
        4: {
            17: ("Allgemein Lasermelder", 'LPX'),
            18: ("Allgemein E/A-Einheit", 'IO'),
        },
        8: {
            1: ("Allgemein S200 Thermomelder", 'TH'),
            2: ("Allgemein S200A optischer Rauchmelder", 'OPT'),
        },
        9: {
            4: ("Allgemein S200A Überwachungsmodul/Handfeuermelder", 'DKM'),
            7: ("Allgemein S200A Alarmgeber", 'AK'),
        },
        10: {
            8: ("Allgemein S200A Relaismodul", 'REL'),
            9: ("Allgemein S200A Steuermodul", 'CTL'),
            10: ("Allgemein S200A Grenzwertmeldermodul", 'ZONE'),
            11: ("Allgemein S200A Mehrfachsensor", 'MLT'),
        },
        17: {
            7: ("Allgemein AP-Alarmgeber", 'AK'),
        },
        21: {
            22: ("Allgemein FAAST LT Channel", 'FLT'),
        }
    }

    # Input Action types:
    INPUT_ACTION = {
        0: "<keine Aktion>",
        2: "<UNKNOWN>",
        3: "Alarm",
        4: "Bombenalarm",
        6: "Störung",
        8: "Sicherheit",
        10: "Technischer Alarm",
        11: "Technischer Alarm",
        12: "Akustik Ab",
        14: "Rücksetzen",
        16: "Evakuieren",
        18: "Transparent",
        20: "Ebene 2 Zugriff",
        22: "Klassenwechsel",
        24: "Erkennungsmodus",
        26: "Störung externes Netzteil",
        28: "Zelle 1 abschalten",
        30: "Zelle 2 abschalten",
        32: "Alles gelöscht",
        34: "Systemtest",
        36: "Störung FAT/FBF",
        38: "ÜE ab",
        40: "Alle Relais abschalten",
        44: "IDS_FIRE_TX_FAULT",
    }

    # Output Flags:
    OUTPUT_FLAG_AKUSTIK = 1
    OUTPUT_FLAG_AKUSTIK_AB = 2
    OUTPUT_FLAG_EVAK = 4
    OUTPUT_FLAG_PULS = 8
    OUTPUT_FLAG_UBW = 16

    @log_it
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
                IOError, ValueError, KeyError, EOFError, OSError, TypeError,
                UnicodeDecodeError, UnicodeEncodeError, UnicodeError
        ):
            self._valid = False
            raise
        else:
            self._valid = True

    def __len__(self):
        cnt = 0
        for dvc in self.devices:
            cnt += len(dvc['inputs'])
            cnt += len(dvc['outputs'])
        return cnt

    @log_it_with_return
    def is_valid(self):
        return self._valid

    @log_it_with_return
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

    def find_section(self, lbl, full_search=True):
        fh = self.fh
        c = fh.read(1)
        while c != '[':
            c = fh.read(1)
        c = fh.read(len(lbl))
        if not c:
            if full_search:
                full_search = False
            else:
                return 'not found'
        if c != lbl:
            return self.find_section(lbl, full_search)
        fh.read(2)  # section closing
        return lbl

    def read_binary(self):
        hdr = self.read_str()  # [section header]
        debug(f"{hdr=}")

    def read_str(self):
        fh = self.fh
        c = fh.read(1)
        t = ''
        while ord(c) != 10:
            t += c
            c = fh.read(1)
        return t

    @staticmethod
    def _read_label(elem, fh):
        if elem['more']:
            c = elem['more']
            lbl = ''
            while ord(c) != 0:
                lbl += c
                c = fh.read(1)
            elem.update({'label': lbl.strip()})

    @log_it
    def read_and_discard(self, section_label):
        fh = self.fh
        # hdr = self.read_str()  # [section header]
        hdr = self.find_section(section_label)
        debug(f"{hdr=}")

        while True:
            x = ord(fh.read(1))
            if x == 255:
                break

    @log_it
    def read_general(self):
        # hdr = self.read_str()  # [section header]
        hdr = self.find_section('general')
        debug(f"{hdr=}")
        app = self.read_str()  # application
        ver = self.read_str()  # version
        sub_ver = self.read_str()  # subversion
        alpha = self.read_str()  # alphaversion
        self.version = f"{ver.split('=')[1]}.{sub_ver.split('=')[1]}"
        debug(f"Version: {self.version}")
        if self.version not in ["3.12", "3.21",]:
            import wx
            dlg = wx.MessageDialog(
                parent=None,
                message="Die Datei ist nicht vom geforderten Typ oder wurde mit einer\n"
                        "nicht unterstützten Version der Konfigurations-Software erstellt!",
                style=wx.OK | wx.ICON_ERROR
            )
            dlg.ShowModal()
            raise TypeError

    @log_it
    def read_panelsettings(self):
        fh = self.fh
        # hdr = self.read_str()  # [section header]
        hdr = self.find_section('panelsettings')
        debug(f"{hdr=}")
        fh.read(1)
        self.projekt = self.read_str()
        self.objekt = self.read_str()
        self.telefon = self.read_str()
        self.ort = self.read_str()
        y = int(fh.read(4))  # year
        m = ord(fh.read(1))  # month
        d = ord(fh.read(1))  # day
        fh.read(1)
        fw_ver = self.read_str()  # firmware version
        debug(f"fw_ver: {fw_ver}")
        settings = ''
        while True:
            c = fh.read(1)
            if ord(c) == 255:
                break
            settings += c
        fh.read(1)

    @log_it
    def read_loopdevices(self):
        fh = self.fh
        hdr = self.find_section("loopdevices")
        # hdr = self.read_str()  # [section header]
        debug(f"{hdr=}")
        fh.read(4)
        elements = []
        cnt = 0
        while True:
            cnt += 1
            debug(f"cnt: {cnt}")
            c = fh.read(1)
            debug(f"c: {repr(c)}")
            if not c:
                debug("NO CONETENT IN C")
                break
            d = ord(c)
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
            debug(f"{lbl_cnt=}, {item=}")
            elements.append(item)
        self.devices = elements
        debug(repr(elements))

    @log_it
    def read_inputs(self):
        fh = self.fh
        # hdr = self.read_str()  # [section header]
        hdr = self.find_section('inputs')
        debug(f"{hdr=}")

        def read_inp():
            raise NotImplementedError

        if self.version == "3.12":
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
                self._read_label(elem, fh)
                return elem
        elif self.version == "3.21":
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
                    unknown=fh.read(1),
                    more=fh.read(1),
                )
                self._read_label(elem, fh)
                return elem

        for i in range(16):
            inp = read_inp()

        for dev in self.devices:
            dev['inputs'] = []
            for cnt in range(dev['in_cnt']):
                item = read_inp()
                dev['inputs'].append(item)
        fh.read(2)
        pass

    @log_it
    def read_outputs(self):
        fh = self.fh
        # hdr = self.read_str()  # [section header]
        hdr = self.find_section('outputs')
        debug(f"{hdr=}")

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
            self._read_label(elem, fh)
            return elem

        for i in range(9):
            read_outp()
        for dev in self.devices:
            dev['outputs'] = []
            for cnt in range(dev['out_cnt']):
                item = read_outp()
                dev['outputs'].append(item)
        fh.read(2)

    @log_it
    def read_zonetext(self):
        fh = self.fh
        # hdr = self.read_str()  # [section header]
        hdr = self.find_section('zonetext')
        debug(f"{hdr=}")
        elements = dict()
        while True:
            r = fh.read(1)
            i = ord(r)
            cnt = i - 2
            if cnt == 253:
                break
            group = ord(fh.read(1))
            label = fh.read(cnt)
            elements[group] = label
        self.gruppentexte = elements

    @log_it
    def read_type_b_settings(self):
        self.read_and_discard("TypeBSettings")

    @log_it
    def read_patterns(self):
        self.read_and_discard("patterns")

    @log_it
    def read_timers(self):
        self.read_and_discard("timers")

    @log_it
    def read_access(self):
        self.read_and_discard("access")

    @log_it
    def read_network_settings(self):
        self.read_and_discard("Network Setting")

    @log_it
    def read_event_logic(self):
        self.read_and_discard("Event Logic")
