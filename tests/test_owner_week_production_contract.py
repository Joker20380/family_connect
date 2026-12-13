import copy
from dataclasses import asdict, replace
import json
import os
from pathlib import Path
import socket
import subprocess

import pytest

from scripts import owner_week_adapter as adapter
from scripts import owner_week_preflight as legacy
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core


@pytest.fixture(autouse=True)
def no_external_effects(monkeypatch):
    calls = []

    def forbidden(*args, **kwargs):
        calls.append(True)
        pytest.fail('External effect attempted')

    monkeypatch.setattr(subprocess, 'Popen', forbidden)
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(os, 'system', forbidden)
    for name in ('posix_spawn', 'posix_spawnp', 'execve', 'execv', 'fork'):
        if hasattr(os, name):
            monkeypatch.setattr(os, name, forbidden)
    yield
    assert calls == []


@pytest.fixture
def scenario():
    names = ('FC_WEEK_SUCCESSOR_TRUST', 'FC_WEEK_SUCCESSOR_TOOLS', 'FC_WEEK_SUCCESSOR_INVENTORY')
    if not all(os.environ.get(name) for name in names):
        pytest.skip('Retained private inputs required; no live collection is permitted')
    trust = json.loads(Path(os.environ[names[0]]).read_bytes())
    inventory = json.loads(Path(os.environ[names[2]]).read_bytes())
    now = inventory['finished_at']
    tools, root = os.environ[names[1]], trust['root']
    previous = contract.load_legacy_predecessor(root, tools, trust, contract.sha(trust), now)
    plan = contract.issue_candidate(previous, inventory['started_at'] - 1,
        'candidate-contract-offline-generation', dict(nl1=50212, nl2=50196), inventory['RU']['units'], tools, root)
    inventory['candidate_sha256'] = contract.sha(plan.value['generation'])
    inventory['predecessor_sha256'] = previous.descriptor.sha256
    final = contract.bind_collector_inventory(inventory, plan, previous)
    return dict(previous=previous, plan=plan, raw=inventory, final=final, now=now, tools=tools, root=root)


def evidence(raw):
    return contract.OfflineEvidence(contract.sha(raw), contract.SOURCE_HASHES['owner_week_preflight.py'])


def admission(scenario):
    return contract.issue_offline_admission(scenario['plan'], scenario['final'], scenario['previous'],
        evidence(scenario['raw']), scenario['now'], scenario['tools'], scenario['root'])


def validate_raw(scenario, raw, now=None):
    final = contract.bind_collector_inventory(raw, scenario['plan'], scenario['previous'])
    return contract.validate_final_inventory(final, scenario['plan'], scenario['previous'], evidence(raw),
                                             scenario['now'] if now is None else now)


def receipt_for(scenario, plan=None, previous=None, now=None):
    plan = plan or scenario['plan']
    previous = previous or scenario['previous']
    now = now or scenario['now'] + 4
    operation = plan.value['operation']
    scheduled = copy.deepcopy(scenario['raw']['health'])
    scheduled.update(operation_id='scheduled-offline-' + operation, binding_operation=operation,
                     started_at=now - 2, observed_at=now - 1)
    scheduled['transaction_sha256'] = core.digest(operation.encode())
    for name, node in scheduled['nodes'].items():
        node.update(operation_id=scheduled['operation_id'], observed_at=now - 1)
        node['material']['crl_sequence'] += len(previous.lineage)
        node['material']['crl_sha256'] = core.digest((operation + '-crl').encode())
        for field in ('authority_expires_at', 'crl_expires_at', 'leaf_expires_at'):
            node['material'][field] = now + 14400
        directories = node['directories'].values() if name == 'RU' else [node['directory']]
        for directory in directories:
            directory['expires_unix'] = now + 14400
    root = scheduled['nodes']['RU']
    root['transaction'].update(operation_id=scheduled['operation_id'], sha256=scheduled['transaction_sha256'])
    root['transaction_binding']['sha256'] = scheduled['transaction_sha256']
    stages = {}
    for index, name in enumerate(adapter.STAGES):
        terminal = dict(stage=name, outcome='APPLIED', operation=operation, plan_sha256=plan.sha256,
                        independent_readback=True, evidence_sha256=contract.sha([operation, name]),
                        observed_at=now - 3 if index <= adapter.STAGES.index('SWITCH_CONSUMERS') else now)
        if name in adapter.EFFECTS:
            intent = contract.build_intent(plan, name, plan.value['created_at'])
            terminal.update(intent_recorded_at=intent.recorded_at, intent_sha256=contract.sha(asdict(intent)))
        stages[name] = terminal
    return dict(schema=contract.RECEIPT_SCHEMA, scope=contract.SCOPE, execution_authorization='NONE',
        operation=operation, plan_sha256=plan.sha256, predecessor_sha256=previous.descriptor.sha256,
        lineage=list(previous.lineage) + [operation], unresolved_intents=[], unknown=[],
        stages=stages, bindings=plan.value['consumer_bindings'],
        owner=dict(operation=operation, actual=True, verified=True, invocation_id='offline-owner', evidence_sha256='1' * 64,
            runtime_sha256=plan.value['generation']['runtime']['sha256'],
            config_sha256=contract.sha(plan.value['generation']['owner']), expires_at=plan.value['forward_expires_at'],
            agent_public_key_sha256=plan.value['generation']['owner']['key']['sha256'], agent_signature_verified=True),
        launcher=dict(operation=operation, actual=True, verified=True, invocation_id='offline-launcher', evidence_sha256='2' * 64,
            config_sha256=contract.sha(plan.value['generation']['login_launcher']),
            unit=plan.value['generation']['login_launcher']['unit'], expires_at=plan.value['forward_expires_at']),
        routes={node: dict(node=node, operation=operation, destination=plan.value['generation']['destinations'][node],
                           port=plan.value['generation']['ports'][node], verified=True, evidence_sha256='3' * 64)
                for node in core.NODES},
        timers=dict(operation=operation, restored=True, own_holds=[adapter.UNITS[name].replace('.service', '.timer')
                    for name in ('renewal', 'directory')], remaining_own_holds=[], foreign_holds_unchanged=True,
                    evidence_sha256='4' * 64),
        authority=dict(writer='RU', signer='RU', unchanged=True, predecessor_sha256=previous.descriptor.sha256),
        preserved_resources=plan.value['cleanup']['preserve'],
        preservation=dict(verified=True, resources_sha256=contract.sha(plan.value['cleanup']['preserve']),
                          authority_unchanged=True, evidence_sha256='5' * 64),
        switched_at=now - 3, scheduled=scheduled)


def accept(scenario, receipt, plan=None, previous=None, now=None, baseline=None):
    return contract.load_accepted_generation(receipt, plan or scenario['plan'], previous or scenario['previous'],
        baseline or scenario['raw']['health'],
        contract.OfflineEvidence(contract.sha(receipt), contract.sha(contract.SOURCE_HASHES)),
        now or scenario['now'] + 4, scenario['tools'], scenario['root'])


@pytest.mark.parametrize('case', ['result', 'finished_at', 'future_finished_at', 'occupied.ports'])
def test_legacy_four_omissions_reproduced_and_new_boundary_rejects(scenario, case):
    raw = copy.deepcopy(scenario['raw'])
    if case == 'future_finished_at':
        raw['finished_at'] = scenario['now'] + 999
    elif case == 'occupied.ports':
        del raw['occupied']['ports']
    else:
        del raw[case]
    legacy.validate_inventory(raw, scenario['previous'].descriptor.value,
                              scenario['plan'].value['generation'], scenario['now'])
    with pytest.raises(contract.Rejected):
        validate_raw(scenario, raw)


def test_candidate_inventory_admission_integrity_and_no_authority(scenario):
    plan = scenario['plan']
    assert contract.validate_candidate(plan, scenario['previous'], scenario['tools'], scenario['root']) == plan.value
    value = plan.value
    assert value['expires_at'] - value['created_at'] == core.WEEK == 604800
    assert value['forward_expires_at'] == value['expires_at'] - 1
    assert value['stop_dispatch_at'] == value['expires_at'] - 30
    assert value['generation']['carriers']['configs']['http']['stop_dispatch_at'] == value['stop_dispatch_at']
    assert value['generation']['approved_helpers'] == scenario['previous'].descriptor.value['approved_helpers']
    assert value['generation']['runtime'] == scenario['previous'].descriptor.value['runtime']
    assert set(value['consumer_bindings']) == set(adapter.CONSUMERS)
    document = admission(scenario)
    contract.validate_admission(document, plan, scenario['final'], scenario['previous'], scenario['now'])
    for record in (plan, document, receipt_for(scenario)):
        with pytest.raises(contract.Rejected, match='PRODUCTION_AUTHORIZATION_NOT_IMPLEMENTED'):
            contract.authorize_production(record)


@pytest.mark.parametrize('age,passes', [(119, True), (120, False)])
def test_inventory_119_120(scenario, age, passes):
    now = scenario['raw']['started_at'] + age
    if passes:
        validate_raw(scenario, scenario['raw'], now)
    else:
        with pytest.raises(contract.Rejected, match='INVENTORY_WINDOW'):
            validate_raw(scenario, scenario['raw'], now)


def test_collection_sixteen_seconds_and_over_120(scenario):
    assert scenario['raw']['finished_at'] - scenario['raw']['started_at'] == 16
    validate_raw(scenario, scenario['raw'])
    raw = copy.deepcopy(scenario['raw'])
    raw['finished_at'] = raw['started_at'] + 121
    with pytest.raises(contract.Rejected, match='INVENTORY_WINDOW'):
        validate_raw(scenario, raw, raw['finished_at'])


@pytest.mark.parametrize('headroom,passes', [(1800, True), (1799, False)])
def test_exact_headroom(scenario, headroom, passes):
    previous = scenario['previous']
    created = previous.descriptor.value['forward_expires_at'] - headroom
    args = (previous, created, 'candidate-headroom-boundary', dict(nl1=50212, nl2=50196),
            scenario['raw']['RU']['units'], scenario['tools'], scenario['root'])
    if passes:
        contract.issue_candidate(*args)
    else:
        with pytest.raises(contract.Rejected, match='INSUFFICIENT_HEADROOM'):
            contract.issue_candidate(*args)


@pytest.mark.parametrize('kind', ['preview', 'production_flag', 'nested_install', 'component_byte', 'unknown_schema',
                                  'swap_gateways', 'same_ports', 'http_deadline', 'writer', 'preservation'])
def test_plan_mutations_fail(scenario, kind):
    value = scenario['plan'].value
    if kind == 'preview':
        value['generation']['simulation_only'] = False
    elif kind == 'production_flag':
        value['generation']['production_apply_allowed'] = True
    elif kind == 'nested_install':
        next(iter(value['generation']['components'].values()))['installation_allowed'] = True
    elif kind == 'component_byte':
        next(iter(value['generation']['components'].values()))['bytes_b64'] += 'AA=='
    elif kind == 'unknown_schema':
        value['schema'] += '-unknown'
    elif kind == 'swap_gateways':
        routes = value['generation']['destinations']
        routes['nl1'], routes['nl2'] = routes['nl2'], routes['nl1']
    elif kind == 'same_ports':
        value['generation']['ports']['nl2'] = value['generation']['ports']['nl1']
    elif kind == 'http_deadline':
        value['stop_dispatch_at'] += 1
    elif kind == 'writer':
        value['writer'] = 'NL1'
    else:
        value['cleanup']['preserve'] = {}
    with pytest.raises(contract.Rejected):
        contract.validate_candidate(contract.FrozenDocument.freeze(value), scenario['previous'], scenario['tools'], scenario['root'])


@pytest.mark.parametrize('kind', ['simulation_parent', 'simulation_only', 'foreign', 'repeat', 'retained'])
def test_predecessor_and_resource_refusals(scenario, kind):
    previous = scenario['previous']
    value = previous.descriptor.value
    operation = 'candidate-contract-another-operation'
    ports = dict(nl1=50212, nl2=50196)
    if kind == 'simulation_parent':
        value['simulation_parent'] = True
    elif kind == 'simulation_only':
        value['simulation_only'] = True
    elif kind == 'foreign':
        value['operation'] = 'foreign-predecessor-operation'
    elif kind == 'repeat':
        operation = previous.lineage[0]
    else:
        ports['nl1'] = value['ports']['nl1']
    previous = replace(previous, descriptor=contract.FrozenDocument.freeze(value))
    with pytest.raises(contract.Rejected):
        contract.issue_candidate(previous, scenario['now'], operation, ports, scenario['raw']['RU']['units'],
                                 scenario['tools'], scenario['root'])


@pytest.mark.parametrize('kind', ['bool_time', 'missing_gateway', 'swap_gateway', 'no_owner', 'agent', 'owner_conflict',
    'no_health', 'active_owner', 'conflicting_crl', 'no_directory', 'route_swap', 'grant', 'occupied', 'missing_category',
    'observations', 'binding', 'result_false', 'no_reservation', 'future_start', 'future_observation', 'stale_binding'])
def test_strict_inventory_negatives(scenario, kind):
    raw = copy.deepcopy(scenario['raw'])
    if kind == 'bool_time': raw['started_at'] = True
    elif kind == 'missing_gateway': del raw['NL_inventory']['NL2']
    elif kind == 'swap_gateway': raw['health']['nodes']['NL2']['node'] = 'NL1'
    elif kind == 'no_owner': del raw['owner']
    elif kind == 'agent': raw['owner']['agent']['public_key_sha256'] = '0' * 64
    elif kind == 'owner_conflict': raw['owner']['launcher']['owner']['InvocationID'] = 'foreign'
    elif kind == 'no_health': del raw['health']
    elif kind == 'active_owner': raw['health']['nodes']['NL1']['owner'] = 'busy'
    elif kind == 'conflicting_crl': raw['health']['nodes']['NL1']['material']['crl_sequence'] += 1
    elif kind == 'no_directory': del raw['health']['nodes']['NL2']['directory']
    elif kind == 'route_swap': raw['route']['sockets']['nl1']['path'] = raw['route']['sockets']['nl2']['path']
    elif kind == 'grant': raw['grants']['NL1']['expires_at'] += 1
    elif kind == 'occupied': raw['RU']['occupied']['ports'].append(50212)
    elif kind == 'missing_category': del raw['NL_inventory']['NL1']['occupied']['directories']
    elif kind == 'observations': raw['observation']['current_operation_id'] = 'foreign'
    elif kind == 'binding': raw['RU']['units'][adapter.UNITS['renewal']]['ExecStart'] += ' changed'
    elif kind == 'result_false': raw['result'] = 'PASS'
    elif kind == 'no_reservation': del raw['reservation']
    elif kind == 'future_start': raw['started_at'] = scenario['now'] + 1
    elif kind == 'future_observation': raw['route']['observed_at'] = scenario['now'] + 1
    else: next(iter(raw['RU']['files'].values()))['sha256'] = '0' * 64
    with pytest.raises(contract.Rejected):
        validate_raw(scenario, raw)


def test_unattested_json_and_intermediate_readback_rejected(scenario):
    with pytest.raises(contract.Rejected):
        contract.validate_final_inventory(scenario['final'], scenario['plan'], scenario['previous'],
            contract.OfflineEvidence('0' * 64, contract.SOURCE_HASHES['owner_week_preflight.py']), scenario['now'])
    with pytest.raises(contract.Rejected):
        contract.validate_final_inventory(scenario['raw'], scenario['plan'], scenario['previous'],
                                          evidence(scenario['raw']), scenario['now'])


@pytest.mark.parametrize('kind', ['inventory_hash', 'plan_hash', 'predecessor_hash', 'scope', 'schema', 'stale', 'premature'])
def test_admission_negatives(scenario, kind):
    document = admission(scenario).value
    field = {'inventory_hash': 'inventory_sha256', 'plan_hash': 'plan_sha256',
             'predecessor_hash': 'predecessor_sha256', 'scope': 'scope', 'schema': 'schema'}.get(kind)
    if field: document[field] = 'foreign'
    if kind == 'premature': document['admitted_at'] = scenario['raw']['started_at']
    now = scenario['raw']['expires_at'] if kind == 'stale' else scenario['now']
    with pytest.raises(contract.Rejected):
        contract.validate_admission(contract.FrozenDocument.freeze(document), scenario['plan'], scenario['final'],
                                     scenario['previous'], now)


@pytest.mark.parametrize('delay', [120, 10800, 12600])
def test_expired_inventory_after_confirmed_switch_allows_readback_only(scenario, delay):
    document = admission(scenario)
    now = scenario['raw']['started_at'] + delay
    switch = dict(operation=scenario['plan'].value['operation'], plan_sha256=scenario['plan'].sha256,
        outcome='APPLIED', bindings=scenario['plan'].value['consumer_bindings'], switched_at=scenario['now'] + 1)
    current = dict(operation=scenario['plan'].value['operation'], plan_sha256=scenario['plan'].sha256,
        bindings=scenario['plan'].value['consumer_bindings'], authority='UNCHANGED_RU_ONLY',
        unresolved_intents=[], owner_invocation='new-independent-offline-owner', observed_at=now)
    contract.check_stage_boundary('OBSERVE_SCHEDULED_SERVICES', document, scenario['plan'], scenario['final'],
                                 scenario['previous'], now, current, switch)
    with pytest.raises(contract.Rejected):
        contract.check_stage_boundary('SWITCH_CONSUMERS', document, scenario['plan'], scenario['final'],
                                     scenario['previous'], now, {})
    switch['outcome'] = 'UNKNOWN'
    with pytest.raises(contract.Rejected):
        contract.check_stage_boundary('RESTORE_OWN_TIMERS', document, scenario['plan'], scenario['final'],
                                     scenario['previous'], now, {}, switch)


@pytest.mark.parametrize('kind', ['port_other_operation', 'owner_invocation'])
def test_resource_drift_requires_independent_recheck(scenario, kind):
    raw = copy.deepcopy(scenario['raw'])
    if kind == 'owner_invocation': raw['owner']['owner']['InvocationID'] = 'new-owner'
    else: raw['occupied']['ports'] = [50212]
    current = dict(fingerprint=adapter.fingerprint(raw), predecessor_sha256=scenario['previous'].descriptor.sha256)
    with pytest.raises(contract.Rejected, match='STATE_DRIFT'):
        contract.check_stage_boundary('SWITCH_CONSUMERS', admission(scenario), scenario['plan'], scenario['final'],
                                     scenario['previous'], scenario['now'], current)


def test_switch_states_lost_ack_and_expiry(scenario):
    old, new = scenario['previous'].descriptor.value['operation'], scenario['plan'].value['operation']
    bindings = dict.fromkeys(adapter.CONSUMERS, old)
    assert contract.classify_switch(bindings, old, new, True) == contract.Phase.PRE_SWITCH
    bindings['http'] = new
    assert contract.classify_switch(bindings, old, new, True) == contract.Phase.PARTIAL_SWITCH
    bindings = dict.fromkeys(adapter.CONSUMERS, new)
    assert contract.classify_switch(bindings, old, new, False) == contract.Phase.RECONCILIATION_REQUIRED
    assert contract.classify_switch(bindings, old, new, True) == contract.Phase.SWITCHED_NOT_ACCEPTED
    expiry = scenario['previous'].descriptor.value['forward_expires_at']
    assert contract.waiting_state(scenario['plan'], scenario['previous'], expiry)['predecessor_expired']
    readback = dict(operation=old, predecessor_sha256=scenario['previous'].descriptor.sha256,
        route_verified=True, materials_current=True, own_resources_verified=True,
        own_holds_verified=True, no_unresolved_intents=True)
    assert contract.recovery_policy(contract.Phase.PRE_SWITCH, scenario['previous'], expiry - 30, readback)['rollback_possible']
    assert not contract.recovery_policy(contract.Phase.PRE_SWITCH, scenario['previous'], expiry - 29, readback)['rollback_possible']
    for phase in contract.Phase:
        policy = contract.recovery_policy(phase, scenario['previous'], expiry)
        assert not policy['rollback_possible'] and not policy['automatic_replay'] and not policy['destructive_cleanup']


@pytest.mark.parametrize('kind', ['foreign_receipt', 'unknown_schema', 'wrong_scope', 'missing_stage', 'UNKNOWN',
    'partial', 'no_owner', 'launcher', 'route_swap', 'route_missing', 'timers', 'authority', 'preservation',
    'noop', 'old_channel', 'old_receipt', 'unresolved', 'false_pass'])
def test_generation_receipt_refusals(scenario, kind):
    receipt = receipt_for(scenario)
    if kind == 'foreign_receipt': receipt['plan_sha256'] = '0' * 64
    elif kind == 'unknown_schema': receipt['schema'] += '-next'
    elif kind == 'wrong_scope': receipt['scope'] = 'PRODUCTION'
    elif kind == 'missing_stage': del receipt['stages']['RESTORE_OWN_TIMERS']
    elif kind == 'UNKNOWN': receipt['stages']['SWITCH_CONSUMERS']['outcome'] = 'UNKNOWN'
    elif kind == 'partial': receipt['bindings']['http']['operation'] = 'OLD'
    elif kind == 'no_owner': del receipt['owner']
    elif kind == 'launcher': receipt['launcher']['actual'] = False
    elif kind == 'route_swap': receipt['routes']['nl2']['port'] = receipt['routes']['nl1']['port']
    elif kind == 'route_missing': del receipt['routes']['nl2']
    elif kind == 'timers': receipt['timers']['restored'] = False
    elif kind == 'authority': del receipt['authority']
    elif kind == 'preservation': receipt['preserved_resources'] = {}
    elif kind == 'noop':
        for node in receipt['scheduled']['nodes'].values(): node['material']['crl_sequence'] -= 1
    elif kind == 'old_channel': receipt['scheduled']['binding_operation'] = scenario['previous'].descriptor.value['operation']
    elif kind == 'old_receipt': receipt['scheduled']['operation_id'] = scenario['raw']['health']['operation_id']
    elif kind == 'unresolved': receipt['unresolved_intents'] = ['pending']
    else: receipt = dict(schema=contract.RECEIPT_SCHEMA, result='PASS')
    with pytest.raises(contract.Rejected):
        accept(scenario, receipt)


def test_accepted_old_new_next_week_preserves_test_provenance(scenario):
    first_receipt = receipt_for(scenario)
    first = accept(scenario, first_receipt)
    template = copy.deepcopy(scenario['raw']['RU']['units'])
    old = scenario['previous'].descriptor.value
    new = first.descriptor.value
    for unit in adapter.UNITS.values():
        for field in ('BindPaths', 'BindReadOnlyPaths'):
            text = template[unit].get(field, '')
            for role in old['carriers']['roots']:
                text = text.replace(old['carriers']['roots'][role], new['carriers']['roots'][role])
            for node in core.NODES:
                text = text.replace(old['paths']['sockets'][node], new['paths']['sockets'][node])
            text = text.replace(old['carriers']['load_view'], new['carriers']['load_view'])
            template[unit][field] = text
    created = new['created_at'] + core.WEEK - 3600
    second_plan = contract.issue_candidate(first, created, 'candidate-contract-next-week',
        dict(nl1=51212, nl2=51196), template, scenario['tools'], scenario['root'])
    second_receipt = receipt_for(scenario, second_plan, first, created + 30)
    second = accept(scenario, second_receipt, second_plan, first, created + 30, first_receipt['scheduled'])
    assert second.lineage == scenario['previous'].lineage + (new['operation'], second_plan.value['operation'])
    assert second.origin == 'OFFLINE_ACCEPTED_GENERATION'
    for category, resources in core.resources(old).items():
        assert resources <= set(second_plan.value['cleanup']['preserve'][category])
    with pytest.raises(contract.Rejected):
        contract.authorize_production(second)


@pytest.mark.parametrize('kind', ['symlink', 'permissions', 'parent', 'hash'])
def test_private_reader_rejects_untrusted_paths(tmp_path, kind):
    tmp_path.chmod(0o700)
    path = tmp_path / 'record.json'
    path.write_text('{}')
    path.chmod(0o600)
    checksum = core.digest(path.read_bytes())
    assert contract.read_private_document(path, checksum) == {}
    if kind == 'symlink':
        linked = tmp_path / 'alias.json'
        linked.symlink_to(path)
        path = linked
    elif kind == 'permissions': path.chmod(0o644)
    elif kind == 'parent': tmp_path.chmod(0o755)
    else: checksum = '0' * 64
    with pytest.raises(contract.Rejected):
        contract.read_private_document(path, checksum)


def test_all_fourteen_typed_stage_contracts_have_no_automatic_replay():
    assert tuple(stage.name for stage in contract.STAGE_CONTRACTS) == adapter.STAGES
    for stage in contract.STAGE_CONTRACTS:
        assert stage.independent_readback and stage.terminal_receipt and not stage.automatic_replay
        assert stage.durable_intent == stage.modifying
        assert stage.unknown == 'RECONCILIATION_REQUIRED'


def test_intent_binds_stage_plan_and_exact_scope(scenario):
    for stage in adapter.EFFECTS:
        intent = contract.build_intent(scenario['plan'], stage, scenario['now'])
        assert intent.stage == stage and intent.plan_sha256 == scenario['plan'].sha256
        assert intent.operation == scenario['plan'].value['operation']
        contract.checksum(intent.scope_sha256)
    with pytest.raises(contract.Rejected):
        contract.build_intent(scenario['plan'], 'LIVE_PREFLIGHT', scenario['now'])


@pytest.mark.parametrize('delay', [10800, 12600])
def test_natural_scheduled_acceptance_after_long_wait(scenario, delay):
    now = scenario['now'] + delay
    receipt = receipt_for(scenario, now=now)
    receipt['switched_at'] = scenario['now'] + 1
    for name in adapter.STAGES[:adapter.STAGES.index('SWITCH_CONSUMERS') + 1]:
        receipt['stages'][name]['observed_at'] = receipt['switched_at']
    accepted = accept(scenario, receipt, now=now)
    assert accepted.origin == 'OFFLINE_ACCEPTED_GENERATION'


@pytest.mark.parametrize('field', ['started_at', 'finished_at', 'expires_at'])
@pytest.mark.parametrize('invalid', [True, False, 1.5, '1797064358', None])
def test_inventory_timestamp_types(scenario, field, invalid):
    raw = copy.deepcopy(scenario['raw'])
    raw[field] = invalid
    with pytest.raises(contract.Rejected):
        validate_raw(scenario, raw)


@pytest.mark.parametrize('kind', ['missing_timer', 'missing_scheduled_timer', 'missing_agent_device', 'missing_preservation_readback',
                                 'false_signature', 'wrong_owner_config', 'wrong_launcher_config'])
def test_missing_deep_evidence_cannot_be_pass(scenario, kind):
    raw = copy.deepcopy(scenario['raw'])
    receipt = receipt_for(scenario)
    if kind == 'missing_timer': del raw['RU']['units'][adapter.UNITS['renewal'].replace('.service', '.timer')]
    elif kind == 'missing_scheduled_timer': del raw['scheduled']['units'][adapter.UNITS['renewal'].replace('.service', '.timer')]
    elif kind == 'missing_agent_device': del raw['owner']['agent']['device']
    elif kind == 'missing_preservation_readback': del receipt['preservation']
    elif kind == 'false_signature': receipt['owner']['agent_signature_verified'] = False
    elif kind == 'wrong_owner_config': receipt['owner']['config_sha256'] = '0' * 64
    else: receipt['launcher']['config_sha256'] = '0' * 64
    with pytest.raises(contract.Rejected):
        if kind in ('missing_timer', 'missing_scheduled_timer', 'missing_agent_device'):
            validate_raw(scenario, raw)
        else:
            accept(scenario, receipt)


@pytest.mark.parametrize('kind', ['missing_intent', 'foreign_intent', 'future_terminal', 'order', 'switch_time'])
def test_durable_stage_receipts_cannot_be_forged_by_pass_marker(scenario, kind):
    receipt = receipt_for(scenario)
    terminal = receipt['stages']['SWITCH_CONSUMERS']
    if kind == 'missing_intent': del terminal['intent_sha256']
    elif kind == 'foreign_intent': terminal['intent_sha256'] = '0' * 64
    elif kind == 'future_terminal': terminal['observed_at'] = scenario['now'] + 999
    elif kind == 'order': receipt['stages']['STAGE_NEW_ROUTE']['observed_at'] = scenario['now'] + 4
    else: receipt['switched_at'] += 1
    with pytest.raises(contract.Rejected):
        accept(scenario, receipt)


def test_timer_holds_require_exact_owned_receipts(scenario):
    plan = scenario['plan']
    holds = {adapter.UNITS[name].replace('.service', '.timer'): dict(
        timer=adapter.UNITS[name].replace('.service', '.timer'), operation=plan.value['operation'],
        plan_sha256=plan.sha256, owned=True, prior_state='active', current_state='held', durable_receipt_sha256='1' * 64)
        for name in ('renewal', 'directory')}
    assert len(contract.verify_own_timer_holds(plan, holds)) == 2
    next(iter(holds.values()))['operation'] = 'foreign'
    with pytest.raises(contract.Rejected):
        contract.verify_own_timer_holds(plan, holds)
