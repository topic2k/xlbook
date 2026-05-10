# -*- coding: utf-8 -*-
import pytest

from atl.devices.ABI.parser import Parser


class ABITestParser(Parser):
    def __init__(self):
        super().__init__(None, None)
        self.posted_entries = []

    def post_new_entry(self, entry):
        if isinstance(entry, list):
            self.posted_entries.extend(entry)
        else:
            self.posted_entries.append(entry)


class ABIQueueTestParser(Parser):
    def __init__(self):
        super().__init__(None, self)
        self.posted_entries = []
        self.app_messages = []

    def put(self, entry):
        if isinstance(entry, list):
            self.posted_entries.extend(entry)
        else:
            self.posted_entries.append(entry)

    def post_app_msg(self, app_msg, reset_parser=True):
        self.app_messages.append(app_msg)


@pytest.fixture
def parser():
    return ABITestParser()


@pytest.mark.parametrize("event_key, line, expected_data", [
    ("Abstellen", "22.04.2015;09:22:00;Abstellen;Lager  EG+OG;;;", {"meldungsart": "Abstellen", "meldungskennung": "Lager  EG+OG"}),
    ("Extern Alarm Einbruch", "08.06.2013;18:08:44;Extern Alarm Einbruch;Holzland Leyendecker;;;", {"meldungsart": "Extern Alarm Einbruch"}),
    ("Extern Alarm Sabotage", "22.04.2015;09:22:00;Extern Alarm Sabotage;Car hifi Einbau;;;", {"meldungsart": "Extern Alarm Sabotage"}),
    ("Extern Alarm Überfall", "23.04.2015;11:18:00;Extern Alarm Überfall;Büro;;;", {"meldungsart": "Extern Alarm Überfall"}),
    ("Extern Scharf", "21.04.2015;20:35:00;Extern Scharf;Lager  EG+OG;;;", {"meldungsart": "Extern Scharf"}),
    ("Gehtest Aus", "23.04.2015;11:18:00;Gehtest Aus;Büro;;;", {"meldungsart": "Gehtest Aus"}),
    ("Gehtest Ein", "23.04.2015;12:59:00;Gehtest Ein;Verkauf/Lager;;;", {"meldungsart": "Gehtest Ein"}),
    ("Ident-Nr 1", "17.06.2013;09:14:39;Ident-Nr 1;P-BUS ID Bedienteil BC80-85, Eingabe Ident;BDT Adr.1 Bedient.BC80-85 1;;", {"meldungsart": "Ident-Nr 1"}),
    ("IMT", "22.04.2015;09:06:00;IMT 8 Info.Träger(IMT) 8;P-BUS ID Bedienteil BC600-650, Eingabe Ident;BDT Adr.3 BC600/700 Adr: 3;;", {"meldungsart": "IMT", "imt-nr": "8", "besitzer": "Info.Träger(IMT) 8"}),
    ("Meldelinie Ein", "22.04.2015;09:22:00;Meldelinie Ein;Übertragungsgerät Meldung;Meldelinie 15;;", {"meldungsart": "Meldelinie Ein", "meldungsnummer": "Meldelinie 15"}),
    ("Meldergruppe Aus", "01.01.2001;02:23:42;Meldergruppe Aus;Meldergruppe 6;;Medicum Schweich;", {"meldungsart": "Meldergruppe Aus"}),
    ("Meldergruppe Auslösung", "17.06.2013;09:01:59;Meldergruppe Auslösung;Störung Brandmelde;;Holzland Leyendecker;", {"meldungsart": "Meldergruppe Auslösung"}),
    ("Meldergruppe Ein", "07.08.2014;09:46:00;Meldergruppe Ein;Lichtschranke 4;;Verkauf/Lager;", {"meldungsart": "Meldergruppe Ein"}),
    ("Meldergruppe Nicht Bereit", "17.06.2013;09:17:18;Meldergruppe Nicht Bereit;Tore Gelände;;Holzland Leyendecker;", {"meldungsart": "Meldergruppe Nicht Bereit"}),
    ("Meldergruppe Offen", "17.06.2013;09:01:59;Meldergruppe Offen;Störung Brandmelde;;Holzland Leyendecker;", {"meldungsart": "Meldergruppe Offen"}),
    ("Meldergruppe Ruhe", "17.06.2013;09:03:51;Meldergruppe Ruhe;Störung Brandmelde;;Holzland Leyendecker;", {"meldungsart": "Meldergruppe Ruhe"}),
    ("Meldergruppe Rückstellung", "17.06.2013;09:14:42;Meldergruppe Rückstellung;Sabo Schlüsseltresor;;Holzland Leyendecker;", {"meldungsart": "Meldergruppe Rückstellung"}),
    ("Meldergruppe Sabotage Auslösung", "17.06.2013;09:01:59;Meldergruppe Sabotage Auslösung;Sabo Schlüsseltresor;;Holzland Leyendecker;", {"meldungsart": "Meldergruppe Sabotage Auslösung"}),
    ("Meldergruppe Service Auslösung", "03.06.2013;10:48:00;Meldergruppe Service Auslösung;BWM 66 Chefbüro 1.OG;;Fa.Schenker Terminal;", {"meldungsart": "Meldergruppe Service Auslösung"}),
    ("Negativquittung Ein", "18.04.2015;20:29:00;Negativquittung Ein;Übertragungsgerät Status;;;", {"meldungsart": "Negativquittung Ein"}),
    ("Neustart", "01.01.2001;03:43:22;Neustart;System;Power On, Reset Taste;;", {"meldungsart": "Neustart"}),
    ("Parameter Geändert", "24.05.2013;13:35:01;Parameter Geändert;System;;;", {"meldungsart": "Parameter Geändert"}),
    ("Parametrierung Aus", "23.04.2015;10:34:00;Parametrierung Aus;Übertragungsgerät Status;;;", {"meldungsart": "Parametrierung Aus"}),
    ("Parametrierung Ein", "23.04.2015;10:32:00;Parametrierung Ein;Übertragungsgerät Status;;;", {"meldungsart": "Parametrierung Ein"}),
    ("Revision Beginn", "23.04.2015;12:59:00;Revision Beginn;Revision;Meldergruppen;Verkauf/Lager;", {"meldungsart": "Revision Beginn"}),
    ("Revision Ende", "23.04.2015;14:20:00;Revision Ende;Revision;Sicherungsbereich;Verkauf/Lager;", {"meldungsart": "Revision Ende"}),
    ("Routinemeldung Ein", "22.04.2015;03:33:00;Routinemeldung Ein;Übertragungsgerät Meldung;;;", {"meldungsart": "Routinemeldung Ein"}),
    ("Rückstellen exklusiv", "22.04.2015;09:21:00;Rückstellen (exklusive nicht rückstellbarer Meldungen );Lager  EG+OG;;;", {"meldungsart": "Rückstellen (exklusive nicht rückstellbarer Meldungen )"}),
    ("Rückstellen inklusiv", "03.06.2013;10:48:00;Rückstellen (inklusive nicht rückstellbarer Meldungen );Fa.Schenker Terminal;;;", {"meldungsart": "Rückstellen (inklusive nicht rückstellbarer Meldungen )"}),
    ("Sabotage Auslösung", "22.04.2015;09:22:00;Sabotage Auslösung;Zentrale Deckelkontakt;;Car hifi Einbau;", {"meldungsart": "Sabotage Auslösung"}),
    ("Sabotage Offen", "22.04.2015;09:22:00;Sabotage Offen;Zentrale Deckelkontakt;;Car hifi Einbau;", {"meldungsart": "Sabotage Offen"}),
    ("Sabotage Ruhe", "02.07.2013;08:49:00;Sabotage Ruhe;Zentrale Deckelkontakt;;Jagdhaus Fam. Herres;", {"meldungsart": "Sabotage Ruhe"}),
    ("Sabotage Rückstellung", "02.07.2013;08:49:00;Sabotage Rückstellung;Zentrale Deckelkontakt;;Jagdhaus Fam. Herres;", {"meldungsart": "Sabotage Rückstellung"}),
    ("Schaltfunktion Aus", "22.04.2015;08:00:00;Schaltfunktion Aus;Schaltfunktion Zeit;Schaltfunktion 2;Lager  EG+OG;", {"meldungsart": "Schaltfunktion Aus"}),
    ("Schaltfunktion Ein", "22.04.2015;08:00:00;Schaltfunktion Ein;Schaltfunktion Zeit;Schaltfunktion 2;Lager  EG+OG;", {"meldungsart": "Schaltfunktion Ein"}),
    ("Schaltversuch", "14.04.2015;20:30:00;Schaltversuch;Lager  EG+OG;;;", {"meldungsart": "Schaltversuch"}),
    ("Schaltzeit", "22.04.2015;08:00:00;Schaltzeit;Schaltuhr;Schaltzeit 2;Lager  EG+OG;", {"meldungsart": "Schaltzeit"}),
    ("Service Beginn", "17.06.2013;10:55:09;Service Beginn;System;Über Kommschnittstelle;;", {"meldungsart": "Service Beginn"}),
    ("Service Ende", "17.06.2013;11:04:46;Service Ende;System;Über Kommschnittstelle;;", {"meldungsart": "Service Ende"}),
    ("Sicherungsbereich Nicht Bereit", "06.08.2014;17:10:00;Sicherungsbereich Nicht Bereit;Verkauf/Lager;;;", {"meldungsart": "Sicherungsbereich Nicht Bereit"}),
    ("Störung Aus", "23.04.2015;10:34:00;Störung Aus;Übertragungsgerät Status;;;", {"meldungsart": "Störung Aus"}),
    ("Störung Auslösung", "02.07.2013;08:50:00;Störung Auslösung;Netzspannung;;Jagdhaus Fam. Herres;", {"meldungsart": "Störung Auslösung"}),
    ("Störung Ein", "23.04.2015;10:32:00;Störung Ein;Übertragungsgerät Status;;;", {"meldungsart": "Störung Ein"}),
    ("Störung Rückstellung", "02.07.2013;08:52:00;Störung Rückstellung;Netzspannung;;Jagdhaus Fam. Herres;", {"meldungsart": "Störung Rückstellung"}),
    ("Tageswechsel", "22.04.2015;00:00:00;Tageswechsel;System;;;", {"meldungsart": "Tageswechsel"}),
    ("Transponder ungültig", "01.01.2001;01:48:14;Transponder ungültig;P-BUS ID Bedienteil BC600-650, Eingabe Ident;BDT Adr.1 Leser Außen;;", {"meldungsart": "Transponder ungültig"}),
    ("Uhr gestellt", "24.05.2013;13:29:18;Uhr gestellt;System;neue Zeit;;", {"meldungsart": "Uhr gestellt"}),
    ("Unscharf", "22.04.2015;09:06:00;Unscharf;Lager  EG+OG;;;", {"meldungsart": "Unscharf"}),
])
def test_abi_event_parsing_from_real_data(parser, event_key, line, expected_data):
    header = "Datum;Zeit;Meldungsart;Meldungskennung;Meldungsnummer;Sicherungsbereich;"

    parser.parse_list([header, line])

    assert len(parser.posted_entries) == 1, f"No entry posted for {event_key}"
    entry = parser.posted_entries[0]
    assert entry["datum"] == line.split(";", 1)[0]
    assert entry["zeit"] == line.split(";", 2)[1]
    for key, value in expected_data.items():
        assert entry.get(key) == value


def test_abi_ignores_kein_ereignis_rows(parser):
    header = "Datum;Zeit;Meldungsart;Meldungskennung;Meldungsnummer;Sicherungsbereich;"
    line = "  .  .    ;        ;;Kein Ereignis;;;"

    parser.parse_list([header, line])

    assert parser.posted_entries == []


def test_abi_notifies_for_missing_realdata_event():
    parser = ABIQueueTestParser()
    header = "Datum;Zeit;Meldungsart;Meldungskennung;Meldungsnummer;Sicherungsbereich;"
    line = "22.04.2015;09:22:00;Meldelinie Aus;Übertragungsgerät Meldung;Meldelinie 15;;"

    parser.parse_list([header, line])

    assert len(parser.posted_entries) == 1
    assert len(parser.app_messages) == 1
    assert "Ungetestetes Ereignis 'Meldelinie Aus'" in parser.app_messages[0]
    assert "Meldelinie Aus" in parser.app_messages[0]