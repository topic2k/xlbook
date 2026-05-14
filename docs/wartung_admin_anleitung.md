# Anleitung: Wartung Admin

Diese Anleitung beschreibt die Seite `Wartung Admin` in ATLogger 4. Die Seite dient dazu, festzulegen, welche Komponentenfelder bei einer Wartung oder Inspektion bearbeitet werden muessen und welche Felder durch Ereignisse automatisch abgehakt werden koennen.

## Zweck der Admin-Seite

Auf der Seite `Wartung Admin` werden Regeln fuer die Seite `Wartung/Inspektion` gepflegt. Die Regeln gelten immer fuer die Kombination aus:

- Komponentenart, z. B. `BMZ`, `Melder`, `Modul`, `Netzteil`
- Feld, z. B. `Zuletzt geprueft`, `Meldertext`, `Typ`
- Modus, also `wartung` oder `inspektion`

Die Pflege der Regeln beeinflusst, wie die Felder waehrend einer aktiven Wartungs- oder Inspektionssitzung angezeigt und bewertet werden.

Solange eine Wartungs- oder Inspektionssitzung aktiv oder pausiert ist, ist die Admin-Seite gesperrt. Das verhindert Regeländerungen während einer laufenden Sitzung und vermeidet Datenbankkonflikte.

## Aufbau der Seite

Oben befindet sich die Auswahl `Komponente`. Damit wird festgelegt, fuer welche Komponentenart die Regeln angezeigt werden. Rechts oben befindet sich der Button `Auto-Regeln bearbeiten...`.

Darunter steht eine Tabelle mit diesen Spalten:

| Spalte | Bedeutung |
|---|---|
| `Feld` | Technischer Feldname der Komponente. |
| `Modus` | `wartung` oder `inspektion`. Jedes Feld hat je Modus eine eigene Regel. |
| `Regel` | Verhalten des Feldes im Wartungs-/Inspektionsmodus. |
| `Auto-Regeln` | Zusammenfassung der hinterlegten Auto-Abhak-Regeln. |
| `Label` | Anzeigename des Feldes. |

Nur die Spalte `Regel` wird direkt in der Tabelle bearbeitet. Die Auto-Regeln werden ueber einen separaten Dialog gepflegt. Bei aktiver oder pausierter Wartungs-/Inspektionssitzung sind Tabelle, Komponentenauswahl und Auto-Regel-Button deaktiviert.

## Regelarten

In der Spalte `Regel` sind vier Werte vorgesehen:

| Wert | Bedeutung in `Wartung/Inspektion` |
|---|---|
| `required` | Pflichtfeld. Das Feld bekommt eine Checkbox. Die Wartung/Inspektion kann erst beendet werden, wenn alle Pflichtfelder im gewaehlten BMZ-Bereich abgehakt sind. |
| `optional` | Optionales Feld. Das Feld darf bearbeitet werden, ist aber nicht abschlussrelevant. |
| `readonly` | Nicht bearbeitbares Feld. Das Feld wird im Wartungs-/Inspektionsmodus gesperrt. |
| `hidden` | Ausgeblendetes Feld. Das Feld wird im Wartungs-/Inspektionsmodus komplett ausgeblendet und nicht als Sitzungsfeld angelegt. |

Aenderungen in der Spalte `Regel` werden direkt gespeichert.

## Auto-Regeln bearbeiten

Auto-Regeln legen fest, durch welche Ereignisse ein Feld automatisch abgehakt oder befuellt werden kann.

So wird der Dialog geoeffnet:

1. In der Tabelle die gewuenschte Zeile auswaehlen.
2. Auf `Auto-Regeln bearbeiten...` klicken.
3. Alternativ: In der Spalte `Auto-Regeln` doppelklicken.

Der Dialog `Auto-Abhak-Regeln bearbeiten` zeigt oben die aktuelle Kombination aus Komponentenart, Feld und Modus. Darunter befindet sich eine Tabelle mit den Auto-Regeln.

### Spalten im Auto-Regel-Dialog

| Spalte | Bedeutung |
|---|---|
| `Aktiv` | Legt fest, ob diese Auto-Regel verwendet wird. |
| `Device` | ATLogger-Device bzw. Anlage, fuer die diese Regel gilt. `*` ist ein generischer Fallback. |
| `Ereignis-Muster` | Ereignistext oder Ereigniskennung, die zum automatischen Abhaken passt. |
| `Aktion` | Was beim passenden Ereignis passieren soll. |
| `Wert-Spalte` | Spalte aus dem Ereignis bzw. der Loglist, die bei `Ereigniswert uebernehmen + abhaken` in das Feld uebernommen wird. |

### Aktionen

Folgende Aktionen sind vorgesehen:

| Aktion | Wirkung |
|---|---|
| `nur abhaken` | Das Pflichtfeld wird nur abgehakt. |
| `Datum setzen + abhaken` | Das Feld wird mit dem aktuellen Datum belegt und abgehakt. |
| `Ereigniswert uebernehmen + abhaken` | Der Wert aus der ausgewaehlten `Wert-Spalte` des Ereignisses wird uebernommen und das Feld wird abgehakt. Diese Aktion ist nur fuer konkrete Devices moeglich, nicht fuer `*`. |

Wenn keine passende oder gueltige Aktion angegeben ist, wird intern auf `Datum setzen + abhaken` zurueckgefallen. Das gilt auch, wenn `Ereigniswert uebernehmen + abhaken` ohne konkrete Anlage oder ohne `Wert-Spalte` gespeichert wuerde.

## Ereignisse per Mehrfachauswahl auswaehlen

Fuer konkrete Devices kann die Ereignisliste aus dem jeweiligen Device-Paket verwendet werden.

Vorgehen:

1. Im Auto-Regel-Dialog eine Zeile anlegen oder auswaehlen.
2. In der Spalte `Device` eine konkrete Anlage auswaehlen, z. B. `Esser_IQ8`.
3. Auf `Ereignisse waehlen...` klicken.
4. Im Auswahlfenster ein oder mehrere Ereignisse markieren.
5. Mit `OK` bestaetigen.

Bei mehreren ausgewaehlten Ereignissen werden mehrere Auto-Regel-Zeilen mit demselben Device angelegt. Doppelklick auf die Spalte `Ereignis-Muster` oeffnet ebenfalls die Ereignis-Auswahl.

Hinweise:

- Fuer `*` kann keine Ereignisliste angezeigt werden, weil `*` kein konkretes Device ist.
- Fuer `*` kann `Ereigniswert uebernehmen + abhaken` nicht ausgewaehlt werden, weil bei generischen Regeln keine eindeutige Loglist-Spalte existiert.
- Bei konkreten Devices stammt die Auswahl in `Wert-Spalte` aus den `COLUMNS` des jeweiligen Device-Pakets.
- Wenn fuer ein Device keine Ereignisse hinterlegt sind, erscheint ein Hinweis. In diesem Fall kann das `Ereignis-Muster` manuell eingetragen werden.
- Leere Zeilen oder Zeilen ohne Device bzw. Ereignis-Muster werden beim Speichern ignoriert.

## Zusammenfassung in der Haupttabelle

Die Spalte `Auto-Regeln` zeigt nur eine Kurzfassung:

| Anzeige | Bedeutung |
|---|---|
| `keine` | Es sind keine Auto-Regeln hinterlegt. |
| `1 Regel: ...` | Genau eine Auto-Regel ist vorhanden. |
| `n Regeln` | Mehrere Regeln sind vorhanden und alle sind aktiv. |
| `x aktiv / n Regeln` | Mehrere Regeln sind vorhanden, aber nicht alle sind aktiv. |

Die Details sind ausschliesslich im Dialog `Auto-Abhak-Regeln bearbeiten` sichtbar.

## Typischer Arbeitsablauf

### Pflichtfeld fuer Wartung festlegen

1. Seite `Wartung Admin` oeffnen.
2. Unter `Komponente` die gewuenschte Komponentenart auswaehlen.
3. Die Zeile mit dem gewuenschten Feld und dem Modus `wartung` suchen.
4. In der Spalte `Regel` den Wert `required` auswaehlen.
5. Die Regel ist sofort gespeichert.

### Feld fuer Inspektion sperren

1. Komponentenart auswaehlen.
2. Die Zeile mit dem gewuenschten Feld und dem Modus `inspektion` suchen.
3. In der Spalte `Regel` den Wert `readonly` auswaehlen.

### Auto-Abhaken fuer mehrere Anlagen einrichten

1. Die passende Feld-/Modus-Zeile auswaehlen.
2. `Auto-Regeln bearbeiten...` oeffnen.
3. Pro Anlage eine oder mehrere Zeilen anlegen.
4. Je Zeile `Aktiv`, `Device`, `Ereignis-Muster` und `Aktion` setzen; bei `Ereigniswert uebernehmen + abhaken` zusaetzlich eine `Wert-Spalte` waehlen.
5. Wenn verfuegbar, `Ereignisse waehlen...` fuer die Mehrfachauswahl nutzen.
6. Mit `OK` speichern.

## Auswirkungen auf die Wartungs-/Inspektionsseite

Die Regeln der Admin-Seite wirken sich bei aktiven Sitzungen so aus:

- `required`: Feld wird als Pflichtfeld behandelt und bekommt eine Checkbox.
- `optional`: Feld ist bearbeitbar, aber nicht fuer den Abschluss erforderlich.
- `readonly`: Feld wird gesperrt.
- `hidden`: Feld wird komplett ausgeblendet und bleibt vom Wartungs-/Inspektionsstatus unberuehrt.
- Pflichtfeld-Status beeinflusst die Zeilenfarbe im Komponentenbaum. Eingeklappte Knoten zeigen die wichtigste Farbe aus den darunterliegenden Elementen: Hellgrau, Hellblau, Pastellgruen, Pastellgelb, Pastellrot. Der Baum nutzt pro Zeile einen einfarbigen Hintergrund.
- Eine Sitzung kann erst beendet werden, wenn alle Pflichtfelder im gewaehlten BMZ-Bereich erledigt sind.
- Auto-Regeln koennen Pflichtfelder durch passende Ereignisse automatisch abhaken bzw. befuellen.

## Offline-Senden und spaetere Server-Anbindung

Auf der Seite `Wartung/Inspektion` gibt es ein vorbereitetes Login-Panel fuer den spaeteren Techniker-Login am Wartungsserver. Da der Server aktuell noch nicht existiert, arbeitet ATLogger lokal weiter.

Beim Beenden einer Wartung/Inspektion wird eine Checkliste mit Sitzung, Komponenten, Feldwerten und gekuerztem Verlauf erzeugt. Solange kein Server erreichbar bzw. konfiguriert ist, wird diese Checkliste in einer lokalen Offline-Queue gespeichert. Dann erscheint ein Button `Checkliste(n) senden`, und die Statuszeile zeigt dauerhaft `Checkliste(n) bereit zum Senden.`. Diese Meldung basiert auf der lokalen Queue und bleibt deshalb auch nach einem Programm-Neustart erhalten.

Empfehlung fuer die spaetere Server-API:

- Authentifizierung ueber HTTPS mit kurzlebigem Bearer Access Token und Refresh Token; Passwoerter nicht lokal speichern.
- JSON-Payloads mit `schema_version` und getrennten Bereichen fuer Techniker, Kunde/Anlage, Sitzung, Komponenten, Checkliste und Verlauf.
- Die Checklisten-Regeln sollen langfristig serverseitig gepflegt werden; die lokale `Wartung Admin`-Seite bleibt bis dahin Entwicklungs-/Fallback-Werkzeug.

## Empfehlungen

- Fuer neue Regeln zuerst klaeren, ob sie fuer `wartung`, `inspektion` oder beide Modi gelten sollen.
- Auto-Regeln moeglichst device-spezifisch anlegen, wenn sich Ereignistexte je Anlage unterscheiden.
- Den Fallback `*` nur verwenden, wenn ein Ereignismuster wirklich device-unabhaengig gilt.
- Nach groesseren Regelanpassungen eine kurze Testsitzung in `Wartung/Inspektion` starten und pruefen, ob Pflichtfelder, Farben und Abschlussbedingung wie erwartet reagieren.