# -*- coding: utf-8 -*-
import datetime
import json
import os
import pytest


@pytest.fixture
def crash_dir(tmp_path, monkeypatch):
    """Stellt ein temporäres Crash-Verzeichnis bereit."""
    d = tmp_path / 'crash_dumps'
    d.mkdir()
    import atl.crash_handler as ch
    monkeypatch.setattr(ch, '_crash_dir', str(d))
    return d


class TestGetNewCrashGroups:
    def test_no_dumps_returns_empty(self, crash_dir):
        from atl.crash_handler import get_new_crash_groups
        assert get_new_crash_groups() == []

    def test_new_dumps_detected_without_last_run(self, crash_dir):
        """Ohne last_run-Datei werden alle Dumps als neu erkannt."""
        from atl.crash_handler import get_new_crash_groups, _FILE_PREFIX
        ts = '20260623_220000'
        # Traceback-Datei
        tb = crash_dir / f'{_FILE_PREFIX}{ts}_traceback.txt'
        tb.write_text('test traceback', encoding='utf-8')
        # Device-JSON
        dev = crash_dir / f'{_FILE_PREFIX}{ts}_device.json'
        dev.write_text(json.dumps({
            'device': 'Esser IQ8',
            'logfile': r'C:\test\log.txt',
            'servicefile': r'C:\test\service.xls',
        }), encoding='utf-8')

        groups = get_new_crash_groups()
        assert len(groups) == 1
        g = groups[0]
        assert g['timestamp'] == ts
        assert g['traceback'] == str(tb)
        assert g['device_info']['device'] == 'Esser IQ8'
        assert g['device_info']['logfile'] == r'C:\test\log.txt'

    def test_old_dumps_not_detected_after_startup(self, crash_dir):
        """Nach record_startup() werden alte Dumps nicht mehr angezeigt."""
        from atl.crash_handler import get_new_crash_groups, record_startup, _FILE_PREFIX
        import time

        ts = '20260623_210000'
        tb = crash_dir / f'{_FILE_PREFIX}{ts}_traceback.txt'
        tb.write_text('old traceback', encoding='utf-8')

        # Startup aufzeichnen (nach dem Erstellen der Datei)
        time.sleep(0.05)
        record_startup()

        groups = get_new_crash_groups()
        assert len(groups) == 0

    def test_new_dump_after_startup_detected(self, crash_dir):
        """Dumps, die nach record_startup() erstellt werden, werden erkannt."""
        from atl.crash_handler import get_new_crash_groups, record_startup, _FILE_PREFIX
        import time

        record_startup()
        time.sleep(0.05)

        ts = '20260623_220500'
        tb = crash_dir / f'{_FILE_PREFIX}{ts}_traceback.txt'
        tb.write_text('new traceback', encoding='utf-8')

        groups = get_new_crash_groups()
        assert len(groups) == 1
        assert groups[0]['timestamp'] == ts

    def test_multiple_groups_sorted_newest_first(self, crash_dir):
        """Mehrere Crash-Gruppen werden nach Zeitstempel absteigend sortiert."""
        from atl.crash_handler import get_new_crash_groups, _FILE_PREFIX

        for ts in ['20260623_100000', '20260623_120000', '20260623_110000']:
            tb = crash_dir / f'{_FILE_PREFIX}{ts}_traceback.txt'
            tb.write_text(f'traceback {ts}', encoding='utf-8')

        groups = get_new_crash_groups()
        assert len(groups) == 3
        assert groups[0]['timestamp'] == '20260623_120000'
        assert groups[1]['timestamp'] == '20260623_110000'
        assert groups[2]['timestamp'] == '20260623_100000'

    def test_ereignisspeicher_and_service_detected(self, crash_dir):
        """Ereignisspeicher- und Service-Dateien werden korrekt zugeordnet."""
        from atl.crash_handler import get_new_crash_groups, _FILE_PREFIX

        ts = '20260623_220000'
        (crash_dir / f'{_FILE_PREFIX}{ts}_traceback.txt').write_text('tb', encoding='utf-8')
        (crash_dir / f'{_FILE_PREFIX}{ts}_ereignisspeicher.txt').write_text('events', encoding='utf-8')
        (crash_dir / f'{_FILE_PREFIX}{ts}_service.csv').write_text('svc', encoding='utf-8')

        groups = get_new_crash_groups()
        assert len(groups) == 1
        g = groups[0]
        assert g['ereignisspeicher'] is not None
        assert g['service'] is not None
        assert g['ereignisspeicher'].endswith('ereignisspeicher.txt')
        assert g['service'].endswith('service.csv')


class TestRecordStartup:
    def test_creates_last_run_file(self, crash_dir):
        from atl.crash_handler import record_startup, _LAST_RUN_FILE
        record_startup()
        last_run_path = crash_dir / _LAST_RUN_FILE
        assert last_run_path.exists()
        content = last_run_path.read_text(encoding='utf-8').strip()
        # Sollte ein gültiger ISO-Zeitstempel sein
        dt = datetime.datetime.fromisoformat(content)
        assert (datetime.datetime.now() - dt).total_seconds() < 5
