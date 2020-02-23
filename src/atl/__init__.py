# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2020 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2020 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

__app__ = 'ATLogger'
__author__ = 'Torsten Pieper'
__vendor__ = 'ALARM-TEC GmbH'
__vendor_full__ = 'ALARM-TEC Gesellschaft für Sicherheitstechnik mbH'
__version__ = "4.0.0-beta18"
v = __version__.split('-')
if len(v) == 1:
    __version_numbersonly__ = f'{v[0]}'
else:
    __version_numbersonly__ = f'{v[0]}.{v[1].replace("beta", "")}'
__copyright_year__ = '(c) 2009-2020'
__copyright__ = f'{__copyright_year__} {__author__} und {__vendor_full__}'
__uri__ = r'http://www.ATLogger.de'
__update_url__ = r'%s/upd/' % __uri__
__changelog_url__ = '%sChangeLog.txt' % __update_url__
