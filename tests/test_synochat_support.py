# -*- coding: utf-8 -*-
"""Smoke-Tests für synochat.is_webhook_reachable, send_support_message und send_file."""
import pytest
from unittest.mock import patch, MagicMock
import json
import urllib.error


from atl.synochat import is_webhook_reachable, send_support_message, send_notification, send_file


# ---------------------------------------------------------------------------
# send_notification
# ---------------------------------------------------------------------------

def _make_response(status=200, body=b'{"success":true}'):
    resp = MagicMock()
    resp.status = status
    resp.read.return_value = body
    resp.__enter__ = lambda s: s
    resp.__exit__ = MagicMock(return_value=False)
    return resp


def test_send_notification_success():
    with patch('urllib.request.urlopen', return_value=_make_response()):
        ok, err = send_notification('http://fake-webhook/', 'Hallo')
    assert ok is True
    assert err == ''


def test_send_notification_no_url():
    ok, err = send_notification('', 'Hallo')
    assert ok is False


def test_send_notification_http_error():
    with patch('urllib.request.urlopen', side_effect=urllib.error.HTTPError(
            url='', code=403, msg='Forbidden', hdrs=None, fp=None)):
        ok, err = send_notification('http://fake/', 'x')
    assert ok is False
    assert '403' in err


def test_send_notification_url_error():
    with patch('urllib.request.urlopen', side_effect=urllib.error.URLError('timeout')):
        ok, err = send_notification('http://fake/', 'x')
    assert ok is False
    assert 'Verbindungsfehler' in err


# ---------------------------------------------------------------------------
# is_webhook_reachable
# ---------------------------------------------------------------------------

def test_is_webhook_reachable_true():
    with patch('urllib.request.urlopen', return_value=_make_response(200)):
        assert is_webhook_reachable('http://fake/') is True


def test_is_webhook_reachable_false_on_error():
    with patch('urllib.request.urlopen', side_effect=Exception('nope')):
        assert is_webhook_reachable('http://fake/') is False


def test_is_webhook_reachable_empty_url():
    assert is_webhook_reachable('') is False


# ---------------------------------------------------------------------------
# send_support_message
# ---------------------------------------------------------------------------

def test_send_support_message_success():
    with patch('urllib.request.urlopen', return_value=_make_response()):
        ok, err = send_support_message('http://fake/', 'Betreff', 'Inhalt')
    assert ok is True


def test_send_support_message_truncation():
    import urllib.parse
    long_text = 'x' * 5000
    captured = {}

    def fake_urlopen(req, timeout=10):
        raw = req.data.decode('utf-8')
        # URL-decode und JSON-payload extrahieren
        params = urllib.parse.parse_qs(raw)
        payload_json = params.get('payload', [''])[0]
        captured['message'] = json.loads(payload_json).get('text', '')
        return _make_response()

    with patch('urllib.request.urlopen', side_effect=fake_urlopen):
        ok, _ = send_support_message('http://fake/', 'T', long_text, max_chars=100)

    assert ok is True
    # Nachricht muss Kürzungshinweis enthalten
    assert 'gekürzt' in captured['message']


def test_send_support_message_empty_content():
    with patch('urllib.request.urlopen', return_value=_make_response()):
        ok, err = send_support_message('http://fake/', 'T', '')
    assert ok is True


# ---------------------------------------------------------------------------
# send_file (aktuell deaktiviert — kein Datei-Upload-Dienst konfiguriert)
# ---------------------------------------------------------------------------

def test_send_file_no_url():
    ok, err = send_file('', 'test.txt', b'Inhalt')
    assert ok is False


def test_send_file_disabled():
    """send_file ist aktuell deaktiviert und gibt immer False zurück."""
    ok, err = send_file('http://fake-webhook/', 'test.txt', b'Inhalt')
    assert ok is False
    assert err  # Fehlermeldung vorhanden


def test_send_file_disabled_no_network_call():
    """send_file darf keinen Netzwerkaufruf machen (deaktiviert)."""
    with patch('urllib.request.urlopen') as mock_open:
        send_file('http://fake-webhook/', 'test.txt', b'x')
    mock_open.assert_not_called()
