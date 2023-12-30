# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2023 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2023 ALARM-TEC GmbH <info@alarm-tec.de>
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

cli_args = argparser.parse_args(dict())
# cli_args = argparser.parse_args(sys.argv[1:])
