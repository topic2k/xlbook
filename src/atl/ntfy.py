# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""
ntfy.sh Push-Benachrichtigungen für ATLogger.

Sendet Ereignisse als Push-Benachrichtigung an ein ntfy-Topic.
Kompatibel mit ntfy.sh (Cloud) und selbst gehosteten ntfy-Servern.
"""

import threading
import urllib.request
import urllib.error
from . import logger


PRIORITIES = ['min', 'low', 'default', 'high', 'urgent']
PRIORITY_LABELS = ['Minimal', 'Niedrig', 'Standard', 'Hoch', 'Dringend']

DEFAULT_SERVER = 'https://ntfy.sh'
DEFAULT_PRIORITY = 'default'


def send_notification(server: str, topic: str, title: str, message: str,
                      priority: str = DEFAULT_PRIORITY,
                      tags: list = None,
                      token: str = '',
                      username: str = '',
                      password: str = '') -> tuple[bool, str]:
    """
    Sendet eine Push-Benachrichtigung an ntfy.

    :param server:   ntfy-Server-URL, z. B. 'https://ntfy.sh'
    :param topic:    Kanal-Name (Topic)
    :param title:    Titel der Benachrichtigung
    :param message:  Nachrichtentext
    :param priority: Priorität ('min','low','default','high','urgent')
    :param tags:     Liste von ntfy-Tags (Emoji-Shortcuts möglich)
    :param token:    Optionaler Bearer-Token für geschützte Topics
    :return:         (success: bool, error_message: str)
    """
    server = server.rstrip('/')
    url = f'{server}/{topic}'

    headers = {
        'Priority': priority,
        'Content-Type': 'text/plain; charset=utf-8',
    }
    if title:
        headers['Title'] = title.encode('utf-8')
    if tags:
        headers['Tags'] = ','.join(tags)
    if username:
        import base64
        creds = base64.b64encode(f'{username}:{password}'.encode()).decode()
        headers['Authorization'] = f'Basic {creds}'
    elif token:
        headers['Authorization'] = f'Bearer {token}'

    try:
        data = message.encode('utf-8')
        req = urllib.request.Request(url, data=data, headers=headers, method='POST')
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status in (200, 201):
                return True, ''
            else:
                return False, f'HTTP {resp.status}'
    except urllib.error.HTTPError as e:
        return False, f'HTTP-Fehler {e.code}: {e.reason}'
    except urllib.error.URLError as e:
        return False, f'Verbindungsfehler: {e.reason}'
    except Exception as e:
        return False, str(e)


def send_notification_async(server: str, topic: str, title: str, message: str,
                             priority: str = DEFAULT_PRIORITY,
                             tags: list = None,
                             token: str = '',
                             username: str = '',
                             password: str = '') -> None:
    """Sendet eine Push-Benachrichtigung in einem Hintergrund-Thread (non-blocking)."""
    def _send():
        ok, err = send_notification(server, topic, title, message, priority, tags, token, username, password)
        if not ok:
            logger.warning(f'ntfy: Fehler beim Senden: {err}')

    t = threading.Thread(target=_send, daemon=True)
    t.start()


_MONTH_NAMES = [
    'Januar', 'Februar', 'März', 'April', 'Mai', 'Juni',
    'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'
]


def _humanize_value(val, humanize: bool = True) -> str:
    """
    Wandelt einen Entry-Wert in einen natürlich sprechbaren String um.
    Datumswerte (wx.DateTime oder datetime.date/datetime) werden als
    'heute', 'gestern', 'vorgestern' oder '<Tag>. <Monatsname> <Jahr>' ausgegeben.
    Zeitwerte (wx.DateTime mit gleicher Datumskomponente wie Datum) werden als HH:MM:SS ausgegeben.
    Alle anderen Werte werden mit str() konvertiert.
    """
    import datetime as _dt

    def _relative(delta, day, month, year):
        if humanize:
            if delta == 0:
                return 'heute'
            elif delta == 1:
                return 'gestern'
            elif delta == 2:
                return 'vorgestern'
        return f'{day}. {_MONTH_NAMES[month - 1]} {year}'

    # wx.DateTime
    try:
        import wx as _wx
        if isinstance(val, _wx.DateTime) and val.IsValid():
            py_date = _dt.date(val.GetYear(), val.GetMonth() + 1, val.GetDay())
            today = _dt.date.today()
            delta = (today - py_date).days
            return _relative(delta, py_date.day, py_date.month, py_date.year)
    except ImportError:
        pass

    # Python datetime / date
    if isinstance(val, _dt.datetime):
        py_date = val.date()
        today = _dt.date.today()
        delta = (today - py_date).days
        return _relative(delta, py_date.day, py_date.month, py_date.year)
    if isinstance(val, _dt.date):
        today = _dt.date.today()
        delta = (today - val).days
        return _relative(delta, val.day, val.month, val.year)

    # String-Datum im Format DD-MMM-YY oder DD-MMM-YYYY (z.B. NF3000: '05-Mrz-09')
    if isinstance(val, str):
        _MONTH_ABBR_DE = ['Jan', 'Feb', 'Mrz', 'Apr', 'Mai', 'Jun',
                          'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez']
        _MONTH_ABBR_EN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                          'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        import re as _re
        m = _re.match(r'^(\d{1,2})-([A-Za-zä-ü]{3})-(\d{2,4})\s*$', val.strip())
        if m:
            day_s, mon_s, year_s = m.group(1), m.group(2), m.group(3)
            try:
                day = int(day_s)
                year = int(year_s)
                if year < 100:
                    import datetime as _dt2
                    cy2 = _dt2.date.today().year % 100
                    year = year + 2000 if year <= cy2 else year + 1900
                mon_cap = mon_s.capitalize()
                if mon_cap in _MONTH_ABBR_DE:
                    month = _MONTH_ABBR_DE.index(mon_cap) + 1
                elif mon_cap in _MONTH_ABBR_EN:
                    month = _MONTH_ABBR_EN.index(mon_cap) + 1
                else:
                    month = None
                if month:
                    import datetime as _dt2
                    py_date = _dt2.date(year, month, day)
                    today = _dt2.date.today()
                    delta = (today - py_date).days
                    return _relative(delta, day, month, year)
            except (ValueError, IndexError):
                pass

    return str(val)


def _format_time(val) -> str:
    """Gibt die Zeitkomponente als natürlich sprechbaren String zurück, z.B. '8 Uhr 5 und 30 Sekunden'."""
    import datetime as _dt

    def _to_spoken(h, mi, s):
        parts = [f'{h} Uhr {mi}']
        if s:
            parts.append(f'und {s} Sekunden')
        return ' '.join(parts)

    try:
        import wx as _wx
        if isinstance(val, _wx.DateTime) and val.IsValid():
            return _to_spoken(val.GetHour(), val.GetMinute(), val.GetSecond())
    except ImportError:
        pass
    if isinstance(val, (_dt.datetime, _dt.time)):
        t = val if isinstance(val, _dt.time) else val.time()
        return _to_spoken(t.hour, t.minute, t.second)
    # String HH:MM:SS
    if isinstance(val, str):
        import re as _re
        m = _re.match(r'^(\d{1,2}):(\d{2}):(\d{2})$', val.strip())
        if m:
            return _to_spoken(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return str(val)


def notify_event(config, entry: dict) -> None:
    """
    Prüft ob ntfy aktiv ist und sendet ggf. eine Benachrichtigung für ein Ereignis.

    :param config: ATLogger Config-Objekt
    :param entry:  Ereignis-Dict vom Parser
    """
    if isinstance(config, dict):
        enabled = config.get('ntfy_enabled', False)
        topic = config.get('ntfy_topic', '').strip()
        server = (config.get('ntfy_server', DEFAULT_SERVER) or DEFAULT_SERVER).strip()
        priority = config.get('ntfy_priority', DEFAULT_PRIORITY)
        token = config.get('ntfy_token', '').strip()
        username = config.get('ntfy_username', '').strip()
        password = config.get('ntfy_password', '').strip()
        ntfy_filter = config.get('ntfy_filter', [])
        ntfy_msg_format = config.get('ntfy_msg_format', {})
        ntfy_free_texts = config.get('ntfy_free_texts', [])
        ntfy_humanize_dates = config.get('ntfy_humanize_dates', True)
        device_key = config.get('device_key', '')
    else:
        enabled = getattr(config, 'ntfy_enabled', False)
        topic = getattr(config, 'ntfy_topic', '').strip()
        server = (getattr(config, 'ntfy_server', DEFAULT_SERVER) or DEFAULT_SERVER).strip()
        priority = getattr(config, 'ntfy_priority', DEFAULT_PRIORITY)
        token = getattr(config, 'ntfy_token', '').strip()
        username = getattr(config, 'ntfy_username', '').strip()
        password = getattr(config, 'ntfy_password', '').strip()
        ntfy_filter = getattr(config, 'ntfy_filter', [])
        ntfy_msg_format = getattr(config, 'ntfy_msg_format', {})
        ntfy_free_texts = getattr(config, 'ntfy_free_texts', [])
        ntfy_humanize_dates = getattr(config, 'ntfy_humanize_dates', True)
        device_key = getattr(config, 'device_key', '')
    if not enabled:
        from . import logger
        logger.debug('ntfy: nicht aktiv (ntfy_enabled=False)')
        return
    if not topic:
        from . import logger
        logger.debug('ntfy: kein Topic konfiguriert')
        return

    from . import logger
    logger.debug(f'ntfy: notify_event aufgerufen, device_key={device_key!r}, ntfy_msg_format keys={list(ntfy_msg_format.keys()) if ntfy_msg_format else []}, ntfy_free_texts={ntfy_free_texts!r}, ntfy_filter={ntfy_filter!r}, entry_keys={list(entry.keys())}')

    # Ereignis-Filter: wenn Liste nicht leer, nur ausgewählte Ereignistypen senden
    if ntfy_filter:
        title_keys = ['Meldungsart', 'Ereignisart', 'Type', 'EventType', 'Art', 'ereignis', 'event']
        event_type = None
        for k in title_keys:
            if k in entry and entry[k]:
                event_type = str(entry[k])
                break
        logger.debug(f'ntfy: Filter aktiv, event_type={event_type!r}, in filter={event_type in ntfy_filter if event_type else False}')
        if event_type is None or event_type not in ntfy_filter:
            return

    # Nachrichtenformat aus Config ermitteln (device-spezifisch)
    rows = []
    if ntfy_msg_format:
        rows = ntfy_msg_format.get(device_key, [])
        logger.debug(f'ntfy: Format-Lookup device_key={device_key!r} -> rows={rows!r}')
        if not rows and ntfy_msg_format:
            # Fallback: erstes vorhandenes Device-Format
            rows = next(iter(ntfy_msg_format.values()), [])
            logger.debug(f'ntfy: Fallback auf erstes Device-Format -> rows={rows!r}')
    else:
        logger.debug('ntfy: ntfy_msg_format ist leer — kein Format konfiguriert, Fallback auf MG/EM')

    def _resolve_token(tok):
        """Ersetzt einen Baustein durch den entry-Wert; Freitexte bleiben unverändert."""
        if tok in ntfy_free_texts:
            return tok
        val = entry.get(tok)
        if val is None:
            return tok
        # Bei Uhrzeit-Feldern nur die Zeit ausgeben, nicht das Datum humanisieren
        tok_lower = tok.lower()
        if any(w in tok_lower for w in ('uhrzeit', 'time', 'zeit')):
            return _format_time(val)
        # Zahlenfelder (MG, EM, Adr, Nr, …): führende Nullen entfernen
        if any(w in tok_lower for w in ('mg', 'em', 'adr', 'nr', 'loop', 'ring', 'node')):
            s = str(val).strip()
            stripped = s.lstrip('0')
            return stripped if stripped else s
        return _humanize_value(val, humanize=ntfy_humanize_dates)

    if rows:
        # Erste Zeile = Titel (app_name), restliche Zeilen = Nachricht (zeilenweise)
        resolved_rows = [' '.join(_resolve_token(t) for t in row) for row in rows]
        logger.debug(f'ntfy: rows={rows!r} -> resolved_rows={resolved_rows!r}')
        if resolved_rows:
            app_name = resolved_rows[0]
            message = '\n'.join(resolved_rows[1:]) if len(resolved_rows) > 1 else ''
        else:
            app_name = ''
            message = ''
            logger.debug('ntfy: resolved_rows ist leer nach Auflösung')
    else:
        # Kein Format konfiguriert: Fallback auf MG/EM
        mg_raw = entry.get('MG', '') or ''
        em_raw = entry.get('EM', '') or ''
        mg = str(mg_raw).lstrip('0') or ''
        em = str(em_raw).lstrip('0') or ''
        if not mg:
            logger.debug('ntfy: MG leer und kein Nachrichtenformat — Ereignis wird nicht gesendet')
            return
        app_name = 'Melder' if em else 'Gruppe'
        message = f'{mg} {em}' if em else mg

    # ntfy ersetzt einen leeren Body durch "triggered"; ein einzelnes Leerzeichen
    # verhindert das, der Inhalt bleibt als Titel erhalten.
    if not message.strip() and app_name:
        message = ' '

    logger.debug(f'ntfy: sende — app_name={app_name!r}, message={message!r}')
    send_notification_async(server, topic, app_name, message, priority, None, token, username, password)
