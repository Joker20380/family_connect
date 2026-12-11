import base64
import copy
import errno
import os
from pathlib import Path
import signal
import sys
from types import SimpleNamespace

import pytest

from control import mesh_host_rpc as rpc
from scripts import mesh_capture_delivery as delivery
from scripts import mesh_whole_state as whole
from test_mesh_whole_state import isolated_machine_id, prepared, projected, seal_projected
from test_mesh_host_rpc import host, request

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='private snapshot ownership boundary')


@pytest.fixture
def snapshot(prepared, tmp_path, monkeypatch):
    plan, path, output = prepared
    large = Path(plan['roots']['restricted'])/'large-state'
    large.write_bytes(bytes(range(256))*(delivery.CHUNK//128+13))
    large.chmod(0o600)
    plan, path, output = projected(prepared)
    plan_pin = seal_projected(plan, path)
    capture_pin = whole.capture(path, plan_pin, output)
    source_machine = rpc.MACHINE
    config = dict(schema=delivery.SCHEMA, operation=plan['operation'], manifest_sha256=plan['manifest_sha256'],
        expires_at=plan['expires_at'], source=dict(role='RU', machine_id=source_machine.read_text().strip()),
        target=dict(role='NL1', machine_id=plan['projection']['target']['machine_id']), generation=3,
        source_sha256=delivery.pin(delivery.__file__)['sha256'], dependencies=delivery.dependencies(),
        python=delivery.pin(sys.executable), plan=dict(path=str(path), sha256=plan_pin),
        capture=dict(path=str(output), sha256=capture_pin))
    config_path = tmp_path/'source.json'
    rpc.atomic(config_path, rpc.canonical(config))
    config_pin = rpc.digest(config_path.read_bytes())
    source = delivery.Snapshot(config_path, config_pin)
    target_machine = tmp_path/'target-machine-id'
    target_machine.write_text(config['target']['machine_id']+'\n')
    target_machine.chmod(0o600)
    calls = []

    def fetch(name, payload):
        calls.append((name, payload))
        with monkeypatch.context() as local:
            local.setattr(rpc, 'MACHINE', source_machine)
            current = delivery.Snapshot(config_path, config_pin)
            return current.describe() if name == 'capture-info' else current.chunk(payload)

    monkeypatch.setattr(rpc, 'MACHINE', target_machine)
    return SimpleNamespace(plan=plan, path=path, output=output, source=source, source_machine=source_machine,
        config=config, config_path=config_path, config_pin=config_pin, identity=source.identity,
        destination=tmp_path/'received', fetch=fetch, calls=calls)


def test_complete_delivery_independently_verifies_full_state_without_applying_or_losing_unknown(snapshot):
    result = delivery.receive(snapshot.fetch, snapshot.identity, snapshot.destination)
    assert result['result'] == 'DELIVERED_VERIFIED'
    assert result['verification']['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE'
    assert result['activation_permitted'] is False
    original = snapshot.output/'payload/journals/http/pending'
    received = snapshot.destination/'captured/payload/journals/http/pending'
    assert {item.name: item.read_bytes() for item in received.iterdir()} == {
        item.name: item.read_bytes() for item in original.iterdir()}
    assert len(list(received.iterdir())) == 7
    assert not Path(snapshot.plan['projection']['target']['root']).exists()
    retained = {str(item): (item.stat().st_ino, item.read_bytes())
                for item in snapshot.destination.rglob('*') if item.is_file()}
    assert delivery.receive(snapshot.fetch, snapshot.identity, snapshot.destination) == result
    assert {str(item): (item.stat().st_ino, item.read_bytes())
            for item in snapshot.destination.rglob('*') if item.is_file()} == retained


@pytest.mark.parametrize('fault', ['response-loss', 'partial-write', 'disk-full', 'sigkill'])
def test_incomplete_byte_copy_resumes_without_replaying_business_actions(snapshot, monkeypatch, fault):
    original_fetch = snapshot.fetch
    interrupted = False

    def fetch(name, payload):
        nonlocal interrupted
        if name == 'capture-chunk' and payload == dict(name='payload/restricted/large-state', offset=delivery.CHUNK):
            interrupted = True
            if fault == 'partial-write':
                partial = snapshot.destination/'partials'/rpc.digest(payload['name'].encode())
                with partial.open('ab') as stream:
                    stream.write((snapshot.output/payload['name']).read_bytes()[delivery.CHUNK:delivery.CHUNK+17])
                    stream.flush()
                    os.fsync(stream.fileno())
            if fault == 'sigkill':
                os.kill(os.getpid(), signal.SIGKILL)
            if fault == 'disk-full':
                raise OSError(errno.ENOSPC, 'injected isolated volume exhaustion')
            original_fetch(name, payload)
            raise ConnectionError('response lost after read-only execution')
        return original_fetch(name, payload)

    if fault == 'sigkill':
        child = os.fork()
        if child == 0:
            try:
                delivery.receive(fetch, snapshot.identity, snapshot.destination)
            finally:
                os._exit(99)
        observed, status = os.waitpid(child, 0)
        assert observed == child and os.waitstatus_to_exitcode(status) == -signal.SIGKILL
    else:
        with pytest.raises((ConnectionError, OSError)):
            delivery.receive(fetch, snapshot.identity, snapshot.destination)
        assert interrupted
    assert not (snapshot.destination/'delivered.json').exists()
    partial = snapshot.destination/'partials'/rpc.digest(b'payload/restricted/large-state')
    assert partial.stat().st_size in (delivery.CHUNK, delivery.CHUNK+17)
    result = delivery.receive(original_fetch, snapshot.identity, snapshot.destination)
    assert result['result'] == 'DELIVERED_VERIFIED'
    assert not list((snapshot.destination/'partials').iterdir())


@pytest.mark.parametrize('fault', ['bytes', 'rehash', 'hash', 'generation', 'target', 'offset'])
def test_remote_substitution_cannot_publish_a_validated_snapshot(snapshot, fault):
    def fetch(name, payload):
        value = snapshot.fetch(name, payload)
        if name == 'capture-chunk' and payload['name'] == 'payload/restricted/large-state':
            if fault == 'bytes': value['data'] = base64.b64encode(b'wrong').decode()
            elif fault == 'rehash':
                raw = base64.b64decode(value['data'])
                raw = bytes([raw[0] ^ 1])+raw[1:]
                value.update(data=base64.b64encode(raw).decode(), sha256=rpc.digest(raw))
            elif fault == 'hash': value['sha256'] = 'f'*64
            elif fault == 'generation': value['generation'] += 1
            elif fault == 'target': value['target'] = dict(role='NL2', machine_id='e'*32)
            elif fault == 'offset': value['offset'] += 1
        return value

    with pytest.raises(ValueError, match='DELIVERY_'):
        delivery.receive(fetch, snapshot.identity, snapshot.destination)
    assert not (snapshot.destination/'delivered.json').exists()
    assert not Path(snapshot.plan['projection']['target']['root']).exists()


@pytest.mark.parametrize('name', ['../source.json', '/etc/shadow', 'payload/restricted/../issuer.key',
                                 'payload//restricted/issuer.key', 'source.json', 'proofs/missing.json'])
def test_source_exposes_only_exact_sealed_inventory(snapshot, name):
    with pytest.raises(ValueError, match='DELIVERY_'):
        snapshot.source.chunk(dict(name=name, offset=0))


@pytest.mark.parametrize('fault', ['expired', 'future', 'generation', 'target', 'role'])
def test_wrong_or_expired_recipient_cannot_begin_copy(snapshot, fault):
    identity = copy.deepcopy(snapshot.identity)
    if fault == 'expired': identity['expires_at'] = 1
    elif fault == 'future': identity['expires_at'] += 1000
    elif fault == 'generation': identity['generation'] = True
    elif fault == 'target': identity['target']['machine_id'] = 'e'*32
    elif fault == 'role': identity['source']['role'] = 'NL2'
    with pytest.raises(ValueError, match='DELIVERY_TARGET_IDENTITY'):
        delivery.receive(snapshot.fetch, identity, snapshot.destination)
    assert not snapshot.destination.exists() and not snapshot.calls


def test_disk_reservation_refuses_before_copy(snapshot, monkeypatch):
    monkeypatch.setattr(delivery.shutil, 'disk_usage', lambda path: SimpleNamespace(free=0))
    with pytest.raises(ValueError, match='DELIVERY_DISK_RESERVATION'):
        delivery.receive(snapshot.fetch, snapshot.identity, snapshot.destination)
    assert snapshot.calls == [('capture-info', None)]
    assert not (snapshot.destination/'captured').exists()


def test_disk_full_during_partial_file_fsync_retains_bytes_for_verified_resume(snapshot, monkeypatch):
    original = delivery.os.fsync
    triggered = []

    def exhausted(descriptor):
        path = Path('/proc/self/fd', str(descriptor)).resolve()
        if path.name == rpc.digest(b'payload/restricted/large-state'):
            triggered.append(path)
            raise OSError(errno.ENOSPC, 'injected isolated fsync exhaustion')
        return original(descriptor)

    with monkeypatch.context() as current:
        current.setattr(delivery.os, 'fsync', exhausted)
        with pytest.raises(OSError, match='fsync exhaustion'):
            delivery.receive(snapshot.fetch, snapshot.identity, snapshot.destination)
    assert len(triggered) == 1 and triggered[0].stat().st_size == delivery.CHUNK
    assert not (snapshot.destination/'delivered.json').exists()
    assert delivery.receive(snapshot.fetch, snapshot.identity, snapshot.destination)['result'] == 'DELIVERED_VERIFIED'


def test_corrupt_partial_is_preserved_and_refused_without_overwriting(snapshot):
    def broken(name, payload):
        if name == 'capture-chunk' and payload == dict(name='payload/restricted/large-state', offset=delivery.CHUNK):
            raise ConnectionError('transport loss')
        return snapshot.fetch(name, payload)

    with pytest.raises(ConnectionError):
        delivery.receive(broken, snapshot.identity, snapshot.destination)
    partial = snapshot.destination/'partials'/rpc.digest(b'payload/restricted/large-state')
    partial.write_bytes(b'changed retained prefix')
    with pytest.raises(ValueError, match='DELIVERY_PARTIAL_CONFLICT'):
        delivery.receive(snapshot.fetch, snapshot.identity, snapshot.destination)
    assert partial.read_bytes() == b'changed retained prefix'
    assert not (snapshot.destination/'delivered.json').exists()


def test_existing_destination_bytes_are_never_overwritten(snapshot):
    delivery.receive(snapshot.fetch, snapshot.identity, snapshot.destination)
    retained = snapshot.destination/'captured/payload/restricted/issuer.key'
    retained.write_bytes(b'changed existing bytes')
    with pytest.raises(ValueError, match='DELIVERY_TARGET_CHANGED'):
        delivery.receive(snapshot.fetch, snapshot.identity, snapshot.destination)
    assert retained.read_bytes() == b'changed existing bytes'


def test_destination_cannot_overlap_the_inactive_apply_root(snapshot):
    parent = Path(snapshot.plan['projection']['target']['root'])
    parent.mkdir(mode=0o700)
    with pytest.raises(ValueError, match='DELIVERY_ACTIVE_ROOT_OVERLAP'):
        delivery.receive(snapshot.fetch, snapshot.identity, parent/'received')
    assert not (parent/'received/captured/payload').exists()


@pytest.mark.parametrize('stage', ['intent', 'terminal'])
def test_atomic_checkpoint_partial_write_is_recoverable(snapshot, monkeypatch, stage):
    original = delivery.publish_bound

    def interrupt(path, raw):
        if path.name == ('delivery.json' if stage == 'intent' else 'delivered.json'):
            partial = delivery.prepared_path(path, raw)
            partial.write_bytes(raw[:19])
            partial.chmod(0o600)
            raise OSError('injected interrupted checkpoint write')
        return original(path, raw)

    with monkeypatch.context() as current:
        current.setattr(delivery, 'publish_bound', interrupt)
        with pytest.raises(OSError, match='interrupted checkpoint'):
            delivery.receive(snapshot.fetch, snapshot.identity, snapshot.destination)
    assert delivery.receive(snapshot.fetch, snapshot.identity, snapshot.destination)['result'] == 'DELIVERED_VERIFIED'
    assert not list(snapshot.destination.glob('*.prepared'))


def test_signed_host_rpc_runs_real_pinned_export_callbacks_without_business_authority(snapshot, host, monkeypatch):
    original, key, root = host
    monkeypatch.setattr(rpc, 'MACHINE', snapshot.source_machine)
    profiles = delivery.bindings(snapshot.config_path, snapshot.config_pin)
    journal = root/'export-journal'
    journal.mkdir(mode=0o700)
    config = dict(original.config, root=str(journal), role='RU',
        machine_id=snapshot.config['source']['machine_id'], controller=dict(original.config['controller'],
            machine_id=snapshot.config['target']['machine_id']), **profiles)
    node = rpc.Host(config, rpc.digest(rpc.canonical(config)))
    node.prepare()
    context = node, key, root
    qualified = node.dispatch(request(context, 'qualify'))
    assert qualified['body']['result']['result'] == 'LOCAL_RUNTIME_QUALIFIED'
    answer = node.dispatch(request(context, 'observe', dict(name='capture-info', value=None)))
    assert rpc.verified(answer, config['receipt_public'])['result']['result'] == 'CAPTURE_EXPORT_READY'
    answer = node.dispatch(request(context, 'observe', dict(name='capture-chunk',
        value=dict(name='payload/restricted/large-state', offset=0))))
    assert rpc.verified(answer, config['receipt_public'])['result']['result'] == 'CAPTURE_CHUNK'
    assert len(rpc.canonical(answer['body']['result'])) < rpc.LIMIT//4
    with pytest.raises(ValueError, match='HOST_RPC_ACTION'):
        node.dispatch(request(context, 'register', dict(operation='forbidden')))
    with node.connection() as database:
        assert database.execute('SELECT high_water,pending FROM checkpoint').fetchone() == (0, None)


@pytest.mark.parametrize('boot', [None, '', 'not-a-boot', 'a'*36])
def test_transport_does_not_allow_an_unbound_source_boot(snapshot, boot):
    peer = SimpleNamespace(config=dict(role='RU', target=snapshot.identity['source']['machine_id'],
        controller=snapshot.identity['target']['machine_id'], generation=snapshot.identity['generation']))
    with pytest.raises(ValueError):
        delivery.RemoteSource(peer, boot, snapshot.identity)


@pytest.mark.parametrize('bad', [None, 'source', 'python', 'dependencies', 'boot'])
def test_recipient_loads_pinned_local_policy_and_preserves_exact_peer_boot(snapshot, monkeypatch, bad):
    calls = []
    boot = rpc.BOOT.read_text().strip()
    peer = dict(role='RU', target=snapshot.identity['source']['machine_id'],
        controller=snapshot.identity['target']['machine_id'], generation=snapshot.identity['generation'])
    binding = snapshot.destination.parent/'peer.json'
    rpc.atomic(binding, rpc.canonical(peer))
    config = dict(schema=delivery.SCHEMA+'-target', source_sha256=delivery.pin(delivery.__file__)['sha256'],
        dependencies=delivery.dependencies(), python=delivery.pin(sys.executable), identity=snapshot.identity,
        source_boot=boot, peer=delivery.pin(binding), destination=str(snapshot.destination))
    if bad == 'source': config['source_sha256'] = 'f'*64
    elif bad == 'python': config['python']['path'] = '/untrusted/python'
    elif bad == 'dependencies': config['dependencies'] = []
    elif bad == 'boot': config['source_boot'] = None
    binding = snapshot.destination.parent/'recipient.json'
    rpc.atomic(binding, rpc.canonical(config))

    def call(action, payload, expected_boot):
        assert action == 'observe' and expected_boot == boot
        calls.append((action, payload['name']))
        return dict(body=dict(result=snapshot.fetch(payload['name'], payload['value'])))

    monkeypatch.setattr(delivery, 'Peer', lambda value: SimpleNamespace(config=value, call=call))
    if bad is None:
        assert delivery.retrieve(binding, delivery.pin(binding)['sha256'])['result'] == 'DELIVERED_VERIFIED'
        assert calls[0] == ('observe', 'capture-info')
    else:
        with pytest.raises(ValueError):
            delivery.retrieve(binding, delivery.pin(binding)['sha256'])
        assert not calls and not snapshot.destination.exists()
