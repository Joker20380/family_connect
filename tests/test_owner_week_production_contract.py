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
from scripts import owner_week_transition_evidence as transition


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


def causal_material_fixture(scenario):
    health = copy.deepcopy(scenario['raw']['health'])
    health['nodes']['NL2']['observed_at'] = health['observed_at'] + 1
    duration = (health['observed_at'] - health['started_at'] + 1) * 1000000000
    health['reader_clock'] = dict(boot_id='aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        started_monotonic_ns=1000000000, finished_elapsed_ns=duration)
    health['authenticated_reads'] = {node: dict(node=node, response_sha256=contract.sha(value),
        started_at=health['started_at'], finished_at=health['observed_at'],
        started_elapsed_ns=0, finished_elapsed_ns=duration - 1)
        for node, value in health['nodes'].items()}
    return health


def test_offline_material_uses_authenticated_local_intervals_not_remote_wall_order(scenario):
    health = causal_material_fixture(scenario)
    original = copy.deepcopy(health)
    contract.verify_material(health, scenario['now'])
    assert health == original


@pytest.mark.parametrize('changed', ['missing', 'hash', 'node', 'wall', 'elapsed', 'duration', 'clock'])
def test_offline_material_refuses_unbound_or_invalid_causal_read(scenario, changed):
    health = causal_material_fixture(scenario)
    reading = health['authenticated_reads']['NL2']
    if changed == 'missing':
        del health['authenticated_reads']['NL2']
    elif changed == 'hash':
        reading['response_sha256'] = '0' * 64
    elif changed == 'node':
        reading['node'] = 'NL1'
    elif changed == 'wall':
        reading['finished_at'] = health['observed_at'] + 1
    elif changed == 'elapsed':
        reading['finished_elapsed_ns'] = health['reader_clock']['finished_elapsed_ns'] + 1
    elif changed == 'duration':
        health['reader_clock']['finished_elapsed_ns'] = 180000000000
    else:
        health['reader_clock']['boot_id'] = 'foreign'
    with pytest.raises(core.Rejected, match='MATERIAL_AUTHENTICATED_READ'):
        contract.verify_material(health, scenario['now'])


def test_offline_disposable_baseline_inventory_does_not_invent_predecessor_login(scenario):
    from dataclasses import replace
    descriptor = dict(scenario['previous'].descriptor.value,
        acceptance_scope='DISPOSABLE_NATIVE_BASELINE_NOT_ACCEPTED_GENERATION')
    previous = replace(scenario['previous'], descriptor=contract.FrozenDocument.freeze(descriptor),
                       origin='DISPOSABLE_BASELINE')
    plan = contract.issue_candidate(previous, scenario['plan'].value['created_at'],
        scenario['plan'].value['operation'], scenario['plan'].value['generation']['ports'],
        scenario['raw']['RU']['units'], scenario['tools'], scenario['root'])
    raw = copy.deepcopy(scenario['raw'])
    raw.update(candidate_sha256=contract.sha(plan.value['generation']), predecessor_sha256=previous.descriptor.sha256)
    raw['owner']['launcher'] = dict(acceptance='NOT_CLAIMED_BY_FINITE_PREDECESSOR', installed=False)
    final = contract.bind_collector_inventory(raw, plan, previous)
    contract.validate_final_inventory(final, plan, previous, evidence(raw), scenario['now'])
    raw['owner']['launcher']['installed'] = True
    with pytest.raises(contract.Rejected, match='FINITE_PREDECESSOR_LOGIN_SCOPE'):
        contract.validate_final_inventory(contract.bind_collector_inventory(raw, plan, previous),
            plan, previous, evidence(raw), scenario['now'])


def validate_raw(scenario, raw, now=None):
    final = contract.bind_collector_inventory(raw, scenario['plan'], scenario['previous'])
    return contract.validate_final_inventory(final, scenario['plan'], scenario['previous'], evidence(raw),
                                             scenario['now'] if now is None else now)


def reseal(terminal):
    terminal['intent_sha256'] = contract.sha(terminal['intent'])
    terminal['terminal_sha256'] = contract.sha({key: value for key, value in terminal.items()
        if key not in ('terminal_sha256', 'read_at')})


def resource_facts(spec, operation, scenario):
    facts = copy.deepcopy(spec)
    if spec['category'] != 'ports':
        facts.update(gid=os.getegid() if spec['host'] == 'OWNER' else 0, inode=1234,
                     content_sha256=contract.sha(spec))
        if spec.get('approved_files'):
            facts['content_sha256'] = (spec['approved_files'][spec['path']]['sha256'] if spec['category'] == 'units'
                                       else contract.sha(spec['approved_files']))
    if spec['category'] in ('units', 'sockets'):
        unit = spec['name'] if spec['category'] == 'units' else spec['bound_unit']
        facts['unit_readback'] = dict(id=unit, operation=operation,
            fragment_path=spec['path'] if spec['category'] == 'units' else '/run/systemd/system/' + unit,
            listen_stream=spec['path'],
            invocation_id='offline-resource-invocation', boot_id='offline-boot', load_state='loaded', active_state='active')
        if spec['category'] == 'sockets':
            facts['gid'] = scenario['raw']['route']['sockets'][spec['gid_source']]['gid']
    elif spec['runtime']:
        facts.update(bound_unit='ssh.service', address='127.0.0.1')
        facts['runtime'] = dict(pid=123, start_ticks=456, boot_id='offline-boot', invocation_id='offline-route',
                               socket_inode=567, fd_inode=567, fd_path='/proc/123/fd/7',
                               operation=operation, unit=facts['bound_unit'])
    return facts


def journal_for(scenario, now):
    plan, document = scenario['plan'], admission(scenario)
    catalog = transition.resource_catalog(plan.value['generation'])
    journal = []
    for index, name in enumerate(adapter.STAGES):
        event_at = scenario['now'] + 1 if index <= 10 else now
        expectations = {identity: spec for identity, spec in catalog.items() if spec['stage'] == name}
        intent = dict(operation=plan.value['operation'], plan_sha256=plan.sha256, admission_sha256=document.sha256,
            stage=name, ledger_id=document.sha256, sequence=index * 10 + 1, recorded_at=event_at,
            preserve_sha256=contract.sha(plan.value['cleanup']['preserve']),
            resource_expectations=expectations)
        intent['runtime_units'] = {identity: 'ssh.service' for identity, spec in expectations.items() if spec['category'] == 'ports'}
        terminal = dict(stage=name, operation=plan.value['operation'], plan_sha256=plan.sha256,
            admission_sha256=document.sha256, ledger_id=document.sha256, intent=intent, outcome='APPLIED',
            independent_readback=True, evidence_sha256=contract.sha([plan.sha256, name]),
            effect_sequence=index * 10 + 4, terminal_sequence=index * 10 + 6,
            effect_at=event_at, terminal_at=event_at, read_at=event_at, observed_at=event_at,
            resources={identity: resource_facts(spec, plan.value['operation'], scenario) for identity, spec in expectations.items()})
        reseal(terminal)
        journal.append(terminal)
    return journal


def current_for(scenario, journal, now):
    plan = scenario['plan']
    stages = {entry['stage']: entry for entry in journal}
    resources, occupied = {}, {category: set() for category in contract.CATEGORIES}
    for identity, spec in transition.resource_catalog(plan.value['generation']).items():
        terminal = stages.get(spec['stage'])
        observed = dict(present=terminal is not None, observed_at=now)
        if terminal:
            observed.update(operation=plan.value['operation'], plan_sha256=plan.sha256,
                terminal_sha256=terminal['terminal_sha256'], intent_sha256=terminal['intent_sha256'],
                facts=copy.deepcopy(terminal['resources'][identity]))
            occupied[spec['category']].add(spec['name'])
        resources[identity] = observed
    return dict(predecessor=transition.stable_predecessor(scenario['raw']),
        predecessor_sha256=scenario['previous'].descriptor.sha256, resources=resources,
        occupied={category: sorted(entries) for category, entries in occupied.items()}, journal=journal,
        operation=plan.value['operation'], plan_sha256=plan.sha256, bindings=plan.value['consumer_bindings'],
        authority='UNCHANGED_RU_ONLY', unresolved_intents=[], owner_invocation='offline-new-owner', observed_at=now,
        own_holds=stages.get('SWITCH_CONSUMERS', {}).get('timer_holds', {}))


def switch_for(scenario, terminal, bindings=None):
    plan, document = scenario['plan'], admission(scenario)
    bindings = bindings or dict.fromkeys(adapter.CONSUMERS, plan.value['operation'])
    independent = dict(bindings=bindings, operation=plan.value['operation'], plan_sha256=plan.sha256,
                       admission_sha256=document.sha256, invocation_id='offline-switch')
    return dict(**independent, independent=copy.deepcopy(independent), acknowledged=True,
                old_operation=scenario['previous'].descriptor.value['operation'], terminal=terminal)


def execution_evidence(receipt):
    records = dict(launcher=receipt['scheduled_execution']['launcher'], child=receipt['scheduled_execution']['child'],
                   strict=receipt['strict_execution'])
    return tuple(transition.ExecutionObservation(scope=contract.SCOPE, role=role,
        admission_sha256=receipt['admission_sha256'], source_sha256=contract.RUNTIME14 if role != 'strict' else core.TOOL_HASHES['fc_week_verify.py'],
        result_sha256=contract.sha(receipt['scheduled']) if role == 'strict' else receipt['scheduled']['transaction_sha256'],
        exit_code=0, **record) for role, record in records.items())


def receipt_for(scenario, plan=None, previous=None, now=None):
    plan = plan or scenario['plan']
    previous = previous or scenario['previous']
    now = now or scenario['now'] + 4
    operation = plan.value['operation']
    scheduled = copy.deepcopy(scenario['raw']['health'])
    scheduled.update(operation_id='scheduled-offline-' + operation, binding_operation=operation,
                     started_at=now - 1, observed_at=now)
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
    journal = journal_for(scenario, now)
    stages = {entry['stage']: entry for entry in journal}
    document = admission(scenario)
    switch = switch_for(scenario, stages['SWITCH_CONSUMERS'])
    restore = stages['RESTORE_OWN_TIMERS']
    pairs = {}
    originals = {adapter.UNITS[name].replace('.service', '.timer'): dict(active_state='active',
        unit_file_state='enabled-runtime' if index == 0 else 'disabled') for index, name in enumerate(('renewal', 'directory'))}
    stages['SWITCH_CONSUMERS']['intent']['timer_originals'] = originals
    reseal(stages['SWITCH_CONSUMERS'])
    for index, name in enumerate(('renewal', 'directory')):
        timer = adapter.UNITS[name].replace('.service', '.timer')
        original = dict(active_state='active', unit_file_state='enabled-runtime' if index == 0 else 'disabled')
        pairs[timer] = dict(timer=timer, operation=operation, admission_sha256=document.sha256, original=original,
            hold=dict(operation=operation, plan_sha256=plan.sha256, admission_sha256=document.sha256,
                intent_sha256=stages['SWITCH_CONSUMERS']['intent_sha256'], original_sha256=contract.sha(original),
                independent_readback=True, state='held', sequence=stages['SWITCH_CONSUMERS']['intent']['sequence'] + index + 1),
            restore=dict(sequence=restore['effect_sequence'], effect_at=restore['effect_at'], terminal_sha256=restore['terminal_sha256']),
            final=dict(**original, sequence=restore['terminal_sequence'], independent_readback=True,
                       invocation_id='offline-timer-' + name, observed_at=restore['effect_at']))
    stages['SWITCH_CONSUMERS']['timer_holds'] = {timer: pair['hold'] for timer, pair in pairs.items()}
    restore['timer_restorations'] = {timer: pair['final'] for timer, pair in pairs.items()}
    reseal(stages['SWITCH_CONSUMERS'])
    reseal(restore)
    for pair in pairs.values():
        pair['restore']['terminal_sha256'] = restore['terminal_sha256']
    process = dict(operation=scheduled['operation_id'], invocation_id='offline-scheduled', boot_id='offline-boot',
                   started_at=now - 2, finished_at=now - 1)
    scheduled_execution = dict(trigger='NATURAL_TIMER', manual=False, operation=scheduled['operation_id'],
        binding_operation=operation, bindings=plan.value['consumer_bindings'], admission_sha256=document.sha256,
        dispatch_sequence=restore['terminal_sequence'] + 1, operation_started_at=now - 2, operation_finished_at=now - 1,
        launcher=dict(**process, pid=234, parent_pid=1, entrypoint='run_serialized_renewal.main'),
        child=dict(**process, pid=235, parent_pid=234, entrypoint='credential_controller.main'))
    strict_execution = dict(operation=scheduled['operation_id'], invocation_id='offline-strict', boot_id='offline-verifier-boot',
        started_at=scheduled['started_at'], finished_at=scheduled['observed_at'], pid=456, parent_pid=1,
        entrypoint='fc_week_verify.strict_verify_current')
    return dict(schema=contract.RECEIPT_SCHEMA, scope=contract.SCOPE, execution_authorization='NONE',
        operation=operation, plan_sha256=plan.sha256, predecessor_sha256=previous.descriptor.sha256,
        lineage=list(previous.lineage) + [operation], unresolved_intents=[], unknown=[],
        stages=stages, journal=journal, switch=switch, admission_sha256=document.sha256,
        stage_readbacks={name: current_for(scenario, journal[:index], stages[name]['effect_at'])
                        for index, name in enumerate(adapter.STAGES)},
        inventory_sha256=contract.sha(scenario['final']), bindings=plan.value['consumer_bindings'],
        scheduled_execution=scheduled_execution, strict_execution=strict_execution,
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
        timers=dict(operation=operation, restored=True, pairs=pairs, own_holds=[adapter.UNITS[name].replace('.service', '.timer')
                    for name in ('renewal', 'directory')], remaining_own_holds=[], foreign_holds_unchanged=True,
                    evidence_sha256='4' * 64),
        authority=dict(writer='RU', signer='RU', unchanged=True, predecessor_sha256=previous.descriptor.sha256),
        preserved_resources=plan.value['cleanup']['preserve'],
        preservation=dict(verified=True, resources_sha256=contract.sha(plan.value['cleanup']['preserve']),
                          authority_unchanged=True, evidence_sha256='5' * 64),
        switched_at=stages['SWITCH_CONSUMERS']['effect_at'], scheduled=scheduled)


def accept(scenario, receipt, plan=None, previous=None, now=None, baseline=None):
    assert baseline is None, 'Baseline must come only from the admitted inventory'
    return contract.load_accepted_generation(receipt, plan or scenario['plan'], previous or scenario['previous'],
        scenario['final'], admission(scenario), evidence(scenario['raw']),
        contract.OfflineEvidence(contract.sha(receipt), contract.sha(contract.SOURCE_HASHES),
            executions=execution_evidence(receipt) if 'scheduled_execution' in receipt else ()),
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


def test_offline_candidate_binds_qualification_reference_without_granting_authority(scenario):
    reference = dict(root='/offline-not-physical', files={name: '1' * 64 for name in
        ('native-host-input.json', 'result.json', 'acceptance.json', 'launch.intent.json', 'source/issuance-sources.json')})
    original = scenario['plan'].value
    candidate = contract.issue_candidate(scenario['previous'], original['created_at'], original['operation'],
        original['generation']['ports'], scenario['raw']['RU']['units'], scenario['tools'], scenario['root'],
        qualification=reference)
    assert candidate.sha256 != scenario['plan'].sha256
    assert candidate.value['execution_authorization'] == 'NONE'
    checked = contract.validate_candidate(candidate, scenario['previous'], scenario['tools'], scenario['root'])
    assert checked['physical_qualification'] == reference
    reference['root'] = '/offline/../foreign'
    with pytest.raises(core.Rejected, match='QUALIFICATION_REFERENCE_PATH'):
        contract.issue_candidate(scenario['previous'], original['created_at'], original['operation'],
            original['generation']['ports'], scenario['raw']['RU']['units'], scenario['tools'], scenario['root'],
            qualification=reference)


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


@pytest.mark.parametrize('defect', [None, 'digest', 'node', 'future_receipt', 'expired', 'reversed', 'boolean'])
@pytest.mark.parametrize('section', ['NL_inventory', 'observation'])
def test_authenticated_receipt_uses_collector_clock_not_gateway_wall_clock(scenario, defect, section):
    raw = copy.deepcopy(scenario['raw'])
    observed = raw['NL_inventory']['NL2'] if section == 'NL_inventory' else raw['observation']['nodes']['NL2']
    observed['observed_at'] = raw['finished_at'] + 1
    if section == 'observation':
        observed['finished_at'] = observed['observed_at'] + 1
    proof = dict(node='NL2', response_sha256=contract.sha(observed), started_at=raw['started_at'],
        finished_at=raw['finished_at'], started_elapsed_ns=1, finished_elapsed_ns=2)
    raw['authenticated_reads'] = [proof]
    raw['collection_elapsed_ns'] = 3
    if defect == 'digest': proof['response_sha256'] = '0' * 64
    elif defect == 'node': proof['node'] = 'NL1'
    elif defect == 'future_receipt': proof['finished_at'] += 1
    elif defect == 'expired': raw['collection_elapsed_ns'] = 120_000_000_000
    elif defect == 'reversed': proof['started_elapsed_ns'] = 4
    elif defect == 'boolean': proof['finished_elapsed_ns'] = True
    if defect:
        with pytest.raises(contract.Rejected):
            validate_raw(scenario, raw)
    else:
        validate_raw(scenario, raw)
        assert observed['observed_at'] == raw['finished_at'] + 1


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
    switch = receipt_for(scenario)['switch']
    current = dict(operation=scenario['plan'].value['operation'], plan_sha256=scenario['plan'].sha256,
        bindings=scenario['plan'].value['consumer_bindings'], authority='UNCHANGED_RU_ONLY',
        unresolved_intents=[], owner_invocation='new-independent-offline-owner', observed_at=now)
    current.update(current_for(scenario, receipt_for(scenario)['journal'][:11], now))
    contract.check_stage_boundary('OBSERVE_SCHEDULED_SERVICES', document, scenario['plan'], scenario['final'],
                                 scenario['previous'], now, current, switch)
    with pytest.raises(contract.Rejected):
        contract.check_stage_boundary('SWITCH_CONSUMERS', document, scenario['plan'], scenario['final'],
                                     scenario['previous'], now, {})
    switch['terminal']['outcome'] = 'UNKNOWN'
    with pytest.raises(contract.Rejected):
        contract.check_stage_boundary('RESTORE_OWN_TIMERS', document, scenario['plan'], scenario['final'],
                                     scenario['previous'], now, {}, switch)


@pytest.mark.parametrize('kind', ['port_other_operation', 'owner_invocation'])
def test_resource_drift_requires_independent_recheck(scenario, kind):
    raw = copy.deepcopy(scenario['raw'])
    if kind == 'owner_invocation': raw['owner']['owner']['InvocationID'] = 'new-owner'
    else: raw['occupied']['ports'] = [50212]
    current = current_for(scenario, [], scenario['now'])
    current['predecessor'] = transition.stable_predecessor(raw)
    current['occupied'] = raw['occupied']
    with pytest.raises(contract.Rejected):
        contract.check_stage_boundary('SWITCH_CONSUMERS', admission(scenario), scenario['plan'], scenario['final'],
                                     scenario['previous'], scenario['now'], current)


def test_switch_states_lost_ack_and_expiry(scenario):
    old, new = scenario['previous'].descriptor.value['operation'], scenario['plan'].value['operation']
    receipt = receipt_for(scenario)['switch']
    def classify(bindings, outcome):
        receipt['terminal']['outcome'] = outcome
        reseal(receipt['terminal'])
        receipt['bindings'] = bindings
        receipt['independent']['bindings'] = bindings
        return contract.classify_switch(bindings, old, new, True, receipt, scenario['plan'], admission(scenario), receipt['independent'])
    bindings = dict.fromkeys(adapter.CONSUMERS, old)
    assert classify(bindings, 'NOT_APPLIED') == contract.Phase.PRE_SWITCH
    bindings['http'] = new
    assert classify(bindings, 'PARTIAL') == contract.Phase.PARTIAL_SWITCH
    bindings = dict.fromkeys(adapter.CONSUMERS, new)
    assert contract.classify_switch(bindings, old, new, False) == contract.Phase.RECONCILIATION_REQUIRED
    assert classify(bindings, 'APPLIED') == contract.Phase.SWITCHED_NOT_ACCEPTED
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
    raw = copy.deepcopy(scenario['raw'])
    replacements = {old['operation']: new['operation']}
    for role in old['carriers']['roots']:
        replacements[old['carriers']['roots'][role]] = new['carriers']['roots'][role]
    replacements[old['carriers']['load_view']] = new['carriers']['load_view']
    def translate(value):
        if isinstance(value, dict):
            return {translate(key): translate(entry) for key, entry in value.items()}
        if isinstance(value, list):
            return [translate(entry) for entry in value]
        if isinstance(value, str):
            for before, after in replacements.items():
                value = value.replace(before, after)
        return value
    raw = translate(raw)
    raw.update(started_at=created + 1, finished_at=created + 17, expires_at=created + 121,
               candidate_sha256=contract.sha(second_plan.value['generation']), predecessor_sha256=first.descriptor.sha256)
    raw['RU']['files'] = copy.deepcopy(new['carriers']['files'])
    raw['RU']['units'].update(template)
    for role in ('load', 'http'):
        raw['RU']['live_consumers'][adapter.UNITS[role]]['wrapper_sha256'] = new['carriers']['files'][new['carriers']['roots'][role] + '/ssh']['sha256']
    raw['owner']['config_sha256'] = contract.sha(new['owner'])
    raw['owner']['owner']['InvocationID'] = 'next-week-owner'
    raw['owner']['launcher'].update(expires_at=new['expires_at'], owner=copy.deepcopy(raw['owner']['owner']))
    raw['route']['expires_at'] = new['expires_at']
    for grant in raw['grants'].values():
        grant['expires_at'] = new['expires_at']
    raw['health'] = copy.deepcopy(first_receipt['scheduled'])
    fresh = raw['health']
    for cycle in range(1, 50):
        fresh['operation_id'] = 'scheduled-offline-intermediate-' + str(cycle)
        fresh['transaction_sha256'] = contract.sha(['intermediate', cycle])
        for node in fresh['nodes'].values():
            node['operation_id'] = fresh['operation_id']
            node['material']['crl_sequence'] += 1
            node['material']['crl_sha256'] = contract.sha(['crl', cycle])
    fresh.update(started_at=created + 2, observed_at=created + 16, retained_plan_sha256=first.plan_sha256)
    for name, node in fresh['nodes'].items():
        node['observed_at'] = created + 15
        for field in ('authority_expires_at', 'crl_expires_at', 'leaf_expires_at'):
            node['material'][field] = created + 14400
        directories = node['directories'].values() if name == 'RU' else [node['directory']]
        for directory in directories:
            directory['expires_unix'] = created + 14400
    fresh['nodes']['RU']['transaction'].update(operation_id=fresh['operation_id'], sha256=fresh['transaction_sha256'])
    fresh['nodes']['RU']['transaction_binding']['sha256'] = fresh['transaction_sha256']
    raw['observation'].update(current_operation_id=fresh['operation_id'], retained_plan_sha256=first.plan_sha256,
                              retained_route_expires_at=new['expires_at'])
    raw['scheduled']['plan_sha256'] = first.plan_sha256
    for observation in (raw['RU'], *raw['NL_inventory'].values(), raw['route'], *raw['grants'].values(),
                        raw['observation'], raw['scheduled']):
        observation['observed_at'] = created + 16
    for node in raw['observation']['nodes'].values():
        node.update(observed_at=created + 14, finished_at=created + 16)
    next_week = dict(scenario, plan=second_plan, previous=first, raw=raw, now=created + 17,
                     final=contract.bind_collector_inventory(raw, second_plan, first))
    second_receipt = receipt_for(next_week)
    second = accept(next_week, second_receipt)
    assert second.lineage == scenario['previous'].lineage + (new['operation'], second_plan.value['operation'])
    assert second.origin == 'OFFLINE_ACCEPTED_GENERATION'
    for category, resources in core.resources(old).items():
        assert resources <= set(second_plan.value['cleanup']['preserve'][category])
    with pytest.raises(contract.Rejected):
        contract.authorize_production(second)
    with pytest.raises(contract.Rejected):
        contract.validate_admission(admission(scenario), second_plan, next_week['final'], first, next_week['now'])
    second_receipt['scheduled'] = first_receipt['scheduled']
    with pytest.raises(contract.Rejected):
        accept(next_week, second_receipt)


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


def test_honest_staged_resources_through_switch_and_original_expiry(scenario):
    receipt = receipt_for(scenario)
    for index, stage in enumerate(adapter.STAGES[:9]):
        now = scenario['now'] + 1
        current = current_for(scenario, receipt['journal'][:index], now)
        assert contract.check_stage_boundary(stage, admission(scenario), scenario['plan'], scenario['final'],
            scenario['previous'], now, current) == contract.SCOPE
        if index > 3:
            assert current['occupied']['ports'] == sorted(scenario['plan'].value['generation']['ports'].values())
    with pytest.raises(contract.Rejected, match='ADMISSION'):
        contract.check_stage_boundary('SWITCH_CONSUMERS', admission(scenario), scenario['plan'], scenario['final'],
            scenario['previous'], scenario['raw']['expires_at'], current)
    assert accept(scenario, receipt).origin == 'OFFLINE_ACCEPTED_GENERATION'


@pytest.mark.parametrize('change', [None, 'unproved', 'foreign', 'missing', 'changed', 'expired', 'other-stage'])
def test_compound_stage_requires_matching_accepted_command_resources(scenario, change):
    stage = 'PREPARE_NEW_GENERATION'
    index = adapter.STAGES.index(stage)
    now = scenario['now'] + 1
    journal = journal_for(scenario, now)[:index]
    current = current_for(scenario, journal, now)
    catalog = transition.resource_catalog(scenario['plan'].value['generation'])
    command_resources = {}
    for identity, spec in catalog.items():
        if spec['host'] == 'NL1' and spec['stage'] == stage:
            facts = resource_facts(spec, scenario['plan'].value['operation'], scenario)
            command_resources[identity] = facts
            current['resources'][identity] = dict(present=True, observed_at=now,
                operation=scenario['plan'].value['operation'], plan_sha256=scenario['plan'].sha256,
                facts=copy.deepcopy(facts))
            current['occupied'][spec['category']].append(spec['name'])
    identity = next(iter(command_resources))
    if change == 'unproved': command_resources = {}
    elif change == 'foreign': current['resources'][identity]['operation'] = 'foreign'
    elif change == 'missing': current['resources'][identity]['present'] = False
    elif change == 'changed': current['resources'][identity]['facts']['inode'] += 1
    elif change == 'expired': now = scenario['raw']['expires_at']
    elif change == 'other-stage': command_resources['OWNER:foreign-resource'] = command_resources[identity]
    if change is not None:
        with pytest.raises(contract.Rejected):
            contract.check_stage_boundary(stage, admission(scenario), scenario['plan'], scenario['final'],
                scenario['previous'], now, current, command_resources=command_resources)
    else:
        assert contract.check_stage_boundary(stage, admission(scenario), scenario['plan'], scenario['final'],
            scenario['previous'], now, current, command_resources=command_resources) == contract.SCOPE
        assert len(current['journal']) == index


def test_native_catalog_uses_real_transient_and_login_paths(scenario):
    generation = scenario['plan'].value['generation']
    catalog = transition.resource_catalog(generation)
    for spec in catalog.values():
        if spec['category'] == 'units' and spec['name'].startswith(generation['paths']['grant_expiry_base']):
            assert spec['path'] == '/run/systemd/transient/' + spec['name']
        if spec['stage'] == 'PREPARE_LOGIN_LAUNCHER':
            config = Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home() / '.config')))
            assert spec['path'] == str(config / 'systemd/user' / spec['name'])
            assert spec['mode'] == 0o600
        if spec['category'] == 'directories' and spec['name'] == generation['paths']['guard_package']:
            assert spec['mode'] == 0o755


@pytest.mark.parametrize('pid,active,valid', [(0, 'inactive', True), (1, 'inactive', False),
    (0, 'active', False), (False, 'inactive', False)])
def test_never_started_owned_unit_needs_zero_pid_not_invented_invocation(scenario, pid, active, valid):
    generation = scenario['plan'].value['generation']
    spec = next(spec for spec in transition.resource_catalog(generation).values()
                if spec['category'] == 'units' and spec['stage'] == 'PREPARE_NEW_GENERATION')
    facts = resource_facts(spec, generation['operation'], scenario)
    facts['unit_readback'].update(invocation_id='', main_pid=pid, active_state=active)
    if valid:
        transition.validate_resource_facts(spec, facts, generation['operation'])
    else:
        with pytest.raises(contract.Rejected, match='UNIT_OWNERSHIP'):
            transition.validate_resource_facts(spec, facts, generation['operation'])


@pytest.mark.parametrize('kind', ['foreign', 'unknown', 'disappeared', 'uid', 'gid', 'mode', 'hash', 'path',
    'pid', 'unit', 'intent', 'terminal', 'occupied_cleared', 'missing', 'replay', 'predecessor'])
def test_staged_resource_negatives(scenario, kind):
    receipt = receipt_for(scenario)
    current = current_for(scenario, receipt['journal'][:4], scenario['now'] + 1)
    identity = next(key for key, value in current['resources'].items() if value['present'] and ':sockets:' in key)
    observed = current['resources'][identity]
    if kind == 'foreign': observed['operation'] = 'another-operation'
    elif kind == 'unknown': observed['plan_sha256'] = '0' * 64
    elif kind == 'disappeared': observed['present'] = False
    elif kind in ('uid', 'gid', 'mode'): observed['facts'][kind] += 1
    elif kind == 'hash': observed['facts']['component_manifest_sha256'] = '0' * 64
    elif kind == 'path': observed['facts']['path'] += '.foreign'
    elif kind == 'pid': observed['facts']['unit_readback']['invocation_id'] = 'foreign'
    elif kind == 'unit': observed['facts']['unit_readback']['id'] = 'foreign'
    elif kind == 'intent': observed['intent_sha256'] = '0' * 64
    elif kind == 'terminal': observed['terminal_sha256'] = '0' * 64
    elif kind == 'occupied_cleared': current['occupied']['ports'] = []
    elif kind == 'missing': del current['resources'][identity]
    elif kind == 'replay': current['journal'].append(receipt['journal'][4])
    else: current['predecessor']['owner']['owner']['InvocationID'] = 'changed'
    with pytest.raises(contract.Rejected):
        contract.check_stage_boundary('VERIFY_NEW_ROUTE', admission(scenario), scenario['plan'], scenario['final'],
            scenario['previous'], scenario['now'] + 1, current)


@pytest.mark.parametrize('ack', [False, None, 'UNKNOWN', 'false', 1, 0, {}, {'ok': False}, [], [True], 1.0, b'true'])
def test_exact_ack_no_truthiness(scenario, ack):
    receipt = receipt_for(scenario)['switch']
    assert contract.classify_switch(receipt['bindings'], receipt['old_operation'], receipt['operation'], ack,
        receipt, scenario['plan'], admission(scenario), receipt['independent']) == contract.Phase.RECONCILIATION_REQUIRED


@pytest.mark.parametrize('kind', ['empty', 'incomplete', 'foreign', 'same', 'terminal', 'durable', 'contradiction', 'intent'])
def test_switch_context_requires_reconciliation(scenario, kind):
    receipt = receipt_for(scenario)['switch']
    if kind == 'empty': receipt['bindings'] = {}
    elif kind == 'incomplete': del receipt['bindings']['http']
    elif kind == 'foreign': receipt['operation'] = 'foreign'
    elif kind == 'same': receipt['old_operation'] = receipt['operation']
    elif kind == 'terminal': receipt['terminal']['operation'] = 'foreign'
    elif kind == 'durable': del receipt['terminal']['terminal_sha256']
    elif kind == 'contradiction': receipt['independent']['bindings']['http'] = 'foreign'
    else: del receipt['terminal']['intent']
    assert contract.classify_switch(receipt['bindings'], receipt['old_operation'], scenario['plan'].value['operation'], True,
        receipt, scenario['plan'], admission(scenario), receipt['independent']) == contract.Phase.RECONCILIATION_REQUIRED


@pytest.mark.parametrize('kind', ['duplicate_hold', 'false_hold', 'foreign_hold', 'unit_file_state', 'inactive_timer',
    'restore_before_hold', 'before_admission', 'late_switch', 'reorder', 'duplicate_stage', 'old_baseline',
    'old_admission', 'manual', 'child_pid', 'strict_time', 'strict_hash_only', 'missing_readback'])
def test_end_to_end_new_regressions(scenario, kind):
    receipt = receipt_for(scenario)
    pair = next(iter(receipt['timers']['pairs'].values()))
    if kind == 'duplicate_hold': receipt['timers']['own_holds'].append(receipt['timers']['own_holds'][0])
    elif kind == 'false_hold': pair['hold']['independent_readback'] = False
    elif kind == 'foreign_hold': pair['hold']['operation'] = 'foreign'
    elif kind == 'unit_file_state': pair['final']['unit_file_state'] = 'enabled'
    elif kind == 'inactive_timer': pair['final']['active_state'] = 'inactive'
    elif kind == 'restore_before_hold': pair['restore']['sequence'] = 1
    elif kind == 'before_admission': receipt['journal'][2]['intent']['recorded_at'] = scenario['plan'].value['created_at']
    elif kind == 'late_switch': receipt['switch']['terminal']['effect_at'] = scenario['raw']['expires_at']
    elif kind == 'reorder': receipt['journal'][4]['intent']['sequence'] = 1
    elif kind == 'duplicate_stage': receipt['journal'].append(receipt['journal'][-1])
    elif kind == 'old_baseline':
        for node in receipt['scheduled']['nodes'].values():
            node['material']['crl_sequence'] = scenario['raw']['health']['nodes']['RU']['material']['crl_sequence']
    elif kind == 'old_admission': receipt['admission_sha256'] = '0' * 64
    elif kind == 'manual': receipt['scheduled_execution']['manual'] = True
    elif kind == 'child_pid': receipt['scheduled_execution']['child']['parent_pid'] = 999
    elif kind == 'strict_time': receipt['scheduled']['started_at'] = receipt['switched_at']
    elif kind == 'missing_readback': del receipt['stage_readbacks']['SWITCH_CONSUMERS']
    for terminal in receipt['journal']:
        reseal(terminal)
    if kind == 'strict_hash_only':
        with pytest.raises(contract.Rejected, match='EXECUTION_OBSERVATION_REQUIRED'):
            contract.load_accepted_generation(receipt, scenario['plan'], scenario['previous'], scenario['final'],
                admission(scenario), evidence(scenario['raw']),
                contract.OfflineEvidence(contract.sha(receipt), contract.sha(contract.SOURCE_HASHES)),
                scenario['now'] + 4, scenario['tools'], scenario['root'])
    else:
        with pytest.raises(contract.Rejected):
            accept(scenario, receipt)


def test_late_terminal_read_does_not_change_effect_or_expiry(scenario):
    receipt = receipt_for(scenario)
    later = scenario['now'] + 130
    journal = copy.deepcopy(receipt['journal'])
    for terminal in journal:
        terminal['read_at'] = later
    assert len(transition.verify_journal(journal, scenario['plan'], admission(scenario), later, complete=True)) == 14
    assert contract.validate_confirmed_switch(receipt['switch'], scenario['plan'], admission(scenario),
                                              scenario['previous'], later) == scenario['now'] + 1


def test_predecessor_expires_while_waiting_does_not_revoke_new(scenario):
    later = scenario['previous'].descriptor.value['expires_at'] + 1
    receipt = receipt_for(scenario, now=later)
    assert accept(scenario, receipt, now=later).origin == 'OFFLINE_ACCEPTED_GENERATION'
    assert not contract.recovery_policy(contract.Phase.SWITCHED_NOT_ACCEPTED, scenario['previous'], later)['rollback_possible']


def test_late_switch_cannot_be_hidden_by_late_terminal_read(scenario):
    receipt = receipt_for(scenario)
    switch = receipt['switch']
    switch['terminal']['effect_at'] = scenario['raw']['expires_at']
    switch['terminal']['terminal_at'] = switch['terminal']['effect_at']
    switch['terminal']['read_at'] = switch['terminal']['effect_at'] + 1
    switch['terminal']['observed_at'] = switch['terminal']['read_at']
    reseal(switch['terminal'])
    with pytest.raises(contract.Rejected, match='SWITCH_OUTSIDE_ADMISSION'):
        contract.validate_confirmed_switch(switch, scenario['plan'], admission(scenario), scenario['previous'],
                                          switch['terminal']['read_at'])


def test_missing_original_inventory_and_forged_old_baseline_rejected(scenario):
    receipt = receipt_for(scenario)
    older = copy.deepcopy(scenario['final'])
    for node in older['collector']['health']['nodes'].values():
        node['material']['crl_sequence'] -= 1
    older['collector_sha256'] = contract.sha(older['collector'])
    with pytest.raises(contract.Rejected):
        contract.load_accepted_generation(receipt, scenario['plan'], scenario['previous'], older, admission(scenario),
            evidence(older['collector']), contract.OfflineEvidence(contract.sha(receipt), contract.sha(contract.SOURCE_HASHES),
            executions=execution_evidence(receipt)), scenario['now'] + 4, scenario['tools'], scenario['root'])


@pytest.mark.parametrize('kind', ['foreign_pid', 'foreign_unit', 'fd_inode', 'fd_path'])
def test_port_number_alone_never_proves_runtime_ownership(scenario, kind):
    receipt = receipt_for(scenario)
    current = current_for(scenario, receipt['journal'][:4], scenario['now'] + 1)
    observed = next(value for key, value in current['resources'].items() if ':ports:' in key)
    runtime = observed['facts']['runtime']
    if kind == 'foreign_pid': runtime['pid'] += 1
    elif kind == 'foreign_unit': runtime['unit'] = 'another.service'
    elif kind == 'fd_inode': runtime['fd_inode'] += 1
    else: runtime['fd_path'] = '/proc/999/fd/7'
    with pytest.raises(contract.Rejected):
        contract.check_stage_boundary('VERIFY_NEW_ROUTE', admission(scenario), scenario['plan'], scenario['final'],
            scenario['previous'], scenario['now'] + 1, current)


def test_each_stage_advances_clock_without_clearing_owned_resources(scenario):
    journal = journal_for(scenario, scenario['now'] + 30)
    for index, stage in enumerate(adapter.STAGES[:9]):
        now = scenario['now'] + 2 * index + 1
        current = current_for(scenario, journal[:index], now)
        contract.check_stage_boundary(stage, admission(scenario), scenario['plan'], scenario['final'],
                                      scenario['previous'], now, current)
        entry = journal[index]
        entry['intent']['recorded_at'] = now
        entry.update(effect_at=now, terminal_at=now, observed_at=now, read_at=now)
        reseal(entry)
