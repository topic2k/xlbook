# Project Development & Testing Guide

This document contains project-specific details to aid advanced developers in building, configuring, and testing ATLogger 4.

## 1. Build & Configuration

The project uses `uv` for dependency management and `pyinstaller` or `nuitka` for creating executables.

### Prerequisites
- Python 3.14 or newer.
- `uv` (recommended) for environment and dependency management.

### Environment Setup
To set up the development environment with all dependencies:
```powershell
uv sync
```
This will install dependencies from `pyproject.toml`, including local packages like `xlbook`.

> **Hinweis:** Alle Build-/Release-Werkzeuge liegen im Unterordner `build-tools/`
> (`ATLogger.spec`, `ATLoggerTray.spec`, `installer.iss`, `nuitka.options`,
> `nuitka-build.ps1`, `build_tray.ps1`, `update_xlbook.ps1`, `release.py`,
> `release_gui.py`). Sie sind so gebaut, dass sie ihr Projektwurzel-Verzeichnis
> selbst auflösen; führe sie am besten aus der Projektwurzel aus.

### Building Executables
- **PyInstaller**: Use the provided configuration in `build-tools/ATLogger.spec`:
  ```powershell
  pyinstaller build-tools/ATLogger.spec
  ```
- **Nuitka**: Use the provided script `build-tools/nuitka-build.ps1` or run:
  ```powershell
  nuitka --options-file=build-tools/nuitka.options src/ATLogger.py
  ```

### Deployment & Release
For official releases and deployment, use the automated release scripts:
- **CLI Release**: `build-tools/release.py` handles version bumping, building, tagging, and uploading.
  ```powershell
  python build-tools/release.py [patch|minor|major] --tufup --upload --git-tag --changelog
  ```
- **GUI Release**: `build-tools/release_gui.py` provides a graphical interface for the release process, including options for FTP upload and TUF repository management.
  ```powershell
  python build-tools/release_gui.py
  ```

## 2. Testing

The project uses `pytest` for testing. Most tests focus on device-specific log parsers.

### Running Tests
Tests are located in the `tests/` directory. To run tests, you must include the `src/` directory in your `PYTHONPATH`.

```powershell
# Run all tests
$env:PYTHONPATH="src"; pytest

# Run a specific test file
$env:PYTHONPATH="src"; pytest tests/device_Esser_IQ8/test_esser_iq8_all_events.py
```

### Adding New Tests
To add a test for a new device parser:
1. Create a new test file in `tests/device_<DeviceName>/` (or directly in `tests/`).
2. Subclass the device's `Parser` and override `post_new_entry` to capture parsed entries in a list.
3. Use a `pytest.fixture` to initialize the parser.
4. Call `parser.parse_list([header, line])` to simulate log parsing.

**Konvention für KI-/Smoke-Tests:** Verifikations- und Smoke-Tests immer als reguläre `pytest`-Datei unter `tests/` anlegen und über `$env:PYTHONPATH="src"; pytest tests/...` ausführen — **nicht** als Inline-`python -c "..."`-Aufrufe. Das macht Tests reproduzierbar, abbruchsicher und liefert sauberen Output.

### Test Example (ABI Device)
```python
import pytest
from atl.devices.ABI.parser import Parser

class ABITestParser(Parser):
    def __init__(self):
        super().__init__(None, None)
        self.posted_entries = []

    def post_new_entry(self, entry):
        # ParserBase.process_iterable can send entries as a list when flushing
        if isinstance(entry, list):
            self.posted_entries.extend(entry)
        else:
            self.posted_entries.append(entry)

@pytest.fixture
def parser():
    return ABITestParser()

def test_abi_simple_parsing(parser):
    header = "Datum;Uhrzeit;Meldungsart;Ereignis;Gruppe;Melder;Zentrale"
    line1 = "21.04.2026;12:00:00;SCHARF;Bereich 1;1;0;1"
    
    parser.parse_list([header, line1])
    
    assert len(parser.posted_entries) == 1
    assert parser.posted_entries[0]['Meldungsart'] == 'SCHARF'
```

## 3. Additional Development Information

- **Code Style**:
  - Use `UTF-8` encoding with a BOM-less header (`# -*- coding: utf-8 -*-`).
  - Follow existing indentation (mostly 4 spaces).
  - Many device-specific files include copyright headers for Torsten Pieper & ALARM-TEC GmbH.
- **Architecture**:
  - `src/atl/devices/base.py`: Contains `BaseDevice` and `ParserBase`. All device-specific parsers should inherit from `ParserBase`.
  - Parsers communicate with the main application via queues (`event_queue`).
  - `ParserBase.process_iterable` is used for efficient batch processing of log lines.
- **`AtlColumn` / `LoglistDV` column semantics** (`src/atl/gui/columns.py`, `src/atl/gui/loglistctrl.py`):
  - `list_index` gibt die **Reihenfolge** der Spalte an (0-basiert, fortlaufend über alle Spalten — sichtbare wie versteckte). Der Wert ist **niemals -1**; er wird in `SetColumns()` immer neu von 0..N-1 vergeben.
  - `hidden` (`bool`) gibt an, ob die Spalte **ausgeblendet** ist. Nur Spalten mit `hidden=False` werden in der Ansicht dargestellt.
  - Beim Aufbau der Ansicht (`SetColumns`) werden zunächst alle `list_index`-Werte auf 0..N-1 gesetzt (Master-Reihenfolge), dann werden nur die nicht-versteckten Spalten als sichtbare Spalten eingefügt und erhalten fortlaufende sichtbare Indizes.
  - `_visible_to_model(idx)` mappt einen sichtbaren Spaltenindex auf den Model-Index in `self.columns`. Da `list_index=0` gültig ist, darf die Prüfung **nicht** `li or -1` verwenden (Python: `0 or -1 == -1`), sondern muss explizit auf `None` prüfen.
  - `list_index` wird nur durch den Benutzer im **SpaltenBearbeitenDialog** explizit festgelegt. Ist noch kein `list_index` vorhanden (z. B. beim ersten Start mit einem neuen Gerät), ergibt sich die Reihenfolge aus der Reihenfolge, in der die Spalten vom Device an die LogList übergeben wurden.
- **`ComponentsPage` Tree mit Spalten** (`src/atl/gui/componentspage.py`):
  - Der Komponenten-Baum verwendet `wx.dataview.TreeListCtrl` (nicht mehr `customtreectrl.CustomTreeCtrl`, nicht `wx.gizmos.TreeListCtrl` — letzteres ist in wxPython 4.x entfernt).
  - Spalten (fix, V1): `Komponente` (Tree-Spalte 0), `Gruppen-Nr.`, `Melder-Nr.`, `Typ`, `Meldertext`, `Gruppentext`. Spaltenwerte werden zentral in `_row_values(cid, kind)` aus `self._db.get_props(cid)` ermittelt und über `_set_row_columns` / `_refresh_tree_row` gesetzt.
  - **Em-Dash-Regel**: Bei `melder`/`modul`/`eingang`/`ausgang` ohne Gruppen-/Meldernummer wird `'—'` (U+2014) angezeigt — nicht leer, nicht `'-'`.
  - **Umbenennen** erfolgt ausschließlich über das rechte Formular; Inline-Edit (F2/`EVT_TREE_BEGIN_LABEL_EDIT`) ist bewusst entfernt, da `TreeListCtrl` kein natives `EditLabel` hat.
  - Selection-Event: `wx.dataview.EVT_TREELIST_SELECTION_CHANGED` (nicht `EVT_TREE_SEL_CHANGED`).
  - Iteration: `GetFirstChild(item)` + `GetNextSibling(child)` (kein `cookie`-Tupel mehr); Helper `_iter_children` / `_has_children` kapseln das.
  - Sortierung & Spaltenbreiten-Persistenz sind **nicht** implementiert — Reihenfolge folgt `position`. Bei Bedarf später analog `AtlColumn`/`LoglistDV` ergänzen.
- **Netzteil↔Modul-Eingang-Verknüpfung** (`src/atl/components/db.py`, `componentspage.py`):
  - Ein `netzteil` kann **entweder** an eine BMZ (`bmz_id`) **oder** an einen Modul-`eingang` (`eingang_id`, Feldtyp `ref_modul_eingang`) gebunden sein, nie beides — `_filter_props` blendet `eingang_id` aus, sobald `bmz_id` gesetzt ist. Es sind ausschließlich Eingänge zulässig, deren Parent ein `modul` ist (kein Direktverweis auf das Modul selbst).
  - DB-API: `list_modul_eingaenge()` (liefert `(id, gnr, mnr, meldertext, modul_name)`), `get_linked_eingang_id(netzteil_id)`, `get_linked_netzteil_id_for_eingang(eingang_id)`.
  - Auswahlliste im Netzteil-Form: Anzeigeformat `[GruppenNr]-[MelderNr] [Meldertext]` (Präfix nur wenn beide Nummern vorhanden, sonst nur `Meldertext` bzw. Modulname als Fallback).
  - Bei verknüpftem Netzteil werden die Spalten 1–5 vom verknüpften Eingang **gespiegelt** angezeigt; in beiden Formularen (Netzteil und Eingang) gibt es einen Hyperlink, der per `_goto_component(...)` auf die Gegenseite springt.
  - `_on_delete` räumt die Gegenreferenz auf — beim Löschen eines Moduls werden zusätzlich für alle Eingang-Kinder die Netzteil-Verweise gelöst (analog zur bestehenden BMZ↔Netzteil-Logik).
  - Migration: Der alte Schlüssel `modul_id` am Netzteil ist in `_OBSOLETE_KEYS['netzteil']` gelistet und wird beim Öffnen alter DBs entfernt.
- **Wartung/Inspektion und Wartung-Admin**:
  - Detaillierte Agent-Anweisungen zur Reproduktion und Pflege der Wartungs-/Inspektionsseite, des Feldverlaufs und der Admin-Regeln stehen in `docs\wartung_admin_agenten.md`.
  - Bei Folgeänderungen in diesem Bereich die Datei `docs\wartung_admin_agenten.md` im selben Arbeitsschritt aktualisieren.
- **Logging**:
  - Use the custom `logger` decorator from `atl` for tracking function calls if needed (`@logger.log_it`).

## 4. Extra

- whenever we chat (with KI) and you think it's worth to add something to this file, just tell me and ask me if you should add it. This file should be a living document that evolves with the project and contains all the necessary information for developers and AI to work effectively on ATLogger 4.