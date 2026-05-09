# -*- coding: utf-8 -*-
from atl.devices._Hekatron_Integral_b5evt_log import parser as b5evt_parser


class B5evtTestParser(b5evt_parser.Parser):
    def __init__(self):
        super().__init__(None, None)
        self.posted_entries = []

    def post_new_entry(self, entry):
        if isinstance(entry, list):
            self.posted_entries.extend(entry)
        else:
            self.posted_entries.append(entry)


def test_parallel_parse_preserves_reversed_event_order(monkeypatch):
    class ReversedResultExecutor:
        def __init__(self, max_workers=None):
            self.max_workers = max_workers

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_val, exc_tb):
            return False

        def map(self, func, chunks):
            return [func(chunk) for chunk in reversed(list(chunks))]

    parser = B5evtTestParser()
    monkeypatch.setattr(parser, '_can_parse_parallel', lambda total: True)
    monkeypatch.setattr(b5evt_parser, 'PARALLEL_CHUNK_SIZE', 2)
    monkeypatch.setattr(b5evt_parser, 'ProcessPoolExecutor', ReversedResultExecutor)

    lines = ['<EventBufferContentList>']
    for i in range(6):
        lines.append(
            f'<LogEntry EntryInformationType="1" MessageNumber="{i}" InternalState="0" '
            f'TimeAndDate="2026-05-08 12:00:0{i}" />'
        )
    lines.append('</EventBufferContentList>')

    parser.parse_list(lines)

    assert [entry['lognr'] for entry in parser.posted_entries] == [str(i) for i in reversed(range(6))]
    assert [entry['datum'] for entry in parser.posted_entries] == [f'2026-05-08 12:00:0{i}' for i in reversed(range(6))]
