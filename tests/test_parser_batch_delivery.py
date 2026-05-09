# -*- coding: utf-8 -*-

from atl.devices.base import ParserBase


class FakeCmdPipe:
    def __init__(self):
        self.messages = []

    def send(self, message):
        self.messages.append(message)


class FakeEventQueue:
    def __init__(self):
        self.entries = []

    def put(self, entry):
        self.entries.append(entry)


class BatchTestParser(ParserBase):
    def parse_line(self, eventstring):
        if eventstring == 'after-flush-marker':
            assert self.event_queue.entries == []
        self.post_new_entry({'event': eventstring})


def test_parse_list_posts_events_only_after_complete_parsing():
    cmd_pipe = FakeCmdPipe()
    event_queue = FakeEventQueue()
    parser = BatchTestParser(cmd_pipe, event_queue)
    lines = [f'line-{i}' for i in range(500)] + ['after-flush-marker']

    parser.parse_list(lines)

    assert cmd_pipe.messages == ['start_gauge', 'stop_gauge']
    assert len(event_queue.entries) == 1
    assert event_queue.entries[0] == [{'event': line} for line in lines]