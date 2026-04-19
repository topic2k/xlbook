# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import argparse
import sys

argparser = argparse.ArgumentParser()
argparser.add_argument(
    '-d',
    '--debug',
    action='store_true',
)
argparser.add_argument(
    '-v',
    '--verbose',
    action='store_true',
)
argparser.add_argument(
    '-c',
    '-p',
    '--create-pdf',
    dest='create_pdf',
    action='store_true',
)

cli_args, _ = argparser.parse_known_args()
