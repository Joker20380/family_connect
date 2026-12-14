"""Durable transition protocol with a filesystem-only isolation backend.

There is deliberately no production plan issuer or production effect backend.
"""

import base64
import ast
import copy
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import shlex
import stat
import time

from scripts import owner_week_successor as core
from scripts import owner_week_preflight as live


STAGES = ('VALIDATE_PREDECESSOR', 'LIVE_PREFLIGHT', 'PREPARE_NEW_GENERATION',
          'STAGE_NEW_ROUTE', 'VERIFY_NEW_ROUTE', 'STAGE_CONSUMERS', 'QUALIFY_CONSUMERS',
          'PREPARE_LOGIN_LAUNCHER', 'SWITCH_CONSUMERS', 'VERIFY_BINDINGS', 'RESTORE_OWN_TIMERS',
          'OBSERVE_SCHEDULED_SERVICES', 'VERIFY_CURRENT_MATERIAL', 'ACCEPT_NEW_GENERATION')
EFFECTS = frozenset(('PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE', 'STAGE_CONSUMERS',
                     'PREPARE_LOGIN_LAUNCHER', 'SWITCH_CONSUMERS', 'RESTORE_OWN_TIMERS',
                     'ACCEPT_NEW_GENERATION'))
CONSUMERS = ('renewal', 'directory', 'load', 'http')
UNITS = dict(zip(CONSUMERS, ('family-connect-credential-renewal.service',
    'family-connect-restricted-directory-sync.service', 'family-connect-server-load.service',
    'family-connect-friends-http-candidate.service')))


def prepare_consumer_transition(previous, candidate, inventory, tools, root):
    live.validate_bindings(previous, inventory['RU']['units'])
    route, services, verifier = core.legacy_components(tools)
    if previous.get('acceptance_scope') in ('FINITE_EMERGENCY_CHANNEL',
            'DISPOSABLE_NATIVE_BASELINE_NOT_ACCEPTED_GENERATION', 'NATIVE_ACCEPTED_GENERATION'):
        raw = core.read_bound(Path(root) / 'plan.json', core.binding(Path(root) / 'plan.json'))
        core.require(core.digest(raw) == previous['plan_sha256'], 'RENDERER_PREDECESSOR_PLAN_CHANGED')
        plan = json.loads(raw)
    else:
        plan = route.load_plan(root)
    consumer = route.load_components(plan['successor']['bundle'])[1]
    source = services.corrected_remote(consumer.REMOTE)
    names = {'cr_mounts', 'cr_transform_mounts', 'cr_override'}
    functions = [node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef) and node.name in names]
    core.require({node.name for node in functions} == names, 'APPROVED_RENDERER_FORM')
    module = ast.Module(body=functions, type_ignores=[])
    namespace = dict(shlex=shlex, Path=Path, require=core.require,
        CR_ALIAS='/run/fc-mesh-owner-control-20261202',
        P=dict(plan=dict(carriers=previous['carriers'], paths=candidate['paths'],
                         predecessor=dict(load_view=previous['carriers']['load_view']))))
    exec(compile(module, '<approved-consumer-renderer>', 'exec'), namespace)
    result = dict(operation=candidate['operation'], candidate_sha256=core.digest(core.canonical(candidate)),
                  renderer_sha256=core.digest(ast.dump(module).encode()), units={})
    for consumer_name, unit in UNITS.items():
        role = 'root' if consumer_name in ('renewal', 'directory') else consumer_name
        before = inventory['RU']['units'][unit]
        mounts = namespace['cr_transform_mounts'](before, role, candidate['carriers'])
        raw = namespace['cr_override'](mounts).encode()
        result['units'][unit] = dict(before=copy.deepcopy(before), mounts=mounts,
                                    override_b64=base64.b64encode(raw).decode(), sha256=core.digest(raw))
    return result


def atomic(path, value):
    raw = core.canonical(value)
    temporary = path.with_name(path.name + '.new')
    descriptor = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        descriptor = os.open(path.parent, os.O_DIRECTORY | os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    finally:
        temporary.unlink(missing_ok=True)


def private_root(root):
    root = Path(root).absolute()
    core.require(root.resolve() == root, 'ISOLATION_SYMLINK')
    metadata = root.lstat()
    core.require(stat.S_ISDIR(metadata.st_mode) and metadata.st_uid == os.geteuid() and
                 stat.S_IMODE(metadata.st_mode) == 0o700, 'ISOLATION_DIRECTORY')
    return root


@contextmanager
def writer(root):
    descriptor = os.open(private_root(root) / 'writer.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        metadata = os.fstat(descriptor)
        core.require(stat.S_ISREG(metadata.st_mode) and metadata.st_uid == os.geteuid() and
                     metadata.st_gid == os.getegid() and stat.S_IMODE(metadata.st_mode) == 0o600, 'WRITER_OWNERSHIP')
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(descriptor)


def private_bytes(path):
    metadata = path.lstat()
    core.require(stat.S_ISREG(metadata.st_mode) and metadata.st_uid == os.geteuid() and
                 metadata.st_gid == os.getegid() and stat.S_IMODE(metadata.st_mode) == 0o600,
                 'STAGED_OWNERSHIP')
    return path.read_bytes()


def fingerprint(inventory):
    value = {key: inventory[key] for key in ('owner', 'occupied')}
    value['route'] = {key: entry for key, entry in inventory['route'].items() if key != 'observed_at'}
    value['grants'] = {node: {key: entry for key, entry in grant.items() if key != 'observed_at'}
                       for node, grant in inventory['grants'].items()}
    value['files'] = inventory['RU']['files']
    value['bindings'] = {name: {key: unit.get(key) for key in ('BindPaths', 'BindReadOnlyPaths')}
                         for name, unit in inventory['RU']['units'].items() if name.endswith('.service')}
    return core.digest(core.canonical(value))


def validate_candidate(previous, candidate):
    core.require(candidate['simulation_only'] is True and candidate['production_apply_allowed'] is False,
                 'PREVIEW_IS_NOT_PRODUCTION')
    rebuilt = core.prepare_generation(previous, candidate['created_at'], candidate['operation'], candidate['ports'])
    core.require(core.canonical(rebuilt) == core.canonical(candidate), 'CANDIDATE_CHANGED')


class IsolatedBackend:
    """Writes only beneath an explicit private root; never invokes external tools.

    Files are real prepared component bytes, not installed services. The durable
    model of consumers/timers is test state, not evidence of live service effects.
    """

    def __init__(self, root):
        self.root = private_root(root)
        self.path = self.root / 'sandbox.json'
        self.state = json.loads(private_bytes(self.path))
        core.require(self.state['schema'] == 'fc-owner-isolated-backend-v1', 'ISOLATED_BACKEND_REQUIRED')

    @classmethod
    def create(cls, root, previous, inventory, transition):
        root = private_root(root)
        core.require(not (root / 'sandbox.json').exists(), 'BACKEND_EXISTS')
        core.require(set(transition['units']) == set(UNITS.values()), 'TRANSITION_UNIT_SCOPE')
        timers = {name: value['ActiveState'] for name, value in inventory['RU']['units'].items()
                  if name.endswith('.timer')}
        atomic(root / 'predecessor.json', previous)
        atomic(root / 'sandbox.json', dict(schema='fc-owner-isolated-backend-v1',
            previous_operation=previous['operation'], inventory=inventory, baseline=fingerprint(inventory),
            bindings={name: previous['operation'] for name in CONSUMERS}, timers=timers,
            initial_timers=timers, holds={}, effects={}, route=None, launcher=None, scheduled=None,
            transition=transition, consumer_units=copy.deepcopy(inventory['RU']['units']),
            transition_sha256=core.digest(core.canonical(transition)),
            writer='RU', predecessor_sha256=core.digest(core.canonical(previous)),
            accepted=False, switch_at=None, revision=0))
        (root / 'components').mkdir(mode=0o700)
        return cls(root)

    def save(self):
        self.state['revision'] += 1
        atomic(self.path, self.state)

    def refresh(self):
        self.state = json.loads(private_bytes(self.path))

    def inspect(self, stage, operation, candidate_hash):
        self.refresh()
        receipt = self.state['effects'].get(stage)
        if receipt is None:
            return dict(outcome='UNKNOWN', replay_allowed=False)
        core.require(receipt['operation'] == operation and receipt['candidate_sha256'] == candidate_hash,
                     'EFFECT_RECEIPT_SCOPE')
        return copy.deepcopy(receipt)

    def component_path(self, name):
        return self.root / 'components' / core.digest(name.encode())

    def verify_files(self, candidate):
        for name, entry in candidate['components'].items():
            path = self.component_path(name)
            core.require(path.is_file() and not path.is_symlink() and
                         core.digest(private_bytes(path)) == entry['sha256'], 'STAGED_COMPONENT_CHANGED')
        return candidate['components_sha256']

    def check_resources(self, previous, candidate, now):
        self.refresh()
        private_root(self.root / 'components')
        core.require(set(self.state['transition']['units']) == set(UNITS.values()) and
                     core.digest(core.canonical(self.state['transition'])) == self.state['transition_sha256'],
                     'TRANSITION_CHANGED')
        live.validate_inventory(self.state['inventory'], previous, candidate, now)
        core.require(fingerprint(self.state['inventory']) == self.state['baseline'], 'INVENTORY_DRIFT')
        core.require(self.state['writer'] == 'RU', 'SINGLE_RU_WRITER')
        core.require(core.digest((self.root / 'predecessor.json').read_bytes()) ==
                     self.state['predecessor_sha256'] == core.digest(core.canonical(previous)), 'PREDECESSOR_CHANGED')

    def check_switched(self, previous, candidate, inventory, now):
        self.refresh()
        private_root(self.root / 'components')
        core.validate_window(candidate['created_at'], candidate['expires_at'], candidate['forward_expires_at'], now)
        operation = candidate['operation']
        candidate_hash = core.digest(core.canonical(candidate))
        core.require(self.state['writer'] == 'RU', 'SINGLE_RU_WRITER')
        core.require(self.state['inventory'] == inventory and fingerprint(inventory) == self.state['baseline'],
                     'INVENTORY_DRIFT')
        core.require(core.digest(private_bytes(self.root / 'predecessor.json')) ==
                     self.state['predecessor_sha256'] == core.digest(core.canonical(previous)), 'PREDECESSOR_CHANGED')
        self.verify_files(candidate)
        for stage in EFFECTS - {'RESTORE_OWN_TIMERS', 'ACCEPT_NEW_GENERATION'}:
            receipt = self.state['effects'].get(stage, {})
            core.require(receipt.get('outcome') == 'APPLIED' and receipt.get('operation') == operation and
                         receipt.get('candidate_sha256') == candidate_hash and receipt.get('stage') == stage and
                         receipt.get('component_sha256') == candidate['components_sha256'], 'RECONCILIATION_REQUIRED')
        switched = self.state['effects']['SWITCH_CONSUMERS']
        core.require(switched['at'] == self.state['switch_at'] and switched['at'] <= now and
                     switched['bindings'] == self.state['bindings'] == dict.fromkeys(CONSUMERS, operation),
                     'PARTIAL_SWITCH_RECONCILIATION_REQUIRED')
        core.require(self.state['route'] == dict(operation=operation, resources={key: sorted(value)
                     for key, value in core.resources(candidate).items()}, predecessor_sha256=self.state['predecessor_sha256']),
                     'ROUTE_RECONCILIATION_REQUIRED')
        core.require(self.state['launcher'] == dict(candidate['login_launcher'], enabled=False),
                     'LAUNCHER_RECONCILIATION_REQUIRED')
        transition = self.state['transition']
        core.require(set(transition['units']) == set(UNITS.values()) and transition['candidate_sha256'] == candidate_hash
                     and core.digest(core.canonical(transition)) == self.state['transition_sha256'] and
                     self.state['staged_manifest'] == core.digest(core.canonical(candidate['carriers'])), 'TRANSITION_CHANGED')
        for unit, entry in transition['units'].items():
            core.require(core.digest(private_bytes(self.root / (unit + '.override'))) == entry['sha256'],
                         'STAGED_OVERRIDE_CHANGED')
            core.require(all(self.state['consumer_units'][unit].get(key) == value
                             for key, value in entry['mounts'].items()), 'CONSUMER_BINDING_CHANGED')
        self.observe('VERIFY_BINDINGS', candidate, inventory['health']['operation_id'], now)
        initial = {name: unit['ActiveState'] for name, unit in inventory['RU']['units'].items() if name.endswith('.timer')}
        core.require(self.state['initial_timers'] == initial, 'TIMER_RECONCILIATION_REQUIRED')
        restored = self.state['effects'].get('RESTORE_OWN_TIMERS')
        if restored is not None:
            core.require(restored.get('outcome') == 'APPLIED' and restored.get('operation') == operation and
                         restored.get('candidate_sha256') == candidate_hash, 'TIMER_RECONCILIATION_REQUIRED')
            holds, timers = {}, initial
        else:
            holds = {name: operation for name, active in initial.items() if active == 'active'}
            timers = {name: 'inactive' if name in holds else active for name, active in initial.items()}
        core.require(self.state['holds'] == holds and self.state['timers'] == timers, 'TIMER_RECONCILIATION_REQUIRED')
        accepted = self.state['effects'].get('ACCEPT_NEW_GENERATION')
        core.require(self.state['accepted'] is (accepted is not None), 'ACCEPTANCE_RECONCILIATION_REQUIRED')
        if accepted is not None:
            core.require(accepted.get('outcome') == 'APPLIED' and accepted.get('operation') == operation and
                         accepted.get('candidate_sha256') == candidate_hash, 'ACCEPTANCE_RECONCILIATION_REQUIRED')
        return dict(outcome='OBSERVED', operation=operation, candidate_sha256=candidate_hash,
                    observed_at=now, revision=self.state['revision'], bindings=copy.deepcopy(self.state['bindings']),
                    holds=copy.deepcopy(holds), component_sha256=candidate['components_sha256'])

    def execute(self, stage, previous, candidate, now, lose_ack=False, partial_switch=False):
        if stage in ('RESTORE_OWN_TIMERS', 'ACCEPT_NEW_GENERATION'):
            self.check_switched(previous, candidate, self.state['inventory'], now)
        else:
            self.check_resources(previous, candidate, now)
        operation = candidate['operation']
        candidate_hash = core.digest(core.canonical(candidate))
        core.require(stage in EFFECTS and stage not in self.state['effects'], 'EFFECT_REPLAY_FORBIDDEN')
        if stage == 'PREPARE_NEW_GENERATION':
            for name, entry in candidate['components'].items():
                raw = base64.b64decode(entry['bytes_b64'], validate=True)
                core.require(core.digest(raw) == entry['sha256'], 'COMPONENT_HASH')
                path = self.component_path(name)
                with path.open('xb') as stream:
                    os.chmod(path, 0o600)
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
        elif stage == 'STAGE_NEW_ROUTE':
            self.verify_files(candidate)
            self.state['route'] = dict(operation=operation, resources={key: sorted(value)
                                      for key, value in core.resources(candidate).items()},
                                      predecessor_sha256=self.state['predecessor_sha256'])
        elif stage == 'STAGE_CONSUMERS':
            self.verify_files(candidate)
            core.require(set(self.state['bindings'].values()) == {previous['operation']}, 'EARLY_SWITCH')
            self.state['staged_manifest'] = core.digest(core.canonical(candidate['carriers']))
            transition = self.state['transition']
            core.require(transition['candidate_sha256'] == candidate_hash, 'TRANSITION_SCOPE')
            for unit, entry in transition['units'].items():
                raw = base64.b64decode(entry['override_b64'], validate=True)
                core.require(core.digest(raw) == entry['sha256'], 'OVERRIDE_HASH')
                with (self.root / (unit + '.override')).open('xb') as stream:
                    os.chmod(stream.name, 0o600)
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
        elif stage == 'PREPARE_LOGIN_LAUNCHER':
            self.state['launcher'] = copy.deepcopy(candidate['login_launcher'])
            self.state['launcher']['enabled'] = False
        elif stage == 'SWITCH_CONSUMERS':
            core.require(self.state['launcher'] is not None, 'LOGIN_NOT_PREPARED')
            for timer, active in self.state['timers'].items():
                if active == 'active':
                    self.state['holds'][timer] = operation
                    self.state['timers'][timer] = 'inactive'
            for consumer in CONSUMERS[:1] if partial_switch else CONSUMERS:
                self.state['bindings'][consumer] = operation
                unit = UNITS[consumer]
                self.state['consumer_units'][unit].update(self.state['transition']['units'][unit]['mounts'])
            self.state['switch_at'] = now
        elif stage == 'RESTORE_OWN_TIMERS':
            for timer, owner in list(self.state['holds'].items()):
                if owner == operation:
                    core.require(self.state['timers'][timer] == 'inactive', 'TIMER_HOLD_CHANGED')
                    self.state['timers'][timer] = self.state['initial_timers'][timer]
                    del self.state['holds'][timer]
        elif stage == 'ACCEPT_NEW_GENERATION':
            observed = self.observe('VERIFY_CURRENT_MATERIAL', candidate, self.state['inventory']['health']['operation_id'], now)
            core.require(observed['outcome'] == 'OBSERVED', 'FRESH_SCHEDULED_RECEIPT_REQUIRED')
            core.require(set(self.state['bindings'].values()) == {operation} and
                         operation not in self.state['holds'].values(), 'ACCEPTANCE_BINDINGS')
            self.verify_files(candidate)
            self.state['accepted'] = True
        outcome = 'PARTIAL' if partial_switch and stage == 'SWITCH_CONSUMERS' else 'APPLIED'
        receipt = dict(outcome=outcome, operation=operation, candidate_sha256=candidate_hash,
                       stage=stage, at=now, bindings=copy.deepcopy(self.state['bindings']),
                       component_sha256=self.verify_files(candidate), replay_allowed=False)
        self.state['effects'][stage] = receipt
        self.save()
        if lose_ack:
            raise TimeoutError('ISOLATED_ACK_LOSS')
        return receipt

    def observe(self, stage, candidate, baseline_operation, now):
        try:
            return self._observe(stage, candidate, baseline_operation, now)
        except (KeyError, TypeError, AttributeError) as error:
            raise core.Rejected('OBSERVATION_SCHEMA') from error

    def _observe(self, stage, candidate, baseline_operation, now):
        self.refresh()
        operation = candidate['operation']
        self.verify_files(candidate)
        if stage in ('VERIFY_NEW_ROUTE', 'QUALIFY_CONSUMERS'):
            core.require(self.state['route']['operation'] == operation and
                         set(self.state['bindings'].values()) == {self.state['previous_operation']}, 'QUALIFICATION_FAILED')
            if stage == 'QUALIFY_CONSUMERS':
                core.require(self.state['staged_manifest'] == core.digest(core.canonical(candidate['carriers'])),
                             'CONSUMER_MANIFEST_CHANGED')
                for unit, entry in self.state['transition']['units'].items():
                    core.require(core.digest((self.root / (unit + '.override')).read_bytes()) == entry['sha256'],
                                 'STAGED_OVERRIDE_CHANGED')
        elif stage == 'VERIFY_BINDINGS':
            core.require(set(self.state['bindings'].values()) == {operation}, 'PARTIAL_SWITCH')
            units = copy.deepcopy(self.state['consumer_units'])
            for name in list(units):
                if name.endswith('.timer'):
                    del units[name]
            live.validate_bindings(candidate, units)
            for unit, entry in self.state['transition']['units'].items():
                for key in ('ExecStart', 'EnvironmentFiles'):
                    core.require(units[unit].get(key) == entry['before'].get(key), 'CONSUMER_DATA_CONTRACT_CHANGED')
        elif stage in ('OBSERVE_SCHEDULED_SERVICES', 'VERIFY_CURRENT_MATERIAL'):
            receipt = self.state['scheduled']
            if receipt is None:
                return dict(outcome='WAITING', stage=stage, operation=operation, observed_at=now)
            core.require(isinstance(receipt, dict) and receipt['operation_id'].startswith('scheduled-') and
                         receipt['operation_id'] != baseline_operation and receipt['started_at'] > self.state['switch_at']
                         and receipt['started_at'] <= receipt['observed_at'] <= now
                         and receipt['binding_operation'] == operation and
                         receipt['result'] == 'COMMITTED_CLEANED_CURRENT', 'FRESH_SCHEDULED_RECEIPT_REQUIRED')
            nodes = receipt['nodes']
            core.require(set(nodes) == {'RU', 'NL1', 'NL2'} and all(
                node['owner'] is None and node['terminal']['verified'] is True and node['terminal']['result'] == 'CLEANED'
                and node['operation_id'] == receipt['operation_id'] for node in nodes.values()), 'MATERIAL_TERMINALS')
            core.require(len({node['material']['crl_sha256'] for node in nodes.values()}) == 1, 'MATERIAL_CRL')
            transaction = nodes['RU'].get('transaction', {})
            transaction_binding = nodes['RU'].get('transaction_binding', {})
            core.require(transaction.get('operation_id') == receipt['operation_id'] and
                         transaction.get('state') == 'COMMITTED' and transaction.get('commit_decided') is True and
                         transaction.get('sha256') == receipt.get('transaction_sha256') ==
                         transaction_binding.get('sha256') and
                         receipt['transaction_sha256'] != self.state['inventory']['health']['transaction_sha256'] and
                         transaction_binding.get('uid') == 0 and transaction_binding.get('gid') == 0 and
                         transaction_binding.get('mode') == 0o600, 'MATERIAL_TRANSACTION')
            materials = [node['material'] for node in nodes.values()]
            core.require(len({material['crl_sequence'] for material in materials}) == 1 and all(
                type(material['crl_sequence']) is int and material['crl_sequence'] >
                self.state['inventory']['health']['nodes']['RU']['material']['crl_sequence'] and
                material['trust_anchor_verified'] is True and min(material['crl_expires_at'],
                material['leaf_expires_at'], material['authority_expires_at']) > now for material in materials),
                'MATERIAL_VALIDITY')
            hashes = [receipt['transaction_sha256']] + [node[key] for node in nodes.values()
                for key in ('source_sha256', 'verified_inputs_sha256')]
            hashes += [node['terminal']['manifest_sha256'] for node in nodes.values()]
            hashes += [material['crl_sha256'] for material in materials]
            core.require(all(isinstance(checksum, str) and re.fullmatch('[a-f0-9]{64}', checksum) for checksum in hashes),
                         'MATERIAL_HASH')
            core.require(all(receipt['started_at'] <= node['observed_at'] <= receipt['observed_at'] and
                         type(node['terminal']['member_count']) is int and node['terminal']['member_count'] > 0
                         for node in nodes.values()), 'MATERIAL_OBSERVATION')
        return dict(outcome='OBSERVED', stage=stage, operation=operation,
                    bindings=copy.deepcopy(self.state['bindings']), component_sha256=candidate['components_sha256'])


class Adapter:
    def __init__(self, backend, previous, candidate, inventory, now):
        core.require(type(backend) is IsolatedBackend, 'PRODUCTION_BACKEND_UNAVAILABLE')
        validate_candidate(previous, candidate)
        self.backend, self.previous, self.candidate, self.inventory = backend, previous, candidate, inventory
        self.path = backend.root / 'adapter.json'
        self.candidate_hash = core.digest(core.canonical(candidate))
        with writer(self.backend.root):
            if self.path.exists():
                self.state = json.loads(private_bytes(self.path))
                core.require(self.state['candidate_sha256'] == self.candidate_hash and
                             self.state['inventory_sha256'] == core.digest(core.canonical(inventory)), 'RESTART_SCOPE')
            else:
                live.validate_inventory(inventory, previous, candidate, now)
                self.state = dict(operation=candidate['operation'], candidate_sha256=self.candidate_hash,
                                  inventory_sha256=core.digest(core.canonical(inventory)), steps=[], status='READY',
                                  transition_sha256=backend.state['transition_sha256'],
                                  production=False, baseline_scheduled=inventory['health']['operation_id'])
                atomic(self.path, self.state)

    def check_switched(self, now):
        try:
            self.backend.refresh()
            core.require(self.state.get('transition_sha256') == self.backend.state['transition_sha256'],
                         'RECONCILIATION_REQUIRED')
            return self.backend.check_switched(self.previous, self.candidate, self.inventory, now)
        except (core.Rejected, KeyError, TypeError, OSError) as error:
            self.state['status'] = 'RECONCILIATION_REQUIRED'
            self.state['diagnostic'] = dict(stage='POST_SWITCH_READBACK', at=now,
                reason=str(error) if isinstance(error, core.Rejected) else 'READBACK_UNAVAILABLE')
            atomic(self.path, self.state)
            raise core.Rejected(self.state['diagnostic']['reason']) from error

    def _finish(self, stage, result):
        self.state['steps'][-1].update(result=result, outcome=result['outcome'])
        self.state['status'] = (result['outcome'] if result['outcome'] in ('PARTIAL', 'WAITING') else
                               'ISOLATED_ACCEPTED' if stage == STAGES[-1] else 'READY')
        atomic(self.path, self.state)
        return result

    def step(self, now, **fault):
        with writer(self.backend.root):
            self.state = json.loads(private_bytes(self.path))
            core.require(self.state['candidate_sha256'] == self.candidate_hash and
                         self.state['operation'] == self.candidate['operation'], 'RESTART_SCOPE')
            if self.state['status'] == 'WAITING':
                stage = self.state['steps'][-1]['stage']
                core.require(stage in ('OBSERVE_SCHEDULED_SERVICES', 'VERIFY_CURRENT_MATERIAL'), 'WAIT_SCOPE')
                self.state['readback'] = self.check_switched(now)
                result = self.backend.observe(stage, self.candidate, self.state['baseline_scheduled'], now)
                return self._finish(stage, result)
            core.require(self.state['status'] == 'READY', 'INSPECT_REQUIRED_NO_REPLAY')
            index = len(self.state['steps'])
            core.require(index < len(STAGES), 'ALREADY_COMPLETE')
            stage = STAGES[index]
            if index > STAGES.index('SWITCH_CONSUMERS'):
                self.state['readback'] = self.check_switched(now)
            else:
                self.backend.check_resources(self.previous, self.candidate, now)
            intent = dict(stage=stage, operation=self.candidate['operation'], candidate_sha256=self.candidate_hash,
                          at=now, outcome='INTENT', bindings=copy.deepcopy(self.backend.state['bindings']))
            self.state['steps'].append(intent)
            self.state['status'] = ('WAITING' if stage in ('OBSERVE_SCHEDULED_SERVICES', 'VERIFY_CURRENT_MATERIAL')
                                    else 'UNKNOWN')
            atomic(self.path, self.state)
            if stage in EFFECTS:
                result = self.backend.execute(stage, self.previous, self.candidate, now, **fault)
            elif stage == 'VALIDATE_PREDECESSOR':
                core.validate_parent_window(self.previous, now)
                result = dict(outcome='OBSERVED', predecessor_sha256=core.digest(core.canonical(self.previous)))
            elif stage == 'LIVE_PREFLIGHT':
                live.validate_inventory(self.inventory, self.previous, self.candidate, now)
                result = dict(outcome='OBSERVED', inventory_sha256=self.state['inventory_sha256'])
            else:
                result = self.backend.observe(stage, self.candidate, self.state['baseline_scheduled'], now)
            return self._finish(stage, result)

    def recover(self, now=None):
        now = int(time.time()) if now is None else now
        with writer(self.backend.root):
            self.state = json.loads(private_bytes(self.path))
            core.require(self.state['candidate_sha256'] == self.candidate_hash and
                         self.state['operation'] == self.candidate['operation'], 'RESTART_SCOPE')
            core.require(self.state['status'] in ('UNKNOWN', 'WAITING'), 'NO_UNKNOWN_INTENT')
            intent = self.state['steps'][-1]
            if intent['stage'] in ('OBSERVE_SCHEDULED_SERVICES', 'VERIFY_CURRENT_MATERIAL'):
                self.state['status'] = 'WAITING'
                atomic(self.path, self.state)
                self.state['readback'] = self.check_switched(now)
                result = self.backend.observe(intent['stage'], self.candidate, self.state['baseline_scheduled'], now)
                return self._finish(intent['stage'], result)
            try:
                result = self.backend.inspect(intent['stage'], self.state['operation'], self.candidate_hash)
            except core.Rejected as error:
                self.state['status'] = 'RECONCILIATION_REQUIRED'
                self.state['diagnostic'] = dict(stage='EFFECT_READBACK', at=now, reason=str(error))
                atomic(self.path, self.state)
                raise
            if result['outcome'] == 'APPLIED':
                if STAGES.index(intent['stage']) >= STAGES.index('SWITCH_CONSUMERS'):
                    self.state['readback'] = self.check_switched(now)
                else:
                    self.backend.verify_files(self.candidate)
                intent.update(outcome='APPLIED', result=result, recovered_by_readback=True)
                self.state['status'] = 'ISOLATED_ACCEPTED' if intent['stage'] == STAGES[-1] else 'READY'
            elif result['outcome'] == 'PARTIAL':
                self.state['status'] = 'PARTIAL'
            atomic(self.path, self.state)
            return result

    def rollback_contract(self):
        self.state = json.loads(self.path.read_bytes())
        self.backend.refresh()
        bindings = set(self.backend.state['bindings'].values())
        switched = bindings != {self.previous['operation']}
        classification = ('CONFIRMED_COMPLETION' if self.state['status'] == 'ISOLATED_ACCEPTED' else
                          'PARTIAL_SWITCH' if len(bindings) > 1 else
                          'SWITCHED_NOT_ACCEPTED' if switched else 'BEFORE_SWITCH')
        return dict(classification=classification,
                    automatic_rollback=False, automatic_replay=False,
                    cleanup_allowed=not switched and self.state['status'] != 'UNKNOWN',
                    preserve=core.resources(self.previous), own_timer_holds={name: owner for name, owner in
                    self.backend.state['holds'].items() if owner == self.candidate['operation']},
                    recovery='INSPECT_ACTUAL_BINDINGS_AND_EXPLICIT_RECONCILIATION')
