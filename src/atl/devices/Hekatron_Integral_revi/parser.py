# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import xml.etree.ElementTree as ElementTree

from ..base import ParserBase
from ... import logger


class Parser(ParserBase):
    def parse_list(self, eventlist, total=None, start_index=0):
        tree = ElementTree.fromstringlist(eventlist)
        
        def callback(item):
            entry = dict()
            if item.tag in ['Revision', 'ArrRevisionEntry']:
                return
            if item.tag == 'RevisionEntry':
                if item.attrib['Typ'] not in ['Meldergruppe', 'Eingang']:
                    logger.warning(f'Hekatron revi: Unbekannte Art: {item!r}')
                    return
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
                logger.warning(f'Hekatron revi: Unbekannte Art: {item!r}')
                return

            if entry:
                self.post_new_entry(entry)

        items = list(tree.iter())
        
        if total is None:
            total = len(items)

        self.process_iterable(items, callback, total=total, start_index=start_index)
