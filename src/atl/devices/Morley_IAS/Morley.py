# -*- coding: utf-8 -*-

import codecs


# device_types = {loopdevices['cat']: loopdevices['type']: Description}
device_types = {
    0: {
        1: u"Allgemein Thermomelder",
        2: u"Allgemein Optischer Rauchmelder",
        3: u"Allgemein Ionisationsmelder"
    },
    1: {
        4: u"Allgemein Überwachungsmodul/Handfeuermelder",
        5: u"Allgemein AUX-Modul",
        6: u"Allgemein Überwachungsmodul",
        7: u"Allgemein Alarmgeber"
    },
    2: {
        8: u"Allgemein Relaismodul",
        9: u"Allgemein Steuermodul",
        10: u"Allgemein Grenzwertmeldermodul",
        11: u"Allgemein Mehrfachsensormelder"
    },
    4: {
        17: u"Allgemein Lasermelder",
        18: u"Allgemein E/A-Einheit"
    },
    8: {
        1: u"Allgemein S200 Thermomelder",
        2: u"Allgemein S200A optischer Rauchmelder"
    },
    9: {
        4: u"Allgemein S200A Überwachungsmodul/Handfeuermelder",
        7: u"Allgemein S200A Alarmgeber"
    },
    10: {
        8: u"Allgemein S200A Relaismodul",
        9: u"Allgemein S200A Steuermodul",
        10: u"Allgemein S200A Grenzwertmeldermodul",
        11: u"Allgemein S200A Mehrfachsensor"
    },
    17: {7: u"Allgemein AP-Alarmgeber"},
    21: {22: u"Allgemein FAAST LT Channel"}
}

# Input Action types:
INPUT_ACTION = {
    0:"<keine Aktion>",
    2:"<UNKNOWN>",
    3:"Alarm",
    4:"Bombenalarm",
    6:"Störung",
    8:"Sicherheit",
    10:"Technischer Alarm",
    11:"Technischer Alarm",
    12:"Akustik Ab",
    14:"Rücksetzen",
    16:"Evakuieren",
    18:"Transparent",
    20:"Ebene 2 Zugriff",
    22:"Klassenwechsel",
    24:"Erkennungsmodus",
    26:"Störung externes Netzteil",
    28:"Zelle 1 abschalten",
    30:"Zelle 2 abschalten",
    32:"Alles gelöscht",
    34:"Systemtest",
    36:"Störung FAT/FBF",
    38:"ÜE ab",
    40:"Alle Relais abschalten",
    44:"IDS_FIRE_TX_FAULT",
}

# Output Flags:
OUTPUT_FLAG_AKUSTIK = 1
OUTPUT_FLAG_AKUSTIK_AB = 2
OUTPUT_FLAG_EVAK = 4
OUTPUT_FLAG_PULS = 8
OUTPUT_FLAG_UBW = 16


def read_general():
    print(readstr())
    application = readstr()
    version = readstr()
    subversion = readstr()
    alphaversion = readstr()
    # print application
    # print version
    # print subversion
    # print alphaversion


def read_binary():
    print(readstr())


def read_panelsettings():
    print(readstr())
    fh.read(1)
    project = readstr()
    obj = readstr()
    phone = readstr()
    location = readstr()
    year = int(fh.read(4))
    month = ord(fh.read(1))
    day = ord(fh.read(1))
    fh.read(1)
    soft_ver = readstr()
    settings = ''
    while True:
        c = fh.read(1)
        if ord(c) == 255:
            break
        settings += c
    fh.read(1)
    # print "Projekt:", project
    # print "Objekt:", obj
    # print "Ort:", location
    # print "Tel:", phone
    # print "Wartungstermin:", day, month, year
    # print "Firmware:", soft_ver


def read_loopdevices():
    print(readstr())
    fh.read(4)
    elements = []
    while True:
        d = ord(fh.read(1))
        if d == 255:
            fh.read(1)
            break

        lbl_cnt = (d - 10) if d else 0

        item = dict(
            loop = ord(fh.read(1)),
            adr = ord(fh.read(1)),
            dd1 = ord(fh.read(1)),
            cat = ord(fh.read(1)),
            dd2 = ord(fh.read(1)),
            dd3 = ord(fh.read(1)),
            type = ord(fh.read(1)),
            in_cnt = ord(fh.read(1)),  # inputs count
            out_cnt = ord(fh.read(1)),  # outputs count
            label = fh.read(lbl_cnt),
        )
        elements.append(item)
        # print"{loop:>3}  {adr:>3}  {dd1:>3}  {cat:>3}  {dd2:>3}  {dd3:>3}  " \
        #      "{type:>3}  {in_cnt:>3}  {out_cnt:>3}  {label:>3}".format(
        #     **item
        # )
    return elements


def read_inputs(elements):
    print(readstr())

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
        item = read_inp()
        # print"{loop:>3}  {adr:>3}  {in_nr:>3}  {group:>3}  {action:>3}  {di1:>3}  {inp_grp:>3}  " \
        #      "{day_pre:>3}  {day_al:>3}  {night_pre:>3}  {night_al:>3}  {ref:>3}  {di2:>3}".format(
        #     **item)

    for dev in elements:
        dev['inputs'] = []
        for cnt in range(dev['in_cnt']):
            item = read_inp()
            dev['inputs'].append(item)
            # print"{loop:>3}  {adr:>3}  {in_nr:>3}  {group:>3}  {action:>3}  {di1:>3}  {inp_grp:>3}  " \
            #      "{day_pre:>3}  {day_al:>3}  {night_pre:>3}  {night_al:>3}  {ref:>3}  {di2:>3}".format(
            #     **item)
    fh.read(2)
    return elements


def read_outputs(elements):
    print(readstr())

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
    for dev in elements:
        dev['outputs'] = []
        for cnt in range(dev['out_cnt']):
            item = read_outp()
            dev['outputs'].append(item)
            # print"{loop:>3}  {adr:>3}  {out_nr:>3}  {group:>3}  {ref:>3}  " \
            #      "{pattern:>3}  {cell:>3}  {flags:>3}  {level:>3}  " \
            #      "{mode:>3}  {do1:>3}  {do2:>3}".format(**item)
    fh.read(2)
    return elements


def read_zonetext():
    print(readstr())
    elements = dict()
    while True:
        cnt = ord(fh.read(1)) - 2
        if cnt == 253:
            break
        group = ord(fh.read(1))
        label = fh.read(cnt)
        elements[group] = label
    # for group, label in elements.iteritems():
    #     print"{:>3}  {}".format(group, label)
    return elements


def read_type_b_settings():
    print(readstr())
    while True:
        x = ord(fh.read(1))
        if x == 255:
            fh.read(1)
            break


def read_patterns():
    print(readstr())
    while True:
        x = ord(fh.read(1))
        if x == 255:
            fh.read(1)
            break


def read_timers():
    print(readstr())
    while True:
        x = ord(fh.read(1))
        if x == 255:
            fh.read(1)
            break


def read_access():
    print(readstr())
    while True:
        x = ord(fh.read(1))
        if x == 255:
            fh.read(1)
            break


def read_network_settings():
    print(readstr())
    while True:
        x = ord(fh.read(1))
        if x == 255:
            fh.read(1)
            break


def read_event_logic():
    print(readstr())
    while True:
        x = ord(fh.read(1))
        if x == 255:
            break


with codecs.open('tesstt.cpo', encoding='iso-8859-1') as fh:
    def readstr():
        c = fh.read(1)
        t = ''
        while ord(c) != 10:
            t += c
            c = fh.read(1)
        return t

    read_general()
    read_binary()
    read_panelsettings()
    devices = read_loopdevices()
    devices = read_inputs(devices)
    devices = read_outputs(devices)
    zonetext = read_zonetext()
    read_type_b_settings()
    read_patterns()
    read_timers()
    read_access()
    read_network_settings()
    read_event_logic()
    print("done.")

# exit()

print(
    ""
    ""
    "+----------+------+-----+----+---------------------------------"
    "-------------------+----------------------+--------------------"
    "--+------------+--------+"
    "|          | Eing/|     |    |                                 "
    "                   |                      |                    "
    "  |            |        |"
    "| Ring-Adr | Ausg | MG  | EM | Meldertyp                       "
    "                   | Meldertext           | Gruppentext        "
    "  | Lautstärke | Tonart |"
    "+----------+------+-----+----+---------------------------------"
    "-------------------+----------------------+--------------------"
    "--+------------+--------+"
)
template ="| {:>4}-{:03} | {:3}  | {:>03} | {:>02} | {:50} | {:20} | {:20} | {:^10} | {:^6} |"
for dvc in devices:
    cat = dvc['cat']
    dvc_type = dvc['type']
    d = device_types[cat]
    dev_type = d[dvc_type]
    for inp in dvc['inputs']:
        mg = inp.get('group', '')
        em = inp.get('ref', '')
        print(
            template.format(
                dvc['loop'],
                dvc['adr'],
                inp['in_nr'],
                mg,
                em,
                dev_type,
                dvc['label'] or inp.get('label', ''),
                zonetext.get(mg,''),
                '',
                '',
            )
        )
    for out in dvc['outputs']:
        mg = out.get('group', '')
        em = out.get('ref', '')
        lvl = out['level'] if (out['flags'] & OUTPUT_FLAG_AKUSTIK) else ''
        mode = out['mode'] if (out['flags'] & OUTPUT_FLAG_AKUSTIK) else ''
        print(
            template.format(
                dvc['loop'],
                dvc['adr'],
                out['out_nr'],
                mg,
                em,
                dev_type,
                dvc['label'] or out.get('label', ''),
                zonetext.get(mg,''),
                lvl,
                mode,
            )
        )
print(
    "+----------+------+-----+----+---------------------------------"
    "-------------------+----------------------+--------------------"
    "--+------------+--------+"
)
