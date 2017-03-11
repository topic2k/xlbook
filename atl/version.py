# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import os

NAME = 'ATLogger'
APPNAME = NAME
VENDOR = u'© 2009-2017 ALARM-TEC GmbH, Torsten Pieper'
MAJOR = '3'
MINOR = '0'
REVISION = '0'
BASE = '%s.%s' % (MAJOR, MINOR)
VERSION = '%s.%s.%s' % (MAJOR, MINOR, REVISION)
DATE = '01.Mai 2017'
TIME = '2017/05/01 13:00:00'
TIME = TIME.split()[1]
BASE_URL = r'http://www.ATLogger.de'
UPD_URL = r'%s/upd/' % BASE_URL
CHANGELOG_URL = '%sChangeLog.txt' % UPD_URL
HELP_FILE_DIR = os.path.abspath(r'd:\ATLogger-Doc')
# HELP_FILE_DIR = os.path.join('.', 'doc'))
CHM_FILE_NAME = os.path.join(HELP_FILE_DIR, 'ATLogger.chm')
