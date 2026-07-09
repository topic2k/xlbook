---
sessionId: session-260702-121953-tw8o
---

# Anforderungen

### Uebersicht und Ziel

Der Crash-Handler (Hauptprozess via sys.excepthook + Subprocess via event_queue) soll im laufenden Programm ohne externen Test-Runner gezielt ausgeloest werden koennen - direkt ueber den vorhandenen Test-Button in der Debug-Toolbar (Toolbar_Debug, ids.ID_TEST).

### Scope

Im Scope:
- Dialog im Debug-Modus mit drei Crash-Testszenarien
- Szenario 1: Haupt-Prozess-Crash (loest sys.excepthook via absichtlicher Exception aus)
- Szenario 2: Simuliertes SubprocessCrashEvent direkt in event_queue einreihen (vollstaendiger UI-Pfad ohne echten Subprocess-Crash)
- Szenario 3: Echter Subprocess-Crash ueber einen einmaligen Hilfs-Worker-Prozess (spawn), der eine RuntimeError wirft und dann send_subprocess_crash aufruft

Ausserhalb des Scope:
- Aenderungen an Produktionslogik oder anderen Dialogen

### User Story

Als Entwickler moechte ich im laufenden ATLogger-Programm (Debug-Modus) den Crash-Handler durch einen Klick auf den Test-Button testen koennen, um zu verifizieren, dass Crashes korrekt erfasst, als Dump gespeichert und in der AppLog-Seite angezeigt werden.

### Funktionale Anforderungen

- Test-Button zeigt Auswahl der Testszenarien an
- Nach dem Test ist das Ergebnis in Programm-Meldungen sichtbar und ein Crash-Dump liegt im Crash-Verzeichnis
- Die Anwendung laeuft nach Szenario 1 weiter (kein re-raise)
- Bisherige Update-Server-Testfunktion bleibt als vierte Option erhalten

# Technisches Design

### Aktuelle Implementierung

- toolbar.py: create_toolbar_debug() erstellt den Debug-Toolbar mit ID_TEST-Button (Zeile 63-66). Toolbar wird nur bei config.debug oder config.verbose angezeigt.
- mainframe.py: on_test(self, _) (Zeile 962): aktuell fuer Update-Server-Test genutzt. Wird zum Dispatcher-Dialog umgebaut.
- crash_handler.py: Enthaelt SubprocessCrashEvent, send_subprocess_crash(), install_subprocess_crash_handler(), _write_crash_file(), _timestamp_str(), get_crash_dir().
- mainframe._on_subprocess_crash() (Zeile 1993): verarbeitet SubprocessCrashEvent aus der event_queue, schreibt Dump, zeigt Crash-Dir-Link in AppLog.
- self.event_queue: multiprocessing Queue, die check_event_queue() periodisch abhoert.

### Schluesseltechnische Entscheidungen

1. Einstiegspunkt: Bestehender on_test-Button. Kein neuer Button noetig; Debug-Toolbar ist bereits in Production versteckt.
2. Haupt-Prozess-Crash: sys.excepthook direkt aufrufen ohne re-raise. GUI bleibt stabil; nur der Hook-Pfad wird getestet.
3. Subprocess simuliert: event_queue.put_nowait(SubprocessCrashEvent(...)). Schnell, zuverlassig, kein echter Prozess noetig.
4. Subprocess echt: spawn-Worker-Prozess mit absichtlichem Crash. Testet den vollstaendigen realen Pfad inkl. send_subprocess_crash.

### Proposed Changes

on_test() wird zum Dispatcher:

```python
def on_test(self, _):
    choices = [
        'Crash-Test: Hauptprozess (sys.excepthook)',
        'Crash-Test: Subprocess simuliert (event_queue)',
        'Crash-Test: Subprocess echt (spawn + RuntimeError)',
        'Update-Server-Test',
    ]
    dlg = wx.SingleChoiceDialog(self, 'Test auswaehlen:', 'Debug-Test', choices)
    if dlg.ShowModal() != wx.ID_OK:
        dlg.Destroy()
        return
    idx = dlg.GetSelection()
    dlg.Destroy()
    {0: self._test_main_crash_handler,
     1: self._test_subprocess_crash_simulated,
     2: self._test_subprocess_crash_real,
     3: self._test_update_server}.get(idx, lambda: None)()
```

Neue Methode _test_main_crash_handler():

```python
def _test_main_crash_handler(self):
    try:
        raise RuntimeError('Test-Crash im Hauptprozess (sys.excepthook-Test)')
    except RuntimeError:
        import sys
        sys.excepthook(*sys.exc_info())
```

Neue Methode _test_subprocess_crash_simulated():

```python
def _test_subprocess_crash_simulated(self):
    from atl.crash_handler import SubprocessCrashEvent
    import datetime
    evt = SubprocessCrashEvent(
        process_name='TestWorker (simuliert)',
        traceback_text='Traceback (simulated):\n  File "test", line 1\nRuntimeError: Test-Crash simuliert\n',
        timestamp=datetime.datetime.now().isoformat(),
    )
    self.event_queue.put_nowait(evt)
    wx.CallAfter(self.check_event_queue)
```

Neue Methode _test_subprocess_crash_real():

```python
def _test_subprocess_crash_real(self):
    import multiprocessing
    ctx = multiprocessing.get_context('spawn')
    p = ctx.Process(target=_crash_test_worker, args=(self.event_queue,), daemon=True)
    p.start()
```

Modul-Level-Hilfsfunktion (picklebar fuer spawn, ausserhalb der Klasse):

```python
def _crash_test_worker(event_queue):
    import sys
    from atl.crash_handler import install_subprocess_crash_handler, send_subprocess_crash
    install_subprocess_crash_handler(event_queue, 'TestWorker (echt)')
    try:
        raise RuntimeError('Test-Crash im Subprozess (echt)')
    except Exception:
        send_subprocess_crash(event_queue, 'TestWorker (echt)', sys.exc_info())
        raise
```

### Dateistruktur

 Datei | Aenderung |
---|---|
 src/atl/gui/mainframe.py | on_test() Dispatcher; neue Methoden _test_main_crash_handler, _test_subprocess_crash_simulated, _test_subprocess_crash_real, _test_update_server; Modul-Funktion _crash_test_worker |

# Testen

### Validierungsansatz

Nach der Implementierung werden die drei Szenarien manuell im laufenden Programm (Debug-Modus) ausgefuehrt und das Ergebnis in AppLog und Crash-Dir geprueft.

### Schluesselszenarien

 Szenario | Erwartetes Ergebnis |
---|---|
 Hauptprozess-Crash | Crash-Dump-Datei im Crash-Dir angelegt; Eintrag in Programm-Meldungen mit Traceback sichtbar; Programm laeuft weiter |
 Subprocess simuliert | SubprocessCrashEvent-Eintrag erscheint sofort in AppLog; Crash-Dir-Link klickbar |
 Subprocess echt | Worker startet, crasht, SubprocessCrashEvent kommt via Queue an, AppLog zeigt Traceback mit RuntimeError: Test-Crash im Subprozess (echt) |
 Update-Server-Test | Bisherige Funktionalitaet unveraendert erhalten |

### Edge Cases

- _crash_test_worker muss auf Modulebene liegen (nicht nested), da spawn Pickling erfordert
- Szenario 1: sys.excepthook muss installiert sein (geschieht in install_crash_handler() beim Programmstart)
- Szenario 2/3: self.event_queue darf nicht None sein (ist in MainFrame immer gesetzt)

# Delivery Steps

### ✓ Step 1: Dispatcher-Dialog und Hauptprozess-Crash-Test in on_test()
Der on_test-Handler wird zum Dispatcher-Dialog umgebaut; der Hauptprozess-Crash-Test ist als erste Option lauffaehig.

- on_test() in mainframe.py durch wx.SingleChoiceDialog mit vier Optionen ersetzen
- Bisherige Update-Server-Logik in neue Methode _test_update_server() auslagern (unveraenderte Funktion)
- Neue Methode _test_main_crash_handler(): loest absichtliche RuntimeError aus, ruft sys.excepthook(*sys.exc_info()) auf, re-raised die Exception nicht - GUI bleibt stabil
- Ergebnis: Crash-Dump-Datei im Crash-Dir plus Eintrag in AppLog erscheinen wie bei einem echten Haupt-Prozess-Crash

### ✓ Step 2: Simulierter und echter Subprocess-Crash-Test
Die beiden Subprocess-Testszenarien werden als Methoden in MainFrame ergaenzt.

- Modul-Level-Funktion _crash_test_worker(event_queue) in mainframe.py hinzufuegen (Modulebene = picklebar fuer spawn); wirft RuntimeError und ruft send_subprocess_crash auf
- Neue Methode _test_subprocess_crash_simulated(): erzeugt synthetisches SubprocessCrashEvent, legt es per put_nowait in self.event_queue, ruft wx.CallAfter(self.check_event_queue) fuer sofortige Verarbeitung auf
- Neue Methode _test_subprocess_crash_real(): startet _crash_test_worker als spawn-Prozess mit daemon=True; der normale Timer-Loop empfaengt das Event und zeigt es in AppLog an
- Dispatcher in on_test() wird um Index 1 und 2 ergaenzt