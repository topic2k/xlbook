# Changelog

All notable changes to this project will be documented in this file.

## [0.7.6] - 2026-12-25

first release

## [0.7.5] - 2026-12-25

first release (failed)

## [0.7.4] - 2026-12-25

### Improvements

- Pinned the `astral-sh/setup-uv` GitHub Action to `v10.4.2` for CI and release workflows.

## [0.7.3] - 2026-12-25

### Bug Fixes

- Fixed AUI notebook and grid/cell lifecycle cleanup so pages, callbacks and grid resources are released cleanly during teardown.
- Fixed the workbook modified state not being cleared after a successful `.ods` save.
- Fixed locale detection during startup without an active `wx.App` by reading the operating-system locale settings directly.

### Compatibility

- The minimum supported Python version is now 3.11; runtime dependency requirements were updated, including `lxml~=6.2.1`.

## [0.7.2] - 2026-10-28

### New Features

- **Delimited-text export** — `Book.save()` can export the current sheet as `.csv`, `.tsv` or `.ssv`, selecting the delimiter from the file extension and trimming trailing empty rows and columns.

## [0.7.1] - 2026-10-28

### New Features

- **Undo and redo** — added undo/redo support for workbook operations, including row and column resize actions.

### Improvements

- **Cell-type conversion** — reworked automatic cell-type detection and value conversion to handle changes between dates, text and numbers more consistently.

## [0.6.18] - 2026-07-28

### New Features

- **Resize applies to whole selection** — when multiple columns (or rows) are selected and one of the selected columns/rows is resized, the new width/height is now applied to all selected columns/rows, matching Excel's behaviour. Implemented via new `Sheet.OnColSize`/`Sheet.OnRowSize` handlers bound to `EVT_GRID_COL_SIZE`/`EVT_GRID_ROW_SIZE`.

## [0.6.17] - 2026-07-28

### Bug Fixes

- Fixed an `AssertionError` in `wx.wxdate2pydate()` that crashed `Book.save()` when saving a workbook to `.xlsx`. `Book._save_xlsx` unconditionally passed the stored value of every `XLBOOK_CELL_DATE` cell to `wx.wxdate2pydate()`, which asserts its argument is a `wx.DateTime`. Date-typed cells whose value was not a valid `wx.DateTime` (e.g. an empty cell re-typed as date, or a cell already holding a native python `datetime`) therefore aborted the whole save. The writer now mirrors the `.ods` path: valid `wx.DateTime` values are converted, native python `date`/`datetime`/`time` values are written as-is, other truthy values are stringified, and empty values are written as blank.

- Fixed a crash (`wxAssertionError: "Missing default cell attribute"` in `wxGridCellAttr::GetAlignment()`) that occurred after closing the cell format dialog with OK. `XLCellAttr` now always sets a valid wx-level alignment (in `__init__` and `copy()`), so `GetAlignment()` no longer asserts on attributes that have no default cell attribute attached (e.g. the per-cell copies created by `EnsureOwnAttr`).
- Fixed a crash (`wxAssertionError: "any pushed event handlers must have been removed"`) when closing a book/sheet via `Book.close()` → `DeletePage()`. `Sheet.delete()` now pops any stray event handler still pushed onto the grid (e.g. a lingering cell-editor event handler) before the page window is destroyed, while preserving wxGrid's own internal handler.
- Fixed a follow-up variant of the same crash that occurred specifically after editing a date cell and then closing the workbook without saving: the cached `XLDateEditor`'s `DatePickerCtrl` (a *child* window of the grid) still carried a pushed event handler at teardown. `Sheet.delete()` now recursively pops stray pushed event handlers from all descendant windows of the grid, not just from the grid itself.
- Fixed another variant of the same crash surfacing as `wxAssertionError: "cannot pop the wxWindow itself"` (`wxWindowBase::PopEventHandler`) during `Book.close()` → `DeletePage()`. The handler-cleanup loops in `Sheet.delete()` detected the bottom of the event-handler stack via a Python `is` identity check, which is unreliable because wxPython wraps the same C++ object in a new proxy on each call; this caused the window's / wxGrid's own internal handler to be over-popped (so `~wxGrid` then failed popping it). The loops now detect the stack bottom via `GetNextHandler()` instead of identity, preserving wxGrid's internal handler.
- Fixed the access violation (`exit code -1073741819` / `0xC0000005`) that crashed the application when a date cell was edited (date picker activated) and the workbook was then closed. Root cause: wxGrid caches the cell editor together with its control (e.g. the `XLDateEditor`'s `DatePickerCtrl`), and the event handler pushed onto that control during editing is only removed by wxGrid's own `wxGridCellEditor::DestroyControl` — which runs *too late*, after the window hierarchy has already destroyed the control (assertion "any pushed event handlers must have been removed" / access violation). Additionally, the editors' `Destroy()` overrides called `RemoveEventHandler` manually, causing a *double* pop with the base class ("cannot pop the wxWindow itself" / access violation). The fix: (1) `XLBoolEditor`/`XLDateEditor`/`XLTimeEditor`/`XLNumberEditor` no longer remove the pushed handler manually — the base `DestroyControl` pops it exactly once; and (2) `Sheet.delete()` now destroys all cached editor controls via wxGrid's own machinery (`_destroy_cached_editors()`) while the grid and its controls are still alive, so the handler is removed and the control freed before teardown. This also resolves the deeper variant that crashed when two different date cells had been edited before closing.

## [0.6.16] - 2026-07-27

### New Features

- **Legacy `.xls` read support** — workbooks in the old binary `.xls` (BIFF) format can now be opened again via [xlrd](https://xlrd.readthedocs.io). `Book.read_book()` / `Book.load()` dispatch `.xls` files to the new `_read_xls` reader, which imports cell values and types (text, number, date, boolean) together with fonts, colours, alignment, borders and row/column sizes. Saving remains restricted to `.xlsx` (openpyxl) and `.ods` (odfdo) — `.xls` is read-only.

### Bug Fixes

- Fixed a hard `ModuleNotFoundError: No module named 'xlrd'` on import: `utils.py` still imported `xlrd` at module level even though the dependency had been dropped. `xlrd` is now a declared runtime dependency again.

## [0.6.15] - 2026-07-22

### Bug Fixes

- Fixed alignment handling for `XLCellAttr`: horizontal and vertical alignment values are now read directly from the attribute fields instead of relying on wx-level `GetAlignment()` behavior.

## [0.6.14] - 2026-07-06

### Notes

- Version bump only; no application-code changes are recorded for this release in the repository history.

## [0.6.13] - 2026-06-24

### Bug Fixes

- Added a `wx.BLACK` fallback for missing or invalid colour mappings in `pyxl_color2wx_colour`.

## [0.6.12] - 2026-06-24

### Bug Fixes

- Cell editors are now closed before setting a cell value and updating its formatting, avoiding stale editor state during updates.

## [0.6.11] - 2026-06-22

### New Features

- Added `Sheet.SetCellBackgroundColour` and optimized `SetRowBackgroundColour` to apply background colours to individual cells and rows more efficiently.

## [0.6.10] - 2026-06-22

### New Features

- Added `Book.add_colour` to register custom colours in the workbook colour map.

## [0.6.9] - 2026-06-22

### Bug Fixes

- Added fallbacks for missing cell-alignment keys in `sheet.py`, preventing errors when alignment data is incomplete.

## [0.6.8] - 2026-06-22

### Improvements

- Worksheet names are now sanitized to meet Excel's naming constraints and truncated to the 31-character limit.

## [0.6.7] - 2026-06-12

### New Features

- **Autofilter — filter for empty cells** — added a new "leere Zellen" button to the autofilter dialog that selects only the `<leere Zelle>` sentinel, making it easy to show just the rows with empty cells in the filtered column.
- **Autofilter dialog resized** — default size increased from 320×380 to 400×440 so the value list and action buttons are visible without manual resizing.

### Bug Fixes

- Fixed a crash when importing `.xlsx` files that contain rows without an explicit row height — such rows are now skipped during height application instead of raising on a `None` value.

## [0.6.6] - 2026-05-16

### New Features

#### Cell rendering

- **Extended border line styles** — the cell renderer now supports the full Excel line-style set: `THICK`, `MEDIUM`, `DASHED`, `DOTTED`, `DOUBLE`, `HAIR`, `MEDIUM_DASHED`, the dash-dotted variants (`THIN_DASH_DOTTED`, `MEDIUM_DASH_DOTTED`, `THIN_DASH_DOT_DOTTED`, `MEDIUM_DASH_DOT_DOTTED`) and `SLANTED_MEDIUM_DASH_DOTTED`. Imported `.xlsx`/`.ods` borders now render with the correct stroke style instead of always being drawn as a thin solid line.
- **Excel-like selection frame** — selected cells are now drawn with a 2 px outline rather than a filled rectangle, matching Excel's visual feedback and no longer hiding the cell's own borders.
- **Gridlines respect explicit borders** — gridlines on the right and bottom of a cell are suppressed if the cell already has an explicit border on that side, so imported borders no longer get a thin gridline drawn on top of them.

### Performance

- **Attribute ownership tracking** — `gridtable` now distinguishes shared from per-cell attributes, reducing duplicated `wx.grid.GridCellAttr` instances when many cells share identical formatting.

## [0.6.5] - 2026-05-14

### Performance

- **Faster `.xlsx` loading** — cell attributes are now pooled and deduplicated during import, reducing both load time and memory footprint for large workbooks.

### New Features

- **Explicit resource cleanup** — `Sheet.release_data()` releases pooled cell attributes and clears orphaned references when a sheet is destroyed, avoiding lingering `GridCellAttr` references after a page is closed.
- **Accurate Excel column widths** — new internal `get_excel_max_digit_width()` helper computes Excel's `MaxDigitWidth` from screen DPI for `Calibri 11`, so character-to-pixel conversions used during `.xlsx` save/load match what Excel persists.

## [0.6.3] - 2026-05-09

### Bug Fixes

- Fixed assertion errors / crashes during page or grid teardown — pushed event handlers on the cached editors (`XLCheckBoxEditor`, `XLDateTimePickerEditor`, `XLTimeEditor`, `XLNumberEditor`) are now popped before the underlying controls are destroyed, so closing a sheet no longer triggers wxWidgets' "any pushed event handlers must have been removed" assertion.

## [0.6.2] - 2026-05-09

### New Features

- **Cell Format dialog preserves untouched properties** — each tab (font, alignment, border, format) now tracks whether the user actually edited it. Applying the dialog only writes back fields you interacted with, so existing font, color, border or format settings on the selected cells are no longer reset by simply opening and closing the dialog.
- **Smarter border application** — border style and color are only overwritten when explicitly changed; sides you didn't touch keep their existing appearance.
- **Axis-aware alignment** — horizontal and vertical alignment are tracked independently, so changing only one axis no longer clobbers the other.

## [0.6.1] - 2026-05-09

### New Features

#### Autofilter

- **Sentinel filter entries** — the value list in the autofilter dialog now exposes special entries `<leere Zelle>`, `<nicht leere Zelle>`, `<Alle>` and `<Keine>` so you can filter for blank vs. non-blank cells (and quickly select/deselect everything) without enumerating real values.
- **Sentinel-aware row matching** — `_row_matches_filter` understands the sentinels, so toggling them in the dialog hides/shows the matching rows directly.
- **Programmatic filter API** — new methods `set_column_empty_filter`, `set_column_non_empty_filter` and matching column-level helpers let callers apply the same filters from code without going through the dialog.

## [0.6.0] - 2026-05-09

### New Features

- **`XLTimeEditor`** — new grid cell editor for time-only input, complementing the existing date and datetime editors.
- **Autofilter indicators on grid cells** — when autofilter is enabled, the renderer now draws the dropdown arrow directly inside the header cell instead of relying on a separate widget.

### Improvements

- **Cross-platform DPI detection** — `utils.py` now uses `wx.ScreenDC` instead of `win32gui` to read screen DPI, removing the implicit Windows-only dependency from this code path.

### Licensing

- Added `LICENSE` for the project and a `licenses/` directory with the license texts of bundled / required dependencies (`defaultlist`, `lxml`, `odfdo`, `openpyxl`, `pytest`, `wxPython`), plus a `DEPENDENCIES.md` overview.
