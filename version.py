# -*- coding: utf-8 -*-

import os

NAME = 'ATLogger'
PROGNAME = NAME
VENDOR = '© 2009-2024 Torsten Pieper & ALARM-TEC GmbH'
MAIN_VERSION = '4'
MINOR_VERSION = '0'
PATCH_VERSION = '1'
BASE_VERSION = f'{MAIN_VERSION}.{MINOR_VERSION}'
VERSION = f'{BASE_VERSION}.{PATCH_VERSION}'
DATE = '14.January 2024'
TIME = '2024/01/14 14:39:56'
TIME = TIME.split()[1]
BASE_URL = r'https://www.ATLogger.de'
UPD_URL = rf'{BASE_URL}/upd/'
CHANGELOG_URL = f'{UPD_URL}ChangeLog.txt'
HELP_FILE_DIR = os.path.abspath(r'd:\ATLogger-Doc')  # os.path.join('.', 'doc'))
CHM_FILE_NAME = os.path.join(HELP_FILE_DIR, 'ATLogger.chm')
