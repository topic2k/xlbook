# Skript liegt in build-tools\, arbeitet aber immer relativ zur Projektwurzel.
Set-Location (Split-Path -Parent $PSScriptRoot)

python -m nuitka `
    --mode=standalone `
    --windows-console-mode=disable `
    --product-name=ATLogger-tuf7 `
    --product-version=4.0.0 `
    "--copyright=2009-2026 Torsten Pieper & ALARM-TEC GmbH" `
    --windows-icon-from-ico=src/atl/images/Newsfire.ico `
    --follow-imports `
    --follow-import-to=atl `
    --include-package=atl.devices `
    "--include-data-dir=src/atl/images=atl/images" `
    "--include-data-files=src/atl/devices=atl/devices=**/event_coverage_report.txt" `
    "--include-data-file=src/atl/root.json=atl/root.json" `
    --output-dir=nuitka-out `
    --report=nuitka-out/compilation-report.xml `
    src/ATLogger.py
