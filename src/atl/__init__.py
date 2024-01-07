# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2024 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2024 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

__app__ = 'ATLogger'
__author__ = 'Torsten Pieper'
__vendor__ = 'ALARM-TEC GmbH'
__vendor_full__ = 'ALARM-TEC Gesellschaft für Sicherheitstechnik mbH'
__version__ = "4.0.0-beta31"
v = __version__.split('-')
if len(v) == 1:
    __version_numbersonly__ = f'{v[0]}'
else:
    __version_numbersonly__ = f'{v[0]}.{v[1].replace("beta", "")}'
__copyright_year__ = '(C) 2009-2024'
__copyright__ = f'{__copyright_year__} {__author__} und {__vendor_full__}'
__uri__ = r'https://www.ATLogger.de'
__update_url__ = rf'{__uri__}/upd/'
__changelog_url__ = f'{__update_url__}ChangeLog.txt'
