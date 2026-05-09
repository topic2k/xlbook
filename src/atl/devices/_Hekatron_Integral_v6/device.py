# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
import re

from . import COLUMNS, DEVICE_EVENTS
from ..base import BaseDevice
from ... import logger


class Device(BaseDevice):
    long_name = "Hekatron Integral (ServiceAssistant v6 XML)"
    short_name = "Integral_XML"
    columns = COLUMNS
    events = DEVICE_EVENTS
    default_service_filter = []
    column_for_event_filter = 5
    wildcard = "ServiceAssistant v6 (*.xml)|*.xml|Alle Dateien (*.*)|*.*"
    _can_fill_service: bool = False
    _can_create_mg_list: bool = False
    _can_create_reviewer_report: bool = False
    _can_create_statistic: bool = False
    _can_read_serial: bool = False

    @staticmethod
    def get_module_name():
        return __package__

    def prepare_for_loglist(self, item: dict) -> dict:
        for k, v in item.items():
            if v is None:
                item[k] = ''

        if 'datum' in item:
            item['datum'] = self.datestring_to_wx_date(item['datum'])
        if 'uhrzeit' in item:
            item['uhrzeit'] = self.timestring_to_wx_date(item['uhrzeit'])
        return item

    @logger.log_it
    def open_logfile(self, logfile):
        self.do_before_read_log_file(logfile)
        super().open_logfile(logfile)

    def do_before_read_log_file(self, filename):
        """search xml declaration for encoding attribute"""
        with open(filename, 'r') as fp:
            # ## the following code is a copy from:
            # ## https://code.activestate.com/recipes/363841-detect-
            # ##                           character-encoding-in-an-xml-file/

            # assume xml declaration fits into the first 2 KB (*cough*)
            fp.seek(0)
            buf = fp.read(2048)

            # set up regular expression
            xml_decl_pattern = r"""
            ^<\?xml     # w/o BOM, xmldecl starts with <?xml at the first byte
            .+?         # some chars (version info), matched minimal
            encoding=   # encoding attribute begins
            ["']        # attribute start delimiter
            (?P<encstr> # what's matched in the brackets will be named encstr
             [^"']+     # every character not delimiter (not overly exact!)
            )           # closes the brackets pair for the named group
            ["']        # attribute end delimiter
            .*?         # some chars optionally (standalone decl or whitespace)
            \?>         # xmldecl end
            """

            xml_decl_r_e = re.compile(xml_decl_pattern, re.VERBOSE)

            # search and extract encoding string
            mtch = xml_decl_r_e.search(buf)
            if mtch:
                self.codepage = mtch.group("encstr")
