import copy
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

from scripts import owner_week_http_sandbox as native


def test_native_paid_readback_isolates_the_existing_api_package_namespace(monkeypatch):
    from types import SimpleNamespace
    from scripts import owner_week_service_sandbox as sandbox
    observed = []
    expected = [dict(scope='OFFLINE_FORMAT_ONLY'), dict(archive_sha256=native.PAID_SHA)]
    monkeypatch.setattr(Path, 'exists', lambda path: str(path) == '/opt/fc-test/native-executor.json')
    def isolated(command, **options):
        observed.append(command)
        assert command == ['/usr/bin/python3.14', '-I', '-B', str(Path(native.__file__).resolve()), '--paid-readback-isolated']
        assert options['env'] == dict(PATH='/usr/bin:/bin', LANG='C')
        return SimpleNamespace(stdout=json.dumps(expected).encode())
    monkeypatch.setattr(sandbox, 'run', isolated)
    assert native.paid_readback() == expected
    assert len(observed) == 1


def test_material_preparation_uses_isolated_bytecode_free_entrypoint():
    tree = ast.parse(Path(native.__file__).read_text())
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'prepare_tree')
    commands = [node.args[0] for node in ast.walk(function) if isinstance(node, ast.Call) and
        isinstance(node.func, ast.Name) and node.func.id == 'run' and node.args and isinstance(node.args[0], ast.List)]
    selected = next(command for command in commands if any(isinstance(value, ast.Constant) and value.value == '--materials'
                                                          for value in command.elts))
    assert [value.value for value in selected.elts if isinstance(value, ast.Constant)] == [
        'chroot', '/usr/bin/python3.14', '-I', '-B', '/opt/fc-source/scripts/owner_week_http_sandbox.py', '--materials']


def test_shared_issuance_interpreter_is_preserved(tmp_path):
    executable = tmp_path / 'usr/bin/python3.14'
    executable.parent.mkdir(parents=True)
    executable.write_bytes(b'isolated-interpreter-placeholder')
    interpreter = native.prepare_interpreter(tmp_path)
    before = interpreter.lstat()
    with pytest.raises(FileExistsError):
        interpreter.symlink_to('/usr/bin/python3.14')
    assert native.prepare_interpreter(tmp_path) == interpreter
    assert interpreter.lstat().st_ino == before.st_ino
    assert os.readlink(interpreter) == '/usr/bin/python3.14'


@pytest.mark.parametrize('kind', ['regular', 'foreign', 'missing-target'])
def test_shared_interpreter_refuses_foreign_or_missing_runtime(tmp_path, kind):
    interpreter = tmp_path / str(native.ROOT / 'venv/bin/python').lstrip('/')
    interpreter.parent.mkdir(parents=True)
    if kind == 'regular':
        interpreter.write_bytes(b'foreign')
    else:
        interpreter.symlink_to('/usr/bin/other' if kind == 'foreign' else '/usr/bin/python3.14')
    with pytest.raises(Exception, match='HTTP_EXISTING_INTERPRETER_CHANGED'):
        native.prepare_interpreter(tmp_path)


@pytest.mark.parametrize('metadata', [{}, {'environment_files_dbus': None},
    {'environment_files_dbus': {'type': 'a(sb)'}},
    {'environment_files_dbus': {'type': 's', 'data': []}},
    {'environment_files_dbus': {'type': 'a(sb)', 'data': None}}])
def test_unobserved_environment_files_never_becomes_empty(metadata):
    with pytest.raises(ValueError, match='HTTP_ENVIRONMENT_FILES_UNKNOWN'):
        native.environment_files(metadata)


def test_observed_empty_environment_files_and_unbound_files():
    assert native.environment_files({'environment_files_dbus': {'type': 'a(sb)', 'data': []}}) == []
    with pytest.raises(ValueError, match='HTTP_ENVIRONMENT_FILES_BINDINGS_REQUIRED'):
        native.environment_files({'environment_files_dbus': {'type': 'a(sb)', 'data': [['/etc/private-env', False]]}})


def accepted(clock_shift=0):
    result = dict(binding_restored=True, operation='test', cases={})
    readbacks = {}
    for index, node in enumerate(native.NODES, 1):
        expected = dict(device=node, public_identity=node + '-identity', public_key=node + '-key', tcp_id=node + '-tcp',
                        address='10.91.' + str(index) + '.2/32', gateway_id='nl-amsterdam-' + str(index), catalog={})
        cases = {name: dict(started_at=index * 10 + offset, finished_at=index * 10 + offset + .1,
                            response=dict(status=status)) for offset, (name, status) in enumerate(
                                [('bad-proof', 400), ('positive', 200), ('spent-proof', 403), ('bad-binding', 503)])}
        cases['positive']['response']['body'] = dict(device=node, country='nl', address=expected['address'],
            tcp_id=expected['tcp_id'], gateway_id=expected['gateway_id'], catalog={})
        result['cases'][node] = dict(expected=expected, cases=cases, binding_negative_proof_consumed=1,
            api_device=[node, expected['public_identity'], expected['public_key'], expected['tcp_id'], 0])
        record = dict(node=node, returncode=0, operation='test', at=index * 10 + 1.05 + clock_shift,
                      receiver_sha256=native.RECEIVER_SHA, paid_sha256=native.PAID_SHA,
                      request={name: expected[name] for name in ('device', 'public_key', 'tcp_id')},
                      response=dict(public_key=expected['public_key'], address=expected['address'], transport='amneziawg-3.1'))
        readbacks[node] = dict(node=node, records=[record], peers=[[1, expected['public_key']]],
            awg=expected['public_key'] + ' ' + expected['address'],
            tcp=dict(users=[dict(email=node + '@family.test', account=dict(id=expected['tcp_id']))]),
            state=dict(schema=1, node=expected['gateway_id'], records={node: dict(applied=dict(allowed=True),
                decision={name: expected[name] for name in ('device', 'public_key', 'tcp_id')})}),
            paid_validation=dict(validated=True, archive_sha256=native.PAID_SHA))
    result['causal_readbacks'] = []
    current = {node: dict(node=node, records=[]) for node in native.NODES}
    for selected in native.NODES:
        for mode in ('bad-proof', 'positive', 'spent-proof', 'bad-binding'):
            for phase in ('before', 'after'):
                if mode == 'positive' and phase == 'after':
                    current[selected]['records'] = copy.deepcopy(readbacks[selected]['records'])
                result['causal_readbacks'].append(dict(barrier=dict(phase=phase, node=selected,
                    case=mode, operation='test'), readbacks=copy.deepcopy(current)))
    return result, readbacks


def test_evaluator_positive_and_exact_reply():
    result, readbacks = accepted()
    assert native.evaluate(result, readbacks) == 'PASS'
    readbacks['nl1']['records'][0]['response']['unexpected'] = True
    with pytest.raises(Exception, match='HTTP_RECEIVER_REPLY'):
        native.evaluate(result, readbacks)


@pytest.mark.parametrize('defect', ['missing', 'binding', 'proof', 'tcp', 'awg', 'paid', 'cross-route'])
def test_independent_readbacks_fail_closed(defect):
    result, readbacks = accepted()
    if defect == 'missing':
        readbacks['nl1']['records'] = []
    elif defect == 'binding':
        result['binding_restored'] = False
    elif defect == 'proof':
        result['cases']['nl1']['binding_negative_proof_consumed'] = 0
    elif defect == 'tcp':
        readbacks['nl1']['tcp']['users'][0]['account']['id'] = 'other'
    elif defect == 'awg':
        readbacks['nl1']['peers'].append([2, 'other'])
    elif defect == 'paid':
        readbacks['nl1']['state']['records']['nl1']['applied']['allowed'] = False
    else:
        readbacks['nl2']['records'][0]['node'] = 'nl1'
    with pytest.raises(Exception):
        native.evaluate(result, readbacks)


def test_failed_identity_has_no_http_exec(monkeypatch, capsys):
    monkeypatch.setattr(native.os, 'getuid', lambda: 23)
    called = []
    monkeypatch.setattr(native.os, 'execv', lambda *args: called.append(args))
    with pytest.raises(Exception, match='ROOT_CLIENT_IDENTITY'):
        native.client()
    assert '"consumer": "http"' in capsys.readouterr().err
    assert not called


@pytest.mark.parametrize('shift', [-3600, -1, 0, 1, 3, 4, 3600])
def test_unsynchronized_clocks_are_diagnostic_only(shift):
    result, readbacks = accepted(shift)
    assert native.evaluate(result, readbacks) == 'PASS'


@pytest.mark.parametrize('defect', ['dispatch', 'gateway', 'operation', 'lost', 'missing', 'gap'])
def test_causal_negative_observation_failures(defect):
    result, readbacks = accepted()
    observed = result['causal_readbacks'][1]['readbacks']
    if defect == 'dispatch':
        observed['nl1']['records'].append(copy.deepcopy(readbacks['nl1']['records'][0]))
    elif defect == 'gateway':
        observed['nl1']['node'] = 'nl2'
    elif defect == 'operation':
        result['causal_readbacks'][3]['readbacks']['nl1']['records'][0]['operation'] = 'foreign'
    elif defect == 'lost':
        observed['nl1'] = None
    elif defect == 'missing':
        result.pop('causal_readbacks')
    else:
        result['causal_readbacks'][2]['readbacks']['nl1']['records'] = readbacks['nl1']['records']
    with pytest.raises(Exception):
        native.evaluate(result, readbacks)


def test_initializer_exclusive_durable_and_no_symlink(tmp_path, monkeypatch):
    calls = []
    original = native.os.fsync
    def synced(descriptor):
        calls.append(os.fstat(descriptor).st_mode)
        return original(descriptor)
    monkeypatch.setattr(native.os, 'fsync', synced)
    native.initialize_paid_state(tmp_path, 'nl-amsterdam-1')
    path = tmp_path / 'transport-state.json'
    before = path.read_bytes()
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.stat().st_uid == os.geteuid()
    assert len(calls) == 2
    assert json.loads(before)['records'] == {}
    with pytest.raises(FileExistsError):
        native.initialize_paid_state(tmp_path, 'nl-amsterdam-1')
    assert path.read_bytes() == before
    path.unlink()
    target = tmp_path / 'untouched'
    target.write_bytes(b'preserve')
    path.symlink_to(target)
    with pytest.raises(FileExistsError):
        native.initialize_paid_state(tmp_path, 'nl-amsterdam-1')
    assert target.read_bytes() == b'preserve'


@pytest.mark.parametrize('node', ['nl-amsterdam-1', 'nl-amsterdam-2'])
@pytest.mark.parametrize('defect', ['valid', 'missing', 'node', 'schema', 'permissions', 'future', 'symlink'])
def test_actual_pinned_paid_load(tmp_path, node, defect):
    archive = os.environ.get('FC_HTTP_PAID_ARCHIVE')
    if not archive:
        pytest.skip('explicit installed paid archive required')
    policy = tmp_path / 'transport-enforcement.json'
    policy.write_text(json.dumps(dict(schema=1, profile='paid-transports-v2', node=node, enabled=True)))
    policy.chmod(0o600)
    if defect != 'missing':
        native.initialize_paid_state(tmp_path, node)
        path = tmp_path / 'transport-state.json'
        state = json.loads(path.read_bytes())
        if defect == 'node':
            state['node'] = 'gateway-ru'
        elif defect == 'schema':
            state['schema'] = 2
        elif defect == 'future':
            state['observed_at'] = int(time.time()) + 86400
        path.write_text(json.dumps(state))
        if defect == 'permissions':
            path.chmod(0o644)
        elif defect == 'symlink':
            target = tmp_path / 'other.json'
            path.rename(target)
            path.symlink_to(target)
    program = '''
import hashlib, json, sys
from pathlib import Path
from types import SimpleNamespace
archive, root, expected, defect = sys.argv[1:]
assert hashlib.sha256(Path(archive).read_bytes()).hexdigest() == expected
sys.path.insert(0, archive)
from control.friends import transport_gateway
assert transport_gateway.__file__ == archive + '/control/friends/transport_gateway.py'
try:
    state = transport_gateway.Gateway(SimpleNamespace(ROOT=Path(root))).load()
except (FileNotFoundError, ValueError) as error:
    assert defect != 'valid'
    print(type(error).__name__, str(error) if isinstance(error, ValueError) else 'MISSING_STATE')
else:
    assert defect == 'valid' and state['records'] == {}
    print('PINNED_VALID_EMPTY', transport_gateway.__file__)
'''
    answer = subprocess.run([sys.executable, '-I', '-c', program, archive, str(tmp_path), native.PAID_SHA, defect],
                            capture_output=True, text=True, timeout=10)
    assert answer.returncode == 0, answer.stderr
    print(node, defect, answer.stdout.strip())


@pytest.mark.parametrize('state', [None, {}, {'records': {}}])
def test_missing_paid_state_is_not_empty(state):
    with pytest.raises(Exception, match='HTTP_PAID_PRESTATE_UNKNOWN'):
        native.validate_empty_gateway(dict(node='nl1', state=state), 'nl1')


@pytest.mark.parametrize('lost', [False, True])
def test_host_barriers_wait_for_both_independent_observers(tmp_path, lost):
    result, readbacks = accepted()
    observations = result.pop('causal_readbacks')
    events = []
    class Controller:
        position = 0
        def request(self, action, **kwargs):
            events.append(action)
            if action == 'http-close':
                return dict(operation='test', cases={})
            if action == 'http-next':
                self.position += 1
            if self.position == len(observations):
                return dict(done=True, result=result)
            return dict(done=False, barrier=observations[self.position]['barrier'])
    controller = Controller()
    class Observer:
        def __init__(self, node):
            self.node = node
        def request(self, action, **kwargs):
            events.append(self.node)
            assert action == 'http-readback'
            if lost and self.node == 'nl2':
                raise RuntimeError('READBACK_LOST')
            return observations[controller.position]['readbacks'][self.node]
    actual = native.run_qualification(controller, {node.upper(): Observer(node) for node in native.NODES}, tmp_path)
    if lost:
        assert actual['observation_error'] == 'READBACK_LOST'
        assert events == ['http-qualify', 'nl1', 'nl2', 'http-close']
        assert not actual['causal_readbacks']
    else:
        assert events == ['http-qualify'] + ['nl1', 'nl2', 'http-next'] * 16
        assert native.evaluate(actual, readbacks) == 'PASS'
