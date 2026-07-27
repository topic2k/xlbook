# xlbook – Developer Notes

## Table of Contents

- [Project Purpose](#project-purpose)
- [Build & Configuration](#build--configuration)
- [Testing](#testing)
- [Code Style](#code-style)
- [Architecture Notes](#architecture-notes)
- [Data Model / Master Classes](#data-model--master-classes)
- [File Format Coverage](#file-format-coverage)
- [Known Quirks / Gotchas](#known-quirks--gotchas)

## Project Purpose

`xlbook` is a **spreadsheet/table widget for wxWidgets** that aims to render and interact with spreadsheet data as faithfully as possible to Microsoft Excel's appearance and behaviour. This fidelity goal is the primary design driver: formatting details (borders, alignment, cell types, number formats, colours) are modelled closely after Excel's data model, and the file I/O layer targets full round-trip compatibility with `.xlsx` (via openpyxl) and `.ods` (via odfdo).

## Build & Configuration

- **Package manager**: [uv](https://docs.astral.sh/uv/). Build/install with:
  ```
  uv pip install -e .
  ```
- **Build backend**: [hatchling](https://hatch.pypa.io/) (via `pyproject.toml`).
- **Version** is read dynamically from `xlbook/__init__.py` (`__version__`).
- **Runtime dependencies** (all required, no optional extras):
  `defaultlist`, `lxml`, `odfdo`, `openpyxl`, `wxPython`, `xlrd`
  (`xlrd` is used only for reading legacy `.xls` workbooks; it is a hard import in `xlbook/utils.py`, so it must always be installed.)
- wxPython must be installed for a platform that has a working display/GUI toolkit.  
  On headless CI you need a virtual framebuffer (e.g. `Xvfb` on Linux) or a wx-compatible offscreen backend.
- The project uses `uv.lock` for reproducible installs; use `pyproject.toml` as the single source of truth for dependencies.
- To build a distribution wheel or publish to PyPI, see `RELEASING.md`.

## Testing

### Running tests

```
uv run pytest
```

pytest is configured via `pyproject.toml` (`[tool.pytest.ini_options]`).  
Tests live in `tests/`.

Run a specific file:
```
uv run pytest tests/test_cell.py -v
```

### Writing new tests

- Tests that exercise `xlbook.cell` or `xlbook.defs` **do not need a real wx window**, but they do need a `wx.App` instance to exist before any `wx.grid.GridCellAttr` subclass is instantiated.  
  Use a module-scoped fixture:
  ```python
  import wx, pytest

  @pytest.fixture(scope='module')
  def wx_app():
      app = wx.App()
      yield app
  ```
  Pass `wx_app` as a parameter to every test method that creates `Cell` or `XLCellAttr` objects.

- Tests that exercise `Book` or `Sheet` require a full wx event loop and a real (or virtual) display; these are integration tests and should be kept separate from unit tests.

- Follow the existing class-based grouping pattern (`TestCellDefaults`, `TestXLCellAttrBorder`, …).

### Example test (already in `tests/test_cell.py`)

```python
from xlbook.xlcell import XLCell
from xlbook.defs import XLBOOK_CELL_BLANK


def test_type_is_blank(wx_app):
  c = XLCell()
  assert c.type == XLBOOK_CELL_BLANK
```

## Code Style

- **Encoding header** required on every file: `# -*- coding: utf-8 -*-`
- **Copyright comment** on the second line of every source file.
- Naming follows PEP 8 for module-level names; wx-derived classes use `CapWords` and keep wx method naming conventions (`SetBorder`, `HasBorder`, `GetBorder`, `SetDefaultFormatting`).
- Private helpers are prefixed with a single underscore (`_read_xlsx`, `_save_xls`, `_align_cells`, …).
- Constants are `ALL_CAPS` and defined in `xlbook/defs.py`; import them with `from .defs import *` inside the package.
- `# noinspection PyPep8Naming` suppressor comments are used where wx naming conventions conflict with PEP 8 (e.g. `XLCellAttr`).

## Architecture Notes

- **`xlbook/defs.py`** – all constants, event types, and locale-dependent globals. A `wx.App` is created at import time (`app = wx.App()`), so importing any xlbook module initialises wx.
- **`xlbook/cell.py`** – `Cell` (plain data object) and `XLCellAttr` (subclass of `wx.grid.GridCellAttr` with extra border/alignment fields).
- **`xlbook/book.py`** – `Book` subclasses `wx.lib.agw.aui.AuiNotebook`; handles load/save (`.xlsx` via openpyxl only) and all formatting operations.
- **`xlbook/sheet.py`** / **`xlbook/gridtable.py`** – per-sheet grid widget and its backing `wx.grid.GridTableBase`.

## Data Model / Master Classes

`wx.grid` is used for **display and cell editing**, but it is **not the authoritative data store**. When saving, data is always read from the master classes below — never from the grid widget directly. Always read from and write to these master classes:

- **`XLCell`** (`xlbook/xlcell.py`) – single cell data and formatting (value, type, format string, `XLCellAttr`).
- **`XLCellAttr`** (`xlbook/xlcell.py`) – cell attribute object (borders, alignment, font, colour); subclass of `wx.grid.GridCellAttr`.
- **`XLTable`** (`xlbook/gridtable.py`) – `wx.grid.GridTableBase` backing the grid; owns the 2-D list of `XLCell` objects.
- **`Book`** (`xlbook/book.py`) – top-level notebook widget; owns all sheets and drives load/save for both formats.

If support for new `.xlsx`/`.ods` features is needed (e.g. row height, column width, merged cells, conditional formatting), add the required properties and methods to the appropriate master class above — **not** to the wx.grid layer. `XLRow` and `XLColumn` classes may be introduced in the future to hold per-row/per-column metadata (height, width, hidden flag, etc.) when needed.

## File Format Coverage

When fixing bugs, adding features, or making changes that touch file I/O or cell/sheet formatting, **always check and test both writable formats**:

- **`.xlsx`** – read+write via `openpyxl` (`_read_xlsx`, `_save_xlsx` in `book.py`)
- **`.ods`** – read+write via `odfdo` (`_read_ods`, `_save_ods` in `book.py`)
- **`.xls`** – **read-only** via `xlrd` (`_read_xls` in `book.py`); there is no `.xls` writer. Loaded `.xls` workbooks can only be saved back as `.xlsx` or `.ods`.

A change that works for one format may silently break the other. Both read and write paths must be verified for the writable formats; for `.xls` only the read path exists.

## Known Quirks / Gotchas

- `XLCellAttr.SetBorder` uses `if line_style:` to guard assignments, which means passing `XLBOOK_LINE_STYLE_NO_LINE` (value `0`) as `line_style` is silently ignored and **cannot** clear a border via `SetBorder`. Use `SetDefaultFormatting()` to reset all borders.
- `Book.set_selection_*` methods (alignment, bold, italic, underline, strikethrough, font, colour) guard against a destroyed grid page with `if not grid(): return` — this was added to prevent crashes when the notebook has no pages.
- Writable formats are `.xlsx` (openpyxl) and `.ods` (odfdo). Legacy `.xls` is supported for **reading only** (via `xlrd`, `Book._read_xls`); there is no `.xls` writer, so `Book.save()` only ever produces `.xlsx` or `.ods`. `xlwt` is **not** a dependency (it is only used ad-hoc to regenerate the `tests/data/sample.xls` fixture via `tests/_gen_sample_xls.py`).
