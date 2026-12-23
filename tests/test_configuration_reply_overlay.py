"""The settings replies for the running server, whose handler has a capture gate that main does not have."""
import importlib.util
import json
import logging
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
import zipfile

import pytest

from control.friends import issued_configuration as issued
from control.friends.access import Access
from device_identity.device import DeviceIdentity
from scripts.package_configuration_reply_overlay import ADDED, CHANGED, ROOT, SERVING, build, digest
from test_subscription_http import post, proof, started

FIXTURES = ROOT / 'tests/fixtures/serving_http'
GATE, LIFECYCLE = 'control/capture_gate.py', 'control/friends/http_lifecycle.py'


def serving(stage):
    """The exact running members: main before the settings replies plus the reviewed receiver delta."""
    api, access = stage / 'deploy/friends/access-api.py', stage / 'control/friends/access.py'
    for target in (api, access):
        target.parent.mkdir(parents=True)
        target.write_bytes((ROOT / target.relative_to(stage)).read_bytes())
    apply = lambda *arguments: subprocess.run(['git', 'apply', *map(str, arguments)], cwd=stage, check=True, capture_output=True)
    apply('--reverse', FIXTURES / 'configuration-reply-source.patch')
    api.rename(stage / 'friends_http.py')
    apply(FIXTURES / 'receiver-handler.patch')
    operator = access.read_bytes()
    start = operator.index(b' def revoke_device(')
    members = {'friends_http.py': (stage / 'friends_http.py').read_bytes(),
               'control/friends/access.py': operator[:start] + operator[operator.index(b' @staticmethod', start):],
               GATE: (FIXTURES / 'capture_gate.py').read_bytes(),
               LIFECYCLE: (FIXTURES / 'http_lifecycle.py').read_bytes()}
    assert {name: digest(raw) for name, raw in members.items()} == SERVING
    return members


def archive(tmp_path, **replaced):
    path = tmp_path / 'running.pyz'
    with path.open('xb') as stream:
        stream.write(b'#!/usr/bin/env python3\n')
        with zipfile.ZipFile(stream, 'w') as target:
            target.comment = b'accepted runtime'
            for name, raw in {**serving(tmp_path / 'stage'), 'control/friends/paid_beta.py': b'accepted payment policy',
                              'control/friends/diagnostics.py': b'accepted retention', **replaced}.items():
                if raw is not None:
                    target.writestr(name, raw)
    return path


def serving_handler(directory, monkeypatch):
    """The handler exactly as the overlay installs it, with the real gate next to it."""
    directory.mkdir()
    running = archive(directory)
    build(running, digest(running.read_bytes()), directory / 'candidate.pyz')
    with zipfile.ZipFile(directory / 'candidate.pyz') as candidate:
        for name in (GATE, LIFECYCLE):
            module = name[:-3].replace('/', '.')
            path = directory / name.replace('/', '-')
            path.write_bytes(candidate.read(name))
            spec = importlib.util.spec_from_file_location(module, path)
            monkeypatch.setitem(sys.modules, module, importlib.util.module_from_spec(spec))
            spec.loader.exec_module(sys.modules[module])
        handler = directory / 'friends_http.py'
        handler.write_bytes(candidate.read('friends_http.py'))
    return handler


def test_only_the_settings_replies_change(tmp_path):
    running, output = archive(tmp_path), tmp_path / 'candidate.pyz'
    receipt = build(running, digest(running.read_bytes()), output)
    assert receipt['changed'] == sorted((*CHANGED, ADDED))
    assert output.read_bytes().startswith(b'#!/usr/bin/env python3\n')
    with zipfile.ZipFile(running) as old, zipfile.ZipFile(output) as new:
        assert new.namelist() == [*old.namelist(), ADDED] and new.comment == old.comment
        assert all(old.read(name) == new.read(name) for name in old.namelist() if name not in CHANGED)
        assert new.read(ADDED) == (ROOT / ADDED).read_bytes()
        assert b'revoke_device' not in new.read('control/friends/access.py')
        handler = new.read('friends_http.py')
        for kept in (b'with capture_gate.operation():self.admitted_post()', b' with external_operation():', b' serve((', b"'--capture-gate'"):
            assert kept in old.read('friends_http.py') and kept in handler
    with pytest.raises(ValueError, match='already installed'):
        build(output, digest(output.read_bytes()), tmp_path / 'second.pyz')


@pytest.mark.parametrize('member', list(SERVING))
def test_another_running_version_never_creates_a_candidate(tmp_path, member):
    for number, raw in enumerate((b'unknown runtime, must not overwrite', None)):
        directory = tmp_path / str(number)
        directory.mkdir()
        running = archive(directory, **{member: raw})
        with pytest.raises(ValueError, match='Unreviewed serving member'):
            build(running, digest(running.read_bytes()), directory / 'candidate.pyz')
        assert not (directory / 'candidate.pyz').exists()


def test_handler_from_main_is_not_accepted_as_the_running_one(tmp_path):
    running = archive(tmp_path, **{'friends_http.py': (ROOT / 'deploy/friends/access-api.py').read_bytes()})
    with pytest.raises(ValueError, match='Unreviewed serving member: friends_http.py'):
        build(running, digest(running.read_bytes()), tmp_path / 'candidate.pyz')


def test_wrong_pin_and_existing_candidate_change_nothing(tmp_path):
    running, output = archive(tmp_path), tmp_path / 'candidate.pyz'
    with pytest.raises(ValueError, match='pin'):
        build(running, '0' * 64, output)
    assert not output.exists()
    output.write_bytes(b'preserved candidate')
    with pytest.raises(FileExistsError):
        build(running, digest(running.read_bytes()), output)
    assert output.read_bytes() == b'preserved candidate'


@pytest.mark.parametrize('name', ['../private', '/absolute'])
def test_unexpected_member_paths_are_rejected(tmp_path, name):
    running = archive(tmp_path, **{name: b'not extracted'})
    with pytest.raises(ValueError, match='inventory'):
        build(running, digest(running.read_bytes()), tmp_path / 'candidate.pyz')


@pytest.fixture
def runtime(tmp_path, monkeypatch):
    yield from started(tmp_path, serving_handler(tmp_path / 'serving', monkeypatch))


@pytest.fixture
def gated(runtime, tmp_path, monkeypatch):
    """The overlaid handler over loopback HTTP with a real gate directory; only the VPN server is synthetic."""
    state, module = runtime, runtime.module
    gate = sys.modules['control.capture_gate']
    module.capture_gate = gate.initialize(tmp_path / 'gate')
    monkeypatch.setattr(module, 'configuration_catalog', lambda country, device: ({'fixture': True}, '192.0.2.1'))
    state.gate, state.calls, state.background, state.failure = gate, [], [], None

    def run(command, *, input, capture_output, timeout):
        record = json.loads(input)
        state.calls.append((record['device'], len(pending(state))))
        if state.failure == 'timeout':
            raise subprocess.TimeoutExpired(command, timeout)
        return SimpleNamespace(returncode=1 if state.failure else 0, stdout=json.dumps(dict(
            public_key=record['public_key'], transport='amneziawg-3.1', address='10.0.0.2/32')).encode())
    monkeypatch.setattr(module, 'subprocess', SimpleNamespace(run=run, TimeoutExpired=subprocess.TimeoutExpired))
    monkeypatch.setattr(module.issued, 'submit', state.background.append)
    return state


def pending(state):
    return list((state.module.ROOT / 'gate/pending').iterdir())


def issue(state):
    status, raw, _ = post(state.server, '/friends/configuration/ru', proof(state, purpose='ru'))
    wait_for(lambda: not pending(state))  # The answer arrives before the handler closes its own operation.
    return status, json.loads(raw)


def saved(state):
    return issued.sqlite3.connect(state.module.ROOT / 'issued-configurations.sqlite').execute('SELECT COUNT(*) FROM issued').fetchone()[0]


def later(state):
    state.now[0] += issued.CONFIRM_SECONDS
    assert issue(state)[0] == 200
    confirmation, = state.background
    state.background.clear()
    return confirmation


def test_confirmation_is_an_operation_of_its_own_for_a_backup(gated):
    assert issue(gated)[0] == 200 and pending(gated) == []
    later(gated)()
    # One operation is visible during each registration, and nothing is left after it.
    assert [marks for _, marks in gated.calls] == [1, 1] and pending(gated) == []
    with gated.module.capture_gate.drain(1):
        pass


@pytest.mark.parametrize('failure,kept', [('timeout', 1), ('refused', 0)])
def test_unclear_registration_stays_marked_as_in_the_running_version(gated, failure, kept):
    issue(gated)
    confirmation = later(gated)
    gated.failure = failure
    confirmation()
    assert len(pending(gated)) == 1 and saved(gated) == kept
    with pytest.raises(gated.gate.GateError, match='UNSETTLED_OPERATION'), gated.module.capture_gate.drain(1):
        pass


def test_revoked_device_leaves_no_mark(gated):
    issue(gated)
    confirmation = later(gated)
    gated.access.revoke_device(gated.devices[0].reference)
    confirmation()
    assert len(gated.calls) == 1 and pending(gated) == [] and saved(gated) == 0


def test_backup_postpones_a_confirmation_and_keeps_the_saved_issue(gated, caplog):
    issue(gated)
    confirmation = later(gated)
    ownership = proof(gated, purpose='ru')
    with gated.module.capture_gate.drain(1):
        confirmation()
        assert json.loads(post(gated.server, '/friends/configuration/ru', ownership)[1]) == {'error': 'capture-busy'}
    assert len(gated.calls) == 1 and saved(gated) == 1 and pending(gated) == []
    assert [record.getMessage() for record in caplog.records] == ['configuration stage=confirmation error=Busy']
    assert issue(gated)[0] == 200 and len(gated.background) == 1  # The next request asks again.


def test_lost_answer_stays_marked_as_in_the_running_version(gated, monkeypatch):
    entered, release = threading.Event(), threading.Event()
    original = gated.module.issued.address
    def slow(*arguments):
        entered.set()
        assert release.wait(5)
        return original(*arguments)
    monkeypatch.setattr(gated.module.issued, 'address', slow)
    body = json.dumps(proof(gated, purpose='ru')).encode()
    connection = socket.create_connection(('127.0.0.1', gated.server.server_port), timeout=5)
    connection.sendall(b'POST /friends/configuration/ru HTTP/1.0\r\nContent-Type: application/json\r\nContent-Length: %d\r\n\r\n' % len(body) + body)
    assert entered.wait(5)
    connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
    connection.close()
    finished = threading.Event()
    monkeypatch.setattr(gated.server, 'handle_error', lambda *ignored: finished.set())
    release.set()
    assert finished.wait(5) and len(pending(gated)) == 1


def test_graceful_stop_finishes_running_and_drops_waiting_confirmations(tmp_path, caplog):
    record = dict(device='a' * 32, public_key='key', tcp_id='tcp')
    entered, release, asked = threading.Semaphore(0), threading.Event(), []
    store = issued.IssuedConfigurations(lambda: tmp_path / 'saved.sqlite', lambda: 1000)
    def register(current):
        asked.append(threading.current_thread().name)
        entered.release()
        assert release.wait(5)
        return '10.0.0.2/32'
    for number in range(issued.WORKERS + 3):
        store.confirm('%032x' % number, 'ru', 'host', register, lambda: record)
    for _ in range(issued.WORKERS):
        assert entered.acquire(timeout=5)
    stopping = threading.Thread(target=store.close)
    stopping.start()
    stopping.join(.1)
    assert stopping.is_alive()  # The running ones are not cut off.
    release.set()
    stopping.join(5)
    assert not stopping.is_alive() and len(asked) == issued.WORKERS
    store.confirm('b' * 32, 'ru', 'host', register, lambda: record)
    assert len(asked) == issued.WORKERS and ('b' * 32, 'ru') not in store.pending
    assert not [entry for entry in caplog.records if entry.levelno >= logging.WARNING]


SERVICE = r'''
import importlib.util, json, sys, time
from pathlib import Path
from types import SimpleNamespace
root, handler, checkout = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
sys.path.insert(0, checkout)
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]
load('control.capture_gate', handler.parent / 'control-capture_gate.py')
lifecycle = load('control.friends.http_lifecycle', handler.parent / 'control-friends-http_lifecycle.py')
activate = lifecycle.DrainingHTTPServer.server_activate
def announce(server):
    activate(server)
    (root / 'port.new').write_text(str(server.server_port))
    (root / 'port.new').rename(root / 'port')
lifecycle.DrainingHTTPServer.server_activate = announce
from control.friends import diagnostics, issued_configuration, technical_metadata
def retention(path, *, capture_gate):
    worker = lifecycle.Retention()
    return worker.start(worker.wait, name='synthetic-retention')
diagnostics.start_retention = technical_metadata.start_retention = retention
issued_configuration.CONFIRM_SECONDS = 0
service = load('friends_http', handler)
service.configuration_catalog = lambda country, device: ({'fixture': True}, '192.0.2.1')
def run(command, *, input, capture_output, timeout):
    record = json.loads(input)
    if (root / 'slow').exists():
        with (root / 'asked').open('a') as asked:
            asked.write('confirmation\n')
        deadline = time.monotonic() + 20
        while not (root / 'release').exists() and time.monotonic() < deadline:
            time.sleep(.01)
    return SimpleNamespace(returncode=0, stdout=json.dumps(dict(public_key=record['public_key'],
        transport='amneziawg-3.1', address='10.0.0.2/32')).encode())
service.subprocess = SimpleNamespace(run=run, TimeoutExpired=service.subprocess.TimeoutExpired)
sys.argv = ['friends-http', '--root', str(root), '--port', '0', '--capture-gate', str(root / 'gate')]
service.main()
'''


def wait_for(condition, seconds=8):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, 'bounded observation expired'
        time.sleep(.01)


def test_stopping_the_service_keeps_running_confirmations_and_skips_the_queue(tmp_path, monkeypatch):
    handler = serving_handler(tmp_path / 'serving', monkeypatch)
    root = tmp_path / 'root'
    root.mkdir()
    sys.modules['control.capture_gate'].initialize(root / 'gate')
    access = Access(root / 'access.db')
    access.initialize()
    devices = [DeviceIdentity.generate() for _ in range(2)]
    for device in devices:
        challenge = access.challenge(device.public_identity, device.wireguard_public_key, 'activate', access.invite())
        access.complete(device.prove_transport_key(challenge['challenge']), 'activate')
    process = subprocess.Popen([sys.executable, '-I', '-c', SERVICE, str(root), str(handler), str(ROOT)], stderr=subprocess.PIPE)
    try:
        wait_for(lambda: (root / 'port').exists() or process.poll() is not None)
        assert process.poll() is None, process.stderr.read().decode()
        service = SimpleNamespace(devices=devices, server=SimpleNamespace(server_port=int((root / 'port').read_text())))
        requests = [(index, country) for index in range(2) for country in ('ru', 'nl')]
        ask = lambda: [post(service.server, '/friends/configuration/' + country, proof(service, index, country))[0]
                       for index, country in requests]
        assert ask() == [200] * 4
        (root / 'slow').touch()
        assert ask() == [200] * 4  # Saved issues; each one is confirmed in the background.
        wait_for(lambda: (root / 'asked').exists() and (root / 'asked').read_text().count('confirmation') == issued.WORKERS)
        process.send_signal(signal.SIGTERM)
        time.sleep(.3)
        assert process.poll() is None  # The running confirmations are finished first.
        (root / 'release').touch()
        assert process.wait(timeout=8) == 0
        assert (root / 'asked').read_text().count('confirmation') == issued.WORKERS < len(requests)
        assert list((root / 'gate/pending').iterdir()) == [] and process.stderr.read() == b''
    finally:
        (root / 'release').touch()
        if process.poll() is None:
            process.kill()
        process.wait(timeout=5)
        process.stderr.close()
