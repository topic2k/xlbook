# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#
"""
Synology Chat Push-Benachrichtigungen für ATLogger.

Sendet Ereignisse als Nachricht an einen Synology Chat Incoming Webhook.
"""

import threading
import urllib.request
import urllib.error
import urllib.parse
import json
from . import logger


def send_notification(webhook_url: str, message: str) -> tuple[bool, str]:
    """
    Sendet eine Nachricht an einen Synology Chat Incoming Webhook.

    :param webhook_url: Vollständige Webhook-URL inkl. Token
    :param message:     Nachrichtentext
    :return:            (success: bool, error_message: str)
    """
    if not webhook_url:
        return False, 'Keine Webhook-URL konfiguriert'

    payload = json.dumps({'text': message})
    data = urllib.parse.urlencode({'payload': payload}).encode('utf-8')

    try:
        req = urllib.request.Request(
            webhook_url,
            data=data,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode('utf-8', errors='replace')
            if resp.status in (200, 201):
                # Synology antwortet mit {"success":true} bei Erfolg
                try:
                    result = json.loads(body)
                    if result.get('success'):
                        return True, ''
                    else:
                        return False, f'Synology Fehler: {body}'
                except Exception:
                    return True, ''
            else:
                return False, f'HTTP {resp.status}'
    except urllib.error.HTTPError as e:
        return False, f'HTTP-Fehler {e.code}: {e.reason}'
    except urllib.error.URLError as e:
        return False, f'Verbindungsfehler: {e.reason}'
    except Exception as e:
        return False, str(e)


def send_notification_async(webhook_url: str, message: str) -> None:
    """Sendet eine Nachricht in einem Hintergrund-Thread (non-blocking)."""
    def _send():
        ok, err = send_notification(webhook_url, message)
        if not ok:
            logger.warning(f'synochat: Fehler beim Senden: {err}')

    t = threading.Thread(target=_send, daemon=True)
    t.start()


def notify_event(config, entry: dict) -> None:
    """
    Prüft ob Synology Chat aktiv ist und sendet ggf. eine Benachrichtigung für ein Ereignis.

    :param config: ATLogger Config-Objekt oder Dict
    :param entry:  Ereignis-Dict vom Parser
    """
    if isinstance(config, dict):
        enabled = config.get('synochat_enabled', False)
        webhook_url = config.get('synochat_webhook_url', '').strip()
    else:
        enabled = getattr(config, 'synochat_enabled', False)
        webhook_url = getattr(config, 'synochat_webhook_url', '').strip()

    if not enabled:
        return
    if not webhook_url:
        logger.debug('synochat: keine Webhook-URL konfiguriert')
        return

    # Nachricht aus Ereignis-Dict zusammenbauen
    parts = []
    for key in ('Meldungsart', 'Ereignisart', 'Type', 'EventType', 'Art', 'event'):
        val = entry.get(key)
        if val:
            parts.append(str(val))
            break

    for key in ('MG', 'mg', 'Gruppe', 'gruppe'):
        val = entry.get(key)
        if val:
            s = str(val).lstrip('0')
            if s:
                parts.append(f'MG {s}')
            break

    for key in ('EM', 'em', 'Melder', 'melder'):
        val = entry.get(key)
        if val:
            s = str(val).lstrip('0')
            if s:
                parts.append(f'EM {s}')
            break

    for key in ('Meldertext', 'meldertext', 'Text', 'text', 'Bezeichnung'):
        val = entry.get(key)
        if val and str(val).strip():
            parts.append(str(val).strip())
            break

    for key in ('datum', 'Datum'):
        val = entry.get(key)
        if val:
            parts.append(str(val))
            break

    for key in ('uhrzeit', 'Uhrzeit', 'Zeit', 'zeit'):
        val = entry.get(key)
        if val:
            parts.append(str(val))
            break

    if not parts:
        logger.debug('synochat: Ereignis ohne verwertbare Felder — wird nicht gesendet')
        return

    message = ' | '.join(parts)
    logger.debug(f'synochat: sende — message={message!r}')
    send_notification_async(webhook_url, message)
