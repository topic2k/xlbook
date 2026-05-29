# -*- coding: utf-8 -*-
"""Extrahiert Analoglinien-/Ring-Belegung aus einem Esser IQ8control PDF."""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple


@dataclass
class KAEntry:
    loop: int
    ring_label: str
    ka_addr: int
    elem_type: str
    serial_nr: str = ""
    group_nr: Optional[int] = None
    detector_nr: Optional[int] = None
    label: str = ""
    # Optional: Ausgang (z.B. Signalgeber), wenn im PDF-Detailblock vorhanden
    output_type: str = ""
    output_steuergruppe: Optional[int] = None
    output_lautstaerke_pct: Optional[int] = None


@dataclass
class MeldergruppenEntry:
    zentrale_title: str
    group_nr: int
    group_text: str
    anschluss: str
    group_typ: str
    betriebsart: str
    reaktion: str
    meldertechnik: str
    ueberwachung: str = ""
    melder: list["MelderEntry"] = field(default_factory=list)


@dataclass
class MelderEntry:
    melder_nr: int
    melder_text: str
    melder_typ: str
    serial_nr: str
    lautstaerke_pct: Optional[int] = None
    output_steuergruppe: Optional[int] = None
    output_steuergruppe_bezeichnung: str = ""
    # optionale, mehrfach vorkommende Zeilen
    in_zuordnungen: list[tuple[int, int, str]] = field(default_factory=list)  # (in_nr, group_nr, group_text)
    out_zuordnungen: list[tuple[int, int, str]] = field(default_factory=list)  # (out_nr, strg_nr, strg_bezeichnung)


@dataclass
class SteuergruppenEntry:
    zentrale_title: str
    strg_nr: Optional[int]
    bezeichnung: str
    installationsort: str = ""
    abschaltung: str = ""
    konfiguration: str = ""
    kontaktart: str = ""
    verwendet_von: str = ""
    ansteuerung_durch: str = ""


@dataclass
class ZentraleInfo:
    nummer: int
    modell: str
    bezeichnung: str
    software_version: str = ""


def build_service_sheets_from_parsed(
    ka_entries: Iterable[KAEntry],
    mg_entries: Iterable[MeldergruppenEntry] = (),
) -> tuple[dict, dict]:
    """Baut die `sheets`/`group_labels`-Struktur wie `Device.get_panel_data()`.

    Ziel: Die Struktur kompatibel zu `Device.do_create_servicefile(gui_xlbook, sheets, group_labels)`
    halten, damit die Wartungstabelle (Servicefile) aus PDF-Extrakt befüllt werden kann.

    Returns:
        sheets: dict[label -> dict[mg -> dict[em -> device_info]]]
        group_labels: dict[mg -> group_text]
    """

    group_labels: dict[int, str] = {}
    for e in mg_entries or ():
        # Bei mehreren Zentralen können MG-Nummern kollidieren; wir nehmen best-effort den
        # ersten nicht-leeren Text.
        if e.group_text and e.group_nr not in group_labels:
            group_labels[e.group_nr] = e.group_text

    groups: dict[int, dict[int, dict]] = {}
    for e in ka_entries or ():
        if e.group_nr is None or e.detector_nr is None:
            continue
        mg = int(e.group_nr)
        em = int(e.detector_nr)

        dev = {
            'Type': e.elem_type or '',
            'SerialNumber': e.serial_nr or '',
            # In der XML-Topologie ist das eine "Ringnummer" (inkl. Zentrale). Im PDF ist
            # das die Analogliniennummer. Wir übernehmen die PDF-Loopnummer 1:1.
            'LoopNumber': int(e.loop) if e.loop is not None else 0,
            'PositionOnLoop': int(e.ka_addr) if e.ka_addr is not None else 0,
            'Label': e.label or '',
        }
        groups.setdefault(mg, {})[em] = dev

    # wie `get_panel_data`: nach MG/EM sortieren
    groups_sorted: dict[int, dict[int, dict]] = {
        mg: dict(sorted(groups[mg].items(), key=lambda it: it[0]))
        for mg in sorted(groups.keys())
    }

    sheets = {'Meldergruppen': groups_sorted}
    return sheets, group_labels


def extract_servicefile_data_from_pdf(
    pdf_path: Path,
    *,
    engine: str = "pymupdf",
    body_margin_mm: float = 20.0,
    hf_margin_mm: float = 20.0,
) -> Tuple[dict, dict]:
    """Extrahiert Servicefile-Daten vorrangig aus dem PDF.

    Diese Funktion kapselt den PDF-Read + Abschnittsschnitt + Parsing und liefert
    die selben Strukturen wie die XML-Topologie (`get_panel_data`).
    """

    pages = _read_pdf_pages(pdf_path, engine=engine, body_margin_mm=body_margin_mm)
    sections = list_pdf_sections_from_headers(pdf_path, margin_mm=hf_margin_mm)

    had_busteilnehmer_sections = any(
        (t or "").lower().startswith("busteilnehmer der analoglinie") for _, t in (sections or [])
    )

    ka_text = _extract_busteilnehmer_sections_from_pages(pages, sections)
    if not ka_text:
        ka_text = "\n".join(pages)
    if not had_busteilnehmer_sections:
        ka_text = _extract_analoglinie_overview_section(ka_text)

    mg_text = _extract_meldergruppen_sections_from_pages(pages, sections)
    mg_entries: list[MeldergruppenEntry] = []
    if mg_text:
        mg_entries = parse_meldergruppen_overview(mg_text)

    ka_entries = parse_analoglinie_overview(ka_text)
    return build_service_sheets_from_parsed(ka_entries, mg_entries)


def extract_ka_entries_from_pdf(
    pdf_path: Path,
    *,
    engine: str = "pymupdf",
    body_margin_mm: float = 20.0,
    hf_margin_mm: float = 20.0,
) -> List[KAEntry]:
    """Extrahiert KA-/Analoglinien-Einträge aus einem IQ8-PDF.

    Nutzen:
    - Komponentenimport (BMZ/Ringe) kann daraus Loop-/Ringnummern ableiten.
    - Servicefile-Import nutzt weiterhin `extract_servicefile_data_from_pdf`.

    Wichtig: Diese Funktion liefert nur die Teilnehmerliste (Analoglinien-/Busteilnehmer-Teil)
    und ist daher bewusst unabhängig von Meldergruppen-/Steuergruppen-Kapiteln.
    """

    pages = _read_pdf_pages(pdf_path, engine=engine, body_margin_mm=body_margin_mm)
    sections = list_pdf_sections_from_headers(pdf_path, margin_mm=hf_margin_mm)

    had_busteilnehmer_sections = any(
        (t or "").lower().startswith("busteilnehmer der analoglinie") for _, t in (sections or [])
    )

    ka_text = _extract_busteilnehmer_sections_from_pages(pages, sections)
    if not ka_text:
        ka_text = "\n".join(pages)
    if not had_busteilnehmer_sections:
        ka_text = _extract_analoglinie_overview_section(ka_text)

    return parse_analoglinie_overview(ka_text)


_RE_ZENTRALENNUMMER_LINE = re.compile(
    # Beispiel (Dump):
    #   Zentralennummer 3: IQ8Control-M; Bezeichnung: BMZ Dschungelland
    # Wichtig: Bezeichnung endet am Zeilenende (nicht über Folgezeilen hinweg).
    r"^\s*Zentralennummer\s*(?P<nr>\d+)\s*:\s*(?P<typ>[^;\n\r]+?)\s*;\s*Bezeichnung\s*:\s*(?P<bez>.*)\s*$",
    re.IGNORECASE,
)

_RE_ZENTRALE_SW_VERSION = re.compile(
    # Beispiel:
    #   SoftwareVersion der Zentrale: 3.10.002
    # Wichtig: Version endet am Zeilenende.
    r"^\s*SoftwareVersion\s+der\s+Zentrale\s*:\s*(?P<ver>.*)\s*$",
    re.IGNORECASE,
)


def _extract_einstellungen_zentrale_sections_from_pages(
    pages: list[str],
    sections: list[tuple[int, str]],
) -> str:
    """Extrahiert nur die Seitenbereiche, die zu "Einstellungen Zentrale ..." gehören.

    Zentralen-Infos können in vernetzten Anlagen zusätzlich im Kapitel
    "Übersicht der Geräte des Netzwerks" vorkommen. Laut Spezifikation sollen
    wir Zentralen-Infos jedoch ausschließlich aus "Einstellungen Zentrale x"
    lesen.
    """

    if not pages or not sections:
        return ""

    # Wir müssen am *nächsten Abschnittswechsel* schneiden (nicht am nächsten
    # Hardwareausbau), sonst würden Zwischenkapitel (z.B. Netzwerk-Übersicht)
    # fälschlich mit eingesammelt.
    ordered = [(p, t or "") for (p, t) in sections if p is not None and p > 0]
    if not ordered:
        return ""
    ordered.sort(key=lambda x: x[0])

    page_count = len(pages)
    parts: list[str] = []
    for idx, (start_page, title) in enumerate(ordered):
        if not title.lower().startswith("einstellungen zentrale"):
            continue
        start_i = max(0, start_page - 1)
        next_page = ordered[idx + 1][0] if idx + 1 < len(ordered) else (page_count + 1)
        # Endseite ist die Seite vor der nächsten Section-Startseite
        end_i = min(page_count, max(start_i, next_page - 1))
        if start_i >= end_i:
            continue
        parts.append("\n".join(pages[start_i:end_i]))

    return "\n".join(parts)


def parse_zentralen_ausbau(text: str) -> list[ZentraleInfo]:
    """Extrahiert Zentraleninfos (Nr/Modell/Bezeichnung/SoftwareVersion) aus dem PDF-Text.

    Quelle ist typischerweise der Abschnitt `Einstellungen Zentrale x`, in dem
    u.a. folgende Zeilen enthalten sind:
        `Zentralennummer <x>: <Modell>; Bezeichnung: <...>`
        `SoftwareVersion der Zentrale: <...>`
    """

    if not text:
        return []

    # Aus dem Debug-Dump ist ersichtlich, dass die relevanten Werte stets bis
    # zum Zeilenende reichen dürfen. Deshalb parsen wir zeilenbasiert und
    # vermeiden ein "Newlines→Spaces"-Flattening.
    lines_raw = (text or "").replace("\r", "\n").split("\n")
    lines: list[str] = []
    i = 0
    while i < len(lines_raw):
        cur = lines_raw[i]
        # In manchen Extrakten steht nur "Zentralennummer" in einer Zeile und
        # die eigentliche Zeile ("4: ...") folgt direkt danach.
        if cur.strip().lower() == "zentralennummer" and i + 1 < len(lines_raw):
            nxt = lines_raw[i + 1]
            lines.append(f"Zentralennummer {nxt}".strip())
            i += 2
            continue
        lines.append(cur)
        i += 1

    out: list[ZentraleInfo] = []
    pending: ZentraleInfo | None = None
    for line in lines:
        m = _RE_ZENTRALENNUMMER_LINE.match(line)
        if m:
            try:
                nr = int((m.group("nr") or "").strip())
            except Exception:
                pending = None
                continue

            typ = _normalize_ws(m.group("typ") or "")
            bez = _normalize_ws(m.group("bez") or "")
            pending = ZentraleInfo(nummer=nr, modell=typ, bezeichnung=bez, software_version="")
            out.append(pending)
            continue

        sw = _RE_ZENTRALE_SW_VERSION.match(line)
        if sw and pending is not None and not pending.software_version:
            pending.software_version = _normalize_ws(sw.group("ver") or "")

    return out


def extract_zentralen_info_from_pdf(
    pdf_path: Path,
    *,
    engine: str = "pymupdf",
    body_margin_mm: float = 20.0,
    hf_margin_mm: float = 20.0,
) -> dict[int, ZentraleInfo]:
    """Liest ein IQ8-PDF und extrahiert Zentraleninfos.

    Returns:
        dict[zentralennummer -> ZentraleInfo]
    """

    pages = _read_pdf_pages(pdf_path, engine=engine, body_margin_mm=body_margin_mm)
    if not pages:
        return {}

    sections = list_pdf_sections_from_headers(pdf_path, margin_mm=hf_margin_mm)
    text = _extract_einstellungen_zentrale_sections_from_pages(pages, sections)
    if not text:
        # Spezifikation: nur aus "Einstellungen Zentrale x" lesen.
        return {}

    infos = parse_zentralen_ausbau(text)
    # Wenn mehrfach gefunden: letzte Info gewinnt (best-effort bei Dubletten).
    return {i.nummer: i for i in infos if i.nummer is not None}


_RE_LOOP_HEADER = re.compile(
    # Manche Extraktoren kleben ein Dokumentpräfix davor (z.B. "BMA ...")
    # oder verlieren führende Leerzeichen. Daher: nicht strikt auf Zeilenanfang.
    r"^.*?Busteilnehmer\s+der\s+Analoglinie\s+(?P<loop>\d+)\s*;\s*(?P<label>.+?)\s*$",
    re.IGNORECASE,
)
# KA-Zeilen sind im PDF-Text je nach Engine/Layout nicht immer sauber:
# - Einrückungen/mehrere Spaces
# - Adresse mit führenden Nullen
# - Typ kann (selten) leer sein oder in die nächste Zeile umbrechen
_RE_KA_LINE = re.compile(
    r"^\s*KA\s*(?P<addr>\d{1,4})\s*(?P<type>.*)\s*$",
    re.IGNORECASE,
)
# Seriennummern kommen je nach Extraktor mit/ohne Punkt, mit/ohne Semikolon.
_RE_SERIAL = re.compile(
    r"SerienNr\.?\s*:\s*(?P<serial>[^;\s]+)",
    re.IGNORECASE,
)
_RE_ASSIGN = re.compile(
    r"Zuordnung\s*:\s*Gruppe\s*(?P<g>\d+)\s*/\s*Melder\s*(?P<m>\d+)",
    re.IGNORECASE,
)

_RE_OUTPUT_SIGNALGEBER = re.compile(
    r"^\s*Ansteuerung\s+Signalgeber(?:\s+durch\s+Steuergruppe\s+(?P<sg>\d+))?\s*$",
    re.IGNORECASE,
)
_RE_OUTPUT_LAUTSTAERKE = re.compile(
    # Encoding/Extraktion kann Umlaute kaputt machen (z.B. "Lautstõrke").
    r"^\s*Lautst\S*\s*:\s*(?P<pct>\d{1,3})\s*%\s*$",
    re.IGNORECASE,
)

# Kapitel: "Übersicht der Steuergruppen einer Zentrale"
_RE_SG_SECTION = re.compile(
    # In Real-World-Dumps klebt der Text manchmal direkt an eine Ziffer/
    # ein Wort (z.B. `... 1Übersicht der ...`). Daher keine harte Wortgrenze.
    # Außerdem: tolerant bei Whitespace (teilweise gehen Leerzeichen verloren).
    r"Übersicht\s*der\s*Steuergruppen\s*einer\s*Zentrale",
    re.IGNORECASE,
)

# Folgekapitel nach Steuergruppen, die das Ende des Abschnitts markieren.
# Wichtig: In Dumps kleben Kapitelüberschriften oft ohne Leerzeichen an den
# vorigen Text (z.B. `...1Übersicht der ...`). Deshalb wieder mit `\s*`.
_RE_SG_SECTION_END = re.compile(
    r"Übersicht\s*der\s*(?:Ansteuerungen|Bedingungen)\s*einer\s*Zentrale",
    re.IGNORECASE,
)


def _maybe_fix_cp437_mojibake(s: str) -> str:
    """Best-effort Fix für typische Windows-OEM-Mojibake.

    In einigen Dumps/Extraktionen landen Texte, die eigentlich `cp1252` sind,
    als falsch dekodierte OEM-Zeichen (häufig `cp437`) in Python-Strings.

    Typische Symptome (wie im User-Dump):
    - `ü` -> `³`
    - `ß` -> `▀`
    - `ä` -> `õ`

    Wenn wir diese Muster sehen, versuchen wir, die Zeichenkette via
    `cp437`->Bytes->`cp1252` zurückzuübersetzen.
    """

    if not s:
        return s

    # Schneller Vorfilter: nur wenn sehr typische OEM-Glyphen vorkommen.
    suspicious = ("▀" in s) or ("³" in s) or ("õ" in s) or ("▄" in s) or ("Í" in s)
    if not suspicious:
        return s

    before = s
    before_de = sum(before.count(ch) for ch in "äöüßÄÖÜ")

    try:
        # `errors='replace'`: wir wollen in der Praxis lieber best-effort retten
        # als bei einzelnen nicht-mappbaren Zeichen komplett scheitern.
        b = before.encode("cp437", errors="replace")
        after = b.decode("cp1252", errors="replace")
    except Exception:
        return s

    after_de = sum(after.count(ch) for ch in "äöüßÄÖÜ")

    # Nur anwenden, wenn es plausibel "deutscher" wird.
    if after_de > before_de:
        return after

    # Alternativ anwenden, wenn wir typische falsche Zeichen reduzieren.
    bad_before = sum(before.count(ch) for ch in "▀³õ")
    bad_after = sum(after.count(ch) for ch in "▀³õ")
    if bad_after < bad_before and after != before:
        return after

    return s


def _extract_ueberwachung_eol(s: str) -> tuple[str, str]:
    """Extrahiert optionales `Überwachung: <eol>`.

    Manche Meldergruppen enthalten nach `Melderart:` zusätzlich eine Zeile/Teilzeile
    `Überwachung: ...` (z.B. `Überwachung: 10 kOhm Ruhe`).

    Rückgabe: (bereinigte_meldertechnik, ueberwachung_eol)
    """

    raw = _normalize_ws(s)
    if not raw:
        return "", ""

    # `Überwachung:` kann am Ende eines MG-Blocks stehen und beim Seitenumbruch
    # können Kopfzeilen/Abschnittstitel direkt danach in die gleiche Extrakt-Zeile
    # laufen. Wir schneiden daher am nächsten strukturellen Marker ab.
    m = re.search(r"\bÜberwachung\s*:\s*(?P<eol>.+)$", raw, flags=re.IGNORECASE)
    if not m:
        return raw, ""

    eol_raw = _normalize_ws(m.group("eol"))

    # Grenzen/Marker, die *nach* dem EOL typischerweise starten können.
    # Wichtig: keine projektspezifischen Strings (Projektname ist variabel).
    boundary_candidates: list[int] = []
    for pat in [
        # Start nächster Meldergruppen-Block (ggf. auch als "Meldergruppen  10;...")
        r"(?:^|\s)(?:Meldergruppen\s*)?\d+\s*;(?=[^\n]{0,160}?Installationsort\s*:)",
        # Nächstes Kapitel/Abschnitt
        r"\bÜbersicht\s+der\b",
        r"\bZentrale\s+\d+\s*;",
        r"\bBusteilnehmer\s+der\s+Analoglinie\b",
        r"\bAnaloglinie\s*\(\s*Übersicht\s*\)",
        r"\bSteuergruppen\b",
        r"\bAnsteuerungen\b",
        r"\bBedingungen\b",
        r"\bSchaltfunktionen\b",
        # Seitenzähler / Footer
        r"\bSeite\s+\d+\s+von\s+\d+\b",
    ]:
        mm = re.search(pat, eol_raw, flags=re.IGNORECASE)
        if mm:
            boundary_candidates.append(mm.start())

    eol = eol_raw
    if boundary_candidates:
        boundary_at = min(boundary_candidates)
        eol = eol[:boundary_at].strip()

        # Beim Seitenumbruch landet zwischen `Überwachung:` und der nächsten
        # Kapitelzeile häufig noch eine (variable) Projekttitel-Zeile. Diese hat
        # typischerweise *keine* Ziffern und besteht aus mehreren groß geschriebenen
        # Wörtern. Das ist kein zuverlässiger Titel-Detektor allgemein, aber als
        # best-effort Noise-Filter *innerhalb* eines bereits erkannten Boundary-Cases
        # deutlich unabhängiger als ein fixer Projektname.
        if eol and re.search(r"\d", eol):
            m_title = re.search(
                r"\b[A-ZÄÖÜ][\wÄÖÜäöüß\-]+\b(?:\s+[A-ZÄÖÜ][\wÄÖÜäöüß\-]+\b)+",
                eol,
            )
            if m_title and m_title.start() > 0:
                tail = eol[m_title.start() :]
                if not re.search(r"\d", tail):
                    # Spezialfall: Häufiges reales Muster ist
                    # `Überwachung: 10 kOhm Ruhe <Projekttitel> ...`.
                    # Dann darf `Ruhe` nicht abgeschnitten werden.
                    if tail.lower().startswith("ruhe "):
                        rest = tail[len("Ruhe ") :]
                        m2 = re.search(
                            r"\b[A-ZÄÖÜ][\wÄÖÜäöüß\-]+\b(?:\s+[A-ZÄÖÜ][\wÄÖÜäöüß\-]+\b)+",
                            rest,
                        )
                        if m2:
                            cut_at = m_title.start() + len("Ruhe ") + m2.start()
                            eol = eol[:cut_at].strip()
                        # Falls wir keinen zweiten Titel finden: lieber nichts abschneiden,
                        # um echte EOL-Suffixe nicht zu verlieren.
                    else:
                        eol = eol[: m_title.start()].strip()

    before = raw[: m.start()].strip()
    after = ""
    # `Überwachung:` kann am Zeilenende stehen oder vor einem nächsten Block.
    # Wir wollen die Überwachung entfernen, aber sonstige Inhalte behalten.
    cleaned = _normalize_ws(" ".join(p for p in [before, after] if p))
    return cleaned, eol


_RE_MG_SECTION = re.compile(
    # In vielen Extrakten sind Umlaute kaputt (z.B. "▄bersicht" statt "Übersicht").
    # Daher sowohl korrektes `Übersicht` als auch kaputte Varianten matchen.
    # Achtung: Nach dem Mojibake-Fix kann aus `▄bersicht` wieder `Übersicht` werden.
    r"(?:Ü|[\u2580-\u259F]|\W)?bersicht\s+der\s+Meldergruppen\s+einer\s+Zentrale",
    re.IGNORECASE,
)

_RE_MG_ENTRY_START = re.compile(
    r"^\s*(?:Meldergruppen\s*)?(?P<gnr>\d+)\s*;\s*(?P<rest>.+)$",
    re.IGNORECASE,
)

# Aufbau laut User:
# <GNr>;<GText>Installationsort: <anschluss>Konfiguration:<GTyp>;<betriebsart>;<reaktion>Melderart:<meldertechnik>
_RE_MG_ENTRY = re.compile(
    r"^\s*(?P<gnr>\d+)\s*;\s*"
    r"(?P<gtext>.*?)\s*"
    r"Installationsort\s*:\s*(?P<anschluss>.*?)\s*"
    r"Konfiguration\s*:\s*(?P<gtyp>[^;]+)\s*;\s*(?P<betriebsart>[^;]+)\s*;\s*(?P<reaktion>.*?)\s*"
    r"Melderart\s*:\s*(?P<meldertechnik>.+?)\s*$",
    re.IGNORECASE,
)


_RE_MG_MELDER_LINE = re.compile(
    # Varianten:
    # - Melder <MNr>;<MText>;<MTyp>SN: <SerienNr>
    # - Melder <MNr>;<MText>;<MTyp>Lautstärke: <laut>%;SN: <SerienNr>
    # Hinweis: Umlaut kann kaputt extrahiert sein ("Lautstõrke"), daher `Lautst\S*`.
    r"^\s*Melder\s+(?P<nr>\d+)\s*;\s*"
    r"(?P<text>[^;]*?)\s*;\s*"
    r"(?P<typ>[^;]*?)\s*"
    r"(?:Lautst\S*\s*:\s*(?P<pct>\d{1,3})\s*%\s*;\s*)?"
    r"SN\s*:\s*(?P<sn>.+?)\s*$",
    re.IGNORECASE,
)

_RE_MG_MELDER_OUTPUT_SG = re.compile(
    r"^\s*Steuergruppe\s+f\S*r\s+Aktivierung\s*:\s*(?P<nr>\d+)\s*(?P<bez>.*)\s*$",
    re.IGNORECASE,
)

_RE_MG_MELDER_IN_LINK = re.compile(
    r"^\s*G(?P<in>\d+)\s*:\s*Meldergruppe\s+(?P<gnr>\d+)\s*(?P<gtext>.*)\s*$",
    re.IGNORECASE,
)

_RE_MG_MELDER_OUT_LINK = re.compile(
    r"^\s*K(?P<out>\d+)\s*:\s*Steuergruppe\s+(?P<nr>\d+)\s*;\s*(?P<bez>.*)\s*$",
    re.IGNORECASE,
)


_RE_FOOTER_DATETIME = re.compile(
    # Footer-Zeitstempel in Reports, z.B. `25.05.2026; 17:48` (oder mit Sekunden).
    # Diese Tokens können bei Seitenumbrüchen in Inhalte „hineinlaufen“.
    r"\b\d{2}\.\d{2}\.\d{4}\s*;\s*\d{1,2}:\d{2}(?::\d{2})?\b",
)


def _extract_header_footer_pymupdf(
    pdf_path: Path,
    margin_mm: float = 20.0,
) -> list[tuple[int, str, str]]:
    """Extrahiert Header/Footer-Text pro Seite anhand eines Randbereichs.

    Die Erkennung erfolgt geometrisch: alles innerhalb `margin_mm` vom oberen bzw.
    unteren Seitenrand zählt als Header/Footer.

    Hinweis:
    - Dafür benötigen wir Positionsdaten, daher ist hier PyMuPDF (`fitz`) nötig.
    - Die Rückgabe ist: (page_number_1_based, header_text, footer_text)
    """

    try:
        import fitz  # type: ignore
    except Exception as e:
        raise SystemExit(
            "Header/Footer-Extraktion benötigt PyMuPDF (`fitz`).\n\n"
            "Bitte installieren: `uv add pymupdf`\n\n"
            f"Datei: {pdf_path}\nFehler: {e}"
        )

    margin_pt = (margin_mm / 25.4) * 72.0
    doc = fitz.open(str(pdf_path))
    out: list[tuple[int, str, str]] = []

    # In Header/Footer kommen oft reine Trennlinien vor (Unterstriche/Bindestriche),
    # die nur optische Deko sind und ignoriert werden sollen.
    re_deco_runs = re.compile(r"[-_‐‑‒–—]{3,}")

    def _normalize_hf_line(s: str) -> str:
        # Ähnlich wie `_normalize_ws`, aber:
        # - KEIN Entfernen von Footer-Datum/Uhrzeit (das soll im Listing sichtbar bleiben)
        # - Entfernt optische Trennlinien (--- / ___ / ———)
        s = _maybe_fix_cp437_mojibake(s or "")
        s = s.replace("\u00a0", " ")
        s = re.sub(r"[\u2580-\u259F]", " ", s)
        s = re_deco_runs.sub(" ", s)
        return re.sub(r"\s+", " ", s).strip()

    for i in range(doc.page_count):
        page = doc.load_page(i)
        page_nr = i + 1
        h = float(page.rect.height)
        top_max = margin_pt
        bottom_min = max(0.0, h - margin_pt)

        # `words` liefert bereits eine brauchbare Segmentierung inkl. line/block-IDs.
        # Format: [x0, y0, x1, y1, "word", block_no, line_no, word_no]
        words = page.get_text("words")

        header_words = [w for w in words if float(w[3]) <= top_max]
        footer_words = [w for w in words if float(w[1]) >= bottom_min]

        def _join_words(ws: list[list]) -> str:
            if not ws:
                return ""
            # Sortierung: oben->unten, links->rechts; stabile Gruppierung über block/line.
            ws_sorted = sorted(ws, key=lambda w: (int(w[5]), int(w[6]), float(w[1]), float(w[0]), int(w[7])))
            lines: dict[tuple[int, int], list[str]] = {}
            for w in ws_sorted:
                key = (int(w[5]), int(w[6]))
                lines.setdefault(key, []).append(str(w[4]))
            joined_lines: list[str] = []
            for key in sorted(lines.keys()):
                joined_lines.append(" ".join(lines[key]))
            return "\n".join(_normalize_hf_line(x) for x in joined_lines if _normalize_hf_line(x))

        header_text = _join_words(header_words)
        footer_text = _join_words(footer_words)
        out.append((page_nr, header_text, footer_text))

    # Konsistenz-Check: Projektbezeichnung (1. Header-Zeile) muss auf allen Seiten
    # identisch sein. Sonst ist die headerbasierte Abschnittserkennung nicht zuverlässig.
    _assert_header_project_title_consistent(out, pdf_path)

    return out


def _normalize_ws(s: str) -> str:
    s = _maybe_fix_cp437_mojibake(s or "")
    s = s.replace("\u00a0", " ")
    # PDF-Text-Extrakte enthalten manchmal Blockgrafik-Zeichen (z.B. U+2580..U+259F)
    # die auf Windows-Konsolen (cp1252) nicht ausgebbar sind.
    s = re.sub(r"[\u2580-\u259F]", " ", s)
    # In manchen Reports steht in der Fußzeile pro Seite ein Datum/Zeitstempel
    # wie `25.05.2026; 17:48`. Bei Layout-/Extraktionsartefakten kann dieser
    # Token in Datenzeilen landen und muss herausgefiltert werden.
    s = _RE_FOOTER_DATETIME.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def _shorten_section_title_for_list_sections(title: str) -> str:
    """Kürzt lange, inhaltsartige Zeilen auf den eigentlichen Abschnittstitel.

    Wird in `list_pdf_sections()` verwendet, um zu verhindern, dass Fließtext
    (z.B. `Anzahl ...`, `Installierte ...`) an Abschnittsbezeichnungen
    angehängt wird.
    """

    t = (title or "").strip()
    low = t.lower()

    # Kapitel, die in der Praxis *immer* nur als Titel relevant sind.
    if low.startswith("netzwerkdaten"):
        return "Netzwerkdaten"
    if low.startswith("analoglinie") and "(übersicht" in low:
        return "Analoglinie (Übersicht)"

    # Häufige Untertitel: lieber den Kern behalten.
    if "übersicht der geräte des netzwerks" in low:
        return "Übersicht der Geräte des Netzwerks"

    # Zentralenausbau: Es reicht i.d.R. bis zur Bezeichnung; danach folgt Statistik.
    if low.startswith("zentralenausbau"):
        m = re.match(
            r"^Zentralenausbau\s*Zentralennummer\s*(?P<nr>\d+)\s*:\s*(?P<typ>[^;]+?)\s*;\s*Bezeichnung\s*:\s*(?P<bez>.+?)(?=\s+(?:Ausbau|Installierte|automatische|nicht\s+automatische|Koppler|Signalgeber|Gruppenintervalle|Anzahl)\b|$)",
            t,
            flags=re.IGNORECASE,
        )
        if m:
            nr = m.group("nr").strip()
            typ = _normalize_ws(m.group("typ")).strip()
            bez = _normalize_ws(m.group("bez")).strip()
            return f"Zentralenausbau Zentralennummer {nr}: {typ}; Bezeichnung: {bez}".strip()

        cut_markers = [
            "installierte busteilnehmer",
            "automatische melder",
            "nicht automatische melder",
            "koppler",
            "signalgeber",
            "gruppenintervalle",
            "anzahl:",
        ]
        cut_at: Optional[int] = None
        for mk in cut_markers:
            p = low.find(mk)
            if p != -1:
                cut_at = p if cut_at is None else min(cut_at, p)
        if cut_at is not None and cut_at > 0:
            return _normalize_ws(t[:cut_at]).strip()

        return "Zentralenausbau"

    return t


def _strip_underline_decoration(s: str) -> str:
    s = s or ""
    # In den Dumps sind Kapitelzeilen oft mit langen Unterstrichen/Blockzeichen dekoriert.
    return re.sub(r"[_\-\u2580\u2584\u2588]{3,}.*$", "", s).strip()


def _cut_mg_optional_tail(meldertechnik: str) -> str:
    """Schneidet optionale Folgeinfos nach `Melderart:` ab.

    In den Reports können nach `Melderart: ...` noch weitere Blöcke kommen
    (z.B. `Melder  1; ...`, `Überwachung: ...`, `Lautst...` etc.).
    Diese ignorieren wir vorerst.
    """

    s = _normalize_ws(meldertechnik)
    if not s:
        return ""

    candidates: list[int] = []
    for pat in [
        r"\bMelder\s+\d+\s*;",
        r"\bMelder\s+\d+\b",
        r"\bÜberwachung\s*:",
        r"\bLautst",
        r"\bSteuergruppe\b",
        r"\bSN\s*:",
        # Seiten-/Abschnitts-Kopfzeilen, die bei Seitenumbrüchen mitten in einen MG-Block geraten können.
        # Diese Texte sind nicht Teil der Meldertechnik und müssen abgeschnitten werden.
        r"\bZentrale\s+\d+\s*;",
        r"\bÜbersicht\s+der\b",
        r"\bSteuergruppen\b",
        r"\bAnsteuerungen\b",
        r"\bBedingungen\b",
        r"\bSchaltfunktionen\b",
        r"\bSeite\s+\d+\s+von\s+\d+\b",
    ]:
        m = re.search(pat, s, flags=re.IGNORECASE)
        if m:
            candidates.append(m.start())

    if candidates:
        s = s[: min(candidates)].strip()
    return s


def _split_mg_meldertechnik_and_tail(meldertechnik: str) -> tuple[str, str]:
    """Splittet `Melderart:`-Inhalt in (Technik, Tail) für Melder-Details.

    In den Reports hängt nach der eigentlichen Meldertechnik oft ein Detailblock
    mit `Melder ...`/`Überwachung:`/`Steuergruppe ...` an. Für die MG-Tabelle
    wollen wir die Technik separat, aber den Tail für die Melder-Extraktion
    behalten.
    """

    s = _normalize_ws(meldertechnik)
    if not s:
        return "", ""

    candidates: list[int] = []
    for pat in [
        r"\bMelder\s+\d+\s*;",
        r"\bMelder\s+\d+\b",
        r"\bÜberwachung\s*:",
        r"\bLautst",
        r"\bSteuergruppe\b",
        r"\bSN\s*:",
        # Seiten-/Abschnitts-Kopfzeilen, die bei Seitenumbrüchen mitten in einen MG-Block geraten können.
        r"\bZentrale\s+\d+\s*;",
        r"\bÜbersicht\s+der\b",
        r"\bSteuergruppen\b",
        r"\bAnsteuerungen\b",
        r"\bBedingungen\b",
        r"\bSchaltfunktionen\b",
        r"\bSeite\s+\d+\s+von\s+\d+\b",
    ]:
        m = re.search(pat, s, flags=re.IGNORECASE)
        if m:
            candidates.append(m.start())

    if not candidates:
        return s, ""

    cut = min(candidates)
    return s[:cut].strip(), s[cut:].strip()


def parse_meldergruppen_overview(text: str) -> list[MeldergruppenEntry]:
    """Parst Meldergruppen aus Abschnitten `Übersicht der Meldergruppen einer Zentrale`.

    Erwartet, dass `text` bereits ein PDF-Extrakt oder ein entsprechender Textdump ist.
    """

    entries: list[MeldergruppenEntry] = []

    def _split_packed_mg_line(line: str) -> list[str]:
        """Splittet Zeilen, in denen mehrere Meldergruppen hintereinander kleben.

        Heuristik: Ein echter neuer Meldergruppen-Start enthält i.d.R. `GNr; ... Installationsort:`.
        Das verhindert False-Positives wie `Gruppe 601/Melder 1 ;`.
        """

        s = line or ""
        if not s:
            return []

        # Startmuster auch mitten in der Zeile erkennen.
        start_re = re.compile(
            r"(?:(?<=^)|(?<=\s))(?:Meldergruppen\s*)?\d+\s*;(?=[^\n]{0,160}?Installationsort\s*:)",
            re.IGNORECASE,
        )

        starts = [m.start() for m in start_re.finditer(s)]
        if not starts:
            return [s]

        parts: list[str] = []
        # Wenn der erste Start mitten in der Zeile liegt, ist das Prefix eine Fortsetzung
        # des vorherigen Eintrags (z.B. "Melderart: ..."). Das behalten wir als eigene Zeile,
        # damit es nicht in den nächsten MG-Eintrag hineinläuft.
        if starts[0] > 0:
            prefix = s[: starts[0]].strip()
            if prefix:
                parts.append(prefix)

        for i, st in enumerate(starts):
            en = starts[i + 1] if i + 1 < len(starts) else len(s)
            part = s[st:en].strip()
            if part:
                parts.append(part)
        return parts

    # Vor-Normalisierung: Manche Extrakte kleben mehrere Meldergruppen in *eine* Zeile.
    # Beispiel: "...Melderart: ... 20; ...Installationsort: ..."
    # => wir splitten solche Zeilen anhand der Heuristik oben.
    raw_lines: list[str] = []
    for raw in (text or "").splitlines():
        cleaned = _normalize_ws(_strip_underline_decoration(raw))
        if not cleaned:
            continue
        raw_lines.extend(_split_packed_mg_line(cleaned))

    lines = raw_lines

    zentrale_title = ""
    in_section = False

    # Buffer für umgebrochene MG-Definitionen
    cur_raw: list[str] = []
    cur_gnr: Optional[int] = None

    def _parse_melder_details(detail_text: str) -> list[MelderEntry]:
        out: list[MelderEntry] = []
        cur: MelderEntry | None = None
        for raw in (detail_text or "").splitlines():
            ln = _normalize_ws(raw)
            if not ln:
                continue

            m_m = _RE_MG_MELDER_LINE.match(ln)
            if m_m:
                try:
                    nr = int((m_m.group("nr") or "").strip())
                except Exception:
                    cur = None
                    continue

                text_ = _normalize_ws(m_m.group("text") or "")
                typ_ = _normalize_ws(m_m.group("typ") or "")
                sn_ = _normalize_ws(m_m.group("sn") or "")

                pct: Optional[int] = None
                try:
                    pct_s = (m_m.group("pct") or "").strip()
                    if pct_s:
                        pct = int(pct_s)
                except Exception:
                    pct = None

                cur = MelderEntry(
                    melder_nr=nr,
                    melder_text=text_,
                    melder_typ=typ_,
                    serial_nr=sn_,
                    lautstaerke_pct=pct,
                )
                out.append(cur)
                continue

            if cur is None:
                continue

            m_sg = _RE_MG_MELDER_OUTPUT_SG.match(ln)
            if m_sg:
                try:
                    cur.output_steuergruppe = int((m_sg.group("nr") or "").strip())
                except Exception:
                    cur.output_steuergruppe = None
                cur.output_steuergruppe_bezeichnung = _normalize_ws(m_sg.group("bez") or "")
                continue

            m_in = _RE_MG_MELDER_IN_LINK.match(ln)
            if m_in:
                try:
                    in_nr = int((m_in.group("in") or "").strip())
                    gnr = int((m_in.group("gnr") or "").strip())
                except Exception:
                    continue
                gtext = _normalize_ws(m_in.group("gtext") or "")
                cur.in_zuordnungen.append((in_nr, gnr, gtext))
                continue

            m_out = _RE_MG_MELDER_OUT_LINK.match(ln)
            if m_out:
                try:
                    out_nr = int((m_out.group("out") or "").strip())
                    sg_nr = int((m_out.group("nr") or "").strip())
                except Exception:
                    continue
                bez = _normalize_ws(m_out.group("bez") or "")
                cur.out_zuordnungen.append((out_nr, sg_nr, bez))
                continue

        return out

    def _flush() -> None:
        nonlocal cur_raw, cur_gnr
        if cur_gnr is None or not cur_raw:
            cur_raw = []
            cur_gnr = None
            return

        # Wichtig: `cur_raw` kann neben dem MG-Header auch Melder-Detailzeilen enthalten.
        # Für das MG-Match dürfen wir diese nicht in einen Stream flatten, sonst
        # „kleben“ sie an `Melderart:` und laufen in die Tail-Extraktion hinein.
        header_lines: list[str] = []
        detail_lines: list[str] = []
        in_details = False
        for ln in cur_raw:
            if not in_details and (
                _RE_MG_MELDER_LINE.match(ln)
                or _RE_MG_MELDER_OUTPUT_SG.match(ln)
                or _RE_MG_MELDER_IN_LINK.match(ln)
                or _RE_MG_MELDER_OUT_LINK.match(ln)
                or ln.strip().lower().startswith("melder ")
            ):
                in_details = True
            (detail_lines if in_details else header_lines).append(ln)

        joined = _normalize_ws(" ".join(header_lines))
        joined = re.sub(r"^Meldergruppen\s+", "", joined, flags=re.IGNORECASE).strip()

        m = _RE_MG_ENTRY.match(joined)
        if m:
            meldertechnik_raw = m.group("meldertechnik")
            meldertechnik_raw, ueberwachung = _extract_ueberwachung_eol(meldertechnik_raw)
            meldertechnik, tail = _split_mg_meldertechnik_and_tail(meldertechnik_raw)

            # Melder-Detailblock: kann direkt im Tail hängen und/oder in Folgezeilen stehen.
            detail_parts: list[str] = []
            if tail:
                detail_parts.append(tail)
            if detail_lines:
                detail_parts.extend(detail_lines)
            melder_details_text = "\n".join(detail_parts)
            melder_entries = _parse_melder_details(melder_details_text)

            entries.append(
                MeldergruppenEntry(
                    zentrale_title=zentrale_title,
                    group_nr=int(m.group("gnr")),
                    group_text=_normalize_ws(m.group("gtext")),
                    anschluss=_normalize_ws(m.group("anschluss")),
                    group_typ=_normalize_ws(m.group("gtyp")),
                    betriebsart=_normalize_ws(m.group("betriebsart")),
                    reaktion=_normalize_ws(m.group("reaktion")),
                    meldertechnik=meldertechnik,
                    ueberwachung=ueberwachung,
                    melder=melder_entries,
                )
            )
        else:
            # Best-effort: Wenn das strikte Muster nicht matcht, ignorieren wir den Eintrag
            # (sonst riskieren wir falsche Feldzuordnungen).
            pass

        cur_raw = []
        cur_gnr = None

    for ln in lines:
        if not ln:
            continue

        low = ln.lower()

        # Seitenkopf/-fuß auslassen
        if low.startswith("seite "):
            continue

        # Kapitelzeile kann vorangestellten Projektnamen enthalten und Tokens "verkleben".
        if _RE_MG_SECTION.search(ln):
            _flush()
            in_section = True
            # Titelkontext: alles bis zur Überschrift (ohne Deko)
            title = re.split(_RE_MG_SECTION, ln, maxsplit=1)[0]
            zentrale_title = _normalize_ws(title)
            continue

        if not in_section:
            continue

        m_start = _RE_MG_ENTRY_START.match(ln)
        if m_start:
            # neuer MG-Eintrag
            _flush()
            try:
                cur_gnr = int(m_start.group("gnr"))
            except Exception:
                cur_gnr = None
            cur_raw = [ln]
            continue

        # Fortsetzungszeile zu aktuellem Eintrag
        if cur_gnr is not None:
            # Kopfzeilen, die mitten im Block auftauchen können, ausfiltern
            if _RE_MG_SECTION.search(ln):
                # wirkt wie Seitenkopf für das gleiche Kapitel
                continue
            if "zentrale" in low and "übersicht der meldergruppen" in low:
                continue
            cur_raw.append(ln)

    _flush()
    return entries


def _print_meldergruppen(entries: list[MeldergruppenEntry]) -> None:
    if not entries:
        print("Keine Meldergruppen-Einträge gefunden.")
        return

    try:
        from rich.console import Console
        from rich.table import Table
    except Exception:
        # Plain-Fallback
        for e in entries:
            melder_txt = ""
            if e.melder:
                melder_lines: list[str] = []
                for m in e.melder:
                    tail = f" SN: {m.serial_nr}" if m.serial_nr else ""
                    if m.lautstaerke_pct is not None:
                        tail = f" Lautstärke: {m.lautstaerke_pct}%" + (f";{tail.strip()}" if tail else "")
                    base = f"Melder {m.melder_nr}; {m.melder_text}; {m.melder_typ}".strip()
                    melder_lines.append((base + (" " + tail if tail else "")).strip())
                    if m.output_steuergruppe is not None or m.output_steuergruppe_bezeichnung:
                        melder_lines.append(
                            f"  Steuergruppe für Aktivierung: {m.output_steuergruppe or ''} {m.output_steuergruppe_bezeichnung}".strip()
                        )
                    for in_nr, gnr, gtext in m.in_zuordnungen:
                        melder_lines.append(f"  G{in_nr}: Meldergruppe {gnr} {gtext}".strip())
                    for out_nr, sg_nr, bez in m.out_zuordnungen:
                        melder_lines.append(f"  K{out_nr}: Steuergruppe {sg_nr}; {bez}".strip())
                melder_txt = " | Melder: " + " / ".join(melder_lines)
            print(
                f"{e.zentrale_title} | {e.group_nr}; {e.group_text} | Installationsort: {e.anschluss} | "
                f"Konfiguration: {e.group_typ}; {e.betriebsart}; {e.reaktion} | Melderart: {e.meldertechnik}"
                + (f" | Überwachung: {e.ueberwachung}" if e.ueberwachung else "")
                + melder_txt
            )
        return

    console = Console()

    def _melder_table_for_group(e: MeldergruppenEntry, *, nested: bool) -> Table:
        # Wenn die Tabelle als Untertabelle *innerhalb* der Gruppen-Tabelle gerendert wird,
        # wirkt ein eigener Titel redundant und verschiebt das Layout.
        title: str | None
        if nested:
            title = None
        else:
            title = f"Melder — MG {e.group_nr}" if e.group_nr is not None else "Melder"
            if e.group_text:
                title += f" — {e.group_text}"

        from rich import box

        mt = Table(title=title, show_lines=False, box=box.SQUARE)
        mt.add_column("MNr", justify="right", no_wrap=True)
        mt.add_column("MText", overflow="fold")
        mt.add_column("MTyp", overflow="fold")
        mt.add_column("Laut%", justify="right", no_wrap=True)
        mt.add_column("SN", no_wrap=True)
        mt.add_column("Strg", justify="right", no_wrap=True)
        mt.add_column("Zuordnungen", overflow="fold")

        for m in sorted(e.melder or [], key=lambda x: x.melder_nr):
            links: list[str] = []
            for in_nr, gnr, gtext in m.in_zuordnungen:
                links.append(f"G{in_nr}: MG {gnr} {gtext}".strip())
            for out_nr, sg_nr, bez in m.out_zuordnungen:
                links.append(f"K{out_nr}: SG {sg_nr}; {bez}".strip())
            if m.output_steuergruppe is not None or m.output_steuergruppe_bezeichnung:
                sg = "" if m.output_steuergruppe is None else str(m.output_steuergruppe)
                links.append(f"Aktivierung: {sg} {m.output_steuergruppe_bezeichnung}".strip())

            mt.add_row(
                str(m.melder_nr),
                m.melder_text,
                m.melder_typ,
                "" if m.lautstaerke_pct is None else str(m.lautstaerke_pct),
                m.serial_nr,
                "" if m.output_steuergruppe is None else str(m.output_steuergruppe),
                "\n".join(links),
            )
        return mt

    # Gruppierung nach Zentrale/BMZ-Titel
    by_ctx: dict[str, list[MeldergruppenEntry]] = {}
    for e in entries:
        by_ctx.setdefault(e.zentrale_title or "(ohne Titel)", []).append(e)

    for ctx in sorted(by_ctx.keys()):
        # show_lines=True damit die Untertabelle optisch „unter“ der Gruppenzeile steht.
        t = Table(title=ctx, show_lines=True)
        t.add_column("GNr", justify="right", no_wrap=True)
        t.add_column("GText")
        t.add_column("Anschluss")
        t.add_column("GTyp", no_wrap=True)
        t.add_column("Betriebsart", no_wrap=True)
        t.add_column("Reaktion")
        t.add_column("Meldertechnik")
        t.add_column("Überwachung")

        for e in sorted(by_ctx[ctx], key=lambda x: x.group_nr):
            t.add_row(
                str(e.group_nr),
                e.group_text,
                e.anschluss,
                e.group_typ,
                e.betriebsart,
                e.reaktion,
                e.meldertechnik,
                e.ueberwachung,
            )
            if e.melder:
                t.add_row(
                    "",
                    _melder_table_for_group(e, nested=True),
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                )
        console.print(t)


def parse_steuergruppen_overview(text: str) -> list[SteuergruppenEntry]:
    """Parst Steuergruppen aus Abschnitten `Übersicht der Steuergruppen einer Zentrale`.

    Aufbau (vereinfacht):
      <StrgNr>;<Bezeichnung>
      Installationsort:<anschluss>
      Abschaltung bei:<abschaltung>
      Konfiguration:<Ansteuertyp>
      Kontaktart:<Kontaktart>

    Optional:
      Verwendet von:<used_by>
      Ansteuerung durch:<triggered_by>

    Sonderfall: `Bedienfeld-LED` ohne StrgNr.
    """

    def _split_packed_sg_line(line: str) -> list[str]:
        """Splittet Zeilen, in denen mehrere Steuergruppen aneinander kleben.

        Heuristik: Ein echter neuer Start ist i.d.R. `<nr>; <text>`.
        Um False-Positives zu reduzieren, verlangen wir (best-effort), dass
        innerhalb der nächsten ~200 Zeichen mindestens `Installationsort:` folgt.
        """

        s = line or ""
        if not s:
            return []

        start_re = re.compile(
            r"(?:(?<=^)|(?<=\s))(?:Steuergruppen\s*)?\d+\s*;(?=[^\n]{0,220}?\bInstallationsort\s*:)",
            re.IGNORECASE,
        )
        starts = [m.start() for m in start_re.finditer(s)]
        if not starts:
            return [s]

        parts: list[str] = []
        if starts[0] > 0:
            prefix = s[: starts[0]].strip()
            if prefix:
                parts.append(prefix)

        for i, st in enumerate(starts):
            en = starts[i + 1] if i + 1 < len(starts) else len(s)
            part = s[st:en].strip()
            if part:
                parts.append(part)
        return parts

    def _as_bullets(s: str) -> str:
        raw = _normalize_ws(s)
        if not raw:
            return ""
        # Bullet-Punkte werden im Dump meist als "- Foo" geführt, aber können in
        # eine Zeile kleben. Wir machen daraus lesbare Zeilen.
        raw = re.sub(r"\s*-\s+(?=\S)", "\n- ", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw).strip()
        return raw

    def _cut_at_structural_boundary(s: str) -> str:
        """Schneidet Seitenkopf/Abschnittstitel ab, die in einen Block laufen können."""

        raw = _normalize_ws(s)
        if not raw:
            return ""

        candidates: list[int] = []
        for pat in [
            r"\bSeite\s+\d+\s+von\s+\d+\b",
            r"\bÜbersicht\s+der\b",
            r"\bZentrale\s+\d+\s*;",
            r"\bBusteilnehmer\s+der\s+Analoglinie\b",
            r"\bAnaloglinie\s*\(\s*Übersicht\s*\)",
        ]:
            m = re.search(pat, raw, flags=re.IGNORECASE)
            if m:
                candidates.append(m.start())
        if candidates:
            raw = raw[: min(candidates)].strip()
        return raw

    # Vor-Normalisierung & Zeilen-Splitting
    raw_lines: list[str] = []
    for raw in (text or "").splitlines():
        cleaned = _normalize_ws(_strip_underline_decoration(raw))
        if not cleaned:
            continue
        raw_lines.extend(_split_packed_sg_line(cleaned))

    entries: list[SteuergruppenEntry] = []

    zentrale_title = ""
    in_section = False

    cur: Optional[SteuergruppenEntry] = None
    cur_lines: list[str] = []

    def _flush() -> None:
        nonlocal cur, cur_lines
        if cur is None:
            cur_lines = []
            return

        joined = _normalize_ws(" ".join(cur_lines))
        joined = re.sub(r"^Steuergruppen\s+", "", joined, flags=re.IGNORECASE).strip()

        # Feld-Extraktion
        def _pick(label: str, next_labels: list[str]) -> str:
            # erlaubt verklebte Tokens wie "Installationsort:fooKonfiguration:bar"
            nxt = "|".join(re.escape(x) for x in next_labels)
            # Wenn es keine Folgelabels gibt (z.B. bei "Ansteuerung durch"),
            # matchen wir bis zum Zeilenende.
            if not nxt:
                next_guard = r"$"
            else:
                # Wenn `nxt` Alternativen enthält, müssen wir gruppieren.
                # Ohne Alternativen ist die Klammer unnötig (und triggert Linter-Warnungen).
                next_guard = rf"(?:{nxt})\s*:" if "|" in nxt else rf"{nxt}\s*:"
            m = re.search(
                # KEINE Wortgrenze: in Real-World-Extraktion kleben Labels oft direkt
                # an den vorherigen Text (z.B. `SammelstörungInstallationsort:`).
                rf"{re.escape(label)}\s*:\s*(?P<v>.+?)\s*(?={next_guard})",
                joined,
                flags=re.IGNORECASE,
            )
            if not m:
                return ""
            return _cut_at_structural_boundary(m.group("v"))

        cur.installationsort = _pick(
            "Installationsort",
            [
                "Abschaltung bei",
                "Konfiguration",
                "Kontaktart",
                "Verwendet von",
                "Ansteuerung durch",
            ],
        )
        cur.abschaltung = _as_bullets(
            _pick(
                "Abschaltung bei",
                ["Konfiguration", "Kontaktart", "Verwendet von", "Ansteuerung durch"],
            )
        )
        cur.konfiguration = _pick(
            "Konfiguration",
            ["Kontaktart", "Verwendet von", "Ansteuerung durch"],
        )
        cur.kontaktart = _pick(
            "Kontaktart",
            ["Verwendet von", "Ansteuerung durch"],
        )
        cur.verwendet_von = _as_bullets(_pick("Verwendet von", ["Ansteuerung durch"]))
        cur.ansteuerung_durch = _as_bullets(_pick("Ansteuerung durch", []))

        entries.append(cur)
        cur = None
        cur_lines = []

    # Startmuster
    sg_start_re = re.compile(
        r"^(?:Steuergruppen\s*)?(?P<nr>\d+)\s*;\s*(?P<bez>.+)$",
        re.IGNORECASE,
    )

    # In Real-World-Dumps kann ein neuer Steuergruppen-Start am Ende einer
    # Fortsetzungszeile „mitlaufen“, z.B. in `Ansteuerung durch`:
    #   "... Meldesektor 12 13; ..."
    # Dann muss die Zeile gesplittet werden, sonst „verschmilzt“ der nächste
    # Eintrag mit dem vorherigen.
    embedded_start_re = re.compile(
        r"(?<=\s)(?:Steuergruppen\s*)?(?P<nr>\d+)\s*;\s*(?=\S)",
        re.IGNORECASE,
    )

    from collections import deque

    q = deque(raw_lines)
    while q:
        ln = q.popleft()
        if not ln:
            continue

        low = ln.lower()
        if low.startswith("seite "):
            continue

        # Ende des Steuergruppen-Abschnitts: danach folgen andere Kapitel, die
        # nicht mehr zum aktuellen Block gehören.
        # Beispiel aus Real-World-Dumps:
        #   "...Übersicht der Ansteuerungen einer Zentrale" / "...Bedingungen..."
        if in_section and _RE_SG_SECTION_END.search(ln):
            _flush()
            in_section = False
            # Der Kapitelwechsel selbst ist kein Dateninhalt.
            continue

        # Kapitelzeile (kann bei Seitenumbrüchen innerhalb eines Blocks erneut auftauchen)
        if _RE_SG_SECTION.search(ln):
            in_section = True
            title = re.split(_RE_SG_SECTION, ln, maxsplit=1)[0]
            new_zentrale_title = _normalize_ws(title)

            # Wenn die Kapitelzeile innerhalb einer laufenden Steuergruppe erneut erscheint,
            # ist das typischerweise ein Seitenkopf. Dann darf der aktuelle Block nicht
            # geflusht werden, sonst gehen die nachfolgenden Felder (Konfiguration/Kontaktart
            # usw.) verloren.
            if cur is not None and cur_lines:
                if new_zentrale_title == zentrale_title or not new_zentrale_title:
                    continue

            _flush()
            zentrale_title = new_zentrale_title
            continue

        if not in_section:
            continue

        # Sonderfall: Bedienfeld-LED kann am Ende einer Fortsetzungszeile kleben,
        # z.B. in `Ansteuerung durch`:
        #   "... Meldesektor 13 Bedienfeld-LEDInstallationsort: Bedienteil ..."
        # Dann muss die Zeile gesplittet werden, sonst geht der Eintrag als eigener
        # Block verloren.
        if cur is not None:
            low_ln = _normalize_ws(ln).lower()
            idx = low_ln.find("bedienfeld-led")
            if idx > 0:
                # Split an exakt der Stelle im Originalstring (nicht im normalisierten),
                # um möglichst wenig zu verändern.
                # Wir suchen deshalb nochmal im Original (case-insensitiv).
                m_led = re.search(r"bedienfeld-led", ln, flags=re.IGNORECASE)
                if m_led and m_led.start() > 0:
                    left = _normalize_ws(ln[: m_led.start()]).strip()
                    right = _normalize_ws(ln[m_led.start() :]).strip()
                    if left:
                        cur_lines.append(left)
                    _flush()
                    if right:
                        q.appendleft(right)
                    continue

        # Sonderfall: Bedienfeld-LED (keine Nummer)
        if _normalize_ws(ln).lower().startswith("bedienfeld-led"):
            _flush()
            cur = SteuergruppenEntry(
                zentrale_title=zentrale_title,
                strg_nr=None,
                bezeichnung="Bedienfeld-LED",
            )
            cur_lines = [ln]
            continue

        m = sg_start_re.match(ln)
        if m:
            _flush()
            try:
                nr = int(m.group("nr"))
            except Exception:
                nr = None

            bez = _normalize_ws(m.group("bez"))
            # In manchen Dumps kleben bereits die ersten Felder direkt an die Bezeichnung
            # (z.B. `SammelstörungInstallationsort: ...`). Dann darf nur der Teil vor dem
            # ersten Label als Bezeichnung übernommen werden.
            m_cut = re.search(
                r"(?:Installationsort|Abschaltung\s+bei|Konfiguration|Kontaktart|Verwendet\s+von|Ansteuerung\s+durch)\s*:\s*",
                bez,
                flags=re.IGNORECASE,
            )
            if m_cut:
                bez = bez[: m_cut.start()].strip()

            cur = SteuergruppenEntry(
                zentrale_title=zentrale_title,
                strg_nr=nr,
                bezeichnung=bez,
            )
            cur_lines = [ln]
            continue

        # Eingebetteter neuer Start mitten in einer Fortsetzungszeile
        if cur is not None:
            m_emb = embedded_start_re.search(ln)
            if m_emb and m_emb.start() > 0:
                left = _normalize_ws(ln[: m_emb.start()]).strip()
                right = _normalize_ws(ln[m_emb.start() :]).strip()

                # Guard gegen offensichtliche False-Positives
                if right.lower().startswith(("seite ", "übersicht ")):
                    m_emb = None
                else:
                    if left:
                        cur_lines.append(left)
                    _flush()
                    if right:
                        q.appendleft(right)
                    continue

        # Fortsetzung
        if cur is not None:
            # wiederholte Kapitelzeilen/Headers können in Blocks auftauchen
            if _RE_SG_SECTION.search(ln):
                continue
            cur_lines.append(ln)

    _flush()
    return entries


def _print_steuergruppen(entries: list[SteuergruppenEntry]) -> None:
    if not entries:
        print("Keine Steuergruppen-Einträge gefunden.")
        return

    try:
        from rich.console import Console
        from rich.table import Table
    except Exception:
        for e in entries:
            nr = "" if e.strg_nr is None else str(e.strg_nr)
            print(
                f"{e.zentrale_title} | {nr}; {e.bezeichnung} | Installationsort: {e.installationsort} | "
                f"Abschaltung bei: {e.abschaltung} | Konfiguration: {e.konfiguration} | Kontaktart: {e.kontaktart}"
                + (f" | Verwendet von: {e.verwendet_von}" if e.verwendet_von else "")
                + (f" | Ansteuerung durch: {e.ansteuerung_durch}" if e.ansteuerung_durch else "")
            )
        return

    console = Console()

    by_ctx: dict[str, list[SteuergruppenEntry]] = {}
    for e in entries:
        by_ctx.setdefault(e.zentrale_title or "(ohne Titel)", []).append(e)

    for ctx in sorted(by_ctx.keys()):
        t = Table(title=ctx, show_lines=False)
        t.add_column("StrgNr", justify="right", no_wrap=True)
        t.add_column("Bezeichnung")
        t.add_column("Installationsort")
        t.add_column("Abschaltung bei")
        t.add_column("Konfiguration", no_wrap=False)
        t.add_column("Kontaktart", no_wrap=True)
        t.add_column("Verwendet von")
        t.add_column("Ansteuerung durch")

        def _sort_key(x: SteuergruppenEntry) -> tuple[int, str]:
            # Bedienfeld-LED ohne Nr ans Ende
            return (10**9 if x.strg_nr is None else x.strg_nr, x.bezeichnung or "")

        for e in sorted(by_ctx[ctx], key=_sort_key):
            nr = "" if e.strg_nr is None else str(e.strg_nr)
            t.add_row(
                nr,
                e.bezeichnung,
                e.installationsort,
                e.abschaltung,
                e.konfiguration,
                e.kontaktart,
                e.verwendet_von,
                e.ansteuerung_durch,
            )

        console.print(t)


def _read_pdf_text(pdf_path: Path, engine: str = "pymupdf") -> str:
    """Liest Text aus PDF.

    Hinweis: Für PDF-Input verwenden wir nur noch PyMuPDF (`fitz`). Das alte
    `pypdf`-Backend ist bewusst deaktiviert.

    `engine` bleibt für CLI/API-Kompatibilität erhalten, hat aber keine Wirkung.
    """

    _ = engine

    try:
        import fitz  # type: ignore

        doc = fitz.open(str(pdf_path))
        parts: list[str] = []
        for page in doc:
            parts.append(page.get_text("text") or "")
        return _maybe_fix_cp437_mojibake("\n".join(parts))
    except Exception as e:
        raise SystemExit(
            "Konnte PDF nicht mit PyMuPDF lesen.\n\n"
            "Optionen:\n"
            "  1) PyMuPDF installieren: `uv add pymupdf`\n"
            "  2) Oder `--text` verwenden (extern extrahierter Text)\n\n"
            f"Datei: {pdf_path}\nFehler: {e}"
        )


def _read_pdf_pages(
    pdf_path: Path,
    engine: str = "pymupdf",
    body_margin_mm: float = 20.0,
) -> list[str]:
    """Liest PDF seitenweise als Text.

    WICHTIG: Für die Listings (Analoglinien/Meldergruppen/Steuergruppen) lesen wir
    bewusst nur den *Body*-Bereich einer Seite:
      - von oberer Seitenkante + `body_margin_mm`
      - bis untere Seitenkante - `body_margin_mm`

    Damit werden Header/Footer-Texte (Projektname, Seite X von Y, Datum/Uhrzeit,
    Trennlinien) gar nicht erst in den Parser-Input gemischt.

    Hinweis: Für PDF-Input verwenden wir nur noch PyMuPDF (`fitz`). Das alte
    `pypdf`-Backend ist bewusst deaktiviert.

    `engine` bleibt für CLI/API-Kompatibilität erhalten, hat aber keine Wirkung.
    """

    _ = engine

    try:
        import fitz  # type: ignore

        doc = fitz.open(str(pdf_path))
        pages: list[str] = []

        # 1 inch = 25.4 mm, PDF points = 72 per inch
        pt_per_mm = 72.0 / 25.4
        margin_pt = max(0.0, float(body_margin_mm) * pt_per_mm)

        for page in doc:
            r = page.rect
            top = min(r.height, margin_pt)
            bottom = max(0.0, r.height - margin_pt)
            if bottom <= top:
                clip = r
            else:
                clip = fitz.Rect(r.x0, r.y0 + top, r.x1, r.y0 + bottom)

            # `clip` sorgt dafür, dass Header/Footer außerhalb des Bereichs nicht
            # im Text auftauchen.
            pages.append(_maybe_fix_cp437_mojibake(page.get_text("text", clip=clip) or ""))

        return pages
    except Exception as e:
        raise SystemExit(
            "Konnte PDF nicht mit PyMuPDF lesen.\n\n"
            "Optionen:\n"
            "  1) PyMuPDF installieren: `uv add pymupdf`\n"
            "  2) Oder `--text` verwenden (extern extrahierter Text)\n\n"
            f"Datei: {pdf_path}\nFehler: {e}"
        )


def _iter_lines(text: str) -> Iterable[str]:
    for raw in (text or "").splitlines():
        raw = _maybe_fix_cp437_mojibake(raw or "")
        # NBSP u.ä. normalisieren, sonst schlagen Startswith/Regexe fehl.
        raw = (raw or "").replace("\u00a0", " ")
        line = raw.strip()
        if not line:
            continue
        # typische Fuß-/Kopfzeilen raus
        if line.startswith("Seite ") and " von " in line:
            continue
        yield line


def _non_empty_lines(text: str) -> list[str]:
    return [ln.strip() for ln in (text or "").splitlines() if ln.strip()]


def list_pdf_sections(pdf_path: Path, engine: str = "pypdf") -> list[tuple[int, str]]:
    """Listet Abschnitts-/Kapitel-Überschriften mit Start-Seite.

    Annahme aus dem Use-Case:
      - Ein neuer Abschnitt beginnt immer am Anfang einer Seite (nach Kopfzeile).

    Strategie (robust gegen wechselnde Extraktion):
      1) pro Seite die ersten N nicht-leeren Zeilen nehmen
      2) "Kopfzeile" als wiederkehrende Zeilen über viele Seiten erkennen
      3) pro Seite den ersten Nicht-Header als Abschnitts-Titel wählen
      4) Änderungen über Seiten hinweg als neue Abschnitte reporten
    """

    # Die Abschnittserkennung wird ausschließlich über die Header/Footer-Erkennung
    # (maßbasiert, PyMuPDF) gelöst.
    # `engine` bleibt für API-Kompatibilität erhalten, hat hier aber keine Wirkung.
    _ = engine
    return list_pdf_sections_from_headers(pdf_path, margin_mm=20.0)


def _section_title_from_header_text(header_text: str) -> str:
    lines = [ln.strip() for ln in (header_text or "").splitlines() if ln.strip()]
    if not lines:
        return ""
    last = lines[-1]
    if ";" in last:
        last = last.split(";", 1)[0]
    return _normalize_ws(last)


def _header_section_key_from_header_text(header_text: str) -> tuple[str, str]:
    """Key für Header-basierte Section-Erkennung.

    Requirement:
    - Grundsätzlich ist die *letzte* Header-Zeile die Section-Bezeichnung.
    - Bei *dreizeiligen* Headern muss zusätzlich die *zweite* Zeile verglichen
      werden, um Fortsetzungen korrekt zu erkennen.

    Wir bilden daher einen Key aus:
    - `section_title`: letzte Zeile (mit Semikolon-Regel wie `_section_title_from_header_text`)
    - `context_line_2`: zweite Zeile (vollständig normalisiert), aber nur wenn
      mindestens 3 Header-Zeilen vorhanden sind; sonst "".
    """

    lines = [ln.strip() for ln in (header_text or "").splitlines() if ln.strip()]
    section_title = _section_title_from_header_text(header_text)
    context_line_2 = ""
    if len(lines) >= 3:
        context_line_2 = _normalize_ws(lines[1])
    return section_title, context_line_2


def list_pdf_sections_from_headers(
    pdf_path: Path,
    margin_mm: float = 20.0,
) -> list[tuple[int, str]]:
    """Listet Abschnitts-/Kapitel-Überschriften anhand der Header-Erkennung.

    Regel (User-Requirement):
    - Die *letzte Zeile* des Headers ist die Section-Bezeichnung.
    - Wenn diese Zeile ein Semikolon enthält, gehört `;` und alles danach
      **nicht** zur Section-Bezeichnung.

    Rückgabe analog zu `list_pdf_sections`: Liste von (Start-Seite, Titel),
    wobei nur Änderungen (gegenüber Vorseite) als neuer Abschnitt gemeldet werden.
    """

    rows = _extract_header_footer_pymupdf(pdf_path, margin_mm=margin_mm)
    if not rows:
        return []

    sections: list[tuple[int, str]] = []
    prev_key: Optional[tuple[str, str]] = None
    for page_nr, header_text, _footer_text in rows:
        title = _section_title_from_header_text(header_text)
        if not title:
            continue
        key = _header_section_key_from_header_text(header_text)
        if prev_key is not None and key == prev_key:
            continue
        sections.append((page_nr, title))
        prev_key = key
    return sections


def _merge_sections_for_comparison(
    a: list[tuple[int, str]],
    b: list[tuple[int, str]],
) -> list[tuple[int, Optional[str], Optional[str]]]:
    """Hilfsfunktion für Vergleichsausgabe: union nach Start-Seite."""

    by_a: dict[int, str] = {p: t for p, t in a}
    by_b: dict[int, str] = {p: t for p, t in b}
    pages = sorted(set(by_a.keys()) | set(by_b.keys()))
    return [(p, by_a.get(p), by_b.get(p)) for p in pages]


def _header_lines(header_text: str) -> list[str]:
    return [ln.strip() for ln in (header_text or "").splitlines() if ln.strip()]


def _header_project_title_from_header_text(header_text: str) -> str:
    """Ermittelt die Projektbezeichnung aus der *ersten* Header-Zeile."""

    lines = _header_lines(header_text)
    if not lines:
        return ""
    return _normalize_ws(lines[0])


def _assert_header_project_title_consistent(
    header_footer_rows: list[tuple[int, str, str]],
    pdf_path: Optional[Path] = None,
) -> str:
    """Stellt sicher, dass die Projektbezeichnung (1. Header-Zeile) überall gleich ist.

    Requirement (Issue):
    - Auf *allen* Seiten muss die erste Header-Zeile gleich sein.
    - Andernfalls Fehlermeldung ausgeben und abbrechen.

    Rückgabe: der Projekttitel (normalisiert).
    """

    by_title: dict[str, list[int]] = {}
    for page_nr, header_text, _footer_text in header_footer_rows:
        title = _header_project_title_from_header_text(header_text)
        by_title.setdefault(title, []).append(page_nr)

    if len(by_title) == 1:
        return next(iter(by_title.keys()))

    # Fehlermeldung: kompakt mit Seitenliste pro Variante.
    parts: list[str] = []
    for title, pages in sorted(by_title.items(), key=lambda kv: (kv[0] == "", kv[0])):
        label = title if title else "(leer)"
        pages_s = ", ".join(str(p) for p in pages[:30])
        if len(pages) > 30:
            pages_s = f"{pages_s}, ... (+{len(pages) - 30})"
        parts.append(f"- {label!r}: Seiten {pages_s}")

    where = f"\nDatei: {pdf_path}" if pdf_path else ""
    msg = (
        "Inkonsistenter PDF-Header: Die Projektbezeichnung (erste Header-Zeile) ist nicht auf allen Seiten identisch.\n"
        "Bitte prüfe das PDF (ggf. gemischte Reports / unterschiedliche Projekte in einer Datei).\n"
        f"Varianten:{where}\n" + "\n".join(parts)
    )
    raise SystemExit(msg)


def _header_info_line2_from_header_text(header_text: str) -> str:
    """Gibt bei dreizeiligem Header die 2. Zeile als Zusatzinfo zurück."""

    lines = _header_lines(header_text)
    if len(lines) >= 3:
        return _normalize_ws(lines[1])
    return ""


def list_pdf_sections_from_headers_detailed(
    pdf_path: Path,
    margin_mm: float = 20.0,
) -> tuple[str, list[tuple[int, str, str]]]:
    """Wie `list_pdf_sections_from_headers`, aber inkl. Zusatzinfo aus Header-Zeile 2.

    Rückgabe:
    - `project_title`: die erste Header-Zeile, falls diese auf allen Seiten gleich ist,
      sonst "".
    - `sections`: Liste von (Start-Seite, Section-Titel, Header-Zeile2-Info).
    """

    rows = _extract_header_footer_pymupdf(pdf_path, margin_mm=margin_mm)
    if not rows:
        return "", []

    # Bonus: Projekttitel (muss auf allen Seiten gleich sein)
    titles = {
        _header_project_title_from_header_text(header_text)
        for _page_nr, header_text, _footer_text in rows
        if _header_project_title_from_header_text(header_text)
    }
    project_title = next(iter(titles)) if len(titles) == 1 else ""

    sections: list[tuple[int, str, str]] = []
    prev_key: Optional[tuple[str, str]] = None
    for page_nr, header_text, _footer_text in rows:
        title = _section_title_from_header_text(header_text)
        if not title:
            continue
        key = _header_section_key_from_header_text(header_text)
        if prev_key is not None and key == prev_key:
            continue
        line2 = _header_info_line2_from_header_text(header_text)
        sections.append((page_nr, title, line2))
        prev_key = key
    return project_title, sections


def _merge_sections_for_comparison_with_header_info(
    sections_by_text: list[tuple[int, str]],
    sections_by_hdr: list[tuple[int, str, str]],
) -> list[tuple[int, Optional[str], Optional[str], Optional[str]]]:
    """Union nach Start-Seite für Compare-Ausgabe.

    Rückgabe: (Start-Seite, Text-Titel, Header-Titel, Header-Info-Zeile2)
    """

    by_text: dict[int, str] = {p: t for p, t in sections_by_text}
    by_hdr: dict[int, tuple[str, str]] = {p: (t, info) for p, t, info in sections_by_hdr}
    pages = sorted(set(by_text.keys()) | set(by_hdr.keys()))
    out: list[tuple[int, Optional[str], Optional[str], Optional[str]]] = []
    for p in pages:
        hdr = by_hdr.get(p)
        out.append((p, by_text.get(p), hdr[0] if hdr else None, hdr[1] if hdr else None))
    return out


def _extract_analoglinie_overview_section(text: str) -> str:
    """Schneidet den relevanten Abschnitt "Analoglinie (Übersicht)" aus.

    Manche PDFs enthalten weitere Abschnitte (andere Überschriften). Für das
    Parsen der Linienbelegung sollen diese ignoriert werden.
    """

    if not text:
        return ""

    lower = text.lower()
    start = lower.find("analoglinie (übersicht)")
    if start == -1:
        return text

    sliced = text[start:]

    # Best-effort: bis zur nächsten "Überschrift" schneiden.
    # Überschriften sind im Extrakt typischerweise eigenständige Zeilen mit
    # "(... )"; der Abschnitt selbst sowie die Zeilen "Busteilnehmer ..." sollen
    # nicht als Abbruch gelten.
    end_idx: Optional[int] = None
    heading_re = re.compile(r"^[A-Za-zÄÖÜäöü].*\([^)]*\).*$")

    pos = 0
    for raw_line in sliced.splitlines(True):
        line = raw_line.strip()
        low = line.lower()
        if (
            line
            and heading_re.match(line)
            and "analoglinie (übersicht)" not in low
            and not low.startswith("busteilnehmer der analoglinie")
            # Detail-/Tabellenzeilen nie als Überschrift interpretieren
            and not low.startswith("ka")
            and "seriennr" not in low
            and "zuordnung" not in low
        ):
            end_idx = pos
            break
        pos += len(raw_line)

    return sliced if end_idx is None else sliced[:end_idx]


def _extract_busteilnehmer_sections_from_pages(
    pages: list[str],
    sections: list[tuple[int, str]],
) -> str:
    """Extrahiert nur die Seitenbereiche, die zu "Busteilnehmer der Analoglinie ..." gehören.

    Motivation:
      - Manche PDFs enthalten *mehrere* Kapitel; relevante Daten stehen nur in den
        Abschnitten, deren Überschrift mit "Busteilnehmer der Analoglinie" beginnt.
      - Durch das Beschränken auf diese Seiten vermeiden wir, dass andere Kapitel
        (z.B. Ansteuerungen/Bedingungen/Übersichten) in die KA-Detailzeilen "hineinlaufen".

    Args:
        pages: Seitentexte (Index 0 = Seite 1)
        sections: Ergebnis von `list_pdf_sections` (1-basiert: Start-Seite + Titel)

    Returns:
        Zusammengefügter Text der relevanten Seitenbereiche.
    """

    if not pages or not sections:
        return ""

    starts: list[int] = []
    for page, title in sections:
        if not title:
            continue
        if title.lower().startswith("busteilnehmer der analoglinie"):
            starts.append(page)

    if not starts:
        return ""

    starts = sorted(set(starts))
    page_count = len(pages)

    parts: list[str] = []
    for idx, start_page in enumerate(starts):
        # 1-basiert -> 0-basiert
        start_i = max(0, start_page - 1)
        end_page = (starts[idx + 1] - 1) if idx + 1 < len(starts) else page_count
        end_i = min(page_count, end_page)
        if start_i >= end_i:
            continue
        parts.extend(pages[start_i:end_i])

    return "\n".join(parts)


def _extract_meldergruppen_sections_from_pages(
    pages: list[str],
    sections: list[tuple[int, str]],
) -> str:
    """Extrahiert nur die Seitenbereiche, die zu `Übersicht der Meldergruppen einer Zentrale` gehören."""

    if not pages or not sections:
        return ""

    starts: list[tuple[int, str]] = []
    for page, title in sections:
        if not title:
            continue
        if _RE_MG_SECTION.search(title):
            starts.append((page, title))

    if not starts:
        return ""

    # nach Seite sortieren, Duplikate entfernen (letzter Titel gewinnt)
    by_page: dict[int, str] = {}
    for p, t in starts:
        by_page[int(p)] = t
    starts = sorted(by_page.items(), key=lambda x: x[0])
    page_count = len(pages)

    parts: list[str] = []
    for idx, (start_page, title) in enumerate(starts):
        start_i = max(0, start_page - 1)
        end_page = (starts[idx + 1][0] - 1) if idx + 1 < len(starts) else page_count
        end_i = min(page_count, end_page)
        if start_i >= end_i:
            continue
        # WICHTIG: Die Kapitelüberschrift steht im echten PDF oft nur im Seiten-Header.
        # Da wir beim Body-Extrakt Header/Footer wegschneiden, fehlt die Überschrift im Text.
        # Der Parser erkennt den Start des Kapitels über `_RE_MG_SECTION`, daher fügen wir
        # hier eine synthetische Titelzeile ein.
        normalized_title = _normalize_ws(str(title).replace("\n", " "))
        if normalized_title:
            parts.append(normalized_title)
        parts.extend(pages[start_i:end_i])

    return "\n".join(parts)


def _extract_steuergruppen_sections_from_pages(
    pages: list[str],
    sections: list[tuple[int, str]],
) -> str:
    """Extrahiert nur die Seitenbereiche, die zu `Übersicht der Steuergruppen einer Zentrale` gehören."""

    if not pages or not sections:
        return ""

    starts: list[tuple[int, str]] = []
    for page, title in sections:
        if not title:
            continue
        if _RE_SG_SECTION.search(title):
            starts.append((page, title))

    if not starts:
        return ""

    by_page: dict[int, str] = {}
    for p, t in starts:
        by_page[int(p)] = t
    starts = sorted(by_page.items(), key=lambda x: x[0])
    page_count = len(pages)

    parts: list[str] = []
    for idx, (start_page, title) in enumerate(starts):
        start_i = max(0, start_page - 1)
        end_page = (starts[idx + 1][0] - 1) if idx + 1 < len(starts) else page_count
        end_i = min(page_count, end_page)
        if start_i >= end_i:
            continue
        normalized_title = _normalize_ws(str(title).replace("\n", " "))
        if normalized_title:
            parts.append(normalized_title)
        parts.extend(pages[start_i:end_i])

    return "\n".join(parts)


def parse_analoglinie_overview(text: str) -> List[KAEntry]:
    entries: list[KAEntry] = []

    cur_loop: Optional[int] = None
    cur_ring_label: str = ""
    cur: Optional[KAEntry] = None

    lines = list(_iter_lines(text))
    i = 0
    while i < len(lines):
        line = lines[i]
        m = _RE_LOOP_HEADER.match(line)
        if m:
            loop_nr = int(m.group("loop"))
            ring_label = (m.group("label") or "").strip()

            # Edge-Case: Bei Seitenumbrüchen kann die Extraktion die Reihenfolge umdrehen,
            # sodass die `KA ...`-Zeile *vor* der wiederholten Loop-Überschrift kommt.
            # Wenn der aktuelle KA-Eintrag noch keine Detaildaten hat, gehört die
            # Loop-Überschrift sehr wahrscheinlich zu *diesem* Eintrag.
            if cur is not None and not cur.serial_nr and cur.group_nr is None and cur.detector_nr is None and not cur.label:
                cur.loop = loop_nr
                cur.ring_label = ring_label
                cur_loop = loop_nr
                cur_ring_label = ring_label
                i += 1
                continue

            # Normalfall: Abschnitt wechselt -> offenen Eintrag flushen
            if cur is not None:
                entries.append(cur)
                cur = None

            cur_loop = loop_nr
            cur_ring_label = ring_label
            i += 1
            continue

        def _looks_like_section_start(s: str) -> bool:
            """Erkennt *Kapitel*-Überschriften (Start einer neuen Report-Sektion).

            Wichtig: NICHT mit Geräte-Detailzeilen verwechseln.
            Zeilen wie "Ansteuerung Signalgeber durch Steuergruppe ..." gehören zu einem
            KA-Eintrag und dürfen daher *nicht* den Loop-Kontext beenden.
            """

            if not s:
                return False
            low = s.lower().strip()
            if not low:
                return False

            # typische Kapitel-Titel (nicht Teil eines KA-Detailblocks)
            if low.startswith("übersicht"):
                return True
            if low.startswith("hardwareausbau"):
                return True
            if low.startswith("einstellungen"):
                return True
            if low.startswith("anlagedaten") or low.startswith("netzwerkdaten") or low.startswith("zentralenausbau"):
                return True
            if low.startswith("zentrale "):
                return True
            # Seite X von Y etc.
            if low.startswith("seite "):
                return True

            # weitere Kapitel in IQ8-Reports: nur wenn es wie ein Kapitel-Titel aussieht
            # (typisch: "... einer Zentrale"), nicht bei Geräte-Detailzeilen.
            if low.startswith("ansteuerung") or low.startswith("ansteuerungen"):
                return "einer zentrale" in low
            if low.startswith("bedingungen"):
                return "einer zentrale" in low
            if low.startswith("steuergruppen"):
                return "einer zentrale" in low
            if low.startswith("schaltfunktionen"):
                return "einer zentrale" in low
            if low.startswith("meldesektoren") or low.startswith("steuersektoren") or low.startswith("sektoransteuerungen"):
                return "einer zentrale" in low

            return False

        def _is_ka_detail_noise_line(s: str) -> bool:
            """Zeilen, die innerhalb eines KA-Blocks auftauchen können, aber keine Felder liefern.

            Beispiele aus dem PDF:
              - "Ansteuerung Signalgeber durch Steuergruppe 600"
              - "Lautstärke: 100%"

            Diese dürfen den Loop nicht beenden und sollen weder als SerienNr/Zuordnung
            noch als Bezeichnung interpretiert werden.
            """

            if not s:
                return True
            low = s.lower().strip()
            if not low:
                return True
            if low.startswith("ansteuerung signalgeber"):
                return True
            # Encoding/Extraktion kann Umlaute kaputt machen (z.B. "Lautstõrke")
            if low.startswith("lautst"):
                return True
            # Kopfzeilen/Präfixe
            if low.startswith("bma "):
                return True
            return False

        def _is_noise_after_ka(s: str) -> bool:
            """Zeilen, die i.d.R. *nicht* als Typ-/Fortsetzungszeile taugen.

            Achtung: Das ist **kein** Filter für Detailzeilen.
            Inhalte wie `SerienNr`/`Zuordnung` brauchen wir für die Detailfelder und
            dürfen hier daher nicht als "Noise" gelten.
            """

            if not s:
                return True
            low = s.lower().strip()
            if not low:
                return True

            return (
                low.startswith("busteilnehmer der analoglinie")
                or low.startswith("analoglinie (")
                or low.startswith("zentrale ")
                or low.startswith("übersicht")
                or low.startswith("hardwareausbau")
                or low.startswith("einstellungen")
                or low.startswith("ansteuerung")
                or low.startswith("ansteuerungen")
                or low.startswith("bedingungen")
                or low.startswith("steuergruppen")
                or low.startswith("schaltfunktionen")
                or low.startswith("meldesektoren")
                or low.startswith("steuersektoren")
                or low.startswith("sektoransteuerungen")
            )

        def _parse_ka_at(idx: int) -> tuple[Optional[int], str, int]:
            """Versucht bei `lines[idx]` einen KA-Eintrag zu parsen.

            Returns:
              (addr, elem_type, consumed_lines)
            """
            base = lines[idx]
            m_ka = _RE_KA_LINE.match(base)
            if not m_ka:
                return None, "", 0

            addr_s = (m_ka.group("addr") or "").strip()
            typ = (m_ka.group("type") or "").strip()

            # Sonderfall: Extraktor trennt "KA" und den Rest.
            # Beispiel:
            #   "KA"
            #   "1   O2T mit ..."
            if addr_s.isdigit() and int(addr_s) == 0 and base.strip().lower() == "ka":
                addr_s = ""

            if not addr_s:
                if idx + 1 < len(lines):
                    nxt = lines[idx + 1]
                    # Versuche: "<addr> <typ>" aus der nächsten Zeile
                    m_nxt = re.match(r"^\s*(?P<addr>\d{1,4})\s+(?P<type>.+?)\s*$", nxt)
                    if m_nxt and not _is_noise_after_ka(nxt):
                        return int(m_nxt.group("addr")), (m_nxt.group("type") or "").strip(), 2
                return None, "", 0

            addr = int(addr_s)

            def _looks_like_type_continuation(s: str) -> bool:
                if not s:
                    return False
                low = s.lower()
                if _is_noise_after_ka(s):
                    return False
                # keine neue KA-Zeile / kein Header
                if low.startswith("ka ") or low == "ka":
                    return False
                if low.startswith("busteilnehmer der analoglinie"):
                    return False
                # keine reinen Detailzeilen
                if "seriennr" in low or "zuordnung" in low:
                    return False
                return True

            def _looks_like_page_title_before_loop_header(s: str, next_line: str) -> bool:
                """Erkennt eine variable Seitenkopf-/Projekttitel-Zeile.

                Heuristik: Eine (beliebige) Titelzeile ohne typische Trennzeichen/Ziffern,
                die direkt vor einem Loop-Header steht, darf nicht als Typ-Fortsetzung
                an einen KA-Eintrag angehängt werden.
                """

                if not s or not next_line:
                    return False
                if not _RE_LOOP_HEADER.match(next_line):
                    return False
                t = s.strip()
                if not t:
                    return False
                low = t.lower()
                if low.startswith("ka"):
                    return False
                if low.startswith("analoglinie"):
                    return False
                if low.startswith("busteilnehmer der analoglinie"):
                    return False
                if low.startswith("seriennr") or low.startswith("zuordnung"):
                    return False
                # Titelzeilen enthalten i.d.R. keine Zuordnungs-Trenner/Nummern.
                if any(ch.isdigit() for ch in t):
                    return False
                if ";" in t or ":" in t:
                    return False
                return True

            def _join_type_parts(parts: list[str]) -> str:
                return re.sub(r"\s+", " ", " ".join(p.strip() for p in parts if p.strip())).strip()

            # Wenn Typ leer ist, best-effort aus der nächsten sinnvollen Zeile ergänzen.
            if not typ:
                j = idx + 1
                while j < len(lines) and j <= idx + 6:
                    nxt = lines[j]
                    if _looks_like_type_continuation(nxt):
                        typ = nxt.strip()
                        return addr, typ, j - idx + 1
                    j += 1

            # Wenn Typ vorhanden ist, aber offenbar in mehrere Zeilen umgebrochen wurde,
            # best-effort die nächste(n) sinnvolle(n) Zeile(n) anhängen.
            if typ:
                parts = [typ]
                j = idx + 1
                while j < len(lines) and j <= idx + 3:
                    nxt = lines[j]
                    # Bei Seitenumbrüchen kann zwischen KA-Zeile und Detailzeile eine variable
                    # Seitenkopfzeile stehen (Projektname). Diese darf nicht an den Typ kleben.
                    if j + 1 < len(lines) and _looks_like_page_title_before_loop_header(nxt, lines[j + 1]):
                        break
                    if not _looks_like_type_continuation(nxt):
                        break
                    parts.append(nxt)
                    j += 1
                if len(parts) > 1:
                    return addr, _join_type_parts(parts), j - idx

            return addr, typ, 1

        addr, elem_type, consumed = _parse_ka_at(i)
        if consumed and addr is not None:
            # KA-Zeilen ohne aktiven Loop-Header ignorieren.
            # Sonst greifen wir u.U. KA-/Tabellenzeilen aus anderen PDF-Kapiteln.
            if cur_loop is None:
                i += consumed
                continue
            if cur is not None:
                entries.append(cur)

            if cur_loop is None:
                # falls Header im Extrakt fehlt: nicht crashen
                cur_loop = 0
            loop_nr = int(cur_loop) if cur_loop is not None else 0
            cur = KAEntry(
                loop=loop_nr,
                ring_label=cur_ring_label,
                ka_addr=int(addr),
                elem_type=(elem_type or "").strip(),
            )
            i += consumed
            continue

        if cur is None:
            i += 1
            continue

        # Wenn nach einer Analoglinien-Seite plötzlich ein anderes Kapitel beginnt,
        # den aktuellen KA-Block schließen und den Loop-Kontext verlassen.
        if cur_loop is not None and _looks_like_section_start(line):
            entries.append(cur)
            cur = None
            cur_loop = None
            cur_ring_label = ""
            i += 1
            continue

        # Detail-Zeilen können über Zeilenumbrüche verteilt sein (z.B. SerienNr/Zuordnung/Bezeichnung).
        # Daher sammeln wir einen kleinen Kontextpuffer *unabhängig* davon, ob die Zeilen Keywords
        # enthalten. Manche PDFs/Extraktoren verlieren Trennzeichen/Keywords, dann wäre die alte
        # Heuristik zu streng (sichtbar z.B. bei KA-Einträgen am Seitenende).
        #
        # (Ohne zu weit zu greifen: ein neuer KA-/Loop-Header beendet implizit den aktuellen Eintrag.)
        info_lines: list[str] = []
        saw_signalgeber: bool = False
        signalgeber_steuergruppe: Optional[int] = None
        lautstaerke_pct: Optional[int] = None
        j = i
        while j < len(lines) and j <= i + 8:
            nxt = lines[j]
            low = nxt.lower()
            if j > i and _RE_KA_LINE.match(nxt):
                break
            # Wiederholte Loop-Header bei Seitenumbrüchen nicht als Abbruch werten.
            # Die zugehörige Detailzeile (SerienNr/Zuordnung) kann erst *nach* diesen
            # Kopfzeilen kommen.
            if j > i and _RE_LOOP_HEADER.match(nxt):
                j += 1
                continue
            # Kapitel-/Abschnittsüberschriften beenden den Detail-Kontext.
            if j > i and _looks_like_section_start(nxt):
                break

            # Ausgangs-Detailzeilen gehören zum aktuellen KA-Eintrag, dürfen aber nicht
            # in SerienNr/Zuordnung/Bezeichnung einfließen.
            m_sig = _RE_OUTPUT_SIGNALGEBER.match(nxt)
            if m_sig:
                saw_signalgeber = True
                try:
                    sg_s = (m_sig.group("sg") or "").strip()
                    if sg_s:
                        signalgeber_steuergruppe = int(sg_s)
                except Exception:
                    pass
                j += 1
                continue
            m_laut = _RE_OUTPUT_LAUTSTAERKE.match(nxt)
            if m_laut:
                try:
                    pct_s = (m_laut.group("pct") or "").strip()
                    if pct_s:
                        lautstaerke_pct = int(pct_s)
                except Exception:
                    pass
                j += 1
                continue

            # Fuß-/Kopfzeilen und Abschnittsüberschriften hier nicht aufnehmen.
            if _is_noise_after_ka(nxt) or low.startswith("seite "):
                j += 1
                continue
            # Detail-Noise nicht als Felder auswerten.
            if _is_ka_detail_noise_line(nxt):
                j += 1
                continue
            info_lines.append(nxt)
            j += 1

        joined = re.sub(r"\s+", " ", " ".join(info_lines)).strip()

        # Für die Bezeichnung verwenden wir *nur* die eigentliche Detailzeile
        # (SerienNr/Zuordnung) – nicht Folgezeilen wie "Ansteuerung..."/"Lautst..."
        # und nicht Kopfzeilen bei Seitenumbrüchen.
        label_source: str = ""
        for ln in info_lines:
            low = ln.lower()
            if "seriennr" in low or "zuordnung" in low:
                label_source = ln
                break

        # `cur` ist hier immer gesetzt (siehe Guard oben), aber wir helfen dem Type-Checker.
        assert cur is not None
        cur_entry: KAEntry = cur

        # Manche Extraktoren liefern die Detailzeile(n) nicht direkt nach der passenden
        # `KA ...`-Zeile, sondern (selten) erst nach der nächsten `KA ...`-Zeile.
        # Ohne explizite KA-Referenz in der Detailzeile können wir nur heuristisch mappen:
        # -> Detailzeilen gehören zum zuletzt *unvollständigen* KA-Eintrag.
        def _pick_detail_target() -> KAEntry:
            if (
                (
                    cur_entry.serial_nr
                    and cur_entry.group_nr is not None
                    and cur_entry.detector_nr is not None
                    and cur_entry.label
                )
                or (
                    cur_entry.serial_nr
                    and _RE_SERIAL.search(joined)
                    and cur_entry.group_nr is not None
                    and _RE_ASSIGN.search(joined)
                )
            ):
                # aktueller Eintrag wirkt bereits vollständig -> rückwärts nach dem letzten
                # unvollständigen Eintrag derselben Loop suchen.
                for prev in reversed(entries[-25:]):
                    if prev.loop != cur_entry.loop:
                        continue
                    if not prev.serial_nr or prev.group_nr is None or prev.detector_nr is None or not prev.label:
                        return prev
            return cur_entry

        target = _pick_detail_target()

        # Ausgangsinformationen übernehmen (wenn vorhanden)
        if saw_signalgeber:
            if not target.output_type:
                target.output_type = "Signalgeber"
            if target.output_type.lower() == "signalgeber":
                if signalgeber_steuergruppe is not None and target.output_steuergruppe is None:
                    target.output_steuergruppe = signalgeber_steuergruppe
                if lautstaerke_pct is not None and target.output_lautstaerke_pct is None:
                    target.output_lautstaerke_pct = lautstaerke_pct

        ms = _RE_SERIAL.search(joined)
        if ms and not target.serial_nr:
            target.serial_nr = (ms.group("serial") or "").strip()

        ma = _RE_ASSIGN.search(joined)
        if ma and (target.group_nr is None or target.detector_nr is None):
            try:
                target.group_nr = int(ma.group("g"))
                target.detector_nr = int(ma.group("m"))
            except Exception:
                pass

        # Bezeichnung: heuristisch "Rest" nach SerienNr/Zuordnung entfernen.
        # Keine Fallback-Zuordnung aus "irgendwelchem" Kontext, sonst fangen wir uns
        # bei Seitenumbrüchen Kopfzeilen als Bezeichnung ein.
        if not target.label and label_source:
            label = label_source
            # alles bis inkl. Zuordnung (Gruppe/Melder) abschneiden, falls vorhanden
            label = re.sub(
                r"^.*?Zuordnung\s*:\s*Gruppe\s*\d+\s*/\s*Melder\s*\d+\s*;?\s*",
                "",
                label,
                flags=re.IGNORECASE,
            )
            # SerienNr-Teil entfernen
            label = re.sub(r"SerienNr\.?\s*:\s*[^;\s]+\s*;?\s*", "", label, flags=re.IGNORECASE)
            # Falls noch Semikolons vorhanden sind: der letzte Teil ist oft der Text.
            if ";" in label:
                label = label.split(";", maxsplit=20)[-1]
            label = label.strip().strip(";:")

            # Als Label nur akzeptieren, wenn es nicht nach einer typischen Meta-Zeile aussieht.
            if label:
                low = label.lower()
                if low not in {"zuordnung", "zuordnung:", "seriennr", "seriennr.", "seriennr.:"}:
                    # Ein Label ist typischerweise nicht rein numerisch.
                    if not re.fullmatch(r"\d+", label):
                        target.label = label

        i += 1

    if cur is not None:
        entries.append(cur)
    return entries


def _print_tables(entries: List[KAEntry]) -> None:
    from rich.console import Console
    from rich.table import Table
    from rich.text import Text

    console = Console()
    if not entries:
        console.print("Keine KA-Einträge gefunden.")
        return

    # pro Loop eine Tabelle
    by_loop: dict[int, list[KAEntry]] = {}
    for e in entries:
        by_loop.setdefault(e.loop, []).append(e)

    for loop in sorted(by_loop):
        ring_label = next((e.ring_label for e in by_loop[loop] if e.ring_label), "")
        title = f"Analoglinie {loop}" if loop else "Analoglinie (unbekannt)"
        if ring_label:
            title += f" — {ring_label}"

        t = Table(title=title, show_lines=False)
        t.add_column("KA", justify="right", no_wrap=True)
        t.add_column("Typ", overflow="fold")
        t.add_column("SerienNr", no_wrap=True)
        t.add_column("GNr", justify="right", no_wrap=True)
        t.add_column("MNr", justify="right", no_wrap=True)
        t.add_column("Bezeichnung", overflow="fold")

        for e in sorted(by_loop[loop], key=lambda x: x.ka_addr):
            g = "" if e.group_nr is None else str(e.group_nr)
            m = "" if e.detector_nr is None else str(e.detector_nr)
            label = Text(e.label or "")
            t.add_row(str(e.ka_addr), e.elem_type, e.serial_nr, g, m, label)

        console.print(t)


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(
            "Extrahiert Daten aus Esser IQ8control-Reports (PDF/Textdump) und zeigt Rich-Tabellen. "
            "Default: Analoglinien (Busteilnehmer/KA). Optional: Meldergruppen-Übersicht."
        ),
    )
    ap.add_argument("pdf", type=Path, help="Pfad zur PDF (z.B. Ausdrck.pdf)")

    mode = ap.add_mutually_exclusive_group()
    mode.add_argument(
        "--meldergruppen",
        action="store_true",
        help=(
            "Statt Analoglinien die Abschnitte `Übersicht der Meldergruppen einer Zentrale` parsen "
            "und als Tabelle ausgeben."
        ),
    )
    mode.add_argument(
        "--steuergruppen",
        action="store_true",
        help=(
            "Statt Analoglinien die Abschnitte `Übersicht der Steuergruppen einer Zentrale` parsen "
            "und als Tabelle ausgeben (inkl. optional Verwendet von / Ansteuerung durch)."
        ),
    )
    ap.add_argument(
        "--engine",
        choices=["pymupdf"],
        default="pymupdf",
        help=(
            "Welche PDF-Library verwendet werden soll. "
            "Aktuell wird für PDF-Input ausschließlich PyMuPDF (`fitz`) unterstützt. "
            "Hat keine Wirkung, wenn `--text` gesetzt ist."
        ),
    )
    ap.add_argument(
        "--list-sections",
        action="store_true",
        help=(
            "Listet die erkannten Abschnitte/Kapitel der PDF (Start-Seite + Überschrift). "
            "Die Erkennung basiert auf der Header/Footer-Extraktion (maßbasiert) und benötigt "
            "PyMuPDF (`fitz`)."
        ),
    )
    ap.add_argument(
        "--list-header-footer",
        action="store_true",
        help=(
            "Listet pro Seite den Header- und Footer-Text anhand von Randbereichen "
            "(maßbasiert, z.B. 20mm oben/unten). Benötigt PyMuPDF (`fitz`)."
        ),
    )
    ap.add_argument(
        "--hf-margin-mm",
        type=float,
        default=20.0,
        help="Randbereich in mm für Header/Footer (Default: 20.0).",
    )
    ap.add_argument(
        "--body-margin-mm",
        type=float,
        default=20.0,
        help=(
            "Randbereich in mm, der beim Lesen des Seiten-*Body*-Textes oben und unten abgeschnitten wird "
            "(Default: 20.0). Dadurch geraten Header/Footer-Texte nicht in die Parser-Eingabe. "
            "Hinweis: Dieser Wert ist unabhängig von `--hf-margin-mm` (Header/Footer-Erkennung)."
        ),
    )
    ap.add_argument(
        "--debug-dump",
        action="store_true",
        help=(
            "Gibt den (geslicten) Extrakt-Text mit Zeilennummern aus und beendet sich. "
            "Hilft zu verifizieren, ob z.B. KA-Detailzeilen tatsächlich im Text vorkommen."
        ),
    )
    ap.add_argument(
        "--debug-dump-lines",
        type=int,
        default=250,
        help="Maximale Anzahl Zeilen für --debug-dump (Default: 250).",
    )
    ap.add_argument(
        "--text",
        type=Path,
        default=None,
        help=(
            "Optional: statt PDF direkt eine Textdatei einlesen (vorher extrahierter PDF-Text). "
            "Nützlich, wenn keine PDF-Library installiert ist."
        ),
    )
    args = ap.parse_args(argv)

    # Auf Windows kann die Konsole/Umleitung sonst in OEM-Encoding enden.
    # Für Dumps/Tabellen mit Umlauten erzwingen wir best-effort UTF-8-Ausgabe.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:
        pass

    pdf_path: Path = args.pdf
    if not pdf_path.exists():
        raise SystemExit(f"Datei nicht gefunden: {pdf_path}")

    sections: list[tuple[int, str]] = []

    if args.list_header_footer:
        # Für geometrische Header/Footer-Erkennung brauchen wir Positionsdaten.
        # Daher: PyMuPDF.
        rows = _extract_header_footer_pymupdf(pdf_path, margin_mm=float(args.hf_margin_mm))

        try:
            from rich.console import Console
            from rich.table import Table

            console = Console()
            t = Table(title=str(pdf_path))
            t.add_column("Seite", justify="right", no_wrap=True)
            t.add_column("Header")
            t.add_column("Footer")
            for page_nr, header, footer in rows:
                t.add_row(str(page_nr), header, footer)
            console.print(t)
        except Exception:
            print(str(pdf_path))
            for page_nr, header, footer in rows:
                print(f"[{page_nr}] HEADER: {header}")
                print(f"[{page_nr}] FOOTER: {footer}")

        return 0

    if args.text is not None:
        txt_path: Path = args.text
        if not txt_path.exists():
            raise SystemExit(f"Datei nicht gefunden: {txt_path}")
        # Best-effort Encoding (UTF-16/UTF-8 mit BOM etc.)
        raw = txt_path.read_bytes()
        if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
            text = raw.decode("utf-16", errors="replace")
        elif raw.startswith(b"\xef\xbb\xbf"):
            text = raw.decode("utf-8-sig", errors="replace")
        else:
            text = raw.decode("utf-8", errors="replace")

        # Einige Dumps enthalten typische OEM(cp437)-Mojibake-Zeichen (z.B. `S³d`).
        # Wir versuchen, das best-effort zu reparieren.
        text = _maybe_fix_cp437_mojibake(text)

        # Komfort: Wenn jemand den Output von `--debug-dump` in eine Datei umleitet,
        # kann diese Datei direkt als `--text` verwendet werden.
        # Wir schneiden dann den Block zwischen den Markern aus und entfernen
        # die Zeilennummern-Prefixe "  12: ...".
        if "--- BEGIN TEXT DUMP ---" in text and "--- END TEXT DUMP ---" in text:
            _, after = text.split("--- BEGIN TEXT DUMP ---", 1)
            body, _ = after.split("--- END TEXT DUMP ---", 1)
            cleaned: list[str] = []
            for ln in body.splitlines():
                # optionaler Prefix aus debug-dump: "   12: <content>"
                m = re.match(r"^\s*\d+\s*:\s*(.*)$", ln)
                cleaned.append(m.group(1) if m else ln)
            text = "\n".join(cleaned)

        # Nach dem Entfernen der Prefixe nochmal best-effort reparieren.
        text = _maybe_fix_cp437_mojibake(text)
    else:
        if args.list_sections:
            header_project_title, sections = list_pdf_sections_from_headers_detailed(
                pdf_path,
                margin_mm=float(args.hf_margin_mm),
            )

            try:
                from rich.console import Console
                from rich.table import Table

                console = Console()
                title = str(pdf_path)
                if header_project_title:
                    title = f"{title}\nProjekt: {header_project_title}"
                t = Table(title=title, show_lines=False)
                t.add_column("Start-Seite", justify="right", no_wrap=True)
                t.add_column("Abschnitt", overflow="fold")
                t.add_column("Header-Info (Zeile 2)", overflow="fold")

                if not sections:
                    t.add_row("", "(keine Abschnitte erkannt)", "")
                else:
                    for page, sec_title, info2 in sections:
                        t.add_row(str(page), sec_title, info2 or "")
                console.print(t)
            except Exception:
                if not sections:
                    print(f"{pdf_path}: (keine Abschnitte erkannt)")
                else:
                    for page, sec_title, info2 in sections:
                        extra = f" | {info2}" if info2 else ""
                        print(f"{page:>4}: {sec_title}{extra}")
            return 0

        # Seitenweise lesen, damit wir gezielt nur die relevanten Kapitelbereiche
        # (Analoglinie/Meldergruppen) parsen können.
        pages = _read_pdf_pages(
            pdf_path,
            engine=args.engine,
            body_margin_mm=float(args.body_margin_mm),
        )
        # Section-Erkennung ausschließlich über Header/Footer (maßbasiert, PyMuPDF).
        # Damit können wir die relevanten Kapitel sauber per Startseiten slicen,
        # unabhängig davon, mit welcher Engine wir den Seiten-Text auslesen.
        sections = list_pdf_sections_from_headers(
            pdf_path,
            margin_mm=float(args.hf_margin_mm),
        )
        if args.meldergruppen:
            text = _extract_meldergruppen_sections_from_pages(pages, sections)
        elif args.steuergruppen:
            text = _extract_steuergruppen_sections_from_pages(pages, sections)
        else:
            text = _extract_busteilnehmer_sections_from_pages(pages, sections)

        # Fallback: wenn keine passenden Kapitel erkannt wurden, verhalte dich wie früher.
        if not text:
            text = "\n".join(pages)

    if args.debug_dump:
        # Debug-Ausgabe vor dem optionalen "Analoglinie (Übersicht)"-Schnitt.
        print(pdf_path)
        if sections:
            if args.meldergruppen:
                starts = [p for (p, t) in sections if t and _RE_MG_SECTION.search(t)]
                if starts:
                    print(f"Meldergruppen-Startseiten: {', '.join(str(x) for x in starts)}")
            elif args.steuergruppen:
                starts = [p for (p, t) in sections if t and _RE_SG_SECTION.search(t)]
                if starts:
                    print(f"Steuergruppen-Startseiten: {', '.join(str(x) for x in starts)}")
            else:
                starts = [p for (p, t) in sections if (t or "").lower().startswith("busteilnehmer der analoglinie")]
                if starts:
                    print(f"Busteilnehmer-Startseiten: {', '.join(str(x) for x in starts)}")
        print("--- BEGIN TEXT DUMP ---")
        for n, line in enumerate(text.splitlines(), start=1):
            if n > max(0, int(args.debug_dump_lines)):
                print(f"... (abgeschnitten nach {args.debug_dump_lines} Zeilen)")
                break
            print(f"{n:>5}: {line}")
        print("--- END TEXT DUMP ---")
        return 0

    if args.meldergruppen:
        mg_entries = parse_meldergruppen_overview(text)
        _print_meldergruppen(mg_entries)
        return 0

    if args.steuergruppen:
        sg_entries = parse_steuergruppen_overview(text)
        _print_steuergruppen(sg_entries)
        return 0

    # Best-effort: Falls der Text noch weitere Kapitel enthält, kann der klassische
    # "Analoglinie (Übersicht)"-Schnitt helfen. Wenn wir aber bereits gezielt per
    # Kapitel-Startseiten auf "Busteilnehmer der Analoglinie ..." gesliced haben,
    # würde ein nachträglicher Heuristik-Schnitt nur schaden (z.B. bei Bezeichnungen
    # mit Klammern wie "(re)").
    if args.text is not None:
        # Bei externem Text ist die Quelle unklar -> Schnitt beibehalten.
        text = _extract_analoglinie_overview_section(text)
    else:
        had_busteilnehmer_sections = any(
            (t or "").lower().startswith("busteilnehmer der analoglinie") for _, t in (sections or [])
        )
        if not had_busteilnehmer_sections:
            text = _extract_analoglinie_overview_section(text)

    entries = parse_analoglinie_overview(text)
    _print_tables(entries)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
