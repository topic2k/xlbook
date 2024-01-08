import serial
import re
from dateutil.parser import parse as dtparser
import unicodedata, re, itertools, sys


all_chars = (chr(i) for i in range(sys.maxunicode))
categories = {'Cc'}
# control_chars = ''.join(c for c in all_chars if unicodedata.category(c) in categories)
# or equivalently and much more efficiently
control_chars = ''.join(map(chr, itertools.chain(range(0x00, 0x20), range(0x7f, 0xa0))))

control_char_re = re.compile(r'[%s]' % re.escape(control_chars))


def remove_control_chars(s):
    return control_char_re.sub('', s)


# Variante 1
# "                 FRE 29/12/2023 11:35:52"
# " Alle Elemente in den Spezifiationen   "
# "                 FRE 29/12/2023 11:35:53"
# " Alle Elemente in den Spezifiationen   "
# "                 FRE 29/12/2023 11:35:53"
# "*Alle Elemente in den Spezifiationen*  "
pat_zeile_1_variante_1 = re.compile(r"(^\s*?(?P<weekday>[A-Z]{3})?\s(?P<day>\d+)\/(?P<month>\d+)(.*)(?P<year>\d{4})\s*?(?P<system_time>.{8}))$")

# Variante 2
# "ALARM          01/01  D001/2  OPT  11:35"
# "                    BÜRO                "
pat_zeile_1_variante_2 = re.compile(r"^(?P<event>.*?)?\s*?(?P<entry_no>\d+)\/(?P<entries_count>\d+)\s*?D(?P<mg>\d+)\/(?P<em>\d+)\s*(?P<device_type>.*?)\s*(?P<evt_time>.{5})$")

# Variante 3
# "STÖRUNG        01/01   G001   -    11:56"
# "                             R1 A010    "
#
# "STÖRUNG        09/78   G001   -    11:56"
# "EG Eingang                   R1 A168    "
pat_zeile_1_variante_3 = re.compile(r"^(?P<event>.*?)\s*?(?P<entry_no>\d+)\/(?P<entries_count>\d+)\s*?G(?P<mg>\d+)\s*?-\s*?(?P<evt_time>.{5})$")
pat_zeile_2_variante_3 = re.compile(r"^(?P<mg_text>.*?)\s*?R(?P<loop>\d+)\s*?A(?P<adr>\d+)\s*?$")

# Variante 4
# "ABGESCHALTET                       01:03"
# "AKUSTIK ABSCHALTEN                      "
#
# "ABGESCHALTET       G001            02:09"
# "GRUPPE ABSCHALTEN                       "
#
# "STÖRUNG                R2          11:56"
# "KURZSCHLUSS RING                        "
pat_zeile_1_variante_4 = re.compile(r"^(?P<event>\w*)\s*?((G(?P<mg>\d+))((\s?-)\s*G(?P<mg2>\d+))?|(R(?P<loop>\d+))|\s*?)\s*(?P<evt_time>\d{2}:\d{2})?$")

# import serial.tools.list_ports as lp
# x = lp.comports()
# print(x)


def prt():
    print(raw_data.hex().upper(), end=' ')


try:
    com = serial.Serial(
        port='COM6',
        baudrate=9600,
        bytesize=8,
        parity=serial.PARITY_NONE,
        stopbits=1
    )
except serial.SerialException:
    # raise
    com = open(r'logfile-1.log', 'rb')
# else:
#     com.open()


loglist = []
cnt = 0
raw_data = True

logfile = None
# logfile = open(r"logfile", 'wb+')
try:
    while raw_data:
        raw_data = com.read(1)
        if not raw_data:
            break
        if logfile:
            logfile.write(raw_data)

        if raw_data != b'\x2e':
            continue
        # print()
        # prt()
        raw_data = com.read(1)
        if not raw_data:
            break
        if logfile:
            logfile.write(raw_data)
        # prt()
        meldungsmerkmale = raw_data.hex()
        match raw_data:
            case b'\x11' | b'\x01' | b'\x09' | b'\x19' | b'\x05' | b'\x0D' | b'\x1D' | b'\x15' | \
                 b'\x55' | b'\x5D' | b'\x45' | b'\x4d' | b'\x41' | b'\x51' | b'\x59' | b'\x49' | \
                 b'\x0B' | b'\x1B' | b'\x0F' | b'\x1F' | b'\x00' | b'\x10' | b'\x58':
                pass
                # Kennzeichnung Meldungsart?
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
            case b'\xFD':
                continue
            case _:
                print('Meldungsart unbekannt:', raw_data.hex())
                continue

        raw_data = com.read(1)
        if not raw_data:
            break
        if logfile:
            logfile.write(raw_data)
        if raw_data != b'\x00':
            prt()
            continue
        # prt()

        raw_data = com.read(1)
        if not raw_data:
            break
        if logfile:
            logfile.write(raw_data)
        if raw_data not in [b'\x01', '\x02']:
            # prt()
            # Kennzeichnung Zeile Nr?
            continue
        # prt()
        raw_data = com.read(40)
        if not raw_data:
            break
        if logfile:
            logfile.write(raw_data)

        print("Merkmale:", meldungsmerkmale)
        zeile_1 = raw_data.decode('latin-1')
        print(f"Zeile 1:", zeile_1)  #, end='  |  ')
        raw_data = com.read(10)
        # prt()
        if not raw_data:
            break
        if logfile:
            logfile.write(raw_data)
        raw_data = com.read(40)
        if not raw_data:
            break
        # prt()
        if logfile:
            logfile.write(raw_data)
        zeile_2 = raw_data.decode('latin-1')
        print("Zeile 2:", raw_data.decode('latin-1'))  # , end=' ')
        # print()
        matcher = re.match(pat_zeile_1_variante_1, zeile_1)
        if matcher:
            systemzeit = dtparser(matcher['system_time'], fuzzy=True)
            print(f"Uhrzeit von der BMZ: {systemzeit}")
            matcher = None
        else:
            matcher = re.match(pat_zeile_1_variante_2, zeile_1)
            if matcher:
                print("Variante 2")
            else:
                matcher = re.match(pat_zeile_1_variante_3, zeile_1)
                if matcher:
                    print("Variante 3")
                    dt = dtparser(matcher['evt_time'], fuzzy=True)
                    # print(f"{matcher['event']} um {dt}")

                else:
                    matcher = re.match(pat_zeile_1_variante_4, zeile_1)
                    if matcher:
                        print("Variante 4")
                        dt = dtparser(matcher['evt_time'], fuzzy=True)
                        # print(f"{matcher['event']} ({zeile_2.strip()}) um {dt}")

        if not matcher:
            if "Alle Elemente in den Spezifi" not in zeile_2:
                print("Kein passendes pattern vorhanden")
        else:
            zeile_2a = remove_control_chars(zeile_2[:20].strip())
            zeile_2b = remove_control_chars(zeile_2[20:].strip())
            event = {}
            match matcher['event']:
                case 'STÖRUNG':
                    match zeile_2a:
                        case 'KURZSCHLUSS RING' | 'UNTERBRECHUNG RING':
                            event.update({
                                'event': f"{matcher['event']}: {zeile_2a}",
                                'loop': matcher['loop'],
                            })
                        case 'ELEMENT K. ANTWORT':
                            event.update({
                                'event': f"{matcher['event']}: {zeile_2a}",
                                'mg': matcher['mg'],
                                'em': matcher['em'],
                                'em_text': zeile_2b,
                            })
                        case _:
                            mtch2 = re.match(pat_zeile_2_variante_3, zeile_2)
                            if mtch2:
                                event.update({
                                    'event': f"{matcher['event']}",
                                    'mg': matcher['mg'],
                                    'mg_text': mtch2['mg_text'],
                                    'loop': mtch2['loop'],
                                    'adr': mtch2['adr'],
                                })
                            else:
                                if 'em' in matcher.groups():
                                    event.update({
                                        'event': f"{matcher['event']}: {zeile_2a}",
                                        'em': matcher['em'],
                                        'device_type': matcher['device_type'],
                                        'evt_time': dtparser(matcher['evt_time'], fuzzy=True),
                                        'em_text': zeile_2b
                                    })
                                    if 'mg' in matcher.groups():
                                        event.update({'mg': matcher['mg']})
                                    if 'loop' in matcher.groups():
                                        event.update({'loop': matcher['loop']})
                                else:
                                    event.update({
                                        'event': f"{matcher['event']}: {zeile_2a}",
                                        'mg': matcher['mg'],
                                        'evt_time': dtparser(matcher['evt_time'], fuzzy=True),
                                        'em_text': zeile_2b
                                    })

                case 'ALARM':
                    event.update({
                        'event': matcher['event'],
                        'mg': matcher['mg'],
                        'em': matcher['em'],
                        'device_type': matcher['device_type'],
                        'evt_time': dtparser(matcher['evt_time'], fuzzy=True),
                        'mg_text': zeile_2a,
                        'em_text': zeile_2b
                    })
                case 'GRUPPENTEST':
                    match zeile_2a:
                        case 'TEST FEUERALARM':
                            event.update({
                                'event': 'ALARM in Test',
                                'mg': matcher['mg'],
                                'em': matcher['em'],
                                'device_type': matcher['device_type'],
                                'evt_time': dtparser(matcher['evt_time'], fuzzy=True),
                                'mg_text': zeile_2a,
                                'em_text': zeile_2b
                            })
                        case 'START GRUPPENTEST':
                            event.update({
                                'event': 'START GRUPPENTEST',
                                'mg': f"{matcher['mg']} - {matcher['mg2']}",
                            })
                        case _:
                            print("unbekannter Gruppentest")
                case 'ABGESCHALTET':
                    match zeile_2a:
                        case 'AKUSTIK ABSCHALTEN':
                            event.update({
                                'event': "Akustik abgeschaltet",
                            })
                        case 'ABSCH. STÖR RELAIS':
                            event.update({
                                'event': "Störungsrelais abgeschaltet",
                            })
                        case 'STRG. ABSCHALTEN':
                            event.update({
                                'event': "Steuerungen abgeschaltet",
                            })
                        case 'ABSCH. LOKALE EING.':
                            event.update({
                                'event': "Lokale Eingänge abgeschaltet",
                            })
                        case 'GRUPPE ABSCHALTEN':
                            event.update({
                                'event': "Gruppe abgeschaltet",
                                'mg': matcher['mg'],
                            })
                        case _:
                            event.update({
                                'event': "Element abgeschaltet",
                                'mg': matcher['mg'],
                                'em': matcher['em'],
                                'device_type': matcher['device_type'],
                                'evt_time': dtparser(matcher['evt_time'], fuzzy=True),
                                'mg_text': zeile_2a,
                                'em_text': zeile_2b
                            })
                case _:
                    print("unbekanntes event")
            if event and event not in loglist:
                loglist.append(event)

        print()
        cnt += 1
except KeyboardInterrupt:
    com.close()
    if logfile:
        logfile.close()


print()
print("Loglist gesammelt:")
for item in loglist:
    print(item)
print()
print(f"cnt = {cnt}")
print('ENDE')
