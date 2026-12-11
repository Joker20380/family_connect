import copy
import io
import os
from pathlib import Path
import signal
import sys
import threading
import time
from types import SimpleNamespace

import pytest
from cryptography.exceptions import InvalidSignature

from control import mesh_host_rpc as rpc
from scripts import mesh_closure_host as host
from scripts import mesh_closure_step_rpc as remote
from scripts import mesh_closure_proof as closure
from scripts import mesh_closure_rpc as domain
from test_mesh_closure_proof import machine, operation, write
from test_mesh_closure_proof import chat_producer, mailbox
from test_mesh_closure_rpc import observer
from test_mesh_http_retirement import completed as http_completed

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='physical closure host root-owned fixture')


@pytest.fixture
def local(tmp_path, monkeypatch):
    root = tmp_path/'host'
    root.mkdir(mode=0o700)
    context_root = tmp_path/'context'
    context_root.mkdir(mode=0o700)
    child_root = tmp_path/'child'
    child_root.mkdir(mode=0o700)
    items = [dict(kind='receiver', action=action, root=str(child_root), plan_sha256='a'*64)
             for action in ('prepare', 'fence', 'retire')]
    context = dict(participant='NL2', sequence=items, live={})
    plan, checksum = operation(context_root, context, step='finalize')
    monkeypatch.setattr(rpc, 'MACHINE', closure.cohort.MACHINE)
    config = dict(schema=host.SCHEMA, root=str(root), participant='NL2', controller='c'*32, generation=4,
        plan=dict(path=str(context_root/'plan.json'), sha256=checksum), python=host.pin(sys.executable),
        source_sha256=host.pin(host.__file__)['sha256'], dependencies=host.dependencies())
    path = tmp_path/'config.json'
    checksum = write(path, config)
    checked, effects = [], []
    def typed(parent, current, item, budget):
        assert parent == plan and current == context and item in items
        checked.append(item['action'])
        budget.remaining()
        return dict(plan, participant='NL2')
    def effect(parent, current, item, budget):
        effects.append(item['action'])
        return dict(result='ACTUAL_TYPED_ACTION_TEST', action=item['action'])
    monkeypatch.setattr(closure, 'sequence_child_preflight', typed)
    monkeypatch.setattr(closure, 'execute_step', effect)
    identity = dict(plan['participants']['NL2'], role='NL2', generation=4, config_sha256='d'*64)
    return SimpleNamespace(root=root, path=path, pin=checksum, config=config, plan=plan, context=context,
        items=items, checksums=[rpc.digest(rpc.canonical(item)) for item in items], checked=checked,
        effects=effects, identity=identity)


def test_qualification_checks_actual_local_source_graph_before_any_effect(local):
    result = host.qualify(local.path, local.pin, local.identity)
    assert result['result'] == 'LOCAL_RUNTIME_QUALIFIED'
    assert local.checked == ['prepare', 'fence', 'retire'] and local.effects == []
    assert not list(local.root.iterdir())


@pytest.mark.parametrize('name', ['messenger/__init__.py', 'messenger/membership.py'])
@pytest.mark.parametrize('bad', ['missing', 'changed'])
def test_mailbox_imports_are_bootstrap_pinned_before_closure(local, tmp_path, monkeypatch, name, bad):
    assert name in host.SOURCES
    original = Path(host.__file__).resolve().parents[1]
    bundle = tmp_path/'source'
    for selected in (*host.SOURCES, 'scripts/mesh_closure_host.py'):
        path = bundle/selected
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((original/selected).read_bytes())
        path.chmod(0o600)
    monkeypatch.setattr(host, '__file__', str(bundle/'scripts/mesh_closure_host.py'))
    config = dict(local.config, dependencies=host.dependencies(), source_sha256=host.pin(host.__file__)['sha256'])
    checksum = write(local.path, config)
    monkeypatch.setattr(sys, 'argv', [host.__file__, '--config', str(local.path), '--sha256', checksum])
    host.bootstrap()
    target = bundle/name
    if bad == 'missing':
        target.unlink()
    else:
        target.write_bytes(b'raise RuntimeError("unexpected import")\n')
    with pytest.raises((ValueError, FileNotFoundError)):
        host.bootstrap()
    assert local.effects == [] and not list(local.root.iterdir())


@pytest.mark.parametrize('bad', ['namespace', 'rpc', 'duplicate', 'boot', 'machine', 'source', 'generation', 'expiry'])
def test_local_configuration_never_uses_foreign_namespace_or_stale_bindings(local, bad):
    config = copy.deepcopy(local.config)
    plan = copy.deepcopy(local.plan)
    if bad in ('namespace', 'rpc'):
        plan['steps']['finalize']['sequence'][0][bad] = {'pid': 12}
    elif bad == 'duplicate':
        plan['steps']['finalize']['sequence'].append(plan['steps']['finalize']['sequence'][0])
    elif bad in ('boot', 'machine'):
        plan['participants']['NL2'][bad+'_id'] = 'f'*32
    elif bad == 'source': config['dependencies'][0]['sha256'] = 'f'*64
    elif bad == 'generation': config['generation'] = 0
    else: plan['expires_at'] = 1
    config['plan']['sha256'] = write(Path(config['plan']['path']), plan)
    checksum = write(local.path, config)
    with pytest.raises(ValueError):
        host.qualify(local.path, checksum, local.identity)
    assert not local.effects and not list(local.root.iterdir())


def test_only_configured_step_is_executed_and_completed_delivery_never_reexecutes(local):
    with pytest.raises(ValueError, match='ALLOWLIST'):
        host.execute(local.path, local.pin, 'f'*64)
    with pytest.raises(FileNotFoundError):
        host.execute(local.path, local.pin, local.checksums[1])
    for checksum, action in zip(local.checksums, ('prepare', 'fence', 'retire')):
        answer = host.execute(local.path, local.pin, checksum)
        assert answer['result'] == 'CLOSURE_STEP_EXECUTED' and answer['value']['action'] == action
        assert host.execute(local.path, local.pin, checksum) == answer
    assert local.effects == ['prepare', 'fence', 'retire']


def test_local_sigkill_after_effect_preserves_intent_and_refuses_reexecution(local, monkeypatch):
    marker = local.root/'effect-count'
    def die(*args):
        write(marker, b'one-effect')
        os.kill(os.getpid(), signal.SIGKILL)
    monkeypatch.setattr(closure, 'execute_step', die)
    process = os.fork()
    if process == 0:
        try:
            host.execute(local.path, local.pin, local.checksums[0])
        finally:
            os._exit(99)
    unused, status = os.waitpid(process, 0)
    assert os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL
    monkeypatch.setattr(closure, 'execute_step', lambda *args: pytest.fail('uncertain effect replayed'))
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'):
        host.execute(local.path, local.pin, local.checksums[0])
    with pytest.raises(ValueError, match='UNRESOLVED_STEP'):
        host.qualify(local.path, local.pin, local.identity)
    assert marker.read_bytes() == b'one-effect'
    assert (local.root/(local.checksums[0]+'-intent.json')).exists()
    assert not (local.root/(local.checksums[0]+'-result.json')).exists()


def test_disk_full_refuses_before_mutating_intent(local, monkeypatch):
    monkeypatch.setattr(host.shutil, 'disk_usage', lambda path: SimpleNamespace(free=0))
    with pytest.raises(ValueError, match='DISK_RESERVE'):
        host.execute(local.path, local.pin, local.checksums[0])
    assert not local.effects and not list(local.root.glob('*-intent.json'))


def test_corrupt_completed_receipt_is_not_a_business_completion(local):
    checksum = local.checksums[0]
    host.execute(local.path, local.pin, checksum)
    path = local.root/(checksum+'-result.json')
    value = closure.cohort.parsed(path)
    value['result']['operation'] = 'other-operation'
    write(path, value)
    with pytest.raises(ValueError, match='RESULT_BINDING'):
        host.execute(local.path, local.pin, checksum)
    assert local.effects == ['prepare']


@pytest.mark.parametrize('bad', ['role', 'generation', 'controller', 'boot_id', 'action', 'payload', 'null-payload'])
def test_authorization_is_host_and_operation_scoped(local, bad):
    request = dict(purpose=rpc.PURPOSE, controller=local.config['controller'], target=local.identity['machine_id'],
        generation=4, config_sha256=local.identity['config_sha256'], boot_id=local.identity['boot_id'],
        action='closure-step', payload=local.checksums[0])
    identity = dict(local.identity)
    if bad == 'role': identity['role'] = 'RU'
    elif bad == 'null-payload': request['payload'] = None
    else: request[bad] = 5 if bad == 'generation' else 'not-bound'
    with pytest.raises(ValueError):
        host.authorize(local.path, local.pin, dict(identity=identity, request=request))
    assert not local.effects


def test_generated_rpc_has_no_unbounded_command_or_reconciliation(local):
    bindings = host.bindings(local.path, local.pin)
    assert set(bindings['actions']) == {'closure-step'} and 'reconciliations' not in bindings
    assert set(bindings['observations']) == {'closure-step-check'}
    for profile in (bindings['qualification'], bindings['authorization'], *bindings['observations'].values(),
                    *bindings['actions'].values()):
        assert profile['timeout'] == 60 and len(profile['pins']) <= 64
        assert profile['argv'][1:3] == ['-I', '-B']


@pytest.fixture
def proof_endpoint(observer, tmp_path):
    observation, gate = observer
    root = tmp_path/'proof-rpc'
    root.mkdir(mode=0o700)
    item = dict(kind='proof', action='attest', **observation['producer'])
    context = dict(participant='NL1', sequence=[item], live=dict(chat=observation['producer']),
                   source_sha256=observation['plan']['source_sha256'])
    plan = dict(observation['plan'], steps=dict(finalize=context))
    plan_path = tmp_path/'proof-host-plan.json'
    plan_pin = write(plan_path, plan)
    config = dict(schema=host.SCHEMA, root=str(root), participant='NL1', controller='c'*32, generation=4,
        plan=dict(path=str(plan_path), sha256=plan_pin), python=host.pin(sys.executable),
        source_sha256=host.pin(host.__file__)['sha256'], dependencies=host.dependencies())
    path = tmp_path/'proof-host.json'
    checksum = write(path, config)
    step = rpc.digest(rpc.canonical(item))
    intent = dict(config_sha256=checksum, step_sha256=step, step=item)
    write(root/(step+'-intent.json'), intent)
    value = closure.cohort.parsed(observation['proof']['path'])
    write(root/(step+'-result.json'), dict(intent=intent,
        result=host.result(plan, item, 'chat', step, 'CLOSURE_STEP_EXECUTED', value)))
    identity = dict(plan['participants']['NL1'], role='NL1', generation=4, config_sha256='d'*64)
    return SimpleNamespace(path=path, pin=checksum, root=root, plan=plan, config=config, identity=identity,
        observation=observation, step=step, gate=gate)


def test_host_serves_exact_completed_proof_with_actual_fresh_domain_checks(proof_endpoint):
    node = proof_endpoint
    before = {path.name: path.read_bytes() for path in node.root.iterdir()}
    answer = host.proof(node.path, node.pin, 'chat', None)
    assert answer['result'] == 'LIVE_CLOSURE_OBSERVED' and answer['current']['result'] == 'CLOSED'
    assert answer['current']['observed_at'] >= closure.cohort.parsed(node.observation['proof']['path'])['observed_at']
    assert {path.name: path.read_bytes() for path in node.root.iterdir()} == before
    bindings = host.bindings(node.path, node.pin)
    assert set(bindings['observations']) == {'closure-step-check', 'closure-proof-chat'}
    profile = bindings['observations']['closure-proof-chat']
    assert profile['argv'][-3:] == ['proof', '--role', 'chat'] and profile['mutating'] is False
    request = dict(purpose=rpc.PURPOSE, controller=node.config['controller'], target=node.identity['machine_id'],
        generation=4, config_sha256=node.identity['config_sha256'], boot_id=node.identity['boot_id'],
        action='observe', payload=dict(name='closure-proof-chat', value=None))
    assert host.authorize(node.path, node.pin, dict(identity=node.identity, request=request))['result'] == 'AUTHORIZED'


@pytest.fixture
def http_endpoint(http_completed, tmp_path, monkeypatch):
    retired, old_pin, child, current, commands, terminal = http_completed
    child.update(schema=1, argv_sha256='f'*64, boot=rpc.BOOT.read_text().strip(), process_start='123')
    child_pin = write(retired/'plan.json', child)
    write(retired/'unit-fence.json', dict(plan=child_pin))
    write(retired/'local-retired.json', dict(terminal, plan=child_pin))
    monkeypatch.setattr(closure.http, 'ARCHIVE_SHA256', child['archive_sha256'])
    monkeypatch.setattr(domain.whole, 'ARCHIVE_SHA256', child['archive_sha256'])
    monkeypatch.setattr(rpc, 'MACHINE', closure.cohort.MACHINE)
    producer = dict(root=str(retired), plan_sha256=child_pin,
                    retirement_sha256=host.pin(closure.http.__file__)['sha256'])
    sequence = [dict(kind='http', action=action, root=str(retired), plan_sha256=child_pin)
                for action in ('retire', 'attest')]
    context = dict(participant='RU', sequence=sequence, live=dict(http=producer))
    parent = tmp_path/'http-parent'
    parent.mkdir(mode=0o700)
    plan, old_pin = operation(parent, context, step='finalize')
    plan['retirement_sha256'] = producer['retirement_sha256']
    plan_pin = write(parent/'plan.json', plan)
    journal = tmp_path/'http-host-journal'
    journal.mkdir(mode=0o700)
    config = dict(schema=host.SCHEMA, root=str(journal), participant='RU', controller='c'*32, generation=4,
        plan=dict(path=str(parent/'plan.json'), sha256=plan_pin), python=host.pin(sys.executable),
        source_sha256=host.pin(host.__file__)['sha256'], dependencies=host.dependencies())
    path = tmp_path/'http-host.json'
    checksum = write(path, config)
    return SimpleNamespace(path=path, pin=checksum, config=config, plan=plan, producer=producer,
        sequence=sequence, root=journal, retired=retired, commands=commands,
        pending=Path(child['gate'])/'pending'/'unknown-old-operation')


def test_http_host_seals_then_serves_completed_retirement_without_settling_unknown(http_endpoint, monkeypatch):
    node = http_endpoint
    pending = node.pending.read_bytes()
    profiles = host.bindings(node.path, node.pin)
    assert set(profiles['observations']) == {'closure-step-check', 'closure-proof-http'}
    with pytest.raises(FileNotFoundError):
        host.proof(node.path, node.pin, 'http', None)
    for item in node.sequence:
        host.execute(node.path, node.pin, rpc.digest(rpc.canonical(item)))
    sealed = (node.retired/'proof.json').read_bytes()
    before = {path.name: path.read_bytes() for path in node.root.iterdir()}
    for repeat in range(2):
        answer = host.proof(node.path, node.pin, 'http', None)
        assert answer['current']['result'] == 'LOCAL_RETIRED' and answer['current']['pending_count'] == 1
        assert answer['current']['history'] == 'PRESERVED_NOT_SETTLED'
    assert (node.retired/'proof.json').read_bytes() == sealed and node.pending.read_bytes() == pending
    assert not node.commands and before == {path.name: path.read_bytes() for path in node.root.iterdir()}
    output = io.BytesIO()
    with monkeypatch.context() as context:
        context.setattr(sys, 'argv', [host.__file__, '--config', str(node.path), '--sha256', node.pin,
                                    'proof', '--role', 'http'])
        context.setattr(sys, 'stdin', SimpleNamespace(buffer=io.BytesIO(b'null')))
        context.setattr(sys, 'stdout', SimpleNamespace(buffer=output))
        host.main()
    answer = rpc.document(output.getvalue())
    assert answer['role'] == 'http' and answer['current']['pending_count'] == 1
    assert (node.retired/'proof.json').read_bytes() == sealed and node.pending.read_bytes() == pending
    assert not node.commands and before == {path.name: path.read_bytes() for path in node.root.iterdir()}


@pytest.mark.parametrize('bad', ['sealed', 'terminal', 'pending', 'intent', 'result'])
def test_http_host_refuses_changed_or_unfinished_retirement_proof(http_endpoint, bad):
    node = http_endpoint
    for item in node.sequence:
        host.execute(node.path, node.pin, rpc.digest(rpc.canonical(item)))
    if bad == 'sealed':
        value = closure.cohort.parsed(node.retired/'proof.json')
        write(node.retired/'proof.json', dict(value, pending_count=0))
    elif bad == 'terminal': (node.retired/'local-retired.json').unlink()
    elif bad == 'pending': node.pending.write_bytes(b'changed unknown effect')
    else:
        checksum = rpc.digest(rpc.canonical(node.sequence[-1]))
        (node.root/(checksum+'-'+bad+'.json')).unlink()
    with pytest.raises((ValueError, FileNotFoundError)):
        host.proof(node.path, node.pin, 'http', None)
    assert node.pending.exists() and not node.commands


def test_http_attestation_never_overwrites_a_changed_sealed_proof(http_endpoint):
    node = http_endpoint
    for item in node.sequence:
        host.execute(node.path, node.pin, rpc.digest(rpc.canonical(item)))
    target = node.retired/'proof.json'
    value = closure.cohort.parsed(target)
    write(target, dict(value, pending_count=0))
    raw = target.read_bytes()
    with pytest.raises(ValueError, match='HTTP_SEALED_PROOF_CHANGED'):
        closure.execute_step(node.plan, node.plan['steps']['finalize'], node.sequence[-1],
                             closure.http.Budget(node.plan['expires_at']))
    assert target.read_bytes() == raw and not node.commands


@pytest.mark.parametrize('bad', ['role', 'payload', 'intent', 'result', 'effect', 'sealed', 'pending'])
def test_host_proof_refuses_foreign_incomplete_or_changed_evidence(proof_endpoint, bad):
    from control.capture_gate import GateError
    node = proof_endpoint
    role, payload = 'chat', None
    if bad == 'role': role = 'RU'
    elif bad == 'payload': payload = {'close': True}
    elif bad in ('intent', 'result'): (node.root/(node.step+'-'+bad+'.json')).unlink()
    elif bad == 'effect':
        path = node.root/(node.step+'-result.json')
        saved = closure.cohort.parsed(path)
        saved['result']['value']['fence_id'] = 'changed'
        write(path, saved)
    elif bad == 'sealed':
        path = Path(node.observation['proof']['path'])
        saved = closure.cohort.parsed(path)
        saved['observed_at'] -= 1
        write(path, saved)
    else: write(node.gate.directory/'pending'/('a'*32), b'uncertain-effect')
    before = {path.name: path.read_bytes() for path in node.root.iterdir()}
    with pytest.raises((ValueError, FileNotFoundError, GateError)):
        host.proof(node.path, node.pin, role, payload)
    assert {path.name: path.read_bytes() for path in node.root.iterdir()} == before


@pytest.mark.parametrize('bad', ['name', 'value', 'boot', 'generation'])
def test_host_proof_authorization_cannot_select_another_role_or_generation(proof_endpoint, bad):
    node = proof_endpoint
    request = dict(purpose=rpc.PURPOSE, controller=node.config['controller'], target=node.identity['machine_id'],
        generation=4, config_sha256=node.identity['config_sha256'], boot_id=node.identity['boot_id'],
        action='observe', payload=dict(name='closure-proof-chat', value=None))
    if bad == 'name': request['payload']['name'] = 'closure-proof-ru'
    elif bad == 'value': request['payload']['value'] = {'path': '/foreign/proof.json'}
    elif bad == 'boot': request['boot_id'] = 'f'*36
    else: request['generation'] += 1
    with pytest.raises(ValueError):
        host.authorize(node.path, node.pin, dict(identity=node.identity, request=request))


@pytest.fixture
def proof_reader(proof_endpoint):
    node = proof_endpoint
    reader = node.plan['participants']['RU']['machine_id']
    config = dict(node.config, proof_observers={reader: ['chat']})
    checksum = write(node.path, config)
    request = dict(purpose=rpc.PURPOSE, controller=reader, target=node.identity['machine_id'],
        generation=4, config_sha256=node.identity['config_sha256'], boot_id=node.identity['boot_id'],
        action='observe', payload=dict(name='closure-proof-chat', value=None))
    before = {path.name: path.read_bytes() for path in node.root.iterdir()}
    return node, config, checksum, request, before


def test_pinned_participant_can_only_observe_selected_local_proof(proof_reader):
    node, config, checksum, request, before = proof_reader
    value = host.authorize(node.path, checksum, dict(identity=node.identity, request=request))
    assert value['result'] == 'AUTHORIZED' and value['admission_sha256'] == checksum
    profiles = host.bindings(node.path, checksum, observer=request['controller'])
    assert profiles['actions'] == {} and set(profiles['observations']) == {'closure-proof-chat'}
    assert all(not profile['mutating'] for profile in profiles['observations'].values())
    assert {path.name: path.read_bytes() for path in node.root.iterdir()} == before
    with pytest.raises(ValueError):
        host.proof(node.path, checksum, 'chat', None)
    assert {path.name: path.read_bytes() for path in node.root.iterdir()} == before


@pytest.mark.parametrize('bad', ['execute', 'preflight', 'other-proof', 'payload', 'controller',
    'boot', 'generation', 'target', 'config', 'purpose'])
def test_proof_reader_cannot_gain_execution_or_cross_identity(proof_reader, bad):
    node, config, checksum, request, before = proof_reader
    if bad == 'execute': request.update(action='closure-step', payload=node.step)
    elif bad == 'preflight': request['payload'] = dict(name='closure-step-check', value=node.step)
    elif bad == 'other-proof': request['payload']['name'] = 'closure-proof-nl-one'
    elif bad == 'payload': request['payload']['value'] = {'path': '/foreign/proof.json'}
    elif bad == 'controller': request['controller'] = 'f'*32
    elif bad == 'boot': request['boot_id'] = 'f'*36
    elif bad == 'generation': request['generation'] += 1
    elif bad == 'target': request['target'] = 'f'*32
    elif bad == 'config': request['config_sha256'] = 'e'*64
    else: request['purpose'] = 'other-operation'
    with pytest.raises(ValueError):
        host.authorize(node.path, checksum, dict(identity=node.identity, request=request))
    assert {path.name: path.read_bytes() for path in node.root.iterdir()} == before


@pytest.mark.parametrize('bad', ['unknown-machine', 'controller', 'empty', 'duplicate',
    'foreign-role', 'missing-proof', 'malformed', 'too-many'])
def test_proof_reader_configuration_is_explicit_local_and_bounded(proof_reader, bad):
    node, config, unused_checksum, request, before = proof_reader
    reader = request['controller']
    if bad == 'unknown-machine': config['proof_observers'] = {'f'*32: ['chat']}
    elif bad == 'controller': config['proof_observers'] = {config['controller']: ['chat']}
    elif bad == 'empty': config['proof_observers'][reader] = []
    elif bad == 'duplicate': config['proof_observers'][reader] = ['chat', 'chat']
    elif bad == 'foreign-role': config['proof_observers'][reader] = ['RU']
    elif bad == 'missing-proof': config['proof_observers'][reader] = ['NL1']
    elif bad == 'malformed': config['proof_observers'] = []
    else: config['proof_observers'] = {str(index)*32: ['chat'] for index in range(5)}
    checksum = write(node.path, config)
    with pytest.raises(ValueError):
        host.load(node.path, checksum)
    assert {path.name: path.read_bytes() for path in node.root.iterdir()} == before


def test_unlisted_proof_reader_cannot_generate_an_endpoint(proof_reader):
    node, unused_config, checksum, unused_request, before = proof_reader
    with pytest.raises(ValueError, match='PROOF_OBSERVER_UNKNOWN'):
        host.bindings(node.path, checksum, observer='f'*32)
    assert {path.name: path.read_bytes() for path in node.root.iterdir()} == before


@pytest.fixture
def transport(local, monkeypatch):
    controller = rpc.Ed25519PrivateKey.generate()
    signer = rpc.Ed25519PrivateKey.generate()
    delivered, results, calls = [], {}, []
    item = dict(kind='receiver', action='prepare', role='NL2', step_sha256=local.checksums[0],
        rpc=dict(peer=dict(path='/controller/peer.json', sha256='e'*64),
                 preflight='closure-step-check', execute='closure-step'))
    class Peer:
        key = controller
        config = dict(target=local.identity['machine_id'], role='NL2', generation=4,
            controller=local.config['controller'], config_sha256=local.identity['config_sha256'],
            receipt_public=signer.public_key().public_bytes_raw().hex())
        fail_response = False
        def __init__(self, value): pass
        def request(self, action, payload, boot):
            return rpc.signed(dict(purpose=rpc.PURPOSE, id=os.urandom(32).hex(), controller=self.config['controller'],
                target=self.config['target'], generation=4, config_sha256=self.config['config_sha256'], boot_id=boot,
                action=action, payload=payload, issued_at=int(time.time()), deadline=int(time.time())+90,
                sequence=1), self.key)
        def exchange(self, envelope):
            delivered.append(envelope)
            request = envelope['body']
            value = host.execute(local.path, local.pin, request['payload'])
            answer = rpc.signed(dict(purpose=rpc.PURPOSE, identity=dict(local.identity), result=value,
                request_id=request['id'], request_sha256=rpc.digest(rpc.canonical(request))), signer)
            results[request['id']] = answer
            if self.fail_response: raise ConnectionError('lost after execution')
            return answer
        def call(self, action, payload, boot):
            calls.append((action, payload, boot))
            assert boot == local.identity['boot_id']
            if action == 'observe':
                value = host.check(local.path, local.pin, payload['value'])
            else:
                assert action == 'result'
                value = dict(state='NOT_FOUND' if payload not in results else 'COMPLETED',
                    response=results.get(payload), replay_permitted=False,
                    original_sha256=None if payload not in results else results[payload]['body']['request_sha256'])
            return dict(body=dict(result=value))
    monkeypatch.setattr(remote, 'Peer', Peer)
    monkeypatch.setattr(remote, 'load', lambda *args: {})
    return SimpleNamespace(item=item, peer=Peer, signer=signer, delivered=delivered, results=results, calls=calls)


def test_remote_preflight_executes_typed_local_reader_without_foreign_fs(local, transport):
    answer = remote.preflight(local.plan, transport.item, closure.Budget(local.plan['expires_at']))
    assert answer['result'] == 'CLOSURE_STEP_PREFLIGHT' and local.checked == ['prepare']
    assert not local.effects and not transport.delivered


@pytest.mark.parametrize('offset', [-.05, .05])
def test_remote_preflight_accepts_bounded_independent_clock_offset(local, transport, monkeypatch, offset):
    original = transport.peer.call
    def shifted(peer, *arguments):
        answer = original(peer, *arguments)
        answer['body']['result']['observed_at'] += offset
        return answer
    monkeypatch.setattr(transport.peer, 'call', shifted)
    answer = remote.preflight(local.plan, transport.item, closure.Budget(local.plan['expires_at']))
    assert answer['observed_at'] <= time.time()
    assert not local.effects and not transport.delivered


@pytest.mark.parametrize('offset', [-6, 6])
def test_remote_preflight_rejects_stale_or_excessive_clock_offset(local, transport, monkeypatch, offset):
    original = transport.peer.call
    def shifted(peer, *arguments):
        answer = original(peer, *arguments)
        answer['body']['result']['observed_at'] += offset
        return answer
    monkeypatch.setattr(transport.peer, 'call', shifted)
    with pytest.raises(ValueError, match='STALE|CLOCK_SKEW'):
        remote.preflight(local.plan, transport.item, closure.Budget(local.plan['expires_at']))
    assert not local.effects and not transport.delivered


def test_lost_response_recovery_reads_signed_original_never_sends_business_again(local, transport):
    prefix = local.root/'controller-step'
    budget = closure.Budget(local.plan['expires_at'])
    transport.peer.fail_response = True
    with pytest.raises(ConnectionError): remote.execute(local.plan, transport.item, prefix, budget)
    transport.peer.fail_response = False
    answer = remote.execute(local.plan, transport.item, prefix, budget)
    assert answer['action'] == 'prepare' and local.effects == ['prepare']
    assert len(transport.delivered) == 1 and transport.calls[0][0] == 'result'
    assert remote.execute(local.plan, transport.item, prefix, budget) == answer
    assert len(transport.delivered) == len(transport.calls) == 1


def test_executed_signed_result_with_small_future_clock_keeps_exact_receipt(local, transport, monkeypatch):
    original = host.execute
    def shifted(*arguments):
        value = original(*arguments)
        value['observed_at'] += .05
        return value
    monkeypatch.setattr(host, 'execute', shifted)
    prefix = local.root/'controller-step'
    budget = closure.Budget(local.plan['expires_at'])
    result = remote.execute(local.plan, transport.item, prefix, budget)
    saved = remote.journal_document(Path(str(prefix)+'-rpc-response.json'))
    assert saved == next(iter(transport.results.values()))
    assert saved['body']['result']['observed_at'] <= time.time()
    assert remote.execute(local.plan, transport.item, prefix, budget) == result
    assert len(transport.delivered) == 1 and local.effects == ['prepare']


def test_unsent_or_unresolved_request_is_never_reissued(local, transport):
    prefix = local.root/'controller-step'
    envelope = transport.peer({}).request('closure-step', local.checksums[0], local.identity['boot_id'])
    write(Path(str(prefix)+'-rpc-request.json'), envelope)
    with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'):
        remote.execute(local.plan, transport.item, prefix, closure.Budget(local.plan['expires_at']))
    assert not transport.delivered and not local.effects


@pytest.mark.parametrize('unresolved', [False, True])
def test_fixture_scheduler_preserves_signed_recovery_and_unknown(local, transport, unresolved):
    from test_mesh_closure_schedule import scheduler

    item = dict(transport.item, action='retire', step_sha256=local.checksums[2])
    fixture = scheduler(local.root, [item], remote.execute,
        read=lambda name: local.plan if name == 'controller-plan.json' else [item])
    prefix = local.root/'remote-0'
    if unresolved:
        envelope = transport.peer({}).request('closure-step', item['step_sha256'], local.identity['boot_id'])
        write(Path(str(prefix)+'-rpc-request.json'), envelope)
        before = Path(str(prefix)+'-rpc-request.json').read_bytes()
        with pytest.raises(ValueError, match='UNKNOWN_NO_REPLAY'):
            fixture.execute('retire')
        assert Path(str(prefix)+'-rpc-request.json').read_bytes() == before
        assert not transport.delivered and not local.effects
    else:
        for checksum in local.checksums[:2]:
            host.execute(local.path, local.pin, checksum)
        transport.peer.fail_response = True
        with pytest.raises(ConnectionError):
            fixture.execute('retire')
        assert len(transport.delivered) == 1 and not transport.calls
        transport.peer.fail_response = False
        result = fixture.execute('retire')
        assert fixture.execute('retire') == result
        assert result['answers'] == [dict(result='ACTUAL_TYPED_ACTION_TEST', action='retire')]
        assert len(transport.delivered) == 1 and local.effects == ['prepare', 'fence', 'retire']
        assert [action for action, payload, boot in transport.calls] == ['result']


@pytest.mark.parametrize('bad', ['role', 'generation', 'boot_id', 'request_sha256', 'operation', 'signature'])
def test_signed_recovery_rejects_foreign_or_changed_evidence(local, transport, bad):
    prefix = local.root/'controller-step'
    budget = closure.Budget(local.plan['expires_at'])
    transport.peer.fail_response = True
    with pytest.raises(ConnectionError): remote.execute(local.plan, transport.item, prefix, budget)
    answer = next(iter(transport.results.values()))
    if bad in ('role', 'generation', 'boot_id'): answer['body']['identity'][bad] = 'foreign'
    elif bad == 'request_sha256': answer['body'][bad] = 'f'*64
    elif bad == 'operation': answer['body']['result'][bad] = 'other-operation'
    else: answer['signature'] = '00'*64
    if bad != 'signature': answer['signature'] = rpc.signed(answer['body'], transport.signer)['signature']
    with pytest.raises((ValueError, InvalidSignature)):
        remote.execute(local.plan, transport.item, prefix, budget)
    assert len(transport.delivered) == 1 and local.effects == ['prepare']


def test_all_remote_witness_roles_are_preflighted_before_any_closure(local, transport, monkeypatch):
    checked = []
    lock = threading.Lock()
    nl2_started = threading.Event()
    sequence = [dict(transport.item, kind='proof', action='prepare', role=role) for role in closure.REQUIRED]
    sequence.append(dict(transport.item, action='fence'))

    def observe(plan, item, budget):
        participant = domain.ROLES[item['role']]
        if participant != 'NL2':
            assert nl2_started.wait(timeout=5)
        with lock:
            checked.append(copy.deepcopy(item))
        if participant == 'NL2':
            nl2_started.set()

    def grouped(items):
        groups = {}
        for item in items:
            groups.setdefault(domain.ROLES[item['role']], []).append(item)
        return groups

    monkeypatch.setattr(remote, 'route', lambda plan, item: None)
    monkeypatch.setattr(remote, 'preflight', observe)
    closure.sequence_preflight(local.plan, dict(sequence=sequence), closure.Budget(local.plan['expires_at']))
    with lock:
        observed = copy.deepcopy(checked)
    assert observed != sequence
    assert grouped(observed) == grouped(sequence) and not local.effects
    for missing_role in closure.REQUIRED:
        incomplete = [item for item in sequence if not (item['kind'] == 'proof' and item['role'] == missing_role)]
        with lock:
            before = copy.deepcopy(checked)
        effects_before = list(local.effects)
        with pytest.raises(ValueError, match='^ALL_FIVE_WITNESS_PREPARATIONS_REQUIRED$'):
            closure.sequence_preflight(local.plan, dict(sequence=incomplete), closure.Budget(local.plan['expires_at']))
        with lock:
            assert checked == before
        assert local.effects == effects_before
