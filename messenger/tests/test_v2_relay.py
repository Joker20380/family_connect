"""Format 2 of the closed relay: one round trip for mail, hints over an open link, and nothing changed for format 1."""
import os

import pytest
import RNS
from LXMF.LXMPeer import LXMPeer

from messenger import codec
import messenger.relay as module
from messenger.relay import ClosedRelay, PUT_PATH, Spool
from messenger.v2 import cform, mailbox, model

GET = LXMPeer.MESSAGE_GET_PATH
RECIPIENT = b'r' * 16


def blob(recipient=RECIPIENT, size=512):
    return recipient + os.urandom(size - 16)


def ids(messages):
    return [RNS.Identity.full_hash(message) for message in messages]


def test_client_and_relay_agree_on_the_protocol_constants():
    assert (mailbox.GET_PATH, mailbox.NO_ACCESS, mailbox.PUT_PATH) == (GET, LXMPeer.ERROR_NO_ACCESS, PUT_PATH)
    assert (mailbox.FORMAT, mailbox.WATCH, mailbox.HINT) == (module.SYNC_FORMAT, module.SYNC_WATCH, module.HINT)
    assert module.MIN_BLOB == cform.ENVELOPE_SHORTEST == 47 and mailbox.MAX_BLOB == module.MAX_BLOB
    assert (model.MAX_PACKED, model.MAX_AUDIO, model.MAX_TEXT) == (codec.MAX_PACKED, codec.MAX_AUDIO, codec.MAX_TEXT)
    assert {mode: model.RADIO_FRAMES[mode] for mode in codec.RADIO_FRAMES} == codec.RADIO_FRAMES


def test_sync_confirms_skips_and_never_stalls(tmp_path):
    now = [100.0]
    spool = Spool(tmp_path / 'spool', clock=lambda: now[0])
    try:
        stored = [spool.put(b's' * 16, blob()) for _ in range(5)]      # One clock value: the order is by id.
        order = sorted(stored)
        messages, remaining = spool.sync(RECIPIENT, [], [], 192, limit=2)
        assert ids(messages) == order[:2] and remaining == 3
        messages, remaining = spool.sync(RECIPIENT, [order[1]], [order[0]], 192, limit=2)
        assert ids(messages) == order[2:4] and remaining == 1          # Confirmed the first, left the second.
        messages, remaining = spool.sync(RECIPIENT, [order[1]], order[2:4], 192)
        assert ids(messages) == order[4:] and remaining == 0
        late = spool.put(b's' * 16, blob())                             # Same timestamp, any id: never stepped over.
        messages, remaining = spool.sync(RECIPIENT, [order[1]], [order[4]], 192)
        assert ids(messages) == [late] and remaining == 0
        assert ids(spool.sync(RECIPIENT, [], [late], 192)[0]) == [order[1]]
        large = spool.put(b's' * 16, blob(size=100000))
        messages, remaining = spool.sync(RECIPIENT, [], [order[1]], 1)
        assert [len(message) for message in messages] == [100000]     # The first one goes whatever the budget.
        assert spool.sync(b'x' * 16, [], [large], 192) == ([], 0) and spool.stats()['count'] == 1
        assert spool.held(b's' * 16, large) and not spool.held(b't' * 16, large) and not spool.held(b's' * 16, order[0])
        short = RECIPIENT + os.urandom(31)
        assert spool.put(b's' * 16, short) == RNS.Identity.full_hash(short)
        now[0] += 86400
        assert spool.sync(RECIPIENT, [], [], 192) == ([], 0) and not spool.held(b's' * 16, large)
        for bad in (dict(skip=[b'x']), dict(skip='x'), dict(haves=[1]), dict(haves=[bytes(32)] * 65), dict(budget=0),
                    dict(budget=193), dict(budget='1'), dict(limit=0)):
            arguments = dict(dict(skip=[], haves=[], budget=192, limit=16), **bad)
            with pytest.raises(ValueError):
                spool.sync(RECIPIENT, arguments['skip'], arguments['haves'], arguments['budget'], arguments['limit'])
        with pytest.raises(ValueError):
            spool.put(b's' * 16, RECIPIENT + os.urandom(30))
    finally:
        spool.close()


class Link:
    def __init__(self, name):
        self.link_id, self.status, self.closed = name, RNS.Link.ACTIVE, None

    def set_link_closed_callback(self, callback):
        self.closed = callback


@pytest.fixture
def relay(tmp_path, monkeypatch):
    captured, hints = {}, []

    class Destination:
        IN = SINGLE = ALLOW_ALL = 0

        def __init__(self, *args):
            pass

        def register_request_handler(self, path, callback, **options):
            captured[path] = callback

        def set_link_established_callback(self, callback):
            captured['established'] = callback

    members = [RNS.Identity() for _ in range(3)]
    public = [member.get_public_key() for member in members]
    derive = module.address
    mapped = {key: derive(key) for key in public}
    monkeypatch.setattr(module, 'address', lambda key: mapped[key])
    monkeypatch.setattr(RNS, 'Destination', Destination)

    class Packet:
        def __init__(self, link, data):
            self.link, self.data = link, data

        def send(self):
            if self.link.link_id == 'broken':
                raise OSError('link is gone')
            hints.append((self.link.link_id, self.data))
    monkeypatch.setattr(RNS, 'Packet', Packet)
    clock = [1000.0]
    monkeypatch.setattr(module.time, 'monotonic', lambda: clock[0])
    spool = Spool(tmp_path / 'spool')
    result = ClosedRelay(RNS.Identity(), spool, allowed_public=public[:2], watch_limit=3)
    result.test = dict(members=members, address=[mapped[key] for key in public], hints=hints, clock=clock,
                       captured=captured)
    yield result
    spool.close()


def test_mailbox_request_of_format_2_in_one_round_trip(relay):
    alice, bob, stranger = relay.test['members']
    address = relay.test['address']
    request = relay.test['captured'][GET]
    assert set(relay.test['captured']) == {PUT_PATH, GET, 'established'}

    def put(who, data):
        return request(PUT_PATH, data, None, 'put-link', who, 0)
    first, second = blob(address[1]), blob(address[1], 47)
    assert put(alice, first) == ['stored', RNS.Identity.full_hash(first)]
    assert put(alice, second) == ['stored', RNS.Identity.full_hash(second)]
    assert put(alice, blob(address[1], 46)) == ['rejected'] and put(alice, blob(address[2])) == ['rejected']
    answer = request(GET, [None, None, 192, 0], None, 'b1', bob, 0)
    assert answer[0] == 2 and sorted(answer[1], key=len) == [second, first] and answer[2:] == [0, False]
    assert request(GET, [None, None, 192, 0], None, 'a1', alice, 0) == [2, [], 0, False]
    assert request(GET, [[RNS.Identity.full_hash(first)], [RNS.Identity.full_hash(second)], 192, 0], None, 'b1', bob,
                   0) == [2, [], 0, False]
    assert relay.spool.stats()['count'] == 1
    # The sender asks whether its large ciphertext is still held instead of uploading it again.
    held = RNS.Identity.full_hash(first)
    assert put(alice, held) == ['held', held] and put(bob, held) == ['absent', held]
    assert request(GET, [None, [held], 192, 0], None, 'b1', bob, 0) == [2, [], 0, False] and put(alice, held) == ['absent', held]
    for who in (None, stranger):
        assert request(GET, [None, None, 192, 0], None, 'x', who, 0) == LXMPeer.ERROR_NO_ACCESS
        assert put(who, held) == LXMPeer.ERROR_NO_ACCESS
    for bad in ([None, None, 192, 2], [None, None, 192, None], [None, None, 0, 0], [[b'x'], None, 192, 0],
                ['skip', None, 192, 0], [None, [bytes(32)] * 65, 192, 0]):
        assert request(GET, bad, None, 'b1', bob, 0) == LXMPeer.ERROR_NO_ACCESS
    # The requests of the first format are answered as before.
    third = blob(address[1])
    put(alice, third)
    listed = request(GET, [None, None], None, 'b1', bob, 0)
    assert listed == [RNS.Identity.full_hash(third)] and request(GET, [listed, [], 192], None, 'b1', bob, 0) == [third]
    assert request(GET, [None, listed], None, 'b1', bob, 0) == [] and relay.spool.stats()['count'] == 0
    assert relay.respond(GET, [None, None], None, bob, 0) == []


def test_hint_reaches_watching_links_after_the_commit_and_is_not_repeated_needlessly(relay):
    alice, bob, _ = relay.test['members']
    address, hints, clock = relay.test['address'], relay.test['hints'], relay.test['clock']
    request, established = relay.test['captured'][GET], relay.test['captured']['established']
    links = {name: Link(name) for name in ('b1', 'b2', 'b3', 'a1', 'a2', 'broken')}
    for link in links.values():
        established(link)

    def put(data):
        return request(PUT_PATH, data, None, 'a1', alice, 0)

    def watch(name, who=bob):
        return request(GET, [None, None, 192, 1], None, name, who, 0)
    assert request(GET, [None, None, 192, 1], None, 'unknown-link', bob, 0)[3] is False
    assert watch('b1')[3] is True and request(GET, [None, None, 192, 0], None, 'b2', bob, 0)[3] is False
    put(blob(address[1]))
    assert hints == [('b1', b'\x01')]
    put(blob(address[1]))
    assert len(hints) == 1                              # Told already; quiet until the owner asks or two seconds pass.
    clock[0] += 2.1
    put(blob(address[1]))
    assert len(hints) == 2
    assert len(watch('b1')[1]) == 3                     # The owner asked: the next mail is announced at once.
    put(blob(address[1]))
    assert len(hints) == 3
    clock[0] += 5
    assert watch('b2')[3] is True
    put(blob(address[1], 47))
    assert sorted(hints[3:]) == [('b1', b'\x01'), ('b2', b'\x01')]
    # A third link of the same owner replaces the oldest one; an inactive or broken link is passed over.
    assert watch('b3')[3] is True and sorted(relay.watchers[address[1]]) == ['b2', 'b3']
    links['b2'].status = RNS.Link.CLOSED
    clock[0] += 5
    del hints[:]
    put(blob(address[1], 48))
    assert hints == [('b3', b'\x01')]
    assert watch('a1', alice)[3] is True and watch('a2', alice)[3] is False     # The node's limit of watchers.
    links['b3'].closed(links['b3'])
    assert sorted(relay.watchers[address[1]]) == ['b2'] and 'b3' not in relay.links
    assert watch('broken', alice)[3] is True
    clock[0] += 5
    del hints[:]
    assert request(PUT_PATH, blob(address[0]), None, 'b1', bob, 0)[0] == 'stored'
    assert hints == [('a1', b'\x01')]                   # The broken link raised and nobody noticed.
    for link in list(links.values()):
        if link.closed is not None:
            link.closed(link)
    assert relay.watchers == {} and relay.links == {}


def test_membership_and_node_limits_are_read_on_every_request(tmp_path, relay):
    alice, bob, carol = relay.test['members']
    address = relay.test['address']
    request = relay.test['captured'][GET]

    class Membership:
        active = []

        def keys(self):
            return list(self.active)
    relay.membership = Membership()
    assert request(GET, [None, None, 192, 0], None, 'c', carol, 0) == LXMPeer.ERROR_NO_ACCESS
    Membership.active = [carol.get_public_key()]
    assert request(GET, [None, None, 192, 0], None, 'c', carol, 0) == [2, [], 0, False]
    assert request(PUT_PATH, blob(address[2]), None, 'a', alice, 0)[0] == 'stored'
    assert len(request(GET, [None, None, 192, 0], None, 'c', carol, 0)[1]) == 1
    Membership.active = []
    assert request(GET, [None, None, 192, 0], None, 'c', carol, 0) == LXMPeer.ERROR_NO_ACCESS
    assert request(PUT_PATH, blob(address[2]), None, 'a', alice, 0) == ['rejected']
    with pytest.raises(ValueError):
        ClosedRelay(RNS.Identity(), relay.spool, allowed_public=[alice.get_public_key()], watch_limit=-1)


def test_a_path_request_that_rns_takes_for_unanswered_is_forgotten(monkeypatch):
    class Destination:
        hash = b'n' * 16
    # What the repair reaches into is there in the RNS that the node runs with; the live tests show what it is for.
    assert type(RNS.Transport.inflight_path_requests) is dict and RNS.Transport.inflight_path_requests_lock is not None
    waiting = {b'n' * 16: 1.0, b'o' * 16: 2.0}
    monkeypatch.setattr(RNS.Transport, 'inflight_path_requests', waiting)
    assert module.forget_unanswered(Destination()) is True
    assert waiting == {b'o' * 16: 2.0}
    assert module.forget_unanswered(Destination()) is True
    # A stand-in destination of a test has no address: nothing to forget, and no thread that keeps forgetting.
    assert module.forget_unanswered(object()) is False
    assert waiting == {b'o' * 16: 2.0}
    # An RNS that keeps no such table has nothing to forget either.
    monkeypatch.delattr(RNS.Transport, 'inflight_path_requests')
    assert module.forget_unanswered(Destination()) is False
