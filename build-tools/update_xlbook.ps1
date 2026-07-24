# Skript zum Aktualisieren von xlbook und Synchronisieren der uv-Umgebung

# Skript liegt in build-tools\, arbeitet aber immer relativ zur Projektwurzel.
Set-Location (Split-Path -Parent $PSScriptRoot)

Write-Host "--- Aktualisiere xlbook ---" -ForegroundColor Cyan
if (Test-Path "libs/xlbook") {
    git -C libs/xlbook pull
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Fehler beim Aktualisieren von xlbook (git pull fehlgeschlagen)."
        exit $LASTEXITCODE
    }
} else {
    Write-Error "Verzeichnis libs/xlbook wurde nicht gefunden."
    exit 1
}

Write-Host "`n--- Synchronisiere uv-Umgebung ---" -ForegroundColor Cyan
uv sync
if ($LASTEXITCODE -ne 0) {
    Write-Error "Fehler bei uv sync."
    exit $LASTEXITCODE
}

# Erzwinge die Aktualisierung der editierbaren Installation, falls sich Versionen/Metadaten geändert haben
Write-Host "`n--- Aktualisiere xlbook Metadaten (editable) ---" -ForegroundColor Cyan
uv pip install -e libs/xlbook --force-reinstall --no-deps
if ($LASTEXITCODE -ne 0) {
    Write-Error "Fehler beim Aktualisieren der xlbook Metadaten."
    exit $LASTEXITCODE
}

Write-Host "`nUpdate erfolgreich abgeschlossen!" -ForegroundColor Green
