# -*- coding: utf-8 -*-
#
# Copyright (C) 2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""BMA-Komponenten: SQLite-DB + Schema fuer das Komponenten-Notebook."""

from .db import (
    ComponentsDB,
    FIELD_SCHEMA,
    KIND_LABEL,
    MODUL_TYPE_SPECS,
    get_default_db_path,
    init_sample_database,
    modul_type_spec,
)

__all__ = [
    'ComponentsDB',
    'FIELD_SCHEMA',
    'KIND_LABEL',
    'MODUL_TYPE_SPECS',
    'get_default_db_path',
    'init_sample_database',
    'modul_type_spec',
]
