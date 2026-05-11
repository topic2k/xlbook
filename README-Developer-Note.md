README Developer Note
======================

Zweck
-----
Diese Developer-Note erklärt:

- den neuen, optionalen Fallback für `wx.NewIdRef()` (nützlich für Headless/CI),
- wie man die modernisierten GUI-Komponenten testet und den Fallback erzwingt,
- Empfohlene nächste Schritte zur Modernisierung weiterer GUI-Module.

Wichtige Punkte
---------------
1. Fallback für `NewIdRef`
   - Datei: `src/atl/ids.py`
   - Umgebungsvariable: `ATLOGGER_FORCE_FAKE_WX`
     - Werte: `1`, `true`, `True` => erzwingt den internen Fake-NewIdRef
     - Zweck: In CI oder bei Tests ohne installiertes wxPython deterministisches Verhalten ermöglichen
   - Verhalten: Wenn die Variable gesetzt ist, wird die interne inkrementelle Fake-ID verwendet; sonst wird versucht, die echte `wx.NewIdRef` zu importieren.

2. Modernisierungen (Beispiel)
   - `src/atl/gui/colourchoice.py` wurde bereits modernisiert:
     - `eval()` entfernt zugunsten von `ast.literal_eval`-basiertem Parser
     - Typ-Hinweise und Docstrings ergänzt
     - robustere Größenbehandlung (`wx.Size` / tuple)
   - Ein Unit-Test `tests/test_colourchoice.py` wurde hinzugefügt und läuft direkt mit `python` (pytest optional).

3. Tests lokal ausführen
   - Import-Check einer Datei:

     ```cmd
     python -c "import importlib; m=importlib.import_module('src.atl.gui.colourchoice'); print(hasattr(m,'ColourChoice'))"
     ```

   - Parser-Unit-Tests direkt ausführen:

     ```cmd
     python tests/test_colourchoice.py
     ```

   - Fallback-Flag testen (cmd.exe):

     ```cmd
     set ATLOGGER_FORCE_FAKE_WX=1
     python -c "import importlib; m=importlib.import_module('src.atl.ids'); print(type(m.DLG_ABOUT), int(m.DLG_ABOUT))"
     set ATLOGGER_FORCE_FAKE_WX=
     ```

4. Empfehlungen für die nächste Gruppe
   - Priorität: `mainframe.py`, `logctrl.py`, `loglistctrl.py` (Haupt-UI-Controls)
   - Schritte pro Datei:
     1. Lesen & Analyse (Suche nach `eval`, unsicheren String-Auswertungen, alte wx-API-Aufrufe)
     2. Kleine, sichere Modifikationen: ersetze `eval` durch `ast.literal_eval` oder spezialisierte Parser; füge Docstrings/Type-Hints; verbessere Null-/Fehlerbehandlung.
     3. Lint/Import-Test (`get_errors`, `python -c "import ..."`)
     4. Ergänze unit-tests für nicht-GUI-Funktionen (Parser/Utils). GUI-spezifische Tests nur mit Fake-wx-Flag.

5. CI-Integration
   - Empfehlung: GitHub Actions job mit Python 3.14, Abhängigkeit `wxPython` optional (wenn nicht vorhanden, setze `ATLOGGER_FORCE_FAKE_WX=1`).
   - Schritte im CI:
     - Install dependencies (requirements.txt)
     - Set ATLOGGER_FORCE_FAKE_WX=1
     - Run `python -m pytest -q` (oder `python tests/*.py` falls pytest nicht vorhanden)

6. Hinweis zum Copyright
   - Alle originalen Copyright-Header sind beibehalten. Bei weiteren Bearbeitungen bitte die Header nicht entfernen.

Kontakt
-------
Bei Rückfragen oder wenn du möchtest, dass ich die nächsten Dateien automatisch anpasse, sag mir kurz, ob ich mit der vorgeschlagenen Reihenfolge beginnen soll (`mainframe.py`, `logctrl.py`, `loglistctrl.py`).

