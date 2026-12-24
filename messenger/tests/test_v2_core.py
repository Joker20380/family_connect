"""The v2 core between two devices without a network: queue, receipts, edits, voice, files, old applications, radio."""
import os

import pytest

from messenger.v2 import cform, lform, model
from messenger.v2.core import Core, CoreError, LIFETIME
from messenger.v2.store import Store

MTU = 200


class World:
    def __init__(self, root):
        self.root, self.now, self.stores, self.sizes = root, 1798000000.0, [], []

    def core(self, name, **options):
        store = Store(self.root / name, os.urandom(32), create=True)
        self.stores.append(store)
        return Core(store, create_identity=True, clock=lambda: self.now, **options)

    def pair(self, **options):
        index = len(self.stores)
        first, second = self.core('a%d' % index), self.core('b%d' % index, **options)
        first.trust_contact(second.public)
        second.trust_contact(first.public)
        return first, second

    def carry(self, source, target, *, short=False, lose=()):
        """What a mailbox does: every pending ciphertext of ``source`` is offered to ``target``."""
        count = 0
        for ident in source.server_pending():
            if source.store.outbox_entry(ident) is None:
                continue        # It rode along with an acknowledgement.
            token = source.begin_attempt(ident)
            blob = source.blob(ident, token, short=short)
            assert blob[:16] == target.address
            source.finish_attempt(ident, token, relayed=True)
            self.sizes.append(len(blob))
            if ident not in lose:
                target.receive(blob)
                count += 1
        return count


@pytest.fixture
def world(tmp_path):
    result = World(tmp_path)
    yield result
    for store in result.stores:
        store.close()


def hex_of(core):
    return core.address.hex()


def test_first_message_is_readable_by_any_application_then_everything_is_compact(world):
    alice, bob = world.pair()
    events = []
    alice.subscribe(events.append)
    with pytest.raises(CoreError, match='own_contact'):
        alice.trust_contact(alice.public)
    with pytest.raises(CoreError, match='unverified_contact'):
        alice.queue('ab' * 16, dict(kind='text', text='x'))
    first = alice.queue(hex_of(bob), dict(kind='text', text='Привет'))
    assert alice.store.message(first)['status'] == 'queued'
    assert world.carry(alice, bob) == 1 and world.sizes[-1] == 208      # The LXMF form of the first core.
    assert alice.store.message(first)['status'] == 'relayed'
    received = bob.store.page(hex_of(alice))
    assert [(message['id'], message['text'], message['status']) for message in received] == [(first, 'Привет', 'received')]
    assert bob.store.contact(hex_of(alice))['v2'] and bob.store.contact(hex_of(alice))['unread'] == [received[0]['seq']]
    # Its receipt already travels compact, and with it Bob's application asks what voice Alice's plays.
    assert world.carry(bob, alice) == 2 and world.sizes[-2:] == [112, 112]
    assert alice.store.message(first)['status'] == 'recipient_stored'
    assert bob.store.outbox() == {} and alice.store.contact(hex_of(bob))['v2']
    # Alice's answer is one small message; after it both know everything and nothing is left to send.
    assert world.carry(alice, bob) == 1 and world.sizes[-1] == 112 and world.carry(bob, alice) == 0
    assert alice.store.outbox() == {} and bob.store.outbox() == {}
    assert alice.capabilities(hex_of(bob))['audio_modes'] == bob.capabilities(hex_of(alice))['audio_modes'] == [7, 8, 9, 16]
    assert alice.store.contact(hex_of(bob))['modes'] == bob.store.contact(hex_of(alice))['modes'] == [7, 8, 9, 16]
    # The same text again is another message; from now on it is 112 bytes for a node of the first
    # format and 53 for a node that takes short envelopes (47 around six letters).
    second = alice.queue(hex_of(bob), dict(kind='text', text='Привет'))
    assert second != first and world.carry(alice, bob, short=True) == 1 and world.sizes[-1] == 53
    world.carry(bob, alice, short=True)
    assert world.sizes[-1] == 55 and alice.store.message(second)['status'] == 'recipient_stored'
    assert [message['id'] for message in bob.store.page(hex_of(alice))] == [first, second]
    kinds = [event['event'] for event in events]
    assert [event['id'] for event in events if event['event'] == 'queued' and 'id' in event] == [first, second]
    assert kinds.count('contact') == 2 and 'status' in kinds     # It has this core; this is what it plays.
    assert [event['revision'] for event in events] == sorted(event['revision'] for event in events)
    assert alice.wait(0, .01) == alice.revision and alice.wait(alice.revision, .01) == alice.revision


def test_copy_that_arrives_again_is_confirmed_again_and_stored_once(world):
    alice, bob = world.pair()
    world.carry(alice, bob, lose=[alice.queue(hex_of(bob), dict(kind='text', text='warm up'))])
    ident = alice.queue(hex_of(bob), dict(kind='text', text='once'))
    token = alice.begin_attempt(ident)
    blob = alice.blob(ident, token)
    with pytest.raises(ValueError):
        alice.begin_attempt(ident)                      # Already in flight.
    with pytest.raises(ValueError):
        alice.blob(ident, 'another:token')
    assert alice.blob(ident, token) == blob             # A retry repeats the same bytes: one nonce, one plaintext.
    assert alice.finish_attempt(ident, token, relayed=True) and not alice.finish_attempt(ident, token, relayed=True)
    assert bob.receive(blob) is True and bob.receive(blob) is False
    assert [message['text'] for message in bob.store.page(hex_of(alice))] == ['once']
    world.carry(bob, alice)
    assert alice.store.message(ident)['status'] == 'recipient_stored'
    assert bob.receive(blob) is False and len(bob.server_pending()) == 1    # A late third copy: confirmed once more.
    for bad in (b'', blob[:16], b'x' * 16 + blob[16:], blob[:-1] + bytes([blob[-1] ^ 1]), 'text'):
        with pytest.raises(ValueError):
            bob.receive(bad)
    stranger = world.core('stranger')
    with pytest.raises(ValueError):
        stranger.receive(stranger.address + blob[16:])


def test_edits_in_and_out_of_order_and_receipts_share_one_acknowledgement(world):
    alice, bob = world.pair()
    target = alice.queue(hex_of(bob), dict(kind='text', text='second'))
    world.carry(alice, bob)
    world.carry(bob, alice)
    bob.store.flag_all(hex_of(alice), 'read')
    alice.queue(hex_of(bob), dict(kind='edit', text='second (исправлено)', target=target, revision=1))
    assert (alice.store.message(target)['text'], alice.store.message(target)['status']) == ('second (исправлено)', 'queued')
    world.carry(alice, bob)
    world.carry(bob, alice)
    head = bob.store.message(target)
    assert (head['text'], head['edited'], head['revision'], head['read']) == ('second (исправлено)', True, 1, False)
    assert alice.store.message(target)['status'] == 'recipient_stored'
    for bad in (dict(revision=1), dict(revision=3), dict(target='cd' * 32, revision=1)):
        with pytest.raises(CoreError, match='invalid_input'):
            alice.queue(hex_of(bob), dict(dict(kind='edit', text='x', target=target), **bad))
    with pytest.raises(CoreError, match='invalid_input'):       # Nobody edits the other side's message.
        bob.queue(hex_of(alice), dict(kind='edit', text='x', target=target, revision=2))
    third = alice.queue(hex_of(bob), dict(kind='text', text='third'))
    edit = alice.queue(hex_of(bob), dict(kind='edit', text='third!', target=third, revision=1))
    assert alice.server_pending() == [third, edit]
    blobs = {}
    for ident in (third, edit):
        token = alice.begin_attempt(ident)
        blobs[ident] = alice.blob(ident, token)
        alice.finish_attempt(ident, token, relayed=True)
    assert bob.receive(blobs[edit]) is False and bob.store.message(third) is None
    assert bob.receive(blobs[third]) is True
    assert (bob.store.message(third)['text'], bob.store.message(third)['revision']) == ('third!', 1)
    before = len(world.sizes)
    assert world.carry(bob, alice) == 1 and len(world.sizes) == before + 1 and world.sizes[-1] == 112
    assert alice.store.message(third)['status'] == 'recipient_stored'
    assert alice.store.outbox() == {} and bob.store.outbox() == {}


def test_voice_keeps_its_codec_frames_and_a_file_its_name_and_bytes(world):
    alice, bob = world.pair()
    world.carry(alice, bob, lose=[])
    alice.queue(hex_of(bob), dict(kind='text', text='warm up'))
    world.carry(alice, bob)
    world.carry(bob, alice)
    voice = os.urandom(8 * 50)                      # Two seconds of Codec2 1600: the "radio" voice.
    ident = alice.queue(hex_of(bob), dict(kind='audio', audio=voice, audio_mode=7))
    world.carry(alice, bob, short=True)
    assert world.sizes[-1] == len(voice) + 48       # 400 bytes of voice cost 448 on the node.
    world.carry(bob, alice)
    head = bob.store.message(ident)
    assert (bob.store.body(ident), head['duration_ms'], head['audio_mode'], head['kind']) == (voice, 2000, 7, 'audio')
    document = alice.queue(hex_of(bob), dict(kind='file', name='карта.gpx', data=b'<gpx/>' * 100, text='маршрут'))
    largest = alice.queue(hex_of(bob), dict(kind='file', name='big.bin', data=os.urandom(model.MAX_FILE)))
    world.carry(alice, bob)
    assert max(world.sizes) <= model.MAX_FILE + 200
    world.carry(bob, alice)
    head = bob.store.message(document)
    assert (head['kind'], head['name'], head['size'], head['text']) == ('file', 'карта.gpx', 600, 'маршрут')
    assert bob.store.body(document) == b'<gpx/>' * 100 and len(bob.store.body(largest)) == model.MAX_FILE
    assert alice.store.message(largest)['status'] == 'recipient_stored' and alice.store.body(largest) is not None
    with pytest.raises(CoreError, match='invalid_input'):
        alice.queue(hex_of(bob), dict(kind='file', name='a', data=bytes(model.MAX_FILE + 1)))
    with pytest.raises(CoreError, match='invalid_input'):
        alice.queue(hex_of(bob), dict(kind='stored', target=document))


def test_what_old_applications_cannot_read_waits_until_the_contact_says_hello(world):
    carol, dave = world.pair(audio_modes=(16, 3, 4, 7, 8, 9))
    assert carol.capabilities(hex_of(dave)) == dict(v2=False, files=False, audio_modes=[7, 8, 9, 16], radio=None)
    document = carol.queue(hex_of(dave), dict(kind='file', name='a.txt', data=b'abc'))
    pending = carol.server_pending()
    assert len(pending) == 1 and pending[0] != document
    assert carol.store.outbox_entry(pending[0])['content']['kind'] == 'hello' and carol.held(carol.store.outbox_entry(document))
    assert world.carry(carol, dave) == 1
    assert dave.store.page(hex_of(carol)) == [] and dave.store.contact(hex_of(carol))['modes'] == [7, 8, 9, 16]
    assert [dave.store.outbox_entry(ident)['content']['kind'] for ident in dave.server_pending()] == ['hello']
    world.carry(dave, carol)
    assert world.sizes[-1] == 112
    assert carol.capabilities(hex_of(dave)) == dict(v2=True, files=True, audio_modes=[3, 4, 7, 8, 9, 16], radio=None)
    assert carol.server_pending() == [document]
    world.carry(carol, dave)
    world.carry(dave, carol)
    assert dave.store.body(document) == b'abc' and carol.store.message(document)['status'] == 'recipient_stored'
    assert carol.store.outbox() == {} and dave.store.outbox() == {}
    # Dave plays the lowest Codec2 mode and Carol does not: it goes one way only.
    low = carol.queue(hex_of(dave), dict(kind='audio', audio=os.urandom(4 * 25), audio_mode=3))
    assert carol.server_pending() == [low]
    world.carry(carol, dave)
    world.carry(dave, carol)
    assert dave.store.message(low)['audio_mode'] == 3
    back = dave.queue(hex_of(carol), dict(kind='audio', audio=os.urandom(4 * 25), audio_mode=3))
    world.carry(dave, carol)
    world.carry(carol, dave)
    assert back not in dave.server_pending() and dave.held(dave.store.outbox_entry(back))
    # The question is not repeated within the hour, whatever is queued.
    dave.queue(hex_of(carol), dict(kind='audio', audio=os.urandom(4 * 25), audio_mode=3))
    assert [dave.store.outbox_entry(ident)['content']['kind'] for ident in dave.server_pending()] == []
    # greet() asks the contacts of recent conversations once, before a file is ever sent.
    erin, frank = world.pair()
    assert erin.greet() == 0
    erin.queue(hex_of(frank), dict(kind='text', text='x'))
    assert erin.greet() == 1 and erin.greet() == 0


def test_application_of_the_first_core_reads_and_confirms(world):
    from messenger.chat import Chat
    from messenger.store import Store as FirstStore
    alice = world.core('alice')
    store = FirstStore(world.root / 'old', os.urandom(32))
    world.stores.append(store)
    old = Chat(store, durable_delivery=True)
    alice.trust_contact(old.public)
    old.trust_contact(alice.public)
    address = old.address.hex()

    def to_old(ident):
        token = alice.begin_attempt(ident)
        blob = alice.blob(ident, token)
        alice.finish_attempt(ident, token, relayed=True)
        plain = old.identity.decrypt(blob[16:])
        assert plain is not None, 'an old application gets the LXMF form'
        return old.receive(blob[:16] + plain)

    def from_old(ident):
        token, raw = old.store.begin_attempt(ident)
        old.store.finish_attempt(ident, token, delivered=False, relayed=True)
        return alice.address + lform.identity(alice.public).encrypt(raw[16:])

    sent = alice.queue(address, dict(kind='text', text='новое ядро -> старое'))
    assert to_old(sent) is True
    assert [message['text'] for message in old.store.visible_messages()] == ['новое ядро -> старое']
    receipt, = old.store.pending_outbox()
    alice.receive(from_old(receipt))
    assert alice.store.message(sent)['status'] == 'recipient_stored' and alice.store.contact(address)['v2'] is False
    incoming = old.queue(alice.address, 'старое -> новое')
    assert alice.receive(from_old(incoming)) is True and alice.store.page(address)[-1]['text'] == 'старое -> новое'
    receipt, = alice.server_pending()
    to_old(receipt)
    assert next(message for message in old.store.messages() if message['id'] == incoming)['status'] == 'recipient_stored'
    # A file waits. The question that goes out instead is kept out of sight by the old application.
    document = alice.queue(address, dict(kind='file', name='x.bin', data=b'1'))
    question, = alice.server_pending()
    assert question != document and to_old(question) is True
    assert [message['text'] for message in old.store.visible_messages()] == ['новое ядро -> старое', 'старое -> новое']
    for ident in old.store.pending_outbox():
        alice.receive(from_old(ident))
    assert document not in alice.server_pending()
    voice = alice.queue(address, dict(kind='audio', audio=os.urandom(8 * 25), audio_mode=7))
    assert voice in alice.server_pending()          # The radio modes of released applications go at once.
    edit = old.queue(alice.address, 'старое -> новое (испр.)',
                     fields={0xfc: dict(fc=1, type='edit', target=incoming, revision=1)})
    alice.receive(from_old(edit))
    assert alice.store.message(incoming)['text'] == 'старое -> новое (испр.)'


def test_application_that_went_back_to_the_first_core_is_noticed(world):
    alice, bob = world.pair()
    alice.queue(hex_of(bob), dict(kind='text', text='x'))
    world.carry(alice, bob)
    world.carry(bob, alice)
    assert alice.capabilities(hex_of(bob))['v2']
    ident, raw = lform.pack(bob.identity, alice.public, world.now, dict(kind='text', text='from old'), marker=False)
    assert alice.receive(alice.address + lform.identity(alice.public).encrypt(raw[16:])) is True
    assert alice.capabilities(hex_of(bob)) == dict(v2=False, files=False, audio_modes=[7, 8, 9, 16], radio=None)
    alice.queue(hex_of(bob), dict(kind='text', text='readable again'))
    alice.store.drop_outbox(next(iter(alice.server_pending())))     # The receipt for 'from old'.
    world.carry(alice, bob)
    assert world.sizes[-1] > 200


def test_refused_message_waits_longer_each_time_and_everything_expires_after_a_week(world):
    alice, bob = world.pair()
    ident = alice.queue(hex_of(bob), dict(kind='text', text='never'))
    other = alice.queue(hex_of(bob), dict(kind='text', text='goes'))
    token = alice.begin_attempt(ident)
    alice.finish_attempt(ident, token, relayed=False, defer=True)
    assert alice.server_pending() == [other] and alice.store.message(ident)['status'] == 'queued'
    world.now += 31
    assert alice.server_pending() == [ident, other]
    token = alice.begin_attempt(ident)
    alice.finish_attempt(ident, token, relayed=False, defer=True)
    world.now += 31
    assert alice.server_pending() == [other]
    world.now += 30
    assert alice.server_pending() == [ident, other]
    # Relayed and never confirmed: offered again after a minute, then two, and so on.
    world.carry(alice, bob, lose=[ident, other])
    assert alice.server_pending() == []
    world.now += 61
    assert alice.server_pending() == [ident, other]
    world.now += LIFETIME
    assert alice.server_pending() == [] and alice.store.outbox() == {}
    assert [message['status'] for message in alice.store.page(hex_of(bob))] == ['expired', 'expired']


def test_compact_form_can_be_kept_off_the_mailbox(world):
    index = len(world.stores)
    alice, bob = world.core('p%d' % index, compact_mailbox=False), world.core('q%d' % index)
    alice.trust_contact(bob.public)
    bob.trust_contact(alice.public)
    for _ in range(2):
        ident = alice.queue(hex_of(bob), dict(kind='text', text='Привет'))
        world.carry(alice, bob)
        assert world.sizes[-1] == 208
        world.carry(bob, alice)
        assert alice.store.message(ident)['status'] == 'recipient_stored'


def test_restart_keeps_the_queue_and_never_reuses_a_nonce(world):
    key = os.urandom(32)
    store = Store(world.root / 'restart', key, create=True)
    alice = Core(store, create_identity=True, clock=lambda: world.now)
    bob = world.core('bob')
    alice.trust_contact(bob.public)
    bob.trust_contact(alice.public)
    first = alice.queue(hex_of(bob), dict(kind='text', text='до перезапуска'))
    token = alice.begin_attempt(first)
    blob = alice.blob(first, token)
    nonce = alice.store.contact(hex_of(bob))['nonce']
    store.close()
    world.now -= 3600                                   # The clock went back while the application was closed.
    store = Store(world.root / 'restart', key, create=False)
    world.stores.append(store)
    alice = Core(store, create_identity=False, clock=lambda: world.now)
    assert alice.server_pending() == [first]            # An attempt of the previous run does not block it.
    token = alice.begin_attempt(first)
    assert alice.blob(first, token) == blob
    alice.finish_attempt(first, token, relayed=True)
    second = alice.queue(hex_of(bob), dict(kind='text', text='после'))
    assert alice.store.contact(hex_of(bob))['nonce'] > nonce
    assert alice.store.message(second)['timestamp'] > alice.store.message(first)['timestamp']
    bob.receive(blob)
    world.carry(alice, bob)
    assert [message['text'] for message in bob.store.page(hex_of(alice))] == ['до перезапуска', 'после']
    with pytest.raises(ValueError):
        Core(Store(world.root / 'empty', os.urandom(32), create=True), create_identity=False)


def acknowledge(receiver, result):
    return receiver.radio_control(result['peer'], dict(kind='ack', ids=[bytes.fromhex(result['id'])[:8]]), MTU)


def acquaint(nodes):
    """Carries by radio the small frames in which applications say what they play. Returns their sizes."""
    sizes, moved = [], True
    while moved:
        moved = False
        for source in nodes:
            for ident in source.radio_pending(mtu=MTU, max_frames=12, server_ok=True):
                if source.store.outbox_entry(ident)['content']['kind'] != 'hello':
                    continue
                peer, frames = source.radio_frames(ident, MTU)
                source.radio_sent(ident, wait=30)
                target = next(core for core in nodes if hex_of(core) == peer)
                assert len(frames) == 1 and target.radio_receive(frames[0], node=nodes[source]) == dict(
                    kind='hello', peer=hex_of(source))
                sizes.append(len(frames[0]))
                moved = True
    return sizes


def test_radio_carries_what_the_mailbox_cannot_and_gives_up_after_four_attempts(world):
    alice, bob = world.pair()
    ident = alice.queue(hex_of(bob), dict(kind='text', text='Привет по радио'))
    assert alice.radio_pending(mtu=MTU, max_frames=12, server_ok=True) == []
    assert alice.radio_pending(mtu=MTU, max_frames=12, server_ok=False) == [ident]
    peer, frames = alice.radio_frames(ident, MTU)
    assert peer == hex_of(bob) and len(frames) == 1 and len(frames[0]) == 45
    alice.radio_sent(ident, wait=30)
    assert (alice.store.message(ident)['status'], alice.store.message(ident)['via']) == ('relayed', 'radio')
    assert alice.radio_pending(mtu=MTU, max_frames=12, server_ok=False) == []
    result = bob.radio_receive(frames[0], node=0x1234)
    assert result == dict(kind='message', peer=hex_of(alice), id=ident, added=True)
    head = bob.store.page(hex_of(alice))[0]
    assert (head['text'], head['via']) == ('Привет по радио', 'radio')
    assert bob.capabilities(hex_of(alice)) == dict(v2=True, files=True, audio_modes=[7, 8, 9, 16], radio=0x1234)
    answer = acknowledge(bob, result)
    assert len(answer) == 1 and len(answer[0]) == 38
    assert alice.radio_receive(answer[0], node=0x5678) == dict(kind='ack', peer=hex_of(bob), ids=[ident])
    assert alice.store.message(ident)['status'] == 'recipient_stored'
    # Having heard each other, the applications say once what voice they play: one small frame each way.
    assert acquaint({alice: 0x1234, bob: 0x5678}) == [35, 35]
    assert alice.store.outbox() == {} and alice.capabilities(hex_of(bob))['audio_modes'] == [7, 8, 9, 16]
    assert bob.radio_receive(frames[0], node=0x1234)['added'] is False
    # Nobody answers: four attempts, each waiting twice as long, and the mailbox still has it.
    silent = alice.queue(hex_of(bob), dict(kind='text', text='повтор'))
    for attempt in range(4):
        assert alice.radio_pending(mtu=MTU, max_frames=12, server_ok=False) == [silent]
        alice.radio_frames(silent, MTU)
        alice.radio_sent(silent, wait=30)
        assert alice.radio_pending(mtu=MTU, max_frames=12, server_ok=False) == []
        world.now += 30 * 2 ** attempt + 1
    assert alice.radio_pending(mtu=MTU, max_frames=12, server_ok=False) == []
    assert alice.server_pending() == [silent]
    # The contact is heard on the air again: one more attempt for what the radio gave up on.
    world.now += 400
    spoken = bob.queue(hex_of(alice), dict(kind='text', text='я тут'))
    _, frames = bob.radio_frames(spoken, MTU)
    assert alice.radio_receive(frames[0], node=0x1234)['added'] is True
    assert alice.radio_pending(mtu=MTU, max_frames=12, server_ok=False) == [silent]


def test_radio_and_mailbox_copies_are_one_message_and_bad_frames_are_ignored(world):
    alice, bob = world.pair()
    ident = alice.queue(hex_of(bob), dict(kind='text', text='двумя путями'), radio=True)
    assert alice.radio_pending(mtu=MTU, max_frames=12, server_ok=True) == [ident]       # Asked for explicitly.
    _, frames = alice.radio_frames(ident, MTU)
    alice.radio_sent(ident, wait=30)
    token = alice.begin_attempt(ident)
    blob = alice.blob(ident, token)
    alice.finish_attempt(ident, token, relayed=True)
    assert bob.receive(blob) is True
    assert bob.radio_receive(frames[0], node=7) == dict(kind='message', peer=hex_of(alice), id=ident, added=False)
    assert [message['text'] for message in bob.store.page(hex_of(alice))] == ['двумя путями']
    damaged = bytearray(frames[0])
    damaged[-1] ^= 1
    for bad in (b'', os.urandom(50), bytes(damaged), frames[0][:20], None):
        assert bob.radio_receive(bad, None) is None
    carol = world.core('carol')
    carol.trust_contact(alice.public)
    assert carol.radio_receive(frames[0], None) is None             # Sealed for Bob.
    # A recording of an old frame, played back much later, adds nothing.
    late = alice.queue(hex_of(bob), dict(kind='text', text='старая запись'))
    _, frames = alice.radio_frames(late, MTU)
    world.now += 40 * 86400
    assert bob.radio_receive(frames[0], None) is None
    assert [message['text'] for message in bob.store.page(hex_of(alice))] == ['двумя путями']
    # A file that would take too many frames is left to the mailbox, even when the radio was asked for.
    world.now -= 40 * 86400
    result = bob.radio_receive(alice.radio_frames(late, MTU)[1][0], node=7)
    alice.radio_receive(acknowledge(bob, result)[0], node=8)
    assert alice.capabilities(hex_of(bob))['files'] and len(acquaint({alice: 7, bob: 8})) == 1
    small = alice.queue(hex_of(bob), dict(kind='file', name='точка.txt', data=b'55.75,37.61', text='мы тут'), radio=True)
    large = alice.queue(hex_of(bob), dict(kind='file', name='фото.jpg', data=os.urandom(20000)), radio=True)
    assert alice.radio_pending(mtu=MTU, max_frames=12, server_ok=True) == [small]
    assert alice.server_pending() == [small, large]
    _, frames = alice.radio_frames(small, MTU)
    assert len(frames) == 1 and len(frames[0]) < 70
    assert bob.radio_receive(frames[0], node=7)['added'] and bob.store.body(small) == b'55.75,37.61'
    assert cform.frame_count(alice.store.outbox_entry(large)['size'], MTU) > 64
    with pytest.raises(ValueError):
        alice.radio_frames(large, MTU)
    with pytest.raises(ValueError):
        alice.radio_frames('ab' * 32, MTU)
