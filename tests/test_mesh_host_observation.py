import copy
import fcntl
import os
from pathlib import Path
import subprocess

import pytest

from control import capture_receiver, mesh_host_rpc as rpc
from control.capture_gate import GateError, initialize
from scripts import mesh_receiver_observation as native
from test_mesh_host_rpc import host, request

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='actual root-owned local receiver')


@pytest.fixture
def observer(host):
    original, key, root = host
    script = root/'observation.py'
    script.write_text('''import json,sys
from pathlib import Path
assert json.load(sys.stdin) is None
path=Path(sys.argv[1])/'effects'
result=dict(result='NATIVE_EFFECTS_OBSERVED',effects=path.read_text().splitlines() if path.exists() else [])
sys.stdout.write(json.dumps(result,sort_keys=True,separators=(',',':')))
''')
    script.chmod(0o600)
    config = copy.deepcopy(original.config)
    journal = root/'observation-journal'
    journal.mkdir(mode=0o700)
    config['root'] = str(journal)
    interpreter = config['qualification']['argv'][0]
    config['observations'] = dict(effects=dict(argv=[interpreter, '-I', '-B', str(script), str(root)],
        pins=[dict(path=str(path), sha256=rpc.digest(Path(path).read_bytes())) for path in (interpreter, script)],
        timeout=5, mutating=False, terminal_results=['NATIVE_EFFECTS_OBSERVED']))
    node = rpc.Host(config, rpc.digest(rpc.canonical(config)))
    node.prepare()
    return node, key, root


def observe(observer, **changes):
    return request(observer, 'observe', dict(name='effects', value=None), sequence=0, **changes)


def test_dedicated_observation_peer_has_no_business_authority(observer):
    original, key, root = observer
    config = copy.deepcopy(original.config)
    journal = root/'read-only-journal'
    journal.mkdir(mode=0o700)
    config.update(root=str(journal), actions={})
    node = rpc.Host(config, rpc.digest(rpc.canonical(config)))
    node.prepare()
    peer = node, key, root
    assert node.dispatch(observe(peer))['body']['result']['effects'] == []
    with pytest.raises(ValueError, match='HOST_RPC_ACTION'):
        node.dispatch(request(peer, 'register', dict(operation='forbidden-cross-role-write')))
    with node.connection() as connection:
        assert connection.execute('SELECT high_water,pending FROM checkpoint').fetchone() == (0, None)
        assert connection.execute('SELECT count(*) FROM requests').fetchone()[0] == 0
    assert not (root/'effects').exists()
    config['observations'] = {}
    with pytest.raises(ValueError, match='HOST_RPC_ACTIONS'):
        rpc.Host(config, rpc.digest(rpc.canonical(config)))


def test_observation_reads_real_unknown_effect_without_reexecution_or_settlement(observer):
    node, key, root = observer
    node.dispatch(request(observer, 'qualify'))
    envelope = request(observer, 'register', dict(operation='uncertain-existing-effect', fail=True))
    with pytest.raises(subprocess.CalledProcessError):
        node.dispatch(envelope)
    with node.connection() as connection:
        before = connection.execute('SELECT * FROM checkpoint').fetchall()
    answer = node.dispatch(observe(observer))
    assert rpc.verified(answer, node.config['receipt_public'])['result'] == dict(
        result='NATIVE_EFFECTS_OBSERVED', effects=['uncertain-existing-effect'])
    assert node.dispatch(envelope)['body']['result']['state'] == 'UNKNOWN'
    assert (root/'effects').read_text() == 'uncertain-existing-effect\n'
    with node.connection() as connection:
        assert connection.execute('SELECT * FROM checkpoint').fetchall() == before
        assert connection.execute('SELECT state FROM requests').fetchall() == [('EXECUTING',)]


@pytest.mark.parametrize('change', ({'boot_id': None}, {'boot_id': 'a'*36}, {'generation': 99},
                                  {'target': 'd'*32}, {'deadline': 1}))
def test_observation_preserves_current_boot_identity_and_lifetime_checks(observer, change):
    node, key, root = observer
    with pytest.raises(ValueError):
        node.dispatch(observe(observer, **change))
    assert not (root/'effects').exists()


def test_observation_requires_an_exact_allowlisted_local_reader(observer):
    node, key, root = observer
    envelope = request(observer, 'observe', dict(name='register', value=None), sequence=0)
    with pytest.raises(ValueError, match='OBSERVATION_BINDING'):
        node.dispatch(envelope)


def test_observation_never_bypasses_authorization(observer, monkeypatch):
    node, key, root = observer
    original = node.invoke

    def invoke(action, payload):
        if action == node.config['authorization']:
            return dict(result='REFUSED')
        pytest.fail('unauthorized native observation')

    monkeypatch.setattr(node, 'invoke', invoke)
    with pytest.raises(ValueError, match='AUTHORITY_NOT_ADMITTED'):
        node.dispatch(observe(observer))
    monkeypatch.setattr(node, 'invoke', original)
    assert node.dispatch(observe(observer))['body']['result']['effects'] == []


def test_observation_refuses_during_an_executing_mutation(observer):
    node, key, root = observer
    with (node.root/'execution.lock').open() as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            node.dispatch(observe(observer))


def test_observation_refuses_changed_local_executable(observer):
    node, key, root = observer
    (root/'observation.py').write_text('raise RuntimeError("replaced reader")')
    with pytest.raises(ValueError, match='SOURCE_CHANGED'):
        node.dispatch(observe(observer))


def test_mutating_reader_profile_cannot_be_enabled(observer):
    node, key, root = observer
    config = copy.deepcopy(node.config)
    config['observations']['effects']['mutating'] = True
    with pytest.raises(ValueError, match='OBSERVATION_READ_ONLY'):
        rpc.Host(config, rpc.digest(rpc.canonical(config)))


@pytest.fixture
def fence(tmp_path):
    gate = initialize(tmp_path/'native-gate')
    policy_path = tmp_path/'policy.json'
    rpc.atomic(policy_path, rpc.canonical(dict(schema=1, generation='old-native-generation',
                                              capture_gate=str(gate.directory))))
    policy = dict(path=str(policy_path), sha256=rpc.digest(policy_path.read_bytes()))
    config = dict(schema='fc-mesh-native-receiver-observation-v1',
        machine_id=rpc.MACHINE.read_text().strip(), policy=policy,
        operation='native-readback-test', manifest_sha256='e'*64)
    return gate, config


def test_native_observation_requires_the_actual_exact_closed_gate(fence):
    gate, config = fence
    with pytest.raises(FileNotFoundError):
        native.observe(config, None)
    capture_receiver.close_admission(gate, Path(config['policy']['path']), config['policy']['sha256'],
                                    config['operation'], config['manifest_sha256'])
    value = native.observe(config, None)
    assert value['result'] == 'RECEIVER_CLOSED_QUIESCENT'
    assert value['boot_id'] == rpc.BOOT.read_text().strip()
    assert value['activation_permitted'] is False and value['legacy_workloads'] == 'NOT_ATTESTED'
    assert value['fence_sha256'] == rpc.digest((gate.directory/'receiver-closed.json').read_bytes())
    with pytest.raises(ValueError):
        native.observe(dict(config, operation='another-operation'), None)


def test_native_observation_preserves_unsettled_local_operations(fence):
    gate, config = fence
    capture_receiver.close_admission(gate, Path(config['policy']['path']), config['policy']['sha256'],
                                    config['operation'], config['manifest_sha256'])
    pending = gate.directory/'pending'/('f'*32)
    pending.write_bytes(b'original-uncertain-evidence')
    pending.chmod(0o600)
    with pytest.raises(GateError, match='UNSETTLED_OPERATION'):
        native.observe(config, None)
    assert pending.read_bytes() == b'original-uncertain-evidence'
