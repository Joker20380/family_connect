import importlib.util
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace

import pytest

from scripts import mesh_cohort_retirement as cohort


pytestmark = pytest.mark.skipif(os.geteuid() != 0, reason='root-owned physical fixture plans')


def test_cohort_plan_has_a_durable_root_before_any_host_qualification(tmp_path, monkeypatch):
    source = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(source/'tests/fixtures'))
    monkeypatch.syspath_prepend(str(source/'tests/fixtures/mesh_host_rpc'))
    spec = importlib.util.spec_from_file_location('physical_cohort_inputs',
        source/'tests/fixtures/mesh_host_rpc/cohort_inputs.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    machine = tmp_path/'machine-id'
    machine.write_text('a'*32+'\n')
    monkeypatch.setattr(cohort, 'MACHINE', machine)
    root, runtime = tmp_path/'root', tmp_path/'runtime'
    root.mkdir(mode=0o700)
    runtime.mkdir(mode=0o700)
    state = runtime/'state'
    state.mkdir(mode=0o700)
    (state/'operation.lock').write_bytes(b'')
    monkeypatch.setattr(helper, 'ROOT', root)
    monkeypatch.setattr(helper, 'RUNTIME', runtime)
    monkeypatch.setattr(helper, 'PYTHON', str(Path(sys.executable).resolve()))
    for field, name in [('SERIALIZER', 'run_serialized_renewal.py'), ('LAUNCHER', 'fc-mesh-launch-probe.py')]:
        path = runtime/name
        path.write_text('raise SystemExit(75)\n')
        monkeypatch.setattr(helper, field, path)
    for name in ('node-fleet.json', 'controller-fleet.json', 'gateway-routes.json'):
        helper.retained.save(runtime/name, {})
    helper.retained.save(root/'cohort-inputs.json', dict(source_files={}))
    helper.retained.save(root/'sender-runtime-contract.json', {})
    helper.retained.save(root/'http-binding.json', dict(root=str(root/'http'), plan_sha256='a'*64,
        retirement_sha256='b'*64))
    process = dict(pid=123)
    helper.retained.save(root/'serializer-ready.json', dict(process=process))
    unit = root/'unit.service'
    unit.write_text('[Service]\n')
    monkeypatch.setattr(cohort, 'unit_read', lambda *args: dict(FragmentPath=str(unit)))
    monkeypatch.setattr(cohort, 'census', lambda *args: [process])
    monkeypatch.setattr(helper.receiver, 'process_matches', lambda current, expected: current == expected)
    monkeypatch.setattr(helper.sender, 'prepare', lambda *args: dict(plan_sha256='c'*64))
    observed = []
    def static_plan(directory, readiness, *args):
        observed.append(readiness)
        return dict(kind='static', root=str(directory/'static'), plan_sha256='d'*64)
    monkeypatch.setattr(helper.retained, 'static_plan', static_plan)
    common = dict(operation='isolated-physical-cohort-test', manifest_sha256='e'*64,
        expires_at=int(time.time())+120, participants=dict(RU=dict(
            machine_id=cohort.MACHINE.read_text().strip(), boot_id=cohort.BOOT.read_text().strip())))
    static, sender, component = helper.prepare(common)
    assert component['kind'] == 'cohort' and 'plan_path' not in component
    location = Path(component['root'])
    assert location.is_dir() and (location/'plan.json').is_file()
    plan, config, budget = cohort.load(location, component['plan_sha256'])
    assert plan['operation'] == common['operation'] and config['processes'] == [process]
    assert not (location/'cohort-controller.lock').exists()
    assert not (location/'cohort-prepared.json').exists()
    assert not (location/'cohort-settled.json').exists()
    assert observed == [dict(http=dict(root=str(root/'http'), plan_sha256='a'*64))]


def test_local_and_controller_steps_preserve_all_witness_predecessors(monkeypatch):
    source = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(source/'tests/fixtures'))
    monkeypatch.syspath_prepend(str(source/'tests/fixtures/mesh_host_rpc'))
    monkeypatch.setitem(sys.modules, 'successor_agent', SimpleNamespace(ROLE='RU'))
    spec = importlib.util.spec_from_file_location('physical_closure_order',
        source/'tests/fixtures/mesh_host_rpc/closure_agent.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    sequence = [dict(kind=kind, action=action, root=root) for kind, action, root in (
        ('proof', 'prepare', 'cohort'), ('cohort', 'prepare', 'cohort'), ('cohort', 'fence', 'cohort'),
        ('sender', 'fence', 'sender'), ('proof', 'prepare', 'RU'), ('receiver', 'fence', 'RU'),
        ('receiver', 'retire', 'RU'), ('proof', 'attest', 'RU'), ('static', 'close', 'static'),
        ('sender', 'settle', 'sender'), ('cohort', 'settle', 'cohort'), ('proof', 'attest', 'cohort'))]
    ordered = sorted(sequence, key=helper.step_order)
    assert [item['root'] for item in ordered[:2]] == ['cohort', 'RU']
    assert all(item['kind'] == 'proof' and item['action'] == 'prepare' for item in ordered[:2])
    assert [(item['kind'], item['action']) for item in ordered[2:6]] == [
        ('cohort', 'prepare'), ('cohort', 'fence'), ('sender', 'fence'), ('receiver', 'fence')]
    assert [helper.phase_for(item) for item in ordered] == [
        'witness', 'witness', 'fence', 'fence', 'fence', 'fence', 'retire',
        'settle', 'settle', 'settle', 'attest', 'attest']
    assert sorted(ordered, key=helper.step_order) == ordered


@pytest.mark.parametrize('static_closed', [False, True])
def test_http_readback_uses_the_retained_static_close_binding(monkeypatch, tmp_path, static_closed):
    source = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(source/'tests/fixtures'))
    monkeypatch.syspath_prepend(str(source/'tests/fixtures/mesh_host_rpc'))
    monkeypatch.setitem(sys.modules, 'successor_agent', SimpleNamespace(ROLE='RU'))
    spec = importlib.util.spec_from_file_location('physical_closure_readback',
        source/'tests/fixtures/mesh_host_rpc/closure_agent.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    binding = dict(root=str(tmp_path/'http'), plan_sha256='a'*64)
    closed = dict(root=str(tmp_path/'static'), plan_sha256='b'*64)
    if static_closed:
        binding['static_close'] = closed
    child = dict(unit='fc-mesh-http-retirement-physical.service')
    values = {'plan.json': dict(steps=dict(finalize=dict(live=dict(http=binding)))), 'http/plan.json': child}
    monkeypatch.setattr(helper, 'read', values.__getitem__)
    observed = []
    result = dict(pending_count=1, historical_pending='PRESERVED_NOT_SETTLED')
    def retire(root, expected, plan, terminal, budget, **options):
        observed.append((root, expected, plan, terminal, options))
        assert budget.remaining() <= 30
        return result
    monkeypatch.setattr(helper.closure.http, 'retire_bounded', retire)
    assert helper.http_readback() == result
    assert observed == [(tmp_path/'http', 'a'*64, child, tmp_path/'http/local-retired.json',
        dict(read_only=True, static_close=(tmp_path/'static', 'b'*64) if static_closed else None))]


@pytest.mark.parametrize('kind,pid,accepted', [('timer', '', True), ('timer', '0', True),
    ('service', '0', True), ('service', '', False), ('service', '123', False), ('timer', '123', False)])
def test_fenced_units_distinguish_timer_pid_absence_from_a_service(monkeypatch, kind, pid, accepted):
    source = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(source/'tests/fixtures'))
    monkeypatch.syspath_prepend(str(source/'tests/fixtures/mesh_host_rpc'))
    spec = importlib.util.spec_from_file_location('physical_cohort_unit',
        source/'tests/fixtures/mesh_host_rpc/cohort_inputs.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    name = 'family-connect-credential-renewal.'+kind
    value = dict(MainPID=pid, RefuseManualStart='yes', Job='', ActiveState='inactive')
    if not accepted:
        with pytest.raises(AssertionError):
            helper.unit_fenced(name, value)
        return
    helper.unit_fenced(name, value)
    for field, changed in [('RefuseManualStart', 'no'), ('Job', 'pending'), ('ActiveState', 'active')]:
        with pytest.raises(AssertionError):
            helper.unit_fenced(name, dict(value, **{field: changed}))
