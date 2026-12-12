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
            node['observed_at'] = started + 1
            node['material']['crl_sequence'] += 1
            node['material']['crl_sha256'] = core.digest(b'isolated-successor-crl-model')
        receipt['nodes']['RU']['transaction']['operation_id'] = receipt['operation_id']
        transaction = receipt['nodes']['RU']['transaction']
        checksum = core.digest(core.canonical({key: value for key, value in transaction.items() if key != 'sha256'}))
        transaction['sha256'] = checksum
        receipt['transaction_sha256'] = checksum
        receipt['nodes']['RU']['transaction_binding']['sha256'] = checksum
    machine.backend.state['scheduled'] = receipt
    machine.backend.save()


def advance(machine, now, target):
    while adapter.STAGES[len(machine.state['steps'])] != target:
        stage = adapter.STAGES[len(machine.state['steps'])]
        if stage == 'OBSERVE_SCHEDULED_SERVICES':
            inject_scheduled(machine, now)
        machine.step(now + len(machine.state['steps']))


def test_expired_inventory_after_switch_ack_loss_restores_own_holds(scenario):
    machine, now = scenario
    advance(machine, now, 'SWITCH_CONSUMERS')
    switched = machine.inventory['started_at'] + 119
    with pytest.raises(TimeoutError):
        machine.step(switched, lose_ack=True)
    restarted = adapter.Adapter(adapter.IsolatedBackend(machine.backend.root), machine.previous,
                                machine.candidate, machine.inventory, switched + 2)
    assert restarted.recover(switched + 1)['outcome'] == 'APPLIED'
    restarted.step(switched + 2)
    restarted.step(switched + 3)
    assert restarted.backend.state['holds'] == {}
    assert restarted.backend.state['timers'] == restarted.backend.state['initial_timers']
    assert restarted.state['readback']['observed_at'] == switched + 3
    assert restarted.inventory['expires_at'] == machine.inventory['started_at'] + 120


@pytest.mark.parametrize('delay', [120, 900, 10800])
def test_delayed_scheduled_receipt_survives_restart_without_effect_replay(scenario, delay):
    machine, now = scenario
    advance(machine, now, 'OBSERVE_SCHEDULED_SERVICES')
    effects = copy.deepcopy(machine.backend.state['effects'])
    assert machine.step(now + 20)['outcome'] == 'WAITING'
    restarted = adapter.Adapter(adapter.IsolatedBackend(machine.backend.root), machine.previous,
                                machine.candidate, machine.inventory, now + delay)
    assert restarted.step(now + delay)['outcome'] == 'WAITING'
    inject_scheduled(restarted, now)
    assert restarted.step(now + delay)['outcome'] == 'OBSERVED'
    restarted.step(now + delay)
    restarted.step(now + delay)
    assert restarted.state['status'] == 'ISOLATED_ACCEPTED'
    assert {key: value for key, value in restarted.backend.state['effects'].items()
            if key != 'ACCEPT_NEW_GENERATION'} == effects


def test_recover_obeys_independent_writer_flock(scenario):
    machine, now = scenario
    advance(machine, now, 'PREPARE_NEW_GENERATION')
    with pytest.raises(TimeoutError):
        machine.step(now, lose_ack=True)
    before = machine.path.read_bytes()
    with (machine.backend.root / 'writer.lock').open('a') as other_descriptor:
        fcntl.flock(other_descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            machine.recover(now + 30)
        assert machine.path.read_bytes() == before
    assert machine.recover(now + 30)['outcome'] == 'APPLIED'


@pytest.mark.parametrize('defect', ['noop', 'old', 'future', 'foreign', 'incomplete', 'crl', 'sequence',
    'uncommitted', 'owner', 'unclean', 'expired', 'untrusted', 'missing', 'reused_transaction',
    'transaction_operation', 'transaction_mode', 'malformed', 'corrupt_hash', 'stale_material', 'old_node'])
def test_waiting_rejects_invalid_scheduled_evidence(scenario, defect):
    machine, now = scenario
    advance(machine, now, 'OBSERVE_SCHEDULED_SERVICES')
    assert machine.step(now + 30)['outcome'] == 'WAITING'
    inject_scheduled(machine, now)
    receipt = machine.backend.state['scheduled']
    if defect == 'noop':
        receipt['result'] = 'NOOP'
    elif defect == 'old':
        receipt['operation_id'] = machine.inventory['health']['operation_id']
    elif defect == 'future':
        receipt['observed_at'] = now + 1000
    elif defect == 'foreign':
        receipt['binding_operation'] = machine.previous['operation']
    elif defect == 'incomplete':
        del receipt['nodes']['NL2']
    elif defect in ('crl', 'sequence', 'expired', 'untrusted'):
        material = receipt['nodes']['NL1']['material']
        key, value = {'crl': ('crl_sha256', 'f'*64), 'sequence': ('crl_sequence', 1),
                      'expired': ('leaf_expires_at', now), 'untrusted': ('trust_anchor_verified', False)}[defect]
        material[key] = value
    elif defect == 'uncommitted':
        receipt['nodes']['RU']['transaction']['state'] = 'PREPARED'
    elif defect == 'owner':
        receipt['nodes']['NL1']['owner'] = 'foreign-operation'
    elif defect == 'unclean':
        receipt['nodes']['NL2']['terminal']['result'] = 'COMMITTED'
    elif defect == 'missing':
        del receipt['nodes']['RU']['transaction']
    elif defect == 'reused_transaction':
        checksum = machine.inventory['health']['transaction_sha256']
        receipt['transaction_sha256'] = checksum
        receipt['nodes']['RU']['transaction']['sha256'] = checksum
        receipt['nodes']['RU']['transaction_binding']['sha256'] = checksum
    elif defect == 'transaction_operation':
        receipt['nodes']['RU']['transaction']['operation_id'] = machine.previous['operation']
    elif defect == 'transaction_mode':
        receipt['nodes']['RU']['transaction_binding']['mode'] = 0o666
    elif defect == 'corrupt_hash':
        for node in receipt['nodes'].values():
            node['material']['crl_sha256'] = 'corrupt'
    elif defect == 'stale_material':
        for node in receipt['nodes'].values():
            node['material']['crl_sequence'] -= 1
    elif defect == 'old_node':
        receipt['nodes']['NL1']['observed_at'] = machine.backend.state['switch_at'] - 1
    elif defect == 'malformed':
        machine.backend.state['scheduled'] = 'corrupt'
    machine.backend.save()
    effects = copy.deepcopy(machine.backend.state['effects'])
    with pytest.raises(core.Rejected):
        machine.recover(now + 900)
    assert machine.state['status'] == 'WAITING'
    assert not machine.backend.state['accepted']
    assert machine.backend.state['effects'] == effects


@pytest.mark.parametrize('defect', ['bindings', 'foreign_hold', 'active_hold', 'missing_hold',
    'component', 'mode', 'route', 'launcher', 'operation', 'writer', 'owner', 'mounts'])
def test_post_switch_contradictions_require_explicit_reconciliation(scenario, defect):
    machine, now = scenario
    advance(machine, now, 'SWITCH_CONSUMERS')
    switched = machine.inventory['started_at'] + 119
    with pytest.raises(TimeoutError):
        machine.step(switched, lose_ack=True)
    state = machine.backend.state
    if defect == 'bindings':
        state['bindings']['http'] = machine.previous['operation']
    elif defect == 'foreign_hold':
        state['holds'][next(iter(state['holds']))] = 'foreign-operation'
    elif defect == 'active_hold':
        state['timers'][next(iter(state['holds']))] = 'active'
    elif defect == 'missing_hold':
        state['holds'].pop(next(iter(state['holds'])))
    elif defect == 'component':
        next((machine.backend.root/'components').iterdir()).write_bytes(b'changed')
    elif defect == 'mode':
        next((machine.backend.root/'components').iterdir()).chmod(0o644)
    elif defect == 'route':
        state['route']['operation'] = machine.previous['operation']
    elif defect == 'launcher':
        state['launcher']['enabled'] = True
    elif defect == 'operation':
        state['effects']['SWITCH_CONSUMERS']['operation'] = machine.previous['operation']
    elif defect == 'writer':
        state['writer'] = 'NL1'
    elif defect == 'owner':
        state['inventory']['owner']['owner']['MainPID'] = '99999'
    elif defect == 'mounts':
        state['consumer_units'][adapter.UNITS['http']]['BindPaths'] += ' /foreign:/foreign'
    machine.backend.save()
    timers = copy.deepcopy(state['timers'])
    with pytest.raises(core.Rejected):
        machine.recover(switched + 2)
    assert machine.state['status'] == 'RECONCILIATION_REQUIRED'
    assert machine.backend.state['timers'] == timers
    assert not machine.rollback_contract()['automatic_rollback']
    with pytest.raises(core.Rejected, match='NO_REPLAY'):
        machine.step(switched + 3)


def test_legacy_readonly_unknown_becomes_pollable_waiting(scenario):
    machine, now = scenario
    advance(machine, now, 'OBSERVE_SCHEDULED_SERVICES')
    machine.state['steps'].append(dict(stage='OBSERVE_SCHEDULED_SERVICES', outcome='INTENT'))
    machine.state['status'] = 'UNKNOWN'
    adapter.atomic(machine.path, machine.state)
    assert machine.recover(now + 900)['outcome'] == 'WAITING'
    inject_scheduled(machine, now)
    assert machine.recover(now + 901)['outcome'] == 'OBSERVED'


def test_waiting_and_constructor_share_writer_lock(scenario):
    machine, now = scenario
    advance(machine, now, 'OBSERVE_SCHEDULED_SERVICES')
    machine.step(now + 30)
    before = machine.path.read_bytes()
    with (machine.backend.root/'writer.lock').open('a') as other_descriptor:
        fcntl.flock(other_descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for action in (lambda: machine.step(now + 900), lambda: machine.recover(now + 900),
                       lambda: adapter.Adapter(machine.backend, machine.previous, machine.candidate,
                                               machine.inventory, now + 900)):
            with pytest.raises(BlockingIOError):
                action()
            assert machine.path.read_bytes() == before


def test_missing_receipt_after_verification_cannot_accept(scenario):
    machine, now = scenario
    advance(machine, now, 'ACCEPT_NEW_GENERATION')
    machine.backend.state['scheduled'] = None
    machine.backend.save()
    with pytest.raises(core.Rejected, match='FRESH_SCHEDULED'):
        machine.step(now + 30)
    assert not machine.backend.state['accepted']
    assert machine.state['status'] == 'UNKNOWN'
    assert machine.recover(now + 31)['outcome'] == 'UNKNOWN'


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
    machine.step(now + 30)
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
        machine.step(now + 30, lose_ack=True)
    assert machine.state['status'] == 'UNKNOWN'
    restarted = adapter.Adapter(machine.backend, machine.previous, machine.candidate, machine.inventory, now)
    with pytest.raises(core.Rejected, match='NO_REPLAY'):
        restarted.step(now)
    before = len(machine.backend.state['effects'])
    assert restarted.recover(now + 31)['outcome'] == 'APPLIED'
    assert len(machine.backend.state['effects']) == before
    with pytest.raises(core.Rejected, match='REPLAY'):
        machine.backend.execute(stage, machine.previous, machine.candidate, now + 30)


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
    assert machine.recover(now + 30)['outcome'] == 'UNKNOWN'
    assert not machine.rollback_contract()['cleanup_allowed']


def test_old_scheduled_receipt_is_not_success(scenario):
    machine, now = scenario
    advance(machine, now, 'OBSERVE_SCHEDULED_SERVICES')
    inject_scheduled(machine, now, old=True)
    with pytest.raises(core.Rejected, match='FRESH_SCHEDULED'):
        machine.step(now + 30)
    assert not machine.backend.state['accepted']


def test_foreign_timer_hold_is_not_restored(scenario):
    machine, now = scenario
    advance(machine, now, 'RESTORE_OWN_TIMERS')
    machine.backend.state['holds']['foreign.timer'] = 'other-operation'
    machine.backend.state['timers']['foreign.timer'] = 'inactive'
    machine.backend.save()
    with pytest.raises(core.Rejected, match='TIMER_RECONCILIATION_REQUIRED'):
        machine.step(now + 30)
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
    machine.step(now + 30)


def test_unknown_before_effect_has_no_automatic_replay(scenario):
    machine, now = scenario
    advance(machine, now, 'STAGE_NEW_ROUTE')
    machine.state['steps'].append(dict(stage='STAGE_NEW_ROUTE', outcome='INTENT'))
    machine.state['status'] = 'UNKNOWN'
    adapter.atomic(machine.path, machine.state)
    restarted = adapter.Adapter(machine.backend, machine.previous, machine.candidate, machine.inventory, now)
    assert restarted.recover(now + 30)['outcome'] == 'UNKNOWN'
    with pytest.raises(core.Rejected, match='NO_REPLAY'):
        restarted.step(now)


def test_partial_switch_lost_ack_remains_partial(scenario):
    machine, now = scenario
    advance(machine, now, 'SWITCH_CONSUMERS')
    with pytest.raises(TimeoutError):
        machine.step(now, partial_switch=True, lose_ack=True)
    assert machine.recover(now + 30)['outcome'] == 'PARTIAL'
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
