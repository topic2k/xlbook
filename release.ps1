# -*- coding: utf-8 -*-
# release.ps1 — xlbook Release-Skript für PyPI
#
# Verwendung:
#   .\release.ps1                  # Baut und veröffentlicht auf PyPI
#   .\release.ps1 -TestPyPI        # Baut und veröffentlicht auf TestPyPI
#   .\release.ps1 -BuildOnly       # Baut nur, ohne zu veröffentlichen
#
# Voraussetzungen:
#   - uv muss installiert sein
#   - $env:UV_PUBLISH_TOKEN muss gesetzt sein (oder --token wird abgefragt)

param(
    [switch]$TestPyPI,
    [switch]$BuildOnly
)

$ErrorActionPreference = "Stop"

# --- Farbige Ausgabe ---
function Write-Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "    OK: $msg" -ForegroundColor Green }
function Write-Err($msg)  { Write-Host "    FEHLER: $msg" -ForegroundColor Red }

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

if ($BuildOnly) {
    Write-Host "`nBuild abgeschlossen (--BuildOnly). Keine Veröffentlichung." -ForegroundColor Yellow
    exit 0
}

# --- Token prüfen ---
if (-not $env:UV_PUBLISH_TOKEN) {
    Write-Err "UV_PUBLISH_TOKEN ist nicht gesetzt. Bitte setzen:"
    Write-Host '    $env:UV_PUBLISH_TOKEN = "pypi-your-token-here"'
    exit 1
}

# --- Veröffentlichen ---
if ($TestPyPI) {
    Write-Step "Veröffentlichen auf TestPyPI"
    uv publish --publish-url https://test.pypi.org/legacy/
} else {
    Write-Step "Veröffentlichen auf PyPI"
    uv publish
}

if ($LASTEXITCODE -ne 0) {
    Write-Err "Veröffentlichung fehlgeschlagen."
    exit 1
}
Write-Ok "Veröffentlichung erfolgreich!"

# --- Git-Tag ---
Write-Step "Git-Tag erstellen"
$tag = "v$version"
Write-Host "    Tag: $tag"
$confirm = Read-Host "    Git-Tag '$tag' erstellen und pushen? (j/N)"
if ($confirm -eq "j") {
    git tag $tag
    git push origin $tag
    Write-Ok "Tag $tag erstellt und gepusht."
} else {
    Write-Host "    Tag übersprungen. Manuell erstellen mit:" -ForegroundColor Yellow
    Write-Host "      git tag $tag && git push origin $tag"
}

Write-Host "`nRelease $version abgeschlossen!" -ForegroundColor Green
