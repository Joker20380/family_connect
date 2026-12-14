"""Pinned native operations for the source-only OWNER backend checkpoint.

No production entry point or authorization provider is supplied by this module.
Command descriptions are private review material, not executable authorization.
"""

import base64
from dataclasses import dataclass
from pathlib import Path
import re

from scripts import owner_week_adapter as adapter
from scripts import owner_week_preflight as preflight
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core


TIMER_READBACK = r'''
audit=cr_audit()
names=('timers-hold-intent','timers-held','rebind-prestate.private','consumers-rebound','timers-restore-intent','timers-restored')
def backend_timer_public(state):
 return {key:state[key] for key in ('Id','LoadState','ActiveState','SubState','MainPID','InvocationID','UnitFileState') if key in state}
records={};bindings={}
for name in names:
 record_path=audit/(name+'.json')
 if not os.path.lexists(record_path):continue
 record=cr_json(record_path);bindings[name]=binding(record_path)
 records[name]={key:record[key] for key in ('operation','plan_sha256','at','result','manifest_sha256','restored') if key in record}
 if 'timers' in record:
  records[name]['timers']=({unit:backend_timer_public(state) for unit,state in record['timers'].items()}
   if isinstance(record['timers'],dict) else record['timers'])
print(json.dumps(cr_stamp(records=records,record_bindings=bindings,
 timers={unit:backend_timer_public(cr_state(unit)) for unit in CR_TIMERS},remote_mutations=False)))
'''

BINDING_READBACK = r'''
audit=cr_audit();manifest=cr_manifest();stage=cr_json(audit/'staged.json')
def backend_unit_public(state):
 result={key:state[key] for key in ('Id','LoadState','ActiveState','SubState','MainPID','InvocationID','ControlGroup',
  'BindPaths','BindReadOnlyPaths','UnitFileState','NeedDaemonReload') if key in state}
 result['exec_start_sha256']=cr_hash(state['ExecStart'].encode())
 return result
units={unit:backend_unit_public(cr_validate_unit(unit,stage,True)) for unit in CR_UNITS}
live={}
for unit in (CR_LOAD,CR_HTTP):
 observed=cr_live(unit,stage,manifest)
 live[unit]=dict(state=backend_unit_public(observed['state']),sockets=observed['sockets'])
print(json.dumps(cr_stamp(units=units,live=live,manifest_sha256=P['manifest_sha256'],remote_mutations=False)))
'''


@dataclass(frozen=True)
class Command:
    stage: str
    name: str
    target: str
    primitive: str
    arguments: tuple[str, ...]
    paths: tuple[str, ...]
    modifying: bool
    source_sha256: str


class PinnedPrimitives:
    def __init__(self, tools, predecessor_root, successor_root, login_source):
        self.tools = Path(tools).absolute()
        self.predecessor_root = Path(predecessor_root).absolute()
        self.successor_root = Path(successor_root).absolute()
        self.login_source = Path(login_source).absolute()
        self.route, self.services, self.verifier = core.legacy_components(self.tools)

    def verify_sources(self):
        contract.verify_sources()
        for name, expected in core.TOOL_HASHES.items():
            binding = core.binding(self.tools / name)
            core.require(binding['sha256'] == expected, 'LEGACY_TOOL_HASH')
            core.read_bound(self.tools / name, binding)
        binding = core.binding(self.login_source)
        core.require(binding['sha256'] == core.LOGIN_SOURCE_SHA256, 'LOGIN_SOURCE_HASH')
        core.read_bound(self.login_source, binding)

    def compatibility(self, previous, candidate):
        self.verify_sources()
        value = candidate.value
        generation = value['generation']
        blockers = ['OWNER_AUTHORIZATION_PROVIDER', 'LIVE_COLLECTOR_PROVENANCE_PROVIDER',
                    'PRODUCTION_PLAN_ISSUER', 'PRODUCTION_LOGIN_INSTALLER',
                    'SWITCH_LINEARIZATION_TTL_GUARD', 'LEGACY_PREPARE_BEFORE_GRANTS_CONFLICT',
                    'LEGACY_DAY_TO_WEEK_CARRIER_PREIMAGE', 'NATIVE_STAGE_READBACK_ADAPTER', 'PHYSICAL_ACCEPTANCE']
        expected = dict(operation=self.route.PREVIOUS_OPERATION,
                        plan_sha256=self.route.PREVIOUS_PLAN_SHA256,
                        ports=self.route.PORTS)
        actual = dict(operation=previous.descriptor.value['operation'],
                      plan_sha256=previous.plan_sha256, ports=generation['ports'])
        for key in expected:
            if actual[key] != expected[key]:
                blockers.append('LEGACY_WEEK_GUARD_' + key.upper())
        if not re.fullmatch(r'recovery-\d{8}-\d{6}-[a-f0-9]{8}', generation['operation']):
            blockers.append('LEGACY_OPERATION_FORMAT')
        core.require(value['scope'] == contract.SCOPE and value['execution_authorization'] == 'NONE',
                     'CANDIDATE_SCOPE')
        return dict(status='NOT_READY', production_plan_available=False,
                    authorization='MISSING_TRUSTED_OPERATOR_PLAN_BINDING',
                    candidate_sha256=candidate.sha256, expected_legacy=expected,
                    actual_candidate=actual, blockers=blockers,
                    collect_to_switch_seconds=None, production_effects=0)

    def commands(self, candidate):
        value = candidate.value
        generation = value['generation']
        roots = generation['carriers']['roots']
        route_script = str(self.tools / 'fc_week_route.py')
        service_script = str(self.tools / 'fc_week_services.py')
        root = str(self.successor_root)
        python = ('/usr/bin/python3', '-E', '-s', '-B')

        def route(stage, phase, target):
            locations = (generation['paths']['grants_audit'],) if phase == 'grants' else (
                root + '/owner-package',) if phase == 'forward' else (
                generation['paths']['audit'], generation['paths']['guard_package'],
                *generation['paths']['sockets'].values())
            return Command(stage, 'route-' + phase, target, 'fc_week_route.apply_phase',
                python + (route_script, '--apply', root, '--phase', phase),
                (root + '/plan.json', *locations), True,
                core.TOOL_HASHES['fc_week_route.py'])

        def service(stage, phase, modifying=True):
            return Command(stage, 'consumers-' + phase, 'RU', 'fc_week_services.Recovery.' + phase.replace('-', '_'),
                python + (service_script, '--plan', root, phase),
                (generation['paths']['audit'] + '/consumers', *roots.values()), modifying,
                core.TOOL_HASHES['fc_week_services.py'])

        result = {stage: [] for stage in adapter.STAGES}
        result['PREPARE_NEW_GENERATION'] = [route('PREPARE_NEW_GENERATION', 'grants', 'NL1+NL2')]
        result['STAGE_NEW_ROUTE'] = [route('STAGE_NEW_ROUTE', 'prepare', 'RU'),
                                    route('STAGE_NEW_ROUTE', 'forward', 'OWNER+RU')]
        result['VERIFY_NEW_ROUTE'] = [Command('VERIFY_NEW_ROUTE', 'route-readback', 'OWNER+RU+NL1+NL2',
            'fc_week_route.verify_route', (), (root + '/plan.json',), False,
            core.TOOL_HASHES['fc_week_route.py'])]
        for stage, phase in (('STAGE_CONSUMERS', 'stage'), ('QUALIFY_CONSUMERS', 'qualify'),
                             ('SWITCH_CONSUMERS', 'rebind'), ('RESTORE_OWN_TIMERS', 'finish-current')):
            result[stage] = [service(stage, phase)]
        result['VERIFY_BINDINGS'] = [service('VERIFY_BINDINGS', 'status', False)]
        for stage, function in (('OBSERVE_SCHEDULED_SERVICES', 'scheduled_status'),
                                ('VERIFY_CURRENT_MATERIAL', 'strict_verify_current')):
            result[stage] = [Command(stage, function, 'RU' if function == 'scheduled_status' else 'RU+NL1+NL2',
                'fc_week_verify.' + function, (), (root + '/plan.json',), False,
                core.TOOL_HASHES['fc_week_verify.py'])]
        return result

    def native_plan(self):
        self.verify_sources()
        contract.authorize_production()
        return self.route.load_plan(self.successor_root)

    def validate_predecessor(self, trust, trusted_sha256, now):
        self.verify_sources()
        return contract.load_legacy_predecessor(self.predecessor_root, self.tools, trust, trusted_sha256, now)

    def live_preflight(self, previous, candidate, evidence):
        self.verify_sources()
        contract.authorize_production()
        return preflight.collect(previous.descriptor.value, candidate.value['generation'], self.tools,
                                 self.predecessor_root, self.login_source, evidence)

    def install_successor_grants(self):
        self.native_plan()
        return self.route.apply_phase(self.successor_root, 'grants')

    def install_ru_route(self):
        self.native_plan()
        return self.route.apply_phase(self.successor_root, 'prepare')

    def start_parallel_owner(self):
        self.native_plan()
        return self.route.apply_phase(self.successor_root, 'forward')

    def verify_new_route(self):
        return self.route.verify_route(self.native_plan())

    def consumers(self):
        self.native_plan()
        return self.services.Recovery(self.successor_root, route_script=self.tools / 'fc_week_route.py')

    def stage_consumers(self):
        return self.consumers().stage()

    def qualify_consumers(self):
        return self.consumers().qualify()

    def switch_consumers_once(self):
        return self.consumers().rebind()

    def verify_live_bindings(self):
        recovery = self.consumers()
        result = recovery.status()
        rebound = result.get('rebound', {})
        core.require(rebound.get('result') == 'CONSUMERS_REBOUND', 'BINDINGS_NOT_CONFIRMED')
        core.require(set(rebound.get('live', {})) == {adapter.UNITS['load'], adapter.UNITS['http']} and
                     all(item.get('verified') is True for item in rebound['live'].values()),
                     'LIVE_BINDINGS_UNKNOWN')
        plan = self.native_plan()
        core.require(rebound['operation'] == plan['operation'] and rebound['plan_sha256'] == plan['_sha256'],
                     'BINDINGS_SCOPE')
        independent = recovery.remote(BINDING_READBACK, timeout=60)
        core.require(independent['operation'] == plan['operation'] and
                     independent['plan_sha256'] == plan['_sha256'] and independent['remote_mutations'] is False and
                     set(independent['units']) == set(adapter.UNITS.values()) and
                     independent['manifest_sha256'] == recovery.manifest_sha256, 'INDEPENDENT_BINDINGS_SCOPE')
        for unit in (adapter.UNITS['load'], adapter.UNITS['http']):
            core.require(independent['live'][unit]['state']['InvocationID'] == rebound['live'][unit]['state']['InvocationID'] and
                         independent['live'][unit]['state']['MainPID'] == rebound['live'][unit]['state']['MainPID'],
                         'LIVE_BINDINGS_CHANGED')
        return dict(status=result, independent=independent)

    def read_timer_holds(self):
        result = self.consumers().remote(TIMER_READBACK, timeout=60)
        plan = self.native_plan()
        core.require(result['operation'] == plan['operation'] and result['plan_sha256'] == plan['_sha256'] and
                     result['remote_mutations'] is False, 'TIMER_READBACK_SCOPE')
        core.require(all(value['path'] == plan['paths']['audit'] + '/consumers/' + name + '.json'
                         for name, value in result['record_bindings'].items()), 'HOLD_FILE_PATH')
        return result

    def restore_owned_timers(self):
        plan = self.native_plan()
        before = self.read_timer_holds()
        verify_native_timer_holds(before, plan['operation'], plan['_sha256'], restored=False)
        result = self.consumers().finish_current()
        after = self.read_timer_holds()
        verify_native_timer_holds(after, plan['operation'], plan['_sha256'], restored=True)
        core.require(before['records']['timers-hold-intent'] == after['records']['timers-hold-intent'],
                     'HOLD_CHANGED_DURING_RESTORE')
        core.require(before['record_bindings']['timers-hold-intent'] == after['record_bindings']['timers-hold-intent'],
                     'HOLD_CUSTODY_CHANGED_DURING_RESTORE')
        return dict(result=result, before=before, after=after)

    def observe_scheduled_services(self, baseline):
        plan = self.native_plan()
        current = self.verifier.scheduled_status(plan)
        result = self.verifier.evaluate_scheduled(baseline, current, plan)
        return dict(observation=current, evaluation=result, issuance_proven=False)

    def verify_current_material(self, baseline_operation, baseline_crl, now):
        material = self.verifier.strict_verify_current(self.native_plan())
        sequence = contract.verify_material(material, now)
        core.require(material['operation_id'].startswith('scheduled-') and
                     material['operation_id'] != baseline_operation and sequence > baseline_crl,
                     'NO_NEW_ISSUANCE')
        return material

    def readback(self, stage):
        self.native_plan()
        if stage in ('PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE', 'VERIFY_NEW_ROUTE'):
            return self.route.observe_status(self.successor_root)
        if stage in ('STAGE_CONSUMERS', 'QUALIFY_CONSUMERS', 'SWITCH_CONSUMERS',
                     'VERIFY_BINDINGS'):
            return self.consumers().status()
        if stage == 'RESTORE_OWN_TIMERS':
            return self.read_timer_holds()
        if stage == 'OBSERVE_SCHEDULED_SERVICES':
            return self.verifier.scheduled_status(self.native_plan())
        if stage == 'VERIFY_CURRENT_MATERIAL':
            return self.verifier.strict_verify_current(self.native_plan())
        raise core.Rejected('NO_NATIVE_READBACK_FOR_STAGE')


def verify_native_timer_holds(observation, operation, plan_sha256, *, restored):
    core.require(type(restored) is bool and observation['remote_mutations'] is False and
                 observation['operation'] == operation and observation['plan_sha256'] == plan_sha256,
                 'TIMER_READBACK_SCOPE')
    timers = {adapter.UNITS[name].replace('.service', '.timer') for name in ('renewal', 'directory')}
    records = observation['records']
    required = {'timers-hold-intent', 'timers-held', 'rebind-prestate.private', 'consumers-rebound'}
    if restored:
        required |= {'timers-restore-intent', 'timers-restored'}
    else:
        core.require(not ({'timers-restore-intent', 'timers-restored'} & records.keys()),
                     'RESTORE_ALREADY_ATTEMPTED_NO_REPLAY')
    core.require(required <= records.keys() and set(observation['timers']) == timers, 'OWN_HOLD_RECEIPT_MISSING')
    core.require(set(observation['record_bindings']) == set(records), 'HOLD_FILE_BINDINGS_REQUIRED')
    for record in records.values():
        core.require(record['operation'] == operation and record['plan_sha256'] == plan_sha256,
                     'FOREIGN_OR_UNPROVEN_HOLD')
    for bound in observation['record_bindings'].values():
        core.require(bound['uid'] == bound['gid'] == 0 and bound['mode'] == 0o600 and
                     contract.checksum(bound['sha256']), 'HOLD_FILE_CUSTODY')
    originals = records['timers-hold-intent']['timers']
    core.require(set(originals) == timers and originals == records['rebind-prestate.private']['timers'] and
                 records['timers-held']['result'] == 'OWN_TIMERS_HELD' and
                 records['consumers-rebound']['result'] == 'CONSUMERS_REBOUND', 'OWN_TIMER_PRESTATE_CHANGED')
    for timer, original in originals.items():
        current = observation['timers'][timer]
        core.require(original['ActiveState'] == 'active' and
                     original['UnitFileState'] in ('enabled-runtime', 'disabled', 'enabled', 'static') and
                     current['UnitFileState'] == original['UnitFileState'] and
                     current['ActiveState'] == (original['ActiveState'] if restored else 'inactive'),
                     'TIMER_ENABLEMENT_OR_STATE_CHANGED')
    if restored:
        core.require(records['timers-restored']['result'] == 'OWN_TIMERS_RESTORED', 'RESTORE_NOT_CONFIRMED')
        for values in (records['timers-restore-intent']['timers'], records['timers-restored']['restored']):
            core.require(type(values) is list and len(values) == 2 and set(values) == timers,
                         'FOREIGN_OR_INCOMPLETE_TIMER_RESTORE')
    return dict(operation=operation, plan_sha256=plan_sha256, originals=originals,
                state='RESTORED' if restored else 'OWN_HELD', remote_mutations=False)


def component_bytes(candidate):
    generation = candidate.value['generation']
    components = core.render_components(generation)
    core.require(components == generation['components'] and
                 core.digest(core.canonical(components)) == generation['components_sha256'],
                 'COMPONENTS_CHANGED')
    result = {}
    for identity, entry in sorted(components.items()):
        raw = base64.b64decode(entry['bytes_b64'], validate=True)
        core.require(core.digest(raw) == entry['sha256'], 'COMPONENT_HASH')
        result[identity] = raw
    return result


def login_preimage(login_source):
    binding = core.binding(login_source)
    core.require(binding['sha256'] == core.LOGIN_SOURCE_SHA256, 'LOGIN_SOURCE_HASH')
    raw = core.read_bound(login_source, binding)
    return dict(binding=binding, source_sha256=core.digest(raw), install_allowed=False,
                blocker='PRODUCTION_LOGIN_INSTALLER', accepted_source_preserved=True)
