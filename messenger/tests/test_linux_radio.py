"""Two Linux accounts with a Meshtastic device each and no server between them: one device hangs on a
pseudo-terminal (a USB cable, as an application sees it), the other listens on the network."""
import os
import select
import socket
import threading
import time
import uuid

import pytest

from messenger.v2 import meshtastic
from messenger.v2.local import LocalError
from messenger.tests.test_linux_owner import owner_factory     # noqa: F401 (a fixture)
from messenger.tests.test_v2_meshtastic import Air, Device
from provisioning import chat_rpc
from provisioning.chat_radio import SETTING, RadioLink


def wait(condition, seconds=30):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(.02)
    return bool(condition())


class Mesh:
    """Simulated devices on one air, each reached through real bytes of a port or of a socket."""

    def __init__(self):
        self.air = Air(time.time)
        self.lock = threading.Lock()
        self.stopped = False
        self.failures = []
        self.closing = []

    def serve(self, unit, descriptor, read, write):
        """Carries bytes between the device and its connection until that ends."""
        try:
            while not self.stopped:
                if select.select([descriptor], [], [], .02)[0]:
                    data = read()
                    if not data:
                        return
                    with self.lock:
                        unit.write(data)
                with self.lock:
                    waiting, unit.to_app = unit.to_app, []
                for protobuf in waiting:
                    write(meshtastic.frame(protobuf))
        except OSError:
            pass
        except Exception as failure:        # An assertion of the simulated device: the test must see it.
            self.failures.append(failure)

    def cable(self, node):
        """A device on a pseudo-terminal; returns the path that the application opens."""
        unit = Device(self.air, node)
        master, slave = os.openpty()
        self.closing += [lambda: os.close(master), lambda: os.close(slave)]
        threading.Thread(target=self.serve, daemon=True,
                         args=(unit, master, lambda: os.read(master, 4096), lambda data: os.write(master, data))).start()
        return unit, os.ttyname(slave)

    def station(self, node):
        """A device that listens on the network; returns its port. One application at a time, again and again."""
        unit = Device(self.air, node)
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen(2)
        listener.settimeout(.05)
        self.closing.append(listener.close)

        def accept():
            while not self.stopped:
                try:
                    link, _ = listener.accept()
                except socket.timeout:
                    continue
                except OSError:
                    return
                link.settimeout(None)
                with link:
                    self.serve(unit, link.fileno(), lambda: link.recv(4096), link.sendall)
        threading.Thread(target=accept, daemon=True).start()
        return unit, listener.getsockname()[1]

    def close(self):
        self.stopped = True
        time.sleep(.1)
        for close in self.closing:
            try:
                close()
            except OSError:
                pass


@pytest.fixture
def mesh():
    result = Mesh()
    yield result
    result.close()
    assert result.failures == []


def account(factory, name):
    owner = factory(name)
    # A lost connection is tried again at once here; the application waits two seconds and longer.
    owner.radio_factory = lambda local: RadioLink(local, retry=(.05,))
    return owner, owner.open(create=True)


def acquainted(first, first_card, second, second_card):
    first.invoke('trust_contact', public=second_card['public'], fingerprint=second_card['fingerprint'])
    second.invoke('trust_contact', public=first_card['public'], fingerprint=first_card['fingerprint'])


def messages(owner, card):
    return owner.invoke('page', address=card['address'], before=None, limit=50)['messages']


def test_two_accounts_talk_through_their_devices_with_no_server(owner_factory, mesh):
    (alice, alice_card), (bob, bob_card) = account(owner_factory, 'alice'), account(owner_factory, 'bob')
    acquainted(alice, alice_card, bob, bob_card)
    unit, path = mesh.cable(0xa11ce)
    other, port = mesh.station(0xb0b)
    # Before a device is chosen there is nothing to report and nothing runs.
    assert alice.invoke('radio_settings') == dict(device=None, state='off', group=None, node=None, name=None,
                                                  transmits=None, heard=None, ports=alice.invoke('radio_settings')['ports'])
    assert alice.radio._thread is None and alice.tick(online=False, visible=True)['radio'] == 'off'
    chosen = alice.invoke('radio_device', device=dict(kind='serial', path=path))
    assert chosen['device'] == dict(kind='serial', path=path, channel=0) and chosen['state'] in ('connecting', 'ready')
    bob.invoke('radio_device', device=dict(kind='tcp', host='127.0.0.1', port=port))
    assert wait(lambda: alice.invoke('radio_settings')['state'] == 'ready' and bob.invoke('radio_settings')['state'] == 'ready')
    status = alice.invoke('radio_settings')
    assert status['node'] == 0xa11ce and status['name'] == 'Узел' and status['transmits'] is True
    assert alice.tick(online=False, visible=True)['radio'] == 'ready'
    # No mailbox is attached on either side: the text can only go on the air.
    ident = alice.invoke('queue', address=bob_card['address'], text='Привет по рации')
    assert wait(lambda: [item['text'] for item in messages(bob, alice_card)] == ['Привет по рации'])
    assert messages(bob, alice_card)[0]['via'] == 'radio'
    assert wait(lambda: messages(alice, bob_card)[0]['status'] in ('recipient_stored', 'delivered'))
    sent = messages(alice, bob_card)[0]
    assert sent['id'] == ident and sent['via'] == 'radio'
    assert alice.invoke('radio_settings')['heard'] is not None
    # And back, from the device on the network to the one on the cable.
    bob.invoke('queue', address=alice_card['address'], text='Слышу')
    assert wait(lambda: [item['text'] for item in messages(alice, bob_card)] == ['Привет по рации', 'Слышу'])
    assert unit.sent and other.sent and unit.config_requests == 1


def test_the_chosen_device_is_kept_with_the_account_and_given_up_on_request(owner_factory, mesh):
    alice, _ = account(owner_factory, 'alice')
    unit, path = mesh.cable(0xa11ce)
    device = dict(kind='serial', path=path, channel=3)
    alice.invoke('radio_device', device=device)
    assert wait(lambda: alice.invoke('radio_settings')['state'] == 'ready')
    assert alice.local.setting(SETTING) == dict(device=device)
    thread = alice.radio._thread
    alice.close()
    # Closing the account ends the connection and tells the device that the application leaves.
    assert not thread.is_alive() and alice.radio is None
    alice.open()
    assert wait(lambda: alice.invoke('radio_settings')['state'] == 'ready')
    assert alice.invoke('radio_settings')['device'] == device and unit.config_requests == 2
    assert alice.invoke('radio_device', device=None)['state'] == 'off'
    assert wait(lambda: alice.radio._thread is None)
    assert alice.local.setting(SETTING) == dict(device=None)
    alice.close()
    alice.open()
    assert alice.invoke('radio_settings')['device'] is None and alice.radio._thread is None
    assert unit.config_requests == 2


@pytest.mark.parametrize('record', ['text', [], dict(device='text'), dict(device=dict(kind='bluetooth')),
                                    dict(device=dict(kind='serial', path='/etc/passwd'))])
def test_a_record_that_cannot_be_read_means_no_device_and_never_a_closed_account(owner_factory, record):
    alice, card = account(owner_factory, 'alice')
    alice.local.save_setting(SETTING, record)
    alice.close()
    assert alice.open() == card
    assert alice.invoke('radio_settings')['device'] is None and alice.radio._thread is None
    assert alice.invoke('radio_device', device=dict(kind='serial', path='/dev/fc-test-no-such-port'))['device']['kind'] == 'serial'
    assert wait(lambda: alice.invoke('radio_settings')['state'] == 'missing')


def test_only_a_valid_choice_is_stored(owner_factory):
    alice, _ = account(owner_factory, 'alice')
    for refused in (dict(kind='serial', path='ttyACM0'), dict(kind='tcp', host='a b'), 'serial', 7):
        with pytest.raises(LocalError, match='invalid_input'):
            alice.invoke('radio_device', device=refused)
    with pytest.raises(LocalError, match='invalid_input'):
        alice.invoke('radio_device')
    with pytest.raises(LocalError, match='invalid_input'):
        alice.invoke('radio_settings', device=None)
    assert alice.local.setting(SETTING) is None and alice.radio._thread is None


def test_a_window_asks_the_service_for_the_device_through_the_request_table(owner_factory):
    alice, _ = account(owner_factory, 'alice')

    def request(operation, **arguments):
        raw = chat_rpc.json.dumps(dict(id=uuid.uuid4().hex, created=int(time.time()), operation=operation,
                                       arguments=arguments))
        return chat_rpc.invoke(alice, chat_rpc.parse_request(raw))
    assert 'radio_settings' in chat_rpc.READS and 'radio_device' in chat_rpc.WRITES
    assert request('radio_settings')['state'] == 'off'
    answer = request('radio_device', device=dict(kind='tcp', host='127.0.0.1', port=9))
    assert answer['device'] == dict(kind='tcp', host='127.0.0.1', port=9, channel=0)
    assert wait(lambda: request('radio_settings')['state'] == 'unreachable')
    assert request('radio_device', device=None)['state'] == 'off'
