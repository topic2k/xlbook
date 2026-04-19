# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#


# Kennzeichnung Meldungsart?
# x00
# x10
# x11 Störung
# x01 Ruhe/Normalbetrieb
# x05 Abschaltung ?
# x09 Feuer
# x19 Feuer und Störung
# x0D Feuer und Abschaltung ?
# x1D Feuer, Störung und Abschaltung ?
# x15 Abschaltung und Störung ?
# x55 Test
# x5D Feuer, Test, Abschaltung
# x45
# x4d
# x4c Gruppentest
# x51 Gruppentest und Störung
# x59 Gruppentest, Störung, Testalarm
# x49 Gruppentest, Testalarm
# x0B Feuer (laufende Akustik ausgeschaltet)
# x1B Feuer (laufende Akustik ausgeschaltet), Störung
# x0F Feuer (laufende Akustik ausgeschaltet), Abschaltung einer MG
# x1F Feuer (laufende Akustik ausgeschaltet), Abschaltung einer MG
allowed_msg = (
    b'\x11', b'\x01', b'\x09', b'\x19', b'\x05', b'\x0D', b'\x1D', b'\x15',
    b'\x55', b'\x5D', b'\x45', b'\x4d', b'\x41', b'\x51', b'\x59', b'\x49',
    b'\x0B', b'\x1B', b'\x0F', b'\x1F', b'\x00', b'\x10', b'\x58'
)


class Singleton:
    def __new__(cls):
        if not hasattr(cls, 'instance'):
            cls.instance = super(Singleton, cls).__new__(cls)
        # noinspection PyUnresolvedReferences
        return cls.instance

    def __init__(self, *args, **kw):
        super().__init__()
        self.log = list()

    def on_clear(self, evt):
        evt.Skip()
        self.log = list()


History = Singleton()


def readline(com):
    raw_data = com.read(1)
    if raw_data != b'\x2e':
        return b''

    raw_data = com.read(1)
    if raw_data not in allowed_msg:
        return b''
    meldungsmerkmale = raw_data.hex()

    raw_data = com.read(1)
    if not raw_data:
        return b''

    if raw_data != b'\x00':
        return b''

    raw_data = com.read(1)
    if not raw_data:
        return b''

    if raw_data not in [b'\x01', '\x02']:
        # Kennzeichnung Zeile Nr?
        return b''
    line_no = int(raw_data.hex(), 16)

    raw_data = com.read(40)
    if not raw_data:
        return b''
    zeile_1 = raw_data.decode('latin-1')

    raw_data = com.read(10)
    if not raw_data:
        return b''

    raw_data = com.read(40)
    if not raw_data:
        return b''
    zeile_2 = raw_data.decode('latin-1')

    line = f"{zeile_1}\n{zeile_2}\n\n".encode('utf-8')
    # print(line)
    if line not in History.log:
        History.log.append(line)
        return line

    return b''


def read_n(com, n):
    com.read(n)
    return b''
