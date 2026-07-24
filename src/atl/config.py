# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

import importlib
import importlib.util
import locale
import os
import pkgutil
import tomllib
import tomli_w
from collections import defaultdict
from os.path import exists
from typing import Any

import wx
import serialx as serial
from serialx.tools.list_ports import comports as list_ports

from . import __version__, __app__
from . import logger
from .utils import get_data_dir, get_temp_dir


port_list = list_ports()
def_port = None if not port_list else port_list[0].device
DEFAULT_TIMEOUT = 1.2


class Section:
    def __init__(self, defaults=None):
        if defaults:
            for key, value in defaults.__dict__.items():
                if isinstance(value, type):
                    setattr(self, key, Section(value))
                elif not hasattr(self, key):
                    setattr(self, key, value)

    def set_default(self, key, default):
        if key not in self.__dict__:
            setattr(self, key, Section(default))
        else:
            section = self.__dict__[key]
            for key2, value in default.__dict__.items():
                if not hasattr(section, key2):
                    setattr(section, key2, value)
        return getattr(self, key)


# Mapping: Schlüssel -> defaultdict-Factory für bekannte defaultdict-Felder
_DEFAULTDICT_FACTORIES = {
    'device_cfg':          dict,
    'dialog_show_again':   lambda: [True, None],
    'event_filter':        list,
    'service_filter':      list,
    'pdf_columns_hidden':  dict,
    'pdf_event_colors':    dict,
    'ntfy_filter':         list,
    'ntfy_msg_format':     list,
}


def _get_device_events(device) -> list[str]:
    events = getattr(device, 'events', None)
    if not isinstance(events, dict):
        return []
    return sorted(
        dict.fromkeys(events[evt][0] for evt in events),
        key=locale.strxfrm,
    )


def _discover_device_event_filters() -> dict[str, list[str]]:
    """Ermittelt alle Geräte mit ihren auswählbaren Ereignistypen."""
    from .devices import __path__ as devices_path

    event_filters = {}
    for _importer, modname, ispkg in pkgutil.iter_modules(devices_path):
        if not ispkg or modname.startswith('_'):
            continue
        if importlib.util.find_spec(f'atl.devices.{modname}.device') is None:
            continue
        device_module = importlib.import_module(f'.{modname}.device', 'atl.devices')
        device = device_module.Device
        events = _get_device_events(device)
        if not events:
            continue
        event_filters[device.long_name] = events
    return event_filters


def _discover_device_service_filters() -> dict[str, list[str]]:
    """Ermittelt die Vorauswahl für die Wartungstabelle pro Gerät."""
    from .devices import __path__ as devices_path

    service_filters = {}
    for _importer, modname, ispkg in pkgutil.iter_modules(devices_path):
        if not ispkg or modname.startswith('_'):
            continue
        if importlib.util.find_spec(f'atl.devices.{modname}.device') is None:
            continue
        device_module = importlib.import_module(f'.{modname}.device', 'atl.devices')
        device = device_module.Device
        service_filter = getattr(device, 'default_service_filter', None)
        if not isinstance(service_filter, (list, tuple, set)):
            continue
        service_filters[device.long_name] = sorted(
            dict.fromkeys(service_filter),
            key=locale.strxfrm,
        )
    return service_filters


class Config(Section):

    autoscroll = True
    debug = False
    verbose = False
    create_pdf = False
    device_cfg = defaultdict(dict)
    dialog_show_again = defaultdict(lambda: [True, None])
    last_device = ''
    last_servicefile = ''
    last_path = ''
    # Benutzerdefinierte Endpunkte (URLs) für serielle Verbindungen
    # z. B. "socket://host:port" oder "rfc2217://host:port"
    serial_urls = list()
    # Default-Seriell-Konfiguration ohne Aufruf von get_settings()
    # Hinweis: serialx stellt kein get_settings() bereit. Wir definieren
    # sinnvolle Standardwerte und unterstützen sowohl neue als auch
    # ältere Schlüssel (Kompatibilität zu bestehendem Code/UI).
    serialcfg = {
        # Pfad/Port
        'path': def_port,
        'port': def_port,  # Fallback für abwärtskompatible Aufrufer
        # Geschwindigkeiten / Protokollparameter (übliche Defaults)
        'baudrate': 9600,
        'bytesize': 8,     # Datenbits
        'parity': 'N',     # None
        'stopbits': 1,
        'xonxoff': False,
        'rtscts': False,
        'dsrdtr': False,
        # Timeouts
        'read_timeout': DEFAULT_TIMEOUT,
        'timeout': DEFAULT_TIMEOUT,  # Fallback-Schlüssel (alt)
        'write_timeout': None,
        'inter_byte_timeout': None,
    }
    version = __version__
    event_filter = defaultdict(list)
    service_filter = defaultdict(list)
    update_check = True
    update_interval = 'Täglich'
    update_beta = True
    last_update_check = ''
    ignored_versions = list()
    tray_update_check = True
    tray_update_interval = 'Täglich'
    tray_last_update_check = ''
    update_url = 'https://atlogger.de/upd-repo-tuf7'
    update_url_beta = 'https://atlogger.de/upd-repo-beta-tuf7'
    user_filter_active = list()
    user_filter_inactive = list()
    pdf_author = ''
    pdf_title = ''
    pdf_subject = ''
    pdf_keywords = ''
    pdf_creator = ''
    # Hintergrundfarbe (Hex, z. B. '#F8CDCD') je Geraet und Ereignisname fuer
    # die PDF-Tabelle: {device_long_name: {event_name: hex_color}}.
    pdf_event_colors = defaultdict(dict)
    pdf_columns_hidden = defaultdict(dict)
    # Schriftart (interner Font-Schluessel), -groesse und Fett/Kursiv je PDF-Bereich
    pdf_font_header = 'DejaVu'          # Kopf-/Fusszeilen
    pdf_font_size_header = 7
    pdf_font_bold_header = False
    pdf_font_italic_header = False
    pdf_font_table_header = 'DejaVu'    # Tabellen-Kopfzeile
    pdf_font_size_table_header = 7
    pdf_font_bold_table_header = True
    pdf_font_italic_table_header = False
    pdf_font_table_body = 'DejaVu'      # Tabellen-Inhalt
    pdf_font_size_table_body = 7
    pdf_font_bold_table_body = False
    pdf_font_italic_table_body = False
    # PDF-Export-Dialog: Fenstergeometrie [x, y, w, h] getrennt fuer
    # ausgeblendete und sichtbare Vorschau sowie der Vorschau-Zoomfaktor.
    pdf_dlg_geom_hidden = list()
    pdf_dlg_geom_visible = list()
    pdf_preview_zoom = 1.0
    ntfy_enabled = False
    ntfy_server = 'https://ntfy.sh'
    ntfy_topic = ''
    ntfy_priority = 'default'
    ntfy_token = ''
    ntfy_username = ''
    ntfy_password = ''
    ntfy_filter = defaultdict(list)
    ntfy_msg_format = defaultdict(list, {
        'Notifier NF300-NF5000': [
            ['event', ',', '—', 'mg', 'em', '.', '…', '…'],
            ['datum', ',', '…', 'uhrzeit'],
        ]
    })
    ntfy_free_texts = list()
    ntfy_humanize_dates = True
    synochat_enabled = False
    synochat_webhook_url = ''
    sentry_error_reports_enabled = False
    sentry_unknown_component_reports_enabled = False
    sentry_dsn = "https://41b3813f4c8942b19009da1f41bc699f@o194806.ingest.us.sentry.io/4511365718278144"
    max_log_entries = 50000
    show_editxl_tb = False

    def __init__(self):
        Section.__init__(self)
        self.config_file_path = os.path.join(get_data_dir(), "config4.toml")
        self.pdf_dir = get_data_dir()
        self.temp_dir = get_temp_dir()
        os.makedirs(self.temp_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # Öffentliche API
    # ------------------------------------------------------------------

    def load(self):
        if exists(self.config_file_path):
            self._load_toml(self.config_file_path)
        else:
            logger.info(
                f'Datei "{self.config_file_path}" existiert nicht.\n'
                f'Erstelle neue Config-Datei.'
            )
            self.event_filter.update(_discover_device_event_filters())
            self.service_filter.update(_discover_device_service_filters())
            self.save()

    def save(self):
        self.version = __version__
        data = self._to_dict()
        with open(self.config_file_path, "wb") as f:
            tomli_w.dump(data, f)

    def get(self, attr: str, default: Any = None) -> Any:
        if hasattr(self, attr):
            val = getattr(self, attr)
            return val if val is not None else default
        return default

    # ------------------------------------------------------------------
    # TOML laden
    # ------------------------------------------------------------------

    def _load_toml(self, path: str) -> None:
        with open(path, "rb") as f:
            data = tomllib.load(f)
        self._apply_dict(data)

    def _apply_dict(self, data: dict) -> None:
        """Schreibt geladene TOML-Daten in die Config-Instanz zurück."""
        defaults = {}
        defaults.update(dict(self.__class__.__dict__))
        defaults.update(dict(self.__dict__))

        for key, value in data.items():
            if key.startswith('_') or key in ('config_file_path', 'pdf_dir', 'temp_dir'):
                continue
            restored = self._restore_value(key, value, defaults.get(key))
            setattr(self, key, restored)

    def _restore_value(self, key: str, value: Any, default: Any) -> Any:
        """Stellt den korrekten Python-Typ wieder her (defaultdict, list, …)."""
        if key in _DEFAULTDICT_FACTORIES:
            factory = _DEFAULTDICT_FACTORIES[key]
            dd = defaultdict(factory)
            # Klassen-Default als Basis übernehmen
            if isinstance(default, dict):
                for k, v in default.items():
                    dd[k] = v
            if isinstance(value, dict):
                for k, v in value.items():
                    dd[k] = v
            return dd
        if isinstance(value, dict) and isinstance(default, dict):
            merged = dict(default)
            merged.update(value)
            return merged
        return value

    # ------------------------------------------------------------------
    # TOML speichern – Config → dict
    # ------------------------------------------------------------------

    def _to_dict(self) -> dict:
        combined = {}
        # Zuerst Instanzvariablen (höhere Priorität)
        combined.update({k: v for k, v in self.__dict__.items()
                         if not k.startswith('_') and not callable(v)})
        # Dann Klassenvariablen für fehlende Schlüssel
        for k, v in self.__class__.__dict__.items():
            if k.startswith('_') or callable(v) or k in combined:
                continue
            combined[k] = v

        result = {}
        skip = {'config_file_path', 'pdf_dir', 'temp_dir'}
        for key, value in combined.items():
            if key in skip:
                continue
            converted = self._convert_value(value)
            if converted is not None:
                result[key] = converted
        return result

    def _convert_value(self, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float, str)):
            return value
        if isinstance(value, (defaultdict, dict)):
            result = {}
            for k, v in value.items():
                converted = self._convert_value(v)
                if converted is not None:
                    result[str(k)] = converted
            return result
        if isinstance(value, (list, tuple)):
            return [c for i in value for c in (self._convert_value(i),) if c is not None]
        if callable(value):
            return None
        if isinstance(value, type):
            return None
        return repr(value)


# noinspection PyUnusedLocal
def make_section_meta_class(dummy_name, dummy_bases, dct):
    section = Section()
    section.__dict__ = dct
    return section
