# ATLogger: Release- und Update-Handbuch

Dieses Handbuch beschreibt den vollständigen Prozess von der Erstellung einer neuen Version (Release) bis hin zur Bereitstellung und Wartung der automatischen Update-Funktionalität.

---

## 1. Übersicht
Der Workflow besteht aus zwei Hauptkomponenten:
1.  **Release-Prozess:** Erhöhen der Versionsnummer, Paketierung (PyInstaller/Nuitka), Erstellung des Installers (Inno Setup) und Vorbereitung des Update-Pakets.
2.  **Update-Infrastruktur (tufup):** Sicherung der Updates mittels *The Update Framework* (TUF), Erstellung von differentiellen Patches und Upload auf den Webserver.

---

## 2. Voraussetzungen

### Software & Tools
-   **Python & uv:** Installiert und im PATH.
-   **Inno Setup 6:** Standardpfad: `C:\Program Files (x86)\Inno Setup 6\iscc.exe`.
-   **Abhängigkeiten:** Alle Entwicklungs-Tools müssen installiert sein:
    ```bash
    uv sync --extra dev
    ```

### Repository-Struktur (Lokal)
Für die Updates existieren **zwei** separate Verzeichnisse (außerhalb des Codes) existieren — eines pro Release-Kanal:

| Kanal  | Lokales Verzeichnis              | Server-Pfad                        |
|--------|----------------------------------|------------------------------------|
| Stable | `../ATLogger4-upd-repo`          | `/html/atlogger/upd-repo/`         |
| Beta   | `../ATLogger4-upd-repo-beta`     | `/html/atlogger/upd-repo-beta/`    |

**Warum außerhalb?**
-   **Sicherheit:** Das Verzeichnis enthält den `keystore/` mit Ihren privaten Schlüsseln. Diese dürfen **niemals** in das Git-Repository des Quellcodes gelangen.
-   **Vermeidung von Datenmüll:** Das Update-Repository enthält große Binärdateien (ZIP-Pakete, Patches). Diese würden Ihr Quellcode-Git unnötig aufblähen.
-   **Logische Trennung:** Der Quellcode ist das Produkt, das Repository ist die Infrastruktur für die Verteilung.

Struktur jedes Repo-Verzeichnisses:
-   `keystore/`: Private Schlüssel (GEHEIM!).
-   `repository/`: Öffentliche Metadaten (`metadata/`) und Update-Pakete (`targets/`).

---

## 3. Einmalige Einrichtung (Initialisierung)

Bevor das erste Update verteilt werden kann, muss das TUF-Repository initialisiert werden. Dieser Schritt muss **für jeden Kanal separat** durchgeführt werden.

### Stable-Kanal

1.  **Repository initialisieren:**
    ```bash
    uv run tufup init
    ```
    Geben Sie die Pfade für `repo_dir` (z. B. `../ATLogger4-upd-repo/repository`) und `keys_dir` (z. B. `../ATLogger4-upd-repo/keystore`) an. Legen Sie fest, ob Schlüssel verschlüsselt werden sollen.

2.  **Root-Metadaten integrieren:**
    Kopieren Sie die generierte `repository/metadata/root.json` nach `src/atl/root.json`. Dies ist der "Vertrauensanker" für die App.

### Beta-Kanal

1.  **Beta-Repository initialisieren:**
    ```bash
    uv run tufup init
    ```
    Verwenden Sie diesmal die Beta-Pfade: `repo_dir` → `../ATLogger4-upd-repo-beta/repository`, `keys_dir` → `../ATLogger4-upd-repo-beta/keystore`.
    
    *Hinweis:* Beide Kanäle können denselben Schlüssel verwenden (gleicher `keystore`), oder Sie erstellen separate Schlüssel für mehr Isolation.

2.  **Root-Metadaten integrieren (optional):**
    Wenn Sie separate Schlüssel für den Beta-Kanal verwenden, kopieren Sie die generierte `root.json` nach `src/atl/root-beta.json`. Ohne diese Datei verwendet die App automatisch `root.json` als Fallback (empfohlen, wenn beide Kanäle denselben Schlüssel nutzen).

---

## 4. Der Release-Prozess

Sie haben die Wahl zwischen einer komfortablen grafischen Oberfläche oder der Automatisierung per Kommandozeile.

### Methode A: Grafische Oberfläche (Empfohlen)
Starten Sie das Release-Tool (die Build-/Release-Skripte liegen in `build-tools/`):
```bash
uv run python build-tools/release_gui.py
```
**Funktionen:**
-   Auswahl des Version-Bumps (patch, minor, major) mit Live-Vorschau.
-   **Kanal-Auswahl (Stable/Beta):** Schaltet automatisch Keystore-Pfad und FTP-Pfad auf den jeweiligen Kanal um.
-   Checkbox für `tufup`-Integration (fügt die Version zum Repo hinzu).
-   Checkbox für "Git Tag erstellen" (erzeugt automatisch ein `vX.Y.Z` Tag im Git).
-   Checkbox für "Changelog aus Git-Commits generieren" (extrahiert Commits seit dem letzten Tag).
-   Checkbox für FTP-Upload (lädt geänderte Dateien und `changelog.json` hoch).
-   Checkbox für "Vorhandene Version überschreiben" (verhindert Abfragen bei Re-Releases).
-   Eingabefeld für FTP-Passwort und Keystore-Passwort.
-   Echtzeit-Log des Build-Prozesses.

### Methode B: Kommandozeile
Das Skript `build-tools/release.py` führt alle Schritte nacheinander aus:
```bash
# Standard: Patch-Version erhöhen & Programm bauen (Stable)
uv run python build-tools/release.py

# Version erhöhen, TUF-Update erstellen und hochladen (Stable)
uv run python build-tools/release.py --tufup --upload

# Minor-Version (4.0.x -> 4.1.0) ohne Upload (Stable)
uv run python build-tools/release.py minor --tufup

# Beta-Release: Patch-Version erhöhen, TUF-Update erstellen und hochladen
uv run python build-tools/release.py --channel beta --tufup --upload
```
**Wichtige Parameter:**
-   `--channel stable|beta`: Release-Kanal (Standard: `stable`). Setzt automatisch den passenden Keystore-Pfad (`../ATLogger4-upd-repo-beta/keystore`) und FTP-Pfad (`/html/atlogger/upd-repo-beta/`).
-   `--tufup`: Integriert das Build-Ergebnis in das Update-Repository.
-   `--upload`: Startet den FTP-Upload (fragt nach Passwort).
-   `--git-tag`: Erstellt einen Git-Tag für die neue Version.
-   `--changelog`: Generiert/aktualisiert die `changelog.json` basierend auf Git-Commits.
-   `--overwrite`: Überschreibt eine bereits existierende Version im `tufup`-Repository.
-   `--dry-run`: Zeigt nur die neue Version an, ohne Dateien zu ändern.

### xlbook-Änderungen im Changelog
Das `xlbook`-Submodul (`libs/xlbook`) wird über `build-tools/update_xlbook.ps1` aktualisiert; dabei entstehen im ATLogger-Repo automatische Commits der Form `xlbook aktualisiert auf <hash>`. Diese Submodul-Zeiger-Commits sind für Endnutzer nicht aussagekräftig und werden bei der Changelog-Erstellung **nicht** in die ATLogger-Änderungsliste übernommen.

Stattdessen ermittelt `release.py` bei jedem Release, ob sich der `libs/xlbook`-Zeiger seit dem letzten Tag geändert hat. Ist das der Fall, werden die **echten** xlbook-Commit-Betreffs (ohne Merge-Commits) als eigener Abschnitt an die Versions-Einträge angehängt, eingeleitet durch die Kopfzeile `xlbook-Änderungen:`. Die Datenstruktur bleibt dabei eine flache Liste von Strings pro Version (kompatibel zu App-Dialogen und `www/*/index.html`).

Zum nachträglichen Umstellen bereits vorhandener Changelog-Einträge dient `build-tools/backfill_xlbook_changelog.py` (verarbeitet die drei jüngsten Versionen; idempotent):
```bash
uv run python build-tools/backfill_xlbook_changelog.py --dry-run   # nur anzeigen
uv run python build-tools/backfill_xlbook_changelog.py             # anwenden
```

---

## 5. Update-Mechanismus in der App

### Ablauf beim Benutzer
1.  **Prüfung:** Die App prüft beim Start (oder manuell über `Hilfe -> Auf Updates prüfen`).
2.  **Changelog:** Bei einem gefundenen Update wird die `changelog.json` vom Server geladen und die relevanten Änderungen im Update-Dialog angezeigt.
3.  **Download:** Ein `wx.ProgressDialog` zeigt den Fortschritt.
4.  **Installation:**
    -   Auf Windows erkennt die App, ob Admin-Rechte nötig sind (z. B. in `C:\Program Files`). Falls ja, erscheint ein UAC-Dialog.
    -   Die App beendet sich, wartet 3 Sekunden und ersetzt die Dateien via `robocopy`.
    -   **Automatischer Neustart:** Nach dem Update startet ATLogger automatisch neu.

---

## 6. Wartung des Update-Repositories

### Ablaufdaten erneuern (tufup sign)
TUF-Metadaten laufen ab (z. B. `timestamp.json` nach 30 Tagen). Zur Verlängerung:
```bash
# Stable-Kanal
cd ../ATLogger4-upd-repo
uv run --project ../ATLogger4 tufup sign timestamp keystore -e 30

# Beta-Kanal
cd ../ATLogger4-upd-repo-beta
uv run --project ../ATLogger4 tufup sign timestamp keystore -e 30
```

### Passwort-Management
Falls die Passwortabfrage nervt, können Schlüssel dauerhaft entschlüsselt werden (Sicherheitsrisiko beachten!):
```bash
uv run python decrypt_tuf_keys.py
```

Um Schlüssel wieder zu verschlüsseln:
```bash
uv run python encrypt_tuf_keys.py
```

### Updates entfernen
```bash
# Stable-Kanal
uv run --project ../ATLogger4 tufup targets remove-latest keystore

# Beta-Kanal (im Beta-Repo-Verzeichnis)
cd ../ATLogger4-upd-repo-beta
uv run --project ../ATLogger4 tufup targets remove-latest keystore
```

---

## 7. Server-Konfiguration & Troubleshooting

### FTP-Upload
`build-tools/release.py` optimiert den Upload: Es werden nur Dateien hochgeladen, deren Größe sich geändert hat (außer JSON-Metadaten, diese werden immer aktualisiert).
Zusätzlich wird die Inno Setup Datei (`*-Setup.exe`) automatisch in den Ordner `/v4/` hochgeladen, sofern die Option `--upload` aktiv ist.

### Webserver (.htaccess)
Falls der Client keine Updates findet (403 Forbidden auf Verzeichnisebene ist normal!), stellen Sie sicher, dass der Zugriff auf die Dateien erlaubt ist. Die `.htaccess` muss in **beiden** Repo-Verzeichnissen (`upd-repo/` und `upd-repo-beta/`) vorhanden sein:
```apache
Options -Indexes
<FilesMatch "\.(json|zip|patch)$">
    Require all granted
</FilesMatch>
AddType application/json .json
AddType application/zip .zip
```

### Fehlerdiagnose
Starten Sie die App mit `--debug`, um die **Entwicklertools** (Zauberstab-Icon in der Toolbar) freizuschalten. Dort finden Sie einen detaillierten Verbindungstest.

Prüfen Sie bei Problemen die Datei `ATLogger.log` (erreichbar über `Einstellungen -> Debug & Entwicklung`).

---

### Dateilisting im Archiv (/upd/)
Wenn der Server kein Directory-Listing für den Archiv-Ordner erlaubt (z. B. weil eine `index.html` vorhanden ist), kann die `index.html` auf alternative Quellen zurückgreifen.
Im Ordner `www/upd/` befinden sich zwei Hilfsskripte:
-   `list.php` (für Server mit PHP-Unterstützung)
-   `list.py` (für Server mit Python/CGI-Unterstützung)

Kopieren Sie eines dieser Skripte in das Verzeichnis `/upd/` auf Ihrem Server. Die `index.html` erkennt das Skript automatisch und nutzt es, um die Liste der verfügbaren Setup-Dateien abzurufen, selbst wenn das Standard-Listing deaktiviert ist.

---

## 8. Suchmaschinen & Datenschutz

Um zu verhindern, dass die Download-Seite (`index.html`) und das Update-Repository (`upd-repo/`) von Suchmaschinen (Google, Bing etc.) erfasst werden, wurden folgende Maßnahmen getroffen:

1.  **Meta-Tag (index.html):** In der `index.html` ist ein `<meta name="robots" content="noindex, nofollow">` Tag enthalten. Dies weist Crawler an, die Seite nicht in ihren Index aufzunehmen.
2.  **robots.txt:** Eine Datei `robots.txt` im Root-Verzeichnis Ihres Webservers sollte den Zugriff auf sensible Verzeichnisse verbieten:
    ```text
    User-agent: *
    Disallow: /v4/
    Disallow: /upd-repo/
    Disallow: /upd-repo-beta/
    ```
    *Hinweis:* Kopieren Sie die `robots.txt` in das Hauptverzeichnis Ihrer Domain (z. B. `atlogger.de/robots.txt`), damit sie global wirkt.
3.  **Verzeichnis-Listing:** Stellen Sie über die `.htaccess` (siehe Punkt 7) sicher, dass `Options -Indexes` aktiv ist. Dadurch können Suchmaschinen die Dateilisten nicht einfach "scannen".

---

## 9. Drittanbieter-Lizenzen

### DejaVu Fonts
ATLogger verwendet die Schriftarten **DejaVu Sans** (`DejaVuSans.ttf`, `DejaVuSans-Bold.ttf`) für den PDF-Export.

- **Projektseite:** https://dejavu-fonts.github.io/
- **Lizenz:** DejaVu Fonts License (basierend auf der Bitstream Vera Fonts License)
- **Nutzung:** Kostenlos, auch kommerziell; Weitergabe in Produkten und eingebettet in PDFs/Executables erlaubt; keine Copyleft-Pflicht.
- **Anforderung:** Dieser Copyright-Hinweis muss bei Weitergabe der Fonts erhalten bleiben.

```
Fonts are (c) Bitstream (see below). DejaVu changes are in public domain.
Glyphs imported from Arev fonts are (c) Tavmjong Bah (see below).

Bitstream Vera Fonts Copyright
Copyright (c) 2003 by Bitstream, Inc. All Rights Reserved.

Arev Fonts Copyright
Copyright (c) 2006 by Tavmjong Bah. All Rights Reserved.

Permission is hereby granted, free of charge, to any person obtaining
a copy of the fonts accompanying this license ("Fonts") and associated
documentation files (the "Font Software"), to reproduce and distribute
the Font Software, including without limitation the rights to use, copy,
merge, publish, distribute, and/or sell copies of the Font Software.

The above copyright notice and this permission notice shall be included
in all copies or substantial portions of the Font Software.

THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.
```
