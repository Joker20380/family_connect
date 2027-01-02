"""A computer without a direct path must not enter a new video meeting for every look into the mailbox."""
import base64
from contextlib import contextmanager
import threading

import pytest

from provisioning import chat_bridge
from provisioning.chat_bridge import ChatBridge
from provisioning import chat_bridge_protocol as wire


class Stand:
    def __init__(self, monkeypatch, *, fails=False):
        self.now, self.prepared, self.fails = 1000.0, 0, fails
        self.bridge = ChatBridge('0' * 32, _paths=[])
        self.bridge.configure(lambda: {'material': 'x'})
        self.bridge._clock = lambda: self.now
        monkeypatch.setattr(self.bridge, '_connection', self.connection)
        monkeypatch.setattr(self.bridge, '_request', self.request)
        monkeypatch.setattr(self.bridge, '_complete_control', lambda *a: None)
        monkeypatch.setattr(wire, 'receive_socket', lambda connection: object.__new__(Channel))

    @contextmanager
    def connection(self, path, deadline, cancel=None):
        yield object()

    def request(self, connection, action, deadline, *, _route=None, **fields):
        if action == 'prepare':
            self.prepared += 1
            if self.fails:
                raise wire.BridgeError()
        return {'status': 200, 'data': base64.b64encode(b'{}').decode()}

    def look(self):
        try:
            self.bridge.open_service_mailbox(self.now + 10, threading.Event())
            return True
        except wire.BridgeError as error:
            assert error.code == 'UNAVAILABLE'
            return False


class Channel:
    def close(self):
        pass


def test_looks_within_one_stay_share_it_and_the_next_stay_waits(monkeypatch):
    stand = Stand(monkeypatch)
    assert stand.look() and stand.look()
    stand.now += chat_bridge.SERVICE_STAY - 1
    assert stand.look() and stand.prepared == 3
    # the stay is over: a day of looking every twenty seconds in the background
    starts = []
    for _ in range(24 * 180):
        stand.now += 20
        before = stand.bridge._stay_began
        stand.look()
        if stand.bridge._stay_began != before:
            starts.append(stand.now)
    assert 44 <= len(starts) <= 48                    # a stay each half hour, not each look
    assert stand.prepared <= 3 + len(starts) * 5


def test_on_screen_the_wait_is_shorter_and_sending_does_not_wait(monkeypatch):
    stand = Stand(monkeypatch)
    assert stand.look()
    stand.now += chat_bridge.SERVICE_GAP_SEEN + 1
    assert stand.look() is False                      # in the background five minutes are not enough
    stand.bridge.seen = True
    assert stand.look()
    stand.now += chat_bridge.SERVICE_STAY + 1
    assert stand.look() is False
    stand.bridge.urge()
    assert stand.look()
    stand.now += chat_bridge.SERVICE_STAY + 1
    assert stand.look() is False                      # one urge opens one stay


def test_stays_that_bring_nothing_come_less_and_less_often(monkeypatch):
    stand = Stand(monkeypatch, fails=True)
    starts = []
    for _ in range(24 * 360):                         # a day, a try every ten seconds
        before = stand.bridge._stay_began
        stand.look()
        if stand.bridge._stay_began != before:
            starts.append(stand.now)
        stand.now += 10
    gaps = [b - a for a, b in zip(starts, starts[1:])]
    assert gaps == sorted(gaps) and gaps[0] >= chat_bridge.SERVICE_GAP_AWAY * 2
    assert max(gaps) <= chat_bridge.SERVICE_GAP_MOST + 10 and len(starts) <= 8
    stand.fails = False
    stand.now = starts[-1] + chat_bridge.SERVICE_GAP_MOST + 1
    assert stand.look()
    stand.now += chat_bridge.SERVICE_GAP_AWAY + 1
    assert stand.look()                               # after a stay that worked the usual wait is back


def test_request_route_counts_as_a_stay_that_worked(monkeypatch):
    stand = Stand(monkeypatch)
    reply = stand.bridge.request('/x', b'{}', 10)
    assert reply.route == 'SERVICE_ONLY' and stand.bridge._stay_worked
    stand.now += chat_bridge.SERVICE_STAY + 1
    with pytest.raises(wire.BridgeError):
        stand.bridge.request('/x', b'{}', 10)
    assert stand.prepared == 1
