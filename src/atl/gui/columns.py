# -*- coding: utf-8 -*-
#
# Eigene, OLV-unabhängige Spaltendefinitionen für die Logliste
#
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Union


StringConv = Union[Callable[[Any], str], str, None]
ValueGetter = Union[Callable[[Any], Any], str, None]


@dataclass
class ATLColumn:
    # Stabile Identität/Key (kann leer sein; fällt dann auf title zurück)
    id: str = ''
    # Sichtbarer Titel (kann leer sein; fällt dann auf id zurück)
    title: str = ''
    # Ausrichtung: 'left' | 'center' | 'right'
    align: str = 'left'
    # gewünschte Breite
    width: int = 100
    # Sichtbarkeit
    hidden: bool = False
    # Sichtbarer Index (0..N-1), -1 wenn verborgen
    list_index: int = -1
    # optionale Grenzen
    min_width: int = -1
    max_width: int = -1
    # Werte-Erzeugung: Schlüsselname im Objekt oder Callable(obj)->Any
    value_getter: ValueGetter = None
    # String-Konverter (Callable|strftime-Pattern|None)
    string_converter: StringConv = None

    # Intern: zusätzliche Flags
    is_space_filling: bool = False

    def string_value(self, obj: Any) -> str:
        """Wertet einen Objektwert aus und gibt einen String zurück."""
        # Wert ermitteln
        val: Any = None
        try:
            if callable(self.value_getter):
                val = self.value_getter(obj)
            elif isinstance(self.value_getter, str) and self.value_getter:
                if isinstance(obj, dict):
                    val = obj.get(self.value_getter)
                else:
                    val = getattr(obj, self.value_getter, None)
            else:
                key = self.id or self.title
                val = obj.get(key) if isinstance(obj, dict) else getattr(obj, key, obj)
        except Exception:
            val = None

        # String-Konvertierung
        if val is None:
            return ''
        if callable(self.string_converter):
            try:
                return str(self.string_converter(val))
            except Exception:
                return str(val)
        if isinstance(self.string_converter, str) and hasattr(val, 'Format'):
            try:
                return val.Format(self.string_converter)
            except Exception:
                return str(val)
        if isinstance(self.string_converter, str) and hasattr(val, 'strftime'):
            try:
                return val.strftime(self.string_converter)
            except Exception:
                return str(val)
        return str(val)

    # Persistenz-Helfer
    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'title': self.title,
            'align': self.align,
            'width': int(self.width),
            'hidden': bool(self.hidden),
            'list_index': int(self.list_index),
            'min_width': int(self.min_width),
            'max_width': int(self.max_width),
            'value_getter': self.value_getter if isinstance(self.value_getter, str) else None,
            'string_converter': self.string_converter if isinstance(self.string_converter, str) else None,
            'is_space_filling': bool(self.is_space_filling),
        }

    @staticmethod
    def from_dict(d: dict, base: Optional[ATLColumn] = None) -> 'ATLColumn':
        # Rückwärtskompatibilität: ältere Configs speicherten 'name' statt 'id'
        id_val = d.get('id') or d.get('name') or d.get('title', 'col')
        title_val = d.get('title') or d.get('id') or d.get('name', 'col')
        c = base if base is not None else ATLColumn(id=id_val, title=title_val)
        c.id = d.get('id') or d.get('name', c.id)
        c.title = d.get('title', c.title)
        c.align = d.get('align', c.align)
        c.width = int(d.get('width', c.width) or c.width)
        c.hidden = bool(d.get('hidden', c.hidden))
        c.list_index = int(d.get('list_index', c.list_index))
        c.min_width = int(d.get('min_width', c.min_width))
        c.max_width = int(d.get('max_width', c.max_width))
        vg = d.get('value_getter', None)
        if isinstance(vg, str):
            c.value_getter = vg
        sc = d.get('string_converter', None)
        if isinstance(sc, str):
            c.string_converter = sc
        c.is_space_filling = bool(d.get('is_space_filling', c.is_space_filling))
        return c
