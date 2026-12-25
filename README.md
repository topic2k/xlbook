# xlbook

[![CI](https://github.com/topic2k/xlbook/actions/workflows/ci.yml/badge.svg)](https://github.com/topic2k/xlbook/actions/workflows/ci.yml)

A spreadsheet/table widget for [wxPython](https://wxpython.org) that renders and interacts with spreadsheet data as faithfully as possible to Microsoft Excel's appearance and behaviour.

## Features

- Excel-like grid widget based on `wx.grid.Grid`
- Supports cell formatting: borders, alignment, fonts, colours, number formats
- Load and save `.xlsx` files via [openpyxl](https://openpyxl.readthedocs.io)
- Load and save `.ods` files via [odfdo](https://github.com/jdum/odfdo)
- Load (read-only) legacy `.xls` files via [xlrd](https://xlrd.readthedocs.io); saving is only supported as `.xlsx` or `.ods`
- Multi-sheet support via `wx.lib.agw.aui.AuiNotebook`
- Cell types: blank, text, number, date, boolean, formula

## Requirements

- Python ≥ 3.11
- wxPython
- openpyxl
- odfdo
- xlrd
- lxml
- defaultlist

## Installation

```
pip install xlbook
```

Or install from source for development:

```
uv pip install -e .
```

## Quick Start

```python
import wx
import xlbook

app = wx.GetApp() or wx.App()
frame = wx.Frame(None)
book = xlbook.Book(frame)
book.create()
book.add_sheet('Data', nrows=5, ncols=5)
frame.Show()
app.MainLoop()
```

## Development

Run the tests locally; GitHub Actions also tests supported Python versions on every push and pull request:

```
uv run pytest
```

Maintainers: [GitHub and PyPI setup checklist (German)](https://github.com/topic2k/xlbook/blob/HEAD/GITHUB_PYPI_SETUP.md) · [TestPyPI and PyPI release instructions](https://github.com/topic2k/xlbook/blob/HEAD/RELEASING.md).

## License

MIT — see `pyproject.toml` for details.

## Author

Torsten Pieper
