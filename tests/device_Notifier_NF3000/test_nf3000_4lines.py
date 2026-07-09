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
         'lognr': '09083',
         'wochentag': 'Die',
         'datum': '16-Jun-09',
         'uhrzeit': '16:16:12',
         'node': 'ZENTRALE',
         'nodenr': '1',
         'nodetext': 'BMZ Gate',
         'loop': '1',
         'hwtyp': 'Mod.',
         'adr': '2',
         'mg': '0001',
         'em': '01',
         'typ': 'DKM',
         'mgtext': 'DKM Gate, KV-Terminal EG',
         'emtext': 'Eingang EG',
         'mw': '117'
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
         'lognr': '02431',
         'wochentag': 'Mon',
         'datum': '28-Jun-10',
         'uhrzeit': '15:30:34',
         'loop': '3',
         'hwtyp': 'Meld.',
         'adr': '35',
         'mg': '0088',
         'em': '02',
         'typ': 'SMT4',
         'mgtext': 'Halle 8 1 OG Wabennetz',
         'emtext': '1 OG Kanal links',
         'mw': '114'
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
         'lognr': '09081',
         'wochentag': 'Die',
         'datum': '16-Jun-09',
         'uhrzeit': '16:07:50',
         'node': 'ZENTRALE',
         'nodenr': '1',
         'nodetext': 'BMZ Gate',
         'loop': '2',
         'hwtyp': 'Mod.',
         'adr': '2',
         'mg': '0102',
         'em': '01',
         'typ': 'ZMX',
         'mgtext': 'DKM Betriebsgebäude',
         'emtext': 'DKM Betriebsgebäude',
         'mw': '158'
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
         'lognr': '09084',
         'wochentag': 'Die',
         'datum': '16-Jun-09',
         'uhrzeit': '16:16:16',
         'node': 'ZENTRALE',
         'nodenr': '1',
         'nodetext': 'BMZ Gate',
         'loop': '1',
         'hwtyp': 'Mod.',
         'adr': '2',
         'mg': '0001',
         'em': '01',
         'typ': 'DKM',
         'mgtext': 'DKM Gate, KV-Terminal EG',
         'emtext': 'Eingang EG',
         'mw': '71'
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
         'lognr': '09147',
         'wochentag': 'Fre',
         'datum': '19-Jun-09',
         'uhrzeit': '03:18:26',
         'node': 'ZENTRALE',
         'nodenr': '2',
         'nodetext': 'BMZ Schalthaus Ost',
         'loop': '1',
         'hwtyp': 'Mod.',
         'adr': '17',
         'mg': '0717',
         'em': '01',
         'typ': 'ÜBW',
         'mgtext': 'RAS Halle 3, Decke östIich',
         'emtext': 'Alarm RAS 717-1'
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
         'lognr': '09201',
         'wochentag': 'Mit',
         'datum': '25-Mrz-09',
         'uhrzeit': '08:42:18',
         'node': 'HAUPTZENTRALE',
         'nodetext': 'Hauptzentrale',
         'loop': '7',
         'hwtyp': 'Meld.',
         'adr': '8',
         'mg': '0059',
         'em': '08',
         'typ': 'MULT',
         'mgtext': 'Rauchmelder kl. Halle 8',
         'emtext': 'Bogenlager',
         'mw': '10'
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
         'lognr': '00882',
         'wochentag': 'Fre',
         'datum': '21-Okt-16',
         'uhrzeit': '10:45:50',
         'loop': '1',
         'hwtyp': 'Meld.',
         'adr': '40',
         'mg': '0012',
         'em': '07',
         'typ': 'OPT',
         'mgtext': 'Altbau Wäscherei/Flur zur Masse',
         'emtext': 'EG Flur zur Masse',
         'mw': '10'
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
         'lognr': '65411',
         'wochentag': 'Mit',
         'datum': '24-Jun-09',
         'uhrzeit': '09:33:48',
         'node': 'HAUPTZENTRALE',
         'nodetext': 'Hauptzentrale',
         'loop': '7',
         'hwtyp': 'Meld.',
         'adr': '67',
         'mg': '0057',
         'em': '18',
         'typ': 'OPT',
         'mgtext': 'Rauchmelder Halle 8',
         'emtext': 'Halle 8',
         'mw': '33'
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
         'lognr': '65409',
         'wochentag': 'Mit',
         'datum': '24-Jun-09',
         'uhrzeit': '09:18:18',
         'node': 'HAUPTZENTRALE',
         'nodetext': 'Hauptzentrale',
         'loop': '7',
         'hwtyp': 'Meld.',
         'adr': '6',
         'mg': '0059',
         'em': '06',
         'typ': 'MULT',
         'mgtext': 'Rauchmelder kl. Halle 8',
         'emtext': 'Bogenlager',
         'mw': '0'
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
         'lognr': '09083',
         'wochentag': 'Die',
         'datum': '24-Mrz-09',
         'uhrzeit': '23:44:30',
         'node': 'HAUPTZENTRALE',
         'nodetext': 'Hauptzentrale',
         'loop': '7',
         'hwtyp': 'Meld.',
         'adr': '8',
         'mg': '0059',
         'em': '08',
         'typ': 'MULT',
         'mgtext': 'Rauchmelder kl. Halle 8',
         'emtext': 'Bogenlager',
         'mw': '10'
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
         'lognr': '01851',
         'wochentag': 'Son',
         'datum': '26-Jan-14',
         'uhrzeit': '11:51:32',
         'loop': '3',
         'hwtyp': 'Meld.',
         'adr': '18',
         'mg': '0092',
         'em': '01',
         'typ': 'MULT',
         'mgtext': 'Halle 9 Turm 1 OG',
         'emtext': '1 OG Ziehraum links',
         'mw': '0'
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
         'lognr': '00450',
         'wochentag': 'Mon',
         'datum': '09-Dez-13',
         'uhrzeit': '11:31:58',
         'loop': '1',
         'hwtyp': 'Mod.',
         'adr': '41',
         'mg': '0052',
         'em': '01',
         'typ': 'ÜBW',
         'mgtext': 'Funkenlöschanlage',
         'emtext': 'Funkenlöschanlage Leimhalle ',
         'mw': '157'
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
         'lognr': '65431',
         'wochentag': 'Mit',
         'datum': '24-Jun-09',
         'uhrzeit': '10:32:30',
         'node': 'HAUPTZENTRALE',
         'nodetext': 'Hauptzentrale',
         'loop': '5',
         'hwtyp': 'Mod.',
         'adr': '96',
         'mg': '0248',
         'em': '01',
         'typ': 'ÜBW',
         'mgtext': 'Störung Trafostation Halle 1',
         'emtext': 'Störung Trafostation Halle 1',
         'mw': '157'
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
         'lognr': '65531',
         'wochentag': 'Die',
         'datum': '03-Feb-15',
         'uhrzeit': '21:47:02',
         'loop': '4',
         'hwtyp': 'Meld.',
         'adr': '41',
         'mg': '0047',
         'em': '01',
         'typ': 'VIEW',
         'mgtext': 'RAS Holländer u Büro',
         'emtext': 'Holländer u Zwischendecke Büro',
         'mw': '29'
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
         'lognr': '65349',
         'wochentag': 'Fre',
         'datum': '13-Jun-14',
         'uhrzeit': '03:36:34',
         'loop': '8',
         'hwtyp': 'Meld.',
         'adr': '14',
         'mg': '0054',
         'em': '14',
         'typ': 'MULT',
         'mgtext': 'Rauchmelder Halle 9',
         'emtext': 'Halle 9',
         'mw': '78'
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
         'lognr': '09137',
         'wochentag': 'Fre',
         'datum': '19-Jun-09',
         'uhrzeit': '03:17:34',
         'node': 'ZENTRALE',
         'nodenr': '2',
         'nodetext': 'BMZ Schalthaus Ost',
         'loop': '1',
         'hwtyp': 'Mod.',
         'adr': '17',
         'mg': '0717',
         'em': '01',
         'typ': 'ÜBW',
         'mgtext': 'RAS Halle 3, Decke östIich',
         'emtext': 'Alarm RAS 717-1'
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
         'lognr': '64964',
         'wochentag': 'Don',
         'datum': '26-Okt-06',
         'uhrzeit': '00:07:52',
         'loop': '2',
         'hwtyp': 'Meld.',
         'adr': '3',
         'mg': '0001',
         'em': '01',
         'mw': '0'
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
         'lognr': '65337',
         'wochentag': 'Don',
         'datum': '05-Mrz-09',
         'uhrzeit': '00:03:44',
         'loop': '1',
         'hwtyp': 'Meld.',
         'adr': '11',
         'mg': '0001',
         'em': '01',
         'mw': '40'
     }, False),
    ('TEST: FEUERALARM',
     [
         '65373: Fre 06-Mrz-09 06:50:22:   TEST: FEUERALARM',
         'R1 Meld. 31 - Gruppe 0001/01 - MULT',
         'Ort: Mein Rauchmelder Messw.:108%'
     ],
     {
         'event': 'Test: Feuer',
         'lognr': '65373',
         'wochentag': 'Fre',
         'datum': '06-Mrz-09',
         'uhrzeit': '06:50:22',
         'loop': '1',
         'hwtyp': 'Meld.',
         'adr': '31',
         'mg': '0001',
         'em': '01',
         'typ': 'MULT',
         'emtext': 'Mein Rauchmelder',
         'mw': '108'
     }, False),
    ('TEST aktiviert: Modul',
     [
         '65377: Fre 06-Mrz-09 06:50:48:   TEST aktiviert: Modul',
         'R1 Mod.  24 - Gruppe 0002/03 - CTRL',
         'Ort: Modulausgang Messw.:  0%'
     ],
     {
         'event': 'Test aktiviert: Modul',
         'lognr': '65377',
         'wochentag': 'Fre',
         'datum': '06-Mrz-09',
         'uhrzeit': '06:50:48',
         'loop': '1',
         'hwtyp': 'Mod.',
         'adr': '24',
         'mg': '0002',
         'em': '03',
         'typ': 'CTRL',
         'emtext': 'Modulausgang',
         'mw': '0'
     }, False),
    ('absch.Element/Test: MELDER/MODUL FEHLT (ZENTRALE)',
     [
         '05122: Die 21-Apr-26 14:47:32:   absch.Element/Test: MELDER/MODUL FEHLT',
         'ZENTRALE 2 Werk 2.2, Serverraum :R2 Mod. 74 - Gruppe2300/26 AKUS',
         'Grup.:Signalgeber Werk 2.3',
         'Ort:Signalgeber Werk 2.3'
     ],
     {
         'event': 'Abgeschaltetes Element fehlt',
         'lognr': '05122',
         'wochentag': 'Die',
         'datum': '21-Apr-26',
         'uhrzeit': '14:47:32',
         'node': 'ZENTRALE',
         'nodenr': '2',
         'nodetext': 'Werk 2.2, Serverraum ',
         'loop': '2',
         'hwtyp': 'Mod.',
         'adr': '74',
         'mg': '2300',
         'em': '26',
         'typ': 'AKUS',
         'mgtext': 'Signalgeber Werk 2.3'
     }, False),
    ('absch.Element/Test: MELDER/MODUL FEHLT',
     [
         '65396: Fre 06-Mrz-09 06:53:02:   absch.Element/Test: MELDER/MODUL FEHLT',
         'R1 Meld. 31 - Gruppe 0001/01 - MULT',
         'Ort: Mein Rauchmelder Messw.:  0%'
     ],
     {
         'event': 'Abgeschaltetes Element fehlt',
         'lognr': '65396',
         'wochentag': 'Fre',
         'datum': '06-Mrz-09',
         'uhrzeit': '06:53:02',
         'loop': '1',
         'hwtyp': 'Meld.',
         'adr': '31',
         'mg': '0001',
         'em': '01',
         'typ': 'MULT',
         'emtext': 'Mein Rauchmelder',
         'mw': '0'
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
         'lognr': '00640',
         'wochentag': 'Mit',
         'datum': '16-Apr-08',
         'uhrzeit': '11:02:38',
         'nodenr': '2',
         'nodetext': 'BMZ Schalthaus Ost',
         'loop': '1',
         'adr': '28',
         'mg': '0719',
         'em': '05',
         'mgtext': 'RAS Halle 3, Decke östlich',
         'emtext': 'Spannung RAS 19-1'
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
         'lognr': '09319',
         'wochentag': 'Mit',
         'datum': '25-Mrz-09',
         'uhrzeit': '13:33:52',
         'node': 'HAUPTZENTRALE',
         'nodetext': 'Hauptzentrale',
         'loop': '5',
         'adr': '5',
         'mg': '0104',
         'em': '01',
         'mgtext': 'EDV Wassermelder',
         'emtext': 'Wassermelder',
         'mw': '0'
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
         'lognr': '09321',
         'wochentag': 'Mit',
         'datum': '25-Mrz-09',
         'uhrzeit': '13:34:24',
         'node': 'HAUPTZENTRALE',
         'nodetext': 'Hauptzentrale',
         'loop': '5',
         'adr': '5',
         'mg': '0104',
         'em': '01',
         'mgtext': 'EDV Wassermelder',
         'emtext': 'Wassermelder',
         'mw': '82'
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
         'lognr': '65221',
         'wochentag': 'Son',
         'datum': '08-Jun-14',
         'uhrzeit': '19:34:08',
         'loop': '2',
         'hwtyp': 'Meld.',
         'adr': '89',
         'mg': '0050',
         'em': '05',
         'typ': 'OPT',
         'mgtext': 'Rauchmelder kl. Halle 5',
         'emtext': 'ER-WE-PA-Anlage kleine Halle 5',
         'mw': '84'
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
         'lognr': '11106',
         'wochentag': 'Die',
         'datum': '23-Jun-09',
         'uhrzeit': '14:15:52',
         'node': 'HAUPTZENTRALE',
         'nodetext': 'Hauptzentrale',
         'loop': '8',
         'adr': '6',
         'mg': '0054',
         'em': '06',
         'mgtext': 'Rauchmelder Halle 9',
         'emtext': 'Halle 9',
         'mw': '64'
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
         'lognr': '08122',
         'wochentag': 'Don',
         'datum': '26-Mrz-15',
         'uhrzeit': '10:57:14',
         'loop': '4',
         'hwtyp': 'Meld.',
         'adr': '64',
         'mg': '0034',
         'em': '01',
         'typ': 'OPT',
         'mgtext': 'Rauchmelder Lagerhalle 2',
         'emtext': 'Halle 2',
         'mw': '0'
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
         'lognr': '00835',
         'wochentag': 'Mon',
         'datum': '08-Feb-10',
         'uhrzeit': '06:29:20',
         'loop': '4',
         'hwtyp': 'Mod.',
         'adr': '20',
         'mg': '0253',
         'em': '01',
         'typ': 'RBM',
         'mgtext': 'Booster Ring 4',
         'emtext': 'EG Lager b Holländer',
         'mw': '157'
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
         'lognr': '02247',
         'wochentag': 'Die',
         'datum': '06-Apr-10',
         'uhrzeit': '14:57:54',
         'loop': '1',
         'hwtyp': 'Meld.',
         'adr': '17',
         'mg': '0032',
         'em': '01',
         'typ': 'OPT',
         'mgtext': 'Lichtschranke Lager Hallendecke',
         'emtext': 'Lichtschranke Lager Hallendecke',
         'mw': '81'
    }, False),
    # Realdaten: Drahtbruch: Akustik 1
    ('Drahtbruch: Akustik 1',
     [
         '65306: Don 22-Jan-15 00:00:04:   ',
         '      Drahtbruch: Akustik 1'
     ],
     {
         'event': 'Drahtbruch: Akustik 1',
         'lognr': '65306',
         'wochentag': 'Don',
         'datum': '22-Jan-15',
         'uhrzeit': '00:00:04',
         'mg': 'intern',
         'em': 'AE 1',
         'typ': 'Akustik'
     }, False),
    # Realdaten: SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler
    ('SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler',
     [
         '65331: Don 22-Jan-15 00:02:30:   ',
         '      SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler'
     ],
     {
         'event': 'System-Störung 105: ID²net Laufzeitfehler',
         'lognr': '65331',
         'wochentag': 'Don',
         'datum': '22-Jan-15',
         'uhrzeit': '00:02:30'
     }, False),
    # Realdaten (Variante 1.3 mit ZENTRALE): SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler
    ('SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler',
     [
         '00670: Mit 29-Apr-15 15:32:32:   ',
         '     ZENTRALE 2 BMZ Verwaltung, Halle 1+2:SYSTEM-STÖRUNG 105 - ID²net: Laufzeitfehler'
     ],
     {
         'event': 'System-Störung 105: ID²net Laufzeitfehler',
         'lognr': '00670',
         'wochentag': 'Mit',
         'datum': '29-Apr-15',
         'uhrzeit': '15:32:32',
         'node': 'ZENTRALE',
         'nodenr': '2',
         'nodetext': 'BMZ Verwaltung, Halle 1+2'
     }, False),
    # Realdaten (Variante 1.2): Ringelem. & LIB-Soft inkompatibel
    ('Ringelem. & LIB-Soft inkompatibel',
     [
         '00003: Die 16-Sep-14 00:00:00:   ',
         '      Ringelem. & LIB-Soft inkompatibel'
     ],
     {
         'event': 'Ringelem. & LIB-Soft inkompatibel',
         'lognr': '00003',
         'wochentag': 'Die',
         'datum': '16-Sep-14',
         'uhrzeit': '00:00:00'
     }, False),
    # Realdaten (Variante 1.2): SYSTEM-STÖRUNG 1 - Ring 1 LIB-CPU Störung
    ('SYSTEM-STÖRUNG 1 - Ring 1 LIB-CPU Störung',
     [
         '00004: Die 16-Sep-14 00:00:00:   ',
         '      SYSTEM-STÖRUNG 1 - Ring 1 LIB-CPU Störung'
     ],
     {
         'event': 'System-Störung 1: Ring 1 LIB-CPU Störung',
         'lognr': '00004',
         'wochentag': 'Die',
         'datum': '16-Sep-14',
         'uhrzeit': '00:00:00'
     }, False),
    # Realdaten: ÄNDERUNGEN VERWORFEN (mit Fernbedienfeld)
    ('ÄNDERUNGEN VERWORFEN',
     [
         '65445: Don 22-Jan-15 01:02:10:   ',
         '     FERNBEDIENFELD 3 Halle 3 :ÄNDERUNGEN VERWORFEN'
     ],
     {
         'event': 'Änderungen verworfen',
         'lognr': '65445',
         'wochentag': 'Don',
         'datum': '22-Jan-15',
         'uhrzeit': '01:02:10',
         'node': 'FERNBEDIENFELD',
         'nodenr': '3',
         'nodetext': 'Halle 3 '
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