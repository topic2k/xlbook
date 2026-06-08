# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

"""Hintergrund-Dienst für ATLogger.

Der Dienst wird vom Setup als geplante Aufgabe installiert und in
regelmäßigen Abständen ausgeführt. Bei vorhandener Internetverbindung
erledigt er – jeweils abhängig von den Benutzereinstellungen –
folgende Aufgaben:

* Update-Check (inkl. "Nachholen", falls der reguläre Zeitpunkt verpasst
  wurde), gesteuert über ``config.update_check`` /
  ``config.update_interval``.
* Versand zwischengespeicherter Sentry-Fehlerberichte
  (Outbox-Flush), gesteuert über ``config.sentry_error_reports_enabled``.

Der Dienst läuft ohne sichtbare GUI. Er benötigt jedoch eine
``wx.App``-Instanz, da das Daten-/Konfigurationsverzeichnis über
``wx.StandardPaths`` ermittelt wird.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)


def _ensure_wx_app() -> Any:
    """Stellt sicher, dass eine (unsichtbare) wx.App existiert.

    ``Config``/``utils.get_data_dir`` greifen auf ``wx.StandardPaths`` zu,
    das eine App-Instanz mit gesetztem App-/Vendor-Namen voraussetzt.
    """
    import wx

    from . import __app__, __vendor__

    app = wx.App.Get()
    if app is None:
        app = wx.App(redirect=False)
    app.SetAppName(__app__)
    app.SetVendorName(__vendor__)
    return app


def _load_config() -> Any:
    from .config import Config

    config = Config()
    config.load()
    return config


def run_background_service(timeout: float = 5.0) -> dict:
    """Führt einen Durchlauf des Hintergrund-Dienstes aus.

    Gibt ein Ergebnis-Dictionary zurück, das auch in Tests ausgewertet
    werden kann. Wirft nach außen keine Exceptions.
    """
    result = {
        'internet': False,
        'sentry_flushed': 0,
        'sentry_enabled': False,
        'update_checked': False,
        'update_available': None,
    }

    try:
        _ensure_wx_app()
        config = _load_config()
    except Exception:
        logger.exception('Hintergrund-Dienst: Initialisierung fehlgeschlagen.')
        return result

    from . import update_check
    from .utils import get_data_dir

    sentry_enabled = bool(getattr(config, 'sentry_error_reports_enabled', False))
    update_enabled = bool(getattr(config, 'update_check', True))
    result['sentry_enabled'] = sentry_enabled

    update_due = update_enabled and update_check.is_update_check_due(config)

    # Wenn weder Sentry-Versand noch ein fälliger Update-Check ansteht,
    # ist kein Netzwerkkontakt nötig.
    if not sentry_enabled and not update_due:
        logger.info('Hintergrund-Dienst: nichts zu tun (Einstellungen/Intervall).')
        return result

    if not update_check.has_internet(config, timeout=timeout):
        logger.info('Hintergrund-Dienst: keine Internetverbindung.')
        return result
    result['internet'] = True

    if sentry_enabled:
        result['sentry_flushed'] = _flush_sentry(config)

    if update_due:
        try:
            version = update_check.check_for_update(config, get_data_dir())
            result['update_checked'] = True
            result['update_available'] = version
        except Exception:
            logger.exception('Hintergrund-Dienst: Update-Check fehlgeschlagen.')

    return result


def _flush_sentry(config: Any) -> int:
    """Initialisiert Sentry und versendet zwischengespeicherte Berichte."""
    try:
        from . import diagnostics

        diagnostics.init_sentry(config)
        return int(diagnostics.flush_outbox())
    except Exception:
        logger.exception('Hintergrund-Dienst: Sentry-Flush fehlgeschlagen.')
        return 0


def main(argv: Optional[list[str]] = None) -> int:
    """Einstiegspunkt für den Hintergrund-Dienst (CLI)."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(name)s - %(message)s',
    )
    summary = run_background_service()
    logger.info('Hintergrund-Dienst abgeschlossen: %s', summary)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
