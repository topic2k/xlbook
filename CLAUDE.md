# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

ATLogger 4 is a Windows desktop GUI application (wxPython) for reading and analyzing event logs from fire alarm and intrusion detection systems (Notifier NF3000/NF30, Esser IQ8, Morley IAS, Telenot Complex/hiplex/Comfire, ABI, Hekatron Integral). It supports serial communication, PDF export, and automatic updates via TUF.

## Commands

**Install dependencies:**
```bash
uv sync                  # runtime deps
uv sync --extra dev      # include dev/build tools
```

**Run tests:**
```bash
python -m pytest -q
# For headless environments (no wxPython installed):
ATLOGGER_FORCE_FAKE_WX=1 python -m pytest -q
# Run a single test file:
python tests/test_colourchoice.py
```

**Check a module imports cleanly:**
```bash
python -c "import importlib; m=importlib.import_module('src.atl.gui.colourchoice'); print(hasattr(m,'ColourChoice'))"
```

**Release:** (build/release tooling lives in `build-tools/`)
```bash
uv run python build-tools/release_gui.py          # interactive GUI
uv run python build-tools/release.py patch        # bump patch version
uv run python build-tools/release.py --tufup --upload  # publish TUF update
```

## Architecture

### Process model

Three concurrent processes coordinate at runtime:

1. **Main process** — wxPython GUI, config, event dispatch.
2. **`SerialProcess`** (`src/atl/serial_process.py`) — multiprocessing.Process; reads raw bytes from the serial port and forwards them to the parser.
3. **`ParserProcess`** (`src/atl/parser_process.py`) — multiprocessing.Process; converts raw device data into structured log events and sends them to the GUI via a queue.

A separate **tray application** (`src/atl/tray_app.py`) and **background service** (`src/atl/background_service.py`) handle TUF update checking without blocking the GUI.

### Device plugins

Device-specific parsers live under `src/atl/devices/`, one sub-package per device family. They are discovered at runtime (and in frozen PyInstaller bundles) via `pkgutil.iter_modules()` in `src/atl/devices/__init__.py`. Each device package implements the `BaseDevice` interface. Adding a new device means adding a new sub-package—no registration boilerplate.

### GUI

The main window is assembled in `src/atl/gui/mainframe.py`  and coordinates a tabbed `mainbook.py`. The largest panels are `componentspage.py` (component management), `loglistctrl.py` (event log display), and `servicefilectrl.py` (service file view).

### Configuration

User settings are stored as TOML in the platform AppData directory and managed by `src/atl/config.py` (uses `tomllib`/`tomli-w`).

### Component database (WIP)

SQLite schema and ORM for installation components are in `src/atl/components/db.py`. Device-specific importers (XML, ODBC) live under `src/atl/components/importers/`. This subsystem is still in development and is not yet included in distributed builds.

### Local dependency

`libs/xlbook/` is an editable local package (Excel reading). It is referenced in `pyproject.toml` via `tool.uv.sources` and must stay in-tree.

## Key Coding Conventions

- **Never use `eval()`** — replace with `ast.literal_eval` or a specialized parser (active modernization effort; priority files: `mainframe.py`, `logctrl.py`, `loglistctrl.py`).
- **Type hints** are being added progressively; new code should include them.
- **Python ≥ 3.14** is required; use modern stdlib features freely.
- **Windows-only** — `pywin32`, `win11toast`, and serial port assumptions are intentional.
