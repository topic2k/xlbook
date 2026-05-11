# build_manual_html.ps1
# Converts docs/Benutzerhandbuch.md to docs/Benutzerhandbuch.html using pandoc.
# Run from the project root or from the docs/ directory.

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$InputFile  = Join-Path $ScriptDir "Benutzerhandbuch.md"
$OutputFile = Join-Path $ScriptDir "Benutzerhandbuch.html"
$CssFile    = Join-Path $ScriptDir "manual.css"

if (-not (Get-Command pandoc -ErrorAction SilentlyContinue)) {
    Write-Error "pandoc nicht gefunden. Bitte installieren: https://pandoc.org/installing.html"
    exit 1
}

pandoc `
    --from markdown `
    --to html5 `
    --standalone `
    --embed-resources `
    --metadata title="ATLogger 4 Benutzerhandbuch" `
    --metadata lang="de" `
    --css "$CssFile" `
    --output "$OutputFile" `
    "$InputFile"

if ($LASTEXITCODE -eq 0) {
    Write-Host "HTML-Handbuch erstellt: $OutputFile"
} else {
    Write-Error ("pandoc fehlgeschlagen (Exit-Code " + $LASTEXITCODE + ")")
    exit $LASTEXITCODE
}
