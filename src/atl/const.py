# -*- coding: utf-8 -*-
#
# Copyright (C) 2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""Zentrale String-Konstanten fuer ATLogger.

In diesem Modul werden String-Literale gesammelt, die an mehreren Stellen im
Code (dateiuebergreifend) identisch verwendet werden. Durch die Verwendung
dieser Konstanten anstelle von "magischen" Strings werden Tippfehler
vermieden, Refactorings erleichtert und die IDE-Autovervollstaendigung
verbessert.

Die Werte der Konstanten duerfen NICHT veraendert werden, da sie u.a. als
Schluessel in der SQLite-Datenbank (component_props.key) und als technische
`kind`-Bezeichner persistiert werden.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Komponenten-Arten (components.kind)
# ---------------------------------------------------------------------------
# `kind` ist ein technischer Bezeichner der Komponentenart im Komponentenbaum.
KIND_NETZTEIL = 'netzteil'
KIND_BMZ = 'bmz'
KIND_RING = 'ring'
KIND_MELDER = 'melder'
KIND_MODUL = 'modul'
KIND_EINGANG = 'eingang'
KIND_AUSGANG = 'ausgang'
KIND_HAUPTMELDER = 'hauptmelder'
KIND_FIBS = 'fibs'
KIND_SCHLUESSELDEPOT = 'schluesseldepot'
KIND_FREISCHALTELEMENT = 'freischaltelement'
KIND_WACHDIENST = 'wachdienst'
# Reiner Container-Knoten ohne eigene Eingabefelder.
KIND_GROUP = 'group'

# ---------------------------------------------------------------------------
# Property-Schluessel (component_props.key)
# ---------------------------------------------------------------------------
KEY_TYP = 'typ'
KEY_STANDORT = 'standort'
KEY_HERSTELLER = 'hersteller'
KEY_MODELL = 'modell'
KEY_EINBAUDATUM = 'einbaudatum'
KEY_ZULETZT_GEPRUEFT = 'zuletzt_geprueft'
KEY_HARDWAREADRESSE = 'hardwareadresse'
KEY_GRUPPENNUMMER = 'gruppennummer'
KEY_MELDERNUMMER = 'meldernummer'
KEY_MELDERTEXT = 'meldertext'
KEY_FUNKTION = 'funktion'
KEY_GRUPPENTEXT = 'gruppentext'

# ---------------------------------------------------------------------------
# Wartungs-/Inspektions-Modi
# ---------------------------------------------------------------------------
MODE_WARTUNG = 'wartung'
MODE_INSPEKTION = 'inspektion'
