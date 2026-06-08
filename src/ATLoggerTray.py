# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

"""Einstiegspunkt für die ATLogger-Tray-Anwendung (Update-Dienst).

Diese eigenständige, GUI-arme Anwendung wird beim Anmelden des Benutzers
gestartet (Autostart, optional vom Setup eingerichtet) und zeigt ein Symbol
im Windows-Infobereich. Sie prüft – abhängig von den ATLogger-Einstellungen –
in regelmäßigen Abständen auf Updates und versendet zwischengespeicherte
Sentry-Fehlerberichte. Wird ein Update gefunden, erscheint ein Windows-Toast
mit den Schaltflächen *Installieren* und *Ignorieren*.
"""

# Need to call this to freeze the app (PyInstaller)
import multiprocessing
multiprocessing.freeze_support()

from atl.tray_app import main


if __name__ == '__main__':
    raise SystemExit(main())
