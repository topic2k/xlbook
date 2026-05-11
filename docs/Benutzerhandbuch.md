# ATLogger 4 – Benutzerhandbuch

> **Hinweis:** Dieses Handbuch beschreibt ATLogger 4.  
> Copyright © 2009–2026 Torsten Pieper & ALARM-TEC GmbH

---

## Inhaltsverzeichnis

1. [Überblick](#1-überblick)
2. [Programmstart und Oberfläche](#2-programmstart-und-oberfläche)
3. [Symbolleisten](#3-symbolleisten)
4. [Ereignisliste](#4-ereignisliste)
5. [Ereignisspeicher (Logbuch)](#5-ereignisspeicher-logbuch)
6. [Wartungstabelle](#6-wartungstabelle)
7. [Suchen](#7-suchen)
8. [Schnellfilter (Ereignisfilter)](#8-schnellfilter-ereignisfilter)
9. [Push-Benachrichtigungen (ntfy)](#9-push-benachrichtigungen-ntfy)
10. [Akkurechner](#10-akkurechner)
11. [Einstellungen](#11-einstellungen)
12. [Ansicht anpassen](#12-ansicht-anpassen)
13. [Updates](#13-updates)
14. [Tastenkürzel](#14-tastenkürzel)
15. [Fehlerbehebung](#15-fehlerbehebung)

---

## 1. Überblick

ATLogger 4 ist ein Windows-Programm zum **Empfangen, Anzeigen, Filtern und Archivieren von Ereignissen** aus Brandmeldeanlagen und ähnlichen Sicherheitssystemen. Die Daten werden über eine serielle Schnittstelle (COM-Port) empfangen oder aus gespeicherten Logdateien geladen.

### Unterstützte Anlagentypen

| Hersteller / Typ | Bezeichnung im Programm |
|---|---|
| ABI | ABI |
| Esser | IQ8 |
| Hekatron Integral | b5evt-Log, Revi, V6 |
| Morley IAS | Morley IAS |
| Notifier | NF30, NF3000 |
| Telenot | Comfire, Complex, hiplex |

---

## 2. Programmstart und Oberfläche

### 2.1 Erster Start

Beim ersten Start öffnet sich das Hauptfenster mit der Standard-Ansicht. Das Programm merkt sich das zuletzt verwendete Gerät und den zuletzt verwendeten COM-Port.

> 📸 **Screenshot erforderlich:** Gesamtansicht des Hauptfensters beim ersten Start (Symbolleisten, leere Ereignisliste, Statusleiste).

### 2.2 Aufbau des Hauptfensters

Das Hauptfenster besteht aus folgenden Bereichen:

```
┌─────────────────────────────────────────────────────────┐
│  Menüleiste  (Datei | Bearbeiten | Ansicht | Tools | Hilfe) │
├─────────────────────────────────────────────────────────┤
│  Symbolleisten (ein oder mehrere Zeilen, frei anordnbar) │
├──────────────────────────────┬──────────────────────────┤
│                              │  Schnellfilter-Panel     │
│  Notebook (Tabs):            │  (Ereignistypen)         │
│  • Ereignisliste             │                          │
│  • Ereignisspeicher          │                          │
│  • Wartungstabelle           │                          │
│  • Programm-Meldungen        │                          │
├──────────────────────────────┴──────────────────────────┤
│  Statusleiste                                           │
└─────────────────────────────────────────────────────────┘
```

> 📸 **Screenshot erforderlich:** Beschriftetes Hauptfenster mit allen Bereichen (Symbolleisten, Tabs, Schnellfilter, Statusleiste).

### 2.3 Tabs im Notebook

| Tab | Inhalt |
|---|---|
| **Ereignisliste** | Gefilterte, tabellarische Ansicht der empfangenen Ereignisse |
| **Ereignisspeicher** | Rohe Logdaten (Volltext) |
| **Wartungstabelle** | Excel-ähnliche Tabelle für Wartungsberichte |
| **Programm-Meldungen** | Interne Meldungen und Fehler des Programms |

---

## 3. Symbolleisten

Die Symbolleisten sind frei anordnbar (andocken, verschieben, freischwebend). Welche Leisten sichtbar sind, lässt sich über **Ansicht → Symbolleisten** steuern.

### 3.1 Anlage

Enthält eine Auswahlliste für den **Anlagentyp**. Wählen Sie hier das Gerät, dessen Ereignisse empfangen oder geladen werden sollen.

> 📸 **Screenshot erforderlich:** Dropdown „Anlagentyp" mit geöffneter Liste aller unterstützten Geräte.

### 3.2 Schnittstelle

| Element | Funktion |
|---|---|
| COM-Port-Auswahl | Wählt den seriellen Anschluss aus, an dem die Anlage angeschlossen ist |
| Schalter „protokollieren" | Startet / stoppt den Empfang über die serielle Schnittstelle. Das Symbol leuchtet grün, wenn die Verbindung aktiv ist. |

> 📸 **Screenshot erforderlich:** Toolbar „Schnittstelle" mit aktivem (grünem) Logging-Schalter.

### 3.3 Ereignisspeicher

Schaltflächen zum Laden und Speichern des Ereignisspeichers sowie zur Geräteauswahl.

### 3.4 Wartungstabelle

Schaltflächen zum Laden, Speichern und Erstellen von Wartungstabellen sowie zum Erstellen von Prüfberichten und Meldergruppenlisten.

### 3.5 Suchleiste

Texteingabe für die Schnellsuche in der aktuellen Ansicht. Bestätigung mit **Enter** oder **F3**.

### 3.6 Mitteilungen (ntfy)

Schalter zum Aktivieren/Deaktivieren von Push-Benachrichtigungen. Wenn Server und Topic konfiguriert sind, erscheint zusätzlich ein QR-Code-Symbol zum Anzeigen des Abonnement-QR-Codes.

### 3.7 Tools

Enthält allgemeine Werkzeuge wie den Akkurechner und den Einstellungen-Dialog.

### 3.8 Ausrichtung / Schrift

Nur relevant bei geöffneter Wartungstabelle: Zellen ausrichten, Schriftart, Farbe und Hintergrundfarbe ändern.

---

## 4. Ereignisliste

Die Ereignisliste ist die zentrale Ansicht von ATLogger. Sie zeigt alle empfangenen oder geladenen Ereignisse in Tabellenform.

> 📸 **Screenshot erforderlich:** Ereignisliste mit mehreren Einträgen, sichtbarer Auto-Scroll-Checkbox und Datumsfilter.

### 4.1 Spalten

Die angezeigten Spalten sind geräteabhängig. Typische Spalten sind:

- Datum
- Uhrzeit
- Ereignistyp / Meldungsart
- Bereich / Gruppe
- Melder / Adresse
- Beschreibung / Text

Die Spalten können über **Tools → Spalten der Ereignisliste...** angepasst werden (Auswahl, Reihenfolge).

> 📸 **Screenshot erforderlich:** Dialog „Spalten der Ereignisliste" mit Auswahl und Reihenfolge.

### 4.2 Maximale Eintragsanzahl

Die Ereignisliste speichert standardmäßig bis zu **50.000 Einträge**. Wird diese Grenze erreicht, werden die ältesten Einträge automatisch entfernt, um Speicher und Performance zu schonen. Der Grenzwert kann in den **Einstellungen → Allgemein → Ereignisliste** angepasst werden (Bereich: 1.000–500.000).

### 4.3 Auto-Scroll

Oberhalb der Ereignisliste befindet sich die Checkbox **Auto-Scroll**. Wenn aktiviert (Standard), scrollt die Liste automatisch zum neuesten Eintrag, sobald neue Ereignisse empfangen werden.

- **Aktiviert:** Die Liste springt immer zum letzten Eintrag.
- **Deaktiviert:** Die Scrollposition bleibt unverändert – nützlich, wenn Sie ältere Einträge untersuchen, während neue Daten eintreffen.

### 4.4 Datumsfilter

Rechts neben der Auto-Scroll-Checkbox befindet sich der **Datumsfilter**. Aktivieren Sie die Checkbox des Datumsfilters und wählen Sie einen Zeitraum, um nur Ereignisse innerhalb dieses Zeitraums anzuzeigen.

> 📸 **Screenshot erforderlich:** Detailansicht der Leiste mit Auto-Scroll-Checkbox, Trennstrich und Datumsfilter.

### 4.5 Einträge kopieren

Markierte Zeilen können mit **Strg+C** in die Zwischenablage kopiert werden (als Text, tabulatorgetrennt).

### 4.6 Ereignisliste speichern

Über **Datei → Ereignisliste speichern unter...** wird die aktuell angezeigte (gefilterte) Liste als Datei gespeichert.

---

## 5. Ereignisspeicher (Logbuch)

Der Ereignisspeicher enthält die **Rohdaten** der Anlage, so wie sie über die serielle Schnittstelle empfangen wurden.

### 5.1 Laden

**Datei → Ereignisspeicher laden...** oder per **Drag & Drop** einer Logdatei auf das Programmfenster.

Beim Laden wird automatisch der passende Anlagentyp erkannt (sofern möglich) und die Ereignisliste befüllt.

> 📸 **Screenshot erforderlich:** Datei-Öffnen-Dialog für den Ereignisspeicher.

### 5.2 Speichern

- **Datei → Ereignisspeicher speichern unter...** – speichert die Rohdaten.
- **Datei → Ereignisliste speichern unter...** – speichert die geparste, tabellarische Liste.

### 5.3 Löschen

**Datei → Ereignisspeicher/-Liste löschen** löscht alle aktuell geladenen Daten aus dem Speicher und der Anzeige.

---

## 6. Wartungstabelle

Die Wartungstabelle ermöglicht das Erstellen und Bearbeiten von Wartungsberichten direkt in ATLogger.

### 6.1 Neue Wartungstabelle erstellen

**Tools → Neue Wartungstabelle für Gerät erstellen** (oder entsprechende Schaltfläche in der Toolbar „Wartungstabelle") erstellt eine neue Tabelle auf Basis der aktuell geladenen Anlage.

### 6.2 Wartungstabelle laden / speichern

| Aktion | Menü / Tastenkürzel |
|---|---|
| Laden | Datei → Wartungstabelle laden... / **Strg+O** |
| Speichern | Datei → Wartungstabelle speichern / **Strg+S** |
| Speichern unter | Datei → Wartungstabelle speichern unter... / **Strg+Umschalt+S** |
| Schließen | Datei → Wartungstabelle schließen |

### 6.3 Wartungstabelle ausfüllen

**Bearbeiten → Wartungstabelle ausfüllen...** öffnet einen Dialog, der die Ereignisliste auswertet und die Tabelle automatisch befüllt.

### 6.4 Prüfbericht erstellen

**Bearbeiten → Prüfbericht erstellen...** erstellt einen Prüfbericht aus der aktuellen Wartungstabelle.

### 6.5 Meldergruppen farblich markieren

**Bearbeiten → Meldergruppen farblich markieren** hebt Meldergruppen in der Tabelle farblich hervor.

### 6.6 Spalten der Wartungstabelle

Über **Tools → Spalten der Wartungs-Tabelle...** können die Spalten der Wartungstabelle konfiguriert werden.

> 📸 **Screenshot erforderlich:** Geöffnete Wartungstabelle mit ausgefüllten Einträgen.

---

## 7. Suchen

### 7.1 Suche öffnen

- **Bearbeiten → Suchen...** oder **Strg+F**
- Alternativ: Text in die Suchleiste (Toolbar) eingeben und **Enter** drücken.

### 7.2 Weitersuchen

| Aktion | Tastenkürzel |
|---|---|
| Weitersuchen (vorwärts) | **F3** |
| Rückwärts weitersuchen | **Umschalt+F3** |

Die Suche funktioniert in der Ereignisliste, im Ereignisspeicher und in der Wartungstabelle.

> 📸 **Screenshot erforderlich:** Suchdialog mit Eingabefeld und Optionen.

---

## 8. Schnellfilter (Ereignisfilter)

Das Schnellfilter-Panel wird über **Ansicht → Filter für Ereignisse** ein- und ausgeblendet. Es befindet sich standardmäßig am rechten Rand des Hauptfensters.

Im Schnellfilter können einzelne **Ereignistypen** (z. B. Alarm, Störung, Test) aktiviert oder deaktiviert werden. Nur aktivierte Typen werden in der Ereignisliste angezeigt.

> 📸 **Screenshot erforderlich:** Schnellfilter-Panel mit mehreren Ereignistypen, einige deaktiviert.

---

## 9. Push-Benachrichtigungen (ntfy)

ATLogger kann Ereignisse als **Push-Benachrichtigungen** über den Dienst [ntfy.sh](https://ntfy.sh) versenden. Damit können Sie auf Ihrem Smartphone oder anderen Geräten in Echtzeit über neue Ereignisse informiert werden.

### 9.1 Einrichtung

1. Öffnen Sie **Tools → Einstellungen** und wechseln Sie zur Seite **Mitteilungen (ntfy)**.
2. Aktivieren Sie die Funktion mit der Checkbox.
3. Tragen Sie die **Server-URL** (Standard: `https://ntfy.sh`) und ein **Topic** (eindeutiger Kanal-Name) ein.
4. Optional: Klicken Sie auf **Zufälliges Topic**, um ein sicheres, zufälliges Topic zu generieren.
5. Klicken Sie auf **Testen**, um eine Test-Nachricht zu senden.

> 📸 **Screenshot erforderlich:** Einstellungsseite „Mitteilungen (ntfy)" mit ausgefüllten Feldern und QR-Code.

### 9.2 Abonnieren

Wenn Server und Topic konfiguriert sind, erscheint in der Toolbar „Mitteilungen" ein **QR-Code-Symbol**. Klicken Sie darauf, um den QR-Code anzuzeigen, den Sie mit der ntfy-App scannen können, um den Kanal zu abonnieren.

### 9.3 Nachrichtenformat anpassen

Auf der Seite **Nachrichtenformat** im Einstellungsdialog können Sie festlegen, welche Informationen in der Push-Nachricht enthalten sein sollen. Bausteine (Spalten der Ereignisliste) können per Drag & Drop in die Nachrichtenzeilen gezogen werden.

> 📸 **Screenshot erforderlich:** Seite „Nachrichtenformat" mit Bausteinen und Nachrichtenzeilen.

### 9.4 Benachrichtigungen aktivieren/deaktivieren

Der Schalter in der Toolbar „Mitteilungen" aktiviert oder deaktiviert das Senden von Benachrichtigungen für die aktuelle Sitzung.

---

## 10. Akkurechner

Der Akkurechner hilft bei der Berechnung der erforderlichen Akkukapazität für Brandmeldeanlagen.

**Öffnen:** **Tools → Akkurechner** oder entsprechende Schaltfläche in der Toolbar.

> 📸 **Screenshot erforderlich:** Akkurechner-Dialog mit Eingabefeldern und Ergebnis.

---

## 11. Einstellungen

Der Einstellungsdialog wird über **Tools → Einstellungen** geöffnet.

### 11.1 Allgemein

| Einstellung | Beschreibung |
|---|---|
| PDF-Ordner | Zielordner für automatisch erstellte PDF-Dateien |
| Ereignisspeicher als PDF sichern | Aktiviert tägliche und monatliche PDF-Sicherung |
| Auf Updates prüfen | Automatische Update-Prüfung beim Programmstart |
| Prüfintervall | Bei jedem Start / Täglich / Wöchentlich / Monatlich |
| Update-Kanal | Stabil oder Test |
| Debug-Modus | Aktiviert die Debugger-Toolbar (für Entwickler) |
| Ausführliches Logging | Verbose-Modus für detaillierte Programmprotokolle |
| Maximale Anzahl Einträge | Maximale Anzahl der in der Ereignisliste gehaltenen Einträge (Standard: 50.000, Bereich: 1.000–500.000). Wird die Grenze erreicht, werden die ältesten Einträge automatisch entfernt. |

### 11.2 COM-Port

Serielle Schnittstellenparameter: Baudrate, Datenbits, Parität, Stoppbits, Timeout.

> 📸 **Screenshot erforderlich:** Einstellungsseite „COM-Port" mit Parametern.

### 11.3 Gerät / Anlagentyp

Geräteabhängige Sondereinstellungen. Der Inhalt dieser Seite variiert je nach gewähltem Anlagentyp.

### 11.4 Mitteilungen (ntfy)

Siehe [Kapitel 9 – Push-Benachrichtigungen](#9-push-benachrichtigungen-ntfy).

### 11.5 Nachrichtenformat

Konfiguration des Formats der Push-Nachrichten. Siehe [Kapitel 9.3](#93-nachrichtenformat-anpassen).

### 11.6 Benachrichtigungsfilter

Hier können Sie festlegen, für welche **Anlagentypen** Benachrichtigungen gesendet werden sollen.

---

## 12. Ansicht anpassen

### 12.1 Symbolleisten ein-/ausblenden

**Ansicht → Symbolleisten** zeigt eine Liste aller verfügbaren Symbolleisten. Klicken Sie auf einen Eintrag, um die jeweilige Leiste ein- oder auszublenden.

### 12.2 Symbolleisten verschieben

Jede Symbolleiste hat einen **Griffbereich** (gepunktete Linie am linken Rand). Ziehen Sie die Leiste an eine andere Position oder lassen Sie sie freischwebend.

### 12.3 Layout zurücksetzen

**Hilfe → Fenster-Layout zurücksetzen** setzt alle Symbolleisten und Panels auf die Standardposition zurück und startet das Programm neu.

### 12.4 Einstellungen zurücksetzen

**Hilfe → Einstellungen zurücksetzen** setzt alle Programmeinstellungen auf die Werkseinstellungen zurück und startet das Programm neu.

> ⚠️ **Achtung:** Dabei gehen alle gespeicherten Einstellungen (COM-Port, Gerät, ntfy-Konfiguration usw.) verloren.

---

## 13. Updates

### 13.1 Automatische Update-Prüfung

Wenn in den Einstellungen aktiviert, prüft ATLogger beim Start, ob eine neue Version verfügbar ist. Bei einem verfügbaren Update erscheint ein Dialog mit der Möglichkeit, die neue Version herunterzuladen und zu installieren.

### 13.2 Manuelle Update-Prüfung

**Hilfe → Auf Aktualisierung prüfen** startet eine sofortige Prüfung.

### 13.3 Update-Kanal

- **Stabil:** Nur stabile, getestete Versionen.
- **Test:** Vorab-Versionen mit neuen Funktionen (können Fehler enthalten).

---

## 14. Tastenkürzel

| Tastenkürzel | Funktion |
|---|---|
| **Strg+O** | Wartungstabelle laden |
| **Strg+S** | Wartungstabelle speichern |
| **Strg+Umschalt+S** | Wartungstabelle speichern unter |
| **Strg+F** | Suchen |
| **F3** | Weitersuchen (vorwärts) |
| **Umschalt+F3** | Weitersuchen (rückwärts) |
| **Strg+C** | Markierte Zeilen kopieren |

---

## 15. Fehlerbehebung

### COM-Port wird nicht erkannt

- Prüfen Sie, ob das USB-Seriell-Kabel korrekt angeschlossen ist.
- Stellen Sie sicher, dass der Treiber für den USB-Seriell-Adapter installiert ist.
- Starten Sie ATLogger neu – die COM-Port-Liste wird beim Start aktualisiert.

### Keine Ereignisse werden empfangen

- Prüfen Sie, ob der richtige **Anlagentyp** ausgewählt ist.
- Prüfen Sie die **seriellen Parameter** (Baudrate, Parität usw.) in den Einstellungen.
- Stellen Sie sicher, dass der Logging-Schalter in der Toolbar „Schnittstelle" **aktiv (grün)** ist.

### Ereignisliste ist leer nach dem Laden einer Datei

- Prüfen Sie, ob der richtige **Anlagentyp** ausgewählt ist. Das Format der Logdatei muss zum gewählten Gerät passen.
- Prüfen Sie, ob ein **Datumsfilter** aktiv ist, der alle Einträge herausfiltert.
- Prüfen Sie, ob im **Schnellfilter** alle Ereignistypen deaktiviert sind.

### Programm-Meldungen / Fehler melden

Über **Hilfe → Programm-Meldungen an Entwickler senden...** können Sie den Inhalt der Seite „Programm-Meldungen" direkt an den Entwickler senden.

---

## Anhang: Screenshot-Liste

Die folgenden Screenshots müssen noch eingefügt werden:

| Nr. | Beschreibung | Kapitel |
|---|---|---|
| 1 | Gesamtansicht Hauptfenster beim ersten Start | 2.1 |
| 2 | Beschriftetes Hauptfenster (alle Bereiche) | 2.2 |
| 3 | Dropdown „Anlagentyp" geöffnet | 3.1 |
| 4 | Toolbar „Schnittstelle" mit aktivem Logging | 3.2 |
| 5 | Ereignisliste mit Einträgen, Auto-Scroll und Datumsfilter | 4 |
| 6 | Dialog „Spalten der Ereignisliste" | 4.1 |
| 7 | Detailansicht Auto-Scroll-Checkbox + Datumsfilter | 4.4 |
| 8 | Datei-Öffnen-Dialog für Ereignisspeicher | 5.1 |
| 9 | Geöffnete Wartungstabelle mit Einträgen | 6 |
| 10 | Suchdialog | 7.1 |
| 11 | Schnellfilter-Panel | 8 |
| 12 | Einstellungsseite „Mitteilungen (ntfy)" | 9.1 |
| 13 | Seite „Nachrichtenformat" | 9.3 |
| 14 | Akkurechner-Dialog | 10 |
| 15 | Einstellungsseite „COM-Port" | 11.2 |

---

*Letzte Aktualisierung: Mai 2026*
