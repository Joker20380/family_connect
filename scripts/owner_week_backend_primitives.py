"""Pinned native operations for the source-only OWNER backend checkpoint.

No production entry point or authorization provider is supplied by this module.
Command descriptions are private review material, not executable authorization.
"""

import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
import re
import shlex
import json
import os
import subprocess
import threading
import time
import uuid

from scripts import owner_week_adapter as adapter
from scripts import owner_week_preflight as preflight
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from scripts import owner_week_command_acceptance as command_acceptance
from scripts import owner_week_consumer_batch_reader as consumer_batch
from scripts import owner_week_transition_evidence as transition


TIMER_READBACK = r'''
audit=cr_audit()
names=('timers-hold-intent','timers-held','rebind-prestate.private','consumers-rebound','timers-restore-intent','timers-restored')
def backend_timer_public(state):
 return {key:state[key] for key in ('Id','LoadState','ActiveState','SubState','MainPID','InvocationID','UnitFileState') if key in state}
records={};bindings={};contents={};record_reads={}
for name in names:
 record_path=audit/(name+'.json')
 if not os.path.lexists(record_path):continue
 before=binding(record_path);record=cr_json(record_path);after=binding(record_path)
 require(before==after,'TIMER_RECORD_CHANGED_DURING_READ')
 bindings[name]=after;record_reads[name]=dict(before=before,after=after)
 records[name]={key:record[key] for key in ('operation','plan_sha256','at','result','manifest_sha256','restored','monotonic_ns','boot_id') if key in record}
 if 'timers' in record:
  records[name]['timers']=({unit:backend_timer_public(state) for unit,state in record['timers'].items()}
   if isinstance(record['timers'],dict) else record['timers'])
 contents[name]=records[name]
fields=['Id','LoadState','ActiveState','SubState','MainPID','InvocationID','UnitFileState','NeedDaemonReload',
 'FragmentPath','DropInPaths','Result','LastTriggerUSec']
timer_states={unit:unit_state(unit,fields) for unit in CR_TIMERS}
definitions={}
for unit,state in timer_states.items():
 paths=[state['FragmentPath'],*shlex.split(state['DropInPaths'])]
 require(all(paths) and len(paths)==len(set(paths)),'TIMER_DEFINITION_PATHS')
 definitions[unit]=dict(fragment=state['FragmentPath'],dropins=shlex.split(state['DropInPaths']),
  files={path:dict(binding=binding(path),bytes_b64=base64.b64encode(secure_read(path)).decode()) for path in paths})
print(json.dumps(cr_stamp(records=records,record_bindings=bindings,record_contents=contents,
 bounded_record_projection=True,record_reads=record_reads,
 timers={unit:backend_timer_public(state) for unit,state in timer_states.items()},timer_states=timer_states,
 definitions=definitions,read_only=True,observed_at=int(time.time()),monotonic_ns=time.monotonic_ns(),
 boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),remote_mutations=False)))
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
    native_plan_sha256: str | None = None


class PinnedPrimitives:
    def __init__(self, tools, predecessor_root, successor_root, login_source, *, scoped=None, authorization=None,
                 live_inventory=None):
        self.tools = Path(tools).absolute()
        self.predecessor_root = Path(predecessor_root).absolute()
        self.successor_root = Path(successor_root).absolute()
        self.login_source = Path(login_source).absolute()
        self.route, self.services, self.verifier = core.legacy_components(self.tools)
        self.scoped = scoped
        self.authorization = authorization
        self.live_inventory = live_inventory
        self.execution_context = None
        self.execution_inventory = None
        self.execution_admission = None
        self.execution_executor = None
        self._composition_lock = threading.RLock()
        self._composition = None

    def scoped_composition(self):
        from scripts import owner_week_native_plan
        self.verify_sources()
        core.require(type(self.scoped) is dict and set(self.scoped) == {'candidate', 'previous', 'sources'},
                     'NATIVE_SCOPE_REQUIRED')
        plan = owner_week_native_plan.load_bound_plan(self.successor_root, self.scoped['candidate'],
            self.scoped['previous'], self.scoped['sources'])
        accepted_route, _, _ = core.legacy_components(self.tools)
        accepted_route.load_components(Path(plan['successor']['bundle']))
        with self._composition_lock:
            if self._composition is None:
                self._composition = self._build_scoped_composition()
            core.require(self._composition['plan'] == plan, 'NATIVE_COMPOSITION_PLAN_CHANGED')
            return self._composition

    def _build_scoped_composition(self):
        from scripts import owner_week_native_plan
        core.require(type(self.scoped) is dict and set(self.scoped) == {'candidate', 'previous', 'sources'},
                     'NATIVE_SCOPE_REQUIRED')
        composition = owner_week_native_plan.composition(self.successor_root, self.scoped['previous'],
            self.scoped['candidate'], self.tools, self.scoped['sources'],
            receipt_resolver=lambda route, plan, phase, **keywords:
                self.resolved_native_receipt(plan, phase, **keywords))
        original = composition['route']._receipt
        def receipt(plan, phase, *, fresh=False):
            path = self.successor_root / 'receipts' / (phase + '.json')
            if os.path.lexists(path):
                original_result = original(plan, phase)
                if self.execution_context is None:
                    return original_result
                resolved = self.resolved_native_receipt(plan, phase, fresh=fresh)
                stable = lambda value: {key: item for key, item in value.items() if key not in ('expiry_timer', 'plan_sha256')}
                core.require(stable(original_result) == stable(resolved), 'NATIVE_RECEIPT_CONTRADICTS_READBACK')
                if phase == 'prepare':
                    core.require(all(original_result['expiry_timer'][key] == resolved['expiry_timer'][key]
                        for key in ('Id', 'LoadState', 'ActiveState', 'SubState')), 'NATIVE_RECEIPT_TIMER_CONTRADICTION')
                return resolved
            return self.resolved_native_receipt(plan, phase, fresh=fresh)
        composition['route']._receipt = receipt
        original_grants = composition['route']._verify_grants
        def verify_grants(plan):
            if self.execution_context is None:
                return original_grants(plan)
            result = {}
            for node in ('NL1', 'NL2'):
                result[node] = receipt(plan, 'grants-' + node, fresh=True)
            return result
        composition['route']._verify_grants = verify_grants
        return composition

    def resolved_native_receipt(self, plan, phase, *, fresh=False):
        from scripts import owner_week_production_backend as backend
        from scripts import owner_week_durable_ledger as ledger
        core.require(self.execution_context is not None and phase in ('grants-NL1', 'grants-NL2', 'prepare', 'forward'),
                     'NATIVE_RECEIPT_UNRESOLVED')
        root, candidate, admission = self.execution_context
        core.require(candidate.raw == self.scoped['candidate'].raw and
                     plan['r1']['candidate_sha256'] == candidate.sha256, 'NATIVE_RECEIPT_EXECUTION_SCOPE')
        stage = 'PREPARE_NEW_GENERATION' if phase.startswith('grants-') else 'STAGE_NEW_ROUTE'
        index = adapter.STAGES.index(stage)
        state = ledger.DurableLedger(root).inspect_operation(candidate.value['operation'])
        core.require(not state['unknown'] and len(state['intents']) > index, 'NATIVE_RECEIPT_STAGE_UNRESOLVED')
        completed = len(state['effective_terminals']) > index and state['effective_terminals'][index]['outcome'] == 'APPLIED'
        core.require(completed or (phase == 'prepare' and len(state['intents']) == index + 1),
                     'NATIVE_RECEIPT_STAGE_UNRESOLVED')
        transition.verify_journal(state['effective_terminals'][:index + int(completed)], candidate, admission, int(time.time()))
        stage_intent = state['intents'][index]
        dispatch = backend.DurableDispatch(root / (str(index).zfill(2) + '-dispatch'), candidate, admission,
            self.commands(candidate)[stage], acceptance=self.command_acceptance(stage_intent), stage_intent=stage_intent)
        proof = dispatch.recovery()
        selected = next(index for index, command in enumerate(dispatch.commands) if command.name == phase)
        core.require(not proof['dispatch']['unknown'] and len(proof['dispatch']['effective']) > selected and
            all(value == 'APPLIED' for value in proof['dispatch']['effective'][:selected + 1]),
            'NATIVE_RECEIPT_COMMAND_UNRESOLVED')
        if completed:
            core.require(proof['substantive_acceptance'] is True, 'NATIVE_RECEIPT_COMMAND_UNRESOLVED')
            terminal = state['effective_terminals'][index]
            dispatch.bound_stage_proof(terminal)
        records = [record for record in proof['dispatch']['resolutions'] if record['index'] == selected]
        result = records[-1]['evaluation']['facts']['native_receipt']
        core.require(result['operation'] == plan['operation'] and result['plan_sha256'] == plan['_sha256'],
                     'NATIVE_RECEIPT_PLAN_CHANGED')
        core.require(state == ledger.DurableLedger(root).inspect_operation(candidate.value['operation']) and
                     proof == dispatch.recovery(), 'NATIVE_RECEIPT_CHANGED_DURING_READBACK')
        if fresh:
            command = dispatch.commands[selected]
            command_intent = proof['dispatch']['intents'][selected]
            evidence = self.read_command(command, command_intent, stage_intent=stage_intent)
            result = self.command_acceptance(stage_intent).verify(command, command_intent, evidence,
                int(time.time()))['native_receipt']
        return result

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
        if self.scoped is not None:
            from scripts import owner_week_operator_approval as approval
            from scripts import owner_week_issuance_launch as qualification_reader
            composition = self.scoped_composition()
            core.require(self.scoped['candidate'].raw == candidate.raw and self.scoped['previous'] == previous,
                         'NATIVE_SCOPED_CANDIDATE_CHANGED')
            blockers, qualification = [], None
            reference = candidate.value.get('physical_qualification')
            if reference is None:
                blockers.append('EXACT_SOURCE_FULL_PHYSICAL_QUALIFICATION_REQUIRED')
            else:
                try:
                    qualification = qualification_reader.read_native_qualification(reference)
                except (core.Rejected, OSError, KeyError, TypeError, ValueError) as error:
                    blockers.append('PHYSICAL_QUALIFICATION_INVALID:' + str(error))
            if type(self.authorization) is not approval.ProductionApprovalRequest:
                blockers.append('PRODUCTION_OPERATOR_SIGNATURE_REQUIRED')
            else:
                try:
                    core.require(self.authorization.previous == previous and
                        self.authorization.candidate.raw == candidate.raw and self.authorization.commands ==
                        {stage: [asdict(command) for command in commands] for stage, commands in self.commands(candidate).items()},
                        'OPERATOR_APPROVAL_BINDINGS_CHANGED')
                    contract.authorize_production(self.authorization, candidate)
                except (core.Rejected, OSError, KeyError, TypeError, ValueError) as error:
                    blockers.append('PRODUCTION_OPERATOR_APPROVAL_INVALID:' + str(error))
            try:
                core.require(type(self.live_inventory) is preflight.LiveInventory and self.execution_inventory is not None,
                             'DIRECT_LIVE_COLLECTION_REQUIRED')
                self.live_inventory.verify(self.execution_inventory['collector'], contract.SOURCE_HASHES['owner_week_preflight.py'])
                self.verify_readiness_window()
            except (core.Rejected, OSError, KeyError, TypeError, ValueError) as error:
                blockers.append('LIVE_PREREQUISITES_UNVERIFIED:' + str(error))
            return dict(status='NOT_READY' if blockers else 'READY', production_plan_available=True,
                candidate_sha256=candidate.sha256, native_plan_sha256=composition['plan']['_sha256'],
                authorization='DETACHED_EXISTING_OPERATOR_SIGNATURE_REQUIRED',
                blockers=blockers, qualification=qualification,
                effect_conditions='PER_STAGE_CURRENT_BOUNDARY_AND_ORIGINAL_TTL_REQUIRED',
                collect_to_switch_seconds=None if qualification is None else qualification['collect_to_switch_ns'] / 1e9,
                production_effects=0)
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

    def verify_readiness_window(self):
        from scripts import owner_week_durable_ledger as ledger
        core.require(self.execution_context is not None, 'NATIVE_EXECUTION_CONTEXT_REQUIRED')
        root, candidate, admission = self.execution_context
        state = ledger.DurableLedger(root).inspect_operation(candidate.value['operation'])
        core.require(not state['unknown'], 'NATIVE_READINESS_LEDGER_UNKNOWN')
        switched = adapter.STAGES.index('SWITCH_CONSUMERS')
        confirmed = state['effective_terminals'][:switched + 1]
        if len(confirmed) == switched + 1 and confirmed[-1]['outcome'] == 'APPLIED':
            transition.verify_journal(confirmed, candidate, admission, int(time.time()))
            core.require(confirmed[-1]['effect_at'] < admission.value['expires_at'], 'SWITCH_OUTSIDE_ADMISSION')
            return 'CONFIRMED_SWITCH_INDEPENDENT_CONTINUATION'
        contract.validate_admission(admission, candidate, self.execution_inventory, self.scoped['previous'], int(time.time()))
        self.live_inventory.switch_admission(candidate, self.scoped['previous'], self.scoped_composition()['plan'])
        return 'ORIGINAL_LIVE_ADMISSION_CURRENT'

    def commands(self, candidate):
        composition = self.scoped_composition() if self.scoped is not None else None
        return self._commands(candidate, composition)

    def _commands(self, candidate, composition):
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
        if self.scoped is not None:
            native = composition['route']
            plan = composition['plan']
            recovery = composition['recovery']
            argv_by_node = {}
            def remote_command(stage, name, node, source, paths):
                if node not in argv_by_node:
                    argv_by_node[node] = tuple(native._ssh_argv(plan, node) +
                        [shlex.join(['/usr/bin/python3', '-E', '-s', '-B', '-'])])
                argv = argv_by_node[node]
                return Command(stage, name, node, 'PINNED_SCOPED_STDIN_PROGRAM', argv,
                    tuple(paths), stage not in ('VERIFY_NEW_ROUTE', 'VERIFY_BINDINGS',
                        'OBSERVE_SCHEDULED_SERVICES', 'VERIFY_CURRENT_MATERIAL'),
                    core.digest((native.REMOTE_COMMON + source).encode()), plan['_sha256'])
            result['PREPARE_NEW_GENERATION'] = [remote_command('PREPARE_NEW_GENERATION', 'grants-' + node,
                node, native.APPLY_GRANTS, [plan['paths']['grants_audit'],
                    *plan['prestate'][node]['authorized_keys']]) for node in ('NL1', 'NL2')]
            result['STAGE_NEW_ROUTE'][0] = remote_command('STAGE_NEW_ROUTE', 'prepare', 'RU', native.PREPARE_ROUTE,
                [plan['paths']['audit'], plan['paths']['guard_package'], *plan['paths']['sockets'].values()])
            owner = candidate.value['generation']['owner']
            package = self.successor_root / 'owner-package'
            owner_argv = ('systemd-run', '--user', '--quiet', '--unit=' + plan['paths']['owner_unit'],
                '-p', 'Type=exec', '-p', 'Restart=on-failure', '-p', 'RestartSec=5',
                '-p', 'RestartPreventExitStatus=78', '-p', 'StartLimitIntervalSec=0', '-p', 'UMask=0077',
                '--setenv=SSH_AUTH_SOCK=' + plan['local']['agent_socket'], '/usr/bin/python3', '-I',
                str(package / 'continuity_transport.py'), '--config', str(package / 'owner.json'),
                '--sha256', contract.sha(owner))
            result['STAGE_NEW_ROUTE'][1] = Command('STAGE_NEW_ROUTE', 'forward', 'OWNER+RU',
                'fc_route_recovery.start_owner', owner_argv, (str(package),), True,
                core.TOOL_HASHES['fc_week_route.py'], plan['_sha256'])
            result['VERIFY_NEW_ROUTE'] = [Command('VERIFY_NEW_ROUTE', 'route-readback', 'OWNER+RU+NL1+NL2',
                'INDEPENDENT_NATIVE_ROUTE_OBSERVATIONS', (), (root + '/plan.json',), False,
                core.digest(Path(command_acceptance.__file__).read_bytes()), plan['_sha256'])]
            for stage in ('VALIDATE_PREDECESSOR', 'LIVE_PREFLIGHT'):
                result[stage] = [Command(stage, stage.lower(), 'OWNER+RU+NL1+NL2',
                    'BOUND_PREDECESSOR_AND_AUTHENTICATED_INVENTORY', (), (str(self.predecessor_root),), False,
                    core.digest(Path(command_acceptance.__file__).read_bytes()), plan['_sha256'])]
            from scripts import owner_week_login_adapter
            login_raw = owner_week_login_adapter.render(core.read_bound(self.login_source, core.binding(self.login_source)),
                                                       plan, contract.sha(owner))
            result['PREPARE_LOGIN_LAUNCHER'] = [Command('PREPARE_LOGIN_LAUNCHER', 'login-install', 'OWNER',
                'BOUND_ACCEPTED_LOGIN_INSTALLER', ('/usr/bin/python3', '-I', str(package / 'scoped-login.py'), '--install'),
                (str(package / 'scoped-login.py'), str(Path.home() / '.local/lib/family-connect' /
                    ('owner-login-' + plan['operation']))), True, core.digest(login_raw), plan['_sha256'])]
            for stage, source in (('STAGE_CONSUMERS', recovery.stage_source),
                                  ('QUALIFY_CONSUMERS', recovery.qualify_source),
                                  ('SWITCH_CONSUMERS', recovery.rebind_worker_source),
                                  ('RESTORE_OWN_TIMERS', composition['services'].NO_ISSUANCE_FINISH + recovery.finish_source),
                                  ('VERIFY_BINDINGS', BINDING_READBACK)):
                result[stage] = [remote_command(stage, stage.lower(), 'RU', recovery.remote_source + source,
                    [plan['paths']['audit'] + '/consumers', *recovery.manifest['roots'].values()])]
            for stage in ('OBSERVE_SCHEDULED_SERVICES', 'VERIFY_CURRENT_MATERIAL'):
                result[stage] = [Command(stage, stage.lower(), 'RU+NL1+NL2', 'INDEPENDENT_NATIVE_CURRENT_OBSERVATIONS',
                    (), (plan['paths']['audit'] + '/consumers',), False,
                    core.digest(Path(command_acceptance.__file__).read_bytes()), plan['_sha256'])]
            from scripts import owner_week_production_backend as backend
            result['ACCEPT_NEW_GENERATION'] = [Command('ACCEPT_NEW_GENERATION', 'accept-native-generation', 'OWNER',
                'BOUND_NATIVE_GENERATION_LEDGER_RECEIPT', (), (str(self.successor_root / 'accepted-native.json'),), True,
                core.digest(Path(backend.__file__).read_bytes()), plan['_sha256'])]
        return result

    def native_plan(self):
        self.verify_sources()
        from scripts import owner_week_operator_approval as approval
        if type(self.authorization) is approval.DisposableApprovalRequest:
            self.authorize_disposable()
            self.check_effect_window()
            return self.scoped_composition()['plan']
        contract.authorize_production(self.authorization)
        if self.scoped is not None:
            core.require(self.compatibility(self.scoped['previous'], self.scoped['candidate'])['status'] == 'READY',
                         'PRODUCTION_PLAN_NOT_READY')
            self.check_effect_window()
            return self.scoped_composition()['plan']
        return self.route.load_plan(self.successor_root)

    def isolated_readiness(self):
        from scripts import owner_week_operator_approval as approval
        from scripts import owner_week_production_backend as backend
        self.verify_sources()
        request = self.authorization
        core.require(type(request) is approval.DisposableApprovalRequest and self.scoped is not None and
                     self.scoped['candidate'].raw == request.candidate.raw and self.scoped['previous'] == request.previous,
                     'DISPOSABLE_NATIVE_EXECUTOR_REQUIRED')
        commands = {stage: [asdict(command) for command in values]
                    for stage, values in self.commands(request.candidate).items()}
        core.require(core.canonical(commands) == core.canonical(request.commands) and set(commands) == set(adapter.STAGES) and
                     all(commands.values()) and request.capsule == backend.source_manifest(),
                     'DISPOSABLE_COMPLETE_NATIVE_BINDINGS_REQUIRED')
        return dict(status='ISOLATED_EXECUTION_CAPABLE', scope=approval.DISPOSABLE_SCOPE,
            capsule_sha256=contract.sha(request.capsule), commands_sha256=contract.sha(commands),
            physical_qualification='NOT_YET_PROVEN', production_effects_authorized=False)

    def authorize_disposable(self):
        from scripts import owner_week_operator_approval as approval
        readiness = self.isolated_readiness()
        proof = approval.verify_disposable_environment(self.authorization, self, int(time.time()))
        core.require(proof['environment_verified'] is True and proof['execution_scope'] == approval.DISPOSABLE_SCOPE and
                     proof['production_effects_authorized'] is False, 'DISPOSABLE_ENVIRONMENT_NOT_VERIFIED')
        return dict(readiness=readiness, authorization=proof)

    def check_effect_window(self):
        from scripts import owner_week_durable_ledger as ledger
        core.require(self.execution_context is not None and self.execution_inventory is not None,
                     'NATIVE_EFFECT_WITHOUT_EXECUTION_CONTEXT')
        root, candidate, admission = self.execution_context
        state = ledger.DurableLedger(root).inspect_operation(candidate.value['operation'])
        core.require(not state['unknown'] and state['intents'], 'NATIVE_EFFECT_WITHOUT_STAGE_INTENT')
        stage = state['intents'][-1]['stage']
        if adapter.STAGES.index(stage) <= adapter.STAGES.index('SWITCH_CONSUMERS'):
            contract.validate_admission(admission, candidate, self.execution_inventory, self.scoped['previous'],
                                        int(time.time()))
            core.require(type(self.live_inventory) is preflight.LiveInventory, 'DIRECT_LIVE_COLLECTION_REQUIRED')
            self.live_inventory.switch_admission(candidate, self.scoped['previous'], self.scoped_composition()['plan'])
        else:
            switched = adapter.STAGES.index('SWITCH_CONSUMERS')
            transition.verify_journal(state['effective_terminals'], candidate, admission, int(time.time()))
            core.require(len(state['effective_terminals']) > switched and
                         state['effective_terminals'][switched]['effect_at'] < admission.value['expires_at'],
                         'NATIVE_EFFECT_WITHOUT_CONFIRMED_SWITCH')

    def read_only_plan(self):
        if self.scoped is None:
            return self.native_plan()
        self.verify_sources()
        return self.scoped_composition()['plan']

    def read_only_consumers(self):
        if self.scoped is None:
            return self.consumers()
        self.read_only_plan()
        return self.scoped_composition()['recovery']

    def command_acceptance(self, stage_intent=None):
        core.require(self.scoped is not None, 'SCOPED_COMMAND_ACCEPTANCE_REQUIRED')
        composition = self.scoped_composition()
        return self._command_acceptance(stage_intent, composition, None)

    def _command_acceptance(self, stage_intent, composition, catalog):
        from scripts import owner_week_login_adapter
        login = owner_week_login_adapter.render(core.read_bound(self.login_source, core.binding(self.login_source)),
            composition['plan'], contract.sha(self.scoped['candidate'].value['generation']['owner']))
        verifier = (consumer_batch.ConsumerAcceptance if stage_intent is not None and
            stage_intent['stage'] in consumer_batch.STAGES else command_acceptance.NativeCommandAcceptance)
        return verifier(self.scoped['candidate'], composition['plan'],
            composition['route'].GRANT_CLEANUP, stage_intent, login_source=login,
            route_cleanup_source=composition['route'].ROUTE_CLEANUP,
            dependencies=self._command_dependencies(stage_intent, composition, catalog), consumer_manifest=composition['recovery'].manifest,
            consumer_provenance=composition['recovery'].provenance,
            worker_parts=(composition['route'].REMOTE_COMMON, composition['recovery'].remote_source,
                          composition['recovery'].rebind_worker_source), inventory=self.execution_inventory,
            initial_context=dict(previous=self.scoped['previous'], root=self.predecessor_root, tools=self.tools,
                login_source=self.login_source, live_inventory=self.live_inventory, admission=self.execution_admission,
                executor=self.execution_executor))

    def command_dependencies(self, stage_intent):
        composition = self.scoped_composition()
        return self._command_dependencies(stage_intent, composition, None)

    def _command_dependencies(self, stage_intent, composition, catalog):
        prerequisites = {'VERIFY_NEW_ROUTE': ('PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE'),
            'RESTORE_OWN_TIMERS': ('SWITCH_CONSUMERS',),
            'OBSERVE_SCHEDULED_SERVICES': ('SWITCH_CONSUMERS', 'RESTORE_OWN_TIMERS'),
            'VERIFY_CURRENT_MATERIAL': ('SWITCH_CONSUMERS', 'RESTORE_OWN_TIMERS', 'OBSERVE_SCHEDULED_SERVICES', 'STAGE_NEW_ROUTE')}
        late_carriers = stage_intent is not None and stage_intent['stage'] == 'STAGE_CONSUMERS'
        if stage_intent is None or (stage_intent['stage'] not in prerequisites and not late_carriers):
            return None
        from scripts import owner_week_production_backend as backend
        from scripts import owner_week_durable_ledger as ledger
        core.require(self.execution_context is not None, 'ROUTE_DEPENDENCY_EXECUTION_CONTEXT')
        root, candidate, admission = self.execution_context
        state = ledger.DurableLedger(root).inspect_operation(candidate.value['operation'])
        index = adapter.STAGES.index(stage_intent['stage'])
        if late_carriers:
            switched = adapter.STAGES.index('SWITCH_CONSUMERS')
            if len(state['effective_terminals']) <= switched or state['effective_terminals'][switched]['outcome'] != 'APPLIED':
                return None
            prerequisites['STAGE_CONSUMERS'] = ('SWITCH_CONSUMERS',)
            index = switched + 1
        core.require(not state['unknown'] and len(state['effective_terminals']) >= index,
                     'ROUTE_DEPENDENCY_STAGE_UNKNOWN')
        transition.verify_journal(state['effective_terminals'][:index], candidate, admission, int(time.time()))
        dependencies = {}
        if catalog is None:
            catalog = self._commands(candidate, composition)
        for stage in prerequisites[stage_intent['stage']]:
            position = adapter.STAGES.index(stage)
            intent = state['intents'][position]
            commands = catalog[stage]
            dispatch = backend.DurableDispatch(root / (str(position).zfill(2) + '-dispatch'), candidate,
                admission, commands, acceptance=self._command_acceptance(intent, composition, catalog), stage_intent=intent)
            proof = dispatch.recovery()
            terminal = state['effective_terminals'][position]
            core.require(proof['substantive_acceptance'] is True, 'ROUTE_DEPENDENCY_PROOF_CHANGED')
            dispatch.bound_stage_proof(terminal)
            dependencies[stage] = dict(stage_intent=intent, terminal_sha256=terminal['terminal_sha256'],
                commands=[dict(command=command, intent=proof['dispatch']['intents'][offset])
                          for offset, command in enumerate(commands)])
            if stage_intent['stage'] != 'VERIFY_NEW_ROUTE':
                dependencies[stage]['terminal'] = terminal
        core.require(state == ledger.DurableLedger(root).inspect_operation(candidate.value['operation']),
                     'ROUTE_DEPENDENCY_CHAIN_CHANGED')
        return dependencies

    def read_command_batch(self, requests):
        with ThreadPoolExecutor(max_workers=3) as readers:
            pending = [readers.submit(self.read_command, request['command'], request['intent'],
                stage_intent=request['stage_intent']) for request in requests]
            return [future.result() for future in pending]

    def read_command(self, command, intent, *, stage_intent=None):
        composition = self.scoped_composition()
        catalog = self._commands(self.scoped['candidate'], composition)
        result = self._read_command(command, intent, stage_intent=stage_intent,
            composition=composition, catalog=catalog)
        core.require(self.scoped_composition() is composition, 'READBACK_COMPOSITION_CHANGED')
        return result

    def _read_command(self, command, intent, *, stage_intent, composition, catalog):
        plan = composition['plan']
        core.require(command in catalog[command.stage], 'READBACK_COMMAND_CHANGED')
        if command.stage == 'ACCEPT_NEW_GENERATION':
            from scripts import owner_week_production_backend as backend
            core.require(type(self.execution_executor) is backend.StageExecutor, 'NATIVE_GENERATION_EXECUTOR_REQUIRED')
            observed = self.execution_executor.read_native_generation_observation()
            return self._command_acceptance(stage_intent, composition, catalog).envelope(command, intent, observed)
        if command.stage in ('VALIDATE_PREDECESSOR', 'LIVE_PREFLIGHT'):
            previous, manifest = self.read_predecessor()
            observed = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], read_only=True,
                observed_at=int(time.time()), monotonic_ns=time.monotonic_ns(),
                boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                predecessor=previous.descriptor.value, predecessor_manifest=manifest)
            if command.stage == 'LIVE_PREFLIGHT':
                core.require(type(self.live_inventory) is preflight.LiveInventory, 'DIRECT_LIVE_COLLECTION_REQUIRED')
                self.live_inventory.verify(self.execution_inventory['collector'], contract.SOURCE_HASHES['owner_week_preflight.py'])
                observed['inventory'] = self.execution_inventory
            return self._command_acceptance(stage_intent, composition, catalog).envelope(command, intent, observed)
        if command.stage == 'RESTORE_OWN_TIMERS':
            observed = self.read_timer_holds()
            return self._command_acceptance(stage_intent, composition, catalog).envelope(command, intent, observed)
        if command.stage in ('OBSERVE_SCHEDULED_SERVICES', 'VERIFY_CURRENT_MATERIAL'):
            material = (composition['verifier'].strict_verify_current(plan)
                        if command.stage == 'VERIFY_CURRENT_MATERIAL' else None)
            scheduled = composition['verifier'].scheduled_status(plan)
            timers = self.read_timer_holds()
            observed = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], read_only=True,
                observed_at=int(time.time()), monotonic_ns=time.monotonic_ns(),
                boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                scheduled=scheduled, timers=timers)
            if material is not None:
                observed['material'] = material
                independent = composition['recovery'].remote(command_acceptance.ISSUANCE_READBACK, timeout=30)
                core.require(independent['read_only'] is True, 'NATIVE_ISSUANCE_READ_ONLY_REQUIRED')
                observed['issuance'] = independent['proof']
            return self._command_acceptance(stage_intent, composition, catalog).envelope(command, intent, observed)
        if command.stage in ('STAGE_CONSUMERS', 'QUALIFY_CONSUMERS', 'SWITCH_CONSUMERS', 'VERIFY_BINDINGS'):
            reader = self._command_acceptance(stage_intent, composition, catalog)
            late_carriers = command.stage == 'STAGE_CONSUMERS' and reader.dependencies is not None
            program = consumer_batch.derive(composition['recovery'].remote_source,
                command_acceptance.CONSUMERS_READBACK, command_acceptance.CONSUMER_UNITS_READBACK)
            if command.stage == 'QUALIFY_CONSUMERS':
                program += command_acceptance.QUALIFICATION_READBACK
            if command.stage == 'SWITCH_CONSUMERS':
                program += command_acceptance.SWITCH_READBACK
            observed = composition['recovery'].remote(program + '\nprint(json.dumps(observation))',
                composition['recovery'].payload(installed=late_carriers or command.stage in ('SWITCH_CONSUMERS', 'VERIFY_BINDINGS')), timeout=60)
            if late_carriers:
                observed['confirmed_switch_sha256'] = reader.dependencies['SWITCH_CONSUMERS']['terminal_sha256']
            if command.stage == 'QUALIFY_CONSUMERS':
                started = time.monotonic_ns()
                started_at = int(time.time())
                gateway_sources = composition['recovery']._source_proofs()
                reading = dict(started_at=started_at, finished_at=int(time.time()),
                    started_monotonic_ns=started, elapsed_ns=time.monotonic_ns() - started,
                    boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                    qualification_sha256=contract.sha(observed['qualification']),
                    response_sha256=contract.sha(gateway_sources))
                observed['gateway_sources'] = gateway_sources
                observed['gateway_source_read'] = reading
            return reader.envelope(command, intent, observed)
        if command.stage == 'VERIFY_NEW_ROUTE':
            reader = self._command_acceptance(stage_intent, composition, catalog)
            started = int(time.time())
            snapshots = {}
            requests = [dict(command=entry['command'], intent=entry['intent'],
                stage_intent=dependency['stage_intent']) for dependency in reader.dependencies.values()
                for entry in dependency['commands']]
            observations = iter(self.read_command_batch(requests))
            for stage, dependency in reader.dependencies.items():
                snapshots[stage] = dict(terminal_sha256=dependency['terminal_sha256'], commands=[
                    dict(intent=entry['intent'], evidence=next(observations)) for entry in dependency['commands']])
            observed = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], read_only=True,
                observed_at=int(time.time()), monotonic_ns=time.monotonic_ns(),
                boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                observations_started_at=started, dependencies=snapshots)
            return reader.envelope(command, intent, observed)
        if command.stage == 'PREPARE_NEW_GENERATION' or (command.stage == 'STAGE_NEW_ROUTE' and command.name == 'prepare'):
            if command.stage == 'PREPARE_NEW_GENERATION':
                core.require(command.target in ('NL1', 'NL2'), 'GRANT_READBACK_TARGET')
                program, parameters = command_acceptance.GRANTS_READBACK, dict(plan=plan, node=command.target)
            else:
                core.require(command.target == 'RU', 'ROUTE_PREPARE_READBACK_TARGET')
                program = command_acceptance.ROUTE_PREPARE_READBACK
                parameters = dict(plan=plan, files=command_acceptance.route_prepare_files(self.scoped['candidate'], plan))
            started = time.monotonic_ns()
            readonly = preflight.EvidenceRoute(composition['route'], self.successor_root / 'evidence',
                started_monotonic_ns=started)
            observed = readonly.remote_json(plan, command.target, program, parameters, timeout=30)
            core.require(len(readonly.authenticated_reads) == 1, 'COMMAND_AUTHENTICATED_READ_COUNT')
            reading = dict(readonly.authenticated_reads[0], started_monotonic_ns=started,
                boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip())
            return self._command_acceptance(stage_intent, composition, catalog).envelope(command, intent, observed, authenticated_read=reading)
        if command.stage == 'PREPARE_LOGIN_LAUNCHER':
            return self._command_acceptance(stage_intent, composition, catalog).envelope(command, intent, self.read_login_observation())
        if command.stage == 'STAGE_NEW_ROUTE' and command.name == 'forward':
            request = dict(plan=plan, config_sha256=contract.sha(self.scoped['candidate'].value['generation']['owner']))
            def owner_readback():
                result = subprocess.run(['/usr/bin/python3', '-I', '-c', command_acceptance.OWNER_FORWARD_READBACK],
                    input=core.canonical(request), capture_output=True, timeout=30)
                core.require(result.returncode == 0, 'OWNER_FORWARD_READBACK_UNKNOWN')
                return json.loads(result.stdout)
            first = owner_readback()
            remote = composition['route'].remote_json(plan, 'RU', command_acceptance.ROUTE_FORWARD_READBACK,
                dict(plan=plan, session_token=first['session_token'], ports=list(plan['r1']['ports'].values()),
                    guard_sha256=self.scoped['candidate'].value['generation']['owner']['guard_sha256']),
                timeout=30, evidence_dir=self.successor_root / 'evidence')
            second = owner_readback()
            stable = lambda value: {key: item for key, item in value.items() if key not in ('observed_at', 'monotonic_ns')}
            core.require(stable(first) == stable(second), 'OWNER_FORWARD_CHANGED_DURING_RU_READBACK')
            observed = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], read_only=True,
                observed_at=second['observed_at'], monotonic_ns=second['monotonic_ns'], boot_id=second['boot_id'],
                OWNER=second, RU=remote)
            return self._command_acceptance(stage_intent, composition, catalog).envelope(command, intent, observed)
        raise core.Rejected('NATIVE_SEMANTIC_STAGE_NOT_IMPLEMENTED')

    def read_predecessor(self):
        from scripts import owner_week_generation
        self.verify_sources()
        previous = self.scoped['previous']
        if previous.origin == 'DISPOSABLE_BASELINE':
            reference = previous.descriptor.value['disposable_baseline']
            manifest = json.loads(core.read_bound(self.predecessor_root / 'bootstrap-manifest.json', reference['manifest_binding']))
            actual = contract.load_disposable_predecessor(self.predecessor_root, self.tools, manifest,
                previous.evidence_sha256, int(time.time()))
            core.require(actual == previous, 'DISPOSABLE_BASELINE_CHANGED')
            return actual, manifest
        if previous.origin in ('NATIVE_ACCEPTED_GENERATION', 'DISPOSABLE_ACCEPTED_GENERATION'):
            from scripts import owner_week_production_backend as backend
            reference = previous.descriptor.value['native_acceptance']
            parent = backend.StageExecutor.from_native_context(reference['ledger_root'], reference['operation'])
            observed = parent.read_native_generation_observation()
            actual, proof = parent.native_predecessor_from_observation(observed, expected_scope=reference['scope'])
            core.require(actual == previous and proof['receipt_sha256'] == previous.evidence_sha256 and
                         parent.native.successor_root == self.predecessor_root, 'NATIVE_PREDECESSOR_CHANGED')
            return actual, observed
        core.require(previous.origin == 'SCOPED_FINITE_EMERGENCY', 'NATIVE_PREDECESSOR_READER_REQUIRED')
        manifest = owner_week_generation.scoped_manifest(self.predecessor_root, [], plan_sha256=previous.plan_sha256,
            login_source=self.login_source)
        actual = contract.load_scoped_predecessor(self.predecessor_root, self.tools, manifest,
            previous.evidence_sha256, previous.descriptor.value['predecessor_renderer']['path'], int(time.time()))
        core.require(actual == previous, 'NATIVE_PREDECESSOR_CHANGED')
        return actual, manifest

    def validate_predecessor(self, trust, trusted_sha256, now):
        self.verify_sources()
        return contract.load_legacy_predecessor(self.predecessor_root, self.tools, trust, trusted_sha256, now)

    def live_preflight(self, previous, candidate, evidence):
        self.verify_sources()
        return preflight.collect_authenticated(previous.descriptor.value, candidate.value['generation'], self.tools,
                                 self.predecessor_root, self.login_source, evidence)

    def install_successor_grants(self):
        self.native_plan()
        if self.scoped is not None:
            core.require(False, 'SCOPED_GRANTS_REQUIRE_INDIVIDUAL_DURABLE_DISPATCH')
        return self.route.apply_phase(self.successor_root, 'grants')

    def install_successor_grant(self, node):
        plan = self.native_plan()
        core.require(node in ('NL1', 'NL2') and self.scoped is not None, 'SCOPED_GRANT_TARGET')
        native = self.scoped_composition()['route']
        native._fresh(plan)
        return native._once(plan, 'grants-' + node, lambda: native.remote_json(plan, node,
            native.APPLY_GRANTS, dict(plan=plan, node=node, cleanup_source=native.GRANT_CLEANUP),
            timeout=90, evidence_dir=self.successor_root / 'evidence'))

    def install_ru_route(self):
        plan = self.native_plan()
        if self.scoped is not None:
            native = self.scoped_composition()['route']
            native._fresh(plan)
            for node in ('NL1', 'NL2'):
                native._receipt(plan, 'grants-' + node)
            native._verify_grants(plan)
            return native._once(plan, 'prepare', lambda: native.remote_json(plan, 'RU',
                native.PREPARE_ROUTE, dict(plan=plan, cleanup_source=native.ROUTE_CLEANUP),
                timeout=120, evidence_dir=self.successor_root / 'evidence'))
        return self.route.apply_phase(self.successor_root, 'prepare')

    def start_parallel_owner(self):
        plan = self.native_plan()
        if self.scoped is not None:
            native = self.scoped_composition()['route']
            native._fresh(plan)
            return native._once(plan, 'forward', lambda: native.start_owner(plan))
        return self.route.apply_phase(self.successor_root, 'forward')

    def verify_new_route(self):
        if self.scoped is not None:
            return self.scoped_composition()['route'].verify_route(self.read_only_plan())
        return self.route.verify_route(self.native_plan())

    def consumers(self):
        self.native_plan()
        if self.scoped is not None:
            return self.scoped_composition()['recovery']
        return self.services.Recovery(self.successor_root, route_script=self.tools / 'fc_week_route.py')

    def stage_consumers(self):
        return self.consumers().stage()

    def qualify_consumers(self):
        return self.consumers().qualify()

    def switch_consumers_once(self):
        if self.scoped is not None:
            core.require(type(self.live_inventory) is preflight.LiveInventory, 'DIRECT_LIVE_COLLECTION_REQUIRED')
            plan = self.native_plan()
            admission = self.live_inventory.switch_admission(self.scoped['candidate'], self.scoped['previous'], plan)
            recovery = self.consumers()
            payload = recovery.payload
            recovery.payload = lambda **fields: payload(switch_admission=admission, **fields)
            return recovery.rebind()
        return self.consumers().rebind()

    def prepare_login_launcher(self):
        plan = self.native_plan()
        core.require(self.scoped is not None, 'SCOPED_LOGIN_PLAN_REQUIRED')
        return install_bound_login(plan, contract.sha(self.scoped['candidate'].value['generation']['owner']),
            self.login_source, self.successor_root, self.scoped_composition()['route'], self.read_login_launcher)

    def read_login_launcher(self):
        return self.read_login_observation()['status']

    def read_login_observation(self):
        self.verify_sources()
        core.require(self.scoped is not None, 'SCOPED_LOGIN_READBACK_REQUIRED')
        plan = self.scoped_composition()['plan']
        return read_bound_login(plan, contract.sha(self.scoped['candidate'].value['generation']['owner']),
                                self.login_source, self.successor_root)

    def verify_live_bindings(self):
        recovery = self.read_only_consumers()
        result = recovery.status()
        rebound = result.get('rebound', {})
        core.require(rebound.get('result') == 'CONSUMERS_REBOUND', 'BINDINGS_NOT_CONFIRMED')
        core.require(set(rebound.get('live', {})) == {adapter.UNITS['load'], adapter.UNITS['http']} and
                     all(item.get('verified') is True for item in rebound['live'].values()),
                     'LIVE_BINDINGS_UNKNOWN')
        plan = self.read_only_plan()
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
        result = self.read_only_consumers().remote(TIMER_READBACK, timeout=60)
        plan = self.read_only_plan()
        core.require(result['operation'] == plan['operation'] and result['plan_sha256'] == plan['_sha256'] and
                     result['remote_mutations'] is False, 'TIMER_READBACK_SCOPE')
        core.require(all(value['path'] == plan['paths']['audit'] + '/consumers/' + name + '.json'
                         for name, value in result['record_bindings'].items()), 'HOLD_FILE_PATH')
        return result

    def restore_owned_timers(self):
        plan = self.native_plan()
        before = self.read_timer_holds()
        verify_native_timer_holds(before, plan['operation'], plan['_sha256'], restored=False)
        from scripts import owner_week_operator_approval as approval
        if type(self.authorization) is approval.DisposableApprovalRequest:
            self.native_issuance_observer('start')
        result = self.consumers().finish_current()
        after = self.read_timer_holds()
        verify_native_timer_holds(after, plan['operation'], plan['_sha256'], restored=True)
        core.require(before['records']['timers-hold-intent'] == after['records']['timers-hold-intent'],
                     'HOLD_CHANGED_DURING_RESTORE')
        core.require(before['record_bindings']['timers-hold-intent'] == after['record_bindings']['timers-hold-intent'],
                     'HOLD_CUSTODY_CHANGED_DURING_RESTORE')
        return dict(result=result, before=before, after=after)

    def native_issuance_observer(self, action):
        core.require(action in ('start', 'inspect', 'finish'), 'NATIVE_OBSERVER_ACTION')
        core.require(self.execution_executor is not None, 'NATIVE_OBSERVER_EXECUTOR_REQUIRED')
        configuration = self.execution_executor.native_issuance_observer_configuration()
        program = """
import sys
require(Path('/opt/fc-source').resolve()==Path('/opt/fc-source'),'NATIVE_OBSERVER_SOURCE_ROOT')
for name,expected in P['configuration']['source_capsule'].items():
 path=Path('/opt/fc-source')/name
 require(path.resolve()==path and path.is_relative_to('/opt/fc-source') and hashlib.sha256(secure_read(path)).hexdigest()==expected,'NATIVE_OBSERVER_SOURCE_CHANGED')
sys.path.insert(0,'/opt/fc-source')
from scripts import owner_week_issuance_execution as execution
actions={'start':execution.start_native_observation,'inspect':execution.inspect_native_observation,'finish':execution.finish_native_observation}
result=actions[P['action']](P['configuration'])
print(json.dumps(result,sort_keys=True))
"""
        composition = self.scoped_composition()
        return composition['route'].remote_json(composition['plan'], 'RU', program,
            dict(action=action, configuration=configuration), timeout=45, interpreter='/usr/bin/python3.14')

    def observe_native_current_material(self):
        from scripts import owner_week_operator_approval as approval
        if type(self.authorization) is approval.DisposableApprovalRequest:
            deadline = time.monotonic() + 300
            while True:
                core.require(time.monotonic() < deadline, 'DISPOSABLE_NATURAL_MATERIAL_NOT_OBSERVED')
                observation = self.native_issuance_observer('inspect')
                core.require(observation['read_only'] is True and
                    observation['operation'] == self.scoped['candidate'].value['operation'],
                    'DISPOSABLE_NATURAL_MATERIAL_OBSERVER_CHANGED')
                if observation['state'] == 'COMMITTED_NEW_TRANSACTION':
                    break
                core.require(observation['state'] == 'WAITING_FOR_NATURAL_ISSUANCE' and
                    observation['remaining_seconds'] > 0, 'DISPOSABLE_NATURAL_MATERIAL_UNKNOWN')
                time.sleep(min(.5, observation['remaining_seconds']))
            self.native_issuance_observer('finish')
        return self.readback('VERIFY_CURRENT_MATERIAL')

    def observe_native_scheduled(self):
        from scripts import owner_week_operator_approval as approval
        if type(self.authorization) is not approval.DisposableApprovalRequest:
            return self.readback('OBSERVE_SCHEDULED_SERVICES')
        core.require(self.execution_executor is not None, 'NATIVE_OBSERVER_EXECUTOR_REQUIRED')
        state = self.execution_executor.store.inspect_operation(self.scoped['candidate'].value['operation'])
        intent = state['intents'][adapter.STAGES.index('RESTORE_OWN_TIMERS')]
        baseline = intent['scheduled_baseline']
        composition = self.scoped_composition()
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            observed = self.readback('OBSERVE_SCHEDULED_SERVICES')
            evaluated = composition['verifier'].evaluate_scheduled(baseline, observed, composition['plan'])
            if evaluated['result'] == 'SCHEDULED_NEW_BINDINGS_ACCEPTED':
                return observed
            time.sleep(.2)
        raise core.Rejected('DISPOSABLE_NATURAL_SCHEDULE_NOT_OBSERVED')

    def observe_scheduled_services(self, baseline):
        plan = self.read_only_plan()
        verifier = self.scoped_composition()['verifier'] if self.scoped is not None else self.verifier
        current = verifier.scheduled_status(plan)
        result = verifier.evaluate_scheduled(baseline, current, plan)
        return dict(observation=current, evaluation=result, issuance_proven=False)

    def verify_current_material(self, baseline_operation, baseline_crl, now):
        plan = self.read_only_plan()
        verifier = self.scoped_composition()['verifier'] if self.scoped is not None else self.verifier
        material = verifier.strict_verify_current(plan)
        sequence = contract.verify_material(material, now)
        core.require(material['operation_id'].startswith('scheduled-') and
                     material['operation_id'] != baseline_operation and sequence > baseline_crl,
                     'NO_NEW_ISSUANCE')
        return material

    def readback(self, stage):
        plan = self.read_only_plan()
        if stage in ('PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE', 'VERIFY_NEW_ROUTE'):
            if self.scoped is not None:
                return self.scoped_composition()['route'].observe_status(self.successor_root)
            return self.route.observe_status(self.successor_root)
        if stage in ('STAGE_CONSUMERS', 'QUALIFY_CONSUMERS', 'SWITCH_CONSUMERS',
                     'VERIFY_BINDINGS'):
            return self.read_only_consumers().status()
        if stage == 'RESTORE_OWN_TIMERS':
            return self.read_timer_holds()
        if stage == 'PREPARE_LOGIN_LAUNCHER':
            return self.read_login_launcher()
        if stage == 'OBSERVE_SCHEDULED_SERVICES':
            verifier = self.scoped_composition()['verifier'] if self.scoped is not None else self.verifier
            return verifier.scheduled_status(plan)
        if stage == 'VERIFY_CURRENT_MATERIAL':
            verifier = self.scoped_composition()['verifier'] if self.scoped is not None else self.verifier
            return verifier.strict_verify_current(plan)
        raise core.Rejected('NO_NATIVE_READBACK_FOR_STAGE')


def login_child(plan, successor_root, kind, argv, *, input_raw=None):
    from scripts.owner_week_production_backend import write_file
    core.require(kind in ('install', 'readback'), 'LOGIN_CHILD_KIND')
    script = Path(successor_root)/'owner-package/scoped-login.py'
    expected = (['/usr/bin/python3', '-I', str(script), '--install'] if kind == 'install' else
                ['/usr/bin/python3', '-I', '-c', command_acceptance.LOGIN_READBACK])
    core.require(argv == expected and str(Path(successor_root)) == plan['local']['root'], 'LOGIN_CHILD_SCOPE')
    evidence = adapter.private_root(Path(successor_root)/'evidence')
    name = 'login-'+kind+('-'+uuid.uuid4().hex if kind == 'readback' else '')
    started = time.monotonic_ns()
    record = dict(schema='fc-login-child-diagnostic-v1', operation=plan['operation'], plan_sha256=plan['_sha256'],
        kind=kind, argv=argv, input_sha256=core.digest(input_raw) if input_raw is not None else None,
        source_binding=core.binding(script), config_binding=core.binding(script.parent/'owner.json'),
        boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(), pid=os.getpid(),
        started_monotonic_ns=started, outcome='UNKNOWN', acceptance=False, replay=False)
    directory = os.open(evidence, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        write_file(directory, name+'.intent.json', core.canonical(record))
        dispatched = time.monotonic_ns()
        try:
            options = dict(input=input_raw) if input_raw is not None else dict(stdin=subprocess.DEVNULL)
            result = subprocess.run(argv, capture_output=True, timeout=90 if kind == 'install' else 45, **options)
            failure = None
            error_message = None
        except (subprocess.TimeoutExpired, OSError) as error:
            failure = type(error).__name__
            error_message = str(error)
            result = subprocess.CompletedProcess(argv, None, getattr(error, 'stdout', None) or b'',
                                                 getattr(error, 'stderr', None) or b'')
        finished = time.monotonic_ns()
        write_file(directory, name+'.stdout', result.stdout)
        write_file(directory, name+'.stderr', result.stderr)
        record.update(dispatched_monotonic_ns=dispatched, finished_monotonic_ns=finished,
            elapsed_ns=finished-started, child_elapsed_ns=finished-dispatched, returncode=result.returncode,
            failure=failure, error_message=error_message,
            stdout_sha256=core.digest(result.stdout), stderr_sha256=core.digest(result.stderr))
        write_file(directory, name+'.result.json', core.canonical(record))
        return result
    finally:
        os.close(directory)


def install_bound_login(plan, owner_sha256, login_source, successor_root, native, observe):
    from scripts import owner_week_login_adapter
    config = Path(successor_root) / 'owner-package/owner.json'
    metadata = core.binding(config)
    core.require(metadata['mode'] == 0o400 and metadata['sha256'] == owner_sha256, 'LOGIN_CONFIG_METADATA')
    core.read_bound(config, metadata)
    raw = owner_week_login_adapter.render(core.read_bound(login_source, core.binding(login_source)),
                                         plan, metadata['sha256'])
    script = Path(successor_root) / 'owner-package/scoped-login.py'
    native.write_new(script, raw, 0o400)
    result = login_child(plan, successor_root, 'install', ['/usr/bin/python3', '-I', str(script), '--install'])
    if result.returncode != 0:
        from scripts.owner_week_production_backend import safe_reason
        started = time.monotonic_ns()
        independent = dict(operation=plan['operation'], plan_sha256=plan['_sha256'], outcome='UNKNOWN',
            acceptance=False, replay=False, started_monotonic_ns=started)
        try:
            independent['observed'] = observe()
        except Exception as error:
            independent['failure'] = safe_reason(error)
        finished = time.monotonic_ns()
        independent.update(finished_monotonic_ns=finished, elapsed_ns=finished-started)
        native.write_new(Path(successor_root)/'evidence/login-install.independent.json', core.canonical(independent), 0o600)
        raise core.Rejected('LOGIN_INSTALL_UNKNOWN_USE_READBACK')
    observed = observe()
    return dict(operation=plan['operation'], plan_sha256=plan['_sha256'],
                result='SCOPED_LOGIN_INSTALL_OBSERVED', source_sha256=core.digest(raw), readback=observed)


def read_bound_login(plan, owner_sha256, login_source, successor_root):
    from scripts import owner_week_login_adapter
    config = Path(successor_root) / 'owner-package/owner.json'
    script = Path(successor_root) / 'owner-package/scoped-login.py'
    expected = owner_week_login_adapter.render(core.read_bound(login_source, core.binding(login_source)),
                                               plan, owner_sha256)
    core.require(core.read_bound(script, core.binding(script)) == expected, 'LOGIN_SOURCE_CHANGED')
    metadata = core.binding(config)
    core.require(metadata['mode'] == 0o400 and metadata['sha256'] == owner_sha256, 'LOGIN_CONFIG_METADATA')
    core.read_bound(config, metadata)
    result = login_child(plan, successor_root, 'readback',
        ['/usr/bin/python3', '-I', '-c', command_acceptance.LOGIN_READBACK],
        input_raw=core.canonical(dict(script=str(script), source_sha256=core.digest(expected))))
    core.require(result.returncode == 0, 'LOGIN_VERIFY_FAILED')
    observed = json.loads(result.stdout)
    core.require(observed.get('status', {}).get('result') == 'OWNER_LOGIN_AUTOSTART_INSTALLED',
                 'LOGIN_READBACK_INCOMPLETE')
    core.require(observed['operation'] == plan['operation'] and observed['plan_sha256'] == plan['_sha256'] and
                 observed['status']['expires_at'] == plan['expires_at'], 'LOGIN_READBACK_SCOPE')
    return observed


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
