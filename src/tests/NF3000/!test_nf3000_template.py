from ..common import Parser


def test_element_voralarm():
    parser = Parser(None, None)
    parser.parse_line("06011: Fre 06-Sep-13 10:51:40:   absch.Element/Test: VORALARM")
    parser.parse_line("     R3 Meld. 11 - Gruppe 0008/16 -  TH ")
    parser.parse_line("      Grup.:Kontitorei")
    parser.parse_line("       Ort: Konditorei Messw.: 87%")
    event_dict = {
        'Adr': '11',
        'datum': '06-Sep-13',
        'sep': ' - Gruppe'
    }
    assert parser.evententry == event_dict
