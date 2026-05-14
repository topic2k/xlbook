# Agent-Anweisungen: Wartung/Inspektion und Wartung-Admin

Diese Datei dokumentiert, wie Agents die Wartungs-/Inspektions- und Admin-Erweiterungen reproduzieren, prüfen und bei Folgeänderungen konsistent fortführen sollen. Wenn an diesem Bereich gearbeitet wird, diese Datei immer mitprüfen und bei geänderten Regeln, Datenmodellen, UI-Abläufen oder Tests aktualisieren.

Für eine nutzerorientierte Bedienungsanleitung der Admin-Seite siehe `docs\wartung_admin_anleitung.md`.

## Zielbild

- Die Seite `Wartung/Inspektion` ist eine spezialisierte Variante der Komponenten-Seite.
- Sie steuert aktive Wartungs- oder Inspektionssitzungen für ausgewählte BMZs.
- Während einer Sitzung werden alte Feldwerte als `previous_value` zwischengespeichert, Eingabefelder geleert und der vorherige Wert als Tooltip `voriger Wert: ...` angezeigt.
- Pflichtfelder bekommen links eine Checkbox; geänderte Pflichtfelder werden automatisch abgehakt.
- Komponenten-Zeilen werden farblich nach Wartungsfortschritt markiert. Eingeklappte Knoten erben dabei die höchste Priorität ihrer darunterliegenden Elemente. Die zuvor getestete titellose Statusspalte mit zweigeteiltem Bitmap ist vorerst deaktiviert. Optionale Felder starten nicht abgehakt; sind bei Komponenten ohne Pflichtfelder alle optionalen Felder abgehakt, gilt die Zeile als erledigt und wird pastellgrün. Priorität von niedrig nach hoch:
  - keine Wartungs-/Inspektionsregeln: Hellgrau
  - nur optionale Felder, keine Pflichtfelder: Hellblau
  - vollständig erledigte Pflichtfelder bzw. vollständig abgehakte optionale Felder ohne Pflichtfelder: Pastellgrün
  - teilweise erledigte Pflichtfelder: Pastellgelb
  - keine erledigten Pflichtfelder: Pastellrot
- Eine Sitzung darf erst beendet werden, wenn alle Pflichtfelder im BMZ-Scope abgehakt sind.
- Beim Beenden werden alte Feldwerte in den Verlauf geschrieben und die Wartungswerte als neue Komponentenwerte übernommen.
- Beim Beenden wird aus Sitzung, Komponenten, Checkliste und gekürztem Feldverlauf ein Upload-Payload erzeugt. Solange noch kein Wartungsserver angebunden ist bzw. der PC offline ist, wird dieses Payload lokal in `checklist_upload_queue.db` zwischengespeichert; ein Upload-Button und eine Statuszeilenmeldung zeigen ausstehende Checklisten auch nach Neustart an.
- Die Seite `Wartung Admin` verwaltet je Komponentenart, Feld und Modus die Regel `required`, `optional`, `readonly` oder `hidden` sowie optionale Auto-Abhak-Definitionen.
- Die Seite `Wartung Admin` ist read-only gesperrt, solange eine Wartungs- oder Inspektionssitzung `running` oder `paused` ist; Komponentenauswahl, Grid und Auto-Regel-Button werden deaktiviert und Schreibpfade ignorieren späte Grid-Events.
- Auto-Abhak-Definitionen werden als mehrere Regeln pro Feld/Modus gepflegt: Das Admin-Grid zeigt nur eine Zusammenfassung (`keine`, `1 Regel: ...`, `n Regeln`, `x aktiv / n Regeln`); Details werden über den Dialog `Auto-Abhak-Regeln bearbeiten` gepflegt. Wenn keine Regeln vorhanden sind, bleibt der Dialog leer und zeigt keine vorgefüllte Schein-Regel. Bei `copy_event_value` muss für ein konkretes Device eine `source_column` aus den Device-`COLUMNS` gewählt werden; für `*` ist diese Aktion nicht zulässig.
- Bei aktiver laufender Wartung/Inspektion empfängt `MaintenancePage` zusätzlich `EVT_NEW_ENTRY` und wendet passende Auto-Abhak-Regeln auf Logeinträge an: Treffer werden über Gruppen-/Meldernummer-Aliasse (`mg`/`em`, `gruppe`/`melder`, deutsche Titel) der Komponente zugeordnet. Wenn ein Logeintrag kein Device-Feld enthält (z. B. importierte Logfile-Batches), wird auf das aktuell gesetzte Device der Wartungsseite bzw. des MainFrames zurückgefallen; dadurch können konkrete Device-Regeln wie `Notifier_NF3000` trotzdem greifen. Device-Werte werden vor dem Vergleich normalisiert, sodass Modulpfade wie `atl.devices.Notifier_NF3000` und Kurzschlüssel wie `Notifier_NF3000` als gleiches Device gelten. Device-Rohereignisse werden vor dem Matching über `DEVICE_EVENTS` in den übersetzten Ereignistext erweitert, das Ereignis-Muster wird case-insensitive im Ereignistext gesucht, danach wird der Feldwert gesetzt und der Field-State abgehakt. Zur Fehlersuche schreibt dieser Pfad Debug-Zeilen mit Prefix `[MAINT-AUTO]` nach `stderr` (Entry-Daten, Komponenten-Matching, geprüfte Regeln, Ablehnungsgründe, Treffer).
- Unabhängig vom Wartungsmodus zeigen Komponentenfelder mit Verlauf rechts einen `...`-Button, der maximal 12 ältere Werte tabellarisch anzeigt.

## Relevante Dateien und Klassen

- `src\atl\components\db.py`
  - Konstanten: `MAINTENANCE_MODES`, `MAINTENANCE_REQUIREMENTS`, `MAINTENANCE_AUTO_ACTIONS`, `DEFAULT_MAINTENANCE_RULES`.
  - Tabellen: `component_prop_history`, `maintenance_rules`, `maintenance_auto_rules`, `maintenance_sessions`, `maintenance_field_state`.
  - API für Verlauf: `list_field_history(...)`, `add_field_history(...)`.
  - API für Regeln: `list_maintenance_rules(...)`, `get_maintenance_rule(...)`, `set_maintenance_rule(...)`.
  - API für mehrere Auto-Abhak-Regeln: `list_maintenance_auto_rules(...)`, `set_maintenance_auto_rules(...)`.
  - API für Sitzungen: `start_maintenance_session(...)`, `find_maintenance_session(...)`, `set_maintenance_session_status(...)`, `can_finish_maintenance_session(...)`, `finish_maintenance_session(...)`, `build_maintenance_checklist_payload(...)`.
  - API für Feldzustände und Fortschritt: `get_maintenance_field_state(...)`, `set_maintenance_field_state(...)`, `maintenance_component_progress(...)`, `list_unchecked_detectors(...)`.
- `src\atl\components\maintenance_sync.py`
  - `MaintenanceSyncStore`: lokale SQLite-Queue `checklist_upload_queue` für offline fertige Checklisten. Wenn der letzte Eintrag gesendet wurde, wird die Tabelle gelöscht.
  - `MaintenanceSyncClient`: Platzhalter für die spätere Server-API; aktuell standardmäßig offline und nur als Integrationspunkt gedacht.
- `src\atl\gui\componentspage.py`
  - `ComponentsPage`: Basisseite mit Tree, Formular, dreispaltigen Feldzeilen, Verlauf-Button und Komponentenbearbeitung.
  - `MaintenancePage`: Wartungs-/Inspektionsseite; erbt von `ComponentsPage` und erweitert sie um Sitzungssteuerung, BMZ-Scope, Pflichtfeld-Checkboxen, Tooltips, Fortschrittsfarben und ungeprüfte Melder.
  - `MaintenanceAdminPage`: Grid zur Pflege der Wartungs-/Inspektionsregeln; die Dropdown-Schaltfläche der Spalte `Regel` wird beim Aktivieren der Zelle sofort sichtbar.
- `src\atl\gui\mainbook.py`
  - Bindet die Notebook-Seiten `Wartung/Inspektion` und `Wartung Admin` ein.
- `src\atl\gui\mainframe.py`
  - Leitet vorbereitete `NewEntryEvent`-Objekte parallel zur Ereignisliste an `MaintenancePage` weiter, damit laufende Wartungen/Inspektionen Auto-Regeln in Echtzeit anwenden können.
- `src\atl\components\init_sample_db.py` und `init_sample_database(...)`
  - Bei Beispieldaten prüfen, ob neue Komponentenfelder oder Default-Regeln sinnvoll vorbelegt werden müssen.
- `tests\components\test_componentspage_navigation.py`
  - Enthält relevante Tests für Navigation, Komponentenformular, Verlauf, Wartungsstatus und Admin-Regeln.
- `tests\test_diagnostics.py`
  - Mitprüfen, wenn neue Seiten, Klassen oder Imports Diagnose-/Importlogik betreffen.

## Reproduktionsschritte für die Implementierung

1. Datenmodell erweitern
   - `component_prop_history` für Verlaufsdaten anlegen: `component_id`, `key`, `changed_at`, `value`, `source`.
   - `maintenance_rules` mit eindeutigem Schlüssel `(kind, key, mode)` anlegen.
   - `maintenance_auto_rules` für mehrere Auto-Abhak-Regeln je `(kind, key, mode)` anlegen: `device`, `event_pattern`, `action`, `source_column`, `enabled`, `position`.
   - `maintenance_sessions` mit `mode`, `status`, kommagetrennten `bmz_ids` und Zeitstempeln anlegen.
   - `maintenance_field_state` mit `previous_value`, `current_value`, `checked` und `updated_at` je Sitzung/Komponente/Feld anlegen.
   - Fehlende Standardregeln über `_seed_default_maintenance_rules()` per `INSERT OR IGNORE` einspielen, damit bestehende DBs migrierbar bleiben.
   - Alte Einzelwerte `maintenance_rules.auto_device` / `maintenance_rules.auto_event` über `_migrate_legacy_maintenance_auto_rules()` per `INSERT OR IGNORE` in `maintenance_auto_rules` übernehmen; die alten Spalten bleiben vorerst kompatibel les-/schreibbar.

2. DB-API implementieren
   - Regelwerte strikt validieren: Modus nur `wartung` oder `inspektion`; Requirement nur `required`, `optional`, `readonly` oder `hidden`.
   - Auto-Abhak-Regeln über `set_maintenance_auto_rules(...)` als vollständige Liste ersetzen; leere Device-/Pattern-Zeilen ignorieren, unbekannte Aktionen auf `set_today` zurückfallen lassen. `copy_event_value` nur speichern, wenn `device != '*'` und `source_column` gesetzt ist; sonst auf `set_today` ohne `source_column` normalisieren.
   - Beim Start einer Sitzung alle betroffenen Komponenten im BMZ-Scope ermitteln und für Felder mit Regel einen State mit altem Wert erzeugen; `hidden`-Felder dabei überspringen, damit vorhandene Werte unverändert bleiben. `required`- und `optional`-Felder starten mit `checked=False`; optionale Felder werden erst durch manuelle Änderung/Auto-Regel als erledigt markiert.
   - `maintenance_component_progress(...)` muss Pflichtfelder zählen, abgehakte Pflichtfelder zählen und erkennen, ob überhaupt Regeln existieren.
   - `can_finish_maintenance_session(...)` darf nur `True` liefern, wenn alle Pflichtfelder im Scope abgehakt sind.
   - `finish_maintenance_session(...)` muss alte Werte in `component_prop_history` sichern, neue Werte in `component_props` übernehmen und die Sitzung als `finished` markieren.
   - `list_unchecked_detectors(...)` muss Melder mit noch offenen Pflichtfeldern liefern, damit die Wartungsseite die Liste aktualisieren kann.

3. Komponentenformular anpassen
   - Feldzeilen als `wx.FlexGridSizer` mit drei Spalten aufbauen:
     1. Prefix-Spalte für Pflichtfeld-Checkboxen oder leeren Platzhalter.
     2. eigentliche Feldsteuerung mit maximaler Breite.
     3. Verlauf-Button oder leerer Platzhalter.
   - Verlauf-Buttons nur anzeigen, wenn `list_field_history(...)` Daten liefert.
   - Verlaufspopup auf maximal 12 Einträge begrenzen und Datum/Wert tabellarisch darstellen.
   - Diese Basislogik in `ComponentsPage` halten, damit sie unabhängig vom Wartungsmodus verfügbar ist.

4. Wartungsseite aus `ComponentsPage` ableiten
   - Oben ein Login-Panel für den späteren Techniker-Serverlogin sowie eine Button-/Steuerungszeile mit Start/Stop, Fortsetzen und Beenden sowie Modus- und BMZ-Auswahl einfügen.
   - Vorhandene laufende oder pausierte Sitzung beim Öffnen mit `find_maintenance_session(...)` wiederherstellen.
   - Bei aktiver Sitzung Felder mit State leeren und Tooltip `voriger Wert: ...` setzen.
   - `readonly`-Felder deaktivieren; `optional`-Felder editierbar lassen; `required`-Felder zusätzlich mit Checkbox versehen; `hidden`-Felder vollständig aus dem Formular entfernen.
   - Änderungen an Pflichtfeldern müssen `set_maintenance_field_state(..., checked=True)` auslösen.
   - Manuelle Checkbox-Änderungen müssen ebenfalls den Field-State aktualisieren.
   - Tree-Zeilen über `maintenance_component_progress(...)` und optionalen Field-State einfärben und nach Änderungen aktualisieren. Bei eingeklappten Knoten muss `_maintenance_item_status(...)` die höchste Statuspriorität aller darunterliegenden Elemente übernehmen; beim Aufklappen zeigt der Knoten wieder seinen eigenen Status. Die vordere Statusspalte mit zweifarbigem Bitmap bleibt vorerst deaktiviert.
   - Die Liste der ungeprüften Melder über `list_unchecked_detectors(...)` nach Start, Änderung und Abschluss aktualisieren.
   - `EVT_NEW_ENTRY` in `MaintenancePage` binden und nur bei `status == 'running'` verarbeiten. Logeinträge können einzeln oder als Liste eintreffen; nur Dictionaries auswerten.
   - Auto-Regeln gegen aktive Komponenten im BMZ-Scope anwenden: Device `*` oder passendes Device akzeptieren; fehlt im Entry das Device, muss auf das aktuell aktive Device zurückgegriffen werden. Device-Vergleiche müssen Modulpfade (`atl.devices.<Device>`) und Kurzschlüssel (`<Device>`) gleich behandeln. `event_pattern` `*` als Wildcard akzeptieren oder case-insensitive im Ereignistext suchen; bei konkretem Device muss der Ereignistext zusätzlich über `atl.devices.<Device>.DEVICE_EVENTS` übersetzt werden, damit Regeln wie `FEUER` auch Rohereignisse wie `* FEUERALARM *` treffen. Komponenten über Gruppen-/Meldernummern matchen und dann `set_prop(...)` sowie `set_maintenance_field_state(..., checked=True)` ausführen. `copy_event_value` muss die Quellspalte robust gegen Groß-/Kleinschreibung finden. Nach Treffern Tree-Farben, Formular und ungeprüfte-Melder-Liste aktualisieren. Für Debugging bei Kundenproblemen den `stderr`-Output mit Prefix `[MAINT-AUTO]` prüfen; dort stehen u. a. Session-Status, analysierter Ereignistext, passende Komponenten, jede Auto-Regel und der jeweilige Ablehnungsgrund.
   - Nach erfolgreichem Abschluss `_queue_or_upload_finished_checklist(...)` ausführen: Bei späterer Online-Verbindung direkt senden, sonst über `MaintenanceSyncStore.enqueue(...)` lokal speichern und `_update_sync_pending_ui()` aufrufen.
   - Pending-Upload-Anzeige muss aus der lokalen Queue berechnet werden, damit Button und Statuszeilentext `Checkliste(n) bereit zum Senden.` einen Neustart überstehen.

4a. Server-Zielbild vorbereiten
   - Empfohlenes Auth-Verfahren: HTTPS-only REST-API mit kurzlebigem Bearer Access Token (z. B. 15 Minuten) und Refresh Token, serverseitiger Rollenprüfung (`technician`, später `admin`) sowie optionaler Gerätebindung. Passwörter nie lokal speichern; offline Uploads bleiben bis zum nächsten Login lokal in der Queue.
   - Empfohlenes Datenformat: versioniertes JSON (`schema_version`) mit getrennten Objekten für `technician`, `customer`, `site`, `session`, `components`, `checklist`, `history`. IDs sollten serverseitige IDs und lokale Fallback-IDs unterstützen.
   - Die Checkliste wird mittelfristig serverseitig gepflegt. Die lokale `Wartung Admin`-Seite bleibt bis zur Server-Integration Entwicklungs-/Fallback-Werkzeug und darf später nicht mehr die führende Quelle für produktive Checklisten sein.

5. Wartung-Admin-Seite einbinden
   - `MaintenanceAdminPage` als Regelpflege bauen: Komponentenart auswählen, Felder/Modi im Grid anzeigen, Requirement-Änderungen sofort mit `set_maintenance_rule(...)` speichern.
   - Vor jedem Schreibpfad `_refresh_admin_lock_state()` prüfen: Bei aktiver/pausierter Wartungs- oder Inspektionssitzung bleibt die Seite gesperrt und es darf kein `set_maintenance_rule(...)` oder `set_maintenance_auto_rules(...)` ausgeführt werden.
   - Auto-Abhak-Regeln nicht direkt als Einzel-Textspalten im Grid bearbeiten. Das Grid zeigt eine Zusammenfassung; der Button `Auto-Regeln bearbeiten...` oder Doppelklick auf die Zusammenfassung öffnet `_MaintenanceAutoRulesDialog`.
   - In der Spalte `Regel` muss der `GridCellChoiceEditor` bereits beim ersten Zellklick bzw. Aktivieren der Zelle geöffnet werden (`EVT_GRID_CELL_LEFT_CLICK` / `EVT_GRID_SELECT_CELL` + `EnableCellEditControl(True)`), damit der Dropdown-Button ohne zweiten Aktivierungsklick sichtbar ist.
   - `_MaintenanceAutoRulesDialog` pflegt mehrere Zeilen mit `Aktiv`, `Device`, `Ereignis-Muster`, `Aktion` und `Wert-Spalte`. Devices können aus bekannten ATLogger-Devices gewählt oder als Freitext eingetragen werden; `*` steht als generischer Fallback.
   - Für konkrete Devices kann über `Ereignisse wählen...` oder Doppelklick in die Spalte `Ereignis-Muster` ein Mehrfachauswahl-Dialog geöffnet werden. Die Liste kommt aus den übersetzten Ereignistexten (`DEVICE_EVENTS`-Werte) des jeweiligen Device-Pakets, nicht aus den originalen Rohtext-Keys; mehrere ausgewählte Ereignisse werden als mehrere Auto-Regel-Zeilen mit demselben Device übernommen.
   - Unterstützte Aktionen aus `MAINTENANCE_AUTO_ACTIONS`: `check` (nur abhaken), `set_today` (Datum setzen + abhaken), `copy_event_value` (Ereigniswert übernehmen + abhaken). `copy_event_value` darf im Dialog nicht für Device `*` angeboten werden; bei konkretem Device muss eine `Wert-Spalte` aus `atl.devices.<Device>.COLUMNS` gewählt werden. Konkrete Ereignisverarbeitung kann später pro Device ergänzt werden.
   - Neue Regelspalten oder neue Requirements immer gleichzeitig in DB-Konstanten, Admin-Grid, Tests und dieser Datei dokumentieren.

6. Notebook-Integration
   - In `mainbook.py` die Seiten `Wartung/Inspektion` und `Wartung Admin` importieren und zum Notebook hinzufügen.
   - In `mainframe.py` neue vorbereitete Logeinträge zusätzlich an `FindWindowByName('MaintenancePage')` queuen; dabei immer ein eigenes `NewEntryEvent` für die Wartungsseite erzeugen und nicht dasselbe Event-Objekt mehrfach queuen.
   - Bei neuen Seiten Tests/Diagnose anpassen, damit fehlende Imports oder Page-Konstruktoren auffallen.

## Tests und Verifikation

- Für Änderungen an diesem Bereich reguläre `pytest`-Tests unter `tests\components\` anlegen oder erweitern; keine Inline-`python -c`-Smoke-Tests verwenden.
- Mindestprüfung bei Codeänderungen:
  - `$env:PYTHONPATH='src'; pytest tests/components -q`
  - `$env:PYTHONPATH='src'; pytest tests/test_diagnostics.py -q`
- Zusätzlich IDE-Lint für geänderte Python-Dateien ausführen, insbesondere:
  - `src\atl\components\db.py`
  - `src\atl\gui\componentspage.py`
  - `src\atl\gui\mainbook.py`
- Bei reinen Dokumentationsänderungen sind Build und Tests nicht erforderlich; Inhalt gegen aktuelle Symbolnamen und Dateipfade prüfen.

## Pflegehinweis für zukünftige Agents

- Wenn an Wartung, Inspektion, Feldverlauf, Pflichtfeldlogik, Auto-Abhaken oder Wartung-Admin gearbeitet wird, diese Datei im selben Arbeitsschritt aktualisieren.
- Änderungen an Datenbanktabellen oder DB-APIs immer mit Migrations-/Bestandsdaten-Verhalten beschreiben.
- Änderungen an Statusfarben, Abschlussbedingungen, BMZ-Scope oder ungeprüfte-Melder-Liste immer im Zielbild und in den Reproduktionsschritten nachziehen.
- Änderungen an Tests immer im Abschnitt `Tests und Verifikation` ergänzen, wenn sich die relevante Testauswahl ändert.