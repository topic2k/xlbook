from ..common import Parser


def test_abgesch_element_übertragungsfehler():
    parser = Parser(None, None)
    parser.parse_line("07099: Don 26-Feb-15 05:43:18:   absch.Element/Test:Übertragungsfehler")
    parser.parse_line("     R8 Meld.  6 - Gruppe 0054/06 - MULT")
    parser.parse_line("     Grup.:Rauchmelder Halle 9")
    parser.parse_line("       Ort: Halle 9 Messw.:  0%")
    event_dict = {
        'Adr': '6',
        'Datum': '26-Feb-15',
        'EM': '06',
        'EMText': 'Halle 9',
        'Event': 'Übertragungsfehler Melder',
        'Grp': None,
        'GrpEvent': None,
        'HWTyp': 'Meld.',
        'LogNr': '07099',
        'Loop': '8',
        'MG': '54',
        'MGText': 'Rauchmelder Halle 9',
        'MW': '0',
        'MeG': None,
        'Node': None,
        'NodeNr': None,
        'NodeText': None,
        'Object': None,
        'Ort': 'Ort: ',
        'Typ': 'MULT',
        'Uhrzeit': '05:43:18',
        'Value': None,
        'Wochentag': 'Don',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict
