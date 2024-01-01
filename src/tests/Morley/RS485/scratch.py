import serial
import re
from dateutil.parser import parse as dtparser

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
pat_zeile_1_variante_2 = re.compile(r"^(?P<event>.*?)\s*?(?P<entry_no>\d+)\/(?P<entries_count>\d+)\s*?D(?P<mg>\d+)\/(?P<em>\d+)\s*?(?P<device_type>[A-Z]{3})\s*(?P<evt_time>.{5})$")

# Variante 3
# "STÖRUNG        01/01   G001   -    11:56"
# "                             R1 A010    "
pat_zeile_1_variante_3 = re.compile(r"^(?P<event>.*?)(?P<entry_no>\d+)\/(?P<entries_count>\d+)\s*?G(?P<mg>\d+)\s*?-\s*?(?P<evt_time>.{5})$")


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
    com = open(r'testanlage 4', 'rb')
else:
    com.open()


loglist = set()
cnt = 0
raw_data = True
while raw_data:
    raw_data = com.read(1)
    if not raw_data:
        break
    if raw_data in [b'\x1F',]:  # b'\x0D', b'\x0A'
        # print()
        # prt()
        continue
    # prt()
    if raw_data != b'\x2e':
        continue
    # print()
    # prt()
    raw_data = com.read(1)
    if not raw_data:
        break
    # prt()
    match raw_data:
        case b'\x11' | b'\x01' | b'\x09' | b'\x19':
            # Kennzeichnung Meldungsart?
            # x11 Störung
            # x01 Ruhe/Normalbetrieb
            # x09 Feuer
            # x19 Feuer und Störung
            pass
        # case b'\x0D' | b'\x0A':
        #    print()
        #    continue
        case _:
            continue

    raw_data = com.read(1)
    if not raw_data:
        break
    elif raw_data != b'\x00':
        # prt()
        continue
    # prt()
    raw_data = com.read(1)
    if not raw_data:
        break
    elif raw_data not in [b'\x01', '\x02']:
        # prt()
        # Kennzeichnung Zeile Nr?
        continue
    # prt()
    raw_data = com.read(40)
    if not raw_data:
        break
    zeile_1 = raw_data.decode('latin-1')
    # print(zeile_1)  #, end='  |  ')
    raw_data = com.read(10)
    if not raw_data:
        break
    raw_data = com.read(40)
    if not raw_data:
        break
    zeile_2 = raw_data.decode('latin-1')
    matcher = re.match(pat_zeile_1_variante_1, zeile_1)
    if matcher:
        dt = dtparser(matcher['system_time'], fuzzy=True)
        # print(f"Uhrzeit von der BMZ: {dt}")
    else:
        matcher = re.match(pat_zeile_1_variante_2, zeile_1)
        if matcher:
            dt = dtparser(matcher['evt_time'], fuzzy=True)
            line = f"{matcher['event']} MG {matcher['mg']}-{matcher['em']} {dt}"
            if line not in loglist:
                loglist.add(line)
        else:
            matcher = re.match(pat_zeile_1_variante_3, zeile_1)
            if matcher:
                dt = dtparser(matcher['evt_time'], fuzzy=True)
                # print(dt)

    # print(raw_data.decode('latin-1'))  # , end=' ')
    cnt += 1

for item in loglist:
    print(item)
print()
print(f"cnt = {cnt}")
print('ENDE')
