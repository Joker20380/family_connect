"""Offline causal and ownership evidence contracts; no effect implementation."""

from dataclasses import dataclass
from enum import Enum
import os
from pathlib import Path

from scripts import owner_week_adapter as adapter
from scripts import owner_week_preflight as preflight
from scripts import owner_week_successor as core


def sha(value):
    return core.digest(core.canonical(value))


def integer(value):
    core.require(type(value) is int and value >= 0, 'EVENT_INTEGER')
    return value


class ResourceState(str, Enum):
    ABSENT = 'ABSENT'
    VERIFIED_OWN_STAGED = 'VERIFIED_OWN_STAGED'
    FOREIGN = 'FOREIGN'
    UNKNOWN = 'UNKNOWN'


@dataclass(frozen=True)
class ExecutionObservation:
    scope: str
    role: str
    operation: str
    admission_sha256: str
    invocation_id: str
    boot_id: str
    pid: int
    parent_pid: int
    entrypoint: str
    source_sha256: str
    result_sha256: str
    started_at: int
    finished_at: int
    exit_code: int


def resource_catalog(generation):
    paths = generation['paths']
    result = {}
    for category, resources in core.resources(generation).items():
        for resource in sorted(resources):
            stage, host = 'STAGE_NEW_ROUTE', 'RU'
            if category == 'directories' and resource in {*generation['carriers']['roots'].values(), generation['carriers']['load_view']}:
                stage = 'STAGE_CONSUMERS'
            if resource == paths['owner_unit']:
                host = 'OWNER'
            if resource == 'fc-mesh-owner-login-' + generation['operation'] + '.service':
                stage, host = 'PREPARE_LOGIN_LAUNCHER', 'OWNER'
            hosts = [host]
            if resource == paths['grants_audit'] or str(resource).startswith(paths['grant_expiry_base']):
                stage, hosts = 'PREPARE_NEW_GENERATION', ['NL1', 'NL2']
            for scope in hosts:
                identity = scope + ':' + category + ':' + str(resource)
                result[identity] = dict(host=scope, category=category, name=resource, stage=stage,
                    component_manifest_sha256=generation['components_sha256'],
                    runtime=category in ('ports', 'sockets', 'units'))
                if category != 'ports':
                    result[identity].update(path=str(resource) if category != 'units' else '/run/systemd/system/' + str(resource),
                        uid=os.geteuid() if scope == 'OWNER' else 0,
                        mode=0o644 if category == 'units' else 0o660 if category == 'sockets' else 0o700)
                    if category == 'units' and scope == 'OWNER':
                        result[identity]['path'] = '/run/user/' + str(os.geteuid()) + '/systemd/transient/' + str(resource)
                    if category == 'units' and str(resource) in {
                            base + suffix for base in (paths['expiry_base'], paths['grant_expiry_base'])
                            for suffix in ('.service', '.timer')}:
                        result[identity]['path'] = '/run/systemd/transient/' + str(resource)
                    if stage == 'PREPARE_LOGIN_LAUNCHER':
                        config = Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home() / '.config')))
                        core.require(config.is_absolute() and config.resolve() == config, 'LOGIN_CONFIG_PATH')
                        result[identity].update(path=str(config / 'systemd/user' / str(resource)), mode=0o600)
                    if category == 'directories' and resource == paths['guard_package']:
                        result[identity]['mode'] = 0o755
                    if stage == 'STAGE_CONSUMERS' and category == 'directories' and resource in (
                            generation['carriers']['roots']['load'], generation['carriers']['load_view']):
                        result[identity]['mode'] = 0o755
                if category == 'sockets':
                    node = next(node for node, path in paths['sockets'].items() if path == resource)
                    result[identity]['bound_unit'] = paths['socket_units'][node]
                    result[identity]['gid_source'] = node
                if category in ('directories', 'units'):
                    path = result[identity]['path']
                    files = {entry['path']: {key: entry[key] for key in ('sha256', 'mode')}
                             for entry in generation['components'].values()
                             if entry.get('scope', 'RU') == scope and
                             (entry['path'] == path or entry['path'].startswith(path + '/'))}
                    result[identity]['approved_files'] = files
    return result


def stable_predecessor(inventory):
    return dict(owner=inventory['owner'], route={key: value for key, value in inventory['route'].items()
                if key != 'observed_at'}, grants={name: {key: value for key, value in grant.items()
                if key != 'observed_at'} for name, grant in inventory['grants'].items()},
                files=inventory['RU']['files'], bindings={name: {key: (preflight.executable_binding(unit[key])
                if key == 'ExecStart' else unit.get(key))
                for key in ('BindPaths', 'BindReadOnlyPaths', 'ExecStart', 'EnvironmentFiles')}
                for name, unit in inventory['RU']['units'].items() if name.endswith('.service')})


def verify_runtime_intent(intent, generation, resources=None):
    ports = {identity for identity, spec in intent['resource_expectations'].items() if spec['category'] == 'ports'}
    units = intent['runtime_units']
    core.require(set(units) == ports and all(type(unit) is str and unit for unit in units.values()),
                 'RUNTIME_UNIT_INTENT')
    kind = intent.get('runtime_unit_binding')
    core.require(kind in (None, 'OWNER_SESSION_CHAIN_V1'), 'RUNTIME_UNIT_BINDING_UNKNOWN')
    if kind == 'OWNER_SESSION_CHAIN_V1':
        core.require(bool(ports) and units == {identity: generation['paths']['owner_unit'] for identity in ports},
                     'RUNTIME_CONTROLLER_INTENT')
    if resources is not None:
        for identity in ports & resources.keys():
            facts = resources[identity]
            if kind == 'OWNER_SESSION_CHAIN_V1':
                controller = facts['controller']
                core.require(controller['host'] == 'OWNER' and controller['unit'] == units[identity] and
                    controller['config_sha256'] == sha(generation['owner']) and
                    controller['operation'] == generation['operation'] and controller['invocation_id'] and
                    controller['boot_id'] and integer(controller['pid']) > 0 and
                    integer(controller['start_ticks']) > 0 and integer(controller['ssh_pid']) > 0 and
                    integer(controller['ssh_start_ticks']) > 0 and controller['session_token'] ==
                    facts['runtime']['session_token'], 'PORT_CONTROLLER_CHAIN_CHANGED')
            else:
                core.require(facts['runtime']['unit'] == units[identity], 'PORT_UNIT_CHANGED')


def terminal_event(entry):
    if entry.get('event_kind') == 'READ_ONLY_OBSERVATION':
        core.require(entry['stage'] in ('VALIDATE_PREDECESSOR', 'LIVE_PREFLIGHT', 'VERIFY_NEW_ROUTE',
                     'VERIFY_BINDINGS', 'OBSERVE_SCHEDULED_SERVICES', 'VERIFY_CURRENT_MATERIAL') and
                     not {'effect_at', 'effect_sequence', 'effect_time_kind'}.intersection(entry),
                     'READ_ONLY_TERMINAL_HAS_EFFECT')
        return integer(entry['observation_sequence']), integer(entry['observation_at'])
    core.require('event_kind' not in entry, 'UNKNOWN_TERMINAL_EVENT')
    return integer(entry['effect_sequence']), integer(entry['effect_at'])


def verify_journal(journal, plan, admission, now, complete=False):
    value = plan.value
    catalog = resource_catalog(value['generation'])
    preserve_sha256 = sha(value['cleanup']['preserve'])
    names = [entry['stage'] for entry in journal]
    core.require(names == list(adapter.STAGES[:len(names)]) and (not complete or len(names) == len(adapter.STAGES)),
                 'JOURNAL_ORDER_OR_REPLAY')
    previous_seq, previous_effect = 0, admission.value['admitted_at']
    for entry in journal:
        core.require(entry['operation'] == value['operation'] and entry['plan_sha256'] == plan.sha256 and
                     entry['admission_sha256'] == admission.sha256 and entry['outcome'] == 'APPLIED' and
                     entry['independent_readback'] is True, 'JOURNAL_SCOPE_OR_UNKNOWN')
        intent = entry['intent']
        core.require(intent['operation'] == entry['operation'] and intent['plan_sha256'] == plan.sha256 and
                     intent['admission_sha256'] == admission.sha256 and intent['stage'] == entry['stage'] and
                     entry['intent_sha256'] == sha(intent), 'JOURNAL_INTENT_BINDING')
        event_sequence, event_at = terminal_event(entry)
        core.require(previous_seq < integer(intent['sequence']) < event_sequence <
                     integer(entry['terminal_sequence']), 'CAUSAL_SEQUENCE')
        core.require(previous_effect <= integer(intent['recorded_at']) <= event_at <=
                     integer(entry['terminal_at']) <= integer(entry['read_at']) <= now, 'CAUSAL_TIME')
        core.require(intent['ledger_id'] == admission.sha256 and entry['ledger_id'] == admission.sha256,
                     'LEDGER_CLOCK_DOMAIN')
        expected = {identity: spec for identity, spec in catalog.items()
                    if spec['stage'] == entry['stage']}
        core.require(intent['resource_expectations'] == expected and set(entry['resources']) == set(expected) and
                     intent['preserve_sha256'] == preserve_sha256, 'EXACT_STAGE_SCOPE')
        verify_runtime_intent(intent, value['generation'], entry['resources'])
        core.require(entry['terminal_at'] <= integer(entry['observed_at']) <= entry['read_at'], 'OBSERVATION_TIME_CONFLICT')
        core.require(entry['terminal_sha256'] == sha({key: value for key, value in entry.items()
                     if key not in ('terminal_sha256', 'read_at')}), 'DURABLE_TERMINAL_HASH')
        if adapter.STAGES.index(entry['stage']) <= adapter.STAGES.index('SWITCH_CONSUMERS'):
            core.require(event_at < admission.value['expires_at'], 'EFFECT_AFTER_ADMISSION')
        previous_seq, previous_effect = entry['terminal_sequence'], entry['terminal_at']
    return {entry['stage']: entry for entry in journal}


def validate_resource_facts(spec, facts, operation):
    core.require(facts['host'] == spec['host'] and facts['category'] == spec['category'] and
                 facts['name'] == spec['name'] and facts['component_manifest_sha256'] == spec['component_manifest_sha256'],
                 'RESOURCE_IDENTITY')
    if spec['category'] != 'ports':
        for field in ('uid', 'gid', 'mode'):
            integer(facts[field])
        core.require(all(facts[field] == spec[field] for field in ('path', 'uid', 'mode')) and
                     (spec['category'] == 'sockets' or facts['gid'] == (os.getegid() if spec['host'] == 'OWNER' else 0)) and
                     integer(facts['inode']) > 0, 'RESOURCE_METADATA')
    if spec['category'] in ('units', 'directories'):
        core.require(type(facts['content_sha256']) is str and len(facts['content_sha256']) == 64,
                     'RESOURCE_CONTENT_HASH')
        core.require(facts['approved_files'] == spec['approved_files'], 'RESOURCE_APPROVED_FILES')
        if spec['approved_files']:
            expected = (spec['approved_files'][spec['path']]['sha256'] if spec['category'] == 'units'
                        else sha(spec['approved_files']))
            core.require(facts['content_sha256'] == expected, 'RESOURCE_CONTENT_CHANGED')
    if spec['category'] in ('units', 'sockets'):
        unit = facts['unit_readback']
        expected_unit = spec['name'] if spec['category'] == 'units' else spec['bound_unit']
        expected_path = spec['path'] if spec['category'] == 'units' else '/run/systemd/system/' + expected_unit
        core.require(unit['id'] == expected_unit and unit['operation'] == operation and
                     unit['fragment_path'] == expected_path and unit['boot_id'] and
                     (unit['invocation_id'] or (unit['active_state'] == 'inactive' and
                         type(unit.get('main_pid')) is int and unit['main_pid'] == 0)) and
                     unit['load_state'] == 'loaded' and unit['active_state'] in ('active', 'inactive'), 'UNIT_OWNERSHIP')
        if spec['category'] == 'sockets':
            core.require(unit['listen_stream'] == spec['path'] and unit['active_state'] == 'active', 'SOCKET_UNIT_BINDING')
    elif spec['runtime']:
        process = facts['runtime']
        core.require(integer(process['pid']) > 0 and integer(process['start_ticks']) > 0 and
                     process['boot_id'] and process['invocation_id'] and
                     process['operation'] == operation and process['unit'], 'RESOURCE_RUNTIME_OWNER')
        core.require(process['unit'] == facts['bound_unit'] and facts['bound_unit'], 'RESOURCE_UNIT_OWNER')
        if spec['category'] == 'ports':
            core.require(facts['address'] == '127.0.0.1' and type(facts['name']) is int,
                         'RESOURCE_PORT_OWNER')
            core.require(integer(process['socket_inode']) > 0 and process['socket_inode'] == process['fd_inode'] and
                         process['fd_path'].startswith('/proc/' + str(process['pid']) + '/fd/'), 'PORT_PROCESS_FD_BINDING')


def verify_resources(plan, admission, stage, current, journal, now, command_resources=None):
    value = plan.value
    catalog = resource_catalog(value['generation'])
    core.require(set(current['resources']) == set(catalog), 'RESOURCE_OBSERVATIONS_INCOMPLETE')
    completed = verify_journal(journal, plan, admission, now)
    core.require(stage not in completed, 'COMPLETED_EFFECT_NO_REPLAY')
    core.require(len(journal) == adapter.STAGES.index(stage), 'STAGE_PREREQUISITES')
    command_resources = {} if command_resources is None else command_resources
    core.require(type(command_resources) is dict and command_resources.keys() <= {
        identity for identity, spec in catalog.items() if spec['stage'] == stage}, 'COMMAND_RESOURCE_STAGE_SCOPE')
    occupied = {category: set() for category in ('ports', 'units', 'sockets', 'directories')}
    classifications = {}
    for identity, spec in catalog.items():
        observed = current['resources'][identity]
        core.require(observed['observed_at'] == now and type(observed['present']) is bool, 'RESOURCE_READBACK_TIME')
        terminal = completed.get(spec['stage'])
        if not observed['present']:
            core.require(terminal is None and identity not in command_resources, 'CONFIRMED_RESOURCE_DISAPPEARED')
            classifications[identity] = ResourceState.ABSENT.value
            continue
        occupied[spec['category']].add(spec['name'])
        if observed['operation'] != value['operation']:
            classifications[identity] = ResourceState.FOREIGN.value
            continue
        if terminal is None and identity in command_resources and observed['plan_sha256'] == plan.sha256:
            facts = observed['facts']
            validate_resource_facts(spec, facts, value['operation'])
            core.require(facts == command_resources[identity], 'COMMAND_RESOURCE_CHANGED')
            if spec['category'] == 'sockets':
                core.require(facts['gid'] == current['predecessor']['route']['sockets'][spec['gid_source']]['gid'],
                             'SOCKET_GROUP_CHANGED')
            classifications[identity] = ResourceState.VERIFIED_OWN_STAGED.value
            continue
        if terminal is None or observed['plan_sha256'] != plan.sha256:
            classifications[identity] = ResourceState.UNKNOWN.value
            continue
        facts = observed['facts']
        validate_resource_facts(spec, facts, value['operation'])
        if spec['category'] == 'ports':
            verify_runtime_intent(terminal['intent'], value['generation'], {identity: facts})
        if spec['category'] == 'sockets':
            core.require(facts['gid'] == current['predecessor']['route']['sockets'][spec['gid_source']]['gid'],
                         'SOCKET_GROUP_CHANGED')
        if terminal['resources'][identity] != facts:
            from scripts import owner_week_production_backend as backend
            proof = current.get('native_resource_readbacks', {}).get(spec['stage'])
            core.require(type(proof) is backend.NativeResourceReadback, 'OWN_RESOURCE_PROOF_MISMATCH')
            proof.verify(plan, admission, terminal, identity, facts, now)
        core.require(terminal['intent']['resource_expectations'][identity] == spec and
                     observed['terminal_sha256'] == terminal['terminal_sha256'] and
                     observed['intent_sha256'] == terminal['intent_sha256'], 'OWN_RESOURCE_PROOF_MISMATCH')
        classifications[identity] = ResourceState.VERIFIED_OWN_STAGED.value
    core.require(set(current['occupied']) == set(occupied) and all(type(current['occupied'][category]) is list and
                 len(current['occupied'][category]) == len(set(current['occupied'][category])) and
                 set(current['occupied'][category]) == entries for category, entries in occupied.items()),
                 'OCCUPIED_READBACK_CONFLICT')
    core.require(not ({ResourceState.FOREIGN.value, ResourceState.UNKNOWN.value} & set(classifications.values())),
                 'FOREIGN_OR_UNKNOWN_RESOURCE')
    return classifications


def verify_switch(acknowledged, receipt, plan, admission, bindings, independent, old_operation):
    new_operation = plan.value['operation']
    core.require(type(old_operation) is str and old_operation and old_operation != new_operation, 'SWITCH_OPERATIONS')
    core.require(acknowledged is True and receipt is not None, 'EXACT_ACK_REQUIRED')
    core.require(set(bindings) == set(adapter.CONSUMERS) and all(type(value) is str for value in bindings.values()),
                 'CONSUMER_SET')
    core.require(receipt['operation'] == new_operation and receipt['old_operation'] == old_operation and
                 receipt['plan_sha256'] == plan.sha256 and receipt['admission_sha256'] == admission.sha256,
                 'ACK_SCOPE')
    terminal = receipt['terminal']
    for field in ('effect_sequence', 'terminal_sequence', 'effect_at', 'terminal_at', 'read_at'):
        integer(terminal[field])
    integer(terminal['intent']['sequence'])
    integer(terminal['intent']['recorded_at'])
    core.require(terminal['stage'] == 'SWITCH_CONSUMERS' and terminal['operation'] == new_operation and
                 terminal['plan_sha256'] == plan.sha256 and terminal['admission_sha256'] == admission.sha256 and
                 terminal['terminal_sha256'] == sha({key: value for key, value in terminal.items()
                     if key not in ('terminal_sha256', 'read_at')}), 'SWITCH_DURABLE_RECEIPT')
    core.require(terminal['intent_sha256'] == sha(terminal['intent']) and
                 terminal['intent']['admission_sha256'] == admission.sha256 and
                 terminal['intent']['operation'] == new_operation and terminal['independent_readback'] is True,
                 'SWITCH_DURABLE_INTENT')
    core.require(terminal['intent']['stage'] == 'SWITCH_CONSUMERS' and
                 terminal['intent']['plan_sha256'] == plan.sha256 and
                 terminal['intent']['sequence'] < terminal['effect_sequence'] < terminal['terminal_sequence'] and
                 admission.value['admitted_at'] <= terminal['intent']['recorded_at'] <= terminal['effect_at'] <=
                 terminal['terminal_at'] <= terminal['read_at'], 'SWITCH_CAUSAL_RECEIPT')
    core.require(independent['bindings'] == bindings == receipt['bindings'] and
                 independent['operation'] == new_operation and independent['plan_sha256'] == plan.sha256 and
                 independent['admission_sha256'] == admission.sha256 and
                 independent['invocation_id'] == receipt['invocation_id'] and independent['invocation_id'],
                 'ACK_READBACK_CONFLICT')
    return terminal['outcome']


def verify_timers(timers, plan, admission, journal):
    expected = {adapter.UNITS[name].replace('.service', '.timer') for name in ('renewal', 'directory')}
    core.require(type(timers['own_holds']) is list and len(timers['own_holds']) == 2 and
                 set(timers['own_holds']) == expected and set(timers['pairs']) == expected, 'TIMER_DUPLICATE_OR_MISSING')
    switch, restore = journal['SWITCH_CONSUMERS'], journal['RESTORE_OWN_TIMERS']
    for timer, pair in timers['pairs'].items():
        core.require(pair['timer'] == timer and pair['operation'] == plan.value['operation'] and
                     pair['admission_sha256'] == admission.sha256, 'TIMER_SCOPE')
        original, final = pair['original'], pair['final']
        core.require(switch['intent']['timer_originals'][timer] == original and
                     switch['timer_holds'][timer] == pair['hold'] and
                     restore['timer_restorations'][timer] == final, 'TIMER_DURABLE_PAIR')
        core.require(original['active_state'] == final['active_state'] == 'active' and
                     original['unit_file_state'] == final['unit_file_state'] and
                     original['unit_file_state'] in ('enabled-runtime', 'disabled', 'enabled', 'static'), 'TIMER_ORIGINAL_STATE')
        core.require(pair['hold']['operation'] == plan.value['operation'] and
                     pair['hold']['plan_sha256'] == plan.sha256 and pair['hold']['admission_sha256'] == admission.sha256 and
                     pair['hold']['intent_sha256'] == switch['intent_sha256'] and
                     pair['hold']['original_sha256'] == sha(original) and pair['hold']['independent_readback'] is True and
                     pair['hold']['state'] == 'held' and
                     switch['intent']['sequence'] < pair['hold']['sequence'] < switch['effect_sequence'] and
                     pair['restore']['sequence'] == restore['effect_sequence'] < final['sequence'] <= restore['terminal_sequence'] and
                     pair['restore']['effect_at'] == restore['effect_at'] and pair['restore']['terminal_sha256'] == restore['terminal_sha256'],
                     'TIMER_CAUSAL_RESTORE')
        core.require(final['independent_readback'] is True and final['invocation_id'] and
                     pair['restore']['effect_at'] <= final['observed_at'] <= restore['terminal_at'], 'TIMER_FINAL_READBACK')


def verify_execution(observations, role, record, admission, result_sha256, source_sha256):
    matches = [item for item in observations if item.role == role]
    core.require(len(matches) == 1, 'EXECUTION_OBSERVATION_REQUIRED:' + role)
    observed = matches[0]
    for field in ('pid', 'parent_pid', 'started_at', 'finished_at'):
        integer(getattr(observed, field))
        integer(record[field])
    core.require(observed.scope == 'OFFLINE_CONTRACT_ONLY' and observed.admission_sha256 == admission.sha256 and
                 observed.operation == record['operation'] and observed.invocation_id == record['invocation_id'] and
                 observed.boot_id == record['boot_id'] and observed.pid == record['pid'] and observed.pid > 0 and
                 observed.parent_pid == record['parent_pid'] and observed.parent_pid > 0 and
                 observed.entrypoint == record['entrypoint'] and observed.source_sha256 == source_sha256 and
                 observed.result_sha256 == result_sha256 and observed.started_at == record['started_at'] and
                 observed.finished_at == record['finished_at'] and observed.exit_code == 0,
                 'EXECUTION_OBSERVATION_MISMATCH:' + role)
