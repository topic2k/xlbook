# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

"""Globaler Exception-Handler für ATLogger.

Fängt unbehandelte Exceptions ab, speichert einen Crash-Dump (inkl. Snapshots
der Seiten Ereignisspeicher, Ereignisliste und Service) in einem dedizierten
Unterordner und zeigt die Meldung auf der Seite "Programm-Meldungen" an.

Dateien älter als 6 Monate werden beim nächsten Start automatisch bereinigt
(nur Dateien, die von ATLogger selbst angelegt wurden, erkennbar am Präfix
``atl_crash_``).
"""

import datetime
import json
import multiprocessing
import os
import sys
import traceback

# Präfix für alle von ATLogger erzeugten Crash-Dump-Dateien
_FILE_PREFIX = 'atl_crash_'
# Maximales Alter einer Dump-Datei in Tagen
_MAX_AGE_DAYS = 183  # ~6 Monate
# Dateiname für den Zeitstempel des letzten Programmstarts
_LAST_RUN_FILE = 'atl_last_run.txt'

# Wird beim ersten Aufruf von get_crash_dir() gecacht
_crash_dir: str | None = None


def get_crash_dir() -> str:
    """Gibt den Pfad zum Crash-Dump-Verzeichnis zurück und legt es ggf. an."""
    global _crash_dir
    if _crash_dir is not None:
        return _crash_dir
    try:
        # utils benötigt wx - erst hier importieren, damit das Modul auch ohne
        # laufende wx-App importierbar bleibt.
        from atl.utils import get_data_dir
        base = get_data_dir()
    except Exception:
        base = os.path.dirname(os.path.abspath(sys.argv[0]))
    crash_dir = os.path.join(base, 'crash_dumps')
    os.makedirs(crash_dir, exist_ok=True)
    _crash_dir = crash_dir
    return crash_dir


def _cleanup_old_dumps(crash_dir: str) -> None:
    """Löscht ATLogger-Crash-Dumps, die älter als _MAX_AGE_DAYS Tage sind."""
    try:
        cutoff = datetime.datetime.now() - datetime.timedelta(days=_MAX_AGE_DAYS)
        for fname in os.listdir(crash_dir):
            if not fname.startswith(_FILE_PREFIX):
                continue
            fpath = os.path.join(crash_dir, fname)
            if not os.path.isfile(fpath):
                continue
            try:
                mtime = datetime.datetime.fromtimestamp(os.path.getmtime(fpath))
                if mtime < cutoff:
                    os.remove(fpath)
            except Exception:
                pass
    except Exception:
        pass


def _timestamp_str() -> str:
    return datetime.datetime.now().strftime('%Y%m%d_%H%M%S')


def _dump_logctrl(crash_dir: str, ts: str) -> str | None:
    """Speichert den Inhalt der Seite 'Ereignisspeicher' (LogCtrl)."""
    try:
        import wx
        app = wx.GetApp()
        if app is None:
            return None
        top = app.GetTopWindow()
        if top is None:
            return None
        # LogCtrl hat den wx-Namen 'Logbook'
        ctrl = top.FindWindowByName('Logbook')
        if ctrl is None:
            return None
        text = ctrl.GetValue()
        if not text:
            return None
        fname = os.path.join(crash_dir, f'{_FILE_PREFIX}{ts}_ereignisspeicher.txt')
        with open(fname, 'w', encoding='utf-8') as f:
            f.write(text)
        return fname
    except Exception:
        return None

def _dump_service(crash_dir: str, ts: str) -> str | None:
    """Speichert den Inhalt der Seite 'Service' (ServiceFileCtrl/xlbook.Book).

    Versucht zuerst xlsx, dann ods, dann tsv (tab-getrennt) als Fallback.
    """
    try:
        import wx
        app = wx.GetApp()
        if app is None:
            return None
        top = app.GetTopWindow()
        if top is None:
            return None
        # ServiceFileCtrl hat den wx-Namen 'xlBook'; _book ist das xlbook.Book (AuiNotebook)
        svc_ctrl = top.FindWindowByName('xlBook')
        if svc_ctrl is None:
            return None
        book = getattr(svc_ctrl, '_book', None)
        if book is None:
            return None

        sheet_count = book.GetPageCount() if hasattr(book, 'GetPageCount') else 0
        if sheet_count == 0:
            return None

        # 1. Versuch: xlsx
        if hasattr(book, 'save'):
            out_fname = os.path.join(crash_dir, f'{_FILE_PREFIX}{ts}_service.xlsx')
            try:
                book.save(out_fname)
                return out_fname
            except Exception:
                try:
                    os.remove(out_fname)
                except Exception:
                    pass

        # 2. Versuch: ods
        if hasattr(book, 'save'):
            out_fname = os.path.join(crash_dir, f'{_FILE_PREFIX}{ts}_service.ods')
            try:
                book.save(out_fname)
                return out_fname
            except Exception:
                try:
                    os.remove(out_fname)
                except Exception:
                    pass

        # 3. Fallback: tsv (tab-getrennt) mit Sektionsmarkierungen
        import csv as _csv
        out_fname = os.path.join(crash_dir, f'{_FILE_PREFIX}{ts}_service.tsv')
        with open(out_fname, 'w', encoding='utf-8-sig', newline='') as f:
            writer = _csv.writer(f, delimiter='\t')
            for sheet_idx in range(sheet_count):
                try:
                    sheet = book.GetPage(sheet_idx)
                    tab_label = book.GetPageText(sheet_idx)
                    writer.writerow([f'=== Tabellenblatt: {tab_label} ==='])
                    if not hasattr(sheet, 'GetNumberRows'):
                        writer.writerow(['(kein Grid)'])
                        writer.writerow([])
                        continue
                    nrows = sheet.GetNumberRows()
                    ncols = sheet.GetNumberCols()
                    for r in range(nrows):
                        row_data = [sheet.GetCellValue(r, c) for c in range(ncols)]
                        writer.writerow(row_data)
                    writer.writerow([])
                except Exception:
                    pass
        return out_fname
    except Exception:
        return None


def _dump_device_info(crash_dir: str, ts: str) -> str | None:
    """Speichert Informationen zum aktuell eingestellten Device."""
    try:
        import wx
        app = wx.GetApp()
        if app is None:
            return None
        top = app.GetTopWindow()
        if top is None:
            return None
        devices = getattr(top, 'devices', None)
        if devices is None or not getattr(devices, 'current', None):
            return None
        info = {
            'device': devices.current.long_name,
            'timestamp': datetime.datetime.now().isoformat(),
        }
        # Aktuell geladene Logdatei, falls vorhanden
        logfile = getattr(top, '_current_logfile', None)
        if logfile:
            info['logfile'] = logfile
        # Service-Datei, falls geladen
        xlbook = getattr(top, 'gui_xlbook', None)
        if xlbook:
            book = getattr(xlbook, '_book', None)
            if book:
                fname_attr = getattr(book, 'filename', None) or getattr(book, '_filename', None)
                if fname_attr:
                    info['servicefile'] = str(fname_attr)
        fname = os.path.join(crash_dir, f'{_FILE_PREFIX}{ts}_device.json')
        with open(fname, 'w', encoding='utf-8') as f:
            json.dump(info, f, ensure_ascii=False, indent=2)
        return fname
    except Exception:
        return None


def _show_in_applog(crash_dir: str, tb_text: str, dump_files: list[str]) -> None:
    """Zeigt die Exception-Meldung auf der Seite 'Programm-Meldungen' an."""
    try:
        import wx
        import logging
        from atl import logger as atl_logger

        msg_lines = [
            '=' * 72,
            'UNBEHANDELTE AUSNAHME (Crash-Dump gespeichert):',
            tb_text.rstrip(),
        ]
        if dump_files:
            msg_lines.append('Gespeicherte Dateien:')
            for p in dump_files:
                msg_lines.append(f'  {p}')
        msg_lines.append(f'Speicherort: {crash_dir}')
        msg_lines.append('=' * 72)
        full_msg = '\n'.join(msg_lines)

        # Ãœber den ATLogger-Logger ausgeben (CRITICAL â†’ wird in AppLogCtrl angezeigt)
        atl_logger.log.critical(full_msg)

        # AppLogCtrl direkt ansprechen, um den klickbaren Ordner-Link anzuhängen
        def _post_link():
            try:
                app = wx.GetApp()
                if app is None:
                    return
                top = app.GetTopWindow()
                if top is None:
                    return
                applog = top.FindWindowByName('AppLog')
                if applog is None:
                    return
                applog.show_crash_dir_link(crash_dir)
            except Exception:
                pass

        wx.CallAfter(_post_link)
    except Exception:
        pass


def _write_crash_file(crash_dir: str, ts: str, tb_text: str) -> str:
    """Schreibt die Traceback-Datei und gibt den Pfad zurück."""
    fname = os.path.join(crash_dir, f'{_FILE_PREFIX}{ts}_traceback.txt')
    try:
        with open(fname, 'w', encoding='utf-8') as f:
            f.write(f'ATLogger Crash-Dump â€“ {datetime.datetime.now().isoformat()}\n')
            f.write('=' * 72 + '\n')
            f.write(tb_text)
    except Exception:
        pass
    return fname


def _excepthook(exc_type, exc_value, exc_tb):
    """Ersatz für sys.excepthook - fängt unbehandelte Exceptions ab."""
    # KeyboardInterrupt nicht abfangen
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_tb)
        return

    tb_text = ''.join(traceback.format_exception(exc_type, exc_value, exc_tb))

    # Immer auf stderr ausgeben
    try:
        sys.stderr.write(tb_text)
    except Exception:
        pass

    try:
        crash_dir = get_crash_dir()
        ts = _timestamp_str()

        # Bereinigung alter Dumps
        _cleanup_old_dumps(crash_dir)

        # Traceback-Datei
        tb_file = _write_crash_file(crash_dir, ts, tb_text)
        dump_files = [tb_file]

        # Device-Info
        p = _dump_device_info(crash_dir, ts)
        if p:
            dump_files.append(p)

        # Snapshots der Seiten
        for dump_fn in (_dump_logctrl, _dump_service):
            p = dump_fn(crash_dir, ts)
            if p:
                dump_files.append(p)

        # In Programm-Meldungen anzeigen
        _show_in_applog(crash_dir, tb_text, dump_files)

    except Exception:
        # Fehler im Handler selbst dürfen die App nicht zum Absturz bringen
        pass


def install() -> None:
    """Registriert den globalen Exception-Handler.

    Muss nach dem Erstellen der wx.App aufgerufen werden, damit
    ``get_crash_dir()`` auf ``wx.StandardPaths`` zugreifen kann.
    """
    sys.excepthook = _excepthook
    _cleanup_old_dumps_on_startup()


# ---------------------------------------------------------------------------
# Subprocess-Crash-Benachrichtigung via event_queue
# ---------------------------------------------------------------------------

class SubprocessCrashEvent:
    """Marker-Objekt, das ein Subprocess über die event_queue an den Hauptprozess sendet,
    wenn ein unbehandelter Fehler aufgetreten ist.

    Attribute:
        process_name: Name des Subprozesses (z. B. 'ParserProcess').
        traceback_text: Vollständiger Traceback als String.
        timestamp: ISO-Zeitstempel des Crash-Zeitpunkts.
    """

    def __init__(self, process_name: str, traceback_text: str, timestamp: str) -> None:
        self.process_name = process_name
        self.traceback_text = traceback_text
        self.timestamp = timestamp

    def __repr__(self) -> str:
        return (
            f'SubprocessCrashEvent(process={self.process_name!r}, '
            f'timestamp={self.timestamp!r})'
        )


def send_subprocess_crash(
    event_queue: multiprocessing.Queue,
    process_name: str,
    exc_info: tuple,
) -> None:
    """Sendet ein ``SubprocessCrashEvent`` für eine aufgetretene Exception an den
    Hauptprozess.  Gedacht für den Einsatz im ``except``-Block der ``run()``-Methode
    eines Subprozesses.  Fehler in dieser Funktion werden still ignoriert.

    :param event_queue: Queue zum Hauptprozess.
    :param process_name: Menschenlesbarer Name des Subprozesses.
    :param exc_info: Ergebnis von ``sys.exc_info()`` oder
        ``(exc_type, exc_value, exc_tb)``-Tupel.
    """
    try:
        exc_type, exc_value, exc_tb = exc_info
        if exc_type is None or issubclass(exc_type, KeyboardInterrupt):
            return
        tb_text = ''.join(traceback.format_exception(exc_type, exc_value, exc_tb))
        ts = datetime.datetime.now().isoformat()
        event = SubprocessCrashEvent(
            process_name=process_name,
            traceback_text=tb_text,
            timestamp=ts,
        )
        event_queue.put_nowait(event)
    except Exception:
        pass


def install_subprocess_crash_handler(
    event_queue: multiprocessing.Queue,
    process_name: str,
) -> None:
    """Installiert einen ``sys.excepthook`` im Subprozess, der Crash-Infos via
    *event_queue* an den Hauptprozess weiterleitet.

    .. note::
        ``sys.excepthook`` wird von ``multiprocessing._bootstrap`` **nicht**
        aufgerufen – der Hook dient hier ausschließlich als konvenienter
        Eintrittspunkt, um die Queue zu schließen.  Der eigentliche
        Crash-Schutz läuft über try/except in ``run()`` und
        :func:`send_subprocess_crash`.

    Muss zu Beginn von ``Process.run()`` aufgerufen werden.  Fehler im
    Handler selbst werden still ignoriert.

    :param event_queue: Queue zum Hauptprozess (identisch mit der des
        ``ParserProcess``).
    :param process_name: Menschenlesbarer Name für Fehlermeldungen
        (z. B. ``'ParserProcess'``).
    """

    def _subprocess_excepthook(exc_type, exc_value, exc_tb):
        # KeyboardInterrupt nicht abfangen
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        send_subprocess_crash(event_queue, process_name, (exc_type, exc_value, exc_tb))

    sys.excepthook = _subprocess_excepthook


def _cleanup_old_dumps_on_startup() -> None:
    """Bereinigt alte Dumps beim Start (ohne Exception-Kontext)."""
    try:
        crash_dir = get_crash_dir()
        _cleanup_old_dumps(crash_dir)
    except Exception:
        pass


def _last_run_path() -> str:
    """Gibt den Pfad zur Last-Run-Datei zurück."""
    return os.path.join(get_crash_dir(), _LAST_RUN_FILE)


def record_startup() -> None:
    """Schreibt den aktuellen Zeitstempel als letzten Programmstart.

    Muss *nach* ``get_new_crash_groups()`` aufgerufen werden, damit der
    vorherige Zeitstempel noch ausgelesen werden kann.
    """
    try:
        with open(_last_run_path(), 'w', encoding='utf-8') as f:
            f.write(datetime.datetime.now().isoformat())
    except Exception:
        pass


def _read_last_run() -> datetime.datetime | None:
    """Liest den Zeitstempel des letzten Programmstarts."""
    try:
        path = _last_run_path()
        if not os.path.isfile(path):
            return None
        with open(path, 'r', encoding='utf-8') as f:
            return datetime.datetime.fromisoformat(f.read().strip())
    except Exception:
        return None


def get_new_crash_groups() -> list[dict]:
    """Gibt Crash-Gruppen zurück, die seit dem letzten Programmstart entstanden sind.

    Jede Gruppe ist ein Dict mit den Schlüsseln:
      - ``timestamp``: str – Zeitstempel-Kennung (z.B. '20260623_215500')
      - ``traceback``: str | None – Pfad zur Traceback-Datei
      - ``device_info``: dict | None – Inhalt der Device-JSON (device, logfile, servicefile)
      - ``ereignisspeicher``: str | None – Pfad zur Ereignisspeicher-Datei
      - ``service``: str | None – Pfad zur Service-CSV-Datei
    """
    try:
        crash_dir = get_crash_dir()
        last_run = _read_last_run()

        # Alle Crash-Dateien sammeln, die neuer als last_run sind
        new_files: dict[str, dict] = {}  # ts -> {typ: pfad}
        for fname in os.listdir(crash_dir):
            if not fname.startswith(_FILE_PREFIX):
                continue
            fpath = os.path.join(crash_dir, fname)
            if not os.path.isfile(fpath):
                continue
            if last_run is not None:
                try:
                    mtime = datetime.datetime.fromtimestamp(os.path.getmtime(fpath))
                    if mtime <= last_run:
                        continue
                except Exception:
                    continue

            # Dateinamen-Schema: atl_crash_<TS>_<typ>.<ext>
            rest = fname[len(_FILE_PREFIX):]  # z.B. '20260623_215500_traceback.txt'
            parts = rest.split('_', 2)  # ['20260623', '215500', 'traceback.txt']
            if len(parts) < 3:
                continue
            ts = f'{parts[0]}_{parts[1]}'
            typ_ext = parts[2]  # z.B. 'traceback.txt', 'device.json'
            typ = typ_ext.rsplit('.', 1)[0] if '.' in typ_ext else typ_ext

            if ts not in new_files:
                new_files[ts] = {}
            new_files[ts][typ] = fpath

        # Gruppen aufbauen
        groups = []
        for ts in sorted(new_files.keys(), reverse=True):
            files = new_files[ts]
            device_info = None
            device_json_path = files.get('device')
            if device_json_path:
                try:
                    with open(device_json_path, 'r', encoding='utf-8') as f:
                        device_info = json.load(f)
                except Exception:
                    pass
            groups.append({
                'timestamp': ts,
                'traceback': files.get('traceback'),
                'device_info': device_info,
                'ereignisspeicher': files.get('ereignisspeicher'),
                'service': files.get('service'),
            })
        return groups
    except Exception:
        return []
