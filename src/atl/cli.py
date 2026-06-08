# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import argparse
import sys

argparser = argparse.ArgumentParser()
argparser.add_argument(
    '--atl',
    action='store_true',
    help='ATL-interne Programmteile aktivieren (Komponenten-/Wartungs-Seiten, '
         'erweiterte Opt-In-Optionen). Im Quellcode-Modus implizit aktiv.',
)
argparser.add_argument(
    '-d',
    '--debug',
    action='store_true',
    help='Debug-Modus aktivieren (Log-Level: DEBUG)',
)
argparser.add_argument(
    '-v',
    '--verbose',
    action='store_true',
    help='Ausführliche Ausgabe aktivieren (Log-Level: INFO)',
)
argparser.add_argument(
    '-c',
    '-p',
    '--create-pdf',
    dest='create_pdf',
    action='store_true',
    help='PDF-Erstellung beim Start automatisch ausführen',
)
argparser.add_argument(
    '--debug-log',
    dest='debug_log',
    nargs='?',
    const=True,
    default=False,
    metavar='PATH',
    help='Debug-Logging in rotierende Datei aktivieren (ATLogger.log); optionaler Pfad zur Log-Datei',
)
argparser.add_argument(
    '--background-service',
    dest='background_service',
    action='store_true',
    help='Hintergrund-Dienst ausführen (Update-Check und Sentry-Versand ohne GUI). '
         'Wird durch die geplante Aufgabe des Setups verwendet.',
)
argparser.add_argument(
    '--tray',
    dest='tray',
    action='store_true',
    help='Tray-Anwendung (Update-Dienst) starten: zeigt ein Symbol im '
         'Infobereich, prüft regelmäßig auf Updates und versendet Sentry-Berichte. '
         'Wird i. d. R. als eigene ATLoggerTray.exe per Autostart gestartet.',
)
argparser.add_argument(
    '--new-instance',
    action='store_true',
    help=argparse.SUPPRESS,
)
argparser.add_argument(
    'startup_args',
    nargs='*',
    help=argparse.SUPPRESS,
)

cli_args, _ = argparser.parse_known_args()


def is_atl_mode():
    """True, wenn die ATL-internen Programmteile aktiv sein sollen.

    Aktiv ausschließlich, wenn der CLI-Schalter ``--atl`` gesetzt wurde —
    unabhängig davon, ob die Anwendung gefroren (``sys.frozen``) ist oder
    aus dem Quellcode läuft.
    """
    return bool(cli_args.atl)
