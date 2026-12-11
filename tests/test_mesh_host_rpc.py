import hashlib
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from control import mesh_host_rpc as rpc

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='physical receiver root-owned local qualification')


@pytest.mark.parametrize('error,expected', [
    (ValueError('HOST_SUCCESSOR_OLD_GATE_CHANGED'), 'HOST_SUCCESSOR_OLD_GATE_CHANGED'),
    (ValueError('private user content'), 'HOST_RPC_COMPONENT_EXCEPTION'),
    (subprocess.CalledProcessError(1, ['private-path'], stderr=b'Traceback\nValueError: HOST_SUCCESSOR_SOURCE\n'),
     'HOST_SUCCESSOR_SOURCE'),
    (subprocess.CalledProcessError(75, ['private-path'], stderr=b'HOST_RPC_REFUSED:HOST_SUCCESSOR_SOURCE\n'),
     'HOST_SUCCESSOR_SOURCE'),
    (subprocess.CalledProcessError(1, ['private-path'], stderr=b'ValueError: PRIVATE_TOKEN=secret\n'),
     'HOST_RPC_COMPONENT_EXCEPTION'),
    (subprocess.CalledProcessError(1, ['private-path'], stderr=b'ValueError: GOOD_CODE\nsecret'),
     'HOST_RPC_COMPONENT_EXCEPTION'),
    (subprocess.CalledProcessError(1, ['private-path'], stderr=b'ValueError: '+b'A'*97),
     'HOST_RPC_COMPONENT_EXCEPTION'),
])
def test_nested_refusal_reason_is_bounded_and_never_returns_private_output(error, expected):
    assert rpc.refusal_reason(error) == expected


def test_nested_rpc_refusal_survives_target_boundary_without_acceptance():
    from scripts import mesh_normal_target as target
    error = subprocess.CalledProcessError(75, ['private-path'],
        stderr=b'Traceback\nCalledProcessError: private-path\nHOST_RPC_REFUSED:HOST_SUCCESSOR_SOURCE\n')
    assert target.failure_reason(error) == 'HOST_SUCCESSOR_SOURCE'
    assert error.returncode == 75


def test_peer_preserves_unknown_and_original_error_with_safe_refusal_note(tmp_path, monkeypatch):
    from scripts.mesh_host_rpc import Peer
    peer = object.__new__(Peer)
    peer.config = dict(ssh=dict(executable=dict(path='/usr/bin/ssh'), key=dict(path='/private/key'),
        known_hosts=dict(path='/private/hosts'), port=22, host='192.0.2.1'))
    failure = subprocess.CalledProcessError(75, ['private-path'],
        stderr=b'HOST_RPC_REFUSED:HOST_SUCCESSOR_SOURCE\n')

    def refuse(*arguments):
        raise failure

    monkeypatch.setattr(rpc.Host, 'invoke', refuse)
    directory = tmp_path/'refused'
    with pytest.raises(subprocess.CalledProcessError) as observed:
        peer._exchange(dict(body=dict(id='a'*64)), directory)
    assert observed.value is failure
    assert failure.__notes__ == ['HOST_RPC_REFUSED:HOST_SUCCESSOR_SOURCE']
    assert (directory/'transport.stderr').read_bytes() == failure.stderr
    assert json.loads((directory/'unknown.json').read_bytes()) == dict(result='UNKNOWN_NO_REPLAY',
        error_type='CalledProcessError', request_id='a'*64)
    assert not (directory/'response.json').exists()


@pytest.mark.parametrize('role', ['RU', 'NL1', 'NL2', 'chat', 'cohort', 'http'])
def test_closure_proof_names_are_valid_restricted_observations(host, role):
    from scripts import mesh_closure_host as closure_host
    current, controller, root = host
    config = dict(current.config)
    profile = dict(config['authorization'], terminal_results=['LIVE_CLOSURE_OBSERVED'])
    config['observations'] = {closure_host.proof_name(role): profile}
    accepted = rpc.Host(config, rpc.digest(rpc.canonical(config)))
    assert set(accepted.observations) == {closure_host.proof_name(role)}
    assert len({closure_host.proof_name(item) for item in closure_host.ROLES}) == 6


def handler_interpreter(candidates):
    for candidate in candidates:
        path = Path(candidate).resolve()
        if not path.is_file():
            continue
        try:
            rpc.pinned(dict(path=str(path), sha256=rpc.digest(path.read_bytes())))
        except ValueError:
            continue
        return str(path)
    pytest.fail('root-owned Python required for isolated stdlib handler')


@pytest.fixture
def host(tmp_path):
    root = tmp_path/'journal'
    root.mkdir(mode=0o700)
    key = Ed25519PrivateKey.generate()
    controller = Ed25519PrivateKey.generate()
    key_path = tmp_path/'receipt.key'
    key_path.write_bytes(key.private_bytes_raw())
    key_path.chmod(0o600)
    script = tmp_path/'handler.py'
    script.write_text('''import json,sys,hashlib,os,time
from pathlib import Path
value=json.load(sys.stdin)
def encoded(value):return json.dumps(value,sort_keys=True,separators=(',',':'))
if sys.argv[1]=='qualify':
    result=dict(identity=value,result='LOCAL_RUNTIME_QUALIFIED',bindings_sha256='a'*64,unresolved=[])
elif sys.argv[1]=='authorize':
    result=dict(result='AUTHORIZED',identity=value['identity'],admission_sha256='b'*64,
        request_sha256=hashlib.sha256(encoded(value['request']).encode()).hexdigest())
else:
    path=Path(sys.argv[2])/'effects'
    with path.open('a') as stream:stream.write(value['operation']+'\\n');stream.flush();os.fsync(stream.fileno())
    if value.get('crash'):os.kill(os.getppid(),9);time.sleep(.5)
    if value.get('fail'):raise SystemExit(75)
    result=dict(result=value.get('result','UNIT_EFFECT_APPLIED'),operation=value['operation'])
sys.stdout.write(encoded(result))
''')
    script.chmod(0o600)
    interpreter = handler_interpreter(('/usr/bin/python3', sys.executable))
    pins = [dict(path=str(path), sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest())
            for path in (interpreter, script)]
    command = dict(argv=[interpreter, '-I', '-B', str(script), 'qualify', str(tmp_path)],
                   pins=pins, timeout=5, mutating=False, terminal_results=[])
    config = dict(schema=rpc.PURPOSE, root=str(root), machine_id=rpc.MACHINE.read_text().strip(), role='NL2',
                  generation=3, controller=dict(machine_id='c'*32, public=controller.public_key().public_bytes_raw().hex()),
                  receipt_key=str(key_path), receipt_public=key.public_key().public_bytes_raw().hex(),
                  qualification=command, authorization=dict(command,
                      argv=[interpreter, '-I', '-B', str(script), 'authorize', str(tmp_path)]), actions={'register': dict(command,
                      argv=[interpreter, '-I', '-B', str(script), 'write', str(tmp_path)], mutating=True,
                      terminal_results=['UNIT_EFFECT_APPLIED'])})
    value = rpc.Host(config, rpc.digest(rpc.canonical(config)))
    value.prepare()
    return value, controller, tmp_path


def test_fixture_refuses_runner_owned_interpreter(tmp_path):
    candidate = tmp_path/'untrusted-python'
    candidate.write_bytes(b'not a trusted interpreter')
    candidate.chmod(0o755)
    os.chown(candidate, 65534, 65534)
    with pytest.raises(pytest.fail.Exception, match='root-owned Python required'):
        handler_interpreter((candidate,))


def invocation_profile(node, root, source, *, large=False):
    script = root/'bounded-handler.py'
    script.write_text(source)
    script.chmod(0o600)
    original = node.config['qualification']
    pins = [original['pins'][0], dict(path=str(script), sha256=rpc.digest(script.read_bytes()))]
    if large:
        material = root/'large-pinned-input'
        material.write_bytes(b'a' * (3 * rpc.LIMIT))
        material.chmod(0o600)
        pins.append(dict(path=str(material), sha256=rpc.digest(material.read_bytes())))
    return dict(original, argv=[original['argv'][0], '-I', '-B', str(script)], pins=pins, timeout=2)


def test_native_pinned_snapshot_above_rpc_output_limit_is_executable(host):
    node, key, root = host
    action = invocation_profile(node, root, 'import os,json\n'
        'descriptor=os.memfd_create("native-source")\n'
        f'raw=b"a"*{3*rpc.LIMIT}\n'
        'assert os.write(descriptor,raw)==len(raw)\n'
        'print(json.dumps({"result":"SNAPSHOT_SEALED_INPUT"},separators=(",",":")),end="")\n', large=True)
    assert node.invoke(action, None) == dict(result='SNAPSHOT_SEALED_INPUT')


@pytest.mark.parametrize('descriptor', [1, 2])
def test_large_pinned_snapshot_does_not_expand_handler_output_budget(host, descriptor):
    node, key, root = host
    action = invocation_profile(node, root, 'import os,time\n'
        f'while True: os.write({descriptor},b"x"*65536)\n', large=True)
    started = time.monotonic()
    with pytest.raises(ValueError, match='HOST_RPC_HANDLER_OUTPUT'):
        node.invoke(action, None)
    assert time.monotonic()-started < action['timeout']


def test_handler_can_output_before_reading_large_input_without_pipe_deadlock(host):
    node, key, root = host
    action = invocation_profile(node, root, 'import os,sys,json\n'
        'os.write(2,b"x"*131072)\nvalue=json.load(sys.stdin)\n'
        'sys.stdout.write(json.dumps({"bytes":len(value)},separators=(",",":")))\n')
    assert node.invoke(action, 'x'*(rpc.LIMIT//2)) == dict(bytes=rpc.LIMIT//2)


def test_handler_deadline_remains_bounded_when_child_holds_output(host):
    node, key, root = host
    action = invocation_profile(node, root, 'import os,time\n'
        'if os.fork()==0: time.sleep(20)\n')
    started = time.monotonic()
    source = '''import json,subprocess,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from control import capture_receiver,mesh_host_rpc as rpc
node=object.__new__(rpc.Host)
node.root=Path(sys.argv[2])
with capture_receiver.descendant_wait():
    try:
        try: node.invoke(json.loads(sys.argv[3]),None)
        except subprocess.TimeoutExpired: pass
        else: raise AssertionError('handler deadline not enforced')
    finally: assert capture_receiver.wait_descendants()
'''
    observed = subprocess.run([sys.executable, '-I', '-B', '-c', source,
        str(Path(rpc.__file__).resolve().parents[1]), str(node.root), json.dumps(action)],
        capture_output=True, timeout=5)
    assert observed.returncode == 0, observed.stderr
    assert time.monotonic()-started < 4


def test_local_boot_qualification_checks_actual_new_boot(host, monkeypatch):
    node, key, root = host
    original = node.qualify_local()
    boot = root/'reboot-id'
    boot.write_text('12345678-1234-1234-1234-123456789abc\n')
    monkeypatch.setattr(rpc, 'BOOT', boot)
    current = node.qualify_local()
    assert current['identity']['boot_id'] != original['identity']['boot_id']
    assert current['identity'] == node.identity()


def test_local_boot_qualification_never_clears_an_uncertain_effect(host):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    with pytest.raises(subprocess.CalledProcessError):
        node.dispatch(request(host, 'register', dict(operation='uncertain-local-boot', fail=True)))
    qualified = (node.root/'qualified.json').read_bytes()
    with pytest.raises(ValueError, match='HOST_RPC_UNRESOLVED_OPERATION'):
        node.qualify_local()
    assert (node.root/'qualified.json').read_bytes() == qualified
    assert (root/'effects').read_text() == 'uncertain-local-boot\n'
    with node.connection() as connection:
        assert connection.execute('SELECT pending FROM checkpoint').fetchone()[0] is not None


def test_local_boot_qualification_excludes_live_rpc_execution(host):
    node, key, root = host
    with (node.root/'execution.lock').open('rb') as current:
        rpc.fcntl.flock(current.fileno(), rpc.fcntl.LOCK_EX | rpc.fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            node.qualify_local()
    assert not (node.root/'qualified.json').exists()


def request(host, action, payload=None, **changes):
    node, key, root = host
    sequence = 0
    if action not in ('status', 'qualify', 'result', 'observe', 'reconcile'):
        sequence = getattr(node, 'test_sequence', 0)+1
        node.test_sequence = sequence
    body = dict(purpose=rpc.PURPOSE, id=os.urandom(32).hex(), controller=node.config['controller']['machine_id'],
                target=node.config['machine_id'], generation=node.config['generation'], config_sha256=node.pin,
                boot_id=node.identity()['boot_id'], issued_at=int(time.time()), deadline=int(time.time())+30,
                action=action, payload=payload, sequence=sequence)
    body.update(changes)
    return rpc.signed(body, key)


def reconcilable(host):
    node, key, root = host
    handler = root/'reconcile.py'
    handler.write_text('''import json,sys,hashlib,time
from pathlib import Path
def encoded(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
payload=json.load(sys.stdin)
request=payload['request']
effects=(Path(sys.argv[1])/'effects').read_bytes()
assert effects==((request['payload']['operation']+'\\n').encode())
print(encoded(dict(result='PROVEN_COMPLETED',identity=payload['identity'],
request_sha256=hashlib.sha256(encoded(request)).hexdigest(),observed_at=time.time(),
evidence_sha256=hashlib.sha256(effects).hexdigest(),
value=dict(result='UNIT_EFFECT_APPLIED',operation=request['payload']['operation']))).decode(),end='')
''')
    handler.chmod(0o600)
    profile = dict(node.config['qualification'], argv=[node.config['qualification']['argv'][0], '-I', '-B',
        str(handler), str(root)], pins=[node.config['qualification']['pins'][0],
        dict(path=str(handler), sha256=rpc.digest(handler.read_bytes()))], terminal_results=['PROVEN_COMPLETED'])
    journal = root/'recoverable-journal'
    journal.mkdir(mode=0o700)
    config = dict(node.config, root=str(journal), reconciliations={'register': profile})
    node = rpc.Host(config, rpc.digest(rpc.canonical(config)))
    node.prepare()
    return node, key, root


def pending_effect(host):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    original = request(host, 'register', dict(operation='actual-uncertain-effect', fail=True))
    with pytest.raises(subprocess.CalledProcessError):
        node.dispatch(original)
    return original


def test_proof_based_reconciliation_preserves_original_and_never_reexecutes(host, monkeypatch):
    current = reconcilable(host)
    node, key, root = current
    original = pending_effect(current)
    original_boot = node.identity()['boot_id']
    boot = root/'reboot-id'
    boot.write_text('11111111-2222-3333-4444-555555555555\n')
    monkeypatch.setattr(rpc, 'BOOT', boot)
    with pytest.raises(ValueError, match='UNRESOLVED'): node.qualify_local()
    settled = node.dispatch(request(current, 'reconcile', original['body']['id']))['body']['result']
    assert settled['state'] == 'COMPLETED' and settled['replay_permitted'] is False
    answer = settled['response']['body']
    assert answer['identity']['boot_id'] != original_boot
    assert answer['reconciliation']['proof']['request_sha256'] == rpc.digest(rpc.canonical(original['body']))
    with node.connection() as connection:
        assert connection.execute('SELECT request FROM requests').fetchone()[0] == rpc.canonical(original['body'])
        assert connection.execute('SELECT requests,high_water,pending FROM checkpoint').fetchone() == (1, 1, None)
    repeated = node.dispatch(request(current, 'reconcile', original['body']['id']))['body']['result']
    assert repeated == settled
    assert node.qualify_local()['identity'] == node.identity()
    assert (root/'effects').read_text() == 'actual-uncertain-effect\n'


@pytest.mark.parametrize('defect', ['missing-effect', 'wrong-identity', 'stale-proof', 'full-disk'])
def test_reconciliation_failure_retains_pending_without_replay(host, monkeypatch, defect):
    current = reconcilable(host)
    node, key, root = current
    original = pending_effect(current)
    before = (node.root/'qualified.json').read_bytes()
    invoke = node.invoke
    def corrupted(action, payload):
        value = invoke(action, payload)
        if action is node.reconciliations['register']:
            if defect == 'wrong-identity': value['identity'] = dict(value['identity'], generation=999)
            if defect == 'stale-proof': value['observed_at'] = 1
        return value
    monkeypatch.setattr(node, 'invoke', corrupted)
    if defect == 'missing-effect': (root/'effects').unlink()
    if defect == 'full-disk': monkeypatch.setattr(rpc.shutil, 'disk_usage', lambda path: SimpleNamespace(free=0))
    with pytest.raises((ValueError, subprocess.CalledProcessError)):
        node.dispatch(request(current, 'reconcile', original['body']['id']))
    with node.connection() as connection:
        assert connection.execute('SELECT pending FROM checkpoint').fetchone()[0] == original['body']['id']
        assert node.recorded(connection, original['body']['id'])[0] == 'EXECUTING'
    assert (node.root/'qualified.json').read_bytes() == before


@pytest.mark.parametrize('boundary', ['before-commit', 'after-commit'])
def test_sigkill_reconciliation_has_atomic_durable_outcome(host, boundary):
    current = reconcilable(host)
    node, key, root = current
    original = pending_effect(current)
    envelope = request(current, 'reconcile', original['body']['id'])
    program = '''import json,os,signal,sys
from control.mesh_host_rpc import Host
node=Host(json.loads(sys.argv[1]),sys.argv[2])
if sys.argv[4]=='before-commit':
    old=node.recorded
    def recorded(connection,identifier):
        value=old(connection,identifier)
        if connection.in_transaction and value[0]=='COMPLETED':os.kill(os.getpid(),signal.SIGKILL)
        return value
    node.recorded=recorded
else:
    old=node.response
    def response(request,result):
        if request['action']=='reconcile':os.kill(os.getpid(),signal.SIGKILL)
        return old(request,result)
    node.response=response
node.dispatch(json.loads(sys.argv[3]))
'''
    child = subprocess.run([sys.executable, '-c', program, json.dumps(node.config), node.pin,
                            json.dumps(envelope), boundary], timeout=15)
    assert child.returncode == -signal.SIGKILL
    result = node.dispatch(request(current, 'result', original['body']['id']))['body']['result']
    assert result['state'] == ('EXECUTING' if boundary == 'before-commit' else 'COMPLETED')
    node.dispatch(request(current, 'reconcile', original['body']['id']))
    assert (root/'effects').read_text() == 'actual-uncertain-effect\n'


def test_reconciled_evidence_survives_two_history_rollovers(host):
    current = reconcilable(host)
    node, key, root = current
    original = pending_effect(current)
    settled = node.dispatch(request(current, 'reconcile', original['body']['id']))['body']['result']['response']
    for index in range(70):
        node.dispatch(request(current, 'register', dict(operation='later-'+str(index))))
    with node.connection() as connection:
        assert connection.execute('SELECT archived FROM checkpoint').fetchone()[0] >= 32
        assert node.recorded(connection, original['body']['id'])[1] == settled
        assert connection.execute('SELECT state FROM requests WHERE id=?', (original['body']['id'],)).fetchone()[0] == 'ARCHIVED'
    assert (root/'effects').read_text().splitlines().count('actual-uncertain-effect') == 1


def test_real_child_effect_and_response_loss_do_not_reexecute(host):
    node, key, root = host
    node.dispatch(request(host, 'qualify', boot_id=None))
    envelope = request(host, 'register', dict(operation='unit-write-one'))
    answer = node.dispatch(envelope)
    assert node.dispatch(envelope) == answer
    result = node.dispatch(request(host, 'result', envelope['body']['id']))
    assert rpc.verified(result, node.config['receipt_public'])['result']['response'] == answer
    assert (root/'effects').read_text() == 'unit-write-one\n'


@pytest.mark.parametrize('change', [dict(generation=2), dict(target='d'*32), dict(config_sha256='e'*64),
    dict(controller='e'*32), dict(boot_id='00000000-0000-0000-0000-000000000000'),
    dict(issued_at=1, deadline=2), dict(action='shell')])
def test_reject_stale_or_rebound_request_before_effect(host, change):
    node, key, root = host
    with pytest.raises(ValueError):
        node.dispatch(request(host, **dict(dict(action='register', payload=dict(operation='forbidden')), **change)))
    assert not (root/'effects').exists()


def test_distinct_key_and_actual_local_machine_are_mandatory(host):
    node, key, root = host
    for changed in (dict(node.config, machine_id='e'*32), dict(node.config,
                    receipt_public=node.config['controller']['public'])):
        with pytest.raises(ValueError):
            rpc.Host(changed, rpc.digest(rpc.canonical(changed)))


def test_unknown_effect_blocks_new_business_and_qualification(host):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    envelope = request(host, 'register', dict(operation='unit-uncertain', fail=True))
    with pytest.raises(subprocess.CalledProcessError) as failure:
        node.dispatch(envelope)
    assert failure.value.returncode == 75
    assert node.dispatch(envelope)['body']['result']['state'] == 'UNKNOWN'
    for action, payload in [('register', dict(operation='forbidden')), ('qualify', None)]:
        with pytest.raises(ValueError, match='UNRESOLVED'):
            node.dispatch(request(host, action, payload))
    assert (root/'effects').read_text() == 'unit-uncertain\n'


def test_actual_sigkill_after_effect_preserves_unknown(host):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    envelope = request(host, 'register', dict(operation='unit-kill', crash=True))
    script = ('import sys,json;from control.mesh_host_rpc import Host;'
              'config=json.loads(sys.argv[1]);Host(config,sys.argv[2]).dispatch(json.loads(sys.argv[3]))')
    child = subprocess.run([sys.executable, '-c', script, json.dumps(node.config), node.pin,
                            json.dumps(envelope)], timeout=10)
    assert child.returncode == -signal.SIGKILL
    assert node.dispatch(envelope)['body']['result']['state'] == 'UNKNOWN'
    assert (root/'effects').read_text() == 'unit-kill\n'


def test_changed_boot_requires_actual_qualification(host, monkeypatch):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    next_boot = root/'next-boot'
    next_boot.write_text('11223344-1122-3344-5566-778899aabbcc')
    monkeypatch.setattr(rpc, 'BOOT', next_boot)
    with pytest.raises(ValueError, match='REQUALIFICATION'):
        node.dispatch(request(host, 'register', dict(operation='forbidden')))
    node.dispatch(request(host, 'qualify', boot_id=None))
    node.dispatch(request(host, 'register', dict(operation='unit-new-boot')))
    assert (root/'effects').read_text() == 'unit-new-boot\n'


def test_changed_handler_or_corrupt_saved_response_is_rejected(host):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    envelope = request(host, 'register', dict(operation='unit-original'))
    node.dispatch(envelope)
    with node.connection() as connection:
        connection.execute('UPDATE requests SET response=?', (rpc.canonical(dict(body={}, signature='0'*128)),))
    with pytest.raises(Exception):
        node.dispatch(envelope)
    with pytest.raises(Exception):
        node.dispatch(request(host, 'result', envelope['body']['id']))
    (root/'handler.py').write_text('raise SystemExit(0)\n')
    with pytest.raises(ValueError, match='SOURCE_CHANGED'):
        node.dispatch(request(host, 'qualify'))
    assert (root/'effects').read_text() == 'unit-original\n'


def test_missing_established_journal_never_reinitializes(host):
    node, key, root = host
    (node.root/'requests.sqlite3').unlink()
    with pytest.raises(OSError):
        node.dispatch(request(host, 'status', boot_id=None))
    with pytest.raises(ValueError, match='FRESH_STATE'):
        node.prepare()


def test_missing_replay_record_is_not_silently_accepted(host):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    envelope = request(host, 'register', dict(operation='unit-once'))
    node.dispatch(envelope)
    with node.connection() as connection:
        connection.execute('DELETE FROM requests')
    with pytest.raises(ValueError, match='JOURNAL_COUNT'):
        node.dispatch(envelope)
    assert (root/'effects').read_text() == 'unit-once\n'


def test_unadmitted_authority_cannot_create_business_intent(host, monkeypatch):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    invoke = node.invoke
    def deny(action, payload):
        return dict(result='INACTIVE') if action == node.config['authorization'] else invoke(action, payload)
    monkeypatch.setattr(node, 'invoke', deny)
    with pytest.raises(ValueError, match='AUTHORITY_NOT_ADMITTED'):
        node.dispatch(request(host, 'register', dict(operation='forbidden')))
    with node.connection() as connection:
        assert connection.execute('SELECT count(*) FROM requests').fetchone() == (0,)
    assert not (root/'effects').exists()


def test_successful_process_exit_is_not_a_settled_business_result(host):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    envelope = request(host, 'register', dict(operation='uncertain-business', result='UNKNOWN'))
    with pytest.raises(ValueError, match='UNSETTLED_RESULT'):
        node.dispatch(envelope)
    assert node.dispatch(envelope)['body']['result']['state'] == 'UNKNOWN'
    with pytest.raises(ValueError, match='UNRESOLVED'):
        node.dispatch(request(host, 'register', dict(operation='forbidden')))
    assert (root/'effects').read_text() == 'uncertain-business\n'


def test_oversized_pin_is_refused_before_read(host, monkeypatch):
    node, key, root = host
    path = root/'oversized'
    with path.open('wb') as stream:
        stream.truncate(64 * rpc.LIMIT + 1)
    original = Path.read_bytes

    def bounded_read(candidate):
        assert candidate != path, 'OVERSIZED_SOURCE_MUST_NOT_BE_READ'
        return original(candidate)

    monkeypatch.setattr(Path, 'read_bytes', bounded_read)
    with pytest.raises(ValueError, match='PIN_FILE'):
        rpc.pinned(dict(path=str(path), sha256='0'*64))


def test_authorization_cannot_start_an_expired_request(host, monkeypatch):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    envelope = request(host, 'register', dict(operation='expired-during-authorization'))
    invoke = node.invoke

    def delayed(action, payload):
        result = invoke(action, payload)
        if action == node.config['authorization']:
            monkeypatch.setattr(rpc.time, 'time', lambda: envelope['body']['deadline']+1)
        return result

    monkeypatch.setattr(node, 'invoke', delayed)
    with pytest.raises(ValueError, match='EXPIRED'):
        node.dispatch(envelope)
    assert not (root/'effects').exists()
    with node.connection() as connection:
        assert connection.execute('SELECT count(*) FROM requests').fetchone() == (0,)


def test_old_boot_completion_is_readable_without_replay(host, monkeypatch):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    envelope = request(host, 'register', dict(operation='previous-boot'))
    response = node.dispatch(envelope)
    changed = root/'changed-boot'
    changed.write_text('11223344-1122-3344-5566-778899aabbcc')
    monkeypatch.setattr(rpc, 'BOOT', changed)
    result = node.dispatch(request(host, 'result', envelope['body']['id'], boot_id=None))
    assert result['body']['result']['response'] == response
    with pytest.raises(ValueError, match='STALE_BOOT'):
        node.dispatch(envelope)
    assert (root/'effects').read_text() == 'previous-boot\n'


def test_disk_reserve_refuses_before_intent_or_effect(host, monkeypatch):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    monkeypatch.setattr(rpc.shutil, 'disk_usage', lambda path: SimpleNamespace(free=0))
    with pytest.raises(ValueError, match='DISK_RESERVE'):
        node.dispatch(request(host, 'register', dict(operation='no-space')))
    with node.connection() as connection:
        assert connection.execute('SELECT count(*) FROM requests').fetchone() == (0,)
    assert not (root/'effects').exists()


def test_result_too_large_for_readback_remains_unknown(host, monkeypatch):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    invoke = node.invoke

    def oversized(action, payload):
        value = invoke(action, payload)
        if action['mutating']:
            value['large'] = 'x' * (rpc.LIMIT // 4)
        return value

    monkeypatch.setattr(node, 'invoke', oversized)
    envelope = request(host, 'register', dict(operation='large-result'))
    with pytest.raises(ValueError, match='UNSETTLED_RESULT'):
        node.dispatch(envelope)
    assert node.dispatch(envelope)['body']['result']['state'] == 'UNKNOWN'
    assert (root/'effects').read_text() == 'large-result\n'


def test_empty_boot_identity_is_never_qualified(host, monkeypatch):
    node, key, root = host
    empty = root/'empty-boot'
    empty.write_bytes(b'')
    monkeypatch.setattr(rpc, 'BOOT', empty)
    with pytest.raises(ValueError, match='LOCAL_BOOT'):
        node.identity()


def test_forged_signature_never_reaches_a_handler(host):
    node, key, root = host
    forged = request(host, 'register', dict(operation='forged'))
    forged['signature'] = '0'*128
    from cryptography.exceptions import InvalidSignature
    with pytest.raises(InvalidSignature):
        node.dispatch(forged)
    assert not (root/'effects').exists()


def test_authenticated_id_reuse_cannot_change_payload(host):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    original = request(host, 'register', dict(operation='original'))
    node.dispatch(original)
    changed = rpc.signed(dict(original['body'], payload=dict(operation='substitution')), key)
    with pytest.raises(ValueError, match='ID_REUSE'):
        node.dispatch(changed)
    assert (root/'effects').read_text() == 'original\n'


def filled_history(host, count, padding=0):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    requests = []
    for sequence in range(count):
        envelope = request(host, 'register', dict(operation='history-'+str(sequence), padding=os.urandom(padding).hex()))
        requests.append((envelope, node.dispatch(envelope)))
    return requests


def test_history_rolls_twice_and_retains_all_replay_results(host):
    node, key, root = host
    requests = filled_history(host, 2 * rpc.ACTIVE_LIMIT + 1)
    with node.connection() as connection:
        assert connection.execute("SELECT count(*) FROM requests WHERE state='COMPLETED'").fetchone()[0] <= rpc.ACTIVE_LIMIT
        assert connection.execute('SELECT archived FROM checkpoint').fetchone()[0] >= 2 * rpc.ARCHIVE_BATCH
    for envelope, response in requests:
        assert node.dispatch(envelope) == response
        assert node.dispatch(request(host, 'result', envelope['body']['id']))['body']['result']['response'] == response
    assert len((root/'effects').read_text().splitlines()) == len(requests)


def test_archive_corruption_blocks_readback_and_scrub_before_new_effect(host):
    node, key, root = host
    requests = filled_history(host, rpc.ACTIVE_LIMIT + 1)
    with node.connection() as connection:
        connection.execute("UPDATE archives SET payload=x'00' WHERE position=1")
    with pytest.raises(ValueError, match='ARCHIVE_INTEGRITY'):
        node.dispatch(request(host, 'result', requests[0][0]['body']['id']))
    with pytest.raises(ValueError, match='ARCHIVE_INTEGRITY'):
        node.dispatch(request(host, 'register', dict(operation='after-corruption')))
    assert 'after-corruption' not in (root/'effects').read_text()


@pytest.mark.parametrize('boundary', ['before', 'after'])
def test_sigkill_archive_transaction_recovers_without_reexecution(host, boundary):
    node, key, root = host
    requests = filled_history(host, rpc.ACTIVE_LIMIT)
    program = '''import os,signal,sys,json,sqlite3
from control.mesh_host_rpc import Host
original=sqlite3.connect
class Connection:
    def __init__(self,*args,**kwargs):self.value=original(*args,**kwargs)
    def __getattr__(self,name):return getattr(self.value,name)
    def commit(self):
        if sys.argv[3]=='before':os.kill(os.getpid(),signal.SIGKILL)
        self.value.commit()
        os.kill(os.getpid(),signal.SIGKILL)
sqlite3.connect=Connection
host=Host(json.loads(sys.argv[1]),sys.argv[2])
with host.connection() as connection:host.history(connection)
'''
    result = subprocess.run([sys.executable, '-c', program, json.dumps(node.config), node.pin, boundary], timeout=10)
    assert result.returncode == -signal.SIGKILL
    with node.connection() as connection:
        archived = connection.execute('SELECT archived FROM checkpoint').fetchone()[0]
        assert archived == (0 if boundary == 'before' else rpc.ARCHIVE_BATCH)
    for envelope, response in requests:
        assert node.dispatch(envelope) == response
    node.dispatch(request(host, 'register', dict(operation='after-archive-crash')))
    assert len((root/'effects').read_text().splitlines()) == rpc.ACTIVE_LIMIT+1


def test_actual_sqlite_full_leaves_original_completed_records(host):
    node, key, root = host
    requests = filled_history(host, rpc.ACTIVE_LIMIT, padding=8192)
    with node.connection() as connection:
        connection.execute('CREATE TABLE ballast(data BLOB)')
        free_pages = connection.execute('PRAGMA freelist_count').fetchone()[0]
        page_size = connection.execute('PRAGMA page_size').fetchone()[0]
        connection.execute('INSERT INTO ballast VALUES (zeroblob(?))', ((free_pages+4)*page_size,))
        assert connection.execute('PRAGMA freelist_count').fetchone() == (0,)
        page_count = connection.execute('PRAGMA page_count').fetchone()[0]
        connection.execute('PRAGMA max_page_count='+str(page_count))
        with pytest.raises(sqlite3.OperationalError, match='full'):
            node.history(connection)
        assert connection.execute('SELECT archived FROM checkpoint').fetchone() == (0,)
        assert connection.execute("SELECT count(*) FROM requests WHERE state='COMPLETED'").fetchone() == (rpc.ACTIVE_LIMIT,)
    for envelope, response in requests:
        assert node.dispatch(envelope) == response
    assert len((root/'effects').read_text().splitlines()) == rpc.ACTIVE_LIMIT


def test_history_never_archives_unknown_or_discards_its_evidence(host):
    node, key, root = host
    filled_history(host, rpc.ACTIVE_LIMIT)
    unknown = request(host, 'register', dict(operation='unresolved-history', fail=True))
    with pytest.raises(subprocess.CalledProcessError):
        node.dispatch(unknown)
    with node.connection() as connection:
        before = connection.execute('SELECT * FROM requests WHERE id=?', (unknown['body']['id'],)).fetchone()
        node.history(connection)
        assert connection.execute('SELECT * FROM requests WHERE id=?', (unknown['body']['id'],)).fetchone() == before
    assert node.dispatch(unknown)['body']['result']['state'] == 'UNKNOWN'
    with pytest.raises(ValueError, match='UNRESOLVED'):
        node.dispatch(request(host, 'register', dict(operation='forbidden-after-history')))


def test_durable_sequence_floor_survives_replay_index_key_corruption(host):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    original = request(host, 'register', dict(operation='before-index-corruption'))
    node.dispatch(original)
    with node.connection() as connection:
        connection.execute('UPDATE requests SET id=?', ('9'*64,))
    with pytest.raises(ValueError, match='SEQUENCE_RETIRED_NO_REPLAY'):
        node.dispatch(original)
    assert (root/'effects').read_text() == 'before-index-corruption\n'


def test_counter_floor_corruption_is_detected_before_new_effect(host):
    node, key, root = host
    node.dispatch(request(host, 'qualify'))
    node.dispatch(request(host, 'register', dict(operation='before-floor-corruption')))
    with node.connection() as connection:
        connection.execute('UPDATE checkpoint SET high_water=0')
    with pytest.raises(ValueError, match='FLOOR_INTEGRITY'):
        node.dispatch(request(host, 'register', dict(operation='after-floor-corruption')))
    assert (root/'effects').read_text() == 'before-floor-corruption\n'


def test_old_journal_layout_is_not_reset_or_silently_migrated(host):
    node, key, root = host
    marker = node.root/'initialized.json'
    rpc.atomic(marker, rpc.canonical(dict(config_sha256=node.pin, schema=rpc.PURPOSE)))
    before = (node.root/'requests.sqlite3').read_bytes()
    with pytest.raises(ValueError, match='JOURNAL_BINDING'):
        node.dispatch(request(host, 'status', boot_id=None))
    assert (node.root/'requests.sqlite3').read_bytes() == before


def test_unresolved_validation_uses_only_the_partial_pending_index(host):
    node, key, root = host
    with node.connection() as connection:
        plan = connection.execute("EXPLAIN QUERY PLAN SELECT id FROM requests INDEXED BY request_pending "
            "WHERE state NOT IN ('COMPLETED','ARCHIVED') LIMIT 2").fetchall()
    assert all('USING INDEX request_pending' in row[3] for row in plan)


@pytest.fixture
def outbound(host):
    from scripts.mesh_rpc_outbound import Outbound
    node, key, root = host
    directory = root/'outgoing'
    directory.mkdir(mode=0o700)
    config = dict(target=node.config['machine_id'], role=node.config['role'],
                  generation=node.config['generation'], config_sha256=node.pin,
                  receipt_public=node.config['receipt_public'], controller=node.config['controller']['machine_id'])
    peer = SimpleNamespace(root=directory, config=config, key=key)
    return Outbound(peer), peer


def outgoing_record(host, outbound, sequence, *, uncertain=False, unknown_result=False):
    node, key, root = host
    ledger, peer = outbound
    envelope = request(host, 'register', dict(operation='outgoing-'+str(sequence)))
    answer = node.response(envelope['body'], dict(state='UNKNOWN', replay_permitted=False) if unknown_result
                           else dict(result='UNIT_EFFECT_APPLIED', operation='outgoing-'+str(sequence)))
    with ledger.session(envelope['body']['id']) as directory:
        directory.mkdir(mode=0o700)
        rpc.sync(directory.parent)
        rpc.atomic(directory/'request.json', rpc.canonical(envelope))
        rpc.atomic(directory/('unknown.json' if uncertain else 'response.json'),
                   rpc.canonical(dict(result='UNKNOWN_NO_REPLAY') if uncertain else answer))
    return directory, envelope, answer


def test_outbound_history_rolls_twice_and_retired_ids_cannot_be_sent_again(host, outbound):
    ledger, peer = outbound
    records = [outgoing_record(host, outbound, sequence) for sequence in range(66)]
    assert ledger.verify()['generation'] == 3
    assert len(list((peer.root/'records/publications/rpc').iterdir())) == 18
    retired = [record for record in records if not record[0].exists()]
    assert len(retired) == 48
    with pytest.raises(ValueError, match='RETIRED_REPLAY'):
        with ledger.session(retired[0][1]['body']['id']):
            pytest.fail('retired request reached dispatch')


def test_outbound_reconciliation_keeps_signed_proof_across_rollovers(host, outbound):
    node, key, root = host
    ledger, peer = outbound
    original = request(host, 'register', dict(operation='proved-original'))
    proof = node.response(original['body'], dict(result='UNIT_EFFECT_APPLIED'))
    envelope = request(host, 'reconcile', original['body']['id'], id='0'*64)
    answer = node.response(envelope['body'], dict(state='COMPLETED', response=proof, replay_permitted=False))
    with ledger.session(envelope['body']['id']) as directory:
        directory.mkdir(mode=0o700)
        rpc.atomic(directory/'request.json', rpc.canonical(envelope))
        rpc.atomic(directory/'response.json', rpc.canonical(answer))
    for sequence in range(80):
        outgoing_record(host, outbound, sequence)
    assert ledger.verify()['generation'] >= 2
    assert not directory.exists()
    ledger.settlement(dict(request=envelope, response=answer))


@pytest.mark.parametrize('defect', ['unknown', 'replay', 'wrong-original', 'wrong-generation'])
def test_outbound_reconciliation_refuses_unbound_or_uncertain_proof(host, outbound, defect):
    node, key, root = host
    ledger, peer = outbound
    original = request(host, 'register', dict(operation='original'))
    proof = node.response(original['body'], dict(result='UNIT_EFFECT_APPLIED'))
    envelope = request(host, 'reconcile', original['body']['id'])
    result = dict(state='COMPLETED', response=proof, replay_permitted=False)
    if defect == 'unknown': result['state'] = 'UNKNOWN'
    if defect == 'replay': result['replay_permitted'] = True
    if defect in ('wrong-original', 'wrong-generation'):
        body = proof['body']
        if defect == 'wrong-original': body['request_id'] = 'f'*64
        else: body['identity']['generation'] += 1
        result['response'] = rpc.signed(body, node.key)
    answer = node.response(envelope['body'], result)
    with pytest.raises(ValueError, match='RECONCILIATION'):
        ledger.settlement(dict(request=envelope, response=answer))


@pytest.mark.parametrize('kind', ['missing-response', 'unknown-response'])
def test_outbound_never_archives_unknown_or_ambiguous_evidence(host, outbound, kind):
    ledger, peer = outbound
    directory, envelope, answer = outgoing_record(host, outbound, 0,
        uncertain=kind == 'missing-response', unknown_result=kind == 'unknown-response')
    original = {path.name: path.read_bytes() for path in directory.iterdir()}
    for sequence in range(1, 80):
        outgoing_record(host, outbound, sequence)
    assert {path.name: path.read_bytes() for path in directory.iterdir()} == original
    assert ledger.verify()['generation'] >= 3


def test_outbound_forged_receipt_cannot_authorize_archival(host, outbound):
    ledger, peer = outbound
    records = [outgoing_record(host, outbound, sequence) for sequence in range(32)]
    first = min(records, key=lambda record: record[0].name)
    forged = dict(first[2], signature='0'*128)
    rpc.atomic(first[0]/'response.json', rpc.canonical(forged))
    from cryptography.exceptions import InvalidSignature
    with pytest.raises(InvalidSignature):
        outgoing_record(host, outbound, 33)
    assert all(record[0].exists() for record in records)


def test_outbound_archive_corruption_fails_before_new_dispatch(host, outbound):
    ledger, peer = outbound
    for sequence in range(33):
        outgoing_record(host, outbound, sequence)
    with ledger.database() as connection:
        connection.execute("UPDATE batches SET payload=x'00' WHERE generation=1")
    before = set((peer.root/'records/publications/rpc').iterdir())
    with pytest.raises(ValueError):
        outgoing_record(host, outbound, 34)
    assert set((peer.root/'records/publications/rpc').iterdir()) == before


@pytest.mark.parametrize('boundary', ['committed', 'unlink'])
def test_outbound_sigkill_replays_only_archive_cleanup(host, outbound, boundary):
    ledger, peer = outbound
    records = [outgoing_record(host, outbound, sequence) for sequence in range(32)]
    fixture = host[2]/'outbound-fixture.json'
    rpc.atomic(fixture, rpc.canonical(dict(root=str(peer.root), config=peer.config,
                                        key=peer.key.private_bytes_raw().hex())))
    program = '''import os,signal,sys,json
from pathlib import Path
from types import SimpleNamespace
from control import mesh_host_rpc as rpc
from scripts.mesh_rpc_outbound import Outbound
value=json.loads(Path(sys.argv[1]).read_bytes())
peer=SimpleNamespace(root=Path(value['root']),config=value['config'],key=rpc.Ed25519PrivateKey.from_private_bytes(bytes.fromhex(value['key'])))
ledger=Outbound(peer)
def cleanup(connection,row):
    if sys.argv[2]=='unlink':
        record=ledger.unpack(row)['records'][0]
        path=peer.root/next(iter(record['files']))
        path.unlink();rpc.sync(path.parent)
    os.kill(os.getpid(),signal.SIGKILL)
ledger.cleanup=cleanup
with ledger.session('f'*64):raise RuntimeError('ARCHIVE_NOT_EXERCISED')
'''
    result = subprocess.run([sys.executable, '-c', program, str(fixture), boundary], timeout=15)
    assert result.returncode == -signal.SIGKILL
    with ledger.session('e'*64):
        pass
    assert ledger.verify()['generation'] == 1
    assert len(list((peer.root/'records/publications/rpc').iterdir())) == 16
    with pytest.raises(ValueError, match='RETIRED_REPLAY'):
        with ledger.session(min(record[0].name for record in records)):
            pytest.fail('archive recovery allowed request reexecution')


def test_outbound_low_disk_retains_original_files(host, outbound, monkeypatch):
    from scripts import mesh_runtime_history as history
    ledger, peer = outbound
    records = [outgoing_record(host, outbound, sequence) for sequence in range(32)]
    monkeypatch.setattr(history.shutil, 'disk_usage', lambda path: SimpleNamespace(free=0))
    with pytest.raises(ValueError, match='DISK_RESERVE'):
        outgoing_record(host, outbound, 33)
    assert all(record[0].exists() for record in records)


def test_outbound_actual_sqlite_full_keeps_active_records_and_replay_checkpoint(host, outbound, monkeypatch):
    ledger, peer = outbound
    records = [outgoing_record(host, outbound, sequence) for sequence in range(32)]
    original = ledger.database

    @contextmanager
    def full_database():
        with original() as connection:
            pages = connection.execute('PRAGMA page_count').fetchone()[0]
            connection.execute('PRAGMA max_page_count='+str(pages))
            yield connection

    monkeypatch.setattr(ledger, 'database', full_database)
    with pytest.raises(sqlite3.OperationalError, match='full'):
        outgoing_record(host, outbound, 33)
    assert all(record[0].exists() for record in records)
    with original() as connection:
        assert ledger.checkpoint(connection)[0] == 0
        assert connection.execute('SELECT count(*) FROM retired').fetchone() == (0,)


def test_outbound_partial_response_never_disappears_during_archival(host, outbound):
    ledger, peer = outbound
    records = [outgoing_record(host, outbound, sequence) for sequence in range(32)]
    partial = min(record[0] for record in records)/'response.json'
    partial.write_bytes(b'{"body":')
    with pytest.raises(ValueError):
        outgoing_record(host, outbound, 33)
    assert partial.read_bytes() == b'{"body":'
    assert all(record[0].exists() for record in records)


def test_outbound_legacy_layout_and_missing_database_never_reset(host, outbound):
    from scripts.mesh_rpc_outbound import Outbound
    ledger, peer = outbound
    legacy = peer.root/('b'*64)
    legacy.mkdir()
    with pytest.raises(ValueError, match='LEGACY_OR_UNKNOWN_LAYOUT'):
        Outbound(peer)
    legacy.rmdir()
    outgoing_record(host, outbound, 1)
    ledger.path.unlink()
    with pytest.raises(ValueError, match='DATABASE_MISSING'):
        outgoing_record(host, outbound, 2)


def test_unqualified_generic_history_cannot_archive_rpc(outbound):
    from scripts.mesh_runtime_history import History
    ledger, peer = outbound
    with pytest.raises(ValueError, match='RPC_HISTORY_VERIFIER_REQUIRED'):
        History.settlement(ledger, dict(effect_id=ledger.effect_id, value=dict(result='RPC_PUBLISHED')))


@pytest.mark.parametrize('replacement', ('symlink', 'file', 'public-directory'))
def test_outbound_rejects_nonprivate_or_aliased_child_before_dispatch(host, outbound, replacement):
    ledger, peer = outbound
    directory, envelope, response = outgoing_record(host, outbound, 1)
    saved = directory.with_name('b'*64)
    directory.rename(saved)
    if replacement == 'symlink':
        directory.symlink_to(saved, target_is_directory=True)
    elif replacement == 'file':
        directory.write_bytes(b'not a directory')
    else:
        directory.mkdir(mode=0o755)
        directory.chmod(0o755)
    with pytest.raises(ValueError, match='RPC_OUTBOUND_PRIVATE_DIRECTORY'):
        outgoing_record(host, outbound, 2)
    assert rpc.document((saved/'request.json').read_bytes()) == envelope
    assert rpc.document((saved/'response.json').read_bytes()) == response
