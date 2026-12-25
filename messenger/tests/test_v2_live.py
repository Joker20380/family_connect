"""The v2 core between real processes over local RNS links: the node, kept links, hints, routes, restarts."""
import json
import os
import socket
import time

import pytest

from messenger.tests.test_offline import Peer


def wait_for(predicate, timeout=30, pause=.05):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(pause)
    raise AssertionError('The v2 live condition timed out')


class Stand:
    """One node and its clients; identities exist before the node starts, as its allow-list needs them."""

    def __init__(self, tmp_path, names, *, first_core=()):
        from messenger.v2.core import Core
        from messenger.v2.store import Store
        self.root, self.peers, self.public, self.address = tmp_path, [], {}, {}
        for name in names:
            root = tmp_path / name
            root.mkdir(mode=0o700)
            key = os.urandom(32)
            with os.fdopen(os.open(root / 'synthetic.key', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as file:
                file.write(key)
            if name in first_core:
                from messenger.chat import Chat
                from messenger.store import Store as FirstStore
                store = FirstStore(root / 'chat', key)
                public = Chat(store).public
            else:
                store = Store(root / 'chat', key, create=True)
                public = Core(store, create_identity=True).public
            store.close()
            from messenger.v2 import lform
            self.public[name], self.address[name] = public.hex(), lform.address(public).hex()
        self.allow = tmp_path / 'allowed.json'
        self.allow.write_text(json.dumps(list(self.public.values())))
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            self.port = probe.getsockname()[1]

    def start(self, role, name, *, script='v2_peer.py'):
        peer = Peer(role, self.root / name, self.port, script=script, extra=[str(self.allow)])
        self.peers.append(peer)
        return peer

    def client(self, name, node, *, role='client', trust=(), limits=None, **relay):
        peer = self.start(role, name)
        assert peer.info['public'] == self.public[name]
        for other in trust:
            peer.call('trust', public=self.public[other])
        assert peer.call('relay', public=node.info['public'], **relay) is True
        assert peer.call('delivery', limits=limits or {}) is True
        assert peer.call('lifecycle', online=True, foreground=True) is True
        return peer

    def close(self):
        for peer in self.peers:
            peer.close()


@pytest.fixture
def stand(tmp_path):
    stands = []

    def make(names, **options):
        stands.append(Stand(tmp_path, names, **options))
        return stands[-1]
    yield make
    for item in stands:
        item.close()


def texts(peer, other):
    return [[message['text'], message['status']] for message in peer.call('history', peer=other)]


def settled(peer):
    state = peer.call('state')
    return state['result'] is not None and not state['running'] and not state['pending']


def test_kept_link_delivers_at_once_and_is_silent_when_idle(stand):
    bench = stand(['alice', 'bob'])
    node = bench.start('node', 'node')
    alice = bench.client('alice', node, trust=['bob'])
    bob = bench.client('bob', node, trust=['alice'])
    wait_for(lambda: node.call('stats')['watchers'] == 2)
    first = alice.call('queue', peer=bench.address['bob'], text='Привет')
    wait_for(lambda: texts(bob, bench.address['alice']) == [['Привет', 'received']])
    wait_for(lambda: texts(alice, bench.address['bob']) == [['Привет', 'recipient_stored']])
    assert alice.call('contact', peer=bench.address['bob'])['v2'] is True
    wait_for(lambda: node.call('stats')['count'] == 0 and settled(alice) and settled(bob))

    # No timer is involved from here on: the node tells the recipient, and the answer comes the same way.
    started = time.monotonic()
    alice.call('queue', peer=bench.address['bob'], text='ещё одно')
    wait_for(lambda: len(texts(bob, bench.address['alice'])) == 2, timeout=5, pause=.01)
    wait_for(lambda: texts(alice, bench.address['bob'])[1] == ['ещё одно', 'recipient_stored'], timeout=5, pause=.01)
    assert time.monotonic() - started < 1.9, 'delivery and its receipt must not wait for a mailbox poll'
    bob.call('queue', peer=bench.address['alice'], text='ответ')
    wait_for(lambda: texts(alice, bench.address['bob'])[-1] == ['ответ', 'received'], timeout=5, pause=.01)
    wait_for(lambda: node.call('stats')['count'] == 0 and settled(alice) and settled(bob)
             and not alice.call('outbox') and not bob.call('outbox'))

    before = [peer.call('state')['attempts'] for peer in (alice, bob)], alice.call('metrics')
    time.sleep(3)
    after = [peer.call('state')['attempts'] for peer in (alice, bob)], alice.call('metrics')
    assert after[0] == before[0], 'an idle client with a watching link must not ask the node anything'
    assert after[1]['tx'] - before[1]['tx'] < 200
    state = alice.call('state')
    assert state['connected'] and state['watching'] and state['failures'] == 0 and state['error'] is None
    assert first == alice.call('history', peer=bench.address['bob'])[0]['id']
    assert alice.call('close') is True and bob.call('close') is True
    wait_for(lambda: node.call('stats')['links'] == 0)


def test_node_of_the_first_format_is_polled_and_takes_padded_envelopes(stand):
    bench = stand(['alice', 'bob'])
    node = bench.start('node1', 'node')
    alice = bench.client('alice', node, trust=['bob'])
    bob = bench.client('bob', node, trust=['alice'])
    for text in ('раз', 'два'):
        alice.call('queue', peer=bench.address['bob'], text=text)
    wait_for(lambda: texts(bob, bench.address['alice']) == [['раз', 'received'], ['два', 'received']])
    wait_for(lambda: texts(alice, bench.address['bob']) == [['раз', 'recipient_stored'], ['два', 'recipient_stored']])
    # Both sides know each other's core now, so this one travels in the compact form, padded for this node.
    bob.call('queue', peer=bench.address['alice'], text='ок')
    wait_for(lambda: texts(alice, bench.address['bob'])[-1] == ['ок', 'received'])
    wait_for(lambda: texts(bob, bench.address['alice'])[-1] == ['ок', 'recipient_stored'])
    state = alice.call('state')
    assert (state['connected'], state['watching'], state['failures']) == (True, False, 0), state
    stats = node.call('stats')
    assert stats['watchers'] == 0
    wait_for(lambda: node.call('stats')['count'] == 0)


@pytest.mark.parametrize('role', ['node', 'node1'])
def test_in_the_background_the_link_is_kept_only_where_the_node_hints(stand, role):
    """What an application does while no window shows the messenger."""
    bench = stand(['alice', 'bob'])
    node = bench.start(role, 'node')
    alice = bench.client('alice', node, trust=['bob'], limits=dict(idle_poll=2))
    bob = bench.client('bob', node, trust=['alice'])
    assert alice.call('lifecycle', hinted_only=True) is True
    wait_for(lambda: settled(alice) and alice.call('state')['connected'] is (role == 'node'))
    state = alice.call('state')
    assert (state['connected'], state['watching'], state['error']) == (role == 'node', role == 'node', None), state
    bob.call('queue', peer=bench.address['alice'], text='в фоне')
    if role == 'node':
        # The node tells the recipient over the kept link: no timer is involved.
        wait_for(lambda: texts(alice, bench.address['bob']) == [['в фоне', 'received']], timeout=1.9, pause=.01)
    else:
        # Nothing to listen to on a link to this node: it is let go, and the mailbox is asked on schedule.
        wait_for(lambda: texts(alice, bench.address['bob']) == [['в фоне', 'received']])
        wait_for(lambda: settled(alice) and not alice.call('state')['connected'])
        wait_for(lambda: node.call('stats')['links'] <= 1)
    # A window shows the messenger again: the link stays whatever the node can do.
    assert alice.call('lifecycle', hinted_only=False) is True
    wait_for(lambda: settled(alice) and alice.call('state')['connected'])
    assert alice.call('close') is True and bob.call('close') is True


def test_routes_fail_over_the_runtime_is_shared_and_a_restarted_node_is_found_again(stand):
    bench = stand(['alice', 'bob'])
    node = bench.start('node', 'node')
    limits = dict(retry=.5, idle_poll=2)
    alice = bench.client('alice', node, role='routed', trust=['bob'], limits=limits, routes=['BROKEN', 'DIRECT'])
    bob = bench.client('bob', node, role='routed', trust=['alice'], limits=limits)
    alice.call('queue', peer=bench.address['bob'], text='по запасному маршруту')
    wait_for(lambda: texts(bob, bench.address['alice']) == [['по запасному маршруту', 'received']])
    wait_for(lambda: texts(alice, bench.address['bob']) == [['по запасному маршруту', 'recipient_stored']])
    # The route is that of an exchange that has ended, and the first one of Bob may still be going on with the
    # message in his history.
    wait_for(lambda: settled(alice) and settled(bob))
    assert alice.call('state')['route'] == 'DIRECT' and bob.call('state')['route'] == 'DIRECT'

    # A control channel asks for the one session of the runtime: the idle mailbox lets go and comes back.
    wait_for(lambda: settled(alice) and alice.call('state')['watching'])
    assert alice.call('lock') is True
    assert alice.call('state')['connected'] is False
    wait_for(lambda: alice.call('state')['watching'])
    bob.call('queue', peer=bench.address['alice'], text='после паузы')
    wait_for(lambda: texts(alice, bench.address['bob'])[-1] == ['после паузы', 'received'])

    # The node goes away and comes back with its spool; nobody tells the clients.
    wait_for(lambda: node.call('stats')['count'] == 0)
    node.close()
    bench.peers.remove(node)
    queued = alice.call('queue', peer=bench.address['bob'], text='пока узла нет')
    wait_for(lambda: alice.call('state')['failures'] > 0)
    assert texts(alice, bench.address['bob'])[-1] == ['пока узла нет', 'queued']
    node = bench.start('node', 'node')
    wait_for(lambda: texts(bob, bench.address['alice'])[-1] == ['пока узла нет', 'received'])
    wait_for(lambda: texts(alice, bench.address['bob'])[-1] == ['пока узла нет', 'recipient_stored'])
    assert [item for item in alice.call('outbox') if item['id'] == queued] == []
    wait_for(lambda: alice.call('state')['watching'] and bob.call('state')['watching'])
    assert alice.call('state')['failures'] == 0


def test_a_request_that_comes_before_a_starting_node_has_its_mailbox_shuts_nobody_out(stand):
    bench = stand(['alice', 'bob'])
    node = bench.start('node', 'node')
    public = node.info['public']
    node.close()
    bench.peers.remove(node)
    alice, bob = bench.start('routed', 'alice'), bench.start('routed', 'bob')
    for peer in (alice, bob):
        assert peer.call('relay', public=public) is True

    # RNS of a starting node listens before the node can register its mailbox. Alice asks for the way in between, as
    # any client may, and nothing answers her.
    node = bench.start('held', 'node')
    assert node.info == {'listening': True}
    assert alice.call('exchange', timeout=3) == {'error': 'timeout'}
    assert node.call('open') == {'public': public}

    # RNS 1.5.1 would now drop every request for the way to this node for 45 seconds from the first one, as a repeat:
    # those of Bob, who has not asked before, and those of Alice.
    for peer in (bob, alice):
        started = time.monotonic()
        result = peer.call('exchange', timeout=12)
        assert 'error' not in result and result['route'] == 'DIRECT', result
        assert time.monotonic() - started < 8


def test_a_client_that_hangs_up_before_the_node_gets_to_its_request_shuts_nobody_out(stand):
    bench = stand(['alice', 'bob'])
    node = bench.start('node', 'node')
    alice, bob = bench.start('routed', 'alice'), bench.start('routed', 'bob')
    for peer in (alice, bob):
        assert peer.call('relay', public=node.info['public']) is True

    # The node gets to the request of Alice a second and a half after it has arrived, as a machine with much to do
    # may. By then she has given up and hung up, and RNS drops what came from a connection that is gone.
    assert node.call('busy', seconds=1.5) is True
    assert alice.call('exchange', timeout=.5) == {'error': 'timeout'}

    # RNS 1.5.1 would go on waiting for the answer to that request for 45 seconds and take every other request for
    # the way to this node for a repeat of it.
    for peer in (bob, alice):
        started = time.monotonic()
        result = peer.call('exchange', timeout=12)
        assert 'error' not in result and result['route'] == 'DIRECT', result
        assert time.monotonic() - started < 8



def test_burst_voice_and_the_largest_file_arrive_in_order(stand):
    bench = stand(['alice', 'bob'])
    node = bench.start('node', 'node')
    alice = bench.client('alice', node, trust=['bob'])
    bob = bench.client('bob', node, trust=['alice'])
    alice.call('queue', peer=bench.address['bob'], text='0')
    wait_for(lambda: texts(alice, bench.address['bob']) == [['0', 'recipient_stored']])
    wait_for(lambda: alice.call('contact', peer=bench.address['bob'])['files'])
    # More at once than the node admits in a burst (four, then one a second).
    for index in range(1, 8):
        alice.call('queue', peer=bench.address['bob'], text=str(index))
    voice = os.urandom(8 * 50)                    # Two seconds of Codec2 1600.
    data = os.urandom(120000)                     # The largest file.
    alice.call('queue', peer=bench.address['bob'], kind='audio', audio=voice.hex(), mode=7)
    alice.call('queue', peer=bench.address['bob'], kind='file', name='снимок.jpg', text='подпись', data=data.hex())
    wait_for(lambda: len(texts(bob, bench.address['alice'])) == 10, timeout=40)
    history = bob.call('history', peer=bench.address['alice'])
    assert [message['text'] for message in history[:8]] == [str(index) for index in range(8)]
    assert (history[8]['kind'], history[8]['duration_ms']) == ('audio', 2000)
    assert (history[9]['kind'], history[9]['name'], history[9]['size'], history[9]['text']) == (
        'file', 'снимок.jpg', 120000, 'подпись')
    assert bytes.fromhex(bob.call('body', id=history[8]['id'])) == voice
    assert bytes.fromhex(bob.call('body', id=history[9]['id'])) == data
    wait_for(lambda: all(status == 'recipient_stored' for _, status in texts(alice, bench.address['bob'])), timeout=40)
    wait_for(lambda: node.call('stats')['count'] == 0 and not alice.call('outbox') and not bob.call('outbox'))
    assert alice.call('state')['failures'] == 0 and bob.call('state')['failures'] == 0


def test_application_of_the_first_core_and_this_core_talk_through_the_new_node(stand):
    bench = stand(['old', 'new'], first_core=['old'])
    node = bench.start('node', 'node')
    new = bench.client('new', node, trust=['old'])
    old = bench.start('client', 'old', script='closed_peer.py')
    assert old.info['public'] == bench.public['old']
    old.call('relay', public=node.info['public'])
    old.call('trust', public=bench.public['new'])
    for _ in range(3):
        node.call('announce')
        time.sleep(.25)
    ident = old.call('queue', peer=bench.address['new'], text='из старого приложения')
    assert old.call('publish', id=ident) is True
    wait_for(lambda: texts(new, bench.address['old']) == [['из старого приложения', 'received']])
    assert new.call('contact', peer=bench.address['old'])['v2'] is False
    sent = new.call('queue', peer=bench.address['old'], text='из нового ядра')
    wait_for(lambda: texts(new, bench.address['old'])[-1] == ['из нового ядра', 'relayed'])

    def fetched():
        old.call('fetch')
        return [message['text'] for message in old.call('messages')] == ['из старого приложения', 'из нового ядра']
    wait_for(fetched, pause=.3)
    assert [message['id'] for message in old.call('messages')][1] == sent
    # A file needs this core on the other side: it waits, and nothing that the old application rejects is sent.
    held = new.call('queue', peer=bench.address['old'], kind='file', name='a.txt', data=b'data'.hex())
    time.sleep(1)
    assert [item['status'] for item in new.call('outbox') if item['id'] == held] == ['queued']
    assert [message['text'] for message in old.call('messages')] == ['из старого приложения', 'из нового ядра']
