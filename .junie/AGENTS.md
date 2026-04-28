# xlbook – Developer Notes

## Project Purpose

`xlbook` is a **spreadsheet/table widget for wxWidgets** that aims to render and interact with spreadsheet data as faithfully as possible to Microsoft Excel's appearance and behaviour. This fidelity goal is the primary design driver: formatting details (borders, alignment, cell types, number formats, colours) are modelled closely after Excel's data model, and the file I/O layer targets full round-trip compatibility with `.xlsx` (via openpyxl) and `.xls` (via xlrd/xlwt).

## Build & Configuration

- **Package manager**: [uv](https://docs.astral.sh/uv/). Build/install with:
  ```
  uv pip install -e .
  ```
- **Build backend**: [hatchling](https://hatch.pypa.io/) (via `pyproject.toml`).
- **Version** is read dynamically from `xlbook/__init__.py` (`__version__`).
- **Runtime dependencies** (all required, no optional extras):
  `defaultlist`, `lxml`, `openpyxl`, `wxPython`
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
  Pass `wx_app` as a parameter to every test method that creates `Cell` or `XLGridCellAttr` objects.

- Tests that exercise `Book` or `Sheet` require a full wx event loop and a real (or virtual) display; these are integration tests and should be kept separate from unit tests.

- Follow the existing class-based grouping pattern (`TestCellDefaults`, `TestXLGridCellAttrBorder`, …).

### Example test (already in `tests/test_cell.py`)

```python
from xlbook.cell import Cell
from xlbook.defs import XLBOOK_CELL_BLANK

def test_type_is_blank(wx_app):
    c = Cell()
    assert c.type == XLBOOK_CELL_BLANK
```

## Code Style

- **Encoding header** required on every file: `# -*- coding: utf-8 -*-`
- **Copyright comment** on the second line of every source file.
- Naming follows PEP 8 for module-level names; wx-derived classes use `CapWords` and keep wx method naming conventions (`SetBorder`, `HasBorder`, `GetBorder`, `SetDefaultFormatting`).
- Private helpers are prefixed with a single underscore (`_read_xlsx`, `_save_xls`, `_align_cells`, …).
- Constants are `ALL_CAPS` and defined in `xlbook/defs.py`; import them with `from .defs import *` inside the package.
- `# noinspection PyPep8Naming` suppressor comments are used where wx naming conventions conflict with PEP 8 (e.g. `XLGridCellAttr`).

## Architecture Notes

- **`xlbook/defs.py`** – all constants, event types, and locale-dependent globals. A `wx.App` is created at import time (`app = wx.App()`), so importing any xlbook module initialises wx.
- **`xlbook/cell.py`** – `Cell` (plain data object) and `XLGridCellAttr` (subclass of `wx.grid.GridCellAttr` with extra border/alignment fields).
- **`xlbook/book.py`** – `Book` subclasses `wx.lib.agw.aui.AuiNotebook`; handles load/save (`.xlsx` via openpyxl only) and all formatting operations.
- **`xlbook/sheet.py`** / **`xlbook/gridtable.py`** – per-sheet grid widget and its backing `wx.grid.GridTableBase`.

## Known Quirks / Gotchas

- `XLGridCellAttr.SetBorder` uses `if line_style:` to guard assignments, which means passing `XLBOOK_LINE_STYLE_NO_LINE` (value `0`) as `line_style` is silently ignored and **cannot** clear a border via `SetBorder`. Use `SetDefaultFormatting()` to reset all borders.
- `Book.set_selection_*` methods (alignment, bold, italic, underline, strikethrough, font, colour) guard against a destroyed grid page with `if not grid(): return` — this was added to prevent crashes when the notebook has no pages.
- Only `.xlsx` is supported for reading and writing (via `openpyxl`). Legacy `.xls` support (xlrd/xlwt) has been removed.
