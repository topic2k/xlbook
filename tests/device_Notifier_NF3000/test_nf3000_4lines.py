# -*- coding: utf-8 -*-
import pytest
from atl.devices.Notifier_NF3000.parser import Parser


class NotifierTestParser(Parser):
    def __init__(self):
        super().__init__(None, None)
        self.posted_entries = []
    
    def post_new_entry(self, entry):
        self.posted_entries.append(entry)

    def post_app_msg(self, app_msg, reset_parser=True):
        # In tests, we don't want to try sending to a pipe
        pass


@pytest.fixture
def parser():
    return NotifierTestParser()


@pytest.mark.parametrize("event_key, lines, expected_data, is_synthetic", [
    ('* FEUERALARM *',
     [
         '09083: Die 16-Jun-09 16:16:12:   * FEUERALARM *',
         'ZENTRALE 1 BMZ Gate:R1 Mod.   2 - Gruppe 0001/01 - DKM',
         'Grup.:DKM Gate, KV-Terminal EG',
         'Ort: Eingang EG Messw.:117%'
     ],
     {
         'event': 'FEUER',
         'LogNr': '09083',
         'Wochentag': 'Die',
         'Datum': '16-Jun-09',
         'Uhrzeit': '16:16:12',
         'Node': 'ZENTRALE',
         'NodeNr': '1',
         'NodeText': 'BMZ Gate',
         'Loop': '1',
         'HWTyp': 'Mod.',
         'Adr': '2',
         'MG': '0001',
         'EM': '01',
         'Typ': 'DKM',
         'MGText': 'DKM Gate, KV-Terminal EG',
         'EMText': 'Eingang EG',
         'MW': '117'
     }, False),
    ('* THERMO-ALARM *',
     [
         '02431: Mon 28-Jun-10 15:30:34:   * THERMO-ALARM *',
         'R3 Meld. 35 - Gruppe 0088/02 - SMT4',
         'Grup.:Halle 8 1 OG Wabennetz',
         'Ort: 1 OG Kanal links Messw.:114%'
     ],
     {
         'event': 'THERMO-ALARM',
         'LogNr': '02431',
         'Wochentag': 'Mon',
         'Datum': '28-Jun-10',
         'Uhrzeit': '15:30:34',
         'Loop': '3',
         'HWTyp': 'Meld.',
         'Adr': '35',
         'MG': '0088',
         'EM': '02',
         'Typ': 'SMT4',
         'MGText': 'Halle 8 1 OG Wabennetz',
         'EMText': '1 OG Kanal links',
         'MW': '114'
     }, False),
    ('ABGESCH.MELDER: FEUERALARM',
     [
         '09081: Die 16-Jun-09 16:07:50:   ABGESCH.MELDER: FEUERALARM',
         'ZENTRALE 1 BMZ Gate:R2 Mod.   2 - Gruppe 0102/01 - ZMX',
         'Grup.:DKM Betriebsgebäude',
         'Ort: DKM Betriebsgebäude Messw.:158%'
     ],
     {
         'event': 'FEUER abgeschalteter Melder',
         'LogNr': '09081',
         'Wochentag': 'Die',
         'Datum': '16-Jun-09',
         'Uhrzeit': '16:07:50',
         'Node': 'ZENTRALE',
         'NodeNr': '1',
         'NodeText': 'BMZ Gate',
         'Loop': '2',
         'HWTyp': 'Mod.',
         'Adr': '2',
         'MG': '0102',
         'EM': '01',
         'Typ': 'ZMX',
         'MGText': 'DKM Betriebsgebäude',
         'EMText': 'DKM Betriebsgebäude',
         'MW': '158'
     }, False),
    ('Element wieder unter ALARMWERT',
     [
         '09084: Die 16-Jun-09 16:16:16:   Element wieder unter ALARMWERT',
         'ZENTRALE 1 BMZ Gate:R1 Mod.   2 - Gruppe 0001/01 - DKM',
         'Grup.:DKM Gate, KV-Terminal EG',
         'Ort: Eingang EG Messw.: 71%'
     ],
     {
         'event': 'Element wieder unter ALARMWERT',
         'LogNr': '09084',
         'Wochentag': 'Die',
         'Datum': '16-Jun-09',
         'Uhrzeit': '16:16:16',
         'Node': 'ZENTRALE',
         'NodeNr': '1',
         'NodeText': 'BMZ Gate',
         'Loop': '1',
         'HWTyp': 'Mod.',
         'Adr': '2',
         'MG': '0001',
         'EM': '01',
         'Typ': 'DKM',
         'MGText': 'DKM Gate, KV-Terminal EG',
         'EMText': 'Eingang EG',
         'MW': '71'
     }, False),
    ('Element wieder über Störungswert',
     [
         '09147: Fre 19-Jun-09 03:18:26:   Element wieder über Störungswert',
         'ZENTRALE 2 BMZ Schalthaus Ost:R1 Mod. 17 - Gruppe0717/01 ÜBW',
         'Grup.:RAS Halle 3, Decke östIich',
         'Ort: Alarm RAS 717-1'
     ],
     {
         'event': 'Element wieder über Störungswert',
         'LogNr': '09147',
         'Wochentag': 'Fre',
         'Datum': '19-Jun-09',
         'Uhrzeit': '03:18:26',
         'Node': 'ZENTRALE',
         'NodeNr': '2',
         'NodeText': 'BMZ Schalthaus Ost',
         'Loop': '1',
         'HWTyp': 'Mod.',
         'Adr': '17',
         'MG': '0717',
         'EM': '01',
         'Typ': 'ÜBW',
         'MGText': 'RAS Halle 3, Decke östIich',
         'EMText': 'Alarm RAS 717-1'
     }, False),
    ('Element/Test: Event-Test',
     [
         '\ufeff09201: Mit 25-Mrz-09 08:42:18:   Element/Test: Event-Test',
         'HAUPTZENTRALE Hauptzentrale:R7 Meld.  8 - Gruppe 0059/08 - MULT',
         'Grup.:Rauchmelder kl. Halle 8',
         'Ort: Bogenlager Messw.: 10%'
     ],
     {
         'event': 'Element/Test: Event-Test',
         'LogNr': '09201',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '08:42:18',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale',
         'Loop': '7',
         'HWTyp': 'Meld.',
         'Adr': '8',
         'MG': '0059',
         'EM': '08',
         'Typ': 'MULT',
         'MGText': 'Rauchmelder kl. Halle 8',
         'EMText': 'Bogenlager',
         'MW': '10'
     }, False),
    ('Erstes fehlendes Element',
     [
         '00882: Fre 21-Okt-16 10:45:50:   Erstes fehlendes Element',
         'R1 Meld. 40 - Gruppe 0012/07 - OPT',
         'Grup.:Altbau Wäscherei/Flur zur Masse',
         'Ort: EG Flur zur Masse Messw.: 10%'
     ],
     {
         'event': 'Erstes fehlendes Element',
         'LogNr': '00882',
         'Wochentag': 'Fre',
         'Datum': '21-Okt-16',
         'Uhrzeit': '10:45:50',
         'Loop': '1',
         'HWTyp': 'Meld.',
         'Adr': '40',
         'MG': '0012',
         'EM': '07',
         'Typ': 'OPT',
         'MGText': 'Altbau Wäscherei/Flur zur Masse',
         'EMText': 'EG Flur zur Masse',
         'MW': '10'
     }, False),
    ('FALSCHER MELDERTYP',
     [
         '65411: Mit 24-Jun-09 09:33:48:   FALSCHER MELDERTYP',
         'HAUPTZENTRALE Hauptzentrale:R7 Meld. 67 - Gruppe 0057/18 - OPT',
         'Grup.:Rauchmelder Halle 8',
         'Ort: Halle 8 Messw.: 33%'
     ],
     {
         'event': 'Falscher Meldertyp',
         'LogNr': '65411',
         'Wochentag': 'Mit',
         'Datum': '24-Jun-09',
         'Uhrzeit': '09:33:48',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale',
         'Loop': '7',
         'HWTyp': 'Meld.',
         'Adr': '67',
         'MG': '0057',
         'EM': '18',
         'Typ': 'OPT',
         'MGText': 'Rauchmelder Halle 8',
         'EMText': 'Halle 8',
         'MW': '33'
     }, False),
    ('FEHLER: ADRESSE DOPPELT VERGEBEN',
     [
         '65409: Mit 24-Jun-09 09:18:18:   FEHLER: ADRESSE DOPPELT VERGEBEN',
         'HAUPTZENTRALE Hauptzentrale:R7 Meld.  6 - Gruppe 0059/06 - MULT',
         'Grup.:Rauchmelder kl. Halle 8',
         'Ort: Bogenlager Messw.:  0%'
     ],
     {
         'event': 'Doppelte Adresse',
         'LogNr': '65409',
         'Wochentag': 'Mit',
         'Datum': '24-Jun-09',
         'Uhrzeit': '09:18:18',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale',
         'Loop': '7',
         'HWTyp': 'Meld.',
         'Adr': '6',
         'MG': '0059',
         'EM': '06',
         'Typ': 'MULT',
         'MGText': 'Rauchmelder kl. Halle 8',
         'EMText': 'Bogenlager',
         'MW': '0'
     }, False),
    ('HARDWARESTÖRUNG MELDER',
     [
         '09083: Die 24-Mrz-09 23:44:30:   HARDWARESTÖRUNG MELDER',
         'HAUPTZENTRALE Hauptzentrale:R7 Meld.  8 - Gruppe 0059/08 - MULT',
         'Grup.:Rauchmelder kl. Halle 8',
         'Ort: Bogenlager Messw.: 10%'
     ],
     {
         'event': 'Hardware Störung',
         'LogNr': '09083',
         'Wochentag': 'Die',
         'Datum': '24-Mrz-09',
         'Uhrzeit': '23:44:30',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale',
         'Loop': '7',
         'HWTyp': 'Meld.',
         'Adr': '8',
         'MG': '0059',
         'EM': '08',
         'Typ': 'MULT',
         'MGText': 'Rauchmelder kl. Halle 8',
         'EMText': 'Bogenlager',
         'MW': '10'
     }, False),
    ('Inkompatibler oder fehlerhafter Melder',
     [
         '01851: Son 26-Jan-14 11:51:32:   Inkompatibler oder fehlerhafter Melder',
         'R3 Meld. 18 - Gruppe 0092/01 - MULT',
         'Grup.:Halle 9 Turm 1 OG',
         'Ort: 1 OG Ziehraum links Messw.:  0%'
     ],
     {
         'event': 'Inkompatibler oder fehlerhafter Melder',
         'LogNr': '01851',
         'Wochentag': 'Son',
         'Datum': '26-Jan-14',
         'Uhrzeit': '11:51:32',
         'Loop': '3',
         'HWTyp': 'Meld.',
         'Adr': '18',
         'MG': '0092',
         'EM': '01',
         'Typ': 'MULT',
         'MGText': 'Halle 9 Turm 1 OG',
         'EMText': '1 OG Ziehraum links',
         'MW': '0'
     }, False),
    ('KURZSCHLUSS Modul',
     [
         '00450: Mon 09-Dez-13 11:31:58:   KURZSCHLUSS Modul',
         'R1 Mod.  41 - Gruppe 0052/01 - ÜBW',
         'Grup.:Funkenlöschanlage',
         'Ort: Funkenlöschanlage Leimhalle  Messw.:157%'
     ],
     {
         'event': 'Kurzschluss Modul',
         'LogNr': '00450',
         'Wochentag': 'Mon',
         'Datum': '09-Dez-13',
         'Uhrzeit': '11:31:58',
         'Loop': '1',
         'HWTyp': 'Mod.',
         'Adr': '41',
         'MG': '0052',
         'EM': '01',
         'Typ': 'ÜBW',
         'MGText': 'Funkenlöschanlage',
         'EMText': 'Funkenlöschanlage Leimhalle ',
         'MW': '157'
     }, False),
    ('KURZSCHLUß Modul',
     [
         '65431: Mit 24-Jun-09 10:32:30:   KURZSCHLUß Modul',
         'HAUPTZENTRALE Hauptzentrale:R5 Mod.  96 - Gruppe 0248/01 - ÜBW',
         'Grup.:Störung Trafostation Halle 1',
         'Ort: Störung Trafostation Halle 1 Messw.:157%'
     ],
     {
         'event': 'Kurzschluß Modul',
         'LogNr': '65431',
         'Wochentag': 'Mit',
         'Datum': '24-Jun-09',
         'Uhrzeit': '10:32:30',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale',
         'Loop': '5',
         'HWTyp': 'Mod.',
         'Adr': '96',
         'MG': '0248',
         'EM': '01',
         'Typ': 'ÜBW',
         'MGText': 'Störung Trafostation Halle 1',
         'EMText': 'Störung Trafostation Halle 1',
         'MW': '157'
     }, False),
    ('Melder ersetzt',
     [
         '65531: Die 03-Feb-15 21:47:02:   Melder ersetzt',
         'R4 Meld. 41 - Gruppe 0047/01 - VIEW',
         'Grup.:RAS Holländer u Büro',
         'Ort: Holländer u Zwischendecke Büro Messw.: 29%'
     ],
     {
         'event': 'Melder ersetzt',
         'LogNr': '65531',
         'Wochentag': 'Die',
         'Datum': '03-Feb-15',
         'Uhrzeit': '21:47:02',
         'Loop': '4',
         'HWTyp': 'Meld.',
         'Adr': '41',
         'MG': '0047',
         'EM': '01',
         'Typ': 'VIEW',
         'MGText': 'RAS Holländer u Büro',
         'EMText': 'Holländer u Zwischendecke Büro',
         'MW': '29'
     }, False),
    ('STÖRUNG ELEMENT',
     [
         '09146: Fre 19-Jun-09 03:18:24:   STÖRUNG ELEMENT',
         'ZENTRALE 2 BMZ Schalthaus Ost:R1 Mod. 17 - Gruppe 0717/01 - ÜBW',
         'Grup.:RAS Halle 3, Decke östIich',
         'Ort: Alarm RAS 717-1'
     ],
     {
         'event': 'Störung Element'
     }, False),
    ('Voralarm',
     [
         '02518: Son 08-Aug-10 14:02:14:   Voralarm',
         'R3 Meld. 48 - Gruppe 0089/02 - VIEW',
         'Grup.:Halle 8 1 OG Kleinteilelager',
         'Ort: 1 OG Kleinteilelager Messw.: 86%'
     ],
     {
         'event': 'VORALARM'
     }, False),
    ('Wartung empfohlen',
     [
         '09101: Die 16-Jun-09 16:21:48:   Wartung empfohlen',
         'ZENTRALE 1 BMZ Gate:R1 Mod.  13 - Gruppe 0004/01 - VIEW',
         'Grup.:DKM Gate, KV-Terminal EG',
         'Ort: Eingang EG Messw.: 79%'
     ],
     {
         'event': 'Wartung Melder'
     }, False),
    ('Wartung erforderlich',
     [
         '00001: Die 16-Sep-14 00:00:04:   Wartung erforderlich',
         'R1 Meld. 35 - Gruppe 0001/01 - VIEW',
         'Grup.:DKM Gate, KV-Terminal EG',
         'Ort: Eingang EG Messw.: 85%'
     ],
     {
         'event': 'Wartung Melder'
     }, False),
    ('abs.Ele/T: STÖRUNG',
     [
         '09139: Fre 19-Jun-09 03:17:42:   abs.Ele/T: STÖRUNG',
         'ZENTRALE 2 BMZ Schalthaus Ost:R1 Mod. 17 - Gruppe 0717/01 - ÜBW',
         'Grup.:RAS Halle 3, Decke östIich',
         'Ort: Alarm RAS 717-1'
     ],
     {
         'event': 'abs.Ele/T: STÖRUNG'
     }, False),
    ('absch.Element/Test: ALARM',
     [
         '\x1ba\x1b`08197: Don 12-Mrz-09 14:14:48:   absch.Element/Test: ALARM',
         'ZENTRALE 3 BMZ NA-Gebäude:R1 Mod.  14 - Gruppe 0335/01 - ÜBW',
         'Grup.:Löschanlage ausgelöst',
         'Ort: Löschanlage ausgelöst Messw.:115%'
     ],
     {
         'event': 'absch.Element/Test: ALARM'
     }, False),
    ('absch.Element/Test: STÖRUNG',
     [
         '09137: Fre 19-Jun-09 03:17:34:   absch.Element/Test: STÖRUNG',
         'ZENTRALE 2 BMZ Schalthaus Ost:R1 Mod. 17 - Gruppe 0717/01 - ÜBW',
         'Grup.:RAS Halle 3, Decke östIich',
         'Ort: Alarm RAS 717-1'
     ],
     {
         'event': 'Störung abgeschaltetes Element',
         'LogNr': '09137',
         'Wochentag': 'Fre',
         'Datum': '19-Jun-09',
         'Uhrzeit': '03:17:34',
         'Node': 'ZENTRALE',
         'NodeNr': '2',
         'NodeText': 'BMZ Schalthaus Ost',
         'Loop': '1',
         'HWTyp': 'Mod.',
         'Adr': '17',
         'MG': '0717',
         'EM': '01',
         'Typ': 'ÜBW',
         'MGText': 'RAS Halle 3, Decke östIich',
         'EMText': 'Alarm RAS 717-1'
     }, False)
])
def test_event_parsing(parser, event_key, lines, expected_data, is_synthetic):
    for line in lines:
        parser.parse_line(line)

    assert len(parser.posted_entries) > 0, f"No entry posted for {event_key}"
    
    found = False
    last_entry = None
    for entry in parser.posted_entries:
        clean_entry = {k: v for k, v in entry.items() if v}
        match = True
        for k, v in expected_data.items():
            if str(clean_entry.get(k)) != str(v):
                match = False
                break
        if match:
            found = True
            break
        last_entry = clean_entry
            
    if not found:
        expected_event = expected_data.get('event')
        msg = f"Expected data for '{event_key}' (event: {expected_event}) not found.\n"
        msg += f"Expected: {expected_data}\n"
        msg += f"Last parsed entry was: {last_entry}\n"
        msg += f"All posted entries: {parser.posted_entries}"
        assert found, msg