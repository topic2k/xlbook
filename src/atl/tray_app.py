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

Die reine Entscheidungslogik (``find_new_versions``) ist frei von
wx-Abhängigkeiten, damit sie aus Unit-Tests heraus prüfbar ist.
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading

from typing import Any, Optional

from . import __app__, __vendor__, __version__

logger = logging.getLogger(__name__)

# Intervall des Hintergrund-Timers in Millisekunden (stündlich). Der eigentliche
# Update-Check wird zusätzlich durch ``is_update_check_due`` reguliert.
_TIMER_INTERVAL_MS = 5 * 60 * 1000  # Timer feuert alle 5 Minuten
# Verzögerung für den ersten Lauf nach dem Start (Millisekunden).
_INITIAL_DELAY_MS = 20 * 1000


def find_new_versions(config: Any, data_dir: str) -> list:
    """Führt einen Mehr-Kanal-Update-Check durch und liefert die Kandidaten.

    Der **Stable-Kanal wird immer** geprüft; ist der Beta-Kanal aktiviert, wird
    **zusätzlich** Beta geprüft und – sofern die Beta-Version neuer als die
    neueste Stable-Version ist – werden **beide** Versionen zur Auswahl
    angeboten. Ignorierte Versionen werden herausgefiltert. Gibt eine Liste von
    ``update_check.UpdateCandidate`` zurück (leer, wenn kein Update vorliegt).
    wx-frei und damit testbar. Verwendet tray-spezifische Config-Schlüssel,
    damit das Intervall der Tray-App unabhängig von ATLogger.exe ist.
    """
    from . import update_check

    return update_check.tray_find_update_candidates(config, data_dir)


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
APP_USER_MODEL_ID = 'ATLogger Updater'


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


# Gruppe und Tags der Toasts. Sie erlauben es, eine bereits angezeigte bzw. ins
# Windows-Benachrichtigungs-Center (Action Center) verschobene Meldung gezielt
# wieder zu entfernen – ``win11toast.clear_toast`` benötigt dafür Tag *und*
# Gruppe.
TOAST_GROUP = 'ATLogger-Updates'
TOAST_TAG_UPDATE = 'update'
TOAST_TAG_CHOICE = 'update-choice'
TOAST_TAG_INFO = 'info'


def _dismiss_reason_is_user_canceled(dismissed: Any) -> bool:
    """Ob ein win11toast-``on_dismissed``-Ergebnis dem Schließen per X-Button
    entspricht (``ToastDismissalReason.USER_CANCELED`` hat den Wert 0).

    ``dismissed`` ist die Liste, in der der ``on_dismissed``-Callback seine
    Argumente sammelt; win11toast ruft den Callback mit einem Tupel
    ``(reason,)`` auf (z. B. ``(<ToastDismissalReason.USER_CANCELED: 0>,)``).
    """
    if not dismissed:
        return False
    args = dismissed[0]
    if isinstance(args, (tuple, list)):
        reason = args[0] if args else None
    else:
        reason = args
    if reason is None:
        return False
    try:
        return int(getattr(reason, 'value', reason)) == 0
    except (TypeError, ValueError):
        return False


def _clear_toast(tag: str, group: str) -> None:
    """Entfernt eine Benachrichtigung wieder aus dem Windows-Benachrichtigungs-
    Center (Action Center).

    Wird genutzt, wenn der Benutzer eine Meldung per X-Button schließt: ohne
    dies bliebe der Toast dort bestehen.

    Hinweis: ``win11toast.clear_toast`` ruft intern fälschlich
    ``history.remove(tag, group, app_id)`` auf – die WinRT-Methode ``remove``
    akzeptiert aber nur ein Argument (``tag``); das führt zu
    ``TypeError: Invalid parameter count``. Für Tag + Gruppe (+ App-ID) ist
    ``remove_grouped_tag_with_id`` bzw. ``remove_grouped_tag`` korrekt. Daher
    wird die WinRT-History-API hier direkt angesprochen.
    """
    try:
        from winrt.windows.ui.notifications import ToastNotificationManager

        history = ToastNotificationManager.history
        # Bevorzugt mit App-ID (drei Argumente), sonst ohne (zwei Argumente).
        remove_with_id = getattr(history, 'remove_grouped_tag_with_id', None)
        remove_no_id = getattr(history, 'remove_grouped_tag', None)
        if remove_with_id is not None:
            remove_with_id(tag, group, APP_USER_MODEL_ID)
        elif remove_no_id is not None:
            remove_no_id(tag, group)
        else:  # pragma: no cover - sehr alte winrt-Version
            raise AttributeError('remove_grouped_tag[_with_id] nicht verfügbar')
        logger.debug('_clear_toast: Toast tag=%r group=%r entfernt.', tag, group)
    except Exception:
        logger.exception(
            'Toast konnte nicht aus dem Benachrichtigungs-Center entfernt werden.'
        )


def _clear_toast_if_user_canceled(dismissed: Any, tag: str, group: str) -> bool:
    """Entfernt den Toast aus dem Benachrichtigungs-Center, falls er per
    X-Button (``USER_CANCELED``) geschlossen wurde. Gibt ``True`` zurück, wenn
    entfernt wurde."""
    if _dismiss_reason_is_user_canceled(dismissed):
        logger.debug(
            'Toast per X geschlossen – entferne Meldung aus dem '
            'Benachrichtigungs-Center (tag=%r, group=%r).', tag, group,
        )
        _clear_toast(tag, group)
        return True
    return False


try:
    import wx
    import wx.adv

    _WX_AVAILABLE = True
except Exception:  # pragma: no cover - nur ohne wx
    _WX_AVAILABLE = False


if _WX_AVAILABLE:

    # Menü-IDs
    ID_TOGGLE_AUTOCHECK = wx.NewIdRef()
    ID_TOGGLE_BETA = wx.NewIdRef()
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
            # Die vom Benutzer zur Installation ausgewählte Version (inkl. Kanal).
            self._pending_candidate: Optional[Any] = None
            self._icon = _load_icon()
            self._update_tooltip()

            self.Bind(wx.adv.EVT_TASKBAR_LEFT_DCLICK, self._on_start_atlogger)
            self.Bind(wx.EVT_MENU, self._on_toggle_autocheck, id=ID_TOGGLE_AUTOCHECK)
            self.Bind(wx.EVT_MENU, self._on_toggle_beta, id=ID_TOGGLE_BETA)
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
                beta_enabled = update_check.is_beta_enabled(config)

            except Exception:
                logger.exception('Konnte Tray-Update-Check-Status nicht ermitteln.')
                auto_enabled = False
                current_interval = 'Täglich'
                beta_enabled = False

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

            beta_item = menu.AppendCheckItem(
                ID_TOGGLE_BETA, 'Beta-Versionen einbeziehen'
            )
            try:
                beta_item.Check(beta_enabled)
            except Exception:
                pass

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

        def _on_toggle_beta(self, _event) -> None:
            from . import update_check

            try:
                config = _load_config()
                new_state = not update_check.is_beta_enabled(config)
                update_check.set_beta_enabled(config, new_state)
                # self._notify(
                #     f'{__app__} Updater',
                #     'Beta-Versionen werden '
                #     + ('einbezogen.' if new_state else 'nicht mehr einbezogen.'),
                # )
            except Exception:
                logger.exception('Beta-Kanal konnte nicht umgeschaltet werden.')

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
            candidates: list = []
            try:
                candidates = self._cycle(force)
            except Exception:
                logger.exception('Tray-Dienst: Hintergrund-Durchlauf fehlgeschlagen.')
            finally:
                self._busy = False
                logger.debug('_run_cycle: Zyklus beendet, kandidaten=%s.',
                             [f'{c.channel}:{c.version}' for c in candidates])
            wx.CallAfter(self._update_tooltip)
            if candidates:
                logger.debug('_run_cycle: %d Update-Kandidat(en) gefunden – präsentiere.',
                             len(candidates))
                wx.CallAfter(self._present_candidates, candidates)
            elif force:
                logger.debug('_run_cycle: Kein Update gefunden (force=True) – Info-Toast.')
                wx.CallAfter(
                    self._notify,
                    f'{__app__} Updater',
                    'Es ist kein neues Update verfügbar.',
                )

        def _cycle(self, force: bool) -> list:
            """Eigentliche Arbeit (läuft im Worker-Thread, kein wx).

            Gibt die Liste der anzubietenden Update-Kandidaten zurück (Stable
            und – falls aktiviert – zusätzlich Beta), oder eine leere Liste.
            """
            from . import update_check
            from .utils import get_data_dir

            config = _load_config()

            sentry_enabled = bool(
                getattr(config, 'sentry_error_reports_enabled', False)
            )
            auto_due = update_check.tray_is_update_check_due(config)
            update_now = force or auto_due

            if not sentry_enabled and not update_now:
                return []
            if not update_check.has_internet(config):
                logger.info('Tray-Dienst: keine Internetverbindung.')
                return []

            if sentry_enabled:
                _flush_sentry(config)

            if update_now:
                return find_new_versions(config, get_data_dir())
            return []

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
                    dismissed: list = []

                    def on_dismissed(args):
                        dismissed.append(args)

                    w11toast(
                        title, message, icon=icon, app_id=APP_USER_MODEL_ID,
                        on_dismissed=on_dismissed,
                        tag=TOAST_TAG_INFO, group=TOAST_GROUP,
                    )
                    # Per X geschlossene Meldung nicht im Benachrichtigungs-
                    # Center liegen lassen.
                    _clear_toast_if_user_canceled(
                        dismissed, TOAST_TAG_INFO, TOAST_GROUP
                    )
                except Exception:
                    logger.exception('Benachrichtigung konnte nicht angezeigt werden.')
            threading.Thread(target=_do, daemon=True).start()

        @staticmethod
        def _candidate_label(candidate: Any) -> str:
            """Sprechende Kanal-Bezeichnung eines Kandidaten ('Beta'/'Stable')."""
            return 'Beta' if getattr(candidate, 'use_beta', False) else 'Stable'

        def _present_candidates(self, candidates: list) -> None:
            """Präsentiert die gefundenen Update-Kandidaten (Main-Thread).

            Bei einer Version: normaler Update-Toast. Bei zwei Versionen
            (Stable + neuere Beta): Auswahl-Toast, damit der Benutzer
            entscheidet, welche Version installiert wird.
            """
            if not candidates:
                return
            if self._toast_active:
                logger.debug('_present_candidates: Toast bereits aktiv – übersprungen.')
                return
            if len(candidates) == 1:
                self._show_update_toast(candidates[0])
            else:
                self._show_choice_toast(candidates)

        def _show_update_toast(self, candidate: Any) -> None:
            if self._toast_active:
                logger.debug('_show_update_toast: Toast bereits aktiv – kein weiterer Toast für %s.', candidate)
                return
            self._pending_candidate = candidate
            self._toast_active = True
            logger.debug('_show_update_toast: Starte Toast-Thread für %s %s.',
                         self._candidate_label(candidate), candidate.version)
            # win11toast in eigenem Thread, damit der wx-MainLoop nicht blockiert.
            worker = threading.Thread(
                target=self._show_win11toast, args=(candidate,), daemon=True
            )
            worker.start()

        def _show_win11toast(self, candidate: Any) -> None:
            """Zeigt einen nativen Windows-11-Toast mit drei Schaltflächen.

            Läuft im Hintergrund-Thread (blockierend bis zur Nutzeraktion).
            """
            version = candidate.version
            label = self._candidate_label(candidate)
            logger.debug('_show_win11toast: Starte Toast für %s %s.', label, version)
            try:
                from win11toast import toast as w11toast

            except ImportError:
                logger.warning('win11toast nicht verfügbar – Fallback auf Dialog.')
                self._toast_active = False
                wx.CallAfter(self._prompt_install, candidate)
                return

            base_dir = os.path.dirname(os.path.abspath(__file__))
            icon_path = os.path.join(base_dir, 'images', 'Newsfire.ico')
            icon = (
                {'placement': 'appLogoOverride', 'src': icon_path}
                if os.path.exists(icon_path) else None
            )

            clicked: list = []
            dismissed: list = []

            def on_click(args):
                logger.debug('_show_win11toast: on_click aufgerufen mit args=%r.', args)
                clicked.append(args)

            def on_dismissed(args):
                logger.debug('_show_win11toast: on_dismissed aufgerufen mit args=%r.', args)
                dismissed.append(args)

            try:
                w11toast(
                    f'{__app__}: Update verfügbar',
                    f'Version {version} ({label}) steht zur Verfügung.',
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
                    on_dismissed=on_dismissed,
                    app_id=APP_USER_MODEL_ID,
                    tag=TOAST_TAG_UPDATE,
                    group=TOAST_GROUP,
                    scenario='reminder',  # länger sichtbar, bis Nutzer reagiert (nur Windows 11)
                )
            except Exception:
                logger.exception('win11toast konnte nicht angezeigt werden.')
                self._toast_active = False
                wx.CallAfter(self._prompt_install, candidate)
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
                # Schließt der Nutzer den Toast per X (USER_CANCELED), bleibt er
                # sonst im Benachrichtigungs-Center liegen – hier entfernen.
                _clear_toast_if_user_canceled(dismissed, TOAST_TAG_UPDATE, TOAST_GROUP)
            # 'später' oder kein Klick: pending_candidate bleibt erhalten

        def _show_choice_toast(self, candidates: list) -> None:
            """Startet den Auswahl-Toast bei mehreren verfügbaren Versionen."""
            if self._toast_active:
                logger.debug('_show_choice_toast: Toast bereits aktiv – übersprungen.')
                return
            self._toast_active = True
            logger.debug('_show_choice_toast: Starte Auswahl-Toast für %s.',
                         [f'{self._candidate_label(c)}:{c.version}' for c in candidates])
            worker = threading.Thread(
                target=self._show_choice_win11toast, args=(candidates,), daemon=True
            )
            worker.start()

        def _show_choice_win11toast(self, candidates: list) -> None:
            """Zeigt einen Toast mit einer Schaltfläche je Version + *Später*.

            Der Benutzer entscheidet, welche Version (Stable oder Beta)
            installiert wird. Läuft im Hintergrund-Thread.
            """
            stable_c = next((c for c in candidates if not c.use_beta), None)
            beta_c = next((c for c in candidates if c.use_beta), None)
            try:
                from win11toast import toast as w11toast
            except ImportError:
                logger.warning('win11toast nicht verfügbar – Fallback auf Auswahl-Dialog.')
                self._toast_active = False
                wx.CallAfter(self._prompt_choice, candidates)
                return

            base_dir = os.path.dirname(os.path.abspath(__file__))
            icon_path = os.path.join(base_dir, 'images', 'Newsfire.ico')
            icon = (
                {'placement': 'appLogoOverride', 'src': icon_path}
                if os.path.exists(icon_path) else None
            )

            buttons = [
                {'activationType': 'protocol', 'arguments': 'http:später',
                 'content': 'Später'},
            ]
            if stable_c is not None:
                buttons.append({
                    'activationType': 'protocol', 'arguments': 'http:install_stable',
                    'content': f'Stable {stable_c.version}',
                })
            if beta_c is not None:
                buttons.append({
                    'activationType': 'protocol', 'arguments': 'http:install_beta',
                    'content': f'Beta {beta_c.version}',
                })

            body_parts = []
            if stable_c is not None:
                body_parts.append(f'Stable {stable_c.version}')
            if beta_c is not None:
                body_parts.append(f'Beta {beta_c.version}')
            body = 'Verfügbar: ' + ' und '.join(body_parts) + '.\nBitte Version wählen.'

            clicked: list = []
            dismissed: list = []

            def on_click(args):
                logger.debug('_show_choice_win11toast: on_click args=%r.', args)
                clicked.append(args)

            def on_dismissed(args):
                logger.debug('_show_choice_win11toast: on_dismissed args=%r.', args)
                dismissed.append(args)

            try:
                w11toast(
                    f'{__app__}: Update verfügbar',
                    body,
                    icon=icon,
                    buttons=buttons,
                    on_click=on_click,
                    on_dismissed=on_dismissed,
                    app_id=APP_USER_MODEL_ID,
                    tag=TOAST_TAG_CHOICE,
                    group=TOAST_GROUP,
                    scenario='reminder',
                )
            except Exception:
                logger.exception('Auswahl-Toast konnte nicht angezeigt werden.')
                self._toast_active = False
                wx.CallAfter(self._prompt_choice, candidates)
                return

            action = clicked[0] if clicked else None
            if isinstance(action, dict):
                action = action.get('arguments')
            logger.debug('_show_choice_win11toast: Ausgewertete Aktion=%r.', action)
            self._toast_active = False
            if action == 'http:install_stable' and stable_c is not None:
                self._pending_candidate = stable_c
                wx.CallAfter(self._install_pending)
            elif action == 'http:install_beta' and beta_c is not None:
                self._pending_candidate = beta_c
                wx.CallAfter(self._install_pending)
            else:
                logger.debug('_show_choice_win11toast: Nutzer wählt Später (oder kein Klick).')
                # Per X geschlossene Meldung aus dem Benachrichtigungs-Center entfernen.
                _clear_toast_if_user_canceled(dismissed, TOAST_TAG_CHOICE, TOAST_GROUP)

        def _prompt_install(self, candidate: Any) -> None:
            """Fallback-Dialog falls win11toast nicht verfügbar ist.

            Zeigt drei Schaltflächen: *Installieren* (Ja), *Ignorieren*
            (Nein) und *Später* (Abbrechen).
            """
            if not candidate:
                return
            self._pending_candidate = candidate
            version = candidate.version
            label = self._candidate_label(candidate)
            style = wx.YES_NO | wx.CANCEL | wx.ICON_QUESTION | wx.STAY_ON_TOP
            dlg = wx.MessageDialog(
                None,
                f'Version {version} ({label}) steht zur Verfügung.\n\n'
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
                self._pending_candidate = candidate

        def _prompt_choice(self, candidates: list) -> None:
            """Fallback-Auswahldialog für mehrere Versionen (ohne win11toast)."""
            if not candidates:
                return
            choices = [
                f'{self._candidate_label(c)} {c.version}' for c in candidates
            ]
            dlg = wx.SingleChoiceDialog(
                None,
                'Es stehen mehrere Versionen zur Verfügung.\n'
                'Bitte wählen Sie die zu installierende Version:',
                f'{__app__}: Update verfügbar',
                choices,
            )
            try:
                result = dlg.ShowModal()
                selection = dlg.GetSelection()
            finally:
                dlg.Destroy()
            if result == wx.ID_OK and 0 <= selection < len(candidates):
                self._pending_candidate = candidates[selection]
                self._install_pending()

        def _install_pending(self) -> None:
            candidate = self._pending_candidate
            self._pending_candidate = None
            if not candidate:
                return
            worker = threading.Thread(
                target=self._install, args=(candidate,), daemon=True
            )
            worker.start()

        def _ignore_pending(self) -> None:
            from . import update_check

            candidate = self._pending_candidate
            self._pending_candidate = None
            if not candidate:
                return
            try:
                config = _load_config()
                update_check.ignore_version(config, candidate.version)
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

        def _install(self, candidate: Any) -> None:
            from . import update_check
            from .utils import get_data_dir

            if not candidate:
                return
            use_beta = bool(getattr(candidate, 'use_beta', False))
            logger.info('Installiere Update %s (kanal=%s).',
                        getattr(candidate, 'version', '?'),
                        'beta' if use_beta else 'stable')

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
                    use_beta=use_beta,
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
                # Gefrorene Variante: <App>Tray.exe (z. B. ATLoggerTray.exe)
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


def _tray_log_path() -> str:
    """Pfad der Tray-Logdatei (im lokalen Benutzer-Datenverzeichnis).

    Wird unabhängig von einer laufenden ``wx.App`` bestimmt, damit das Logging
    bereits vor dem Erstellen der App eingerichtet werden kann. Fällt auf das
    Temp-Verzeichnis zurück, falls ``%LOCALAPPDATA%`` nicht verfügbar ist.
    """
    base = os.environ.get('LOCALAPPDATA') or os.environ.get('APPDATA')
    if base:
        log_dir = os.path.join(base, __app__)
    else:
        import tempfile
        log_dir = os.path.join(tempfile.gettempdir(), __app__)
    return os.path.join(log_dir, f'{__app__}Tray.log')


def _configure_logging(debug: bool) -> Optional[str]:
    """Richtet das Logging ein.

    Bei aktiviertem ``--debug`` wird zusätzlich zum Stream-Handler ein
    rotierender ``FileHandler`` konfiguriert, damit die Ausgabe auch bei der
    gefrorenen (konsolenlosen) Variante persistent verfügbar ist. Gibt den Pfad
    der Logdatei zurück (oder ``None``, falls keine Datei angelegt wurde).
    """
    level = logging.DEBUG if debug else logging.INFO
    fmt = '%(asctime)s - %(levelname)s - %(name)s - %(message)s'
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    log_path: Optional[str] = None
    if debug:
        try:
            from logging.handlers import RotatingFileHandler

            log_path = _tray_log_path()
            os.makedirs(os.path.dirname(log_path), exist_ok=True)
            handlers.append(
                RotatingFileHandler(
                    log_path, maxBytes=1_000_000, backupCount=3, encoding='utf-8'
                )
            )
        except Exception:
            log_path = None
    logging.basicConfig(level=level, format=fmt, handlers=handlers)
    if debug and log_path:
        logger.info('Debug-Logging aktiv – Logdatei: %s', log_path)
    return log_path


def _open_log_folder(log_path: str) -> None:
    """Öffnet den Ordner der Logdatei im Explorer und markiert die Datei.

    Nutzt ``explorer /select,`` unter Windows (hebt die Datei hervor); fällt
    ansonsten auf ``os.startfile`` bzw. plattformspezifische Öffner zurück.
    """
    try:
        folder = os.path.dirname(log_path) or '.'
        if sys.platform == 'win32':
            if os.path.exists(log_path):
                subprocess.Popen(['explorer', '/select,', os.path.normpath(log_path)])
            else:
                os.startfile(folder)  # type: ignore[attr-defined]
        elif sys.platform == 'darwin':
            subprocess.Popen(['open', folder])
        else:
            subprocess.Popen(['xdg-open', folder])
    except Exception:
        logger.exception('Log-Ordner konnte nicht geöffnet werden.')


def _notify_debug_log_path(log_path: str) -> None:
    """Zeigt beim Start mit ``--debug`` einen kurzen Hinweis auf die Logdatei.

    In der gefrorenen (konsolenlosen) Variante ist ``sys.stderr`` nicht sichtbar,
    daher wird der Hinweis zusätzlich als nativer Windows-Toast angezeigt. Der
    Toast enthält eine Schaltfläche, um den Ordner der Logdatei zu öffnen.
    """
    def _do():
        try:
            from win11toast import toast as w11toast
            base_dir = os.path.dirname(os.path.abspath(__file__))
            icon_path = os.path.join(base_dir, 'images', 'Newsfire.ico')
            icon = (
                {'placement': 'appLogoOverride', 'src': icon_path}
                if os.path.exists(icon_path) else None
            )

            clicked: list = []

            def on_click(args):
                clicked.append(args)

            w11toast(
                f'{__app__} Updater – Debug aktiv',
                f'Debug-Log wird gespeichert unter:\n{log_path}',
                icon=icon, app_id=APP_USER_MODEL_ID,
                buttons=[
                    {'activationType': 'protocol',
                     'arguments': 'http:open_log_folder',
                     'content': 'Ordner öffnen'},
                ],
                on_click=on_click,
                tag=TOAST_TAG_INFO, group=TOAST_GROUP,
            )

            action = clicked[0] if clicked else None
            if isinstance(action, dict):
                action = action.get('arguments')
            if action == 'http:open_log_folder':
                _open_log_folder(log_path)
        except Exception:
            logger.exception('Debug-Log-Hinweis konnte nicht angezeigt werden.')
    threading.Thread(target=_do, daemon=True).start()


def main(argv: Optional[list[str]] = None) -> int:
    """Einstiegspunkt für die Tray-Anwendung."""
    import argparse
    parser = argparse.ArgumentParser(description='ATLogger Tray-Dienst')
    parser.add_argument('--debug', action='store_true', help='Debug-Logging aktivieren')
    args = parser.parse_args(argv)
    log_path = _configure_logging(args.debug)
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
        # Bei --debug einen sichtbaren Hinweis auf den Speicherort der Logdatei
        # anzeigen (in der gefrorenen Variante ist stderr nicht sichtbar).
        if args.debug and log_path:
            _notify_debug_log_path(log_path)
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
