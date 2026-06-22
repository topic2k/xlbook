# Releasing xlbook

## Prerequisites

### 1. PyPI account & API token

- Create an account on [PyPI](https://pypi.org) (and optionally [TestPyPI](https://test.pypi.org) for test uploads).
- Generate an **API token** under *Account settings → API tokens*.
- Store the token in a `UV_PUBLISH_TOKEN` environment variable, or pass it via `--token` flag:

  ```powershell
  $env:UV_PUBLISH_TOKEN = "pypi-your-api-token-here"   # PowerShell
  ```

  ```bash
  export UV_PUBLISH_TOKEN="pypi-your-api-token-here"   # Linux/macOS
  ```

### 2. Install uv

```
pip install uv
```

Or via the official installer (recommended):

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

```bash
# Linux/macOS
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 3. Complete `pyproject.toml` metadata (before first release)

PyPI requires/recommends several fields that are not yet in `pyproject.toml`.
Add them once, before the first public release:

```toml
[project]
name = "xlbook"
dynamic = ["version"]
description = "spreadsheet widget based on wxPython"
readme = "README.md"
license = { text = "MIT" }          # adjust to your actual licence
requires-python = ">=3.9"
authors = [
  { name = "Torsten Pieper", email = "topic2k@atlogger.de" },
]
keywords = ["wxpython", "spreadsheet", "excel", "grid"]
classifiers = [
    "Programming Language :: Python :: 3",
    "License :: OSI Approved :: MIT License",
    "Operating System :: OS Independent",
    "Topic :: Software Development :: Libraries :: Python Modules",
]
dependencies = [
    "defaultlist",
    "lxml",
    "openpyxl",
    "wxPython",
]

[project.urls]
Homepage = "https://github.com/topic2k/xlbook"   # adjust URL
```

Also create a `README.md` in the project root if it does not exist yet.

---

## Schnellweg: Release-Skript

Das Skript `release.ps1` automatisiert den gesamten Release-Prozess (Tests, Build, Veröffentlichung, Git-Tag):

```powershell
.\release.ps1                  # Baut und veröffentlicht auf PyPI
.\release.ps1 -TestPyPI        # Baut und veröffentlicht auf TestPyPI
.\release.ps1 -BuildOnly       # Baut nur, ohne zu veröffentlichen
```

Voraussetzung: `$env:UV_PUBLISH_TOKEN` muss gesetzt sein (siehe oben).

---

## Release workflow (manuell)

### Step 1 – Bump the version

Edit `xlbook/__init__.py` and increment `__version__`:

```python
__version__ = '0.4.6'   # was 0.4.5
```

Follow [Semantic Versioning](https://semver.org):
- **patch** (`0.4.5 → 0.4.6`): bug fixes, no API changes
- **minor** (`0.4.5 → 0.5.0`): new backwards-compatible features
- **major** (`0.4.5 → 1.0.0`): breaking changes

### Step 2 – Run the tests

```
uv run pytest
```

All tests must be green before building.

### Step 3 – Clean old build artefacts

```powershell
Remove-Item -Recurse -Force dist, *.egg-info   # PowerShell
```

### Step 4 – Build the wheel (and sdist)

```
uv build
```

This creates both a source distribution and a wheel in `dist/`:

```
dist/
  xlbook-0.4.6.tar.gz
  xlbook-0.4.6-py3-none-any.whl
```

To build only the wheel:

```
uv build --wheel
```

### Step 5 – (Optional) Test upload to TestPyPI

```
uv publish --publish-url https://test.pypi.org/legacy/
```

Install from TestPyPI to verify:

```
uv pip install --index-url https://test.pypi.org/simple/ xlbook
```

### Step 6 – Publish to PyPI

```
uv publish
```

### Step 7 – Tag the release in git

```
git tag v0.4.6
git push origin v0.4.6
```

---

## Checklist

- [ ] `__version__` bumped in `xlbook/__init__.py`
- [ ] All tests green (`uv run pytest`)
- [ ] `pyproject.toml` metadata complete (first release only)
- [ ] `dist/` cleaned
- [ ] `uv build` successful, wheel present in `dist/`
- [ ] (Optional) TestPyPI upload verified
- [ ] `uv publish` to PyPI
- [ ] Git tag pushed (`git tag vX.Y.Z && git push origin vX.Y.Z`)
