import base64
import copy
import fcntl
import json
import os
from pathlib import Path
import socket
import subprocess

import pytest

from scripts import owner_week_adapter as adapter
from scripts import owner_week_preflight as live
from scripts import owner_week_successor as core


@pytest.fixture(scope='module')
def accepted():
    required = ('FC_WEEK_SUCCESSOR_TRUST', 'FC_WEEK_SUCCESSOR_TOOLS', 'FC_WEEK_SUCCESSOR_INVENTORY')
    if not all(os.environ.get(name) for name in required):
        pytest.skip('Retained private inputs and real read-only inventory required')
    trust = json.loads(Path(os.environ[required[0]]).read_bytes())
    inventory = json.loads(Path(os.environ[required[2]]).read_bytes())
    now = inventory['finished_at']
    previous = core.load_predecessor(trust['root'], os.environ[required[1]], trust, now)
    candidate = core.prepare_generation(previous, now, 'preview-isolated-week-integration', dict(nl2=50196, nl1=50212))
    inventory['candidate_sha256'] = core.digest(core.canonical(candidate))
    inventory['predecessor_sha256'] = core.digest(core.canonical(previous))
    return previous, candidate, inventory, now


@pytest.fixture
def scenario(accepted, tmp_path, monkeypatch):
    previous, candidate, inventory, now = copy.deepcopy(accepted)
    tmp_path.chmod(0o700)
    monkeypatch.setattr(subprocess, 'Popen', lambda *args, **kwargs: pytest.fail('External process effect'))
    monkeypatch.setattr(socket, 'socket', lambda *args, **kwargs: pytest.fail('External network effect'))
    trust = json.loads(Path(os.environ['FC_WEEK_SUCCESSOR_TRUST']).read_bytes())
    transition = adapter.prepare_consumer_transition(previous, candidate, inventory,
        os.environ['FC_WEEK_SUCCESSOR_TOOLS'], trust['root'])
    backend = adapter.IsolatedBackend.create(tmp_path, previous, inventory, transition)
    machine = adapter.Adapter(backend, previous, candidate, inventory, now)
    return machine, now


def inject_scheduled(machine, now, old=False):
    receipt = copy.deepcopy(machine.inventory['health'])
    started = machine.backend.state['switch_at'] + 1
    receipt.update(binding_operation=machine.candidate['operation'], started_at=started, observed_at=started + 1)
    if not old:
        receipt['operation_id'] = 'scheduled-isolated-successor-fixture'
        for node in receipt['nodes'].values():
            node['operation_id'] = receipt['operation_id']
    machine.backend.state['scheduled'] = receipt
    machine.backend.save()


def advance(machine, now, target):
    while adapter.STAGES[len(machine.state['steps'])] != target:
        stage = adapter.STAGES[len(machine.state['steps'])]
        if stage == 'OBSERVE_SCHEDULED_SERVICES':
            inject_scheduled(machine, now)
        machine.step(now + len(machine.state['steps']))


@pytest.mark.parametrize('reverse', [False, True])
def test_gateway_port_socket_proxy_and_canonical_hash(accepted, reverse):
    previous, original, inventory, now = accepted
    ports = dict(nl2=50196, nl1=50212) if reverse else dict(nl1=50212, nl2=50196)
    candidate = core.prepare_generation(previous, now, original['operation'], ports)
    assert core.digest(core.canonical(candidate)) == core.digest(core.canonical(original))
    for index, node in enumerate(core.NODES):
        assert candidate['owner']['targets'][index] == previous['destinations'][node]
        assert candidate['owner']['ports'][index] == candidate['watchdog']['ports'][index] == ports[node]
        for kind, token in [('proxy_units', '127.0.0.1:' + str(ports[node])),
                            ('socket_units', candidate['paths']['sockets'][node])]:
            name = 'RU:/run/systemd/system/' + candidate['paths'][kind][node]
            assert token.encode() in base64.b64decode(candidate['components'][name]['bytes_b64'])


@pytest.mark.parametrize('mutation', ['destinations', 'both_destinations', 'duplicate'])
def test_gateway_mapping_refusals(accepted, mutation):
    previous, candidate, inventory, now = copy.deepcopy(accepted)
    if mutation in ('destinations', 'both_destinations'):
        previous['owner']['targets'].reverse()
        if mutation == 'both_destinations':
            previous['destinations'] = dict(zip(core.NODES, previous['owner']['targets']))
    else:
        candidate['ports']['nl2'] = candidate['ports']['nl1']
    with pytest.raises(core.Rejected):
        core.prepare_generation(previous, now, candidate['operation'], candidate['ports'])


@pytest.mark.parametrize('mutation', ['stale', 'port', 'socket', 'unit', 'agent', 'grant', 'owner',
                                    'credential', 'bindings', 'runtime'])
def test_inventory_refusals(scenario, mutation):
    machine, now = scenario
    inventory = machine.backend.state['inventory']
    if mutation == 'stale':
        now = inventory['expires_at']
    elif mutation in ('port', 'socket', 'unit'):
        category = {'port': 'ports', 'socket': 'sockets', 'unit': 'units'}[mutation]
        inventory['occupied'][category].append(next(iter(core.resources(machine.candidate)[category])))
    elif mutation == 'agent':
        inventory['owner']['agent']['public_key_sha256'] = 'f' * 64
    elif mutation == 'grant':
        inventory['grants']['NL1']['verified'] = False
    elif mutation == 'owner':
        inventory['owner']['owner']['InvocationID'] = 'changed'
    elif mutation == 'credential':
        inventory['health']['nodes']['RU']['owner'] = {'operation': 'concurrent'}
    elif mutation == 'bindings':
        inventory['RU']['units']['family-connect-server-load.service']['BindReadOnlyPaths'] = ''
    else:
        inventory['owner']['runtime_sha256'] = '0' * 64
    machine.backend.save()
    with pytest.raises(core.Rejected):
        machine.step(now)
    assert not machine.backend.state['effects']


def test_actual_consumer_bindings(accepted):
    previous, candidate, inventory, now = accepted
    live.validate_bindings(previous, inventory['RU']['units'])
    units = copy.deepcopy(inventory['RU']['units'])
    name = 'family-connect-friends-http-candidate.service'
    units[name]['BindReadOnlyPaths'] = units[name]['BindReadOnlyPaths'].replace(
        previous['paths']['sockets']['nl1'], previous['paths']['sockets']['nl2'])
    with pytest.raises(core.Rejected, match='CONSUMER_BINDING_CHANGED'):
        live.validate_bindings(previous, units)


def test_full_isolated_sequence_real_component_bytes_and_preservation(scenario):
    machine, now = scenario
    original = core.canonical(machine.previous)
    advance(machine, now, 'ACCEPT_NEW_GENERATION')
    machine.step(now)
    assert machine.state['status'] == 'ISOLATED_ACCEPTED'
    assert len(machine.state['steps']) == len(adapter.STAGES)
    assert len(list((machine.backend.root / 'components').iterdir())) == 21
    assert machine.backend.state['timers'] == machine.backend.state['initial_timers']
    assert machine.backend.state['writer'] == 'RU'
    assert not machine.backend.state['launcher']['enabled']
    assert core.canonical(machine.previous) == original
    assert not machine.rollback_contract()['automatic_rollback']
    with pytest.raises(core.Rejected):
        machine.step(now)


@pytest.mark.parametrize('stage', sorted(adapter.EFFECTS))
def test_lost_ack_restart_inspect_never_replay(scenario, stage):
    machine, now = scenario
    advance(machine, now, stage)
    with pytest.raises(TimeoutError):
        machine.step(now, lose_ack=True)
    assert machine.state['status'] == 'UNKNOWN'
    restarted = adapter.Adapter(machine.backend, machine.previous, machine.candidate, machine.inventory, now)
    with pytest.raises(core.Rejected, match='NO_REPLAY'):
        restarted.step(now)
    before = len(machine.backend.state['effects'])
    assert restarted.recover()['outcome'] == 'APPLIED'
    assert len(machine.backend.state['effects']) == before
    with pytest.raises(core.Rejected, match='REPLAY'):
        machine.backend.execute(stage, machine.previous, machine.candidate, now)


def test_partial_switch_requires_manual_reconciliation(scenario):
    machine, now = scenario
    advance(machine, now, 'SWITCH_CONSUMERS')
    assert machine.step(now, partial_switch=True)['outcome'] == 'PARTIAL'
    assert machine.state['status'] == 'PARTIAL'
    contract = machine.rollback_contract()
    assert contract['classification'] == 'PARTIAL_SWITCH'
    assert not contract['cleanup_allowed'] and not contract['automatic_rollback']
    with pytest.raises(core.Rejected):
        machine.step(now)


def test_qualification_failure_preserves_original_route(scenario):
    machine, now = scenario
    advance(machine, now, 'QUALIFY_CONSUMERS')
    next((machine.backend.root / 'components').iterdir()).write_bytes(b'tampered')
    with pytest.raises(core.Rejected, match='COMPONENT_CHANGED'):
        machine.step(now)
    assert set(machine.backend.state['bindings'].values()) == {machine.previous['operation']}
    assert machine.recover()['outcome'] == 'UNKNOWN'
    assert not machine.rollback_contract()['cleanup_allowed']


def test_old_scheduled_receipt_is_not_success(scenario):
    machine, now = scenario
    advance(machine, now, 'OBSERVE_SCHEDULED_SERVICES')
    inject_scheduled(machine, now, old=True)
    with pytest.raises(core.Rejected, match='FRESH_SCHEDULED'):
        machine.step(now)
    assert not machine.backend.state['accepted']


def test_foreign_timer_hold_is_not_restored(scenario):
    machine, now = scenario
    advance(machine, now, 'RESTORE_OWN_TIMERS')
    machine.backend.state['holds']['foreign.timer'] = 'other-operation'
    machine.backend.state['timers']['foreign.timer'] = 'inactive'
    machine.backend.save()
    machine.step(now)
    assert machine.backend.state['timers']['foreign.timer'] == 'inactive'
    assert machine.backend.state['holds']['foreign.timer'] == 'other-operation'


@pytest.mark.parametrize('field', ['simulation_only', 'production_apply_allowed'])
def test_flag_flip_cannot_issue_production_plan(accepted, field):
    previous, candidate, inventory, now = copy.deepcopy(accepted)
    candidate[field] = not candidate[field]
    with pytest.raises(core.Rejected, match='PREVIEW_IS_NOT_PRODUCTION'):
        adapter.validate_candidate(previous, candidate)


def test_backend_cannot_be_substituted(accepted):
    previous, candidate, inventory, now = accepted
    with pytest.raises(core.Rejected, match='PRODUCTION_BACKEND_UNAVAILABLE'):
        adapter.Adapter(object(), previous, candidate, inventory, now)


def test_second_writer_is_excluded(scenario):
    machine, now = scenario
    with (machine.backend.root / 'writer.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            machine.step(now)
    assert not machine.backend.state['effects']


def test_historical_predecessor_bytes_are_guarded(scenario):
    machine, now = scenario
    (machine.backend.root / 'predecessor.json').write_bytes(b'changed')
    with pytest.raises(core.Rejected, match='PREDECESSOR_CHANGED'):
        machine.step(now)


def test_drift_between_preflight_and_effect(scenario):
    machine, now = scenario
    advance(machine, now, 'STAGE_NEW_ROUTE')
    machine.backend.state['inventory']['owner']['owner']['MainPID'] = '99999'
    machine.backend.save()
    with pytest.raises(core.Rejected, match='INVENTORY_DRIFT'):
        machine.step(now)
    assert machine.backend.state['route'] is None


def test_retained_mount_renderer_preserves_writable_data_and_exec(scenario):
    machine, now = scenario
    transition = machine.backend.state['transition']
    for unit, entry in transition['units'].items():
        assert entry['before']['BindPaths'] == entry['mounts']['BindPaths']
        raw = base64.b64decode(entry['override_b64'])
        assert raw.startswith(b'[Service]\nBindPaths=\nBindReadOnlyPaths=\n')
        assert b'ExecStart' not in raw and b'Environment' not in raw
    advance(machine, now, 'VERIFY_BINDINGS')
    machine.step(now)


def test_unknown_before_effect_has_no_automatic_replay(scenario):
    machine, now = scenario
    advance(machine, now, 'STAGE_NEW_ROUTE')
    machine.state['steps'].append(dict(stage='STAGE_NEW_ROUTE', outcome='INTENT'))
    machine.state['status'] = 'UNKNOWN'
    adapter.atomic(machine.path, machine.state)
    restarted = adapter.Adapter(machine.backend, machine.previous, machine.candidate, machine.inventory, now)
    assert restarted.recover()['outcome'] == 'UNKNOWN'
    with pytest.raises(core.Rejected, match='NO_REPLAY'):
        restarted.step(now)


def test_partial_switch_lost_ack_remains_partial(scenario):
    machine, now = scenario
    advance(machine, now, 'SWITCH_CONSUMERS')
    with pytest.raises(TimeoutError):
        machine.step(now, partial_switch=True, lose_ack=True)
    assert machine.recover()['outcome'] == 'PARTIAL'
    assert machine.state['status'] == 'PARTIAL'
    assert not machine.rollback_contract()['cleanup_allowed']


def test_override_corruption_blocks_switch(scenario):
    machine, now = scenario
    advance(machine, now, 'QUALIFY_CONSUMERS')
    next(machine.backend.root.glob('*.override')).write_bytes(b'changed')
    with pytest.raises(core.Rejected, match='STAGED_OVERRIDE_CHANGED'):
        machine.step(now)
    assert set(machine.backend.state['bindings'].values()) == {machine.previous['operation']}


def test_all_original_bindings_and_retained_files_still_match(accepted):
    trust = json.loads(Path(os.environ['FC_WEEK_SUCCESSOR_TRUST']).read_bytes())
    for name, expected in trust['files'].items():
        core.read_bound(Path(trust['root']) / name, expected)


def test_isolated_component_parent_symlink_is_rejected(scenario, tmp_path):
    machine, now = scenario
    target = tmp_path / 'outside'
    target.mkdir(mode=0o700)
    (machine.backend.root / 'components').rmdir()
    (machine.backend.root / 'components').symlink_to(target, target_is_directory=True)
    with pytest.raises(core.Rejected, match='SYMLINK'):
        machine.step(now)
    assert not list(target.iterdir())


def test_consumer_transition_cannot_escape_isolation(scenario):
    machine, now = scenario
    machine.backend.state['transition']['units']['/tmp/foreign-unit'] = {}
    machine.backend.save()
    with pytest.raises(core.Rejected, match='TRANSITION_CHANGED'):
        machine.step(now)


def test_late_inventory_cannot_be_used_for_effects(scenario):
    machine, now = scenario
    advance(machine, now, 'SWITCH_CONSUMERS')
    with pytest.raises(core.Rejected, match='STALE_INVENTORY'):
        machine.step(machine.inventory['expires_at'])
    assert set(machine.backend.state['bindings'].values()) == {machine.previous['operation']}


def test_future_scheduled_receipt_is_not_success(scenario):
    machine, now = scenario
    advance(machine, now, 'OBSERVE_SCHEDULED_SERVICES')
    inject_scheduled(machine, now)
    machine.backend.state['scheduled']['observed_at'] = now + 100
    machine.backend.save()
    with pytest.raises(core.Rejected, match='FRESH_SCHEDULED'):
        machine.step(now + len(machine.state['steps']))
