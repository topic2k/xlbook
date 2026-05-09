# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import multiprocessing
import os
import xml.etree.ElementTree as ElementTree
from concurrent.futures import ProcessPoolExecutor

from ..base import ParserBase
from ... import logger


PARALLEL_PARSE_THRESHOLD = 2000
PARALLEL_CHUNK_SIZE = 1000
PARALLEL_MAX_WORKERS_CAP = 16


def _get_parallel_worker_count(chunk_count=None):
    cpu_count = os.process_cpu_count() or os.cpu_count() or 1
    if cpu_count <= 2:
        return 1

    worker_count = min(cpu_count - 1, PARALLEL_MAX_WORKERS_CAP)
    if chunk_count is not None:
        worker_count = min(worker_count, chunk_count)
    return max(1, worker_count)


ElementType = {
    # Netz
    # Indikator
    # Löschbereich
    '0': 'Meldergruppe',
    '1': 'Eingang',
    '2': 'Steuerung',
    '3': 'Extern',
    '4': 'Drucker',
    '5': 'Bedienfeld',
    '6': 'Batterie',
    '7': 'Netz',
    '8': 'Modul aktiv',
    '9': 'Modul passiv',
    '10': 'Verzögerungsebene',
    '11': 'Feuerwehrbedienfeld',
    '12': 'Teilzentrale',
    '13': 'Erkunden',
    '14': 'Indikator',
    '15': 'Leitung',
    '16': 'Leitsystem',
    '17': 'Ring',
    '18': 'RemoteAccess',
    '19': 'Wartung',
    '20': 'Löschbereich',
    '21': 'Hauptzentrale',
    '22': 'Unterzentrale',
    '23': 'Netzwerk',
    '24': 'Überw. Steuerung',
    '25': 'Externer Drucker',
    '26': 'Alarmierungsbereich',
    '27': 'Fremdsystem',
    '255': 'Alle',
}

stat_SubType = {
    '0': {
        '0': 'allgemein',
        '1': 'automatischer Melder',
        '2': 'Handfeuermelder',
        '3': 'Sprinkler-Gruppe',
        '4': 'CO2-Löschbereich',
        '5': 'Inergen-Löschbereich',
        '6': 'Zwischendecke',
        '7': 'Doppelboden',
        '8': 'Funkmelder',
        '9': 'manuelle Auslösung Löschbereich',
        '10': 'automatische Auslösung Löschbereich',
    },
    '1': {
        '0': 'allgemein',
        '1': 'Löschanlage',
    },
    '2': {
        '0': 'allgemein',
        '1': 'Löschanlage',
        '2': 'Hauptsirene',
        '3': 'Nebensirene',
        '4': 'Hauptmelder',
        '5': 'Rauchentlüftung',
        '6': 'Brandfallsteuerung',
    },
    '3': {
        '0': 'allgemein',
    },
    '4': {
        '0': 'allgemein',
        '1': 'intern',
        '2': 'extern',
    },
    '5': {
       '0': 'allgemein',
    },
    '6': {
       '0': 'allgemein',
    },
    '7': {
        '0': 'allgemein',
    },
    '8': {
        '0': 'allgemein',
    },
    '9': {
        '0': 'allgemein',
    },
    '10': {
        '0': 'allgemein',
    },
    '11': {
        '0': 'allgemein',
    },
    '12': {
        '0': 'allgemein',
    },
    '13': {
        '0': 'allgemein',
    },
    '14': {
        '0': 'allgemein',
    },
    '15': {
        '0': 'allgemein',
        '1': 'Maxima',
        '2': 'ELS',
    },
    '16': {
        '0': 'allgemein',
        '1': 'Maxima',
        '2': 'ELS',
    },
    '17': {
        '0': 'allgemein',
    },
    '18': {
        '0': 'allgemein',
    },
    '19': {
        '0': 'allgemein',
    },
    '20': {
        '0': 'allgemein',
    },
    '21': {
        '0': 'allgemein',
    },
    '22': {
        '0': 'allgemein',
    },
    '23': {
        '0': 'allgemein',
    },
    '26': {
        '1': 'Akustik'
    },
}

stat_FunctionType = {
    '0': 'Element selbst',
    '1': 'Bereichsfilter',
    '2': 'Meldungsfilter',
    '3': 'Bedienung',
    '4': 'Interne Akustik',
    '5': 'Automatik',
    '6': 'Rückmeldung',
    '7': 'Lokale Bedienbarkeit',
    '8': 'Konfiguration',
    '10': 'Revisionsbetrieb',
    '11': 'Test',
    '12': 'Alarmverarbeitung',
    '13': 'Versorgung',
}

stat_State = {  # ACHTUNG: auch Events erweitern !!!
    '0': 'Ruhe',
    '1': 'Alarm',
    '2': 'Revisionsalarm',
    '3': 'Störung',
    '5': 'Abschaltung',
    '4': 'Revisionsstörung',
    '7': 'Revision',
    '8': 'Ansteuerung',
    '9': 'Rücksetzung',
    '10': 'Harter Alarm',
    '11': 'Verschmutzung',
    '12': 'Frei ...',
    '13': 'Aktiv',
    '14': 'Revisionsaktiv',
    '15': 'Warnung',
    '16': 'Erkundung',
    '17': 'Abgelaufen',
    '18': 'Revisionsansteuerung',
    '19': 'Papiervorschub',
    '20': u"Stiller Alarm",
    '21': 'Voransteuerung',
    '22': 'Auslösung',
    '23': 'Voraktiv',
    '24': 'Revisionsvoraktiv',
    '25': 'Batterie schwach',
}

stat_SubState = {
    '0': {
        '0': 'allgemein',
    },
    '1': {
        '0': 'allgemein',
        '1': 'simulierter Alarm',
        '2': 'Rauchalarm',
        '3': 'Temperatur',
        '4': 'Sabotage',
        '5': 'Überprüfung',
        '6': 'Bestätigung',
    },
    '2': {
        '0': 'allgemein',
        '2': 'Rauch',
        '3': 'Temperatur',
        '4': 'Sabotage',
    },
    '3': {
        '0': 'allgemein',
        '1': 'echter Kurzschluß',  # "Kurzschluss"
        '2': 'echter Drahtbruch',  # "Drahtbruch"
        '3': 'simulierte Störung',  # "simuliert"
        '4': 'Extern',  # "keine Rueckmeldung"
        '5': 'Überlast',
        '6': 'nicht vorhanden',
        '7': 'Erdschluß',
        '8': 'Schalter 2 defekt',
        '9': 'Ausbaufehler',
        '10': 'Hochlauf',
        '11': 'Verbindungsstörung',
        '12': 'Adressen-Zuordnungsfehler',
    },
    '4': {
        '0': 'allgemein',
        '1': 'Kurzschluß',
        '2': 'Drahtbruch',
        '5': 'Überlast',
        '6': 'nicht vorhanden',
        '7': 'Erdschluß',
        '8': 'Schalter 2 defekt',
        '9': 'Ring-Ausbaufehler',
        '10': 'Ring-Hochlauf',
        '12': 'Adressen-Zuordnungsfehler',
    },
    '5': {
        '0': 'allgemein',
        '1': 'Schlüsselschalter',
        '2': 'automatische',
        '3': 'Feuerwehrbedienfeld',
        '4': 'Notbetrieb',
    },
    '6': {
        '0': 'allgemein',
    },
    '7': {
        '0': 'allgemein',
    },
    '8': {
        '0': 'allgemein',
        '1': 'automatisch',
        '2': 'extern',
        '3': 'Feuerwehrbedienfeld',
        '4': 'unbestätigt',
        '5': 'allgemein, bestätig',
        '6': 'automatisch, bestätigt',
    },
    '9': {
        '0': 'allgemein',
        '1': 'Feuerwehrbedienfeld',
    },
    '10': {
        '0': 'allgemein',
    },
    '11': {
        '0': 'allgemein',
    },
    '12': {
        '0': 'allgemein',
        '1': 'Ebene 2',
        '2': 'Ebene 3',
        '3': 'Ebene 4',
        '4': 'Ebene 5',
        '5': 'Ebene 6',
        '6': 'Ebene 7',
        '7': 'Ebene 8',
    },
    '13': {
        '0': 'allgemein',
        '1': 'simuliert',
        '2': 'automatisch',
    },
    '14': {
        '0': 'allgemein',
    },
    '15': {
        '0': 'allgemein',
    },
    '16': {
        '0': 'allgemein',
    },
    '17': {
        '0': 'allgemein',
        '1': 'Extern',
    },
    '18': {
        '0': 'allgemein',
        '1': 'automatisch',
        '2': 'extern',
    },
    '19': {
        '0': 'allgemein',
    },
    '20': {
        '0': 'allgemein',
        '1': 'simuliert',
        '2': 'Rauch',
        '3': 'Temperatur',
        '4': 'Sabotage',
    },
    '21': {
        '0': 'allgemein',
    },
    '22': {
        '0': 'allgemein',
        '1': 'extern',
    },
    '23': {
        '0': 'allgemein',
        '1': 'simuliert',
    },
    '24': {
        '0': 'allgemein',
    },
    '25': {
        '0': 'allgemein',
    },
}

modul_info2 = {
    0: 'Ausfall der passiven Systemhälfte',
    1: 'Ausfall des Teilnehemers',
    2: 'Falscher Teilnehmer',
    3: 'Der Teilnehmer ist nicht vorhanden',
    4: 'Der Teilnehmer ist nicht projektiert',
    7: 'Kurzschluss der FBP-Schnittstelle',
    8: 'Spannungsversorgung der Systemhälfte A ausgefallen',
    9: 'Spannungsversorgung der Systemhälfte B ausgefallen',
    16: 'Elektronischer Servicestift: Steuerungen vollständig gesichert.',
    24: 'B5-PSU: Sicherungen F1 bis F5 NOK',
    255: '',
}

cmd_Command = {  # ACHTUNG: auch Events erweitern !!!
    '0': 'Abschalten',
    '1': 'Einschalten',
    '2': 'Setzen',
    '3': 'Rücksetzen',
    '4': 'Selektiv/Anlage rücksetzen',  # "Alarm rücksetzen"
    '5': 'Akustik rücksetzen',
    '6': 'Verschmutzung rücksetzen',
    '7': 'auf Revision schalten',
    '8': 'prüfen',  # "Testen"
    '9': 'Alarm simulieren',
    '10': 'Störung simulieren',
    '11': 'Abschalten intern',
    '12': 'Aktivlage simulieren',
    '13': 'Reaktivieren',
    '14': 'Akusitik reaktivieren',
    '15': 'Papiervorschub einschalten',
    '16': 'Papiervorschub ausschalten',
    '17': 'Initialisierung',
    '18': 'Seitenanfang einstellen',
    '19': 'Seitennummern rückstellen',
    '20': 'Meldungsnummer rückstellen',
    '21': 'auf Ebene 1 schalten',
    '22': 'auf Ebene 2 schalten',
    '23': 'auf Ebene 3 schalten',
    '24': 'auf Ebene 4 schalten',
    '25': 'Akustik abschalten',
    '26': 'Akustik einschalten',
    '27': 'Adresse übernehmen',
    '28': 'Hochlauf beenden',
    '29': 'Brandfallsteuerung abschalten',
    '30': 'Brandfallsteuerung einschalten',
    '31': 'Voraktivlage simulieren',
    '32': 'Überwachter Hochlauf AutoMode',
    '33': 'Überwachter Hochlauf SingleStep',
    '34': 'Abschalten Notbetrieb',
    '35': 'Einschalten Notbetrieb',
    '36': 'Setzen (Kritische Elemente)',
}

cmd_FunctionType = {
    '0': 'Element selbst',
    '1': 'Bereichsfilter',
    '2': 'Meldungsfilter',
    '3': 'Bedienung',
    '4': 'Interne Akustik',
    '5': 'Automatik',
    '6': 'Rückmeldung',
    '7': 'Lokale Bedienbarkeit',
    '8': 'Konfiguration',
    '10': 'Revisionsbetrieb',
    '11': 'Test',
    '12': 'Alarmverarbeitung',
    '13': 'Versorgung',
    }

internalState = {
    '0': '',
    '1': '',
    }


def parse_element_state(log):
    evententry = {'lognr': log.attrib['MessageNumber']}

    etyp = log.attrib['ElementType']
    styp = log.attrib['SubType']
    ftyp = log.attrib['FunctionType']
    enr = int(log.attrib['ElementNumber'])
    ign = int(log.attrib['IndicatorGroupNumber'])
    stat = log.attrib['State']
    substat = log.attrib['SubState']

    try:
        evententry['element'] = ElementType[etyp]
    except KeyError:
        evententry['element'] = 'ATLogger: unbekannter ElementType %s' % etyp
        logger.warning('Hekatron b5evt: %s >>> %s' % (evententry['element'], repr(log.attrib)))

    if styp != '0' and ftyp != '0':
        try:
            evententry['elementinfo'] = fr"{stat_SubType[etyp][styp]}\{stat_FunctionType[ftyp]}"
        except KeyError:
            evententry['elementinfo'] = 'ATLogger: unbekannte Kombi: logNr %s ' \
                        'etyp %s styp %s ftyp %s' % (evententry['lognr'], etyp, styp, ftyp)
            logger.warning('Hekatron b5evt: %s >>> %s' % (evententry['elementinfo'], repr(log.attrib)))
    elif styp != '0':
        try:
            evententry['elementinfo'] = stat_SubType[etyp][styp]
        except KeyError:
            evententry['elementinfo'] = 'ATLogger: unbekannter SubType %s' % styp
            logger.warning('Hekatron b5evt: %s >>> %s' % (evententry['elementinfo'], repr(log.attrib)))
    elif ftyp != '0':
        try:
            evententry['elementinfo'] = stat_FunctionType[ftyp]
        except KeyError:
            evententry['elementinfo'] = 'ATLogger: unbekannter FunctionType %s' % ftyp
            logger.warning('Hekatron b5evt: %s >>> %s' % (evententry['elementinfo'], repr(log.attrib)))
    # else:
    #     evententry['Elementinfo'] = 'Fehler?'

    evententry['nummer'] = str(enr+1)
    evententry['event'] = evententry['nummer']
    if ign != 255:

        # Bei einigen ElementTypen Meldernummer um eins erhöhen
        # if etyp in ['0', '5', '8', '9', '18']:
        #     em = ign
        # else:
        #     em = ign+1
        evententry['event'] = str(ign if etyp in ['0', '5', '8', '9', '18'] else ign+1)
        evententry['nummer'] += '/%s' % evententry['event']
    else:
        evententry['event'] = '255'

    try:
        evententry['zustand'] = stat_State[stat]
    except KeyError:
        evententry['zustand'] = 'ATLogger: unbekannter State %s' % stat
        logger.warning('Hekatron b5evt: %s >>> %s' % (evententry['zustand'], repr(log.attrib)))
    if log.attrib['Addinfo'] in ['1', '5', '129']:
        evententry['zustand'] += ' Ende'
    if stat in stat_SubState and substat != '0':
        try:
            evententry['statusinfo'] = stat_SubState[stat][substat]
        except KeyError:
            evententry['statusinfo'] = 'ATLogger: unbekannter SubState %s' % substat
            logger.warning('Hekatron b5evt: %s >>> %s' % (evententry['statusinfo'], repr(log.attrib)))

    if etyp in ['8', '9']:
        tz = enr / 256
        slots = enr % 256
        slot = enr - tz * 256
        sub_tn = ':'
        if slot < 32:
            slot_nr = '1'
        elif slot < 64:
            slot_nr = '2'
        elif slot < 96:
            slot_nr = '3'
        elif slot < 128:
            slot_nr = '4'
        elif slot < 160:
            slot_nr = '5'
        elif slot < 192:
            slot_nr = '6'
        elif slot < 208:
            slot_nr = '7'
        elif slot < 224:
            slot_nr = '8'
        else:
            slot_nr = '9'
            sub = slots % 224
            sub_tn = ', Sub TN %d:' % sub

        try:
            info2 = modul_info2[ign]
        except KeyError:
            info2 = '<ATL: unbekannte Info>'
        evententry['bemerkung'] = 'TZ %d, Slot %s%s %s' % (tz+1, slot_nr, sub_tn, info2)

    evententry['datum'] = evententry['uhrzeit'] = log.attrib['TimeAndDate']  # dt

    return evententry


def parse_command(log):
    evententry = {'lognr': log.attrib['MessageNumber']}

    etyp = log.attrib['ElementType']
    ftyp = log.attrib['FunctionType']
    nr_start = int(log.attrib['ElementNumberStart'])
    nr_end = int(log.attrib['ElementNumberEnd'])
    cmd = log.attrib['Command']

    try:
        evententry['element'] = ElementType[etyp]
    except KeyError:
        evententry['element'] = 'ATLogger: unbekannter ElementType %s' % etyp
        logger.warning('Hekatron b5evt: %s >>> %s' % (evententry['element'], repr(log.attrib)))

    if nr_start < 65534:
        nr_start += 1
        if log.attrib['RangeInfo'] == '1':
            evententry['nummer'] = '%d-%d' % (nr_start, nr_end+1)
        elif nr_end == 256:
            evententry['nummer'] = '%d/1-0' % nr_start
        elif nr_end == 512:
            evententry['nummer'] = '%d/2-0' % nr_start
        elif nr_end == 768:
            evententry['nummer'] = '%d/3-0' % nr_start
        elif nr_end == 1024:
            evententry['nummer'] = '%d/4-0' % nr_start
        elif nr_end == 1280:
            evententry['nummer'] = '%d/5-0' % nr_start
        elif nr_end == 1536:
            evententry['nummer'] = '%d/6-0' % nr_start
        else:
            evententry['nummer'] = str(nr_start)
        evententry['event'] = evententry['nummer']

    if etyp == '0' and ftyp == '0':
        evententry['elementinfo'] = 'automatischer Melder'
    elif etyp == '2' and nr_start == 0:
        evententry['elementinfo'] = 'Hauptmelder'
    elif etyp == '26' and nr_start == 0:
        evententry['elementinfo'] = 'Akustik'
    elif etyp in ['5', '11']:
        evententry['elementinfo'] = cmd_FunctionType[ftyp]

    try:
        evententry['zustand'] = cmd_Command[cmd]
    except KeyError:
        evententry['zustand'] = 'ATLogger: unbekanntes Command %s' % cmd
        logger.warning('Hekatron b5evt: %s >>> %s' % (evententry['zustand'], repr(log.attrib)))

    evententry['datum'] = evententry['uhrzeit'] = log.attrib['TimeAndDate']  # dt

    try:
        tx = ElementType[log.attrib['ElementTypeTransmitter']]
    except KeyError:
        tx = 'ATLogger: unbekannter ElementTypeTransmitter %s' % log.attrib['ElementTypeTransmitter']
        logger.warning('Hekatron b5evt: %s >>> %s' % (tx, repr(log.attrib)))
    nr = int(log.attrib['ElementNumberTransmitter']) + 1
    usr = log.attrib['User']
    if usr:
        evententry['bemerkung'] = '%s %d, Benutzer: %s' % (tx, nr, usr)
    elif nr < 65535:
        evententry['bemerkung'] = '%s %d' % (tx, nr)
    else:
        evententry['bemerkung'] = '%s' % tx

    return evententry


def parse_internal_state(log):
    evententry = {'lognr': log.attrib['MessageNumber']}

    stat = log.attrib['InternalState']
    try:
        evententry['zustand'] = internalState[stat]
    except KeyError:
        evententry['zustand'] = 'ATLogger: unbekannter InternalState %s' % stat
        logger.warning('Hekatron b5evt: %s >>> %s' % (evententry['zustand'], repr(log.attrib)))

    evententry['datum'] = evententry['uhrzeit'] = log.attrib['TimeAndDate']  # dt

    return evententry


def _parse_b5evt_item(item):
    if item.tag.lower() == 'eventbuffercontentlist':
        return None
    typ = item.attrib['EntryInformationType']
    if typ == '1':
        entry = parse_internal_state(item)
    elif typ == '2':
        entry = parse_element_state(item)
    elif typ == '3':
        entry = parse_command(item)
    else:
        logger.warning('Hekatron b5evt: unknown EntryInformationType %s >>> %s >>> %s' % (typ, repr(item), repr(item.attrib)))
        return None

    if entry:
        entry['event'] = entry.pop('zustand')
    return entry


def _parse_b5evt_chunk(args):
    chunk_index, items = args
    entries = []
    for row_index, item in items:
        entry = _parse_b5evt_item(item)
        if entry:
            entries.append((row_index, entry))
    return chunk_index, entries


class Parser(ParserBase):
    def parse_list(self, eventlist, total=None, start_index=0):
        tree = ElementTree.fromstringlist(eventlist)

        # Reverse tree entries to get newest first in loglist
        items = list(reversed(list(tree.iter())))
        
        if total is None:
            total = len(items)

        if self._can_parse_parallel(total):
            self._parse_items_parallel(items, start_index=start_index)
        else:
            self._parse_items_serial(items, total=total, start_index=start_index)

    def _can_parse_parallel(self, total):
        if total < PARALLEL_PARSE_THRESHOLD:
            return False
        if multiprocessing.current_process().daemon:
            return False
        return _get_parallel_worker_count() > 1

    def _parse_items_serial(self, items, total, start_index):
        def callback(item):
            entry = _parse_b5evt_item(item)
            if entry:
                self.post_new_entry(entry)

        self.process_iterable(items, callback, total=total, start_index=start_index)

    def _parse_items_parallel(self, items, start_index):
        if self.cmd_pipe:
            self.cmd_pipe.send('start_gauge')

        try:
            rows = list(enumerate(items, start=start_index))
            chunks = [
                (chunk_index, rows[pos:pos + PARALLEL_CHUNK_SIZE])
                for chunk_index, pos in enumerate(range(0, len(rows), PARALLEL_CHUNK_SIZE))
            ]
            try:
                with ProcessPoolExecutor(max_workers=_get_parallel_worker_count(len(chunks))) as executor:
                    results = sorted(executor.map(_parse_b5evt_chunk, chunks), key=lambda item: item[0])
            except Exception:
                results = [_parse_b5evt_chunk((0, rows))]

            cache = []
            for _, entries in results:
                for _, entry in entries:
                    cache.append(entry)
                    if len(cache) >= 500:
                        self.event_queue.put(cache)
                        cache = []
            if cache:
                self.post_new_entry(cache)
        finally:
            if self.cmd_pipe:
                self.cmd_pipe.send('stop_gauge')
