from ..common import Parser


def test_element_voralarm_hz():
    parser = Parser(None, None)
    parser.parse_line("11110: Die 23-Jun-09 14:17:58:   absch.Element/Test: WARTUNG")
    parser.parse_line("     HAUPTZENTRALE Hauptzentrale:R8 Meld.  6 - Gruppe 0054/06 - MULT")
    parser.parse_line("      Grup.:Rauchmelder Halle 9")
    parser.parse_line("       Ort: Halle 9 Messw.: 64%")
    event_dict = {
        'Adr': '6',
        'Datum': '23-Jun-09',
        'EM': '06',
        'EMText': 'Halle 9',
        'Event': 'Wartung abgeschalteter Melder',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Meld.',
        'LogNr': '11110',
        'Loop': '8',
        'MG': '54',
        'MGText': 'Rauchmelder Halle 9',
        'MW': '64',
        'MeG': None,
        'Node': 'HAUPTZENTRALE',
        'NodeNr': None,
        'NodeText': 'Hauptzentrale',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'MULT',
        'Uhrzeit': '14:17:58',
        'Value': None,
        'Wochentag': 'Die',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict


def test_element_voralarm_uz():
    parser = Parser(None, None)
    parser.parse_line("07038: Mit 03-Dez-08 11:41:16:   absch.Element/Test: WARTUNG")
    parser.parse_line("     UNTERZENTRALE 1 Tennishalle:R1 Meld.5 - Gruppe0212/03  TH ")
    parser.parse_line("     Grup.:Rauch- und Wärmemelder")
    parser.parse_line("     Ort: Tennishalle Büro")
    event_dict = {
        'Adr': '5',
        'Datum': '03-Dez-08',
        'EM': '03',
        'EMText': 'Tennishalle Büro',
        'Event': 'Wartung abgeschalteter Melder',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Meld.',
        'LogNr': '07038',
        'Loop': '1',
        'MG': '212',
        'MGText': 'Rauch- und Wärmemelder',
        'MW': None,
        'MeG': None,
        'Node': 'UNTERZENTRALE',
        'NodeNr': '1',
        'NodeText': 'Tennishalle',
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'TH',
        'Uhrzeit': '11:41:16',
        'Value': None,
        'Wochentag': 'Mit',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict

