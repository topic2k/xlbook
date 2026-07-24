# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

"""Tray-Anwendung für ATLogger (Update-Dienst).

Diese eigenständige Anwendung wird beim Anmelden des Benutzers gestartet
(Autostart, optional durch das Setup eingerichtet) und zeigt ein Symbol im
Windows-Infobereich (System-Tray). Sie übernimmt – jeweils abhängig von den
Benutzereinstellungen – folgende Aufgaben:

* automatischer Update-Check in regelmäßigen Abständen (inkl. "Nachholen"),
* Versand zwischengespeicherter Sentry-Fehlerberichte (Outbox-Flush),
* bei verfügbarem Update: Anzeige eines nativen Windows-11-Toasts (``win11toast``)
  mit den Schaltflächen *Installieren*, *Ignorieren* und *Später*.

Das Kontextmenü des Tray-Symbols bietet:

* Read-only-Statuszeilen: Auto-Check aktiv/inaktiv, letzter und nächster Check,
* Umschalten der automatischen Update-Prüfung (Ein/Aus),
* manueller Update-Check,
* Start von ATLogger,
* Beenden des Tray-Dienstes.

Der Tooltip des Tray-Symbols zeigt dieselben Statusinformationen kompakt an.

Die reine Entscheidungslogik (``find_new_version``) ist frei von
wx-Abhängigkeiten, damit sie aus Unit-Tests heraus prüfbar ist.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
import time
from typing import Any, Optional

from . import __app__, __vendor__, __version__

logger = logging.getLogger(__name__)

# Intervall des Hintergrund-Timers in Millisekunden (stündlich). Der eigentliche
# Update-Check wird zusätzlich durch ``is_update_check_due`` reguliert.
_TIMER_INTERVAL_MS = 5 * 60 * 1000  # Timer feuert alle 5 Minuten
# Verzögerung für den ersten Lauf nach dem Start (Millisekunden).
_INITIAL_DELAY_MS = 20 * 1000


def find_new_version(config: Any, data_dir: str) -> Optional[str]:
    """Führt einen Update-Check durch und filtert ignorierte Versionen heraus.

    Gibt die Versionsnummer einer verfügbaren, nicht ignorierten neuen Version
    zurück, andernfalls ``None``. wx-frei und damit testbar.
    Verwendet tray-spezifische Config-Schlüssel, damit das Intervall der
    Tray-App unabhängig von ATLogger.exe gespeichert wird.
    """
    from . import update_check

    version = update_check.tray_check_for_update(config, data_dir)
    if not version:
        return None
    if update_check.is_version_ignored(config, version):
        logger.info('Update %s ist als ignoriert markiert – kein Hinweis.', version)
        return None
    return version


def _atlogger_executable() -> list[str]:
    """Ermittelt den Startbefehl für ATLogger (gefroren bzw. aus dem Quellcode)."""
    prog_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    if getattr(sys, 'frozen', False):
        return [os.path.join(prog_dir, f'{__app__}.exe')]
    # Quellcode-Modus: ATLogger.py im selben Verzeichnis starten.
    main_script = os.path.join(prog_dir, f'{__app__}.py')
    return [sys.executable, main_script]


def launch_atlogger() -> bool:
    """Startet ATLogger (sofern nicht bereits läuft – Single-Instance regelt das)."""
    try:
        subprocess.Popen(_atlogger_executable(), close_fds=True)
        return True
    except Exception:
        logger.exception('ATLogger konnte nicht gestartet werden.')
        return False


def _load_config() -> Any:
    from .config import Config

    config = Config()
    config.load()
    return config


def _flush_sentry(config: Any) -> int:
    try:
        from . import diagnostics

        diagnostics.init_sentry(config)
        return int(diagnostics.flush_outbox())
    except Exception:
        logger.exception('Tray-Dienst: Sentry-Flush fehlgeschlagen.')
        return 0


# Eindeutige AppUserModelID. Ohne sie ordnet Windows die Toast-
# Benachrichtigungen dem Host-Prozess zu (z. B. "python.exe" bzw. ein
# Standard-Icon). Mit gesetzter ID und einer dazu passenden
# Autostart-Verknüpfung (siehe build-tools/installer.iss, Parameter AppUserModelID)
# zeigt der Toast korrekt Name ("ATLogger") und Icon (Newsfire) an.
APP_USER_MODEL_ID = 'ATLogger-tuf7 Updater'


def _set_app_user_model_id() -> None:
    """Setzt die AppUserModelID des aktuellen Prozesses (nur Windows)."""
    if sys.platform != 'win32':
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            APP_USER_MODEL_ID
        )
    except Exception:
        logger.exception('AppUserModelID konnte nicht gesetzt werden.')


try:
    import wx
    import wx.adv

    _WX_AVAILABLE = True
except Exception:  # pragma: no cover - nur ohne wx
    _WX_AVAILABLE = False


if _WX_AVAILABLE:

    # Menü-IDs
    ID_TOGGLE_AUTOCHECK = wx.NewIdRef()
    ID_CHECK_NOW = wx.NewIdRef()
    ID_START_ATLOGGER = wx.NewIdRef()
    ID_EXIT = wx.NewIdRef()

    def _load_icon() -> 'wx.Icon':
        base_dir = os.path.dirname(os.path.abspath(__file__))
        icon_path = os.path.join(base_dir, 'images', 'Newsfire.ico')
        if os.path.exists(icon_path):
            return wx.Icon(icon_path, wx.BITMAP_TYPE_ICO)
        return wx.ArtProvider.GetIcon(wx.ART_INFORMATION, wx.ART_OTHER, (16, 16))

    class UpdateTaskBarIcon(wx.adv.TaskBarIcon):
        """Tray-Symbol mit Kontextmenü und Update-Logik."""

        def __init__(self) -> None:
            super().__init__(iconType=wx.adv.TBI_DEFAULT_TYPE)
            self._busy = False
            self._toast_active = False
            self._pending_version: Optional[str] = None
            self._icon = _load_icon()
            self._update_tooltip()

            self.Bind(wx.adv.EVT_TASKBAR_LEFT_DCLICK, self._on_start_atlogger)
            self.Bind(wx.EVT_MENU, self._on_toggle_autocheck, id=ID_TOGGLE_AUTOCHECK)
            self.Bind(wx.EVT_MENU, self._on_check_now, id=ID_CHECK_NOW)
            self.Bind(wx.EVT_MENU, self._on_start_atlogger, id=ID_START_ATLOGGER)
            self.Bind(wx.EVT_MENU, self._on_exit, id=ID_EXIT)

            self._timer = wx.Timer(self)
            self.Bind(wx.EVT_TIMER, self._on_timer, self._timer)
            self._timer.Start(_TIMER_INTERVAL_MS)
            # Ersten Lauf kurz nach dem Start anstoßen.
            wx.CallLater(_INITIAL_DELAY_MS, self._start_cycle, False)

        # -- Menü ------------------------------------------------------
        def CreatePopupMenu(self) -> 'wx.Menu':
            from . import update_check
            from datetime import timezone

            menu = wx.Menu()

            try:
                config = _load_config()
                auto_enabled = update_check.tray_is_auto_check_enabled(config)

                # Read-only Statuszeilen
                status_text = 'Auto-Check: ' + ('aktiv' if auto_enabled else 'inaktiv')
                si = menu.Append(wx.ID_ANY, status_text)
                si.Enable(False)

                last_ts = update_check._parse_timestamp(
                    getattr(config, 'tray_last_update_check', '')
                )
                from datetime import datetime as _dt, timezone as _tz
                # Letzter Check kann nicht in der Zukunft liegen
                if last_ts is not None and last_ts > _dt.now(_tz.utc):
                    last_ts = None
                from datetime import timedelta
                if last_ts is not None:
                    local_last = last_ts.astimezone().replace(tzinfo=None)
                    last_str = local_last.strftime('%d.%m.%Y %H:%M')
                else:
                    last_str = 'noch nicht'
                li = menu.Append(wx.ID_ANY, f'Letzter Check: {last_str}')
                li.Enable(False)

                interval_secs = update_check.interval_seconds(
                    getattr(config, 'tray_update_interval', None)
                )
                if auto_enabled:
                    base = last_ts if last_ts is not None else _dt.now(_tz.utc)
                    next_dt = (base + timedelta(seconds=interval_secs)).astimezone().replace(tzinfo=None)
                    next_str = next_dt.strftime('%d.%m.%Y %H:%M')
                else:
                    next_str = '—'
                ni = menu.Append(wx.ID_ANY, f'Nächster Check: {next_str}')
                ni.Enable(False)

                current_interval = update_check.tray_get_check_interval(config)

            except Exception:
                logger.exception('Konnte Tray-Update-Check-Status nicht ermitteln.')
                auto_enabled = False
                current_interval = 'Täglich'

            menu.AppendSeparator()
            item = menu.AppendCheckItem(
                ID_TOGGLE_AUTOCHECK, 'Automatische Update-Prüfung'
            )
            try:
                item.Check(auto_enabled)
            except Exception:
                pass

            # Untermenü für Check-Intervall (tray-spezifisch)
            interval_menu = wx.Menu()
            for choice in update_check.INTERVAL_CHOICES:
                mi = interval_menu.AppendRadioItem(wx.ID_ANY, choice)
                if choice == current_interval:
                    mi.Check(True)
                self.Bind(
                    wx.EVT_MENU,
                    lambda evt, c=choice: self._on_set_interval(c),
                    id=mi.GetId(),
                )
            menu.AppendSubMenu(interval_menu, 'Prüfintervall')

            menu.Append(ID_CHECK_NOW, 'Jetzt auf Updates prüfen')
            menu.AppendSeparator()
            menu.Append(ID_START_ATLOGGER, f'{__app__} starten')
            menu.AppendSeparator()
            menu.Append(ID_EXIT, 'Updater beenden')
            return menu

        # -- Aktionen --------------------------------------------------
        def _on_toggle_autocheck(self, _event) -> None:
            from . import update_check

            try:
                config = _load_config()
                new_state = not update_check.tray_is_auto_check_enabled(config)
                update_check.tray_set_auto_check(config, new_state)
                self._notify(
                    f'{__app__} Updater',
                    'Automatische Update-Prüfung '
                    + ('aktiviert.' if new_state else 'deaktiviert.'),
                )
            except Exception:
                logger.exception('Auto-Check konnte nicht umgeschaltet werden.')

        def _on_check_now(self, _event) -> None:
            self._start_cycle(force=True)

        def _on_set_interval(self, interval: str) -> None:
            """Setzt das tray-spezifische Check-Intervall über das Kontextmenü."""
            from . import update_check

            try:
                config = _load_config()
                update_check.tray_set_check_interval(config, interval)
                self._update_tooltip()
            except Exception:
                logger.exception('Check-Intervall konnte nicht gesetzt werden.')

        def _on_start_atlogger(self, _event) -> None:
            launch_atlogger()

        def _on_exit(self, _event) -> None:
            if self._timer.IsRunning():
                self._timer.Stop()
            self.RemoveIcon()
            wx.CallAfter(self.Destroy)
            app = wx.App.Get()
            if app is not None:
                wx.CallAfter(app.ExitMainLoop)

        def _on_timer(self, _event) -> None:
            self._start_cycle(force=False)

        def _update_tooltip(self) -> None:
            """Aktualisiert den Tooltip des Tray-Symbols mit Status-Infos."""
            try:
                from . import update_check
                config = _load_config()
                auto_enabled = update_check.tray_is_auto_check_enabled(config)

                last_ts = update_check._parse_timestamp(
                    getattr(config, 'tray_last_update_check', '')
                )
                from datetime import datetime as _dt, timezone as _tz
                # Letzter Check kann nicht in der Zukunft liegen
                if last_ts is not None and last_ts > _dt.now(_tz.utc):
                    last_ts = None
                from datetime import timedelta
                if last_ts is not None:
                    local_last = last_ts.astimezone().replace(tzinfo=None)
                    last_str = local_last.strftime('%d.%m.%Y %H:%M')
                else:
                    last_str = 'noch nicht'

                interval_secs = update_check.interval_seconds(
                    getattr(config, 'tray_update_interval', None)
                )
                if auto_enabled:
                    base = last_ts if last_ts is not None else _dt.now(_tz.utc)
                    next_dt = (base + timedelta(seconds=interval_secs)).astimezone().replace(tzinfo=None)
                    next_str = next_dt.strftime('%d.%m.%Y %H:%M')
                else:
                    next_str = '—'

                auto_str = 'aktiv' if auto_enabled else 'inaktiv'
                tooltip = (
                    f'{__app__} Updater {__version__}\n'
                    f'Auto-Check: {auto_str}\n'
                    f'Letzter Check: {last_str}\n'
                    f'Nächster Check: {next_str}'
                )
            except Exception:
                logger.exception('Konnte Tooltip nicht aktualisieren.')
                tooltip = f'{__app__} Updater {__version__}'
            self.SetIcon(self._icon, tooltip)

        # -- Hintergrund-Zyklus ---------------------------------------
        def _start_cycle(self, force: bool = False) -> None:
            """Startet einen Hintergrund-Durchlauf in einem Worker-Thread."""
            if self._busy:
                logger.debug('_start_cycle: Zyklus läuft bereits – übersprungen.')
                return
            if self._toast_active:
                logger.debug('_start_cycle: Toast aktiv – Update-Check wird nicht gestartet.')
                return
            self._busy = True
            logger.debug('_start_cycle: Starte Hintergrund-Zyklus (force=%s).', force)
            worker = threading.Thread(
                target=self._run_cycle, args=(force,), daemon=True
            )
            worker.start()

        def _run_cycle(self, force: bool) -> None:
            version: Optional[str] = None
            try:
                version = self._cycle(force)
            except Exception:
                logger.exception('Tray-Dienst: Hintergrund-Durchlauf fehlgeschlagen.')
            finally:
                self._busy = False
                logger.debug('_run_cycle: Zyklus beendet, version=%s.', version)
            wx.CallAfter(self._update_tooltip)
            if version:
                logger.debug('_run_cycle: Neue Version gefunden: %s – zeige Toast.', version)
                wx.CallAfter(self._show_update_toast, version)
            elif force:
                logger.debug('_run_cycle: Kein Update gefunden (force=True) – Info-Toast.')
                wx.CallAfter(
                    self._notify,
                    f'{__app__} Updater',
                    'Es ist kein neues Update verfügbar.',
                )

        def _cycle(self, force: bool) -> Optional[str]:
            """Eigentliche Arbeit (läuft im Worker-Thread, kein wx)."""
            from . import update_check
            from .utils import get_data_dir

            config = _load_config()

            sentry_enabled = bool(
                getattr(config, 'sentry_error_reports_enabled', False)
            )
            auto_due = update_check.tray_is_update_check_due(config)
            update_now = force or auto_due

            if not sentry_enabled and not update_now:
                return None
            if not update_check.has_internet(config):
                logger.info('Tray-Dienst: keine Internetverbindung.')
                return None

            if sentry_enabled:
                _flush_sentry(config)

            if update_now:
                return find_new_version(config, get_data_dir())
            return None

        # -- Benachrichtigungen ---------------------------------------
        def _notify(self, title: str, message: str) -> None:
            """Zeigt eine einfache Info-Benachrichtigung via win11toast."""
            def _do():
                try:
                    from win11toast import toast as w11toast
                    base_dir = os.path.dirname(os.path.abspath(__file__))
                    icon_path = os.path.join(base_dir, 'images', 'Newsfire.ico')
                    icon = (
                        {'placement': 'appLogoOverride', 'src': icon_path}
                        if os.path.exists(icon_path) else None
                    )
                    w11toast(title, message, icon=icon, app_id=APP_USER_MODEL_ID)
                except Exception:
                    logger.exception('Benachrichtigung konnte nicht angezeigt werden.')
            threading.Thread(target=_do, daemon=True).start()

        def _show_update_toast(self, version: str) -> None:
            if self._toast_active:
                logger.debug('_show_update_toast: Toast bereits aktiv – kein weiterer Toast für %s.', version)
                return
            self._pending_version = version
            self._toast_active = True
            logger.debug('_show_update_toast: Starte Toast-Thread für Version %s.', version)
            # win11toast in eigenem Thread, damit der wx-MainLoop nicht blockiert.
            worker = threading.Thread(
                target=self._show_win11toast, args=(version,), daemon=True
            )
            worker.start()

        def _show_win11toast(self, version: str) -> None:
            """Zeigt einen nativen Windows-11-Toast mit drei Schaltflächen.

            Läuft im Hintergrund-Thread (blockierend bis zur Nutzeraktion).
            """
            logger.debug('_show_win11toast: Starte Toast für Version %s.', version)
            try:
                from win11toast import toast as w11toast
                
            except ImportError:
                logger.warning('win11toast nicht verfügbar – Fallback auf Dialog.')
                self._toast_active = False
                wx.CallAfter(self._prompt_install, version)
                return

            base_dir = os.path.dirname(os.path.abspath(__file__))
            icon_path = os.path.join(base_dir, 'images', 'Newsfire.ico')
            icon = (
                {'placement': 'appLogoOverride', 'src': icon_path}
                if os.path.exists(icon_path) else None
            )

            clicked: list = []

            def on_click(args):
                logger.debug('_show_win11toast: on_click aufgerufen mit args=%r.', args)
                clicked.append(args)

            try:
                w11toast(
                    f'{__app__}: Update verfügbar',
                    f'Version {version} steht zur Verfügung.',
                    icon=icon,
                    buttons=[
                        {'activationType': 'protocol', 'arguments': 'http:später',
                         'content': 'Später'},
                        {'activationType': 'protocol', 'arguments': 'http:ignore',
                         'content': 'Ignorieren'},
                        {'activationType': 'protocol', 'arguments': 'http:install',
                         'content': 'Installieren'},
                    ],
                    on_click=on_click,
                    app_id=APP_USER_MODEL_ID,
                    scenario='reminder',  # länger sichtbar, bis Nutzer reagiert (nur Windows 11)
                )
            except Exception:
                logger.exception('win11toast konnte nicht angezeigt werden.')
                self._toast_active = False
                wx.CallAfter(self._prompt_install, version)
                return
            
            action = clicked[0] if clicked else None
            logger.debug('_show_win11toast: Toast geschlossen, raw action=%r.', action)
            if isinstance(action, dict):
                action = action.get('arguments')
            logger.debug('_show_win11toast: Ausgewertete Aktion=%r.', action)
            self._toast_active = False
            if action == 'http:install':
                logger.debug('_show_win11toast: Nutzer wählt Installieren.')
                wx.CallAfter(self._install_pending)
            elif action == 'http:ignore':
                logger.debug('_show_win11toast: Nutzer wählt Ignorieren für Version %s.', version)
                wx.CallAfter(self._ignore_pending)
            else:
                logger.debug('_show_win11toast: Nutzer wählt Später (oder kein Klick).')
            # 'später' oder kein Klick: pending_version bleibt erhalten
            
        def _prompt_install(self, version: Optional[str]) -> None:
            """Fallback-Dialog falls win11toast nicht verfügbar ist.

            Zeigt drei Schaltflächen: *Installieren* (Ja), *Ignorieren*
            (Nein) und *Später* (Abbrechen).
            """
            if not version:
                return
            self._pending_version = version
            style = wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION | wx.STAY_ON_TOP
            dlg = wx.MessageDialog(
                None,
                f'Version {version} steht zur Verfügung.\n\n'
                'Möchten Sie das Update jetzt installieren?',
                f'{__app__}: Update verfügbar',
                style=style,
            )
            try:
                dlg.SetYesNoCancelLabels('Installieren', 'Ignorieren', 'Später')
            except Exception:
                logger.debug('Dialog-Beschriftungen werden nicht unterstützt.')
            try:
                result = dlg.ShowModal()
            finally:
                dlg.Destroy()
            if result == wx.ID_YES:
                self._install_pending()
            elif result == wx.ID_NO:
                self._ignore_pending()
            else:
                self._pending_version = version

        def _install_pending(self) -> None:
            version = self._pending_version
            self._pending_version = None
            worker = threading.Thread(
                target=self._install, args=(version,), daemon=True
            )
            worker.start()

        def _ignore_pending(self) -> None:
            from . import update_check

            version = self._pending_version
            self._pending_version = None
            if not version:
                return
            try:
                config = _load_config()
                update_check.ignore_version(config, version)
            except Exception:
                logger.exception('Version konnte nicht ignoriert werden.')

        def _is_atlogger_running(self) -> bool:
            """Prüft, ob ATLogger.exe aktuell als Prozess läuft."""
            try:
                result = subprocess.run(
                    ['tasklist', '/FI', f'IMAGENAME eq {__app__}.exe', '/NH', '/FO', 'CSV'],
                    capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=5,
                )
                return f'{__app__}.exe' in result.stdout
            except Exception:
                logger.exception('Konnte ATLogger-Prozess nicht prüfen.')
                return False

        def _request_atlogger_close(self) -> bool:
            """Zeigt einen Dialog, der den Benutzer bittet, ATLogger zu beenden.

            Gibt ``True`` zurück, wenn ATLogger nicht (mehr) läuft.
            Gibt ``False`` zurück, wenn der Benutzer abbricht.
            """
            while self._is_atlogger_running():
                style = wx.YES_NO | wx.ICON_INFORMATION | wx.STAY_ON_TOP
                dlg = wx.MessageDialog(
                    None,
                    f'{__app__} ist noch geöffnet.\n\n'
                    f'Bitte speichern Sie Ihre Daten und beenden Sie {__app__}, '
                    'bevor das Update installiert wird.\n\n'
                    'Klicken Sie auf „Erneut prüfen", sobald Sie bereit sind, '
                    'oder auf „Abbrechen", um das Update abzubrechen.',
                    f'{__app__}: Update – Bitte App beenden',
                    style,
                )
                try:
                    dlg.SetYesNoLabels('Erneut prüfen', 'Abbrechen')
                except Exception:
                    pass
                try:
                    result = dlg.ShowModal()
                finally:
                    dlg.Destroy()
                if result != wx.ID_YES:
                    return False
            return True

        def _offer_clear_crash_dumps(self) -> None:
            """Fragt (im Main-Thread), ob der Crash-Dump-Ordner geleert werden soll.

            Läuft im Worker-Thread; der Dialog wird per wx.CallAfter in den
            Main-Thread delegiert und blockiert den Worker-Thread bis zur Antwort.
            """
            try:
                from .utils import get_data_dir
                crash_dir = os.path.join(get_data_dir(), 'crash_dumps')
                if not os.path.isdir(crash_dir):
                    return
                files = [f for f in os.listdir(crash_dir) if os.path.isfile(os.path.join(crash_dir, f))]
                if not files:
                    return
            except Exception:
                logger.exception('_offer_clear_crash_dumps: Crash-Dump-Ordner konnte nicht geprüft werden.')
                return

            result_holder: list = []
            event = threading.Event()

            def _ask():
                try:
                    style = wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION | wx.STAY_ON_TOP
                    dlg = wx.MessageDialog(
                        None,
                        f'Der Crash-Dump-Ordner enthält {len(files)} Datei(en).\n'
                        f'Ordner: {crash_dir}\n\n'
                        'Sollen die Crash-Dumps vor dem Update gelöscht werden?',
                        'Crash-Dumps bereinigen',
                        style,
                    )
                    try:
                        result_holder.append(dlg.ShowModal() == wx.ID_YES)
                    finally:
                        dlg.Destroy()
                except Exception:
                    logger.exception('_offer_clear_crash_dumps: Dialog-Fehler.')
                    result_holder.append(False)
                finally:
                    event.set()

            wx.CallAfter(_ask)
            event.wait()
            if result_holder and result_holder[0]:
                try:
                    removed = 0
                    for fname in files:
                        fpath = os.path.join(crash_dir, fname)
                        try:
                            os.remove(fpath)
                            removed += 1
                        except Exception:
                            logger.warning('Crash-Dump konnte nicht gelöscht werden: %s', fpath)
                    logger.info('Crash-Dump-Ordner bereinigt: %d Datei(en) gelöscht.', removed)
                except Exception:
                    logger.exception('_offer_clear_crash_dumps: Fehler beim Löschen.')

        def _install(self, version: Optional[str]) -> None:
            from . import update_check
            from .utils import get_data_dir

            atlogger_was_running = self._is_atlogger_running()
            if atlogger_was_running:
                # _install läuft im Worker-Thread – Dialog muss im Main-Thread erscheinen.
                result_holder: list = []
                event = threading.Event()

                def _ask():
                    result_holder.append(self._request_atlogger_close())
                    event.set()

                wx.CallAfter(_ask)
                event.wait()
                proceed = result_holder[0] if result_holder else False
                if not proceed:
                    logger.info('Update-Installation abgebrochen – Benutzer hat ATLogger nicht beendet.')
                    return

            # Anbieten, den Crash-Dump-Ordner vor dem Update zu leeren.
            self._offer_clear_crash_dumps()

            try:
                config = _load_config()
                update_check.apply_update(
                    config, get_data_dir(),
                    restart_tray=True,
                    restart_app=atlogger_was_running,
                )
            except SystemExit:
                raise
            except Exception:
                logger.exception('Update-Installation fehlgeschlagen.')

    def _ensure_app() -> 'wx.App':
        app = wx.App.Get()
        if app is None:
            app = wx.App(redirect=False)
        app.SetAppName(__app__)
        app.SetVendorName(__vendor__)
        return app


_TRAY_MUTEX_NAME = f'{__app__}TrayApp-SingleInstance-Mutex'


def _own_pid_chain() -> set[int]:
    """Liefert die eigene PID und alle Vorfahren-PIDs (Parent-Chain).

    Schützt davor, dass ein Wrapper-Prozess (z. B. ``uv``) fälschlicherweise
    als fremde Tray-Instanz erkannt und beendet wird.
    """
    import psutil
    own_pid = os.getpid()
    chain: set[int] = {own_pid}
    try:
        proc = psutil.Process(own_pid)
        for parent in proc.parents():
            chain.add(parent.pid)
    except Exception:
        pass  # Fallback: nur eigene PID
    return chain


def _find_tray_pids() -> list[int]:
    """Liefert PIDs aller laufenden ATLoggerTray-Prozesse (außer dem eigenen)."""
    import psutil
    exclude_pids = _own_pid_chain()
    pids: list[int] = []
    try:
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                pid = proc.info['pid']
                if pid in exclude_pids:
                    continue
                name = (proc.info['name'] or '').lower()
                cmdline = proc.info['cmdline'] or []
                cmdline_str = ' '.join(cmdline)
                # Gefrorene Variante: <App>Tray.exe (z. B. ATLogger-tuf7Tray.exe)
                if name == f'{__app__}Tray.exe'.lower():
                    pids.append(pid)
                # Quellcode-Variante: python.exe mit ATLoggerTray im Kommando
                elif name in ('python.exe', 'pythonw.exe') and 'ATLoggerTray' in cmdline_str:
                    pids.append(pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    except Exception:
        logger.exception('Konnte Tray-Prozesse nicht ermitteln.')
    return pids


def _terminate_existing_tray() -> None:
    """Beendet alle laufenden Tray-Instanzen (außer der eigenen)."""
    import psutil
    pids = _find_tray_pids()
    if not pids:
        return
    own_pid = os.getpid()
    # Sicherheitscheck: eigene PID niemals beenden
    pids = [p for p in pids if p != own_pid]
    if not pids:
        return
    logger.info('Beende %d vorhandene Tray-Instanz(en): %s', len(pids), pids)
    for pid in pids:
        try:
            proc = psutil.Process(pid)
            proc.terminate()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
        except Exception:
            logger.exception('Konnte Prozess %d nicht beenden.', pid)
    # Kurz warten, damit die Prozesse sich beenden können.
    gone, alive = psutil.wait_procs([psutil.Process(p) for p in pids
                                     if psutil.pid_exists(p)], timeout=3)
    for proc in alive:
        try:
            proc.kill()
        except Exception:
            pass


def _acquire_tray_mutex():
    """Erstellt einen benannten Windows-Mutex für Single-Instance-Erkennung.

    Gibt das Mutex-Handle zurück (muss am Leben gehalten werden) oder ``None``
    wenn kein Mutex erstellt werden konnte (Nicht-Windows-Plattform).
    """
    if sys.platform != 'win32':
        return None
    try:
        import ctypes
        handle = ctypes.windll.kernel32.CreateMutexW(None, True, _TRAY_MUTEX_NAME)
        last_err = ctypes.windll.kernel32.GetLastError()
        if last_err == 183:  # ERROR_ALREADY_EXISTS
            # Mutex existiert bereits → andere Instanz läuft
            ctypes.windll.kernel32.CloseHandle(handle)
            return None
        return handle
    except Exception:
        logger.exception('Konnte Tray-Mutex nicht erstellen.')
        return None


def _release_tray_mutex(handle) -> None:
    """Gibt den Mutex wieder frei."""
    if handle is None or sys.platform != 'win32':
        return
    try:
        import ctypes
        ctypes.windll.kernel32.ReleaseMutex(handle)
        ctypes.windll.kernel32.CloseHandle(handle)
    except Exception:
        logger.exception('Konnte Tray-Mutex nicht freigeben.')


def main(argv: Optional[list[str]] = None) -> int:
    """Einstiegspunkt für die Tray-Anwendung."""
    import argparse
    parser = argparse.ArgumentParser(description='ATLogger Tray-Dienst')
    parser.add_argument('--debug', action='store_true', help='Debug-Logging aktivieren')
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format='%(asctime)s - %(levelname)s - %(name)s - %(message)s',
    )
    if not _WX_AVAILABLE:
        logger.error('wxPython ist nicht verfügbar – Tray-Dienst kann nicht starten.')
        return 1

    # Single-Instance: vorhandene Instanz(en) beenden, dann Mutex sichern.
    _terminate_existing_tray()
    mutex = _acquire_tray_mutex()
    # Mutex konnte nicht erstellt werden (z. B. Nicht-Windows) – trotzdem starten.
    logger.debug('Tray-Mutex erworben: %s', mutex is not None)

    # AppUserModelID vor dem Erstellen der App/Icons setzen, damit Windows
    # Toast-Benachrichtigungen korrekt der Anwendung zuordnet.
    _set_app_user_model_id()
    try:
        app = _ensure_app()
        # TaskBarIcon am Leben halten, solange die App läuft.
        app._tray_icon = UpdateTaskBarIcon()  # type: ignore[attr-defined]
        app.MainLoop()
    except Exception:
        logger.exception('Tray-Dienst: Unbehandelte Ausnahme beim Start.')
        return 1
    finally:
        _release_tray_mutex(mutex)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
