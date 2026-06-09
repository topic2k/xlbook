# -*- coding: utf-8 -*-
#
# Copyright (C) 2009-2026 Torsten Pieper <t.pieper@alarm-tec.de>
# Copyright (C) 2009-2026 ALARM-TEC GmbH <info@alarm-tec.de>
# All Rights Reserved.
#

"""Globaler Exception-Handler fÃ¼r ATLogger.

FÃ¤ngt unbehandelte Exceptions ab, speichert einen Crash-Dump (inkl. Snapshots
der Seiten Ereignisspeicher, Ereignisliste und Service) in einem dedizierten
Unterordner und zeigt die Meldung auf der Seite â€žProgramm-Meldungen" an.

Dateien Ã¤lter als 6 Monate werden beim nÃ¤chsten Start automatisch bereinigt
(nur Dateien, die von ATLogger selbst angelegt wurden, erkennbar am PrÃ¤fix
``atl_crash_``).
"""

import datetime
import os
import sys
import traceback

# PrÃ¤fix fÃ¼r alle von ATLogger erzeugten Crash-Dump-Dateien
_FILE_PREFIX = 'atl_crash_'
# Maximales Alter einer Dump-Datei in Tagen
_MAX_AGE_DAYS = 183  # ~6 Monate

# Wird beim ersten Aufruf von get_crash_dir() gecacht
_crash_dir: str | None = None


def get_crash_dir() -> str:
    """Gibt den Pfad zum Crash-Dump-Verzeichnis zurÃ¼ck und legt es ggf. an."""
    global _crash_dir
    if _crash_dir is not None:
        return _crash_dir
    try:
        # utils benÃ¶tigt wx â€“ erst hier importieren, damit das Modul auch ohne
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
    """LÃ¶scht ATLogger-Crash-Dumps, die Ã¤lter als _MAX_AGE_DAYS Tage sind."""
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
    """Speichert den Inhalt der Seite 'Service' (ServiceFileCtrl/xlbook.Book) als CSV."""
    try:
        import wx
        import csv as _csv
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

        info_lines = []
        fname_attr = getattr(book, 'filename', None) or getattr(book, '_filename', None)
        if fname_attr:
            info_lines.append(f'Datei: {fname_attr}')

        # Alle Sheets (Tabs) des AuiNotebook durchlaufen und als CSV sichern
        sheet_count = book.GetPageCount() if hasattr(book, 'GetPageCount') else 0
        if sheet_count == 0:
            return None
        out_fname = os.path.join(crash_dir, f'{_FILE_PREFIX}{ts}_service.csv')
        with open(out_fname, 'w', encoding='utf-8-sig', newline='') as f:
            writer = _csv.writer(f, delimiter=';')
            if info_lines:
                for line in info_lines:
                    writer.writerow([line])
                writer.writerow([])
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
                    # SpaltenÃ¼berschriften (Label-Zeile)
                    col_labels = [sheet.GetColLabelValue(c) for c in range(ncols)]
                    writer.writerow(col_labels)
                    for r in range(nrows):
                        row_data = [sheet.GetCellValue(r, c) for c in range(ncols)]
                        writer.writerow(row_data)
                    writer.writerow([])
                except Exception:
                    pass
        return out_fname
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

        # AppLogCtrl direkt ansprechen, um den klickbaren Ordner-Link anzuhÃ¤ngen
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
    """Schreibt die Traceback-Datei und gibt den Pfad zurÃ¼ck."""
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
    """Ersatz fÃ¼r sys.excepthook â€“ fÃ¤ngt unbehandelte Exceptions ab."""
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

        # Snapshots der Seiten
        for dump_fn in (_dump_logctrl, _dump_service):
            p = dump_fn(crash_dir, ts)
            if p:
                dump_files.append(p)

        # In Programm-Meldungen anzeigen
        _show_in_applog(crash_dir, tb_text, dump_files)

    except Exception:
        # Fehler im Handler selbst dÃ¼rfen die App nicht zum Absturz bringen
        pass


def install() -> None:
    """Registriert den globalen Exception-Handler.

    Muss nach dem Erstellen der wx.App aufgerufen werden, damit
    ``get_crash_dir()`` auf ``wx.StandardPaths`` zugreifen kann.
    """
    sys.excepthook = _excepthook
    _cleanup_old_dumps_on_startup()


def _cleanup_old_dumps_on_startup() -> None:
    """Bereinigt alte Dumps beim Start (ohne Exception-Kontext)."""
    try:
        crash_dir = get_crash_dir()
        _cleanup_old_dumps(crash_dir)
    except Exception:
        pass
