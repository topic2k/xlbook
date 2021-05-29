from ..common import Parser


def test_element_voralarm():
    parser = Parser(None, None)
    parser.parse_line("06011: Fre 06-Sep-13 10:51:40:   absch.Element/Test: VORALARM")
    parser.parse_line("     R3 Meld. 11 - Gruppe 0008/16 -  TH ")
    parser.parse_line("      Grup.:Kontitorei")
    parser.parse_line("       Ort: Konditorei Messw.: 87%")
    event_dict = {
        'Adr': '11',
        'Datum': '06-Sep-13',
        'EM': '16',
        'EMText': 'Konditorei',
        'Event': 'Voralarm abgeschalteter Melder',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Meld.',
        'LogNr': '06011',
        'Loop': '3',
        'MG': '8',
        'MGText': 'Kontitorei',
        'MW': '87',
        'MeG': None,
        'Node': None,
        'NodeNr': None,
        'NodeText': None,
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'TH',
        'Uhrzeit': '10:51:40',
        'Value': None,
        'Wochentag': 'Fre',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict
