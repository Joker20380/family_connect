"""The mailbox of the v2 core where an answer is late, lost or never comes, and where time runs out.

The link is a stand-in here, so that every delay is set by the test; the live
tests cover the same code over real RNS links.
"""
import socket
import struct
import threading
import time
from types import SimpleNamespace

import pytest
import RNS

from messenger.v2.mailbox import Mailbox, MailboxError, _Session


class Link:
    """What the mailbox uses of an RNS link. Each asking takes the next entry of ``answers``:
    ``(begins, ends, value)`` in seconds from the asking, None for what never happens."""
    status = RNS.Link.ACTIVE
    rtt = .01

    def __init__(self, *answers, packet=None):
        self.answers, self.asked, self.packet = list(answers), [], packet

    def request(self, path, data=None, response_callback=None, failed_callback=None, progress_callback=None,
                timeout=None, max_response_size=None):
        receipt = SimpleNamespace(response=None)
        if self.packet is not None:     # As RNS marks a request: sent as one packet, or as a transfer of many.
            receipt.packet_receipt = object() if self.packet else None
        begins, ends, value = self.answers.pop(0) if self.answers else (None, None, None)
        self.asked.append((path, data))

        def answer():
            if begins is not None:
                time.sleep(begins)
                progress_callback(receipt)
            if ends is not None:
                time.sleep(ends - (begins or 0))
                receipt.response = value
                response_callback(receipt)

        threading.Thread(target=answer, daemon=True).start()
        return receipt


@pytest.fixture
def mailbox(monkeypatch):
    monkeypatch.setattr(Mailbox, 'SIGN', .4)
    monkeypatch.setattr(Mailbox, 'SPARE', .5)
    return Mailbox(SimpleNamespace(), RNS.Identity().get_public_key())


def session(link, *, kept):
    result = _Session('ROUTE')
    result.link, result.probe = link, kept
    return result


def ask(mailbox, link, *, kept, timeout=5, **options):
    started = time.monotonic()
    try:
        return mailbox._request(session(link, kept=kept), [None], started + timeout, threading.Event(), **options)
    finally:
        link.took = time.monotonic() - started


@pytest.mark.parametrize('kept', [True, False])
def test_an_answer_that_has_begun_may_take_what_is_left_of_the_exchange(mailbox, kept):
    # A file that waits in the mailbox: its first part comes at once, the whole of it long after the short limit.
    link = Link((.05, .9, ['mail']))
    assert ask(mailbox, link, kept=kept) == ['mail']
    assert link.took >= .9 and len(link.asked) == 1


@pytest.mark.parametrize('kept', [True, False])
def test_an_answer_that_was_lost_is_asked_for_once_more_over_the_same_link(mailbox, kept):
    link = Link((None, None, None), (None, .05, ['stored']))
    assert ask(mailbox, link, kept=kept, path='/put') == ['stored']
    assert .2 <= link.took < 1.5 and link.asked == [('/put', [None])] * 2
    # A node that is only slow answers the first asking after all: whichever answer comes first is taken.
    link = Link((None, .3, ['first']), (None, 1.5, ['second']))
    assert ask(mailbox, link, kept=kept) == ['first']
    assert link.took < 1.5 and len(link.asked) == 2


def test_a_kept_link_that_shows_no_sign_of_an_answer_is_taken_for_dead(mailbox):
    link = Link()
    with pytest.raises(MailboxError, match='^request_failed$'):
        ask(mailbox, link, kept=True)
    assert .4 <= link.took < 2 and len(link.asked) == 2


def test_a_new_link_without_an_answer_costs_the_exchange_and_two_askings(mailbox):
    link = Link()
    with pytest.raises(MailboxError, match='^timeout$'):
        ask(mailbox, link, kept=False, timeout=1)
    assert 1 <= link.took < 2.5 and len(link.asked) == 2


@pytest.mark.parametrize('kept', [True, False])
def test_a_request_of_many_packets_is_asked_once_and_waits_for_the_exchange(mailbox, kept):
    link = Link((None, .8, ['stored']), packet=False)
    assert ask(mailbox, link, kept=kept, small=False) == ['stored']
    assert len(link.asked) == 1
    link = Link(packet=False)
    with pytest.raises(MailboxError, match='^timeout$'):
        ask(mailbox, link, kept=kept, small=False, timeout=.8)
    assert link.took >= .8 and len(link.asked) == 1


def test_what_left_in_one_packet_counts_as_such_whatever_the_caller_expected(mailbox):
    # A link with a large MTU carries in one packet what the caller took for a transfer of many.
    link = Link((None, None, None), (None, .05, ['stored']), packet=True)
    assert ask(mailbox, link, kept=False, small=False) == ['stored']
    assert link.took < 1.5 and len(link.asked) == 2
    link = Link(packet=True)
    with pytest.raises(MailboxError, match='^request_failed$'):
        ask(mailbox, link, kept=True, small=False)
    assert link.took < 2 and len(link.asked) == 2


def test_a_link_that_closes_ends_the_request_at_once(mailbox):
    link = Link()
    threading.Timer(.1, lambda: setattr(link, 'status', RNS.Link.CLOSED)).start()
    with pytest.raises(MailboxError, match='^request_failed$'):
        ask(mailbox, link, kept=False)
    assert link.took < .3 and len(link.asked) == 1


def test_a_request_is_not_sent_once_the_exchange_is_over_or_cancelled(mailbox):
    link = Link()
    with pytest.raises(MailboxError, match='^timeout$'):
        mailbox._request(session(link, kept=False), [None], time.monotonic(), threading.Event())
    cancelled = threading.Event()
    cancelled.set()
    with pytest.raises(MailboxError, match='^cancelled$'):
        mailbox._request(session(link, kept=False), [None], time.monotonic() + 5, cancelled)
    assert link.asked == []


def routed(mailbox, *routes):
    return Mailbox(mailbox.core, RNS.Identity().get_public_key(), runtime=object(), routes=list(routes))


def test_a_further_route_is_started_only_with_time_for_it(mailbox):
    calls = []

    def refuses(deadline, cancel):
        calls.append('REFUSES')
        raise OSError('refused')

    def uses_its_share(deadline, cancel):
        calls.append('SLOW')
        time.sleep(max(0, deadline - time.monotonic()) + .05)
        raise OSError('nothing')

    # A route that fails at once leaves the rest of the exchange to the next one.
    both = routed(mailbox, ('REFUSES', refuses), ('SLOW', uses_its_share))
    with pytest.raises(MailboxError, match='^unavailable$'):
        both.exchange(timeout=.8)
    assert both.attempted == calls == ['REFUSES', 'SLOW'] and set(both._failed) == {'REFUSES', 'SLOW'}
    # One that used up its half leaves less than a route needs: the next is neither asked nor counted as failed.
    del calls[:]
    late = routed(mailbox, ('SLOW', uses_its_share), ('REFUSES', refuses))
    started = time.monotonic()
    with pytest.raises(MailboxError, match='^unavailable$'):
        late.exchange(timeout=.8)
    assert late.attempted == calls == ['SLOW'] and set(late._failed) == {'SLOW'}
    assert time.monotonic() - started < .8


def test_an_endpoint_that_says_nothing_costs_its_share_and_the_next_route_has_its_turn(mailbox, chat_runtime):
    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    listener.listen(1)
    taken = []

    def silent(deadline, cancel):
        sock = socket.create_connection(listener.getsockname(), timeout=2)
        taken.append(listener.accept()[0])      # It takes the connection and never says a word of RNS.
        return sock

    def refuses(deadline, cancel):
        raise OSError('refused')

    baseline = list(RNS.Transport.interfaces)
    carrier = Mailbox(mailbox.core, RNS.Identity().get_public_key(), runtime=chat_runtime,
                      routes=[('SILENT', silent), ('REFUSES', refuses)])
    try:
        started = time.monotonic()
        with pytest.raises(MailboxError, match='^unavailable$'):
            carrier.exchange(timeout=2.4)
        # Half of the exchange for the first of two routes, then the second one at once.
        assert 1.2 <= time.monotonic() - started < 2.4
        assert carrier.attempted == ['SILENT', 'REFUSES'] and len(taken) == 1
        assert RNS.Transport.interfaces == baseline     # Nothing of the silent route is left in the runtime.
    finally:
        for sock in (listener, *taken):
            sock.close()


def test_the_way_is_asked_for_again_but_not_when_the_time_is_almost_up(mailbox, chat_runtime, monkeypatch):
    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    listener.listen(1)
    taken, asked, request_path = [], [], RNS.Transport.request_path

    def silent(deadline, cancel):
        sock = socket.create_connection(listener.getsockname(), timeout=2)
        taken.append(listener.accept()[0])
        return sock

    def recorded(*arguments, **options):
        asked.append(time.monotonic())
        return request_path(*arguments, **options)

    monkeypatch.setattr(RNS.Transport, 'request_path', recorded)
    carrier = Mailbox(mailbox.core, RNS.Identity().get_public_key(), runtime=chat_runtime, routes=[('SILENT', silent)])
    try:
        started = time.monotonic()
        with pytest.raises(MailboxError, match='^timeout$'):
            carrier.exchange(timeout=3.2)
        ended = time.monotonic()
        # At once, and a second and a half later. The next request was due two tenths of a second before the end: a
        # node that gets to it when the client has hung up never answers it, and RNS then keeps every client waiting.
        assert len(asked) == 2 and asked[0] - started < .5 and asked[1] - asked[0] >= Mailbox.ASK
        assert ended - asked[1] >= Mailbox.ANSWER
    finally:
        for sock in (listener, *taken):
            sock.close()


def test_an_endpoint_that_takes_the_connection_and_drops_it_is_a_route_that_failed(mailbox, chat_runtime):
    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    listener.listen(1)

    def dropped(deadline, cancel):
        sock = socket.create_connection(listener.getsockname(), timeout=2)
        taken = listener.accept()[0]
        # A reset, as the system sends it for a node that went away with the connection in its hands.
        taken.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
        taken.close()
        end = time.monotonic() + 2
        while time.monotonic() < end:       # The reset has arrived once the socket no longer names its peer.
            try:
                sock.getpeername()
            except OSError:
                return sock
            time.sleep(.005)
        raise AssertionError('The reset did not arrive')

    def refuses(deadline, cancel):
        raise OSError('refused')

    baseline = list(RNS.Transport.interfaces)
    try:
        alone = Mailbox(mailbox.core, RNS.Identity().get_public_key(), runtime=chat_runtime, routes=[('DROPPED', dropped)])
        with pytest.raises(MailboxError, match='^unavailable$'):
            alone.exchange(timeout=2.4)
        # With a second route the exchange goes on to it at once.
        both = Mailbox(mailbox.core, RNS.Identity().get_public_key(), runtime=chat_runtime,
                       routes=[('DROPPED', dropped), ('REFUSES', refuses)])
        started = time.monotonic()
        with pytest.raises(MailboxError, match='^unavailable$'):
            both.exchange(timeout=2.4)
        assert both.attempted == ['DROPPED', 'REFUSES'] and set(both._failed) == {'DROPPED', 'REFUSES'}
        assert time.monotonic() - started < 1.2
        assert RNS.Transport.interfaces == baseline
    finally:
        listener.close()
