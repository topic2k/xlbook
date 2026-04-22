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
    ('VORALARM',
     [
         '65349: Fre 13-Jun-14 03:36:34:   VORALARM',
         'R8 Meld. 14 - Gruppe 0054/14 - MULT',
         'Grup.:Rauchmelder Halle 9',
         'Ort: Halle 9 Messw.: 78%'
     ],
     {
         'event': 'VORALARM',
         'LogNr': '65349',
         'Wochentag': 'Fre',
         'Datum': '13-Jun-14',
         'Uhrzeit': '03:36:34',
         'Loop': '8',
         'HWTyp': 'Meld.',
         'Adr': '14',
         'MG': '0054',
         'EM': '14',
         'Typ': 'MULT',
         'MGText': 'Rauchmelder Halle 9',
         'EMText': 'Halle 9',
         'MW': '78'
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
     }, False),
    ('Übertragungsfehler: Ring-Element',
     [
         '64964: Don 26-Okt-06 00:07:52:   Übertragungsfehler: Ring-Element',
         'R2 Meld.  3 - Gruppe 0001/01 - ????',
         '',
         'Messw.:  0%'
     ],
     {
         'event': 'Übertragungsfehler',
         'LogNr': '64964',
         'Wochentag': 'Don',
         'Datum': '26-Okt-06',
         'Uhrzeit': '00:07:52',
         'Loop': '2',
         'HWTyp': 'Meld.',
         'Adr': '3',
         'MG': '0001',
         'EM': '01',
         'MW': '0'
     }, False),
    ('Wieder Vorhanden',
     [
         '65337: Don 05-Mrz-09 00:03:44:   Wieder Vorhanden',
         'R1 Meld. 11 - Gruppe 0001/01 - ????',
         '',
         'Messw.: 40%'
     ],
     {
         'event': 'Element wieder vorhanden',
         'LogNr': '65337',
         'Wochentag': 'Don',
         'Datum': '05-Mrz-09',
         'Uhrzeit': '00:03:44',
         'Loop': '1',
         'HWTyp': 'Meld.',
         'Adr': '11',
         'MG': '0001',
         'EM': '01',
         'MW': '40'
     }, False),
    ('TEST: FEUERALARM',
     [
         '65373: Fre 06-Mrz-09 06:50:22:   TEST: FEUERALARM',
         'R1 Meld. 31 - Gruppe 0001/01 - MULT',
         'Ort: Mein Rauchmelder Messw.:108%'
     ],
     {
         'event': 'Test: Feuer',
         'LogNr': '65373',
         'Wochentag': 'Fre',
         'Datum': '06-Mrz-09',
         'Uhrzeit': '06:50:22',
         'Loop': '1',
         'HWTyp': 'Meld.',
         'Adr': '31',
         'MG': '0001',
         'EM': '01',
         'Typ': 'MULT',
         'EMText': 'Mein Rauchmelder',
         'MW': '108'
     }, False),
    ('TEST aktiviert: Modul',
     [
         '65377: Fre 06-Mrz-09 06:50:48:   TEST aktiviert: Modul',
         'R1 Mod.  24 - Gruppe 0002/03 - CTRL',
         'Ort: Modulausgang Messw.:  0%'
     ],
     {
         'event': 'Test aktiviert: Modul',
         'LogNr': '65377',
         'Wochentag': 'Fre',
         'Datum': '06-Mrz-09',
         'Uhrzeit': '06:50:48',
         'Loop': '1',
         'HWTyp': 'Mod.',
         'Adr': '24',
         'MG': '0002',
         'EM': '03',
         'Typ': 'CTRL',
         'EMText': 'Modulausgang',
         'MW': '0'
     }, False),
    ('absch.Element/Test: MELDER/MODUL FEHLT',
     [
         '65396: Fre 06-Mrz-09 06:53:02:   absch.Element/Test: MELDER/MODUL FEHLT',
         'R1 Meld. 31 - Gruppe 0001/01 - MULT',
         'Ort: Mein Rauchmelder Messw.:  0%'
     ],
     {
         'event': 'Abgeschaltetes Element fehlt',
         'LogNr': '65396',
         'Wochentag': 'Fre',
         'Datum': '06-Mrz-09',
         'Uhrzeit': '06:53:02',
         'Loop': '1',
         'HWTyp': 'Meld.',
         'Adr': '31',
         'MG': '0001',
         'EM': '01',
         'Typ': 'MULT',
         'EMText': 'Mein Rauchmelder',
         'MW': '0'
     }, False),
    ('Störung Steuer-Element',
     [
         '00640: Mit 16-Apr-08 11:02:38:   Störung Steuer-Element',
         'ZENTRALE 2 BMZ Schalthaus Ost:R1 Mod. 28 - Gruppe0719/05 CTRL',
         'Grup.:RAS Halle 3, Decke östlich',
         'Ort: Spannung RAS 19-1'
     ],
     {
         'event': 'Störung Steuer-Element',
         'LogNr': '00640',
         'Wochentag': 'Mit',
         'Datum': '16-Apr-08',
         'Uhrzeit': '11:02:38',
         'NodeNr': '2',
         'NodeText': 'BMZ Schalthaus Ost',
         'Loop': '1',
         'Adr': '28',
         'MG': '0719',
         'EM': '05',
         'MGText': 'RAS Halle 3, Decke östlich',
         'EMText': 'Spannung RAS 19-1'
     }, False),
    ('TA-AN',
     [
         '09319: Mit 25-Mrz-09 13:33:52:   TA-AN',
         'HAUPTZENTRALE Hauptzentrale:R5 Mod.   5 - Gruppe 0104/01 - ÜBW',
         'Grup.:EDV Wassermelder',
         'Ort: Wassermelder Messw.:  0%'
     ],
     {
         'event': 'TA an',
         'LogNr': '09319',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '13:33:52',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale',
         'Loop': '5',
         'Adr': '5',
         'MG': '0104',
         'EM': '01',
         'MGText': 'EDV Wassermelder',
         'EMText': 'Wassermelder',
         'MW': '0'
     }, False),
    ('TA-AUS',
     [
         '09321: Mit 25-Mrz-09 13:34:24:   TA-AUS',
         'HAUPTZENTRALE Hauptzentrale:R5 Mod.   5 - Gruppe 0104/01 - ÜBW',
         'Grup.:EDV Wassermelder',
         'Ort: Wassermelder Messw.: 82%'
     ],
     {
         'event': 'TA aus',
         'LogNr': '09321',
         'Wochentag': 'Mit',
         'Datum': '25-Mrz-09',
         'Uhrzeit': '13:34:24',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale',
         'Loop': '5',
         'Adr': '5',
         'MG': '0104',
         'EM': '01',
         'MGText': 'EDV Wassermelder',
         'EMText': 'Wassermelder',
         'MW': '82'
     }, False),
    ('absch.Element/Test: VORALARM',
     [
         '65221: Son 08-Jun-14 19:34:08:   absch.Element/Test: VORALARM',
         'R2 Meld. 89 - Gruppe 0050/05 - OPT',
         'Grup.:Rauchmelder kl. Halle 5',
         'Ort: ER-WE-PA-Anlage kleine Halle 5 Messw.: 84%'
     ],
     {
         'event': 'Voralarm abgeschalteter Melder',
         'LogNr': '65221',
         'Wochentag': 'Son',
         'Datum': '08-Jun-14',
         'Uhrzeit': '19:34:08',
         'Loop': '2',
         'HWTyp': 'Meld.',
         'Adr': '89',
         'MG': '0050',
         'EM': '05',
         'Typ': 'OPT',
         'MGText': 'Rauchmelder kl. Halle 5',
         'EMText': 'ER-WE-PA-Anlage kleine Halle 5',
         'MW': '84'
     }, False),
    ('absch.Element/Test: WARTUNG',
     [
         '11106: Die 23-Jun-09 14:15:52:   absch.Element/Test: WARTUNG',
         'HAUPTZENTRALE Hauptzentrale:R8 Meld.  6 - Gruppe 0054/06 - MULT',
         'Grup.:Rauchmelder Halle 9',
         'Ort: Halle 9 Messw.: 64%'
     ],
     {
         'event': 'Wartung abgeschalteter Melder',
         'LogNr': '11106',
         'Wochentag': 'Die',
         'Datum': '23-Jun-09',
         'Uhrzeit': '14:15:52',
         'Node': 'HAUPTZENTRALE',
         'NodeText': 'Hauptzentrale',
         'Loop': '8',
         'Adr': '6',
         'MG': '0054',
         'EM': '06',
         'MGText': 'Rauchmelder Halle 9',
         'EMText': 'Halle 9',
         'MW': '64'
     }, False),
    ('absch.Element/Test:Übertragungsfehler',
     [
         '08122: Don 26-Mrz-15 10:57:14:   absch.Element/Test:Übertragungsfehler',
         'R4 Meld. 64 - Gruppe 0034/01 - OPT ',
         'Grup.:Rauchmelder Lagerhalle 2',
         'Ort: Halle 2 Messw.:  0%'
     ],
     {
         'event': 'Übertragungsfehler Melder',
         'LogNr': '08122',
         'Wochentag': 'Don',
         'Datum': '26-Mrz-15',
         'Uhrzeit': '10:57:14',
         'Loop': '4',
         'HWTyp': 'Meld.',
         'Adr': '64',
         'MG': '0034',
         'EM': '01',
         'Typ': 'OPT',
         'MGText': 'Rauchmelder Lagerhalle 2',
         'EMText': 'Halle 2',
         'MW': '0'
     }, False),
    ('Störung Ringleitungstreibermodul',
     [
         '00835: Mon 08-Feb-10 06:29:20:   Störung Ringleitungstreibermodul',
         '     R4 Mod.  20 - Gruppe 0253/01 - RBM ',
         '      Grup.:Booster Ring 4',
         '       Ort: EG Lager b Holländer Messw.:157%'
     ],
     {
         'event': 'Störung Ringleitungstreibermodul',
         'LogNr': '00835',
         'Wochentag': 'Mon',
         'Datum': '08-Feb-10',
         'Uhrzeit': '06:29:20',
         'Loop': '4',
         'HWTyp': 'Mod.',
         'Adr': '20',
         'MG': '0253',
         'EM': '01',
         'Typ': 'RBM',
         'MGText': 'Booster Ring 4',
         'EMText': 'EG Lager b Holländer',
         'MW': '157'
     }, False),
    ('WARTUNG',
     [
         '02247: Die 06-Apr-10 14:57:54:   WARTUNG',
         '     R1 Meld. 17 - Gruppe 0032/01 - OPT ',
         '      Grup.:Lichtschranke Lager Hallendecke',
         '       Ort: Lichtschranke Lager Hallendecke Messw.: 81%'
     ],
     {
         'event': 'Wartung Melder',
         'LogNr': '02247',
         'Wochentag': 'Die',
         'Datum': '06-Apr-10',
         'Uhrzeit': '14:57:54',
         'Loop': '1',
         'HWTyp': 'Meld.',
         'Adr': '17',
         'MG': '0032',
         'EM': '01',
         'Typ': 'OPT',
         'MGText': 'Lichtschranke Lager Hallendecke',
         'EMText': 'Lichtschranke Lager Hallendecke',
         'MW': '81'
    }, False),
    # Realdaten: Drahtbruch: Akustik 1
    ('Drahtbruch: Akustik 1',
     [
         '65306: Don 22-Jan-15 00:00:04:   ',
         '      Drahtbruch: Akustik 1'
     ],
     {
         'event': 'Drahtbruch: Akustik 1',
         'LogNr': '65306',
         'Wochentag': 'Don',
         'Datum': '22-Jan-15',
         'Uhrzeit': '00:00:04',
         'MG': 'intern',
         'EM': 'AE 1',
         'Typ': 'Akustik'
     }, False),
    # Realdaten: SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler
    ('SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler',
     [
         '65331: Don 22-Jan-15 00:02:30:   ',
         '      SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler'
     ],
     {
         'event': 'System-Störung 105: ID²net Laufzeitfehler',
         'LogNr': '65331',
         'Wochentag': 'Don',
         'Datum': '22-Jan-15',
         'Uhrzeit': '00:02:30'
     }, False),
    # Realdaten (Variante 1.3 mit ZENTRALE): SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler
    ('SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler',
     [
         '00670: Mit 29-Apr-15 15:32:32:   ',
         '     ZENTRALE 2 BMZ Verwaltung, Halle 1+2:SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler'
     ],
     {
         'event': 'System-Störung 105: ID²net Laufzeitfehler',
         'LogNr': '00670',
         'Wochentag': 'Mit',
         'Datum': '29-Apr-15',
         'Uhrzeit': '15:32:32',
         'Node': 'ZENTRALE',
         'NodeNr': '2',
         'NodeText': 'BMZ Verwaltung, Halle 1+2'
     }, False),
    # Realdaten (Variante 1.2): Ringelem. & LIB-Soft inkompatibel
    ('Ringelem. & LIB-Soft inkompatibel',
     [
         '00003: Die 16-Sep-14 00:00:00:   ',
         '      Ringelem. & LIB-Soft inkompatibel'
     ],
     {
         'event': 'Ringelem. & LIB-Soft inkompatibel',
         'LogNr': '00003',
         'Wochentag': 'Die',
         'Datum': '16-Sep-14',
         'Uhrzeit': '00:00:00'
     }, False),
    # Realdaten (Variante 1.2): SYSTEM-STÖRUNG 1 - Ring 1 LIB-CPU Störung
    ('SYSTEM-STÖRUNG 1 - Ring 1 LIB-CPU Störung',
     [
         '00004: Die 16-Sep-14 00:00:00:   ',
         '      SYSTEM-STÖRUNG 1 - Ring 1 LIB-CPU Störung'
     ],
     {
         'event': 'System-Störung 1: Ring 1 LIB-CPU Störung',
         'LogNr': '00004',
         'Wochentag': 'Die',
         'Datum': '16-Sep-14',
         'Uhrzeit': '00:00:00'
     }, False),
    # Realdaten: ÄNDERUNGEN VERWORFEN (mit Fernbedienfeld)
    ('ÄNDERUNGEN VERWORFEN',
     [
         '65445: Don 22-Jan-15 01:02:10:   ',
         '     FERNBEDIENFELD 3 Halle 3 :ÄNDERUNGEN VERWORFEN'
     ],
     {
         'event': 'Änderungen verworfen',
         'LogNr': '65445',
         'Wochentag': 'Don',
         'Datum': '22-Jan-15',
         'Uhrzeit': '01:02:10',
         'Node': 'FERNBEDIENFELD',
         'NodeNr': '3',
         'NodeText': 'Halle 3 '
     }, False),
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