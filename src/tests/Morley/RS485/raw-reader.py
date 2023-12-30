import string
import serial



next_raw_data = None


with open('raw export', 'rb') as raw_incoming:

    raw_data = True
    while raw_data:
        raw_data = raw_incoming.read(1)
        if not raw_data:
            break
        elif raw_data != b'\x2e':
            continue
        raw_data = raw_incoming.read(1)
        if not raw_data:
            break
        elif raw_data != b'\x11':
            continue
        raw_data = raw_incoming.read(1)
        if not raw_data:
            break
        elif raw_data != b'\x00':
            continue
        raw_data = raw_incoming.read(1)
        if not raw_data:
            break
        elif raw_data != b'\x01':
            continue
        raw_data = raw_incoming.read(40)
        print(raw_data.decode('latin-1'), end='  |  ')
        raw_data = raw_incoming.read(10)
        raw_data = raw_incoming.read(40)
        print(raw_data.decode('latin-1'))

        # raw_data = raw_incoming.read(1)
        # while raw_data:
        #     s = raw_data.decode('iso8859-1')
        #     if s in string.printable or s in 'ÄÖÜäöüß':
        #         print(raw_data.decode('iso8859-1'), end='', flush=False)
        #     elif raw_data == b'\x11':  # 11 00 010:
        #         next_raw_data = raw_incoming.read(2)
        #         if next_raw_data and next_raw_data == b'\x00\x01':  # 0x01:
        #             print()
        #             next_raw_data = None
        #         else:
        #             raw_incoming.seek(-2, 1)
        #     elif raw_data == b'\x0a':
        #         print()
        #     else:
        #         print(ord(raw_data), end=' ', flush=False)

        #if next_raw_data:
        #    raw_data = next_raw_data
        #    next_raw_data = None
        #else:
        raw_data = raw_incoming.read(1)


