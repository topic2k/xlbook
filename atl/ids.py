# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2017 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2017 ALARM-Tec GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

from wx import ID_HIGHEST

__all__ = [
    "ID_SAVE_TIMER",
    "ID_PANE_DEBUG",
    "ID_PANE_DEVICE",
    "ID_WIT",
    "ID_MN_CONFIG"
]


def enum(*sequential, **named):
    enums = dict(
        zip(
            sequential,
            range(
                ID_HIGHEST + 1,
                ID_HIGHEST + 1 + len(sequential),
                1
            )
        ),
        **named
    )
    return type('Enum', (), enums)

ids = enum(*__all__)
