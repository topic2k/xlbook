# xlbook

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

- Python ≥ 3.9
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

app = wx.App()
book = xlbook.Book(None)
book.load('myfile.xlsx')
book.Show()
app.MainLoop()
```

## Development

Run the tests:

```
uv run pytest
```

For release instructions, see [RELEASING.md](RELEASING.md).

## License

MIT — see `pyproject.toml` for details.

## Author

Torsten Pieper
