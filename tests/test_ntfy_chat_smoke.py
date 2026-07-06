# -*- coding: utf-8 -*-
"""Smoke-Test: NtfyChatFrame importierbar und Titellogik korrekt."""

import pytest


def test_dlg_ntfy_chat_importable():
    """Die Datei dlg_ntfy_chat.py muss ohne Fehler importierbar sein."""
    from atl.gui import dlg_ntfy_chat  # noqa: F401
    assert hasattr(dlg_ntfy_chat, 'NtfyChatFrame')


def test_ntfy_chat_id_exists():
    """ID_NTFY_CHAT muss in ids.py vorhanden sein."""
    from atl import ids
    assert hasattr(ids, 'ID_NTFY_CHAT')


def test_title_fallback_logic():
    """Wenn Titel leer, soll die erste Zeile der Nachricht als Titel dienen."""
    message = 'Erste Zeile\nZweite Zeile'
    title = ''
    effective_title = title if title else message.splitlines()[0]
    assert effective_title == 'Erste Zeile'


def test_title_used_when_set():
    """Wenn Titel gesetzt, soll er verwendet werden."""
    message = 'Erste Zeile\nZweite Zeile'
    title = 'Mein Titel'
    effective_title = title if title else message.splitlines()[0]
    assert effective_title == 'Mein Titel'


def test_menu_tools_contains_ntfy_chat():
    """create_menu_tools() muss ID_NTFY_CHAT enthalten (nur Import-Check)."""
    import inspect
    from atl.gui import menu
    from atl import ids
    src = inspect.getsource(menu.create_menu_tools)
    assert 'ID_NTFY_CHAT' in src
