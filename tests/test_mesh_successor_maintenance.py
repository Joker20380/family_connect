import copy
import importlib
import json
import os
import shlex
from pathlib import Path
import sys
import time
import subprocess
from types import SimpleNamespace

import pytest
from cryptography.exceptions import InvalidSignature

from control import mesh_host_rpc as rpc
from scripts import mesh_successor_distributed as distributed
from scripts import mesh_successor_host as host
from scripts import mesh_successor_maintenance as maintenance
from scripts import mesh_successor_receiver as receiver
from scripts import mesh_normal_target as target
from scripts.mesh_http_retirement import save
from test_mesh_successor_receiver import prepared, snapshot, write
from test_mesh_successor_host import local, ready, grant
from test_mesh_successor_distributed import contract, activate
from test_mesh_normal_target import runner_module

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='physical maintenance root-owned authority boundary')


def test_physical_receiver_uses_its_own_pinned_interpreter(tmp_path, monkeypatch):
    script = tmp_path/'physical.py'
    script.write_bytes(b'raise SystemExit(0)\n')
    plan = tmp_path/'physical.json'
    plan.write_bytes(target.canonical(dict(schema='fc-mesh-successor-distributed-v2',
        python=dict(path=str(Path(sys.executable).resolve()), sha256=target.digest(Path(sys.executable).resolve().read_bytes())))))
    binding = {name: dict(path=str(path), sha256=target.digest(path.read_bytes())) for name, path in
               (('script', script), ('plan', plan))}
    calls = []
    def command(arguments, budget):
        calls.append(arguments)
        return json.dumps(dict(source_sha256=binding['script']['sha256'], plan_sha256=binding['plan']['sha256'],
                               endpoints_sha256='e'*64))
    monkeypatch.setattr(target, 'command', command)
    target.receiver_command(dict(python='/wrong/application/interpreter', successor_receiver=binding), target.Budget(time.time()+10))
    assert calls[0][0] == str(Path(sys.executable).resolve())
    assert calls[0][-1] == 'observe'


@pytest.fixture
def endpoint(local, monkeypatch):
    plan, path, pin, key = ready(local)
    root = Path(plan['root'])/'maintenance'
    root.mkdir(mode=0o700)
    code = ('import json,sys\n'
        'request=json.load(sys.stdin)\n'
        'response=dict(schema=1,role="NL",operation_id=request["operation_id"],action=request["action"],'
        'source_sha256=request["expected_source_sha256"],result="PASS",payload={"observed":True})\n'
        'sys.stdout.write(json.dumps(response,sort_keys=True,separators=(",",":")))\n')
    script = write(root/'node.py', code.encode())
    archive = write(root/'api.pyz', b'root-pinned-test-runtime')
    sources = {'node.py': script['sha256']}
    node = dict(role='NL', source_files=sources, source_sha256=rpc.digest(rpc.canonical(sources)),
        api_archive=archive['path'], api_sha256=archive['sha256'])
    config = dict(schema=maintenance.SCHEMA, source_sha256=receiver.pin(maintenance.__file__)['sha256'],
        dependencies=maintenance.dependencies(), python=receiver.pin(sys.executable), host=dict(path=str(path), sha256=pin),
        node=write(root/'node.json', node), runtime={'node.py': script, 'api.pyz': archive},
        snapshot_archive=archive, cycle_seconds=600)
    binding = write(root/'policy.json', config)
    request = dict(schema=1, role='NL', action='quiesce', operation_id='scheduled-physical-cycle-test',
        expected_source_sha256=node['source_sha256'], payload=None)
    monkeypatch.setenv('SSH_ORIGINAL_COMMAND', 'restricted-sync')
    return dict(local=local, config=config, binding=binding, request=request, root=root, key=key)


def cycle_grant(endpoint, **changes):
    plan, path, pin, key = endpoint['local']
    accepted = rpc.verified(host.observe(path, pin)['certificate'], plan['authority']['public'])
    now = time.time()-1
    fields = ('target', 'role', 'host_plan_sha256', 'generation', 'operation', 'manifest_sha256', 'effect_id',
              'admission_sha256', 'runtime_plan_sha256', 'snapshot')
    value = dict(purpose=maintenance.PURPOSE, **{name: accepted[name] for name in fields},
        request_sha256=rpc.digest(rpc.canonical(endpoint['request'])),
        cycle=dict(operation_id=endpoint['request']['operation_id'], created_at=now, expires_at=now+600,
                   intent_sha256='a'*64))
    value.update(changes)
    return rpc.signed(value, key)


def accepted(endpoint):
    plan, path, pin, key = endpoint['local']
    host.activate(path, pin, grant(endpoint['local']))
    return cycle_grant(endpoint)


def execute(endpoint, authorization):
    return maintenance.execute(Path(endpoint['binding']['path']), endpoint['binding']['sha256'],
        dict(schema=1, operation='CREDENTIAL_RENEWAL_RPC', request=endpoint['request'], authorization=authorization))


@pytest.mark.parametrize('code,cause,expected', [(1, 'INPUT_PERMISSIONS', 'CONSTRUCTION_REJECTED:INPUT_PERMISSIONS'),
    (1, 'UNKNOWN', 'CONSTRUCTION_REJECTED:UNKNOWN'), (0, 'UNKNOWN', 'CONSTRUCTION_OUTCOME'),
    (1, '/private/key', 'CONSTRUCTION_OUTCOME')])
def test_native_construction_refusal_is_bounded_and_never_accepted(endpoint, monkeypatch, code, cause, expected):
    authorization = accepted(endpoint)
    before = snapshot(endpoint['root'])
    calls = []
    def reject(arguments, payload, budget):
        calls.append(arguments)
        return rpc.canonical(dict(result='REJECTED', cause=cause)), code
    monkeypatch.setattr(maintenance, 'child', reject)
    with pytest.raises(ValueError, match=expected):
        execute(endpoint, authorization)
    assert len(calls) == 1 and snapshot(endpoint['root']) == before


def test_actual_local_admission_allows_a_bounded_child_without_foreign_pid_or_files(endpoint):
    authorization = accepted(endpoint)
    before = snapshot(Path(endpoint['local'][0]['root']))
    raw, code = execute(endpoint, authorization)
    assert code == 0 and rpc.document(raw)['payload'] == dict(observed=True)
    assert snapshot(Path(endpoint['local'][0]['root'])) == before
    assert 'process' not in rpc.verified(authorization, endpoint['local'][0]['authority']['public'])['cycle']


@pytest.mark.parametrize('action', ['quiesce', 'prepare', 'promote', 'cleanup', 'stopped', 'readback', 'rollback-readback', 'unknown-business-action'])
def test_no_mutating_legacy_envelope_can_bypass_signed_cycle(endpoint, action):
    accepted(endpoint)
    endpoint['request']['action'] = action
    with pytest.raises(ValueError, match='CYCLE_REQUIRED'):
        execute(endpoint, None)


@pytest.mark.parametrize('action', sorted(maintenance.UNSIGNED_READ_ACTIONS))
def test_read_only_preflight_remains_available_before_admission(endpoint, action):
    endpoint['request']['action'] = action
    raw, code = execute(endpoint, None)
    assert code == 0 and rpc.document(raw)['action'] == action
    assert not (Path(endpoint['local'][0]['root'])/'active.json').exists()


@pytest.mark.parametrize('field', ['purpose', 'target', 'role', 'host_plan_sha256', 'generation', 'operation',
    'manifest_sha256', 'effect_id', 'admission_sha256', 'runtime_plan_sha256', 'snapshot', 'request_sha256'])
def test_wrong_cycle_scope_is_rejected_before_child(endpoint, field, monkeypatch):
    accepted(endpoint)
    values = dict(purpose='wrong', target='c'*32, role='RU', host_plan_sha256='0'*64, generation=0,
        operation='old-transfer-operation', manifest_sha256='0'*64, effect_id='0'*64, admission_sha256='0'*64,
        runtime_plan_sha256='0'*64, snapshot={}, request_sha256='0'*64)
    monkeypatch.setattr(maintenance, 'child', lambda *args: pytest.fail('must not dispatch'))
    with pytest.raises(ValueError, match='SIGNED_SCOPE'):
        execute(endpoint, cycle_grant(endpoint, **{field: values[field]}))


@pytest.mark.parametrize('defect', ['expired', 'future', 'extended', 'operation', 'intent', 'not-finite'])
def test_signed_cycle_cannot_extend_or_rebind_its_original_window(endpoint, defect, monkeypatch):
    authorization = accepted(endpoint)
    value = rpc.verified(authorization, endpoint['local'][0]['authority']['public'])
    cycle = value['cycle']
    if defect == 'expired':
        cycle.update(created_at=time.time()-1000, expires_at=time.time()-400)
        cycle['expires_at'] = cycle['created_at']+600
    elif defect == 'future':
        cycle.update(created_at=time.time()+1000, expires_at=time.time()+1600)
        cycle['expires_at'] = cycle['created_at']+600
    elif defect == 'extended': cycle['expires_at'] += 600
    elif defect == 'operation': cycle['operation_id'] = 'another-operation-id'
    elif defect == 'intent': cycle['intent_sha256'] = 'not-a-hash'
    else: cycle['created_at'] = 'nan'
    monkeypatch.setattr(maintenance, 'child', lambda *args: pytest.fail('must not dispatch'))
    with pytest.raises(ValueError):
        execute(endpoint, rpc.signed(value, endpoint['key']))


def test_wrong_key_and_changed_request_cannot_authorize(endpoint):
    authorization = accepted(endpoint)
    value = rpc.verified(authorization, endpoint['local'][0]['authority']['public'])
    with pytest.raises(InvalidSignature):
        execute(endpoint, rpc.signed(value, rpc.Ed25519PrivateKey.generate()))
    endpoint['request']['payload'] = dict(changed=True)
    with pytest.raises(ValueError, match='SIGNED_SCOPE'):
        execute(endpoint, authorization)


def test_reboot_requalifies_local_host_without_reissuing_admission(endpoint, tmp_path, monkeypatch):
    authorization = accepted(endpoint)
    boot = tmp_path/'new-boot'
    boot.write_text('b'*32)
    monkeypatch.setattr(receiver, 'BOOT', boot)
    with pytest.raises(ValueError, match='BOOT_NOT_QUALIFIED'):
        execute(endpoint, authorization)
    monkeypatch.delenv('SSH_CONNECTION')
    monkeypatch.delenv('SSH_ORIGINAL_COMMAND')
    plan, path, pin, key = endpoint['local']
    assert host.qualify(path, pin)['boot_qualified']
    monkeypatch.setenv('SSH_CONNECTION', '127.0.0.1 1 127.0.0.1 22')
    monkeypatch.setenv('SSH_ORIGINAL_COMMAND', 'restricted-sync')
    assert execute(endpoint, authorization)[1] == 0


@pytest.mark.parametrize('defect', ['local-call', 'other-command', 'node-tamper', 'runtime-tamper', 'source-tamper'])
def test_pinned_server_runtime_and_restricted_transport_are_mandatory(endpoint, defect, monkeypatch):
    authorization = accepted(endpoint)
    if defect == 'local-call': monkeypatch.delenv('SSH_CONNECTION')
    elif defect == 'other-command': monkeypatch.setenv('SSH_ORIGINAL_COMMAND', 'shell')
    elif defect == 'node-tamper': Path(endpoint['config']['node']['path']).write_bytes(b'{}')
    elif defect == 'runtime-tamper': Path(endpoint['config']['runtime']['node.py']['path']).write_bytes(b'pass\n')
    else:
        config = copy.deepcopy(endpoint['config']); config['source_sha256'] = 'f'*64
        endpoint['binding'] = write(endpoint['root']/'other-policy.json', config)
    with pytest.raises(ValueError): execute(endpoint, authorization)


def controller_cycle(contract):
    assert distributed.prepare(contract['path'], contract['pin'])['result'] == 'INACTIVE'
    assert activate(contract)['result'] == 'ACTIVE'
    prepared = contract['prepared']
    admission = prepared['admission']
    runtime_root = prepared['runtime_root']
    write(runtime_root/'activation.json', dict(admitted_at=time.time(), admission_sha256=contract['admission_pin'],
        effect_id=admission['effect_id'], plan_sha256=contract['runtime_pin']))
    cycle = runtime_root/'records/cycles/scheduled-actual-cycle-test'
    cycle.mkdir(parents=True, mode=0o700)
    now = time.time()
    save(cycle/'intent.json', dict(operation_id=cycle.name, effect_id=admission['effect_id'],
        transfer_operation=contract['plan']['operation'], admission_sha256=contract['admission_pin'],
        at=now, created_at=now, expires_at=now+600, process=dict(pid=987654321)))
    request = dict(schema=1, role='NL', action='quiesce', operation_id=cycle.name, expected_source_sha256='e'*64, payload=None)
    return cycle/'intent.json', request


def test_controller_signs_only_real_admitted_local_cycle_and_sends_no_foreign_pid(contract):
    cycle, request = controller_cycle(contract)
    binding, envelope, budget = distributed.maintenance_request(contract['path'], contract['pin'], 'NL2', request, cycle)
    assert budget.remaining() <= 600
    body = rpc.verified(envelope['authorization'], contract['plan']['authority_public'])
    assert body['target'] == contract['nodes']['NL2']['machine_id']
    assert body['cycle']['intent_sha256'] == rpc.digest(cycle.read_bytes())
    assert 'process' not in body['cycle'] and 'pid' not in body['cycle']
    assert body['request_sha256'] == rpc.digest(rpc.canonical(request))
    again = distributed.maintenance_request(contract['path'], contract['pin'], 'NL2', request, cycle)[1]
    assert again == envelope


@pytest.mark.parametrize('defect', ['foreign-cycle', 'changed-effect', 'changed-admission', 'expired', 'source', 'old-authority'])
def test_controller_refuses_unowned_or_stale_cycles(contract, defect):
    cycle, request = controller_cycle(contract)
    if defect == 'foreign-cycle': cycle = cycle.parent/'other.json'
    elif defect == 'source': request['expected_source_sha256'] = 'a'*64
    elif defect == 'old-authority': contract['prepared']['claim'].write_bytes(b'{}')
    else:
        value = json.loads(cycle.read_bytes())
        if defect == 'changed-effect': value['effect_id'] = '0'*64
        elif defect == 'changed-admission': value['admission_sha256'] = '0'*64
        else: value.update(at=1, created_at=1, expires_at=601)
        cycle.write_bytes(rpc.canonical(value)+b'\n')
    with pytest.raises((ValueError, KeyError)):
        distributed.maintenance_request(contract['path'], contract['pin'], 'NL2', request, cycle)


@pytest.mark.parametrize('fault', ['response-loss', 'wrong-operation', 'failed-exit'])
def test_remote_unknown_is_never_retried_or_relabelled(contract, monkeypatch, fault):
    cycle, request = controller_cycle(contract)
    before = snapshot(Path(contract['plan']['root']))
    calls = []
    def exchange(arguments, payload, budget):
        calls.append((arguments, payload))
        envelope = rpc.document(payload)
        assert envelope['request'] == request
        assert arguments[-1] == 'restricted-sync' and 'StrictHostKeyChecking=yes' in arguments
        assert 'BatchMode=yes' in arguments and 'IdentitiesOnly=yes' in arguments
        if fault == 'response-loss': raise subprocess.TimeoutExpired(arguments, 120)
        answer = dict(schema=1, role='NL', action=request['action'], source_sha256='e'*64,
            operation_id='different-operation' if fault == 'wrong-operation' else request['operation_id'],
            result='PASS', payload=dict(done=True))
        return rpc.canonical(answer), 1 if fault == 'failed-exit' else 0
    monkeypatch.setattr(maintenance, 'child', exchange)
    with pytest.raises((ValueError, subprocess.TimeoutExpired)):
        distributed.renewal(contract['path'], contract['pin'], dict(role='NL2', request=request, cycle=str(cycle)))
    assert len(calls) == 1 and snapshot(Path(contract['plan']['root'])) == before


def test_expired_signed_readback_keeps_only_the_existing_bounded_grace(endpoint):
    endpoint['request']['action'] = 'readback'
    authorization = accepted(endpoint)
    value = rpc.verified(authorization, endpoint['local'][0]['authority']['public'])
    value['cycle']['created_at'] = time.time()-650
    value['cycle']['expires_at'] = value['cycle']['created_at']+600
    assert execute(endpoint, rpc.signed(value, endpoint['key']))[1] == 0
    value['cycle']['created_at'] -= 120
    value['cycle']['expires_at'] -= 120
    with pytest.raises(ValueError, match='DEADLINE'):
        execute(endpoint, rpc.signed(value, endpoint['key']))


def test_child_timeout_terminates_only_its_owned_process_group(tmp_path):
    marker = tmp_path/'child-pid'
    program = 'import os,sys,time;open(sys.argv[1],"w").write(str(os.getpid()));time.sleep(30)'
    def remaining():
        deadline = time.monotonic()+10
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(.01)
        assert marker.exists()
        return .2
    with pytest.raises(subprocess.TimeoutExpired):
        maintenance.child([sys.executable, '-I', '-B', '-c', program, str(marker)], b'', SimpleNamespace(remaining=remaining))
    assert marker.exists()
    assert not Path('/proc', marker.read_text()).exists()


@pytest.mark.parametrize('missing', [False, True])
def test_real_runner_routes_physical_cycles_through_signed_bridge_never_unsigned_fallback(tmp_path, monkeypatch, missing):
    runner = runner_module()
    operation = 'scheduled-runner-physical-test'
    (tmp_path/'config').mkdir(mode=0o700)
    cycle = tmp_path/'records/cycles'/operation
    cycle.mkdir(parents=True, mode=0o700)
    now = time.time()
    write(cycle/'intent.json', dict(created_at=now, expires_at=now+600))
    key, known = write(tmp_path/'key', b'public test'), write(tmp_path/'hosts', b'public test')
    route = dict(key=key['path'], known_hosts=known['path'], target='root@192.0.2.2')
    settings = dict(schema=1, node_config='unused', coordinator_state=str(tmp_path),
                    nl_source_sha256='e'*64, ssh=route, approved_leaf_crl_schedule=True)
    write(tmp_path/'config/coordinator.json', settings)
    interpreter = tmp_path/'python'
    write(interpreter, ('#!/bin/sh\nexec ' + shlex.quote(sys.executable) + ' "$@"\n').encode())
    interpreter.chmod(0o700)
    physical = dict(schema=distributed.SCHEMA, python=receiver.pin(interpreter), maintenance={} if missing else
        dict(NL1=dict(route=dict(key=key, known_hosts=known, target=route['target']))))
    binding = dict(script=write(tmp_path/'bridge.py', b'root-pinned bridge bytes'), plan=write(tmp_path/'physical.json', physical))
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'deploy/friends/restricted/maintenance'))
    prior_runtime = sys.modules.get('runtime_controller')
    runtime = importlib.import_module('runtime_controller')
    if prior_runtime is None:
        del sys.modules['runtime_controller']
    monkeypatch.setitem(sys.modules, 'runtime_controller', runtime)
    (tmp_path/'config/coordinator.json').write_bytes(runtime.canonical(settings))
    class Native:
        def __init__(self, role, source, forced):
            self.route, self.expected_source_sha256 = forced, source
        def call(self, *args):
            pytest.fail('physical maintenance must never fall back to unsigned legacy RPC')
    monkeypatch.setattr(runtime, 'SshNode', Native)
    monkeypatch.setattr(runtime, 'LocalNode', runtime.LocalNode)
    monkeypatch.setattr(runtime, 'construct', lambda path: (SimpleNamespace(
        role='RU', gateway_ids=None, validator=None), 'a'*64))
    monkeypatch.setattr(runtime.resource, 'setrlimit', lambda *args: None)
    monkeypatch.setattr(sys, 'argv', sys.argv[:])
    def initialize(self, root, nodes, validator):
        self.nodes = nodes
    def run_controller(self, *args, **kwargs):
        value = self.nodes['NL'].call('inspect', operation)
        assert value == dict(observed=True)
        return dict(result='NOOP')
    monkeypatch.setattr(runtime.ProductionController, '__init__', initialize)
    monkeypatch.setattr(runtime.ProductionController, 'run', run_controller)
    calls = []
    def run(arguments, **options):
        calls.append(arguments)
        assert arguments[0] == physical['python']['path'] and arguments[-1] == 'renewal'
        sent = json.loads(options['input'])
        assert sent['role'] == 'NL1' and sent['cycle'] == str(cycle/'intent.json')
        assert sent['request'] == dict(schema=1, role='NL', action='inspect', operation_id=operation,
                                      expected_source_sha256='e'*64, payload=None)
        return subprocess.CompletedProcess(arguments, 0, stdout=b'{"observed":true}', stderr=b'')
    monkeypatch.setattr(runner.subprocess, 'run', run)
    config = dict(root=str(tmp_path), successor_receiver=binding, cycle_seconds=600)
    previous_umask = os.umask(0o077)
    try:
        if missing:
            with pytest.raises(SystemExit) as caught:
                runner.coordinate_cycle(config, {}, operation)
            assert caught.value.code == 1
            assert 'PHYSICAL_MAINTENANCE_REQUIRED' in str(caught.value.__context__)
            assert calls == []
        else:
            result = runner.coordinate_cycle(config, {}, operation)
            assert result['result'] == 'NOOP' and len(calls) == 1
    finally:
        os.umask(previous_umask)
