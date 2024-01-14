from ..common import Parser


def test_element_fehlt_hz():
    parser = Parser(None, None)
    parser.parse_line("09290: Mit 25-Mrz-09 11:40:52:   absch.Element/Test: MELDER/MODUL FEHLT")
    parser.parse_line("HAUPTZENTRALE Hauptzentrale:R7 Meld.  2 - Gruppe 0059/02")
    parser.parse_line("Grup.:Rauchmelder kl. Halle 8")
    parser.parse_line("Ort: Bogenlager Messw.:  0%")
    event_dict = {
        'Adr': '2',
        'datum': '25-Mrz-09',
        'event': '02',
        'EMText': 'Bogenlager',
        'event': 'Abgeschaltetes Element fehlt',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Meld.',
        'LogNr': '09290',
        'Loop': '7',
        'event': '59',
        'MGText': 'Rauchmelder kl. Halle 8',
        'MW': '0',
        'MeG': None,
        'Node': 'HAUPTZENTRALE',
        'NodeNr': None,
        'NodeText': 'Hauptzentrale',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': '',
        'uhrzeit': '11:40:52',
        'Value': None,
        'Wochentag': 'Mit',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_element_fehlt_1():
    parser = Parser(None, None)
    parser.parse_line("65396: Fre 06-Mrz-09 06:53:02:   absch.Element/Test: MELDER/MODUL FEHLT")
    parser.parse_line("R1 Meld. 31 - Gruppe 0001/01 - MULT")
    parser.parse_line("Ort: Mein Rauchmelder Messw.:  0%")
    event_dict = {
        'Adr': '31',
        'datum': '06-Mrz-09',
        'event': '01',
        'EMText': 'Mein Rauchmelder',
        'event': 'Abgeschaltetes Element fehlt',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Meld.',
        'LogNr': '65396',
        'Loop': '1',
        'event': '1',
        'MW': '0',
        'MeG': None,
        'Node': None,
        'NodeNr': None,
        'NodeText': None,
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'MULT',
        'uhrzeit': '06:53:02',
        'Value': None,
        'Wochentag': 'Fre',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_element_fehlt_2():
    parser = Parser(None, None)
    parser.parse_line("65413: Fre 06-Mrz-09 06:55:22:   absch.Element/Test: MELDER/MODUL FEHLT")
    parser.parse_line("R1 Mod.  23 - Gruppe 0002/02 - ÜBW")
    parser.parse_line("Messw.:  0%")
    event_dict = {
        'Adr': '23',
        'datum': '06-Mrz-09',
        'event': '02',
        'EMText': None,
        'event': 'Abgeschaltetes Element fehlt',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '65413',
        'Loop': '1',
        'event': '2',
        'MW': '0',
        'MeG': None,
        'Node': None,
        'NodeNr': None,
        'NodeText': None,
        'Object': None,
        'Ort': None,
        'Typ': 'ÜBW',
        'uhrzeit': '06:55:22',
        'Value': None,
        'Wochentag': 'Fre',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_element_fehlt_z1():
    parser = Parser(None, None)
    parser.parse_line("00636: Mit 16-Apr-08 11:02:06:   absch.Element/Test: MELDER/MODUL FEHLT")
    parser.parse_line("     ZENTRALE 2 BMZ Schalthaus Ost:R1 Mod. 27 - Gruppe0719/03 ÜBW ")
    parser.parse_line("     Grup.:RAS Halle 3, Decke östlich")
    parser.parse_line("     Ort: Störung RAS 19-1")
    event_dict = {
        'Adr': '27',
        'datum': '16-Apr-08',
        'event': '03',
        'EMText': 'Störung RAS 19-1',
        'event': 'Abgeschaltetes Element fehlt',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '00636',
        'Loop': '1',
        'event': '719',
        'MGText': 'RAS Halle 3, Decke östlich',
        'MW': None,
        'MeG': None,
        'Node': 'ZENTRALE',
        'NodeNr': '2',
        'NodeText': 'BMZ Schalthaus Ost',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'ÜBW',
        'uhrzeit': '11:02:06',
        'Value': None,
        'Wochentag': 'Mit',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_element_fehlt_z2():
    parser = Parser(None, None)
    parser.parse_line("65464: Die 31-Mrz-15 08:47:52:   absch.Element/Test: MELDER/MODUL FEHLT")
    parser.parse_line("     ZENTRALE 3 Materiallager LB 3:R1 Mod. 53 - Gruppe4444/01 CTRL")
    event_dict = {
        'Adr': '53',
        'datum': '31-Mrz-15',
        'event': '01',
        'event': 'Abgeschaltetes Element fehlt',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Mod.',
        'LogNr': '65464',
        'Loop': '1',
        'event': '4444',
        'MeG': None,
        'Node': 'ZENTRALE',
        'NodeNr': '3',
        'NodeText': 'Materiallager LB 3',
        'Object': None,
        'Typ': 'CTRL',
        'uhrzeit': '08:47:52',
        'Value': None,
        'Wochentag': 'Die',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict

