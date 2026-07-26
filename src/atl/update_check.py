# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

"""Update-Check-Logik für ATLogger.

Dieses Modul kapselt die Prüfung auf neue Programmversionen über die
tufup-Repository-Infrastruktur. Es ist bewusst frei von harten
GUI-/wx-Abhängigkeiten, damit es auch vom Hintergrund-Dienst und aus
Unit-Tests heraus benutzt werden kann.

Die eigentliche Steuerung erfolgt über die Benutzer-Einstellungen in der
``Config`` (``update_check``, ``update_interval``, ``update_beta``,
``last_update_check``). Alle Funktionen sind defensiv implementiert: bei
fehlender Netzwerkverbindung oder Fehlern wird ``None`` bzw. ``False``
zurückgegeben, ohne eine Exception nach außen zu reichen.
"""

from __future__ import annotations

import logging
import os
import shutil
import socket
from datetime import datetime, timezone
from typing import Any, Optional, NamedTuple
from urllib.parse import urlparse

from . import __app__, __channel__, __version__

logger = logging.getLogger(__name__)

# Unterverzeichnis im Daten-/Cache-Verzeichnis für den Update-Client.
UPDATE_CACHE_DIRNAME = 'update-cache'


class UpdateCandidate(NamedTuple):
    """Eine zur Installation verfügbare Update-Version eines Kanals.

    ``version``  – Versionsnummer als String (z. B. ``'4.0.153'``).
    ``use_beta`` – ``True``, wenn die Version aus dem Beta-Repo stammt und
                   folglich über den Beta-Kanal installiert werden muss.
    ``channel``  – sprechende Kanal-Bezeichnung (``'stable'`` / ``'beta'``)
                   für Anzeige/Logging.
    """

    version: str
    use_beta: bool
    channel: str


def _version_gt(a: Any, b: Any) -> bool:
    """True, wenn Version ``a`` echt neuer ist als Version ``b`` (PEP 440)."""
    try:
        from packaging.version import Version

        return Version(str(a)) > Version(str(b))
    except Exception:
        return str(a) > str(b)


# Mapping der in der GUI angebotenen Intervall-Bezeichnungen auf Sekunden.
# ``Bei jedem Start`` entspricht 0 Sekunden -> der Check ist immer fällig.
_INTERVAL_SECONDS = {
    'Bei jedem Start': 0,
    '5 Minuten': 5 * 60,
    '15 Minuten': 15 * 60,
    '30 Minuten': 30 * 60,
    'Stündlich': 60 * 60,
    'Täglich': 24 * 60 * 60,
    'Wöchentlich': 7 * 24 * 60 * 60,
    'Monatlich': 30 * 24 * 60 * 60,
}
_DEFAULT_INTERVAL_SECONDS = _INTERVAL_SECONDS['Stündlich']

# Geordnete Liste der Intervall-Bezeichnungen für Menüs/Dialoge.
INTERVAL_CHOICES = [
    '5 Minuten',
    '15 Minuten',
    '30 Minuten',
    'Stündlich',
    'Täglich',
    'Wöchentlich',
    'Monatlich',
]


def interval_seconds(interval: Any) -> int:
    """Liefert das Prüfintervall in Sekunden für eine Intervall-Bezeichnung."""
    return _INTERVAL_SECONDS.get(str(interval or '').strip(), _DEFAULT_INTERVAL_SECONDS)


def _parse_timestamp(value: Any) -> Optional[datetime]:
    """Parst einen gespeicherten ISO-Zeitstempel; ``None`` bei Fehler/leer."""
    text = str(value or '').strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _now(now: Optional[datetime] = None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc)
    if now.tzinfo is None:
        return now.replace(tzinfo=timezone.utc)
    return now


def is_update_check_due(config: Any, now: Optional[datetime] = None, interval_override: Optional[int] = None) -> bool:
    """Prüft, ob ein Update-Check gemäß Einstellungen jetzt fällig ist.

    Berücksichtigt das „Nachholen": Wenn noch nie geprüft wurde (oder der
    Zeitstempel ungültig ist), gilt der Check als fällig. Andernfalls ist er
    fällig, sobald seit dem letzten Check mindestens das eingestellte
    Intervall verstrichen ist.
    """
    if not bool(getattr(config, 'update_check', True)):
        return False
    last = _parse_timestamp(getattr(config, 'last_update_check', ''))
    if last is None:
        # Noch nie (erfolgreich) geprüft -> nachholen.
        return True
    elapsed = (_now(now) - last).total_seconds()
    secs = interval_override if interval_override is not None else interval_seconds(getattr(config, 'update_interval', None))
    return elapsed >= secs


def mark_update_checked(config: Any, now: Optional[datetime] = None) -> None:
    """Speichert den Zeitpunkt des letzten Update-Checks in der Config."""
    config.last_update_check = _now(now).isoformat()
    save = getattr(config, 'save', None)
    if callable(save):
        try:
            save()
        except Exception:
            logger.exception('Konnte Config nach Update-Check nicht speichern.')


def _use_beta(config: Any) -> bool:
    """Ob der Beta-Kanal verwendet werden soll.

    Maßgeblich ist **ausschließlich** die Benutzer-Einstellung
    ``config.update_beta``. Der Build-``__channel__`` darf den Kanal *nicht*
    erzwingen – andernfalls würden auf einem Beta-Build Beta-Versionen auch
    dann gesucht und angeboten, wenn der Benutzer die Beta-Suche deaktiviert
    hat. Diese Funktion ist die *einzige* Stelle, an der der Kanal bestimmt
    wird, damit URL-, Root-Anker- und Cache-Auswahl garantiert zusammenpassen.
    """
    return bool(getattr(config, 'update_beta', True))


def _update_base_url(config: Any, use_beta: Optional[bool] = None) -> str:
    """Liefert die Repository-Basis-URL passend zum gewählten Kanal.

    ``use_beta`` kann explizit gesetzt werden, um gezielt die URL eines
    bestimmten Kanals zu erhalten (z. B. um Stable und Beta getrennt
    abzufragen). Ohne Angabe richtet sich der Kanal nach ``_use_beta``.
    """
    if use_beta is None:
        use_beta = _use_beta(config)
    if use_beta:
        return str(getattr(config, 'update_url_beta', '') or '').rstrip('/')
    return str(getattr(config, 'update_url', '') or '').rstrip('/')


def has_internet(config: Any = None, timeout: float = 3.0) -> bool:
    """Prüft (best-effort), ob eine Internetverbindung zum Update-Server besteht.

    Es wird versucht, eine TCP-Verbindung zum Host der Update-URL aufzubauen.
    Schlägt dies fehl, wird ein generischer Fallback-Host kontaktiert.
    """
    hosts: list[tuple[str, int]] = []
    if config is not None:
        base = _update_base_url(config)
        parsed = urlparse(base)
        if parsed.hostname:
            port = parsed.port or (443 if parsed.scheme == 'https' else 80)
            hosts.append((parsed.hostname, port))
    # Fallbacks (robuste, weit verfügbare Endpunkte).
    hosts.append(('atlogger.de', 443))
    hosts.append(('1.1.1.1', 443))
    for host, port in hosts:
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except OSError:
            continue
    return False


def _bundled_root_metadata(config: Any, use_beta: Optional[bool] = None) -> Optional[str]:
    """Pfad zur mitgelieferten TUF-Root-Metadatendatei (Kanal-abhängig).

    Der Anker muss zum tatsächlich abgefragten Kanal passen (siehe
    ``_use_beta``); andernfalls würden Beta-Metadaten gegen den Stable-Root
    geprüft und die Signaturprüfung schlägt fehl (``timestamp was signed by
    0/1 keys``). ``use_beta`` kann explizit gesetzt werden, um gezielt den
    Anker eines Kanals zu erhalten.
    """
    base_dir = os.path.dirname(os.path.abspath(__file__))
    if use_beta is None:
        use_beta = _use_beta(config)
    filename = 'root-beta.json' if use_beta else 'root.json'
    path = os.path.join(base_dir, filename)
    if os.path.exists(path):
        return path
    fallback = os.path.join(base_dir, 'root.json')
    return fallback if os.path.exists(fallback) else None


def _prog_dir() -> str:
    import sys
    return os.path.dirname(os.path.abspath(sys.argv[0]))


def _exe_product_version(exe_path: str) -> Optional[str]:
    """Liest die ProductVersion aus den Windows-EXE-Eigenschaften.

    Verwendet die Win32-API ``GetFileVersionInfo``.  Gibt ``None`` zurück,
    wenn die Datei nicht existiert oder keine Versionsinformation enthält.
    """
    try:
        from win32api import GetFileVersionInfo, LOWORD, HIWORD
    except ImportError:
        return None
    try:
        info = GetFileVersionInfo(exe_path, '\\')
    except Exception:
        return None
    ms = info.get('ProductVersionMS')
    ls = info.get('ProductVersionLS')
    if ms is None or ls is None:
        return None
    version = f'{HIWORD(ms)}.{LOWORD(ms)}.{HIWORD(ls)}'
    patch2 = LOWORD(ls)
    if patch2:
        version += f'.{patch2}'
    return version


def _installed_version() -> str:
    """Ermittelt die Version der installierten ATLogger-Anwendung.

    Prüft zuerst die *ProductVersion* aus den EXE-Eigenschaften von
    ``ATLogger.exe``, dann ``version.txt`` im Programmverzeichnis.
    Ist beides nicht verfügbar (z.B. im Entwicklungsmodus), wird
    ``__version__`` als Fallback verwendet.
    """
    # 1. ProductVersion aus ATLogger.exe
    exe_path = os.path.join(_prog_dir(), f'{__app__}.exe')
    ver = _exe_product_version(exe_path)
    if ver:
        return ver

    # 2. version.txt (Fallback für ältere Installationen)
    version_file = os.path.join(_prog_dir(), 'version.txt')
    try:
        with open(version_file, encoding='utf-8') as fh:
            version = fh.read().strip()
            if version:
                return version
    except OSError:
        pass

    # 3. Im-Speicher-Version (Entwicklungsmodus)
    return __version__


def build_client(config: Any, data_dir: str, use_beta: Optional[bool] = None):
    """Baut einen tufup-Client auf. Gibt ``None`` zurück, wenn nicht möglich.

    ``use_beta`` kann explizit gesetzt werden, um gezielt einen Client für
    einen bestimmten Kanal (Stable oder Beta) aufzubauen – URL, Root-Anker und
    Cache-Verzeichnis richten sich dann nach diesem Kanal. Ohne Angabe richtet
    sich der Kanal nach ``_use_beta(config)``.
    """
    try:
        import pathlib

        from tufup.client import Client
    except Exception:
        logger.warning('tufup ist nicht verfügbar – Update-Check übersprungen.')
        return None

    if use_beta is None:
        use_beta = _use_beta(config)

    base_url = _update_base_url(config, use_beta)
    if not base_url:
        logger.warning('Keine Update-URL konfiguriert – Update-Check übersprungen.')
        return None

    # Cache pro Kanal trennen, damit ein Kanalwechsel nicht den bereits
    # abgelegten (dann falschen) Root-Anker wiederverwendet.
    cache_name = UPDATE_CACHE_DIRNAME + ('-beta' if use_beta else '')
    cache_dir = os.path.join(data_dir, cache_name)
    metadata_dir = os.path.join(cache_dir, 'metadata')
    target_dir = os.path.join(cache_dir, 'targets')
    os.makedirs(metadata_dir, exist_ok=True)
    os.makedirs(target_dir, exist_ok=True)

    # Beim ersten Lauf muss eine vertrauenswürdige root.json vorhanden sein.
    root_dest = os.path.join(metadata_dir, 'root.json')
    bootstrapped_from = None
    if not os.path.exists(root_dest):
        bundled = _bundled_root_metadata(config, use_beta)
        if not bundled:
            logger.warning('Keine root.json gefunden – Update-Check übersprungen.')
            return None
        shutil.copyfile(bundled, root_dest)
        bootstrapped_from = bundled

    current_version = _installed_version()
    metadata_base_url = f'{base_url}/metadata/'
    target_base_url = f'{base_url}/targets/'
    # Diagnose-Ausgabe: exakt die Werte, mit denen der Client arbeitet
    # (App-Name, installierte Version, Kanal, Server/URL-Pfade, Cache, Anker).
    logger.info(
        'Update-Client-Konfiguration: app_name=%s, aktuelle_version=%s, '
        'kanal=%s, __channel__=%s, __app__=%s, __version__=%s, '
        'basis_url=%s, metadata_url=%s, targets_url=%s, cache_dir=%s, '
        'root_anker=%s (%s)',
        __app__,
        current_version,
        'beta' if use_beta else 'stable',
        __channel__,
        __app__,
        __version__,
        base_url,
        metadata_base_url,
        target_base_url,
        cache_dir,
        os.path.basename(bootstrapped_from) if bootstrapped_from else '(bereits im Cache)',
        bootstrapped_from if bootstrapped_from else root_dest,
    )

    try:
        return Client(
            app_name=__app__,
            app_install_dir=pathlib.Path(_prog_dir()),
            current_version=current_version,
            metadata_dir=pathlib.Path(metadata_dir),
            metadata_base_url=metadata_base_url,
            target_dir=pathlib.Path(target_dir),
            target_base_url=target_base_url,
            refresh_required=False,
        )
    except Exception:
        logger.exception('tufup-Client konnte nicht erstellt werden.')
        return None


def _log_available_targets(client: Any) -> None:
    """Protokolliert (best-effort) die auf dem Server sichtbaren Ziel-Archive.

    Bildet die tufup-Auswahllogik nach: Ziel-Archive werden nach *Name*
    (``current_archive.name``, entspricht dem übergebenen App-Namen) und einer
    *höheren Version* als der aktuell installierten gefiltert. Die Ausgabe zeigt
    das installierte Archiv, alle vom Server angebotenen Target-Namen, das
    neueste passende Archiv sowie die Anzahl echter Neuerungen. So lassen sich
    Namens-, Kanal- oder Versions-Diskrepanzen erkennen, wenn kein Update
    gefunden wird.
    """
    try:
        cur = client.current_archive
        cur_name = cur.name
        cur_version = cur.version
        cur_str = f'{cur.name} {cur.version} ({cur.filename})'
    except Exception as exc:  # current_archive kann bei fehlendem Archiv werfen
        cur_name = None
        cur_version = None
        cur_str = f'(nicht ermittelbar: {exc})'
    try:
        metas = list(client.trusted_target_metas)
    except Exception:
        logger.info('Update-Diagnose: konnte Server-Targets nicht auflisten.')
        return
    names = sorted({getattr(m, 'name', '?') for m in metas})
    archives = [
        m for m in metas
        if getattr(m, 'is_archive', False) and getattr(m, 'name', None) == cur_name
    ]
    archives.sort(key=lambda m: m.version)
    latest = archives[-1] if archives else None
    newer = [m for m in archives if cur_version is not None and m.version > cur_version]
    logger.info(
        'Update-Diagnose: filter_name=%s, installiertes_archiv=%s, '
        'targets_gesamt=%d, target_namen=%s, passende_archive=%d, '
        'neuestes_passendes_archiv=%s, echte_neuere_archive=%d',
        cur_name,
        cur_str,
        len(metas),
        names,
        len(archives),
        f'{latest.name} {latest.version}' if latest is not None else '(keins)',
        len(newer),
    )


def _channel_new_version(config: Any, data_dir: str, use_beta: bool) -> tuple[bool, Optional[str]]:
    """Fragt genau *einen* Kanal ab (Stable oder Beta).

    Gibt ``(contacted, version)`` zurück: ``contacted`` ist ``True``, wenn der
    Server erfolgreich kontaktiert wurde (auch wenn kein Update vorliegt);
    ``version`` ist die Versionsnummer der neuesten verfügbaren (neueren)
    Version als String oder ``None``. Für den Stable-Kanal wird ``pre=None``
    verwendet, für Beta ``pre='b'`` (schließt Vorabversionen ein).
    """
    client = build_client(config, data_dir, use_beta=use_beta)
    if client is None:
        return False, None

    use_beta = bool(getattr(config, 'update_beta', True)) or __channel__ == 'beta'
    pre = 'b' if use_beta else None
    logger.info(
        'Update-Check: suche nach Updates (kanal=%s, pre=%r, aktuelle_version=%s).',
        'beta' if use_beta else 'stable', pre, _installed_version(),
    )
    try:
        new_archive = client.check_for_updates(pre=pre)
    except SystemExit:
        # tufup kann bei "refresh_required" sys.exit() aufrufen; hier abfangen.
        logger.warning('Update-Check abgebrochen (refresh erforderlich).')
        return False, None
    except Exception:
        logger.exception('Update-Check (%s) fehlgeschlagen.', 'beta' if use_beta else 'stable')
        return False, None
    _log_available_targets(client)

    if new_archive is None:
        logger.info('Kein neues Update verfügbar (kanal=%s).', 'beta' if use_beta else 'stable')
        return True, None

    version = str(getattr(new_archive, 'version', '') or '')
    logger.info(
        'Neue Version verfügbar: %s (kanal=%s, archiv=%s).',
        version, 'beta' if use_beta else 'stable', getattr(new_archive, 'name', '?'),
    )
    return True, version


def find_update_candidates(config: Any, data_dir: str, mark=None) -> list[UpdateCandidate]:
    """Ermittelt die dem Benutzer anzubietenden Update-Versionen.

    Der **Stable-Kanal wird immer** geprüft. Ist der Beta-Kanal aktiviert
    (``_use_beta``), wird **zusätzlich** der Beta-Kanal geprüft. Werden auf
    beiden Kanälen neue Versionen gefunden, werden **beide** angeboten, sofern
    die Beta-Version echt neuer ist als die neueste Stable-Version; andernfalls
    wird nur die Stable-Version angeboten. Wird nur auf einem Kanal etwas
    gefunden, wird diese eine Version angeboten.

    ``mark`` ist ein optionaler Callback (z. B. ``mark_update_checked``), der
    einmalig aufgerufen wird, sobald mindestens ein Kanal erfolgreich
    kontaktiert wurde.
    """
    contacted = False

    # Stable immer prüfen.
    s_ok, stable_ver = _channel_new_version(config, data_dir, use_beta=False)
    contacted = contacted or s_ok

    # Beta nur zusätzlich prüfen, wenn der Beta-Kanal aktiviert ist.
    beta_ver: Optional[str] = None
    if _use_beta(config):
        b_ok, beta_ver = _channel_new_version(config, data_dir, use_beta=True)
        contacted = contacted or b_ok

    if contacted and mark is not None:
        try:
            mark(config)
        except Exception:
            logger.exception('Konnte Update-Check-Zeitstempel nicht speichern.')

    stable_c = UpdateCandidate(stable_ver, False, 'stable') if stable_ver else None
    beta_c = UpdateCandidate(beta_ver, True, 'beta') if beta_ver else None

    if stable_c and beta_c:
        # Beide anbieten – aber nur, wenn die Beta-Version echt neuer ist.
        if _version_gt(beta_c.version, stable_c.version):
            logger.info(
                'Update-Kandidaten: Stable %s und Beta %s (Beta neuer).',
                stable_c.version, beta_c.version,
            )
            return [stable_c, beta_c]
        logger.info(
            'Update-Kandidaten: nur Stable %s (Beta %s nicht neuer).',
            stable_c.version, beta_c.version,
        )
        return [stable_c]
    if stable_c:
        logger.info('Update-Kandidaten: nur Stable %s.', stable_c.version)
        return [stable_c]
    if beta_c:
        logger.info('Update-Kandidaten: nur Beta %s.', beta_c.version)
        return [beta_c]
    return []


def check_for_update(config: Any, data_dir: str) -> Optional[str]:
    """Führt den eigentlichen Update-Check durch (konfigurierter Kanal).

    Gibt die Versionsnummer einer verfügbaren neuen Version als String zurück
    oder ``None``, wenn kein Update verfügbar ist bzw. der Check nicht
    durchgeführt werden konnte. Bei einem (auch erfolglosen) Netzwerkkontakt
    wird der Zeitstempel ``last_update_check`` aktualisiert.
    """
    contacted, version = _channel_new_version(config, data_dir, _use_beta(config))
    if contacted:
        # Erfolgreich kontaktiert -> Zeitstempel merken (auch wenn kein Update).
        mark_update_checked(config)
    return version


# ----------------------------------------------------------------------
# Auto-Check-Schalter und ignorierte Versionen (für Tray-App)
# ----------------------------------------------------------------------

def _save_config(config: Any) -> None:
    save = getattr(config, 'save', None)
    if callable(save):
        try:
            save()
        except Exception:
            logger.exception('Konnte Config nicht speichern.')


def is_auto_check_enabled(config: Any) -> bool:
    """True, wenn der automatische Update-Check aktiviert ist."""
    return bool(getattr(config, 'update_check', True))


def set_auto_check(config: Any, enabled: bool) -> bool:
    """Aktiviert/Deaktiviert den automatischen Update-Check und speichert."""
    config.update_check = bool(enabled)
    _save_config(config)
    return config.update_check


def is_beta_enabled(config: Any) -> bool:
    """True, wenn der Beta-Kanal für die Update-Suche aktiviert ist."""
    return bool(getattr(config, 'update_beta', True))


def set_beta_enabled(config: Any, enabled: bool) -> bool:
    """Aktiviert/Deaktiviert den Beta-Kanal für die Update-Suche und speichert.

    Der Beta-Kanal wird von ATLogger und Tray-App gemeinsam genutzt
    (``config.update_beta``). URL-, Root-Anker- und Cache-Auswahl richten sich
    einheitlich nach dieser Einstellung (siehe ``_use_beta``).
    """
    config.update_beta = bool(enabled)
    _save_config(config)
    return config.update_beta


def get_check_interval(config: Any) -> str:
    """Liefert die aktuelle Intervall-Bezeichnung aus der Config."""
    val = str(getattr(config, 'update_interval', '') or '').strip()
    if val in _INTERVAL_SECONDS:
        return val
    return 'Täglich'


def set_check_interval(config: Any, interval: str) -> None:
    """Setzt das Check-Intervall und speichert die Config."""
    if interval not in _INTERVAL_SECONDS:
        interval = 'Täglich'
    config.update_interval = interval
    _save_config(config)


# ----------------------------------------------------------------------
# Tray-spezifische Varianten (unabhängig von ATLogger.exe-Einstellungen)
# ----------------------------------------------------------------------

def tray_is_auto_check_enabled(config: Any) -> bool:
    """True, wenn der automatische Update-Check der Tray-App aktiviert ist."""
    return bool(getattr(config, 'tray_update_check', True))


def tray_set_auto_check(config: Any, enabled: bool) -> bool:
    """Aktiviert/Deaktiviert den automatischen Update-Check der Tray-App."""
    config.tray_update_check = bool(enabled)
    _save_config(config)
    return config.tray_update_check


def tray_get_check_interval(config: Any) -> str:
    """Liefert die Intervall-Bezeichnung der Tray-App aus der Config."""
    val = str(getattr(config, 'tray_update_interval', '') or '').strip()
    if val in _INTERVAL_SECONDS:
        return val
    return 'Täglich'


def tray_set_check_interval(config: Any, interval: str) -> None:
    """Setzt das Check-Intervall der Tray-App und speichert die Config."""
    if interval not in _INTERVAL_SECONDS:
        interval = 'Täglich'
    config.tray_update_interval = interval
    _save_config(config)


def tray_is_update_check_due(config: Any, now: Optional[datetime] = None) -> bool:
    """Prüft, ob ein Update-Check der Tray-App jetzt fällig ist."""
    if not tray_is_auto_check_enabled(config):
        return False
    last = _parse_timestamp(getattr(config, 'tray_last_update_check', ''))
    if last is None:
        return True
    elapsed = (_now(now) - last).total_seconds()
    secs = interval_seconds(getattr(config, 'tray_update_interval', None))
    return elapsed >= secs


def tray_mark_update_checked(config: Any, now: Optional[datetime] = None) -> None:
    """Speichert den Zeitpunkt des letzten Tray-Update-Checks in der Config."""
    config.tray_last_update_check = _now(now).isoformat()
    save = getattr(config, 'save', None)
    if callable(save):
        try:
            save()
        except Exception:
            logger.exception('Konnte Config nach Tray-Update-Check nicht speichern.')


def tray_find_update_candidates(config: Any, data_dir: str) -> list[UpdateCandidate]:
    """Ermittelt für die Tray-App die anzubietenden Update-Versionen.

    Wie ``find_update_candidates`` (Stable immer, Beta zusätzlich falls aktiv),
    aber der Zeitstempel wird in ``tray_last_update_check`` geschrieben und vom
    Benutzer ignorierte Versionen werden herausgefiltert.
    """
    candidates = find_update_candidates(
        config, data_dir, mark=tray_mark_update_checked
    )
    result = [c for c in candidates if not is_version_ignored(config, c.version)]
    if len(result) != len(candidates):
        logger.info(
            'Tray: %d Kandidat(en) wegen Ignorier-Liste ausgefiltert.',
            len(candidates) - len(result),
        )
    return result


def tray_check_for_update(config: Any, data_dir: str) -> Optional[str]:
    """Führt den Update-Check für die Tray-App durch (nur konfigurierter Kanal).

    Wie ``check_for_update``, schreibt den Zeitstempel aber in
    ``tray_last_update_check`` statt ``last_update_check``, damit die
    Tray-App unabhängig von ATLogger.exe arbeitet. Für die Mehr-Kanal-Auswahl
    (Stable *und* Beta) nutzt die Tray-App ``tray_find_update_candidates``.
    """
    contacted, version = _channel_new_version(config, data_dir, _use_beta(config))
    if contacted:
        # Erfolgreich kontaktiert -> Tray-Zeitstempel merken (auch wenn kein Update).
        tray_mark_update_checked(config)
    return version


def is_version_ignored(config: Any, version: Any) -> bool:
    """True, wenn die angegebene Version vom Benutzer ignoriert wurde."""
    version = str(version or '').strip()
    if not version:
        return False
    ignored = getattr(config, 'ignored_versions', None) or []
    return version in {str(v).strip() for v in ignored}


def ignore_version(config: Any, version: Any) -> bool:
    """Merkt sich eine Version als ignoriert (kein erneuter Hinweis)."""
    version = str(version or '').strip()
    if not version:
        return False
    ignored = list(getattr(config, 'ignored_versions', None) or [])
    if version in {str(v).strip() for v in ignored}:
        return False
    ignored.append(version)
    config.ignored_versions = ignored
    _save_config(config)
    return True


def _restart_batch_template(restart_tray: bool = False, restart_app: bool = True) -> tuple[str, dict]:
    """Liefert ein Windows-Batch-Template, das nach dem Kopieren ATLogger (optional) startet.

    Wenn ``restart_tray`` gesetzt ist, wird zusätzlich die TrayApp neu gestartet.
    Wenn ``restart_app`` False ist, wird ATLogger nach dem Update *nicht* gestartet.

    Vor dem Kopieren wird ATLoggerTray.exe per taskkill beendet, damit robocopy
    die Datei nicht gesperrt vorfindet (die TrayApp ruft sys.exit auf, ist aber
    ggf. noch nicht vollständig beendet, wenn das Batch-Skript startet).
    """
    from tufup.utils.platform_specific import (
        WIN_BATCH_DELETE_SELF,
        WIN_BATCH_TEMPLATE,
    )

    app_exe = os.path.join(_prog_dir(), f'{__app__}.exe')
    tray_exe = os.path.join(_prog_dir(), f'{__app__}Tray.exe')

    # Vor dem Kopieren sicherstellen, dass ATLoggerTray.exe nicht mehr läuft.
    kill_tray_block = (
        'echo Beende {tray_exe_name}...\n'
        'taskkill /F /IM "{tray_exe_name}" > nul 2>&1\n'
        'timeout /t 2 /nobreak > nul\n'
    )

    # Nach dem Kopieren ATLogger.exe und/oder TrayApp optional neu starten.
    app_line = 'start "" "{app_exe}"\n' if restart_app else ''
    tray_line = 'start "" "{tray_exe}"\n' if restart_tray else ''
    restart_block = ('echo Starte {app_name}...\n' + app_line + tray_line) if (restart_app or restart_tray) else ''

    template = WIN_BATCH_TEMPLATE.replace(
        'echo Moving app files...',
        kill_tray_block + 'echo Moving app files...',
    ).replace(
        '{delete_self}',
        restart_block + '{delete_self}',
    )
    extra = {
        'app_name': __app__,
        'app_exe': app_exe,
        'tray_exe_name': f'{__app__}Tray.exe',
    }
    if restart_tray:
        extra['tray_exe'] = tray_exe
    return template, extra


def apply_update(config: Any, data_dir: str, as_admin: bool = True, restart_tray: bool = False, restart_app: bool = True, use_beta: Optional[bool] = None) -> bool:
    """Lädt das verfügbare Update herunter und installiert es.

    Bei Erfolg verlässt der aktuelle Prozess die Anwendung (tufup ruft intern
    ``sys.exit(0)`` auf, nachdem das Installations-Batch gestartet wurde).
    ATLogger wird nur neu gestartet, wenn ``restart_app=True`` (Standard).
    Gibt ``False`` zurück, wenn kein Update verfügbar ist oder der Vorgang
    nicht eingeleitet werden konnte.

    ``use_beta`` bestimmt, aus welchem Kanal/Repo installiert wird. Ohne Angabe
    richtet sich der Kanal nach ``_use_beta(config)``. Der Tray übergibt hier
    gezielt den Kanal der vom Benutzer ausgewählten Version.
    """
    if use_beta is None:
        use_beta = _use_beta(config)

    client = build_client(config, data_dir, use_beta=use_beta)
    if client is None:
        return False

    use_beta = bool(getattr(config, 'update_beta', True)) or __channel__ == 'beta'
    pre = 'b' if use_beta else None
    try:
        if client.check_for_updates(pre=pre) is None:
            logger.info('Kein Update zum Installieren verfügbar.')
            return False
    except SystemExit:
        logger.warning('Update-Installation abgebrochen (refresh erforderlich).')
        return False
    except Exception:
        logger.exception('Update-Prüfung vor Installation fehlgeschlagen.')
        return False

    try:
        batch_template, extra_kwargs = _restart_batch_template(restart_tray=restart_tray, restart_app=restart_app)
        client.download_and_apply_update(
            skip_confirmation=True,
            as_admin=as_admin,
            batch_template=batch_template,
            batch_template_extra_kwargs=extra_kwargs,
        )
        return True
    except SystemExit:
        # Erwarteter, sauberer Prozess-Exit nach dem Start des Batch-Skripts.
        raise
    except Exception:
        logger.exception('Update-Installation fehlgeschlagen.')
        return False
