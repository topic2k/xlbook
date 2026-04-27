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
    else:
        enabled = getattr(config, 'ntfy_enabled', False)
        topic = getattr(config, 'ntfy_topic', '').strip()
        server = (getattr(config, 'ntfy_server', DEFAULT_SERVER) or DEFAULT_SERVER).strip()
        priority = getattr(config, 'ntfy_priority', DEFAULT_PRIORITY)
        token = getattr(config, 'ntfy_token', '').strip()
        username = getattr(config, 'ntfy_username', '').strip()
        password = getattr(config, 'ntfy_password', '').strip()
        ntfy_filter = getattr(config, 'ntfy_filter', [])
    if not enabled:
        from . import logger
        logger.debug('ntfy: nicht aktiv (ntfy_enabled=False)')
        return
    if not topic:
        from . import logger
        logger.debug('ntfy: kein Topic konfiguriert')
        return

    from . import logger
    logger.debug(f'ntfy: notify_event aufgerufen, ntfy_filter={ntfy_filter!r}, entry_keys={list(entry.keys())}')

    # Ereignis-Filter: wenn Liste nicht leer, nur ausgewählte Ereignistypen senden
    if ntfy_filter:
        title_keys = ['Meldungsart', 'Ereignisart', 'Type', 'EventType', 'Art', 'event']
        event_type = None
        for k in title_keys:
            if k in entry and entry[k]:
                event_type = str(entry[k])
                break
        logger.debug(f'ntfy: Filter aktiv, event_type={event_type!r}, in filter={event_type in ntfy_filter if event_type else False}')
        if event_type is None or event_type not in ntfy_filter:
            return

    mg_raw = entry.get('MG', '') or ''
    em_raw = entry.get('EM', '') or ''
    mg = str(mg_raw).lstrip('0') or ''
    em = str(em_raw).lstrip('0') or ''

    if not mg:
        logger.debug('ntfy: MG leer — Ereignis wird nicht gesendet')
        return

    message = f'{mg} {em}' if em else mg
    app_name = 'Melder' if em else 'Gruppe'
    send_notification_async(server, topic, app_name, message, priority, None, token, username, password)
