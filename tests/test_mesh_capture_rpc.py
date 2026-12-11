import copy
import errno
import json
import os
from pathlib import Path
import signal
import sys
import symtable
from types import SimpleNamespace

import pytest

from control import mesh_host_rpc as rpc
from scripts import mesh_capture_rpc as capture
from scripts import mesh_capture_delivery as delivery
from scripts import mesh_whole_state as whole
from scripts.mesh_http_retirement import save
from test_mesh_whole_state import isolated_machine_id, prepared, projected, seal_projected
from test_mesh_host_rpc import host, request
from test_mesh_transfer_operation import composed, step_fixture, write_json

pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='physical capture root-owned boundary')


def test_capture_dispatch_does_not_shadow_the_existing_closure_executor():
    source = Path(__file__).parent/'fixtures/mesh_host_rpc/closure_agent.py'
    table = symtable.symtable(source.read_text(), str(source), 'exec')
    handler = next(item for item in table.get_children() if item.get_name() == 'handle')
    assert handler.lookup('execute').is_global()


@pytest.fixture
def source(prepared, tmp_path):
    plan, path, output = projected(prepared)
    seal_projected(plan, path)
    template = copy.deepcopy(plan)
    for binding in template['proofs'].values():
        binding['sha256'] = None
    template_path = tmp_path/'template.json'
    save(template_path, template)
    root = tmp_path/'source-capture'
    root.mkdir(mode=0o700)
    config = dict(schema=capture.SCHEMA, mode='host', root=str(root), source_sha256=delivery.pin(capture.__file__)['sha256'],
        dependencies=capture.dependencies(), python=delivery.pin(sys.executable), operation=plan['operation'],
        manifest_sha256=plan['manifest_sha256'], expires_at=plan['expires_at'], generation=3,
        source=dict(role='RU', machine_id=rpc.MACHINE.read_text().strip(), boot_id=rpc.BOOT.read_text().strip()),
        target=dict(role='NL1', machine_id=plan['projection']['target']['machine_id']),
        capture=dict(template=delivery.pin(template_path), plan_path=str(root/'plan.json'), output=str(root/'captured')))
    config_path = tmp_path/'source-config.json'
    save(config_path, config)
    return SimpleNamespace(config=config, path=config_path, pin=delivery.pin(config_path)['sha256'], root=root,
        template=template, plan=plan, output=root/'captured')


def test_actual_capture_and_readback_preserve_unknown_and_do_not_repeat(source, monkeypatch):
    original = whole.capture
    calls = []
    def once(*arguments, **keywords):
        calls.append(True)
        return original(*arguments, **keywords)
    monkeypatch.setattr(whole, 'capture', once)
    assert capture.observe(source.config, source.template)['result'] == 'NOT_STARTED'
    first = capture.capture(source.path, source.pin, None)
    assert first['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE' and first['activation_permitted'] is False
    assert first['source_sha256'] == delivery.pin(capture.__file__)['sha256']
    assert capture.capture(source.path, source.pin, None) == first
    assert capture.observe(source.config, source.template) == first
    assert len(calls) == 1
    assert len(list((source.output/'payload/journals/http/pending').iterdir())) == 7
    assert not Path(source.plan['projection']['target']['root']).exists()


@pytest.mark.parametrize('point', ['before-plan', 'partial-copy', 'after-capture'])
@pytest.mark.parametrize('fault', ['sigkill', 'enospc'])
def test_crash_boundaries_never_reexecute_capture(source, monkeypatch, point, fault):
    original_save, original_capture = capture.save, whole.capture
    def stop():
        if fault == 'sigkill': os.kill(os.getpid(), signal.SIGKILL)
        raise OSError(errno.ENOSPC, 'injected isolated disk full')
    def saving(path, value):
        if point == 'before-plan' and Path(path) == Path(source.config['capture']['plan_path']): stop()
        if point == 'after-capture' and Path(path).name == 'capture-result.json': stop()
        return original_save(path, value)
    def copying(*arguments, **keywords):
        if point == 'partial-copy':
            source.output.mkdir(mode=0o700)
            stop()
        return original_capture(*arguments, **keywords)
    with monkeypatch.context() as patch:
        patch.setattr(capture, 'save', saving)
        patch.setattr(whole, 'capture', copying)
        if fault == 'sigkill':
            child = os.fork()
            if child == 0:
                try: capture.capture(source.path, source.pin, None)
                finally: os._exit(99)
            observed, status = os.waitpid(child, 0)
            assert observed == child and os.waitstatus_to_exitcode(status) == -signal.SIGKILL
        else:
            with pytest.raises(OSError): capture.capture(source.path, source.pin, None)
    before = {str(path): path.read_bytes() for path in source.root.rglob('*') if path.is_file()}
    monkeypatch.setattr(whole, 'capture', lambda *args: pytest.fail('must never repeat a capture after an intent'))
    value = capture.capture(source.path, source.pin, None)
    assert value['result'] == ('WHOLE_STATE_VERIFIED_INACTIVE' if point == 'after-capture' else 'UNKNOWN_RETAINED_NO_REPLAY')
    assert before == {str(path): path.read_bytes() for path in source.root.rglob('*') if path.is_file()}


@pytest.mark.parametrize('field', ['generation', 'source', 'target', 'boot', 'expiry', 'template', 'overlap'])
def test_wrong_local_policy_is_refused_before_any_intent(source, field):
    changed = copy.deepcopy(source.config)
    if field == 'generation': changed['generation'] = True
    elif field == 'source': changed['source']['machine_id'] = 'e'*32
    elif field == 'target': changed['target']['machine_id'] = changed['source']['machine_id']
    elif field == 'boot': changed['source']['boot_id'] = '11111111-1111-1111-1111-111111111111'
    elif field == 'expiry': changed['expires_at'] = 1
    elif field == 'template': changed['capture']['template']['sha256'] = 'f'*64
    elif field == 'overlap': changed['root'] = source.plan['roots']['access']
    path = source.path.with_name('changed-config.json')
    save(path, changed)
    with pytest.raises(ValueError): capture.capture(path, delivery.pin(path)['sha256'], None)
    assert not (source.root/'capture-intent.json').exists()


@pytest.mark.parametrize('fault', ['proof', 'plan', 'terminal', 'payload'])
def test_capture_corruption_is_never_promoted_or_recopied(source, fault):
    capture.capture(source.path, source.pin, None)
    path = {'proof': source.output/'proofs/http.json', 'plan': source.root/'plan.json',
            'terminal': source.root/'capture-result.json', 'payload': source.output/'payload/restricted/issuer.key'}[fault]
    path.write_bytes(b'corrupted')
    before = path.read_bytes()
    with pytest.raises((ValueError, KeyError)):
        capture.capture(source.path, source.pin, None)
    assert path.read_bytes() == before


def signed_source(source, host):
    original, key, root = host
    journal = root/'capture-journal'
    journal.mkdir(mode=0o700)
    config = dict(original.config, root=str(journal), role='RU', generation=source.config['generation'],
        controller=dict(original.config['controller'], machine_id=source.config['target']['machine_id']),
        **capture.bindings(source.path, source.pin))
    node = rpc.Host(config, rpc.digest(rpc.canonical(config)))
    node.prepare()
    context = node, key, root
    node.dispatch(request(context, 'qualify'))
    return context


def test_signed_rpc_runs_actual_capture_handler_and_rejects_unrelated_actions(source, host):
    context = signed_source(source, host)
    node, key, root = context
    envelope = request(context, 'capture')
    response = node.dispatch(envelope)
    result = rpc.verified(response, node.config['receipt_public'])['result']
    assert result['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE'
    assert node.dispatch(envelope) == response
    observed = node.dispatch(request(context, 'observe', dict(name='capture-state', value=None)))
    assert observed['body']['result'] == result
    with pytest.raises(ValueError): node.dispatch(request(context, 'register', dict(operation='forbidden')))


def test_actual_capture_then_handler_death_is_reconciled_without_replaying_or_leaving_rpc_owner(source, host, monkeypatch):
    context = signed_source(source, host)
    node, key, root = context
    envelope = request(context, 'capture')
    original = node.invoke
    child = os.fork()
    if child == 0:
        def interrupted(profile, payload):
            value = original(profile, payload)
            if profile == node.config['actions']['capture']: os.kill(os.getpid(), signal.SIGKILL)
            return value
        node.invoke = interrupted
        try: node.dispatch(envelope)
        finally: os._exit(99)
    observed, status = os.waitpid(child, 0)
    assert observed == child and os.waitstatus_to_exitcode(status) == -signal.SIGKILL
    assert node.dispatch(request(context, 'result', envelope['body']['id']))['body']['result']['state'] == 'EXECUTING'
    with node.connection() as database:
        assert database.execute('SELECT pending FROM checkpoint').fetchone() == (envelope['body']['id'],)
    before = {str(path): path.read_bytes() for path in source.root.rglob('*') if path.is_file()}
    answer = node.dispatch(request(context, 'reconcile', envelope['body']['id']))['body']['result']
    assert answer['state'] == 'COMPLETED' and answer['replay_permitted'] is False
    body = rpc.verified(answer['response'], node.config['receipt_public'])
    capture.validate_reconciliation(SimpleNamespace(key=key), envelope['body'], body)
    assert body['result']['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE'
    assert before == {str(path): path.read_bytes() for path in source.root.rglob('*') if path.is_file()}
    with node.connection() as database:
        assert database.execute('SELECT pending FROM checkpoint').fetchone() == (None,)


@pytest.mark.parametrize('preflight_fail', [False, True])
@pytest.mark.parametrize('physical_controller', [False, True])
def test_canonical_composer_delegates_capture_and_keeps_independent_verification_apply(composed, monkeypatch, preflight_fail, physical_controller):
    from scripts import mesh_transfer_operation as operation
    plan, path, pin = composed
    root = path.parent
    host_root, client_root = root/'source-capture', root/'client-capture'
    host_root.mkdir(mode=0o700)
    client_root.mkdir(mode=0o700)
    original_plan = Path(plan['capture']['plan_path'])
    (client_root/'plan.json').write_bytes(original_plan.read_bytes())
    (client_root/'plan.json').chmod(0o600)
    config = dict(schema=capture.SCHEMA, mode='host', root=str(host_root), source_sha256=delivery.pin(capture.__file__)['sha256'],
        dependencies=capture.dependencies(), python=delivery.pin(sys.executable), operation=plan['operation'],
        manifest_sha256=plan['manifest_sha256'], expires_at=plan['expires_at'], generation=3,
        source=dict(role='RU', machine_id=rpc.MACHINE.read_text().strip(), boot_id=rpc.BOOT.read_text().strip()),
        target=dict(role='NL1', machine_id='a'*32),
        capture=dict(template=plan['capture']['template'], plan_path=str(host_root/'plan.json'), output=str(host_root/'captured')))
    host_path = root/'source-config.json'
    save(host_path, config)
    client = dict(config, mode='client', root=str(client_root), peer=dict(path=str(root/'peer.json'), sha256='d'*64),
        capture=dict(config['capture'], plan_path=str(client_root/'plan.json'), output=str(client_root/'captured')))
    client_path = root/'client-config.json'
    save(client_path, client)
    binding = delivery.pin(client_path)
    arguments = [client['python']['path'], str(Path(capture.__file__).resolve()),
                 '--plan', str(client_path), '--plan-sha256', binding['sha256']]
    step = dict(plan=binding, source_sha256=client['source_sha256'], success_result='WHOLE_STATE_VERIFIED_INACTIVE',
        run=arguments+['run'], status=arguments+['status'],
        files={item['path']: item['sha256'] for item in [client['python'], delivery.pin(capture.__file__), *client['dependencies']]})
    plan['participants']['RU'] = {name: config['source'][name] for name in ('machine_id', 'boot_id')}
    plan['capture']['plan_path'] = client['capture']['plan_path']
    plan['steps']['capture'] = step
    if physical_controller:
        plan['controller'] = 'NL1'
        del plan['participants']['OWNER']
        plan['participants']['NL2']['machine_id'] = 'c'*32
        machine = root/'controller-machine'
        machine.write_text(plan['participants']['NL1']['machine_id']+'\n')
        machine.chmod(0o600)
        monkeypatch.setattr(operation, 'MACHINE', machine)
    plan['steps']['delivery'] = step_fixture(root, plan, 'delivery', root/'actor.py',
        output=config['capture']['output'], delivered=plan['capture']['delivered'])
    original = operation.component
    calls = []
    def preflight(*arguments):
        calls.append('preflight')
        assert capture.observe(config, operation.bound_json(config['capture']['template']))['result'] == 'NOT_STARTED'
        if preflight_fail: raise ValueError('injected physical readiness refusal')
    def component(selected, action, current, budget, **keywords):
        if selected == step:
            calls.append(action)
            return (capture.capture(host_path, delivery.pin(host_path)['sha256'], None) if action == 'run'
                    else capture.observe(config, operation.bound_json(config['capture']['template'])))
        return original(selected, action, current, budget, **keywords)
    monkeypatch.setattr(operation, 'component', component)
    monkeypatch.setattr(capture, 'preflight', preflight)
    pin = write_json(path, plan)
    if preflight_fail:
        with pytest.raises(ValueError, match='physical readiness refusal'): operation.run(path, pin)
        assert calls == ['preflight'] and not Path(plan['state_root']).exists()
        assert not (host_root/'capture-intent.json').exists()
        return
    assert operation.run(path, pin)['result'] == 'TARGET_VERIFIED_INACTIVE'
    assert operation.run(path, pin, 'status')['result'] == 'TARGET_VERIFIED_INACTIVE'
    assert calls == ['preflight', 'run', 'status']
    assert not Path(plan['capture']['output']).exists()


@pytest.mark.parametrize('loss', [False, True])
def test_nl1_client_uses_signed_result_readback_after_response_loss_without_resending(source, host, monkeypatch, loss):
    context = signed_source(source, host)
    node, key, root = context
    actual_machine = rpc.MACHINE
    machine = root/'target-machine'
    machine.write_text(source.config['target']['machine_id']+'\n')
    client_root = root/'client-capture'
    client_root.mkdir(mode=0o700)
    save(client_root/'plan.json', source.plan)
    client = dict(source.config, mode='client', root=str(client_root), peer=dict(path=str(root/'peer.json'), sha256='d'*64),
        capture=dict(source.config['capture'], plan_path=str(client_root/'plan.json'), output=str(client_root/'captured')))
    path = root/'client-config.json'
    save(path, client)
    calls = []
    class Transport:
        config = dict(target=source.config['source']['machine_id'], controller=source.config['target']['machine_id'],
            generation=source.config['generation'], role='RU', config_sha256=node.pin, receipt_public=node.config['receipt_public'])
        def __init__(self): self.key = key
        def request(self, action, payload, boot):
            with monkeypatch.context() as local:
                local.setattr(rpc, 'MACHINE', actual_machine)
                return request(context, action, payload, boot_id=boot)
        def exchange(self, envelope):
            calls.append(envelope['body']['action'])
            with monkeypatch.context() as local:
                local.setattr(rpc, 'MACHINE', actual_machine)
                answer = node.dispatch(envelope)
            if loss and envelope['body']['action'] == 'capture': raise ConnectionError('lost after actual capture')
            return answer
        def call(self, action, payload, boot): return self.exchange(self.request(action, payload, boot))
    transport = Transport()
    monkeypatch.setattr(capture, 'peer_load', lambda *args: {})
    monkeypatch.setattr(capture, 'Peer', lambda config: transport)
    monkeypatch.setattr(rpc, 'MACHINE', machine)
    pin = delivery.pin(path)['sha256']
    assert capture.preflight(path, pin)['result'] == 'NOT_STARTED'
    if loss:
        with pytest.raises(ConnectionError): capture.remote(path, pin)
        assert capture.remote(path, pin, readonly=True)['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE'
    value = capture.remote(path, pin)
    assert value['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE'
    assert value['source_sha256'] == source.config['source_sha256']
    assert capture.remote(path, pin) == value
    assert calls.count('capture') == 1
    with pytest.raises(ValueError, match='CAPTURE_RPC_PREFLIGHT_NOT_FRESH'): capture.preflight(path, pin)
