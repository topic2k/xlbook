from ..common import Parser


def test_abschaltung_gruppe():
    parser = Parser(None, None)
    parser.parse_line("09329: Mit 25-Mrz-09 13:53:50:   ABSCHALTUNG GRUPPE 201")
    event_dict = {
        'Datum': '25-Mrz-09',
        'Event': 'Gruppe abgeschaltet',
        'LogNr': '09329',
        'MG': '201',
        'Uhrzeit': '13:53:50',
        'ValueEvent': 'ABSCHALTUNG GRUPPE',
        'Wochentag': 'Mit'
    }
    assert parser.evententry == event_dict


def test_abschaltung_ae_akustik():
    parser = Parser(None, None)
    parser.parse_line("65391: Fre 06-Mrz-09 06:52:24:   Abschaltung: AE-Akustik 2")
    event_dict = {
        'Datum': '06-Mrz-09',
        'Event': 'Abschaltung: AE-Akustik',
        'LogNr': '65391',
        'MG': '2',
        'Uhrzeit': '06:52:24',
        'ValueEvent': 'Abschaltung: AE-Akustik',
        'Wochentag': 'Fre'
    }
    assert parser.evententry == event_dict
