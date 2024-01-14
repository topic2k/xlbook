from ..common import Parser


def test_abgesch_element_störung_z():
    parser = Parser(None, None)
    parser.parse_line("09166: Die 23-Jun-09 17:07:28:   absch.Element/Test: STÖRUNG")
    parser.parse_line("     ZENTRALE 1 BMZ Gate:R2 Mod.   2 - Gruppe 0102/01 - ZMX ")
    parser.parse_line("      Grup.:DKM Betriebsgebäude")
    parser.parse_line("       Ort: DKM Betriebsgebäude Messw.:  7%")
    event_dict = {
        'Adr': '2',
        'datum': '23-Jun-09',
        'event': '01',
        'EMText': 'DKM Betriebsgebäude',
        'event': 'Störung abgeschaltetes Element',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '09166',
        'Loop': '2',
        'event': '102',
        'MGText': 'DKM Betriebsgebäude',
        'MW': '7',
        'MeG': None,
        'Node': 'ZENTRALE',
        'NodeNr': '1',
        'NodeText': 'BMZ Gate',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'ZMX',
        'uhrzeit': '17:07:28',
        'Value': None,
        'Wochentag': 'Die',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_abgesch_element_störung_hz():
    parser = Parser(None, None)
    parser.parse_line("09315: Mit 25-Mrz-09 13:24:18:   absch.Element/Test: STÖRUNG")
    parser.parse_line("HAUPTZENTRALE Hauptzentrale:R1 Mod.   3 - Gruppe 0132/01 - ÜBW")
    parser.parse_line("Grup.:Störung Wählgerät")
    parser.parse_line("Ort: Wählgerät Messw.:  0%")
    event_dict = {
        'Adr': '3',
        'datum': '25-Mrz-09',
        'event': '01',
        'EMText': 'Wählgerät',
        'event': 'Störung abgeschaltetes Element',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '09315',
        'Loop': '1',
        'event': '132',
        'MGText': 'Störung Wählgerät',
        'MW': '0',
        'MeG': None,
        'Node': 'HAUPTZENTRALE',
        'NodeNr': None,
        'NodeText': 'Hauptzentrale',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'ÜBW',
        'uhrzeit': '13:24:18',
        'Value': None,
        'Wochentag': 'Mit',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_abgesch_element_störung_z2():
    parser = Parser(None, None)
    parser.parse_line("06471: Mon 30-Sep-13 08:05:54:   absch.Element/Test: STÖRUNG")
    parser.parse_line("     ZENTRALE 2 BMZ Schalthaus Ost:R1 Mod. 18 - Gruppe0717/03 ÜBW ")
    parser.parse_line("     Grup.:RAS Halle 3, Decke östIich ")
    parser.parse_line("     Ort: Störung RAS 717-1")
    event_dict = {
        'Adr': '18',
        'datum': '30-Sep-13',
        'event': '03',
        'EMText': 'Störung RAS 717-1',
        'event': 'Störung abgeschaltetes Element',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '06471',
        'Loop': '1',
        'event': '717',
        'MGText': 'RAS Halle 3, Decke östIich',
        'MW': None,
        'MeG': None,
        'Node': 'ZENTRALE',
        'NodeNr': '2',
        'NodeText': 'BMZ Schalthaus Ost',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'ÜBW',
        'uhrzeit': '08:05:54',
        'Value': None,
        'Wochentag': 'Mon',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_abgesch_element_störung_r():
    parser = Parser(None, None)
    parser.parse_line(" 01060: Son 04-Jan-15 00:15:54:   absch.Element/Test: STÖRUNG")
    parser.parse_line("      R1 Mod.  96 - Gruppe 1001/01 - CTRL")
    parser.parse_line("       Grup.:Störung RAS Zerlegung")
    parser.parse_line("        Ort: Störung RAS Zerlegung Messw.:  7%")
    event_dict = {
        'Adr': '96',
        'datum': '04-Jan-15',
        'event': '01',
        'EMText': 'Störung RAS Zerlegung',
        'event': 'Störung abgeschaltetes Element',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '01060',
        'Loop': '1',
        'event': '1001',
        'MGText': 'Störung RAS Zerlegung',
        'MW': '7',
        'MeG': None,
        'Node': None,
        'NodeNr': None,
        'NodeText': None,
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'CTRL',
        'uhrzeit': '00:15:54',
        'Value': None,
        'Wochentag': 'Son',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_abgesch_element_störung_r2():
    parser = Parser(None, None)
    parser.parse_line("00080: Son 02-Feb-14 01:08:44:   absch.Element/Test: STÖRUNG")
    parser.parse_line("     R1 Mod.  51 - Gruppe 0005/01 - DKM ")
    parser.parse_line("      Messw.:  0%")
    event_dict = {
        'Adr': '51',
        'datum': '02-Feb-14',
        'event': '01',
        'EMText': None,
        'event': 'Störung abgeschaltetes Element',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '00080',
        'Loop': '1',
        'event': '5',
        'MW': '0',
        'MeG': None,
        'Node': None,
        'NodeNr': None,
        'NodeText': None,
        'Object': None,
        'Ort': None,
        'Typ': 'DKM',
        'uhrzeit': '01:08:44',
        'Value': None,
        'Wochentag': 'Son',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict

