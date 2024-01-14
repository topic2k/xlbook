# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import xml.etree.ElementTree as ElementTree

from ..base import ParserBase


class Parser(ParserBase):
    def parse_list(self, eventlist):
        tree = ElementTree.fromstringlist(eventlist)
        events = []
        for item in tree.iter():
            entry = dict()
            if item.tag in ['Revision', 'ArrRevisionEntry']:
                continue
            if item.tag == 'RevisionEntry':
                if item.attrib['Typ'] not in ['Meldergruppe', 'Eingang']:
                    print('unbekannte Art:', repr(item))
                    continue
                entry.update(
                    {
                        'TopAdresse': item.attrib['TopAdresse'],
                        'ElementNumber': item.attrib['ElementNumber'],
                        'IndicatorNumber': item.attrib['IndicatorNumber'],
                        'Typ': item.attrib['Slave'],
                        'event': item.attrib['State'],
                    }
                )
                if item.attrib['State'].endswith('Geprüft'):
                    entry.update(
                        {
                            'datum': item.attrib['Start'],
                            'uhrzeit': item.attrib['Start'],
                        }
                    )
                else:
                    entry.update(
                        {
                            'datum': '01.01.1900 00:00:00',
                            'uhrzeit': '01.01.1900 00:00:00',
                        }
                    )
            else:
                print('unbekannte Art:', repr(item))
                continue

            if entry:
                events.append(entry)
        if events:
            self.post_new_entry(events)
