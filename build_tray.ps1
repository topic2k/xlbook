<#
.SYNOPSIS
    Kompiliert nur ATLoggerTray und kopiert die EXE optional ins Installationsverzeichnis.

.DESCRIPTION
    Baut ATLoggerTray über PyInstaller (ATLoggerTray.spec) und kann das Ergebnis
    direkt in eine bestehende ATLogger-Installation kopieren.

.PARAMETER Deploy
    Pfad zum ATLogger-Installationsverzeichnis.  Wenn angegeben, wird die
    erzeugte ATLoggerTray.exe dorthin kopiert (überschreibt vorhandene).

.EXAMPLE
    # Nur bauen
    .\build_tray.ps1

    # Bauen und in Installation kopieren
    .\build_tray.ps1 -Deploy "C:\Program Files\ATLogger"
#>
param(
    [string]$Deploy
)

$ErrorActionPreference = 'Stop'

Write-Host "=== ATLoggerTray Build ===" -ForegroundColor Cyan

# Build mit PyInstaller
Write-Host "Starte PyInstaller ..." -ForegroundColor Yellow
uv run pyinstaller ATLoggerTray.spec --noconfirm
if ($LASTEXITCODE -ne 0) {
    Write-Host "FEHLER: PyInstaller-Build fehlgeschlagen." -ForegroundColor Red
    exit 1
}

$exePath = "dist\ATLoggerTray\ATLoggerTray.exe"
if (-not (Test-Path $exePath)) {
    Write-Host "FEHLER: $exePath nicht gefunden." -ForegroundColor Red
    exit 1
}

Write-Host "Build erfolgreich: $exePath" -ForegroundColor Green

# Optional: Deploy
if ($Deploy) {
    if (-not (Test-Path $Deploy)) {
        Write-Host "FEHLER: Zielverzeichnis '$Deploy' existiert nicht." -ForegroundColor Red
        exit 1
    }
    $src = "dist\ATLoggerTray"
    Write-Host "Kopiere nach '$Deploy' ..." -ForegroundColor Yellow
    Copy-Item "$src\*" -Destination $Deploy -Recurse -Force
    Write-Host "Deploy abgeschlossen." -ForegroundColor Green
}
