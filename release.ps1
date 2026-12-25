# -*- coding: utf-8 -*-
# release.ps1 — xlbook Release-Skript für PyPI
#
# Verwendung:
#   .\release.ps1                  # Tests und Build, kein Upload
#   .\release.ps1 -TestPyPI        # Tests, Build und Upload auf TestPyPI
#   .\release.ps1 -BuildOnly       # Alias: Tests und Build, kein Upload
#
# Voraussetzungen:
#   - uv muss installiert sein
#   - Für -TestPyPI muss $env:UV_PUBLISH_TOKEN gesetzt sein

param(
    [switch]$TestPyPI,
    [switch]$BuildOnly
)

$ErrorActionPreference = "Stop"

# --- Farbige Ausgabe ---
function Write-Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "    OK: $msg" -ForegroundColor Green }
function Write-Err($msg)  { Write-Host "    FEHLER: $msg" -ForegroundColor Red }

Push-Location -LiteralPath $PSScriptRoot -ErrorAction Stop
try {
# --- Version auslesen ---
Write-Step "Version ermitteln"
$initFile = Join-Path $PSScriptRoot "xlbook\__init__.py"
$versionLine = Select-String -Path $initFile -Pattern "__version__\s*=\s*['""](.+?)['""]"
if (-not $versionLine) {
    Write-Err "Konnte __version__ nicht aus $initFile lesen."
    exit 1
}
$version = $versionLine.Matches[0].Groups[1].Value
Write-Ok "Version: $version"

# --- Tests ausführen ---
Write-Step "Tests ausführen (uv run pytest)"
uv run pytest
if ($LASTEXITCODE -ne 0) {
    Write-Err "Tests fehlgeschlagen. Release abgebrochen."
    exit 1
}
Write-Ok "Alle Tests bestanden."

# --- Alte Artefakte entfernen ---
Write-Step "Alte Build-Artefakte entfernen"
if (Test-Path "dist") { Remove-Item -Recurse -Force "dist" }
Get-ChildItem -Filter "*.egg-info" -Directory | Remove-Item -Recurse -Force
Write-Ok "dist/ und *.egg-info bereinigt."

# --- Bauen ---
Write-Step "Wheel und sdist bauen (uv build)"
uv build
if ($LASTEXITCODE -ne 0) {
    Write-Err "Build fehlgeschlagen."
    exit 1
}
Write-Ok "Build erfolgreich. Artefakte in dist/:"
Get-ChildItem dist | ForEach-Object { Write-Host "    $_" }

if ($BuildOnly -or -not $TestPyPI) {
    Write-Host "`nBuild abgeschlossen. Kein Upload ausgeführt." -ForegroundColor Yellow
    Write-Host "PyPI-Releases werden durch Pushen eines passenden v<version>-Tags in GitHub Actions veröffentlicht."
    exit 0
}

# --- Token prüfen ---
if (-not $env:UV_PUBLISH_TOKEN) {
    Write-Err "UV_PUBLISH_TOKEN ist nicht gesetzt. Bitte setzen:"
    Write-Host '    $env:UV_PUBLISH_TOKEN = "pypi-your-token-here"'
    exit 1
}

# --- Test-Upload ---
Write-Step "Veröffentlichen auf TestPyPI"
uv publish --publish-url https://test.pypi.org/legacy/

if ($LASTEXITCODE -ne 0) {
    Write-Err "Veröffentlichung fehlgeschlagen."
    exit 1
}
Write-Ok "TestPyPI-Upload erfolgreich!"
Write-Host "Kein Git-Tag erstellt. Test-Uploads lösen keinen PyPI- oder GitHub-Release aus." -ForegroundColor Yellow
}
finally {
    Pop-Location
}
