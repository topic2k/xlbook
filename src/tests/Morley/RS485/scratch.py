import serial


import serial.tools.list_ports as lp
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


raw_data = True
while raw_data:
    raw_data = com.read(1)
    if not raw_data:
        break
    elif raw_data in [b'\x0D',]:  # b'\x0D', b'\x0A'
        print()
        continue
    elif raw_data != b'\x2e':
        prt()
        continue
    print()
    prt()
    raw_data = com.read(1)
    if not raw_data:
        break
    prt()
    match raw_data:
        case b'\x11' | b'\x01' | b'\x09' | b'\x19':
            # Kennzeichnung Meldungsart?
            # x11 Störung
            # x01 Ruhe/Normalbetrieb
            # x09 Feuer
            # x19 Feuer und Störung
            pass
        #case b'\x0D' | b'\x0A':
        #    print()
        #    continue
        case _:
            continue

    raw_data = com.read(1)
    if not raw_data:
        break
    elif raw_data != b'\x00':
        prt()
        continue
    prt()
    raw_data = com.read(1)
    if not raw_data:
        break
    elif raw_data not in [b'\x01', '\x02']:
        prt()
        # Kennzeichnung Zeile?
        continue
    prt()
    raw_data = com.read(40)
    if not raw_data:
        break
    print(raw_data.decode('latin-1'), end='  |  ')
    raw_data = com.read(10)
    if not raw_data:
        break
    raw_data = com.read(40)
    if not raw_data:
        break
    print(raw_data.decode('latin-1'))

print()
print()
print('ENDE')
