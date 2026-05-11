# -*- coding: utf-8 -*-
from atl.devices._Hekatron_Integral_revi import parser as revi_parser


class ReviTestParser(revi_parser.Parser):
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

    parser = ReviTestParser()
    monkeypatch.setattr(parser, '_can_parse_parallel', lambda total: True)
    monkeypatch.setattr(revi_parser, 'PARALLEL_CHUNK_SIZE', 2)
    monkeypatch.setattr(revi_parser, 'ProcessPoolExecutor', ReversedResultExecutor)

    lines = ['<Revision><ArrRevisionEntry>']
    for i in range(6):
        lines.append(
            f'<RevisionEntry Typ="Meldergruppe" TopAdresse="{i}" ElementNumber="{i}" '
            f'IndicatorNumber="0" Slave="BMZ" State="Alarm Geprüft" Start="2026-05-08 12:00:0{i}" />'
        )
    lines.append('</ArrRevisionEntry></Revision>')

    parser.parse_list(lines)

    assert [entry['topadresse'] for entry in parser.posted_entries] == [str(i) for i in range(6)]
    assert [entry['datum'] for entry in parser.posted_entries] == [f'2026-05-08 12:00:0{i}' for i in range(6)]
