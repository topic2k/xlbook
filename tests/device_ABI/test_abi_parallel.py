# -*- coding: utf-8 -*-
import pytest
from atl.devices.ABI import parser as abi_parser


class ABITestParser(abi_parser.Parser):
    def __init__(self):
        super().__init__(None, None)
        self.posted_entries = []

    def post_new_entry(self, entry):
        if isinstance(entry, list):
            self.posted_entries.extend(entry)
        else:
            self.posted_entries.append(entry)


def test_parallel_parse_preserves_event_order(monkeypatch):
    class ReversedResultExecutor:
        def __init__(self, max_workers=None):
            self.max_workers = max_workers

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            return False

        def map(self, func, chunks):
            return [func(chunk) for chunk in reversed(list(chunks))]

    parser = ABITestParser()
    monkeypatch.setattr(parser, '_can_parse_parallel', lambda total: True)
    monkeypatch.setattr(abi_parser, 'PARALLEL_CHUNK_SIZE', 2)
    monkeypatch.setattr(abi_parser, 'ProcessPoolExecutor', ReversedResultExecutor)

    lines = ["Datum;Uhrzeit;Meldungsart;Ereignis;Gruppe;Melder;Zentrale"]
    for i in range(6):
        lines.append(f"21.04.2026;12:00:0{i};SCHARF;Bereich {i};{i};0;1")

    parser.parse_list(lines)

    assert [entry['uhrzeit'] for entry in parser.posted_entries] == [f"12:00:0{i}" for i in range(6)]
    assert [entry['gruppe'] for entry in parser.posted_entries] == [str(i) for i in range(6)]


def test_kein_ereignis_rows_are_ignored_serial():
    parser = ABITestParser()

    parser.parse_list([
        "Datum;Uhrzeit;Meldungsart;Ereignis;Gruppe;Melder;Zentrale",
        "21.04.2026;12:00:00;SCHARF;Bereich 1;1;0;1",
        "  .  .    ;        ;;Kein Ereignis;;;",
        "  .  .    ;        ;;Kein Ereignis;;;",
        "21.04.2026;12:00:01;UNSCHARF;Bereich 1;1;0;1",
    ])

    assert [entry['meldungsart'] for entry in parser.posted_entries] == ['SCHARF', 'UNSCHARF']


def test_kein_ereignis_rows_are_ignored_parallel(monkeypatch):
    parser = ABITestParser()
    monkeypatch.setattr(parser, '_can_parse_parallel', lambda total: True)
    monkeypatch.setattr(abi_parser, 'PARALLEL_CHUNK_SIZE', 2)

    parser.parse_list([
        "Datum;Uhrzeit;Meldungsart;Ereignis;Gruppe;Melder;Zentrale",
        "21.04.2026;12:00:00;SCHARF;Bereich 1;1;0;1",
        "  .  .    ;        ;;Kein Ereignis;;;",
        "  .  .    ;        ;;Kein Ereignis;;;",
        "21.04.2026;12:00:01;UNSCHARF;Bereich 1;1;0;1",
    ])

    assert [entry['meldungsart'] for entry in parser.posted_entries] == ['SCHARF', 'UNSCHARF']


@pytest.mark.parametrize("cpu_count, chunk_count, expected_workers", [
    (1, 10, 1),
    (2, 10, 1),
    (4, 10, 3),
    (8, 10, 7),
    (32, 99, abi_parser.PARALLEL_MAX_WORKERS_CAP),
    (8, 3, 3),
])
def test_parallel_worker_count_depends_on_cpu(monkeypatch, cpu_count, chunk_count, expected_workers):
    monkeypatch.setattr(abi_parser.os, 'process_cpu_count', lambda: cpu_count)
    monkeypatch.setattr(abi_parser.os, 'cpu_count', lambda: cpu_count)

    assert abi_parser._get_parallel_worker_count(chunk_count) == expected_workers