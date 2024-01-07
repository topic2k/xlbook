# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import xml.etree.ElementTree as ElementTree

from ..base import ParserBase
from ... import logger


ElementType = {
    # Netz
    # Indikator
    # Löschbereich
    '0': u'Meldergruppe',
    '1': u'Eingang',
    '2': u'Steuerung',
    '3': u'Extern',
    '4': u'Drucker',
    '5': u'Bedienfeld',
    '6': u'Batterie',
    '7': u'Netz',
    '8': u'Modul aktiv',
    '9': u'Modul passiv',
    '10': u'Verzögerungsebene',
    '11': u'Feuerwehrbedienfeld',
    '12': u'Teilzentrale',
    '13': u'Erkunden',
    '14': u'Indikator',
    '15': u'Leitung',
    '16': u'Leitsystem',
    '17': u'Ring',
    '18': u'RemoteAccess',
    '19': u'Wartung',
    '20': u'Löschbereich',
    '21': u'Hauptzentrale',
    '22': u'Unterzentrale',
    '23': u'Netzwerk',
    '24': u'Überw. Steuerung',
    '25': u'Externer Drucker',
    '26': u'Alarmierungsbereich',
    '27': u'Fremdsystem',
    '255': u'Alle',
}

stat_SubType = {
    '0': {
        '0': u'allgemein',
        '1': u'automatischer Melder',
        '2': u'Handfeuermelder',
        '3': u'Sprinkler-Gruppe',
        '4': u'CO2-Löschbereich',
        '5': u'Inergen-Löschbereich',
        '6': u'Zwischendecke',
        '7': u'Doppelboden',
        '8': u'Funkmelder',
        '9': u'manuelle Auslösung Löschbereich',
        '10': u'automatische Auslösung Löschbereich',
    },
    '1': {
        '0': u'allgemein',
        '1': u'Löschanlage',
    },
    '2': {
        '0': u'allgemein',
        '1': u'Löschanlage',
        '2': u'Hauptsirene',
        '3': u'Nebensirene',
        '4': u'Hauptmelder',
        '5': u'Rauchentlüftung',
        '6': u'Brandfallsteuerung',
    },
    '3': {
        '0': u'allgemein',
    },
    '4': {
        '0': u'allgemein',
        '1': u'intern',
        '2': u'extern',
    },
    '5': {
       '0': u'allgemein',
    },
    '6': {
       '0': u'allgemein',
    },
    '7': {
        '0': u'allgemein',
    },
    '8': {
        '0': u'allgemein',
    },
    '9': {
        '0': u'allgemein',
    },
    '10': {
        '0': u'allgemein',
    },
    '11': {
        '0': u'allgemein',
    },
    '12': {
        '0': u'allgemein',
    },
    '13': {
        '0': u'allgemein',
    },
    '14': {
        '0': u'allgemein',
    },
    '15': {
        '0': u'allgemein',
        '1': u'Maxima',
        '2': u'ELS',
    },
    '16': {
        '0': u'allgemein',
        '1': u'Maxima',
        '2': u'ELS',
    },
    '17': {
        '0': u'allgemein',
    },
    '18': {
        '0': u'allgemein',
    },
    '19': {
        '0': u'allgemein',
    },
    '20': {
        '0': u'allgemein',
    },
    '21': {
        '0': u'allgemein',
    },
    '22': {
        '0': u'allgemein',
    },
    '23': {
        '0': u'allgemein',
    },
    '26': {
        '1': u'Akustik'
    },
}

stat_FunctionType = {
    '0': u'Element selbst',
    '1': u'Bereichsfilter',
    '2': u'Meldungsfilter',
    '3': u'Bedienung',
    '4': u'Interne Akustik',
    '5': u'Automatik',
    '6': u'Rückmeldung',
    '7': u'Lokale Bedienbarkeit',
    '8': u'Konfiguration',
    '10': u'Revisionsbetrieb',
    '11': u'Test',
    '12': u'Alarmverarbeitung',
    '13': u'Versorgung',
}

stat_State = {  # ACHTUNG: auch Events erweitern !!!
    '0': u'Ruhe',
    '1': u'Alarm',
    '2': u'Revisionsalarm',
    '3': u'Störung',
    '5': u'Abschaltung',
    '4': u'Revisionsstörung',
    '7': u'Revision',
    '8': u'Ansteuerung',
    '9': u'Rücksetzung',
    '10': u'Harter Alarm',
    '11': u'Verschmutzung',
    '12': u'Frei ...',
    '13': u'Aktiv',
    '14': u'Revisionsaktiv',
    '15': u'Warnung',
    '16': u'Erkundung',
    '17': u'Abgelaufen',
    '18': u'Revisionsansteuerung',
    '19': u'Papiervorschub',
    '20': u"Stiller Alarm",
    '21': u'Voransteuerung',
    '22': u'Auslösung',
    '23': u'Voraktiv',
    '24': u'Revisionsvoraktiv',
    '25': u'Batterie schwach',
}

stat_SubState = {
    '0': {
        '0': u'allgemein',
    },
    '1': {
        '0': u'allgemein',
        '1': u'simulierter Alarm',
        '2': u'Rauchalarm',
        '3': u'Temperatur',
        '4': u'Sabotage',
        '5': u'Überprüfung',
        '6': u'Bestätigung',
    },
    '2': {
        '0': u'allgemein',
        '2': u'Rauch',
        '3': u'Temperatur',
        '4': u'Sabotage',
    },
    '3': {
        '0': u'allgemein',
        '1': u'echter Kurzschluß',  # "Kurzschluss"
        '2': u'echter Drahtbruch',  # "Drahtbruch"
        '3': u'simulierte Störung',  # "simuliert"
        '4': u'Extern',  # "keine Rueckmeldung"
        '5': u'Überlast',
        '6': u'nicht vorhanden',
        '7': u'Erdschluß',
        '8': u'Schalter 2 defekt',
        '9': u'Ausbaufehler',
        '10': u'Hochlauf',
        '11': u'Verbindungsstörung',
        '12': u'Adressen-Zuordnungsfehler',
    },
    '4': {
        '0': u'allgemein',
        '1': u'Kurzschluß',
        '2': u'Drahtbruch',
        '5': u'Überlast',
        '6': u'nicht vorhanden',
        '7': u'Erdschluß',
        '8': u'Schalter 2 defekt',
        '9': u'Ring-Ausbaufehler',
        '10': u'Ring-Hochlauf',
        '12': u'Adressen-Zuordnungsfehler',
    },
    '5': {
        '0': u'allgemein',
        '1': u'Schlüsselschalter',
        '2': u'automatische',
        '3': u'Feuerwehrbedienfeld',
        '4': u'Notbetrieb',
    },
    '6': {
        '0': u'allgemein',
    },
    '7': {
        '0': u'allgemein',
    },
    '8': {
        '0': u'allgemein',
        '1': u'automatisch',
        '2': u'extern',
        '3': u'Feuerwehrbedienfeld',
        '4': u'unbestätigt',
        '5': u'allgemein, bestätig',
        '6': u'automatisch, bestätigt',
    },
    '9': {
        '0': u'allgemein',
        '1': u'Feuerwehrbedienfeld',
    },
    '10': {
        '0': u'allgemein',
    },
    '11': {
        '0': u'allgemein',
    },
    '12': {
        '0': u'allgemein',
        '1': u'Ebene 2',
        '2': u'Ebene 3',
        '3': u'Ebene 4',
        '4': u'Ebene 5',
        '5': u'Ebene 6',
        '6': u'Ebene 7',
        '7': u'Ebene 8',
    },
    '13': {
        '0': u'allgemein',
        '1': u'simuliert',
        '2': u'automatisch',
    },
    '14': {
        '0': u'allgemein',
    },
    '15': {
        '0': u'allgemein',
    },
    '16': {
        '0': u'allgemein',
    },
    '17': {
        '0': u'allgemein',
        '1': u'Extern',
    },
    '18': {
        '0': u'allgemein',
        '1': u'automatisch',
        '2': u'extern',
    },
    '19': {
        '0': u'allgemein',
    },
    '20': {
        '0': u'allgemein',
        '1': u'simuliert',
        '2': u'Rauch',
        '3': u'Temperatur',
        '4': u'Sabotage',
    },
    '21': {
        '0': u'allgemein',
    },
    '22': {
        '0': u'allgemein',
        '1': u'extern',
    },
    '23': {
        '0': u'allgemein',
        '1': u'simuliert',
    },
    '24': {
        '0': u'allgemein',
    },
    '25': {
        '0': u'allgemein',
    },
}

modul_info2 = {
    0: u'Ausfall der passiven Systemhälfte',
    1: u'Ausfall des Teilnehemers',
    2: u'Falscher Teilnehmer',
    3: u'Der Teilnehmer ist nicht vorhanden',
    4: u'Der Teilnehmer ist nicht projektiert',
    7: u'Kurzschluss der FBP-Schnittstelle',
    8: u'Spannungsversorgung der Systemhälfte A ausgefallen',
    9: u'Spannungsversorgung der Systemhälfte B ausgefallen',
    16: u'Elektronischer Servicestift: Steuerungen vollständig gesichert.',
    24: u'B5-PSU: Sicherungen F1 bis F5 NOK',
    255: u'',
}

cmd_Command = {  # ACHTUNG: auch Events erweitern !!!
    '0': u'Abschalten',
    '1': u'Einschalten',
    '2': u'Setzen',
    '3': u'Rücksetzen',
    '4': u'Selektiv/Anlage rücksetzen',  # "Alarm rücksetzen"
    '5': u'Akustik rücksetzen',
    '6': u'Verschmutzung rücksetzen',
    '7': u'auf Revision schalten',
    '8': u'prüfen',  # "Testen"
    '9': u'Alarm simulieren',
    '10': u'Störung simulieren',
    '11': u'Abschalten intern',
    '12': u'Aktivlage simulieren',
    '13': u'Reaktivieren',
    '14': u'Akusitik reaktivieren',
    '15': u'Papiervorschub einschalten',
    '16': u'Papiervorschub ausschalten',
    '17': u'Initialisierung',
    '18': u'Seitenanfang einstellen',
    '19': u'Seitennummern rückstellen',
    '20': u'Meldungsnummer rückstellen',
    '21': u'auf Ebene 1 schalten',
    '22': u'auf Ebene 2 schalten',
    '23': u'auf Ebene 3 schalten',
    '24': u'auf Ebene 4 schalten',
    '25': u'Akustik abschalten',
    '26': u'Akustik einschalten',
    '27': u'Adresse übernehmen',
    '28': u'Hochlauf beenden',
    '29': u'Brandfallsteuerung abschalten',
    '30': u'Brandfallsteuerung einschalten',
    '31': u'Voraktivlage simulieren',
    '32': u'Überwachter Hochlauf AutoMode',
    '33': u'Überwachter Hochlauf SingleStep',
    '34': u'Abschalten Notbetrieb',
    '35': u'Einschalten Notbetrieb',
    '36': u'Setzen (Kritische Elemente)',
}

cmd_FunctionType = {
    '0': u'Element selbst',
    '1': u'Bereichsfilter',
    '2': u'Meldungsfilter',
    '3': u'Bedienung',
    '4': u'Interne Akustik',
    '5': u'Automatik',
    '6': u'Rückmeldung',
    '7': u'Lokale Bedienbarkeit',
    '8': u'Konfiguration',
    '10': u'Revisionsbetrieb',
    '11': u'Test',
    '12': u'Alarmverarbeitung',
    '13': u'Versorgung',
    }

internalState = {
    '0': u'',
    '1': u'',
    }


def parse_element_state(log):
    evententry = {'LogNr': log.attrib['MessageNumber']}

    etyp = log.attrib['ElementType']
    styp = log.attrib['SubType']
    ftyp = log.attrib['FunctionType']
    enr = int(log.attrib['ElementNumber'])
    ign = int(log.attrib['IndicatorGroupNumber'])
    stat = log.attrib['State']
    substat = log.attrib['SubState']

    try:
        evententry['Element'] = ElementType[etyp]
    except KeyError:
        evententry['Element'] = u'ATLogger: unbekannter ElementType %s' % etyp
        print(u'%s >>> %s' % (evententry['Element'], repr(log.attrib)))

    if styp != '0' and ftyp != '0':
        try:
            evententry['Elementinfo'] = u'%s\%s' % (stat_SubType[etyp][styp], stat_FunctionType[ftyp])
        except KeyError:
            evententry['Elementinfo'] = u'ATLogger: unbekannte Kombi: logNr %s ' \
                        'etyp %s styp %s ftyp %s' % (evententry['LogNr'], etyp, styp, ftyp)
            print(u'%s >>> %s' % (evententry['Elementinfo'], repr(log.attrib)))
    elif styp != '0':
        try:
            evententry['Elementinfo'] = stat_SubType[etyp][styp]
        except KeyError:
            evententry['Elementinfo'] = u'ATLogger: unbekannter SubType %s' % styp
            print(u'%s >>> %s' % (evententry['Elementinfo'], repr(log.attrib)))
    elif ftyp != '0':
        try:
            evententry['Elementinfo'] = stat_FunctionType[ftyp]
        except KeyError:
            evententry['Elementinfo'] = u'ATLogger: unbekannter FunctionType %s' % ftyp
            print(u'%s >>> %s' % (evententry['Elementinfo'], repr(log.attrib)))
    # else:
    #     evententry['Elementinfo'] = u'Fehler?'

    evententry['Nummer'] = str(enr+1)
    evententry['MG'] = evententry['Nummer']
    if ign != 255:

        # Bei einigen ElementTypen Meldernummer um eins erhöhen
        # if etyp in ['0', '5', '8', '9', '18']:
        #     em = ign
        # else:
        #     em = ign+1
        evententry['EM'] = str(ign if etyp in ['0', '5', '8', '9', '18'] else ign+1)
        evententry['Nummer'] += u'/%s' % evententry['EM']
    else:
        evententry['EM'] = u'255'

    try:
        evententry['Zustand'] = stat_State[stat]
    except KeyError:
        evententry['Zustand'] = u'ATLogger: unbekannter State %s' % stat
        print(u'%s >>> %s' % (evententry['Zustand'], repr(log.attrib)))
    if log.attrib['Addinfo'] in ['1', '5', '129']:
        evententry['Zustand'] += u' Ende'
    if stat in stat_SubState and substat != '0':
        try:
            evententry['Statusinfo'] = stat_SubState[stat][substat]
        except KeyError:
            evententry['Statusinfo'] = u'ATLogger: unbekannter SubState %s' % substat
            print(u'%s >>> %s' % (evententry['Statusinfo'], repr(log.attrib)))

    if etyp in ['8', '9']:
        tz = enr / 256
        slots = enr % 256
        slot = enr - tz * 256
        sub_tn = ':'
        if slot < 32:
            slot_nr = u'1'
        elif slot < 64:
            slot_nr = u'2'
        elif slot < 96:
            slot_nr = u'3'
        elif slot < 128:
            slot_nr = u'4'
        elif slot < 160:
            slot_nr = u'5'
        elif slot < 192:
            slot_nr = u'6'
        elif slot < 208:
            slot_nr = u'7'
        elif slot < 224:
            slot_nr = u'8'
        else:
            slot_nr = u'9'
            sub = slots % 224
            sub_tn = u', Sub TN %d:' % sub

        try:
            info2 = modul_info2[ign]
        except KeyError:
            info2 = u'<ATL: unbekannte Info>'
        evententry['Bemerkung'] = u'TZ %d, Slot %s%s %s' % (tz+1, slot_nr, sub_tn, info2)

    evententry['Datum'] = evententry['Uhrzeit'] = log.attrib['TimeAndDate']  # dt

    return evententry


def parse_command(log):
    evententry = {'LogNr': log.attrib['MessageNumber']}

    etyp = log.attrib['ElementType']
    ftyp = log.attrib['FunctionType']
    nr_start = int(log.attrib['ElementNumberStart'])
    nr_end = int(log.attrib['ElementNumberEnd'])
    cmd = log.attrib['Command']

    try:
        evententry['Element'] = ElementType[etyp]
    except KeyError:
        evententry['Element'] = u'ATLogger: unbekannter ElementType %s' % etyp
        print(u'%s >>> %s' % (evententry['Element'], repr(log.attrib)))

    if nr_start < 65534:
        nr_start += 1
        if log.attrib['RangeInfo'] == '1':
            evententry['Nummer'] = u'%d-%d' % (nr_start, nr_end+1)
        elif nr_end == 256:
            evententry['Nummer'] = u'%d/1-0' % nr_start
        elif nr_end == 512:
            evententry['Nummer'] = u'%d/2-0' % nr_start
        elif nr_end == 768:
            evententry['Nummer'] = u'%d/3-0' % nr_start
        elif nr_end == 1024:
            evententry['Nummer'] = u'%d/4-0' % nr_start
        elif nr_end == 1280:
            evententry['Nummer'] = u'%d/5-0' % nr_start
        elif nr_end == 1536:
            evententry['Nummer'] = u'%d/6-0' % nr_start
        else:
            evententry['Nummer'] = str(nr_start)
        evententry['MG'] = evententry['Nummer']

    if etyp == '0' and ftyp == '0':
        evententry['Elementinfo'] = u'automatischer Melder'
    elif etyp == '2' and nr_start == 0:
        evententry['Elementinfo'] = u'Hauptmelder'
    elif etyp == '26' and nr_start == 0:
        evententry['Elementinfo'] = u'Akustik'
    elif etyp in ['5', '11']:
        evententry['Elementinfo'] = cmd_FunctionType[ftyp]

    try:
        evententry['Zustand'] = cmd_Command[cmd]
    except KeyError:
        evententry['Zustand'] = u'ATLogger: unbekanntes Command %s' % cmd
        print(u'%s >>> %s' % (evententry['Zustand'], repr(log.attrib)))

    evententry['Datum'] = evententry['Uhrzeit'] = log.attrib['TimeAndDate']  # dt

    try:
        tx = ElementType[log.attrib['ElementTypeTransmitter']]
    except KeyError:
        tx = u'ATLogger: unbekannter ElementTypeTransmitter %s' % log.attrib['ElementTypeTransmitter']
        print(u'%s >>> %s' % (tx, repr(log.attrib)))
    nr = int(log.attrib['ElementNumberTransmitter']) + 1
    usr = log.attrib['User']
    if usr:
        evententry['Bemerkung'] = u'%s %d, Benutzer: %s' % (tx, nr, usr)
    elif nr < 65535:
        evententry['Bemerkung'] = u'%s %d' % (tx, nr)
    else:
        evententry['Bemerkung'] = u'%s' % tx

    return evententry


def parse_internal_state(log):
    evententry = {'LogNr': log.attrib['MessageNumber']}

    stat = log.attrib['InternalState']
    try:
        evententry['Zustand'] = internalState[stat]
    except KeyError:
        evententry['Zustand'] = u'ATLogger: unbekannter InternalState %s' % stat
        print(u'%s >>> %s' % (evententry['Zustand'], repr(log.attrib)))

    evententry['Datum'] = evententry['Uhrzeit'] = log.attrib['TimeAndDate']  # dt

    return evententry


class Parser(ParserBase):
    def parse_list(self, eventlist):
        tree = ElementTree.fromstringlist(eventlist)
        events = []
        for item in tree.iter():
            if item.tag.lower() == 'eventbuffercontentlist':
                continue
            typ = item.attrib['EntryInformationType']
            if typ == '1':
                entry = parse_internal_state(item)
            elif typ == '2':
                entry = parse_element_state(item)
            elif typ == '3':
                entry = parse_command(item)
            else:
                logger.debug(u'ATLogger: unknown EntryInformationType %s' % typ)
                print(
                    u'ATLogger: unknown EntryInformationType %s >>>\n>>>%s\n>>>%s' % (typ, repr(item), repr(item.attrib)))
                continue

            if entry:
                entry['Event'] = entry.pop('Zustand')
                events.append(entry)
        if events:
            events.reverse()
            self.post_new_entry(events)
