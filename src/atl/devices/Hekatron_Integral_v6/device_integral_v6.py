# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2019 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2019 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import wx


class Parser():
    def finalize_entry(self):
        for col in self.columns:
            try:
                if col.valueGetter not in self.evententry:
                    self.evententry[col.valueGetter] = ''
            except KeyError:
                self.post_msg += 'KeyError(%s): %s' % (
                    repr(col.valueGetter),
                    repr(self.evententry)
                )
