# Skript zum Aktualisieren von xlbook und Synchronisieren der uv-Umgebung

# Skript liegt in build-tools\, arbeitet aber immer relativ zur Projektwurzel.
Set-Location (Split-Path -Parent $PSScriptRoot)

Write-Host "--- Aktualisiere xlbook ---" -ForegroundColor Cyan
if (-not (Test-Path "libs/xlbook")) {
    Write-Error "Verzeichnis libs/xlbook wurde nicht gefunden."
    exit 1
}

# --- Check 1: Zweig muss ausgecheckt sein (kein Detached-HEAD) ---
# Submodule stehen oft im Detached-HEAD-Zustand; dann wuerde 'git pull' keinen
# Zweig aktualisieren. Wir pruefen den aktuellen Zweig und checken bei Bedarf
# 'master' aus.
Write-Host "`n--- Pruefe ausgecheckten Zweig in libs/xlbook ---" -ForegroundColor Cyan
$currentBranch = (git -C libs/xlbook branch --show-current).Trim()
if ([string]::IsNullOrWhiteSpace($currentBranch)) {
    Write-Warning "libs/xlbook befindet sich im Detached-HEAD-Zustand (kein Zweig ausgecheckt)."
    Write-Host "Checke 'master' aus ..." -ForegroundColor Yellow
    git -C libs/xlbook checkout master
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Konnte den Zweig 'master' in libs/xlbook nicht auschecken."
        exit $LASTEXITCODE
    }
    $currentBranch = (git -C libs/xlbook branch --show-current).Trim()
}
Write-Host "Aktueller Zweig in libs/xlbook: $currentBranch" -ForegroundColor Green

# --- Check 2: Lokale Aenderungen im Submodul ---
# Hast du selbst in libs/xlbook etwas geaendert (unstaged/staged), kann 'git pull'
# einen Merge/Rebase ausloesen oder mit Konflikten stoppen. Wir brechen daher ab.
Write-Host "`n--- Pruefe auf lokale Aenderungen in libs/xlbook ---" -ForegroundColor Cyan
$dirty = (git -C libs/xlbook status --porcelain)
if (-not [string]::IsNullOrWhiteSpace($dirty)) {
    Write-Warning "libs/xlbook enthaelt lokale (nicht committete) Aenderungen:"
    Write-Host $dirty -ForegroundColor Yellow
    Write-Error "Abbruch: Bitte committe, stashe oder verwerfe die lokalen Aenderungen in libs/xlbook und starte das Skript erneut."
    exit 1
}
Write-Host "Keine lokalen Aenderungen in libs/xlbook gefunden." -ForegroundColor Green

# --- Aktualisiere xlbook (Remote-Aenderungen holen und mergen) ---
Write-Host "`n--- Hole Remote-Aenderungen (git pull) ---" -ForegroundColor Cyan
git -C libs/xlbook pull
if ($LASTEXITCODE -ne 0) {
    Write-Error "Fehler beim Aktualisieren von xlbook (git pull fehlgeschlagen)."
    exit $LASTEXITCODE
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

# --- Referenziere den neuen Submodul-Stand im Hauptprojekt ---
# 'git pull' bewegt libs/xlbook auf einen neuen Commit. Damit das Hauptprojekt
# diesen neuen Stand referenziert, wird der Submodul-Zeiger im Hauptrepo
# committet (nur, wenn er sich tatsaechlich geaendert hat).
Write-Host "`n--- Referenziere neuen xlbook-Stand im Hauptprojekt ---" -ForegroundColor Cyan
$submoduleChange = (git status --porcelain -- libs/xlbook)
if (-not [string]::IsNullOrWhiteSpace($submoduleChange)) {
    $newRef = (git -C libs/xlbook rev-parse --short HEAD).Trim()
    git add libs/xlbook
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Fehler beim Stagen des Submodul-Zeigers (git add libs/xlbook)."
        exit $LASTEXITCODE
    }
    git commit -m "xlbook aktualisiert auf $newRef"
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Fehler beim Committen des Submodul-Zeigers (git commit)."
        exit $LASTEXITCODE
    }
    Write-Host "Submodul-Zeiger im Hauptprojekt auf $newRef committet." -ForegroundColor Green
} else {
    Write-Host "Kein neuer Submodul-Stand zu committen (bereits aktuell)." -ForegroundColor Green
}

Write-Host "`nUpdate erfolgreich abgeschlossen!" -ForegroundColor Green
