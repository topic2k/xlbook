from ..common import Parser


def test_feueralarm_ubw():
    parser = Parser(None, None)
    parser.parse_line("65398: Fre 06-Mrz-09 06:53:40:   * FEUERALARM *")
    parser.parse_line("R1 Mod.  23 - Gruppe 0002/02 - ÜBW")
    parser.parse_line("Messw.:121%")
    event_dict = {
        'Adr': '23',
        'datum': '06-Mrz-09',
        'event': '02',
        'EMText': None,
        'event': 'FEUER',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '65398',
        'Loop': '1',
        'event': '2',
        'MW': '121',
        'MeG': None,
        'Node': None,
        'NodeNr': None,
        'NodeText': None,
        'Object': None,
        'Ort': None,
        'Typ': 'ÜBW',
        'uhrzeit': '06:53:40',
        'Value': None,
        'Wochentag': 'Fre',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_feueralarm_multi():
    parser = Parser(None, None)
    parser.parse_line("65398: Fre 06-Mrz-09 06:53:40:   * FEUERALARM *")
    parser.parse_line("   R1 Meld. 31 - Gruppe 0001/01 - MULT")
    parser.parse_line("    Ort: Mein Rauchmelder Messw.:108%")
    event_dict = {
        'Adr': '31',
        'datum': '06-Mrz-09',
        'event': '01',
        'EMText': 'Mein Rauchmelder',
        'event': 'FEUER',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Meld.',
        'LogNr': '65398',
        'Loop': '1',
        'event': '1',
        'MW': '108',
        'MeG': None,
        'Node': None,
        'NodeNr': None,
        'NodeText': None,
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'MULT',
        'uhrzeit': '06:53:40',
        'Value': None,
        'Wochentag': 'Fre',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_feueralarm_ubw2():
    parser = Parser(None, None)
    parser.parse_line("65401: Fre 06-Mrz-09 06:53:52:   * FEUERALARM *")
    parser.parse_line("R1 Mod.  22 - Gruppe 0002/01 - ÜBW")
    parser.parse_line("Ort: Moduleingang 1 Messw.:112%")
    event_dict = {
        'Adr': '22',
        'datum': '06-Mrz-09',
        'event': '01',
        'EMText': 'Moduleingang 1',
        'event': 'FEUER',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '65401',
        'Loop': '1',
        'event': '2',
        'MW': '112',
        'MeG': None,
        'Node': None,
        'NodeNr': None,
        'NodeText': None,
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'ÜBW',
        'uhrzeit': '06:53:52',
        'Value': None,
        'Wochentag': 'Fre',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_feueralarm_mod1():
    parser = Parser(None, None)
    parser.parse_line("00582: Mit 16-Apr-08 10:18:30:   * FEUERALARM *")
    parser.parse_line("     ZENTRALE 2 BMZ Schalthaus Ost:R1 Mod. 17 - Gruppe0717/01 ÜBW ")
    parser.parse_line("     Grup.:RAS Halle 3, Decke westlich")
    parser.parse_line("     Ort: Alarm RAS 17-1")
    event_dict = {
        'Adr': '17',
        'datum': '16-Apr-08',
        'event': '01',
        'EMText': 'Alarm RAS 17-1',
        'event': 'FEUER',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '00582',
        'Loop': '1',
        'event': '717',
        'MGText': 'RAS Halle 3, Decke westlich',
        'MW': None,
        'MeG': None,
        'Node': 'ZENTRALE',
        'NodeNr': '2',
        'NodeText': 'BMZ Schalthaus Ost',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'ÜBW',
        'uhrzeit': '10:18:30',
        'Value': None,
        'Wochentag': 'Mit',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_feueralarm_mod2():
    parser = Parser(None, None)
    parser.parse_line("00670: Mit 16-Apr-08 11:45:56:   * FEUERALARM *")
    parser.parse_line("     ZENTRALE 2 BMZ Schalthaus Ost:R1 Mod. 38 - Gruppe0621/01 ÜBW ")
    parser.parse_line("     Ort: Alarm RAS 21-1")
    event_dict = {
        'Adr': '38',
        'datum': '16-Apr-08',
        'event': '01',
        'EMText': 'Alarm RAS 21-1',
        'event': 'FEUER',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '00670',
        'Loop': '1',
        'event': '621',
        'MW': None,
        'MeG': None,
        'Node': 'ZENTRALE',
        'NodeNr': '2',
        'NodeText': 'BMZ Schalthaus Ost',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'ÜBW',
        'uhrzeit': '11:45:56',
        'Value': None,
        'Wochentag': 'Mit',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_feueralarm_opt_uz():
    parser = Parser(None, None)
    parser.parse_line("65454: Mit 24-Jun-09 12:02:38:   * FEUERALARM *")
    parser.parse_line("     UNTERZENTRALE 1 Tennishalle:R1 Meld.2  OPT ")
    event_dict = {
        'Adr': '2',
        'datum': '24-Jun-09',
        'event': None,
        'event': 'FEUER',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Meld.',
        'LogNr': '65454',
        'Loop': '1',
        'MeG': None,
        'event': '',
        'Node': 'UNTERZENTRALE',
        'NodeNr': '1',
        'NodeText': 'Tennishalle',
        'Object': None,
        'sep': None,
        'Typ': 'OPT',
        'uhrzeit': '12:02:38',
        'Value': None,
        'Wochentag': 'Mit'
    }
    assert parser.evententry == event_dict


def test_feueralarm_zmx_z():
    parser = Parser(None, None)
    parser.parse_line("a`07950: Don 05-Mrz-09 13:01:04:   * FEUERALARM *")
    parser.parse_line("ZENTRALE 2 BMZ Schalthaus Ost:R1 Mod. 3  ZMX")
    event_dict = {
        'Adr': '3',
        'datum': '05-Mrz-09',
        'event': None,
        'event': 'FEUER',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '07950',
        'Loop': '1',
        'event': '',
        'MeG': None,
        'Node': 'ZENTRALE',
        'NodeNr': '2',
        'NodeText': 'BMZ Schalthaus Ost',
        'Object': None,
        'Typ': 'ZMX',
        'uhrzeit': '13:01:04',
        'Value': None,
        'Wochentag': 'Don',
        'sep': None
    }
    assert parser.evententry == event_dict


def test_feueralarm_dkm_uz():
    parser = Parser(None, None)
    parser.parse_line("09326: Mit 25-Mrz-09 13:51:54:   * FEUERALARM *")
    parser.parse_line("UNTERZENTRALE 1 Tennishalle:R1 Mod. 3 - Gruppe0203/01 DKM")
    parser.parse_line("Grup.:Brandhandmelder")
    parser.parse_line("Ort: Tennishalle Eingang Straßenseite")
    event_dict = {
        'Adr': '3',
        'datum': '25-Mrz-09',
        'event': '01',
        'EMText': 'Tennishalle Eingang Straßenseite',
        'event': 'FEUER',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '09326',
        'Loop': '1',
        'event': '203',
        'MGText': 'Brandhandmelder',
        'MW': None,
        'MeG': None,
        'Node': 'UNTERZENTRALE',
        'NodeNr': '1',
        'NodeText': 'Tennishalle',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'DKM',
        'uhrzeit': '13:51:54',
        'Value': None,
        'Wochentag': 'Mit',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_feueralarm_dkm_hz():
    parser = Parser(None, None)
    parser.parse_line("09326: Mit 25-Mrz-09 13:51:54:   * FEUERALARM *")
    parser.parse_line("HAUPTZENTRALE Hauptzentrale:R1 Mod. 3 - Gruppe0203/01 DKM")
    parser.parse_line("Grup.:Brandhandmelder")
    parser.parse_line("Ort: Tennishalle Eingang Straßenseite")
    event_dict = {
        'Adr': '3',
        'datum': '25-Mrz-09',
        'event': '01',
        'EMText': 'Tennishalle Eingang Straßenseite',
        'event': 'FEUER',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '09326',
        'Loop': '1',
        'event': '203',
        'MGText': 'Brandhandmelder',
        'MW': None,
        'MeG': None,
        'Node': 'HAUPTZENTRALE',
        'NodeNr': None,
        'NodeText': 'Hauptzentrale',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'DKM',
        'uhrzeit': '13:51:54',
        'Value': None,
        'Wochentag': 'Mit',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_feueralarm_dkm_hz2():
    parser = Parser(None, None)
    parser.parse_line("00043: Mit 24-Jun-09 15:53:30:   * FEUERALARM *")
    parser.parse_line("     HAUPTZENTRALE Hauptzentrale:R3 Mod.   1 - Gruppe 0016/01 - DKM ")
    parser.parse_line("      Grup.:Brandhandmelder Trphs b.Halle 3")
    parser.parse_line("       Ort: Treppenhaus bei Halle 3 Messw.:121%")
    event_dict = {
        'Adr': '1',
        'datum': '24-Jun-09',
        'event': '01',
        'EMText': 'Treppenhaus bei Halle 3',
        'event': 'FEUER',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '00043',
        'Loop': '3',
        'event': '16',
        'MGText': 'Brandhandmelder Trphs b.Halle 3',
        'MW': '121',
        'MeG': None,
        'Node': 'HAUPTZENTRALE',
        'NodeNr': None,
        'NodeText': 'Hauptzentrale',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'DKM',
        'uhrzeit': '15:53:30',
        'Value': None,
        'Wochentag': 'Mit',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_feueralarm_dkm_z1():
    parser = Parser(None, None)
    parser.parse_line("09083: Die 16-Jun-09 16:16:12:   * FEUERALARM *")
    parser.parse_line("     ZENTRALE 1 BMZ Gate:R1 Mod.   2 - Gruppe 0001/01 - DKM ")
    parser.parse_line("      Grup.:DKM Gate, KV-Terminal EG")
    parser.parse_line("       Ort: Eingang EG Messw.:117%")
    event_dict = {
        'Adr': '2',
        'datum': '16-Jun-09',
        'event': '01',
        'EMText': 'Eingang EG',
        'event': 'FEUER',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '09083',
        'Loop': '1',
        'event': '1',
        'MGText': 'DKM Gate, KV-Terminal EG',
        'MW': '117',
        'MeG': None,
        'Node': 'ZENTRALE',
        'NodeNr': '1',
        'NodeText': 'BMZ Gate',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'DKM',
        'uhrzeit': '16:16:12',
        'Value': None,
        'Wochentag': 'Die',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_feueralarm_dkm_z2():
    parser = Parser(None, None)
    parser.parse_line("00582: Mit 16-Apr-08 10:18:30:   * FEUERALARM *")
    parser.parse_line("     ZENTRALE 2 BMZ Schalthaus Ost:R1 Mod. 17 - Gruppe0717/01 ÜBW ")
    parser.parse_line("     Grup.:RAS Halle 3, Decke westlich")
    parser.parse_line("     Ort: Alarm RAS 17-1")
    event_dict = {
        'Adr': '17',
        'datum': '16-Apr-08',
        'event': '01',
        'EMText': 'Alarm RAS 17-1',
        'event': 'FEUER',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '00582',
        'Loop': '1',
        'event': '717',
        'MGText': 'RAS Halle 3, Decke westlich',
        'MW': None,
        'MeG': None,
        'Node': 'ZENTRALE',
        'NodeNr': '2',
        'NodeText': 'BMZ Schalthaus Ost',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'ÜBW',
        'uhrzeit': '10:18:30',
        'Value': None,
        'Wochentag': 'Mit',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_feueralarm_fragezeichen():
    parser = Parser(None, None)
    parser.parse_line("00046: Fre 09-Aug-13 03:16:34:   * FEUERALARM *")
    parser.parse_line("     R2 Mod.   5 - Gruppe 0101/01 - ????")
    parser.parse_line("      Messw.: 80%")
    event_dict = {
        'Adr': '5',
        'datum': '09-Aug-13',
        'event': '01',
        'EMText': None,
        'event': 'FEUER',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '00046',
        'Loop': '2',
        'event': '101',
        'MW': '80',
        'MeG': None,
        'Node': None,
        'NodeNr': None,
        'NodeText': None,
        'Object': None,
        'Ort': None,
        'Typ': '????',
        'uhrzeit': '03:16:34',
        'Value': None,
        'Wochentag': 'Fre',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_thermoalarm():
    parser = Parser(None, None)
    parser.parse_line("02431: Mon 28-Jun-10 15:30:34:   * THERMO-ALARM *")
    parser.parse_line("     R3 Meld. 35 - Gruppe 0088/02 - SMT4")
    parser.parse_line("      Grup.:Halle 8 1 OG Wabennetz")
    parser.parse_line("       Ort: 1 OG Kanal links Messw.:114%")
    event_dict = {
        'Adr': '35',
        'datum': '28-Jun-10',
        'event': '02',
        'EMText': '1 OG Kanal links',
        'event': 'THERMO-ALARM',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Meld.',
        'LogNr': '02431',
        'Loop': '3',
        'event': '88',
        'MGText': 'Halle 8 1 OG Wabennetz',
        'MW': '114',
        'MeG': None,
        'Node': None,
        'NodeNr': None,
        'NodeText': None,
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'SMT4',
        'uhrzeit': '15:30:34',
        'Value': None,
        'Wochentag': 'Mon',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_abgeschaltet_feuer1():
    parser = Parser(None, None)
    parser.parse_line("65409: Fre 06-Mrz-09 06:54:58:   ABGESCH.MELDER: FEUERALARM")
    parser.parse_line("     R1 Mod.  22 - Gruppe 0002/01 - ÜBW ")
    parser.parse_line("       Ort: Moduleingang 1 Messw.:107%")
    event_dict = {
        'Adr': '22',
        'datum': '06-Mrz-09',
        'event': '01',
        'EMText': 'Moduleingang 1',
        'event': 'FEUER abgeschalteter Melder',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '65409',
        'Loop': '1',
        'event': '2',
        'MW': '107',
        'MeG': None,
        'Node': None,
        'NodeNr': None,
        'NodeText': None,
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'ÜBW',
        'uhrzeit': '06:54:58',
        'Value': None,
        'Wochentag': 'Fre',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_abgeschaltet_feuer2():
    parser = Parser(None, None)
    parser.parse_line("65411: Fre 06-Mrz-09 06:55:04:   ABGESCH.MELDER: FEUERALARM")
    parser.parse_line("     R1 Mod.  23 - Gruppe 0002/02 - ÜBW ")
    parser.parse_line("      Messw.: 98%")
    event_dict = {
        'Adr': '23',
        'datum': '06-Mrz-09',
        'event': '02',
        'EMText': None,
        'event': 'FEUER abgeschalteter Melder',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '65411',
        'Loop': '1',
        'event': '2',
        'MW': '98',
        'MeG': None,
        'Node': None,
        'NodeNr': None,
        'NodeText': None,
        'Object': None,
        'Ort': None,
        'Typ': 'ÜBW',
        'uhrzeit': '06:55:04',
        'Value': None,
        'Wochentag': 'Fre',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_abgeschaltet_feuer3():
    parser = Parser(None, None)
    parser.parse_line("00597: Mit 16-Apr-08 10:20:10:   ABGESCH.MELDER: FEUERALARM")
    parser.parse_line("     ZENTRALE 2 BMZ Schalthaus Ost:R1 Mod. 17 - Gruppe0717/01 ÜBW ")
    parser.parse_line("     Grup.:RAS Halle 3, Decke westlich")
    parser.parse_line("     Ort: Alarm RAS 17-1")
    event_dict = {
        'Adr': '17',
        'datum': '16-Apr-08',
        'event': '01',
        'EMText': 'Alarm RAS 17-1',
        'event': 'FEUER abgeschalteter Melder',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '00597',
        'Loop': '1',
        'event': '717',
        'MGText': 'RAS Halle 3, Decke westlich',
        'MW': None,
        'MeG': None,
        'Node': 'ZENTRALE',
        'NodeNr': '2',
        'NodeText': 'BMZ Schalthaus Ost',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'ÜBW',
        'uhrzeit': '10:20:10',
        'Value': None,
        'Wochentag': 'Mit',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_abgeschaltet_feuer4():
    parser = Parser(None, None)
    parser.parse_line("09288: Mit 25-Mrz-09 11:35:22:   ABGESCH.MELDER: FEUERALARM")
    parser.parse_line("HAUPTZENTRALE Hauptzentrale:R4 Meld. 72 - Gruppe 0034/09 - OPT")
    parser.parse_line("Grup.:Rauchmelder Lagerhalle 2")
    parser.parse_line("Ort: Halle 2 Messw.:123%")
    event_dict = {
        'Adr': '72',
        'datum': '25-Mrz-09',
        'event': '09',
        'EMText': 'Halle 2',
        'event': 'FEUER abgeschalteter Melder',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Meld.',
        'LogNr': '09288',
        'Loop': '4',
        'event': '34',
        'MGText': 'Rauchmelder Lagerhalle 2',
        'MW': '123',
        'MeG': None,
        'Node': 'HAUPTZENTRALE',
        'NodeNr': None,
        'NodeText': 'Hauptzentrale',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'OPT',
        'uhrzeit': '11:35:22',
        'Value': None,
        'Wochentag': 'Mit',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_abgeschaltet_feuer5():
    parser = Parser(None, None)
    parser.parse_line("09349: Mit 25-Mrz-09 14:00:56:   ABGESCH.MELDER: FEUERALARM")
    parser.parse_line("UNTERZENTRALE 1 Tennishalle:R1 Meld.8 - Gruppe0214/01 OPT")
    parser.parse_line("Grup.:Rauchmelder")
    parser.parse_line("Ort: Tennishalle Flur vor Archiv")
    event_dict = {
        'Adr': '8',
        'datum': '25-Mrz-09',
        'event': '01',
        'EMText': 'Tennishalle Flur vor Archiv',
        'event': 'FEUER abgeschalteter Melder',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Meld.',
        'LogNr': '09349',
        'Loop': '1',
        'event': '214',
        'MGText': 'Rauchmelder',
        'MW': None,
        'MeG': None,
        'Node': 'UNTERZENTRALE',
        'NodeNr': '1',
        'NodeText': 'Tennishalle',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'OPT',
        'uhrzeit': '14:00:56',
        'Value': None,
        'Wochentag': 'Mit',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_abgeschaltet_feuer6():
    parser = Parser(None, None)
    parser.parse_line("08910: Die 16-Jun-09 11:03:22:   ABGESCH.MELDER: FEUERALARM")
    parser.parse_line("     ZENTRALE 2 BMZ Schalthaus Ost:R1 Mod. 5  ZMX ")
    event_dict = {
        'Adr': '5',
        'datum': '16-Jun-09',
        'event': None,
        'event': 'FEUER abgeschalteter Melder',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '08910',
        'Loop': '1',
        'event': '',
        'MeG': None,
        'Node': 'ZENTRALE',
        'NodeNr': '2',
        'NodeText': 'BMZ Schalthaus Ost',
        'Object': None,
        'Typ': 'ZMX',
        'uhrzeit': '11:03:22',
        'Value': None,
        'Wochentag': 'Die',
        'sep': None
    }
    assert parser.evententry == event_dict


