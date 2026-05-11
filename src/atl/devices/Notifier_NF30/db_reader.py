# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#


TYPEN_S = {
    # CLIP
    b'\x00\x01': u'TH',
    b'\x00\x02': u'OPT',
    b'\x00\x03': u'ION',
    b'\x00\x04': u'MLT',
    b'\x00\x07': u'TEM',
    b'\x00\x0B': u'SM2',
    b'\x00\x0A': u'SM3',
    b'\x00\x09': u'SM4',
    b'\x00\x05': u'LPX',
    b'\x00\x06': u'LPR',
    # OPAL
    b'\x33\x01': u'TFIX58',
    b'\x34\x01': u'TDIFF',
    b'\x35\x01': u'TFIX78',
    b'\x14\x02': u'OPT',
    b'\x1e\x0B': u'SMT2',
    b'\x20\x0A': u'SMT3',
    b'\x1F\x09': u'SMT4',
}

TYPEN_M = {
    # CLIP
    b'\x00\x01': u'NAM',  # MMX-NAM
    b'\x00\x02': u'AUX',  # MMX-AUX
    b'\x00\x03': u'ÜBW',  # MMX-ÜBW
    b'\x00\x04': u'AK',  # CMX-AK
    b'\x00\x05': u'REL',  # CMX-REL
    b'\x00\x06': u'CTL',  # CMX-CTL
    b'\x00\x07': u'ZMX',  # ZMX-ZMX
    b'\x00\x08': u'LMS',  # CMX-LMS
    b'\x00\x09': u'LÖb',  # CMX-LÖb
    b'\x00\x0A': u'DKM',  # MMX-DKM
    b'\x00\x0B': u'MLÖ',  # MMX-MLÖ
    b'\x00\x0C': u'DLÖ',  # MMX-DLÖ
    b'\x00\x0D': u'LOE',  # CMX-LOE
    b'\x00\x0E': u'UEB',  # MMX-UEB
    b'\x00\x0F': u'ÜE',  # CMX-ÜE
    b'\x00\x10': u'LÖS',  # CMX-LÖS
    b'\x00\x11': u'BFR',  # CMX-BFR
    b'\x00\x12': u'BFC',  # CMX-BFC
    b'\x00\x13': u'LBM',  # LBM-LBM
    b'\x00\x14': u'FRM',  # ZMX-FRM
    # OPAL - M701
    b'\x80\x04': u'AK',
    b'\x80\x05': u'REL',
    b'\x80\x06': u'CTL',
    b'\x80\x08': u'LMS',
    b'\x80\x09': u'LÖb',
    b'\x80\x0D': u'LOE',
    b'\x80\x0F': u'ÜE',
    b'\x80\x10': u'LÖS',
    b'\x80\x11': u'BFR',
    b'\x80\x12': u'BFC',
    # OPAL - M701-240
    b'\x81\x04': u'AK',
    b'\x81\x05': u'REL',
    b'\x81\x06': u'CTL',
    b'\x81\x08': u'LMS',
    b'\x81\x09': u'LÖb',
    b'\x81\x0D': u'LOE',
    b'\x81\x0F': u'ÜE',
    b'\x81\x10': u'LÖS',
    b'\x81\x11': u'BFR',
    b'\x81\x12': u'BFC',
    # OPAL - NAM
    b'\x82\x01': u'NAM',
    b'\x82\x02': u'AUX',
    b'\x82\x03': u'ÜBW',
    b'\x82\x0A': u'DKM',
    b'\x82\x0B': u'MLÖ',
    b'\x82\x0C': u'DLÖ',
    b'\x82\x0E': u'UEB',
    # OPAL - NAM.OD
    b'\x83\x01': u'NAM',
    b'\x83\x02': u'AUX',
    b'\x83\x03': u'ÜBW',
    b'\x83\x0A': u'DKM',
    b'\x83\x0B': u'MLÖ',
    b'\x83\x0C': u'DLÖ',
    b'\x83\x0E': u'UEB',
    # OPAL - M710
    b'\x84\x01': u'NAM',
    b'\x84\x02': u'AUX',
    b'\x84\x03': u'ÜBW',
    b'\x84\x0A': u'DKM',
    b'\x84\x0B': u'MLÖ',
    b'\x84\x0C': u'DLÖ',
    b'\x84\x0E': u'UEB',
    # OPAL - M720
    b'\x85\x01': u'NAM',
    b'\x85\x02': u'AUX',
    b'\x85\x03': u'ÜBW',
    b'\x85\x0A': u'DKM',
    b'\x85\x0B': u'MLÖ',
    b'\x85\x0C': u'DLÖ',
    b'\x85\x0E': u'UEB',
    # OPAL - M721
    b'\x86\x01': u'NAM',
    b'\x86\x02': u'AUX',
    b'\x86\x03': u'ÜBW',
    b'\x86\x05': u'REL',
    b'\x86\x09': u'LÖb',
    b'\x86\x0A': u'DKM',
    b'\x86\x0B': u'MLÖ',
    b'\x86\x0C': u'DLÖ',
    b'\x86\x0E': u'UEB',
    b'\x86\x10': u'LÖS',
    b'\x86\x11': u'BFR',
    # OPAL - M710-CZ
    b'\x87\x07': u'ZMX',
    b'\x87\x14': u'FRM',
    # OPAL - M710M
    b'\x88\x01': u'NAM',
    b'\x88\x02': u'AUX',
    b'\x88\x03': u'ÜBW',
    b'\x88\x0A': u'DKM',
    b'\x88\x0B': u'MLÖ',
    b'\x88\x0C': u'DLÖ',
    b'\x88\x0E': u'UEB',
    # OPAL -
    b'\x96\x04': u'AK',  # WMSOU
    b'\x97\x04': u'AK',  # WMSST
    b'\x99\x04': u'AK',  # DBSOU
    b'\x9a\x04': u'AK',  # DBSST

}

E_FIRE = {
    'CLIP': {
        'TH': 'x as dec = val',
        'OPT': 'x as dec = val',
        'ION': 'x as dec = val',
        'MLT': {
            b'\x50': 'E1',
            b'\x5A': 'E2',
            b'\x64': 'E3',
            b'\x6E': 'E4',
            b'\x78': 'E5',
        },
        'TEM': {
            b'\x50': 'E1',
            b'\x58': 'E2',
            b'\x60': 'E3',
            b'\x68': 'E4',
            b'\x70': 'E5',
            b'\x78': 'E6',
        },
        'SM2': {
            b'\x50': 'E1',
            b'\x58': 'E2',
            b'\x60': 'E3',
            b'\x68': 'E4',
            b'\x70': 'E5',
            b'\x78': 'E6',
        },
        'SM3': {
            b'\x50': 'E1',
            b'\x58': 'E2',
            b'\x60': 'E3',
            b'\x68': 'E4',
            b'\x70': 'E5',
            b'\x78': 'E6',
        },
        'SM4': {
            b'\x50': 'E1',
            b'\x58': 'E2',
            b'\x60': 'E3',
            b'\x68': 'E4',
            b'\x70': 'E5',
            b'\x78': 'E6',
        },
        'LPX': {
            b'\x50': 'E1',
            b'\x55': 'E2',
            b'\x5A': 'E3',
            b'\x5F': 'E4',
            b'\x64': 'E5',
            b'\x69': 'E6',
            b'\x6E': 'E7',
            b'\x73': 'E8',
            b'\x78': 'E9',
        },
        'LPR': {
            b'\x50': 'E1',
            b'\x55': 'E2',
            b'\x5A': 'E3',
            b'\x5F': 'E4',
            b'\x64': 'E5',
            b'\x69': 'E6',
            b'\x6E': 'E7',
            b'\x73': 'E8',
            b'\x78': 'E9',
        },
    },
    'OPAL': {
        'OPT': {
            b'\x50': 'E1',
            b'\x58': 'E2',
            b'\x60': 'E3',
            b'\x64': 'E3 (default)',
            b'\x68': 'E4',
            b'\x70': 'E5',
            b'\x78': 'E6',
        },
        'SMT2': {
            b'\x50': 'E1',
            b'\x58': 'E2',
            b'\x60': 'E3',
            b'\x64': 'E3 (default)',
            b'\x68': 'E4',
            b'\x70': 'E5',
            b'\x78': 'E6',
        },
        'SMT3': {
            b'\x50': 'E1',
            b'\x58': 'E2',
            b'\x60': 'E3',
            b'\x64': 'E3 (default)',
            b'\x68': 'E4',
            b'\x70': 'E5',
            b'\x78': 'E6',
        },
        'SMT4': {
            b'\x50': 'E1',
            b'\x58': 'E2',
            b'\x60': 'E3',
            b'\x64': 'E3 (default)',
            b'\x68': 'E4',
            b'\x70': 'E5',
            b'\x78': 'E6',
        },
        'SM4b': {
            b'\x50': 'E1',
            b'\x55': 'E2',
            b'\x5A': 'E3',
            b'\x5F': 'E4',
            b'\x64': 'E5',
            b'\x69': 'E6',
            b'\x6E': 'E7',
            b'\x70': 'E7 (default)',
            b'\x73': 'E8',
            b'\x78': 'E9',
        },
        'TDIFF': {
            b'\x50': 'E1',
            b'\x58': 'E2',
            b'\x60': 'E3',
            b'\x64': 'E3 (default)',
            b'\x68': 'E4',
            b'\x70': 'E5',
            b'\x78': 'E6',
        },
        'TFIX58': {
            b'\x50': 'E1',
            b'\x58': 'E2',
            b'\x60': 'E3',
            b'\x64': 'E3 (default)',
            b'\x68': 'E4',
            b'\x70': 'E5',
            b'\x78': 'E6',
        },
        'TFIX78': {
            b'\x50': 'E1',
            b'\x58': 'E2',
            b'\x60': 'E3',
            b'\x64': 'E3 (default)',
            b'\x68': 'E4',
            b'\x70': 'E5',
            b'\x78': 'E6',
        },
    }
}

E_WA_WT = {
    'CLIP': {
        'LPX': {
            b'\x50': 'E0',
            b'\x54': 'E1',
            b'\x59': 'E2',
            b'\x5D': 'E3',
            b'\x62': 'E4',
            b'\x64': 'E5 (default)',
            b'\x66': 'E5',
            b'\x6B': 'E6',
            b'\x6F': 'E7',
            b'\x74': 'E8',
            b'\x78': 'E9',
        },
        'LPR': {
            b'\x50': 'E0',
            b'\x54': 'E1',
            b'\x59': 'E2',
            b'\x5D': 'E3',
            b'\x62': 'E4',
            b'\x64': 'E5 (default)',
            b'\x66': 'E5',
            b'\x6B': 'E6',
            b'\x6F': 'E7',
            b'\x74': 'E8',
            b'\x78': 'E9',
        }
    }
}

W_MATRIX = (
    u'-AK',
    u'-ÜE',
    # 'AUX',
    u'BFC',
    u'BFR',
    u'CTL',
    u'DLÖ',
    u'LOE',
    u'LÖb',
    u'LÖS',
    u'MLÖ',
    u'REL',
    u'UEB',
    u'ÜBW',
)

M_AKTION = {
    b'\x00': u'Technischer Alarm',
    b'\x01': u'Rücksetzen',
    b'\x02': u'Akustik Ab',
    b'\x03': u'Summer Aus',
    b'\x04': u'Klassenwechsel',
    b'\x05': u'Eingang Abbruch',
    b'\x06': u'Eingang Pause',
    b'\x07': u'Feuerwehr Gerufen',
    b'\x08': u'Löschbefehl',
    b'\x09': u'Stör. Löschanl.',
    b'\x0a': u'Störung Übertragung',
}

BMZ_TYPE = {
    b'\x00': 'NF50(-S)',
    b'\x01': 'NF30(-S)',
    b'\x02': 'NF50-A',
    b'\x03': 'NF30-A'
}

DATE_FORMAT = {
    b'\x00': 'tt.mm.jjj',
    b'\x01': 'mm.tt.jjjj',
    b'\x02': 'jjjj.mm.tt'
}

TAKT = {
    b'\x00': '1/1',
    b'\x01': '4/1',
}

RS485_PROTOKOLL = {
    b'\x00': 'Abgeschaltet',
    b'\x01': 'Notifier',
    b'\x02': 'ARP50/RP50',
    b'\x03': 'BFT/LLT',
    b'\x04': 'Fremdgeräte',
}

DIG_EINGANG = {
    b'\x00': 'Start Tagmodus',
    b'\x01': 'Klassenwechsel',
}

M_LED_COLOUR = {
    b'\x00': 'Grün',
    b'\x01': 'Rot',
}

DAY_MODE_WE_NIGHT_MODE = {
    0: 'Abgeschaltet',
    64: 'Freigegeben',
}

GSM_EVT = {
    b'\x00': '1',
    b'\x01': '5',
    b'\x02': 'Alle',
}

OUT_TYPE = {
    b'\x00': 'AK',
    b'\x01': 'REL',
    b'\x02': 'CTL',
    b'\x03': 'ÜE',
    b'\x04': 'BFR',
    b'\x05': 'BFC',
    b'\x06': 'LÖb',
    b'\x07': 'LOE',
    b'\x08': 'LÖS',
    b'\x09': 'AK',
}

ANSTEUERUNG = {
    b'\x00': 'Dauernd',
    b'\x01': 'Puls (6s)',
}

RS232_PROTOKOLL = {
    b'\x00': 'Drucker',
    b'\x01': 'Fremdgeräte',
    b'\x02': 'GSM Modem',
}

RS232_OPTION = {
    b'\x00': 'Vollduplex',
    b'\x01': 'Halbduplex',
}

EING_PAUSE = {
    b'\x00': 'AHJ',
    b'\x01': 'NYC',
    b'\x02': 'ULI',
    b'\x03': 'IRI',
}

FBF_LED = {
    b'\x00': 'Bei Ansteuerung bzw. Rückmeldung der ÜE',
    b'\x01': 'Nur bei Rückmeldung der ÜE',
}

TASTE3 = {
    b'\x00': 'Erkundung abbrechen/Evakuierung',
    b'\x01': 'ÜE ab/an'
}

ANZEIGE_TAGMODUS = {
    b'\x00': 'Nur LED Anwesend',
    b'\x01': 'LED Anwesend und Abschaltung',
}

SU_REACTIVATE = {
    b'\x00': 'Alarm einer Gruppe',
    b'\x01': 'Alarm eines Elementes'
}

VERZ_DAY_MODE_START_OPTION = {
    b'\x00': 'Manuell',
    b'\x01': 'Automatisch',
}

FIRE_LED = {
    b'\x00': 'Nur bei Rückmeldung der ÜE',
    b'\x01': 'Bei Ansteuerung bzw. Rückmeldung der ÜE'
}

FBF_TYP = {
    b'\x00': 'Deutsch',
    b'\x01': 'Schweiz',
}

AKUSTIK_RESTART = {
    b'\x00': 'Alle Gruppen',
    b'\x01': 'Neue Gruppe',
    b'\x02': 'Nein'
}

MAX_LED = {
    b'\x00': '10 LEDs',
    b'\x01': '2 LEDs',
}

S_LED_COLOUR = {
    b'\x00': 'Rot',
    b'\x01': 'Grün',
}

PARALLELANZEIGE = {
    b'\x00': '-',
    b'\x01': 'Folgt',
    b'\x02': 'Steuerm.'
}


def _byte_to_int(value):
    if isinstance(value, int):
        return value
    if not value:
        raise EOFError()
    return value[0]


# noinspection PyUnusedLocal
class NF30Config:
    def __init__(self, udf_file):
        try:
            fh = open(udf_file, 'rb')

            def rdstr(ln):
                tmp = fh.read(ln)
                return tmp.decode('latin1').strip().strip('\x00')

            def rdint(ln):
                return _byte_to_int(fh.read(ln))

            def rdbool():
                return bool(rdint(1))

            _ = fh.read(2)
            _ = rdstr(29)  # File identification: ID50 Panel Configuration File
            _ = fh.read(13)  # unknown
            self.bmz_type = BMZ_TYPE[fh.read(1)]
            _ = fh.read(17)
            self.object_name = rdstr(20)  # Objektname
            _ = fh.read(1)
            self.service_nr = rdstr(20)  # Service-Rufnummer
            self.date_format = DATE_FORMAT[fh.read(1)]
            erkundungszeit = rdint(1)
            _ = fh.read(1)
            blinkend = rdbool()
            takt = TAKT[fh.read(1)]
            freigabe = rdbool()  # Freigabe erfordert Psswrt Ebene 2: 0=n, 1=j
            anzahl_fernbt = rdint(1)
            verz_startzeit = rdint(1) + (rdint(1) << 8)  # in Minuten
            verz_startzeit = f'{verz_startzeit // 60:02}:{verz_startzeit % 60:02}'
            verz_endzeit = rdint(1) + (rdint(1) << 8)  # in Minuten
            verz_endzeit = f'{verz_endzeit // 60:02}:{verz_endzeit % 60:02}'
            verz_tag_modus_we_nacht_betrieb = rdbool()
            a = rdint(1)
            b = rdint(1)
            auto_test = not bool(b & 128)
            if auto_test:
                c = a + (b << 8)
                auto_test_zeit = f'{c // 60:02}:{c % 60:02}'
            else:
                auto_test_zeit = '--'
            rs485_prot = RS485_PROTOKOLL[fh.read(1)]
            verz_zeit_1_erkundung = rdint(1) + (rdint(1) << 8)
            _ = fh.read(1)
            uebw_fremd = rdbool()
            rs485__max_pause = rdint(1) + (rdint(1) << 8)
            _ = fh.read(9)
            dig_eingang = DIG_EINGANG[fh.read(1)]
            ansteuerung_ue = ANSTEUERUNG[fh.read(1)]
            _ = fh.read(1)
            rs232_prot = RS232_PROTOKOLL[fh.read(1)]
            _ = fh.read(2)  # 36
            verz_loesch = rdint(1)
            _ = fh.read(1)
            rs232_option = RS232_OPTION[fh.read(1)]
            dauer_loesch = rdint(1) + (rdint(1) << 8)
            eing_pause = EING_PAUSE[fh.read(1)]
            fbf_led = FBF_LED[fh.read(1)]
            rs232_uebw_fremd = rdbool()
            rs232_max_pause = rdint(1) + (rdint(1) << 8)
            _ = fh.read(2)
            taste3 = TASTE3[fh.read(1)]
            verz_endet_thermo = rdbool()
            anzeige_tagmodus = ANZEIGE_TAGMODUS[fh.read(1)]
            su_reactivate = SU_REACTIVATE[fh.read(1)]
            verz_endet_2grp = not rdbool()
            verz_day_mode_start_option = VERZ_DAY_MODE_START_OPTION[fh.read(1)]
            fire_led = FIRE_LED[fh.read(1)]
            fbf = FBF_TYP[fh.read(1)]
            ue_auto_deaktiv = rdbool()
            ak_restart = AKUSTIK_RESTART[fh.read(1)]
            double_adr = rdbool()
            t = rdint(1) + (rdint(1) << 8)
            if t == 0:
                service_date = 'NICHT AKTIVIERT'
            else:
                d = (t >> 1) & 0b11111
                m = (t >> 6) & 0b1111
                y = (t >> 10) & 0b111111
                service_date = f'{d:02}.{m:02}.20{y:02}'
            max_led = MAX_LED[fh.read(1)]
            delay_power_loss = rdint(1)
            opal_enabled = rdbool()
            s_led_color = S_LED_COLOUR[fh.read(1)]
            m_led_color = M_LED_COLOUR[fh.read(1)]  # 66
            _ = fh.read(7)
            day_mode = rdint(1) + (rdint(1) << 8)
            t = rdint(1)
            day_mode += ((t & ~64) << 16)
            tag_modus_start = day_mode & 0b11111111111
            tag_modus_ende = day_mode >> 11
            tag_modus_start = f'{tag_modus_start // 60:02}:{tag_modus_start % 60:02}'
            tag_modus_ende = f'{tag_modus_ende // 60:02}:{tag_modus_ende % 60:02}'
            day_mode_we_night_mode = DAY_MODE_WE_NIGHT_MODE[t & 64]
            _ = fh.read(2)
            out_a_typ = OUT_TYPE[fh.read(1)]
            out_a_matrix_anf = rdint(1)  # 80
            out_b_typ = OUT_TYPE[fh.read(1)]
            out_b_matrix_anf = rdint(1)
            out_c_typ = OUT_TYPE[fh.read(1)]
            out_c_matrix_anf = rdint(1)
            out_d_typ = OUT_TYPE[fh.read(1)]
            out_d_matrix_anf = rdint(1)
            out_t1_typ = OUT_TYPE[fh.read(1)]
            out_t1_matrix_anf = rdint(1)
            out_t2_typ = OUT_TYPE[fh.read(1)]
            out_t2_matrix_anf = rdint(1)
            out_abschl = rdint(1)
            abschl = ('Widerstand', 'Diode')
            out_a_abschl = abschl[bool(out_abschl & 1)]
            out_b_abschl = abschl[bool(out_abschl & 2)]
            out_c_abschl = abschl[bool(out_abschl & 4)]
            out_d_abschl = abschl[bool(out_abschl & 8)]
            _ = fh.read(24)
            out_a_matrix = fh.read(3)
            out_b_matrix = fh.read(3)
            out_c_matrix = fh.read(3)
            out_d_matrix = fh.read(3)
            out_t1_matrix = fh.read(3)
            out_t2_matrix = fh.read(3)
            _ = fh.read(6)
            sensors = list()
            for i in range(99):
                item = dict()
                item['Adresse'] = i + 1
                item['Beschreibung'] = rdstr(20)
                item['Gruppe'] = rdint(1)
                item['Typ'] = fh.read(1)
                fh.read(1)
                item['Feuer'] = fh.read(1)
                item['Tag'] = fh.read(1)
                item['WA'] = fh.read(1)
                item['WT'] = fh.read(1)
                item['Zelle'] = rdint(1)
                fh.read(1)
                item['Steuerm-Anfang'] = rdint(1)
                item['Steuerm.-Eintrag'] = fh.read(8)
                fh.read(1)
                item['Protokoll'] = fh.read(1)
                item['App.Num.'] = rdint(1)
                item['Parallelanz.'] = PARALLELANZEIGE[fh.read(1)]
                fh.read(18)
                if item['Typ'] == b'\x00':
                    continue
                sensors.append(item)
            modules = list()
            for i in range(99):
                item = dict()
                item['Adresse'] = i + 1
                item['Beschreibung'] = rdstr(20)
                item['Gruppe'] = rdint(1)
                item['Typ'] = fh.read(1)
                fh.read(6)
                item['Aktion'] = fh.read(1)
                item['Steuerm-Anfang'] = rdint(1)
                item['Steuerm.-Eintrag'] = fh.read(8)
                fh.read(1)
                item['Protokoll'] = fh.read(1)
                fh.read(20)
                if item['Typ'] == b'\x00':
                    continue
                modules.append(item)
            _ = fh.read(3840)
            self.group_text = list()
            for i in range(32):
                self.group_text.append(rdstr(20))
                _ = fh.read(40)
            gsm1_tel = rdstr(20)
            gsm1_feuer = rdbool()
            gsm1_stoer = rdbool()
            gsm1_voral = rdbool()
            gsm1_controls = rdbool()
            gsm1_sammelab = rdbool()
            gsm1_grp_ab = rdbool()
            gsm1_element_ab = rdbool()
            gsm1_abschalten = rdbool()
            gsm1_feuer_evt = GSM_EVT[fh.read(1)]
            gsm1_voral_evt = GSM_EVT[fh.read(1)]
            gsm1_stoer_evt = GSM_EVT[fh.read(1)]
            _ = fh.read(29)
            gsm2_tel = rdstr(20)
            gsm2_feuer = rdbool()
            gsm2_stoer = rdbool()
            gsm2_voral = rdbool()
            gsm2_controls = rdbool()
            gsm2_sammelab = rdbool()
            gsm2_grp_ab = rdbool()
            gsm2_element_ab = rdbool()
            gsm2_abschalten = rdbool()
            gsm2_feuer_evt = GSM_EVT[fh.read(1)]
            gsm2_voral_evt = GSM_EVT[fh.read(1)]
            gsm2_stoer_evt = GSM_EVT[fh.read(1)]
            _ = fh.read(29)
            gsm3_tel = rdstr(20)
            gsm3_feuer = rdbool()
            gsm3_stoer = rdbool()
            gsm3_voral = rdbool()
            gsm3_controls = rdbool()
            gsm3_sammelab = rdbool()
            gsm3_grp_ab = rdbool()
            gsm3_element_ab = rdbool()
            gsm3_abschalten = rdbool()
            gsm3_feuer_evt = GSM_EVT[fh.read(1)]
            gsm3_voral_evt = GSM_EVT[fh.read(1)]
            gsm3_stoer_evt = GSM_EVT[fh.read(1)]
            _ = fh.read(29)
            gsm4_tel = rdstr(20)
            gsm4_feuer = rdbool()
            gsm4_stoer = rdbool()
            gsm4_voral = rdbool()
            gsm4_controls = rdbool()
            gsm4_sammelab = rdbool()
            gsm4_grp_ab = rdbool()
            gsm4_element_ab = rdbool()
            gsm4_abschalten = rdbool()
            gsm4_feuer_evt = GSM_EVT[fh.read(1)]
            gsm4_voral_evt = GSM_EVT[fh.read(1)]
            gsm4_stoer_evt = GSM_EVT[fh.read(1)]
            _ = fh.read(29)
            gsm5_tel = rdstr(20)
            gsm5_feuer = rdbool()
            gsm5_stoer = rdbool()
            gsm5_voral = rdbool()
            gsm5_controls = rdbool()
            gsm5_sammelab = rdbool()
            gsm5_grp_ab = rdbool()
            gsm5_element_ab = rdbool()
            gsm5_abschalten = rdbool()
            gsm5_feuer_evt = GSM_EVT[fh.read(1)]
            gsm5_voral_evt = GSM_EVT[fh.read(1)]
            gsm5_stoer_evt = GSM_EVT[fh.read(1)]
            _ = fh.read(27)
            fh.close()
        except (
                IOError, ValueError, KeyError, EOFError, OSError,
                UnicodeDecodeError, UnicodeEncodeError, UnicodeError
        ):
            self._valid = False
        else:
            self.sensors = list()
            self.modules = list()
            self.update_sensors(sensors)
            self.update_modules(modules)
            self._valid = True

    def is_valid(self):
        return self._valid

    def update_sensors(self, sensors):
        for item in sensors:
            prot = 'CLIP' if item['Protokoll'] == b'\x00' else 'OPAL'
            typ = TYPEN_S[item['Protokoll'] + item['Typ']]
            wa = ''
            wt = ''
            feuer = ''
            tag = ''
            app = ''

            if prot == 'CLIP':
                if typ in ('OPT', 'TH', 'ION'):
                    feuer = '%d%%' % _byte_to_int(item['Feuer'])
                    tag = '%d%%' % _byte_to_int(item['Tag'])
                elif typ in ('MLT', 'TEM', 'SM2', 'SM3', 'SM4'):
                    feuer = E_FIRE[prot][typ].get(item['Feuer'], '-')
                    tag = E_FIRE[prot][typ].get(item['Tag'], '-')
                elif typ in ('LPX', 'LPR'):
                    feuer = E_FIRE[prot][typ].get(item['Feuer'], '-')
                    tag = E_FIRE[prot][typ].get(item['Tag'], '-')
                    wa = E_WA_WT[prot][typ].get(item['WA'], '-')
                    wt = E_WA_WT[prot][typ].get(item['WT'], '-')
            elif prot.startswith('OPAL'):
                feuer = E_FIRE[prot][typ].get(item['Feuer'], '-')
                tag = E_FIRE[prot][typ].get(item['Tag'], '-')
            else:
                feuer = hex(_byte_to_int(item['Feuer']))
                tag = hex(_byte_to_int(item['Tag']))
                wa = hex(_byte_to_int(item['WA']))
                wt = hex(_byte_to_int(item['WT']))

            if typ == 'SMT4':
                app = str(item['App.Num.']) if item['App.Num.'] > 0 else '255'

            item.update(
                {
                    'Protokoll': prot[:4],
                    'Typ': typ,
                    'Feuer': feuer,
                    'WA': wa,
                    'Tag': tag,
                    'WT': wt,
                    'App.Num.': app,
                }
            )
            if item['Parallelanz.'] == 'Steuerm.':
                matrix_liste = list()
                for i in range(8):
                    block = item['Steuerm.-Eintrag'][i]
                    for j in range(8):
                        if _byte_to_int(block) & (2 ** j):
                            matrix_liste.append(j + (i * 8) + 1)
                item['Steuerm.-Liste'] = matrix_liste
            self.sensors.append(item)

    def update_modules(self, modules):
        for item in modules:
            prot = 'CLIP' if item['Protokoll'] == b'\x00' else 'OPAL'
            typ = TYPEN_M[item['Protokoll'] + item['Typ']]
            aktion = M_AKTION[item['Aktion']] if typ.endswith(
                'AUX') else ''
            if (
                    typ[-3:] in W_MATRIX
                    or item['Aktion'] in (b'\x05', b'\x06')
            ):
                matrix_liste = set()
                for i in range(8):
                    block = item['Steuerm.-Eintrag'][i]
                    for j in range(8):
                        if _byte_to_int(block) & (2 ** j):
                            matrix_liste.add(j + (i * 8) + 1)
                item['Steuerm.-Liste'] = matrix_liste

            item.update(
                {
                    'Protokoll': prot,
                    'Typ': typ,
                    'Aktion': aktion,
                }
            )
            self.modules.append(item)
