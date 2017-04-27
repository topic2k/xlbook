# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import argparse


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
    '-p',
    '--create-pdf',
    dest='pdf',
    action='store_true',
)

