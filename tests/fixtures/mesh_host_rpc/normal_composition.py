"""Join actual physical closure, capture, delivery and separate successor admission."""
import argparse
import json
import os
from pathlib import Path
import sys

SOURCE = Path('/opt/fc-rpc-source')
ROOT = Path('/var/lib/fc-physical-closure')
sys.path.insert(0, str(SOURCE))
from scripts import mesh_capture_delivery as delivery
from scripts import mesh_capture_rpc as capture_rpc
from scripts import mesh_closure_proof as closure
from scripts import mesh_cohort_retirement as cohort
from scripts import mesh_normal_target as target
from scripts import mesh_successor_admission as admission
from scripts import mesh_transfer_operation as operation
from scripts import mesh_whole_state as whole
from scripts.mesh_http_retirement import read, save


def store(path, value):
    save(path, value)
    return delivery.pin(path)


def document(path):
    return json.loads(read(path))


def pending_input(path, now):
    from messenger.membership import validate
    value = document(path)
    validate(value, now)
    remaining = value['expires_at']-now
    assert remaining >= 45, 'PENDING_CHAT_INPUT_TOO_OLD_BEFORE_CLOSE'
    return dict(result='PENDING_CHAT_INPUT_FRESH_BEFORE_CLOSE', sha256=delivery.pin(path)['sha256'],
                remaining_seconds=remaining)


def require_closure_preflight(common):
    path = ROOT/'canonical/finalizer/plan.json'
    plan = document(path)
    assert all(plan[name] == common[name] for name in ('operation', 'manifest_sha256', 'expires_at'))
    expected = cohort.binding(plan, delivery.pin(path)['sha256'], 'CLOSURE_SOURCE_GRAPH_VERIFIED_NOT_CLOSED')
    assert document(ROOT/'closure-preflight.json') == expected, 'CLOSURE_PREFLIGHT_REQUIRED_BEFORE_EFFECTS'


def step(binding, source, interpreter, run, status, result):
    files = {str(path): delivery.pin(path)['sha256'] for path in (SOURCE/'scripts').glob('mesh_*.py')}
    files.update({value['path']: value['sha256'] for value in (delivery.pin(interpreter), delivery.pin(source), binding)})
    return dict(plan=binding, source_sha256=delivery.pin(source)['sha256'], files=files,
                run=run, status=status, success_result=result)


def pid1_preflight(plan):
    import mesh_transfer_faults as checks
    checks.ROOT = ROOT
    checks.EVIDENCE = ROOT/'normal-preflight'
    checks.EVIDENCE.mkdir(mode=0o700)
    store(ROOT/'runtime-staged.json', document(ROOT/'normal-runtime/staged.json'))
    checks.install_units(plan)
    return {role: delivery.pin(checks.EVIDENCE/(role+'-probe-observation.json')) for role in ('namespace', 'load')}


def prepare():
    import closure_agent as agent
    agent.guard()
    assert agent.ROLE == 'NL1'
    root = ROOT/'canonical'
    root.mkdir(mode=0o700)
    common = document(ROOT/'controller-plan.json')
    common = {name: common[name] for name in ('operation', 'manifest_sha256', 'expires_at', 'participants')}
    template = document(ROOT/'capture-template.json')
    final = ROOT/'client-capture/plan.json'
    proofs = document(ROOT/'proof-bindings.json')
    finalizer_root = root/'finalizer'
    finalizer_root.mkdir(mode=0o700)
    for binding in template['proofs'].values():
        Path(binding['path']).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    configuration = dict(participant='NL1', source_sha256=delivery.pin(closure.__file__)['sha256'],
        template=delivery.pin(ROOT/'capture-template.json'), output=str(final),
        proofs={role: dict(path=binding['path']) for role, binding in template['proofs'].items()},
        live={role: dict(rpc=binding['rpc']) for role, binding in proofs.items()}, sequence=document(ROOT/'sequence.json'))
    finalizer = store(finalizer_root/'plan.json', dict(schema=cohort.SCHEMA, **common, controller='NL1',
        source_sha256=configuration['source_sha256'], steps=dict(finalize=configuration)))
    closure_checked = closure.preflight(finalizer_root, finalizer['sha256'], plan_path=Path(finalizer['path']))
    assert closure_checked['result'] == 'CLOSURE_SOURCE_GRAPH_VERIFIED_NOT_CLOSED'
    python = str(Path(sys.executable).resolve())
    closure_args = [python, str(Path(closure.__file__).resolve())]
    closure_options = ['--root', str(finalizer_root), '--plan', finalizer['path'], '--plan-sha256', finalizer['sha256']]
    runtime = delivery.pin(ROOT/'normal-runtime-plan.json')
    runtime_config = document(document(Path(runtime['path']))['pinnedconfigs']['normal_target']['path'])
    runtime_args = [runtime_config['python'], '-I', '-B', str(Path(target.__file__).resolve()),
        '--plan', runtime['path'], '--plan-sha256', runtime['sha256']]
    transport = store(root/'delivery-plan.json', dict(schema='fc-physical-composition-delivery-v1', **common,
        source_sha256=delivery.pin(__file__)['sha256'], capture_plan=str(final), capture_template=configuration['template'],
        delivery_configuration=str(ROOT/'delivery-config.json'), destination=str(ROOT/'state-delivery')))
    delivery_args = [python, '-I', '-B', str(Path(__file__).resolve()), '--plan', transport['path'],
                     '--plan-sha256', transport['sha256']]
    capture = delivery.pin(ROOT/'capture-client.json')
    capture_config = document(Path(capture['path']))
    capture_args = [capture_config['python']['path'], str(Path(capture_rpc.__file__).resolve()),
                    '--plan', capture['path'], '--plan-sha256', capture['sha256']]
    physical_capture = step(capture, capture_rpc.__file__, capture_config['python']['path'],
        capture_args+['run'], capture_args+['status'], 'WHOLE_STATE_VERIFIED_INACTIVE')
    physical_capture['files'].update({binding['path']: binding['sha256'] for binding in
                                     [capture_config['python'], *capture_config['dependencies']]})
    for directory in (admission.AUTHORITY_ROOT.parent, admission.AUTHORITY_ROOT):
        directory.mkdir(mode=0o700, exist_ok=True)
    plan = dict(schema=operation.SCHEMA, **common, controller='NL1',
        source_sha256=delivery.pin(operation.__file__)['sha256'],
        sources={name: delivery.pin(SOURCE/'scripts'/name)['sha256'] for name in operation.SOURCES},
        state_root=str(root/'operation'), capture=dict(template=configuration['template'], plan_path=str(final),
            output=str(ROOT/'client-capture/captured'), delivered=str(ROOT/'state-delivery/captured')),
        steps=dict(closure=step(finalizer, closure.__file__, python, closure_args+['finalize']+closure_options,
                closure_args+['status']+closure_options, 'CAPTURE_PLAN_FINALIZED'), capture=physical_capture,
            delivery=step(transport, __file__, python, delivery_args+['deliver'], delivery_args+['delivery-status'], 'DELIVERED_VERIFIED')),
        admission=dict(source_sha256=delivery.pin(admission.__file__)['sha256'], authority_root=str(admission.AUTHORITY_ROOT),
            live_fence_max_age_seconds=30,
            runtime=step(runtime, target.__file__, runtime_config['python'], runtime_args+['bind'],
                         runtime_args+['readiness'], 'READY_INACTIVE'),
            activate=step(runtime, target.__file__, runtime_config['python'], runtime_args+['activate'],
                          runtime_args+['status'], 'ACTIVATION_DISPATCHED'),
            live_fences=step(finalizer, closure.__file__, python, closure_args+['status']+closure_options,
                             closure_args+['live-status']+closure_options, 'LIVE_FENCES_OBSERVED')))
    binding = store(root/'plan.json', plan)
    loaded = operation.load_plan(Path(binding['path']), binding['sha256'])
    operation.preflight_files(loaded, operation.Budget(common['expires_at']))
    admission.load_plan(Path(binding['path']), binding['sha256'])
    pid1_checked = pid1_preflight(loaded)
    store(ROOT/'closure-preflight.json', closure_checked)
    return dict(result='CANONICAL_PHYSICAL_COMPOSITION_READY_NOT_CLOSED', operation=binding,
                activation='NOT_RUN', production_changes=False, pid1_preflight=pid1_checked,
                closure_preflight=closure_checked, closure_steps=len(configuration['sequence']))


def delivered(path, checksum, readonly):
    plan = operation.bound_json(dict(path=str(path), sha256=checksum))
    assert plan['schema'] == 'fc-physical-composition-delivery-v1' and plan['source_sha256'] == delivery.pin(__file__)['sha256']
    final = Path(plan['capture_plan'])
    captured_plan = whole.plan_read(final, delivery.pin(final)['sha256'])
    configuration = Path(plan['delivery_configuration'])
    config = document(configuration)
    expected = config['identity']
    assert all(expected[name] == plan[name] for name in ('operation', 'manifest_sha256', 'expires_at'))
    assert expected['source']['machine_id'] == plan['participants']['RU']['machine_id']
    assert expected['target']['machine_id'] == plan['participants']['NL1']['machine_id']
    assert expected['plan_sha256'] == delivery.pin(final)['sha256'] and config['destination'] == plan['destination']
    assert captured_plan['projection']['target']['machine_id'] == expected['target']['machine_id']
    if not readonly:
        delivery.retrieve(configuration, delivery.pin(configuration)['sha256'])
    receipt = document(Path(plan['destination'])/'delivered.json')
    assert receipt['result'] == 'DELIVERED_VERIFIED' and all(receipt[name] == value for name, value in expected.items())
    verified = whole.verify(final, expected['plan_sha256'], Path(plan['destination'])/'captured', expected['capture_sha256'])
    assert verified['result'] == 'WHOLE_STATE_VERIFIED_INACTIVE'
    return dict(result='DELIVERED_VERIFIED', source_sha256=plan['source_sha256'],
        **{name: plan[name] for name in ('operation', 'manifest_sha256', 'expires_at')},
        capture_sha256=expected['capture_sha256'], independent_verification=verified, activation_permitted=False)


def execute(action):
    import closure_agent as agent
    agent.guard()
    assert agent.ROLE == 'NL1'
    path = ROOT/'canonical/plan.json'
    checksum = delivery.pin(path)['sha256']
    if action in ('capture', 'continue', 'status', 'reconcile'):
        value = operation.run(path, checksum, action)
        if action == 'capture':
            value['capture_sha256'] = operation.captured_pin(operation.load_plan(path, checksum))
        return value
    assert action in ('admit', 'admission-status')
    return admission.run(path, checksum, 'status' if action == 'admission-status' else action)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--plan-sha256', required=True)
    parser.add_argument('action', choices=('deliver', 'delivery-status'))
    arguments = parser.parse_args()
    print(json.dumps(delivered(arguments.plan, arguments.plan_sha256, arguments.action == 'delivery-status'), sort_keys=True))
