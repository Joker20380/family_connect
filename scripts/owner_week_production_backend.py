"""Concrete pinned dispatch and durable recovery; production remains NOT_READY.

The R1.1 ledger is deliberately still OFFLINE_CONTRACT_ONLY. Native dispatch has
the unchanged rejecting authorization boundary. Local preparation never installs
components, starts services or makes a candidate into a production plan.
"""

import argparse
import copy
from contextlib import ExitStack, contextmanager
from dataclasses import asdict, dataclass
import fcntl
import itertools
import json
from functools import partial
import os
from pathlib import Path
import re
import signal
import stat
import sys
import time

from scripts import owner_week_adapter as adapter
from scripts import owner_week_backend_primitives as primitives
from scripts import owner_week_durable_ledger as ledger
from scripts import owner_week_production_contract as contract
from scripts import owner_week_successor as core
from scripts import owner_week_generation as generation
from scripts import owner_week_operator_approval as operator_approval
from scripts import owner_week_native_plan as native_plan
from scripts import owner_week_login_adapter as login_adapter
from scripts import owner_week_command_acceptance as command_acceptance
from scripts import owner_week_transition_evidence as transition
from scripts import owner_week_full_timer_binding as full_timers
from scripts import owner_week_full_login as full_login
from scripts import owner_week_consumer_batch_reader as consumer_batch


SCHEMA = 'fc-owner-backend-source-checkpoint-v1'
_RESOURCE_READBACK_TOKEN = object()
NATIVE_GENERATION_SCHEMA = 'fc-owner-native-accepted-generation-v1'
NATIVE_GENERATION_READBACKS = ('PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE', 'STAGE_CONSUMERS',
                             'PREPARE_LOGIN_LAUNCHER', 'RESTORE_OWN_TIMERS', 'VERIFY_CURRENT_MATERIAL')


@dataclass(frozen=True, init=False)
class NativeResourceReadback:
    raw: bytes

    def __init__(self, value, token):
        core.require(token is _RESOURCE_READBACK_TOKEN, 'DIRECT_NATIVE_RESOURCE_READBACK_REQUIRED')
        object.__setattr__(self, 'raw', core.canonical(value))

    def verify(self, candidate, admission, terminal, identity, facts, now):
        value = json.loads(self.raw)
        expected_source = core.digest(Path(command_acceptance.__file__).read_bytes())
        if value.get('verifier_scope') == full_login.SCHEMA:
            core.require(terminal['stage'] == full_login.STAGE and
                terminal['command_context']['acceptance_source_sha256'] == core.digest(Path(full_login.__file__).read_bytes()),
                'FULL_LOGIN_RESOURCE_PROVENANCE')
            expected_source = core.digest(Path(full_login.__file__).read_bytes())
        if value.get('verifier_scope') == consumer_batch.SCHEMA:
            expected_source = core.digest(Path(consumer_batch.__file__).read_bytes())
            core.require(terminal['stage'] in consumer_batch.STAGES and
                terminal['command_context']['acceptance_source_sha256'] == expected_source,
                'CONSUMER_RESOURCE_PROVENANCE')
        core.require(value['operation'] == candidate.value['operation'] and value['candidate_sha256'] == candidate.sha256 and
                     value['admission_sha256'] == admission.sha256 and value['terminal_sha256'] == terminal['terminal_sha256'] and
                     value['intent_sha256'] == terminal['intent_sha256'] and value['observed_at'] == now and
                     value['source_sha256'] == expected_source and
                     value['resources'][identity] == facts, 'NATIVE_RESOURCE_READBACK_CHANGED')


def snapshot_source(location):
    """Read a worktree snapshot, not a trusted executable or authorization."""
    descriptor = os.open(location, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        core.require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                     before.st_uid == os.geteuid() and before.st_size <= 2 << 20, 'SOURCE_SNAPSHOT_FILE')
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            raw = stream.read((2 << 20) + 1)
        after = os.fstat(descriptor)
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_uid', 'st_gid')
        core.require(all(getattr(before, field) == getattr(after, field) for field in fields) and
                     location.lstat().st_ino == before.st_ino and len(raw) == before.st_size,
                     'SOURCE_SNAPSHOT_CHANGED')
        return raw
    finally:
        os.close(descriptor)


def source_manifest():
    root = Path(__file__).resolve().parent
    modules = (adapter, primitives, primitives.preflight, ledger, contract, core, transition, generation,
               operator_approval, native_plan, native_plan.mixed_runtime, login_adapter, command_acceptance, consumer_batch,
               command_acceptance.processes, command_acceptance.lifecycle_reader, full_timers, full_timers.timers,
               full_login, full_login.protocol, full_login.protocol.lifetime, full_login.derivative,
               full_login.component, full_login.component.lifetime.probe, full_login.derivative.review)
    result = {}
    for module in modules:
        location = Path(module.__file__).absolute()
        core.require(location.parent == root and location.resolve() == location and
                     Path(module.__spec__.origin).absolute() == location, 'BACKEND_IMPORT_ORIGIN')
        result[location.name] = core.digest(snapshot_source(location))
    for name in ('owner_week_production_backend.py',):
        result[name] = core.digest(snapshot_source(root / name))
    contract.verify_sources()
    return result


def safe_reason(error):
    value = str(error)
    return value if re.fullmatch(r'[A-Z][A-Z0-9_:.-]{0,180}', value) else type(error).__name__


def write_file(directory, name, raw):
    core.require(type(raw) is bytes and '/' not in name and name not in ('.', '..'), 'PACKAGE_FILE_NAME')
    descriptor = os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=directory)
    try:
        with os.fdopen(descriptor, 'wb', closefd=False) as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(descriptor)
        os.fsync(directory)
    finally:
        os.close(descriptor)


def private_read(root, name, limit=8 << 20):
    core.require('/' not in name and name not in ('.', '..'), 'PACKAGE_FILE_NAME')
    store = ledger.DurableLedger(root)
    with store.locked() as directory:
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        try:
            before = os.fstat(descriptor)
            ledger.private(before, 0o600)
            core.require(before.st_size <= limit, 'PACKAGE_SIZE')
            with os.fdopen(descriptor, 'rb', closefd=False) as stream:
                raw = stream.read(limit + 1)
            after = os.fstat(descriptor)
            fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_uid', 'st_gid')
            core.require(all(getattr(before, field) == getattr(after, field) for field in fields) and len(raw) == before.st_size and
                         os.stat(name, dir_fd=directory, follow_symlinks=False).st_ino == before.st_ino,
                         'PACKAGE_READ_CHANGED')
            return raw
        finally:
            os.close(descriptor)


def prepare_package(root, candidate, previous, tools, legacy_root):
    contract.validate_candidate(candidate, previous, tools, legacy_root)
    files = primitives.component_bytes(candidate)
    store = ledger.DurableLedger(root)
    with store.locked() as directory:
        core.require(set(os.listdir(directory)) == {'.writer-lock'}, 'PACKAGE_ALREADY_ATTEMPTED_NO_REPLAY')
        intent = dict(schema=SCHEMA, scope=contract.SCOPE, operation=candidate.value['operation'],
                      plan_sha256=candidate.sha256, installation_allowed=False,
                      component_manifest_sha256=candidate.value['generation']['components_sha256'],
                      source_manifest=source_manifest())
        store.write(directory, 'package.intent.json', intent)
        manifest = {}
        for index, (identity, raw) in enumerate(files.items()):
            name = 'component-' + str(index).zfill(3) + '.bin'
            write_file(directory, name, raw)
            manifest[identity] = dict(file=name, size=len(raw), sha256=core.digest(raw))
        write_file(directory, 'candidate.json', candidate.raw)
        store.write(directory, 'package.manifest.json', dict(intent, components=manifest))
    result = verify_package(root, candidate)
    with store.locked() as directory:
        store.write(directory, 'package.terminal.json', dict(intent, outcome='PREPARED_OFFLINE',
                    independent_file_readback=result, production_authorization='NONE'))
    return result


def verify_package(root, candidate):
    raw = private_read(root, 'package.manifest.json')
    manifest = json.loads(raw)
    core.require(raw == core.canonical(manifest) and manifest['schema'] == SCHEMA and
                 manifest['scope'] == contract.SCOPE and manifest['installation_allowed'] is False and
                 manifest['operation'] == candidate.value['operation'] and manifest['plan_sha256'] == candidate.sha256,
                 'PACKAGE_SCOPE')
    core.require(manifest['source_manifest'] == source_manifest(), 'PACKAGE_SOURCE_CHANGED')
    core.require(private_read(root, 'candidate.json') == candidate.raw, 'PACKAGE_CANDIDATE_CHANGED')
    expected = primitives.component_bytes(candidate)
    core.require(set(manifest['components']) == set(expected), 'PACKAGE_COMPONENT_SET')
    names = set()
    for identity, approved in expected.items():
        entry = manifest['components'][identity]
        core.require(entry['file'] not in names, 'PACKAGE_COMPONENT_ALIAS')
        names.add(entry['file'])
        actual = private_read(root, entry['file'])
        core.require(actual == approved and len(actual) == entry['size'] and
                     core.digest(actual) == entry['sha256'], 'PACKAGE_COMPONENT_CHANGED')
    with ledger.DurableLedger(root).locked() as directory:
        core.require(set(os.listdir(directory)) <= names | {'.writer-lock', 'candidate.json',
                     'package.intent.json', 'package.manifest.json', 'package.terminal.json'}, 'PACKAGE_UNKNOWN_FILE')
    return dict(plan_sha256=candidate.sha256, manifest_sha256=core.digest(raw),
                files=len(expected), bytes=sum(map(len, expected.values())), installation_allowed=False)


def write_accepted_generation(root, receipt, candidate, previous, inventory, admission,
                              collector_evidence, evidence, now, tools, legacy_root):
    accepted = contract.load_accepted_generation(receipt, candidate, previous, inventory, admission,
        collector_evidence, evidence, now, tools, legacy_root)
    core.require(receipt['scope'] == contract.SCOPE and receipt['execution_authorization'] == 'NONE',
                 'OFFLINE_ACCEPTANCE_ONLY')
    name = candidate.value['operation'] + '.accepted-offline.json'
    store = ledger.DurableLedger(root)
    intent_name = candidate.value['operation'] + '.accept.intent.json'
    intent = dict(scope=contract.SCOPE, execution_authorization='NONE', operation=candidate.value['operation'],
                  plan_sha256=candidate.sha256, admission_sha256=admission.sha256, receipt_sha256=contract.sha(receipt))
    with store.locked() as directory:
        store.write(directory, intent_name, intent)
        store.write(directory, name, receipt)
    core.require(private_read(root, name) == core.canonical(receipt), 'ACCEPTED_READBACK_CHANGED')
    with store.locked() as directory:
        store.write(directory, candidate.value['operation'] + '.accept.terminal.json',
                    dict(intent, outcome='OFFLINE_RECEIPT_SAVED', file_sha256=contract.sha(receipt)))
    return accepted


class DurableDispatch:
    def __init__(self, root, candidate, admission, commands, *, acceptance=None, stage_intent=None):
        self.store = ledger.DurableLedger(root)
        self.candidate = candidate
        self.admission = admission
        self.commands = tuple(commands)
        core.require(all(isinstance(command, primitives.Command) and type(command.modifying) is bool
                         for command in self.commands), 'COMMAND_BOOLEAN')
        self.operation = self.store.name(candidate.value['operation'])
        self.command_sha256 = contract.sha([asdict(command) for command in self.commands])
        self.acceptance = acceptance
        self.stage_intent = stage_intent
        self._boundary_history = None
        self._historical_evaluations = 0
        self._terminal_prefix_evaluations = 0
        if acceptance is not None:
            contract.checksum(acceptance.source_sha256)
            core.require(self.commands and type(stage_intent) is dict and
                         stage_intent['operation'] == self.operation and
                         stage_intent['plan_sha256'] == candidate.sha256 and
                         stage_intent['admission_sha256'] == admission.sha256 and
                         all(command.stage == stage_intent['stage'] for command in self.commands),
                         'COMMAND_STAGE_INTENT_SCOPE')
            executor = (getattr(acceptance, 'initial_context', None) or {}).get('executor')
            if type(executor) is StageExecutor:
                shared = executor.boundary_dispatch(self.store.root, candidate, admission, self.commands, stage_intent)
                if shared is not None:
                    core.require(self._history_binding() == shared._boundary_history['binding'],
                                 'BOUNDARY_HISTORY_VERIFIER_SCOPE')
                    self._boundary_history = shared._boundary_history

    def context(self):
        context = self.original_context()
        if self.acceptance is not None:
            context.update(stage_intent_sha256=contract.sha(self.stage_intent),
                           acceptance_source_sha256=self.acceptance.source_sha256)
        return context

    def original_context(self):
        return dict(schema=SCHEMA, scope=contract.SCOPE, operation=self.operation,
                    plan_sha256=self.candidate.sha256, admission_sha256=self.admission.sha256,
                    command_sha256=self.command_sha256)

    @contextmanager
    def executing(self):
        with self.store.locked() as directory:
            descriptor = os.open('.execution-lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW,
                                 0o600, dir_fd=directory)
            try:
                ledger.private(os.fstat(descriptor), 0o600)
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BaseException:
                os.close(descriptor)
                raise
        try:
            yield
        finally:
            os.close(descriptor)

    def record_name(self, index, kind):
        core.require(type(index) is int and 0 <= index < len(self.commands), 'COMMAND_INDEX')
        return self.operation + '.' + str(index).zfill(2) + '.' + kind + '.json'

    def begin(self, index, now):
        core.require(type(now) is int, 'DISPATCH_TIME')
        command = self.commands[index]
        record = dict(self.context(), index=index, command=asdict(command), recorded_at=now,
                      automatic_replay=False)
        with self.store.locked() as directory:
            state = self.inspect_locked(directory)
            core.require(not state['unknown'] and len(state['intents']) == len(state['results']) == index,
                         'COMMAND_PENDING_OR_REPLAY')
            if self.acceptance is None:
                core.require(all(item['outcome'] == 'OBSERVED' for item in state['results']), 'COMMAND_PRIOR_UNKNOWN')
                core.require(not any(self.commands[item['index']].modifying for item in state['results']),
                             'PRIOR_EFFECT_NOT_INDEPENDENTLY_ACCEPTED')
            else:
                core.require(all(item == 'APPLIED' for item in state['effective']),
                             'PRIOR_EFFECT_NOT_INDEPENDENTLY_ACCEPTED')
            self.store.write(directory, self.record_name(index, 'intent'), record)
        return record

    def inspect_locked(self, directory):
        if self._boundary_history is not None and not self._boundary_history['active']:
            self._boundary_history = None
        if self._boundary_history is not None:
            return self._checked_history(directory)
        result = dict(intents=[], results=[], resolutions=[], effective=[], unknown=[])
        prefix = self.operation + '.'
        for name in sorted(name for name in os.listdir(directory) if name.startswith(prefix)):
            try:
                record = self.store.read(directory, name)
                index = record['index']
                core.require(type(index) is int and 0 <= index < len(self.commands), 'COMMAND_INDEX')
                primary = name in (self.record_name(index, 'intent'), self.record_name(index, 'result'))
                extended = {'stage_intent_sha256', 'acceptance_source_sha256'} & record.keys()
                expected_context = self.original_context() if primary and not extended else self.context()
                core.require(all(record[key] == value for key, value in expected_context.items()), 'COMMAND_SCOPE')
                if self.acceptance is not None and primary:
                    core.require(type(record['recorded_at']) is int and
                                 self.stage_intent['recorded_at'] <= record['recorded_at'],
                                 'COMMAND_PRECEDES_STAGE_INTENT')
                core.require(record['command'] == json.loads(core.canonical(asdict(self.commands[index]))),
                             'COMMAND_CHANGED')
                if name == self.record_name(index, 'intent'):
                    result['intents'].append(record)
                elif name == self.record_name(index, 'result'):
                    result['results'].append(record)
                elif (self.acceptance is not None and type(record.get('resolution_sequence')) is int and
                      name == self.resolution_name(index, record['resolution_sequence'])):
                    result['resolutions'].append(record)
                else:
                    result['unknown'].append(name)
            except (OSError, ValueError, KeyError, TypeError, IndexError):
                result['unknown'].append(name)
        for index, record in enumerate(result['intents']):
            if record['index'] != index:
                result['unknown'].append('INTENT_ORDER')
        for index, record in enumerate(result['results']):
            if (record['index'] != index or index >= len(result['intents']) or
                    record.get('intent_sha256') != contract.sha(result['intents'][index]) or
                    record.get('outcome') not in ('OBSERVED', 'UNKNOWN') or
                    record.get('effect_outcome') != ('UNKNOWN' if self.commands[index].modifying else 'NOT_APPLICABLE') or
                    record.get('substantive_acceptance') is not False or
                    record.get('response_sha256') != (contract.sha(record['response'])
                        if record.get('response') is not None else None) or
                    record.get('readback_sha256') != (contract.sha(record['readback'])
                        if record.get('readback') is not None else None) or
                    (record.get('outcome') == 'OBSERVED' and (record.get('failure') is not None or
                        type(record.get('response')) is not dict or type(record.get('readback')) is not dict))):
                result['unknown'].append('RESULT_CHAIN')
        result['effective'] = ['UNKNOWN'] * len(result['intents'])
        chains = {}
        for record in result['resolutions']:
            try:
                index = record['index']
                chain = chains.setdefault(index, [])
                core.require(type(index) is int and index >= 0 and index < len(result['results']),
                             'RESOLUTION_INDEX')
                original = result['results'][index]
                intent = result['intents'][index]
                core.require(record['resolution_sequence'] == len(chain) and
                             record['intent_sha256'] == contract.sha(intent) and
                             record['result_sha256'] == contract.sha(original) and
                             record['previous_resolution_sha256'] == (contract.sha(chain[-1]) if chain else None) and
                             record['evidence_sha256'] == contract.sha(record['evidence']) and
                             type(record['recorded_at']) is int and record['recorded_at'] >= intent['recorded_at'] and
                             (not chain or record['recorded_at'] >= chain[-1]['recorded_at']), 'RESOLUTION_CHAIN')
                evaluated = self.evaluate(index, intent, record['evidence'], record['recorded_at'], historical=True)
                core.require(record['evaluation'] == evaluated, 'RESOLUTION_SEMANTICS_CHANGED')
                result['effective'][index] = evaluated['outcome']
                chain.append(record)
            except (OSError, ValueError, KeyError, TypeError, IndexError):
                result['unknown'].append('RESOLUTION_CHAIN')
        return result

    def _history_binding(self):
        reader = self.acceptance
        modules = (command_acceptance, command_acceptance.preflight,
                   command_acceptance.processes, command_acceptance.lifecycle_reader,
                   transition, contract, core, primitives, generation, adapter, ledger, native_plan, login_adapter,
                   sys.modules[__name__])
        sources = []
        for module in modules:
            location = Path(module.__file__).absolute()
            core.require(location.resolve() == location and Path(module.__spec__.origin).absolute() == location,
                         'BOUNDARY_HISTORY_IMPORT_ORIGIN')
            raw = snapshot_source(location)
            metadata = location.lstat()
            sources.append((str(location), module.__spec__.origin, raw, tuple(getattr(metadata, field) for field in
                ('st_dev', 'st_ino', 'st_uid', 'st_gid', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))))
        return (os.getpid(), self.store.root, type(reader), type(reader).verify,
            tuple(sorted((name, value) for name, value in vars(type(reader)).items() if callable(value))),
            tuple(sorted((name, id(value)) for name, value in vars(reader).items() if callable(value))),
            self.candidate.raw, self.admission.raw,
            core.canonical(dict(context=self.context(), commands=[asdict(command) for command in self.commands],
                stage_intent=self.stage_intent, plan=reader.plan, cleanup=reader.cleanup_sha256,
                route_cleanup=reader.route_cleanup_sha256, verifier_stage=reader.stage_intent,
                verifier_stage_sha256=reader.stage_intent_sha256, verifier_candidate=reader.candidate.value)),
            tuple(sources))

    def _history_files(self, directory):
        files = {}
        names = set(os.listdir(directory)) - {'.writer-lock', '.execution-lock'}
        fields = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid', 'st_nlink', 'st_size',
                  'st_mtime_ns', 'st_ctime_ns')
        for name in sorted(names):
            descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
            try:
                before = os.fstat(descriptor)
                ledger.private(before, 0o600)
                with os.fdopen(descriptor, 'rb', closefd=False) as stream:
                    raw = stream.read(1024 * 1024 + 1)
                metadata = tuple(getattr(before, field) for field in fields)
                core.require(len(raw) == before.st_size <= 1024 * 1024 and all(
                    tuple(getattr(value, field) for field in fields) == metadata for value in (
                        os.fstat(descriptor), os.stat(name, dir_fd=directory, follow_symlinks=False))),
                    'BOUNDARY_HISTORY_FILE_CHANGED')
                files[name] = (metadata, raw)
            finally:
                os.close(descriptor)
        core.require(names == set(os.listdir(directory)) - {'.writer-lock', '.execution-lock'},
                     'BOUNDARY_HISTORY_FILE_SET_CHANGED')
        locks = []
        for name in ('.writer-lock', '.execution-lock'):
            if name in os.listdir(directory):
                metadata = os.stat(name, dir_fd=directory, follow_symlinks=False)
                ledger.private(metadata, 0o600)
                locks.append((name, tuple(getattr(metadata, field) for field in fields)))
        return (os.fstat(directory).st_dev, os.fstat(directory).st_ino, tuple(locks)), files

    @contextmanager
    def verified_boundary_history(self):
        if self._boundary_history is not None and not self._boundary_history['active']:
            self._boundary_history = None
        core.require(self._boundary_history is None, 'BOUNDARY_HISTORY_SCOPE_NESTED')
        eligible = (type(self.acceptance) is command_acceptance.NativeCommandAcceptance and
                    self.stage_intent['stage'] in ('PREPARE_NEW_GENERATION', 'STAGE_NEW_ROUTE'))
        if not eligible:
            yield
            return
        with self.store.locked() as directory:
            binding = self._history_binding()
            identity, files = self._history_files(directory)
            state = self.inspect_locked(directory)
            core.require((identity, files) == self._history_files(directory) and
                         binding == self._history_binding(), 'BOUNDARY_HISTORY_INITIAL_CHANGED')
            if not state['unknown'] and all(record['evaluation']['outcome'] == 'APPLIED'
                                           for record in state['resolutions']):
                self._boundary_history = dict(active=True, binding=binding, identity=identity, files=files,
                                              state=state, terminals={})
            history = self._boundary_history
        try:
            yield
        finally:
            if history is not None:
                history['active'] = False
            self._boundary_history = None

    def _checked_history(self, directory):
        history = self._boundary_history
        core.require(history['binding'] == self._history_binding() and
                     (history['identity'], history['files']) == self._history_files(directory),
                     'BOUNDARY_HISTORY_CHANGED')
        for record in history['state']['resolutions']:
            self.acceptance.observation_interval(self.commands[record['index']],
                history['state']['intents'][record['index']], record['evidence'], record['recorded_at'])
        return copy.deepcopy(history['state'])

    def _history_additions(self, directory, records):
        if self._boundary_history is None:
            return
        history = self._boundary_history
        identity, files = self._history_files(directory)
        additions = {self.resolution_name(record['index'], record['resolution_sequence']):
                     core.canonical(record) for record in records}
        core.require(identity == history['identity'] and history['binding'] == self._history_binding() and
                     not additions.keys() & history['files'].keys() and
                     files.keys() == history['files'].keys() | additions.keys() and
                     all(files[name] == value for name, value in history['files'].items()) and
                     all(files[name][1] == raw for name, raw in additions.items()),
                     'BOUNDARY_HISTORY_APPEND_CHANGED')
        state = copy.deepcopy(history['state'])
        for record in records:
            chain = [entry for entry in state['resolutions'] if entry['index'] == record['index']]
            core.require(record['resolution_sequence'] == len(chain) and
                         record['previous_resolution_sha256'] == (contract.sha(chain[-1]) if chain else None),
                         'BOUNDARY_HISTORY_APPEND_SEQUENCE')
            state['resolutions'].append(copy.deepcopy(record))
            state['effective'][record['index']] = record['evaluation']['outcome']
        state['resolutions'].sort(key=lambda record: (record['index'], record['resolution_sequence']))
        history.update(files=files, state=state)
        if any(record['evaluation']['outcome'] != 'APPLIED' for record in records):
            history['active'] = False
            self._boundary_history = None

    def resolution_name(self, index, sequence):
        core.require(type(sequence) is int and 0 <= sequence < 1000, 'RESOLUTION_SEQUENCE')
        return self.record_name(index, 'resolution-' + str(sequence).zfill(3))

    def evaluate(self, index, intent, evidence, now, *, historical=False):
        if historical:
            self._historical_evaluations += 1
        core.require(self.acceptance is not None, 'SEMANTIC_ACCEPTANCE_REQUIRED')
        if evidence is None:
            return dict(outcome='UNKNOWN', facts=None, reason='COMMAND_READBACK_MISSING')
        try:
            if type(self.acceptance) is full_login.FullLoginAcceptance and not historical:
                facts = self.acceptance.verify_live(self.commands[index], intent, evidence, now)
            else:
                facts = self.acceptance.verify(self.commands[index], intent, evidence, now)
            core.require(type(facts) is dict and facts, 'SEMANTIC_FACTS_REQUIRED')
            return dict(outcome='APPLIED', facts=facts, reason=None)
        except full_login.LiveProofUnavailable:
            raise
        except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
            return dict(outcome='UNKNOWN', facts=None, reason=safe_reason(error))

    def resolve(self, index, evidence, now):
        with self.executing():
            return self.resolve_locked(index, evidence, now)

    def resolve_locked(self, index, evidence, now):
        core.require(self.acceptance is not None and type(now) is int, 'SEMANTIC_ACCEPTANCE_REQUIRED')
        state = self.inspect()
        core.require(not state['unknown'] and 0 <= index < len(state['intents']), 'RESOLUTION_WITHOUT_INTENT')
        intent = state['intents'][index]
        if len(state['results']) == index:
            self.finish(intent, None, None, dict(phase='RECOVERY', reason='PROCESS_ENDED_WITHOUT_RESULT', outcome='UNKNOWN'))
            state = self.inspect()
        core.require(index < len(state['results']) and now >= intent['recorded_at'], 'RESOLUTION_TIME_OR_RESULT')
        chain = [entry for entry in state['resolutions'] if entry['index'] == index]
        core.require(not chain or now >= chain[-1]['recorded_at'], 'RESOLUTION_TIME_REVERSED')
        record = dict(self.context(), index=index, command=asdict(self.commands[index]),
            intent_sha256=contract.sha(intent), result_sha256=contract.sha(state['results'][index]),
            resolution_sequence=len(chain), previous_resolution_sha256=contract.sha(chain[-1]) if chain else None,
            evidence=evidence, evidence_sha256=contract.sha(evidence), recorded_at=now,
            evaluation=self.evaluate(index, intent, evidence, now))
        with self.store.locked() as directory:
            core.require(self.inspect_locked(directory) == state, 'RESOLUTION_CONCURRENT_CHANGE')
            self.store.write(directory, self.resolution_name(index, len(chain)), record)
            self._history_additions(directory, [record])
        return record

    def inspect(self):
        with self.store.locked() as directory:
            return self.inspect_locked(directory)

    def refresh_indexes(self, state, *, pending=False):
        count = len(state['intents']) if pending else len(self.commands)
        core.require(type(pending) is bool and self.acceptance is not None and not state['unknown'] and
                     len(state['intents']) == len(state['results']) == len(state['effective']) == count and
                     count <= len(self.commands) and state['effective'] == ['APPLIED'] * count and
                     [entry['index'] for entry in state['intents']] == list(range(count)) and
                     [entry['index'] for entry in state['results']] == list(range(count)) and
                     {entry['index'] for entry in state['resolutions']} == set(range(count)),
                     'BOUNDARY_REFRESH_REQUIRES_ACCEPTED_COMMANDS')
        return list(range(count))

    def refresh_readbacks(self, readings, expected_state, *, reserved=False, pending=False):
        if not reserved:
            with self.executing():
                return self.refresh_readbacks(readings, expected_state, reserved=True, pending=pending)
        now = int(time.time())
        state = self.inspect()
        core.require(state == expected_state, 'RESOLUTION_CONCURRENT_CHANGE')
        indexes = self.refresh_indexes(state, pending=pending)
        core.require([index for index, _ in readings] == indexes,
                     'BOUNDARY_REFRESH_REQUIRES_ACCEPTED_COMMANDS')
        records = []
        for index, evidence in readings:
            intent = state['intents'][index]
            chain = [entry for entry in state['resolutions'] if entry['index'] == index]
            core.require(now >= chain[-1]['recorded_at'], 'RESOLUTION_TIME_REVERSED')
            records.append(dict(self.context(), index=index, command=asdict(self.commands[index]),
                intent_sha256=contract.sha(intent), result_sha256=contract.sha(state['results'][index]),
                resolution_sequence=len(chain), previous_resolution_sha256=contract.sha(chain[-1]),
                evidence=evidence, evidence_sha256=contract.sha(evidence), recorded_at=now,
                evaluation=self.evaluate(index, intent, evidence, now)))
        with self.store.locked() as directory:
            core.require(self.inspect_locked(directory) == state, 'RESOLUTION_CONCURRENT_CHANGE')
            for record in records:
                self.store.write(directory, self.resolution_name(record['index'], record['resolution_sequence']), record)
            self._history_additions(directory, records)
        return records

    def finish(self, intent, response, readback, failure=None, *, diagnostic_timing=None):
        record = dict(intent, intent_sha256=contract.sha(intent),
            outcome='UNKNOWN' if failure is not None else 'OBSERVED',
            effect_outcome='UNKNOWN' if self.commands[intent['index']].modifying else 'NOT_APPLICABLE',
            response_sha256=contract.sha(response) if response is not None else None,
            readback_sha256=contract.sha(readback) if readback is not None else None,
            response=response, readback=readback, failure=failure, substantive_acceptance=False)
        if diagnostic_timing is not None:
            record['diagnostic_timing'] = diagnostic_timing
        with self.store.locked() as directory:
            state = self.inspect_locked(directory)
            index = intent['index']
            core.require(not state['unknown'] and len(state['intents']) == index + 1 and
                         len(state['results']) == index and state['intents'][index] ==
                         json.loads(core.canonical(intent)), 'DISPATCH_RESULT_SCOPE')
            self.store.write(directory, self.record_name(index, 'result'), record)
        return record

    def invoke(self, index, action, readback, now):
        with self.executing():
            return self.invoke_locked(index, action, readback, now)

    def invoke_locked(self, index, action, readback, now):
        intent = self.begin(index, now)
        timing = dict(scope='DIAGNOSTIC_NOT_AUTHORITY', started_at_ns=time.time_ns(),
            started_monotonic_ns=time.monotonic_ns())
        response = observation = None
        failure = None
        try:
            response = action()
            core.require(type(response) is dict, 'DISPATCH_ACK_SCHEMA')
        except Exception as error:
            failure = dict(phase='DISPATCH', reason=safe_reason(error), outcome='UNKNOWN')
        timing['effect_finished_monotonic_ns'] = time.monotonic_ns()
        try:
            observation = readback()
            core.require(type(observation) is dict, 'INDEPENDENT_READBACK_SCHEMA')
        except Exception as error:
            secondary = dict(phase='READBACK', reason=safe_reason(error), outcome='UNKNOWN')
            failure = dict(primary=failure, secondary=secondary) if failure else secondary
        timing['readback_finished_monotonic_ns'] = time.monotonic_ns()
        return self.finish(intent, response, observation, failure, diagnostic_timing=timing)

    def continue_commands(self, actions, observe, boundary, clock=None, accepted=None):
        core.require(self.acceptance is not None and len(actions) == len(self.commands),
                     'CONTINUATION_COMMAND_SET')
        clock = time.time if clock is None else clock
        with self.executing():
            for index, action in enumerate(actions):
                state = self.inspect()
                core.require(not state['unknown'], 'COMMAND_CHAIN_UNKNOWN_NO_REPLAY')
                if index < len(state['intents']):
                    if state['effective'][index] == 'APPLIED':
                        continue
                    try:
                        evidence = observe(index)
                    except Exception as error:
                        evidence = dict(readback_error=safe_reason(error))
                    self.resolve_locked(index, evidence, int(clock()))
                else:
                    boundary(index, int(clock()))
                    result = self.invoke_locked(index, action, lambda: observe(index), int(clock()))
                    self.resolve_locked(index, result['readback'], int(clock()))
                if self.inspect()['effective'][index] != 'APPLIED':
                    break
                if accepted is not None:
                    accepted(index)
        return self.recovery()

    def recovery(self):
        state = self.inspect()
        unknown = bool(state['unknown'] or len(state['intents']) != len(state['results']) or
                       any(entry['outcome'] != 'OBSERVED' or entry['effect_outcome'] == 'UNKNOWN'
                           for entry in state['results']))
        if self.acceptance is not None:
            unknown = bool(state['unknown'] or len(state['intents']) != len(state['results']) or
                           any(value != 'APPLIED' for value in state['effective']))
        complete = (self.acceptance is not None and not unknown and
                    len(state['effective']) == len(self.commands))
        return dict(state='RECONCILIATION_REQUIRED' if unknown else 'INDEPENDENT_STAGE_READBACK_REQUIRED',
                    automatic_replay=False, rollback=False, retirement=False,
                    substantive_acceptance=complete, dispatch=state)

    def accepted_resources(self):
        return self.resources_from_state(self.inspect())

    def pending_resource_readback(self, now):
        proof_started_monotonic_ns = time.monotonic_ns()
        state = self.inspect()
        indexes = self.refresh_indexes(state, pending=True)
        latest = {record['index']: record for record in state['resolutions']}
        freshness_diagnostic = self.resource_freshness_diagnostic(latest, now, proof_started_monotonic_ns)
        core.require(set(latest) == set(indexes) and
                     all(0 <= now - record['recorded_at'] < 2 for record in latest.values()),
                     'NATIVE_RESOURCE_READBACK_STALE')
        resources = self.resources_from_state(state)
        core.require(state == self.inspect(), 'NATIVE_RESOURCE_CHAIN_CHANGED')
        return resources

    def resources_from_state(self, state):
        core.require(not state['unknown'], 'COMMAND_CHAIN_UNKNOWN_NO_REPLAY')
        latest = {record['index']: record for record in state['resolutions']}
        resources = {}
        for index, record in latest.items():
            if state['effective'][index] != 'APPLIED':
                continue
            facts = record['evaluation']['facts']
            core.require(type(facts.get('resources')) is dict and
                         not resources.keys() & facts['resources'].keys(), 'STAGE_RESOURCE_PROOF_INCOMPLETE')
            resources.update(facts['resources'])
        transition.verify_runtime_intent(self.stage_intent, self.candidate.value['generation'], resources)
        return resources

    def bound_stage_proof(self, terminal):
        state = self.inspect()
        return self._bound_stage_proof_from_state(terminal, state)

    def _bound_stage_proof_from_state(self, terminal, state):
        core.require(not state['unknown'] and terminal.get('command_context') == self.context() and
                     terminal['intent_sha256'] == contract.sha(self.stage_intent) and
                     len(state['intents']) == len(state['results']) == len(self.commands),
                     'STAGE_ACCEPTED_PROOF_CHANGED')
        terminal_key = core.canonical(terminal)
        if self._boundary_history is not None and terminal_key in self._boundary_history['terminals']:
            core.require(state == self.inspect(), 'BOUNDARY_HISTORY_TERMINAL_CHANGED')
            return copy.deepcopy(self._boundary_history['terminals'][terminal_key])
        self._terminal_prefix_evaluations += 1
        chains = [[record for record in state['resolutions'] if record['index'] == index]
                  for index in range(len(self.commands))]
        counts = terminal.get('command_resolution_counts')
        if counts is not None:
            core.require(type(counts) is list and len(counts) == len(chains) and
                         all(type(count) is int and 0 < count <= len(chain) for count, chain in zip(counts, chains)),
                         'STAGE_ACCEPTED_PREFIX_COUNTS')
            options = [counts]
        else:
            choices = [[index + 1 for index, record in enumerate(chain)
                        if record['recorded_at'] <= terminal['terminal_at']] for chain in chains]
            combinations = 1
            for values in choices:
                combinations *= len(values)
            core.require(0 < combinations <= 4096, 'LEGACY_STAGE_PREFIX_REQUIRES_BOUNDED_RECONCILIATION')
            options = itertools.product(*choices)
        for selected in options:
            records = [record for record in state['resolutions'] if record['resolution_sequence'] < selected[record['index']]]
            effective = [chains[index][count - 1]['evaluation']['outcome'] for index, count in enumerate(selected)]
            prefix = dict(state, resolutions=records, effective=effective)
            if contract.sha(prefix) != terminal['command_chain_sha256']:
                continue
            core.require(all(value == 'APPLIED' for value in effective) and
                         all(record['recorded_at'] <= terminal['terminal_at'] for record in records) and
                         self.resources_from_state(prefix) == terminal['resources'], 'STAGE_ACCEPTED_PREFIX_UNVERIFIED')
            if self._boundary_history is not None:
                self._boundary_history['terminals'][terminal_key] = copy.deepcopy(prefix)
            return prefix
        raise core.Rejected('STAGE_ACCEPTED_PROOF_CHANGED')

    def resource_readback(self, terminal, now):
        proof_started_monotonic_ns = time.monotonic_ns()
        full = type(self.acceptance) is full_login.FullLoginAcceptance
        consumer = type(self.acceptance) is consumer_batch.ConsumerAcceptance
        core.require(type(self.acceptance) is command_acceptance.NativeCommandAcceptance or
                     full and full_login.verifier_allowed(self.acceptance.full_context.executor, self.acceptance) or
                     consumer and consumer_batch.verifier_allowed(self.acceptance.initial_context['executor'], self.acceptance),
                     'NATIVE_RESOURCE_SEMANTICS_REQUIRED')
        state = self.inspect()
        core.require(not state['unknown'] and len(state['effective']) == len(self.commands) and
                     all(value == 'APPLIED' for value in state['effective']), 'NATIVE_RESOURCE_CHAIN_UNKNOWN')
        self._bound_stage_proof_from_state(terminal, state)
        latest = {record['index']: record for record in state['resolutions']}
        freshness_diagnostic = self.resource_freshness_diagnostic(latest, now, proof_started_monotonic_ns)
        core.require(set(latest) == set(range(len(self.commands))) and
                     all(0 <= now - record['recorded_at'] < 2 for record in latest.values()),
                     'NATIVE_RESOURCE_READBACK_STALE')
        resources = self.resources_from_state(state)
        core.require(state == self.inspect(), 'NATIVE_RESOURCE_CHAIN_CHANGED')
        return NativeResourceReadback(dict(operation=self.operation, candidate_sha256=self.candidate.sha256,
            admission_sha256=self.admission.sha256, terminal_sha256=terminal['terminal_sha256'],
            intent_sha256=terminal['intent_sha256'], observed_at=now, resources=resources,
            command_chain_sha256=contract.sha(state), source_sha256=self.acceptance.source_sha256,
            **({'verifier_scope': full_login.SCHEMA} if full else
               {'verifier_scope': consumer_batch.SCHEMA} if consumer else {})), _RESOURCE_READBACK_TOKEN)

    def resource_freshness_diagnostic(self, latest, now, started):
        try:
            return dict(scope='DIAGNOSTIC_NOT_AUTHORITY', guard_now=now, checked_wall_ns=time.time_ns(),
                checked_monotonic_ns=time.monotonic_ns(), started_monotonic_ns=started,
                stage=self.stage_intent['stage'], historical_evaluations=self._historical_evaluations,
                terminal_prefix_evaluations=self._terminal_prefix_evaluations,
                reused_history=self._boundary_history is not None,
                resolutions=[dict(index=index, sequence=record['resolution_sequence'],
                    resolution_sha256=contract.sha(record), recorded_at=record['recorded_at'],
                    age=now-record['recorded_at']) for index, record in sorted(latest.items())])
        except Exception:
            return dict(scope='DIAGNOSTIC_NOT_AUTHORITY', incomplete=True)

    def effect_upper_bounds(self):
        state = self.inspect()
        core.require(not state['unknown'] and len(state['effective']) == len(self.commands) and
                     all(value == 'APPLIED' for value in state['effective']), 'COMMAND_EFFECT_TIME_UNRESOLVED')
        bounds, fingerprints = {}, {}
        for record in state['resolutions']:
            index = record['index']
            if record['evaluation']['outcome'] != 'APPLIED':
                bounds.pop(index, None)
                fingerprints.pop(index, None)
                continue
            facts = record['evaluation']['facts']
            observed_at = contract.timestamp(record['recorded_at'])
            fingerprint = contract.sha({key: value for key, value in facts.items() if key != 'observed_at'})
            if index not in bounds or fingerprints[index] != fingerprint:
                bounds[index] = observed_at
                fingerprints[index] = fingerprint
            else:
                core.require(observed_at >= bounds[index], 'COMMAND_OBSERVATION_CLOCK_REVERSED')
        core.require(set(bounds) == set(range(len(self.commands))), 'COMMAND_EFFECT_TIME_UNRESOLVED')
        return bounds


class StageExecutor:
    def __init__(self, native, candidate, previous, inventory, admission, root, *, authorization=None):
        self.native = native
        self.candidate = candidate
        self.previous = previous
        self.inventory = inventory
        self.admission = admission
        self.root = Path(root).absolute()
        self.store = ledger.DurableLedger(self.root)
        self.authorization = authorization
        self._boundary_dispatches = None
        if type(native) is primitives.PinnedPrimitives and native.scoped is not None:
            core.require(native.scoped['candidate'].raw == candidate.raw, 'NATIVE_EXECUTOR_CANDIDATE')
            if previous.origin == 'DISPOSABLE_BASELINE':
                full_timers.bind(native)
                full_login.bind(native)
            native.execution_context = (self.root, candidate, admission)
            native.execution_inventory = inventory
            native.execution_admission = admission
            native.execution_executor = self
            if getattr(native, 'live_inventory', None) is None and os.path.lexists(
                    self.root / ('native-context--' + candidate.value['operation'] + '.json')):
                self.restore_live_inventory()

    def readiness(self):
        return self.native.compatibility(self.previous, self.candidate)

    def native_preboot(self):
        core.require(type(self.native) is primitives.PinnedPrimitives and self.native.scoped is not None,
                     'NATIVE_PREBOOT_SCOPE')
        self.native.verify_sources()
        composition = self.native.scoped_composition()
        commands, actions = self.native.commands(self.candidate), self.native_actions()
        core.require(set(commands) == set(actions) == set(adapter.STAGES), 'NATIVE_PREBOOT_STAGE_SET')
        programs = native_plan.programs(self.previous, self.candidate, self.native.tools,
                                       Path(composition['plan']['successor']['bundle']))
        for name, source in programs.items():
            compile(source, '<native-preboot-' + name + '>', 'exec')
        for name in ('stage_source', 'qualify_source', 'rebind_worker_source', 'finish_source'):
            compile(getattr(composition['recovery'], name), '<native-preboot-' + name + '>', 'exec')
        if getattr(self.native, '_full_timer_binding', None) == full_timers.SCHEMA:
            full_timers.bind(self.native)
            compile(composition['recovery'].remote_source + full_timers.reader_source(),
                '<native-preboot-full-timer-reader>', 'exec')
            core.require(composition['recovery'].provenance['full_executor_timers'] == dict(
                schema=full_timers.SCHEMA, source_sha256=core.digest(Path(full_timers.__file__).read_bytes()),
                reader_sha256=core.digest(full_timers.reader_source().encode())), 'FULL_TIMER_PROVENANCE_CHANGED')
        if getattr(self.native, '_full_login_binding', None) == full_login.SCHEMA:
            full_login.bind(self.native)
            raw_login = full_login.source_bytes(self.native, composition['plan'])
            compile(raw_login, '<native-preboot-full-login-v4>', 'exec')
            core.require(commands[full_login.STAGE][0].source_sha256 == core.digest(raw_login),
                'FULL_LOGIN_CATALOG_BYTES_CHANGED')
        stages = {}
        for stage in adapter.STAGES:
            core.require(commands[stage] and len(commands[stage]) == len(actions[stage]) and
                         all(callable(action) for action in actions[stage]), 'NATIVE_PREBOOT_ACTION_MISSING')
            core.require(all(command.stage == stage and command.native_plan_sha256 == composition['plan']['_sha256']
                             for command in commands[stage]), 'NATIVE_PREBOOT_COMMAND_BINDING')
            for command in commands[stage]:
                contract.checksum(command.source_sha256)
            stages[stage] = dict(commands=len(commands[stage]), commands_sha256=contract.sha(
                [asdict(command) for command in commands[stage]]), actions_bound=True)
        return dict(scope='SOURCE_COMPLETENESS_ONLY', source_manifest=source_manifest(), stages=stages,
            candidate_sha256=self.candidate.sha256, native_plan_sha256=composition['plan']['_sha256'],
            effects_executed=False, physical_acceptance=False, production_authorization=False)

    @classmethod
    def from_native_context(cls, root, operation):
        core.require(re.fullmatch(r'recovery-\d{8}-\d{6}-[a-f0-9]{8}', operation), 'NATIVE_CONTEXT_OPERATION')
        context = json.loads(private_read(Path(root), 'native-context--' + operation + '.json'))
        core.require(context['schema'] == 'fc-owner-native-execution-context-v1' and context['operation'] == operation and
                     context['sources'] == source_manifest(), 'NATIVE_CONTEXT_READER_SOURCE')
        candidate = contract.FrozenDocument.freeze(context['candidate'])
        parent = context['previous']
        previous = contract.Predecessor(contract.FrozenDocument.freeze(parent['descriptor']), parent['plan_sha256'],
            parent['evidence_sha256'], tuple(parent['lineage']), parent['origin'])
        native = primitives.PinnedPrimitives(**context['native_parameters'],
            scoped=dict(candidate=candidate, previous=previous, sources=context['native_sources']))
        if previous.origin == 'DISPOSABLE_BASELINE':
            full_timers.bind(native)
            full_login.bind(native)
        saved = context['authorization']
        core.require(type(saved) is dict, 'NATIVE_CONTEXT_AUTHORIZATION_MISSING')
        values = dict(statement_path=Path(saved['statement_path']), signature_path=Path(saved['signature_path']),
            candidate=candidate, previous=previous, scratch=Path(saved['scratch']),
            commands={stage: [asdict(command) for command in commands]
                      for stage, commands in native.commands(candidate).items()})
        if saved['kind'] == 'DISPOSABLE':
            values.update(test_public_key=saved['test_public_key'], capsule=saved['capsule'],
                runner_sha256=saved['runner_sha256'], configuration=contract.FrozenDocument.freeze(saved['configuration']))
            authorization = operator_approval.DisposableApprovalRequest(**values)
        else:
            core.require(saved['kind'] == 'PRODUCTION', 'NATIVE_CONTEXT_AUTHORIZATION_KIND')
            authorization = operator_approval.ProductionApprovalRequest(**values)
        native.authorization = authorization
        return cls(native, candidate, previous, context['inventory'], contract.FrozenDocument.freeze(context['admission']),
                   root, authorization=authorization)

    def authorization_context(self):
        request = self.authorization
        if request is None:
            return None
        core.require(type(request) in (operator_approval.DisposableApprovalRequest, operator_approval.ProductionApprovalRequest),
                     'NATIVE_CONTEXT_AUTHORIZATION_TYPE')
        result = dict(kind='PRODUCTION', statement_path=str(request.statement_path), signature_path=str(request.signature_path),
            scratch=str(request.scratch), commands_sha256=contract.sha(request.commands))
        if type(request) is operator_approval.DisposableApprovalRequest:
            result.update(kind='DISPOSABLE', test_public_key=request.test_public_key, capsule=request.capsule,
                runner_sha256=request.runner_sha256, configuration=request.configuration.value)
        return result

    def generation_prefix(self):
        core.require(private_read(self.root, 'native-context--' + self.candidate.value['operation'] + '.json') ==
                     core.canonical(self.native_context()), 'NATIVE_GENERATION_CONTEXT_CHANGED')
        state = self.store.inspect_operation(self.candidate.value['operation'])
        count = adapter.STAGES.index('ACCEPT_NEW_GENERATION')
        core.require(not state['unknown'] and len(state['effective_terminals']) >= count and
                     len(state['intents']) > count, 'NATIVE_GENERATION_PREFIX_INCOMPLETE')
        journal = state['effective_terminals'][:count]
        transition.verify_journal(journal, self.candidate, self.admission, int(time.time()))
        dispatches = {}
        for index, terminal in enumerate(journal):
            intent = state['intents'][index]
            commands = self.native.commands(self.candidate)[intent['stage']]
            dispatch = DurableDispatch(self.root / (str(index).zfill(2) + '-dispatch'), self.candidate, self.admission,
                commands, acceptance=self.native.command_acceptance(intent), stage_intent=intent)
            core.require(dispatch.recovery()['substantive_acceptance'] is True, 'NATIVE_GENERATION_COMMAND_UNKNOWN')
            dispatch.bound_stage_proof(terminal)
            dispatches[intent['stage']] = dispatch
        return state, dispatches

    def generation_observations(self):
        state, dispatches = self.generation_prefix()
        observations = {}
        for stage in NATIVE_GENERATION_READBACKS:
            dispatch = dispatches[stage]
            command_state = dispatch.inspect()
            observations[stage] = [self.native.read_command(command, command_state['intents'][index],
                stage_intent=state['intents'][adapter.STAGES.index(stage)])
                for index, command in enumerate(dispatch.commands)]
        return observations

    def generation_facts(self, observations, now, *, accepted_material=None):
        state, dispatches = self.generation_prefix()
        core.require(type(observations) is dict and set(observations) == set(NATIVE_GENERATION_READBACKS),
                     'NATIVE_GENERATION_READBACKS_INCOMPLETE')
        facts, resources = {}, {}
        for stage in NATIVE_GENERATION_READBACKS:
            dispatch = dispatches[stage]
            snapshot = dispatch.inspect()
            core.require(len(observations[stage]) == len(dispatch.commands), 'NATIVE_GENERATION_COMMAND_READBACKS')
            stage_observations = observations[stage]
            if stage == 'VERIFY_CURRENT_MATERIAL' and accepted_material is not None:
                stage_observations = copy.deepcopy(stage_observations)
                for evidence in stage_observations:
                    evidence['observation'].pop('issuance', None)
            facts[stage] = [dispatch.acceptance.verify(command, snapshot['intents'][index],
                stage_observations[index], now) for index, command in enumerate(dispatch.commands)]
            for value in facts[stage]:
                core.require(not (resources.keys() & value['resources'].keys()), 'NATIVE_GENERATION_DUPLICATE_RESOURCE')
                resources.update(value['resources'])
        core.require(set(resources) == set(transition.resource_catalog(self.candidate.value['generation'])),
                     'NATIVE_GENERATION_RESOURCE_SET')
        material = facts['VERIFY_CURRENT_MATERIAL'][0]
        if accepted_material is None:
            core.require(material['issuance_proven'] is True and material.get('material_advancement') is not None,
                         'NATIVE_GENERATION_SCHEDULED_ISSUANCE_UNPROVEN')
        else:
            self.verify_generation_health(accepted_material, material)
        core.require(facts['STAGE_CONSUMERS'][0]['installed'] is True and
                     now < self.candidate.value['forward_expires_at'], 'NATIVE_GENERATION_CURRENT_BINDINGS')
        core.require(state == self.store.inspect_operation(self.candidate.value['operation']),
                     'NATIVE_GENERATION_STAGE_CHAIN_CHANGED')
        return facts, resources

    @staticmethod
    def verify_generation_health(accepted, current):
        core.require(accepted['issuance_proven'] is True and accepted.get('material_advancement') is not None and
                     current['crl_sequence'] >= accepted['crl_sequence'], 'NATIVE_GENERATION_HEALTH_REGRESSION')
        original, material = accepted['material'], current['material']
        if material['operation_id'] == original['operation_id']:
            core.require(current['crl_sequence'] == accepted['crl_sequence'] and all(
                material['nodes'][node]['material'] == original['nodes'][node]['material'] for node in ('NL1', 'NL2')),
                'NATIVE_GENERATION_SAME_OPERATION_MATERIAL_CHANGED')
        else:
            core.require(material['operation_id'].startswith('scheduled-') and
                         current['crl_sequence'] > accepted['crl_sequence'], 'NATIVE_GENERATION_NEW_HEALTH_OPERATION')
            baseline = dict(nodes={node: original['nodes'][node]['material'] for node in ('NL1', 'NL2')},
                directories={node: original['nodes'][node]['directory']['sha256'] for node in ('NL1', 'NL2')})
            core.require(command_acceptance.NativeCommandAcceptance.material_advancement(material, baseline) is not None,
                         'NATIVE_GENERATION_HEALTH_FIELDS_REQUIRED')

    def generation_scope(self):
        if type(self.authorization) is operator_approval.DisposableApprovalRequest:
            return operator_approval.DISPOSABLE_SCOPE
        core.require(type(self.authorization) is operator_approval.ProductionApprovalRequest,
                     'NATIVE_GENERATION_AUTHORIZATION_SCOPE_REQUIRED')
        return 'PRODUCTION_NATIVE_GENERATION'

    def generation_authorization(self, now):
        if self.generation_scope() == operator_approval.DISPOSABLE_SCOPE:
            verified = operator_approval.verify_disposable_signature(self.authorization, now)
            return dict(scope=self.generation_scope(), statement_sha256=verified['statement_sha256'], verified_at=now)
        verified = operator_approval.verify_existing_operator(self.authorization, now)
        return dict(scope=self.generation_scope(), statement_sha256=verified.statement_sha256, verified_at=now)

    def write_native_generation(self):
        self.native.native_plan()
        observations = self.generation_observations()
        now = int(time.time())
        facts, resources = self.generation_facts(observations, now)
        state, dispatches = self.generation_prefix()
        snapshots = {}
        for stage, dispatch in dispatches.items():
            snapshot = dispatch.inspect()
            snapshots[stage] = dict(command_context=dispatch.context(), intent_sha256=contract.sha(dispatch.stage_intent),
                command_chain_sha256=contract.sha(snapshot), resources=dispatch.accepted_resources(),
                command_resolution_counts=[sum(value['index'] == index for value in snapshot['resolutions'])
                                           for index in range(len(dispatch.commands))])
        position = adapter.STAGES.index('ACCEPT_NEW_GENERATION')
        receipt = dict(schema=NATIVE_GENERATION_SCHEMA, scope=self.generation_scope(),
            operation=self.candidate.value['operation'], candidate_sha256=self.candidate.sha256,
            native_plan_sha256=self.native.scoped_composition()['plan']['_sha256'],
            predecessor_sha256=self.previous.descriptor.sha256, admission_sha256=self.admission.sha256,
            inventory_sha256=contract.sha(self.inventory), context_sha256=contract.sha(self.native_context()),
            source_manifest=source_manifest(), accepted_at=now,
            original_deadline=self.admission.value['expires_at'],
            accept_intent_sha256=contract.sha(state['intents'][position]),
            journal_prefix=[value['terminal_sha256'] for value in state['effective_terminals'][:position]],
            command_snapshots=snapshots, lineage=[*self.previous.lineage, self.candidate.value['operation']],
            resources=resources, bindings=self.candidate.value['consumer_bindings'],
            creation_readbacks=observations,
            material=facts['VERIFY_CURRENT_MATERIAL'][0], timers=facts['RESTORE_OWN_TIMERS'][0],
            login=facts['PREPARE_LOGIN_LAUNCHER'][0], authorization=self.generation_authorization(now))
        directory = os.open(self.native.successor_root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            write_file(directory, 'accepted-native.json', core.canonical(receipt))
        finally:
            os.close(directory)
        return dict(receipt_sha256=contract.sha(receipt), scope=receipt['scope'],
                    operation=receipt['operation'], final_stage_terminal_required=True)

    def read_native_generation_observation(self):
        raw = private_read(self.native.successor_root, 'accepted-native.json')
        observations = self.generation_observations()
        return dict(operation=self.candidate.value['operation'],
            plan_sha256=self.native.scoped_composition()['plan']['_sha256'], read_only=True,
            observed_at=int(time.time()), monotonic_ns=time.monotonic_ns(),
            boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(), receipt=json.loads(raw),
            receipt_sha256=core.digest(raw), readbacks=observations)

    def verify_native_generation_observation(self, observation, now, *, complete=False):
        receipt = observation['receipt']
        core.require(receipt['schema'] == NATIVE_GENERATION_SCHEMA and receipt['scope'] == self.generation_scope() and
                     receipt['operation'] == self.candidate.value['operation'] and
                     receipt['candidate_sha256'] == self.candidate.sha256 and
                     receipt['native_plan_sha256'] == self.native.scoped_composition()['plan']['_sha256'] and
                     receipt['predecessor_sha256'] == self.previous.descriptor.sha256 and
                     receipt['admission_sha256'] == self.admission.sha256 and
                     receipt['inventory_sha256'] == contract.sha(self.inventory) and
                     receipt['context_sha256'] == contract.sha(self.native_context()) and
                     receipt['source_manifest'] == source_manifest() and
                     receipt['original_deadline'] == self.admission.value['expires_at'] and
                     receipt['lineage'] == [*self.previous.lineage, self.candidate.value['operation']] and
                     receipt['bindings'] == self.candidate.value['consumer_bindings'] and
                     receipt['authorization'] == self.generation_authorization(receipt['accepted_at']),
                     'NATIVE_GENERATION_RECEIPT_BINDING')
        core.require(receipt['accepted_at'] <= observation['observed_at'] <= now and
                     now - observation['observed_at'] < 120 and
                     observation['receipt_sha256'] == contract.sha(receipt) and
                     private_read(self.native.successor_root, 'accepted-native.json') == core.canonical(receipt),
                     'NATIVE_GENERATION_FILE_CHANGED')
        state, dispatches = self.generation_prefix()
        position = adapter.STAGES.index('ACCEPT_NEW_GENERATION')
        core.require(receipt['accept_intent_sha256'] == contract.sha(state['intents'][position]) and
                     receipt['journal_prefix'] == [value['terminal_sha256'] for value in state['effective_terminals'][:position]] and
                     set(receipt['command_snapshots']) == set(dispatches), 'NATIVE_GENERATION_LEDGER_CHANGED')
        for stage, dispatch in dispatches.items():
            dispatch.bound_stage_proof(receipt['command_snapshots'][stage])
        creation, created_resources = self.generation_facts(receipt['creation_readbacks'], receipt['accepted_at'])
        core.require(receipt['resources'] == created_resources and
                     receipt['material'] == creation['VERIFY_CURRENT_MATERIAL'][0] and
                     receipt['timers'] == creation['RESTORE_OWN_TIMERS'][0] and
                     receipt['login'] == creation['PREPARE_LOGIN_LAUNCHER'][0],
                     'NATIVE_GENERATION_PRODUCER_FACTS_CHANGED')
        facts, resources = self.generation_facts(observation['readbacks'], now,
                                               accepted_material=creation['VERIFY_CURRENT_MATERIAL'][0])
        if complete:
            core.require(len(state['effective_terminals']) == len(adapter.STAGES), 'NATIVE_GENERATION_TERMINAL_MISSING')
            intent = state['intents'][position]
            dispatch = DurableDispatch(self.root / (str(position).zfill(2) + '-dispatch'), self.candidate, self.admission,
                self.native.commands(self.candidate)['ACCEPT_NEW_GENERATION'],
                acceptance=self.native.command_acceptance(intent), stage_intent=intent)
            core.require(dispatch.recovery()['substantive_acceptance'] is True, 'NATIVE_GENERATION_ACCEPTANCE_UNKNOWN')
            dispatch.bound_stage_proof(state['effective_terminals'][position])
            transition.verify_journal(state['effective_terminals'], self.candidate, self.admission, now, complete=True)
        return dict(resources={}, receipt_sha256=contract.sha(receipt), scope=receipt['scope'],
            lineage=receipt['lineage'], observed_at=observation['observed_at'],
            accepted_generation=complete, current_resources=resources, current_material=facts['VERIFY_CURRENT_MATERIAL'][0])

    def read_native_generation(self, *, expected_scope):
        core.require(expected_scope == self.generation_scope(), 'NATIVE_GENERATION_READER_SCOPE')
        observed = self.read_native_generation_observation()
        return self.verify_native_generation_observation(observed, int(time.time()), complete=True)

    def native_predecessor(self, *, expected_scope):
        core.require(expected_scope == self.generation_scope(), 'NATIVE_GENERATION_READER_SCOPE')
        return self.native_predecessor_from_observation(self.read_native_generation_observation(),
                                                       expected_scope=expected_scope)

    def native_predecessor_from_observation(self, observation, *, expected_scope, verified_at=None):
        core.require(expected_scope == self.generation_scope(), 'NATIVE_GENERATION_READER_SCOPE')
        proof = self.verify_native_generation_observation(observation,
            int(time.time()) if verified_at is None else verified_at, complete=True)
        descriptor = self.candidate.value['generation']
        plan = self.native.scoped_composition()['plan']
        if plan.get('disposable_runtime') is not None:
            core.require(expected_scope == operator_approval.DISPOSABLE_SCOPE, 'NATIVE_RUNTIME_PROFILE_PRODUCTION_FORBIDDEN')
            descriptor['disposable_runtime'] = plan['disposable_runtime']
        descriptor.update(plan_sha256=plan['_sha256'], accepted_evidence_sha256=proof['receipt_sha256'],
            acceptance_scope='NATIVE_ACCEPTED_GENERATION', simulation_only=expected_scope == operator_approval.DISPOSABLE_SCOPE,
            native_acceptance=dict(scope=expected_scope, ledger_root=str(self.root), operation=descriptor['operation'],
                receipt_sha256=proof['receipt_sha256'], sources_sha256=contract.sha(source_manifest())))
        origin = 'DISPOSABLE_ACCEPTED_GENERATION' if expected_scope == operator_approval.DISPOSABLE_SCOPE else 'NATIVE_ACCEPTED_GENERATION'
        return contract.Predecessor(contract.FrozenDocument.freeze(descriptor), plan['_sha256'], proof['receipt_sha256'],
                                    tuple(proof['lineage']), origin), proof

    def authorize(self):
        if type(self.authorization) is operator_approval.DisposableApprovalRequest:
            core.require(type(self.native) is primitives.PinnedPrimitives and self.native.scoped is not None and
                         self.native.authorization == self.authorization and
                         self.authorization.candidate.raw == self.candidate.raw and self.authorization.previous == self.previous,
                         'DISPOSABLE_EXECUTOR_SCOPE')
            core.require(type(self.native.live_inventory) is primitives.preflight.LiveInventory,
                         'DIRECT_LIVE_COLLECTION_REQUIRED')
            self.native.live_inventory.verify(self.inventory['collector'], contract.SOURCE_HASHES['owner_week_preflight.py'])
            return self.native.authorize_disposable()
        if self.authorization is not None:
            core.require(type(self.authorization) is operator_approval.ProductionApprovalRequest and
                         self.authorization.candidate.raw == self.candidate.raw and
                         self.authorization.previous == self.previous, 'OPERATOR_APPROVAL_EXECUTOR_SCOPE')
            commands = {stage: [asdict(command) for command in values]
                        for stage, values in self.native.commands(self.candidate).items()}
            core.require(self.authorization.commands == commands, 'OPERATOR_APPROVAL_COMMANDS_CHANGED')
        contract.authorize_production(self.authorization)
        if getattr(self.native, 'scoped', None) is not None:
            core.require(type(self.native.live_inventory) is primitives.preflight.LiveInventory and
                         self.native.authorization == self.authorization, 'DIRECT_LIVE_COLLECTION_REQUIRED')
            self.native.live_inventory.verify(self.inventory['collector'],
                                              contract.SOURCE_HASHES['owner_week_preflight.py'])
        core.require(self.readiness()['status'] == 'READY', 'PRODUCTION_PLAN_NOT_READY')

    def check_boundary(self, stage, now, current, switch_receipt=None):
        return contract.check_stage_boundary(stage, self.admission, self.candidate, self.inventory,
                                             self.previous, now, current, switch_receipt)

    def collect_boundary(self, stage, *, pending_dispatch=None):
        core.require(self._boundary_dispatches is None, 'BOUNDARY_HISTORY_COLLECT_NESTED')
        self._boundary_dispatches = {}
        try:
            with ExitStack() as history_scopes:
                return self._collect_boundary(stage, pending_dispatch=pending_dispatch, history_scopes=history_scopes)
        finally:
            self._boundary_dispatches = None

    def boundary_dispatch(self, root, candidate, admission, commands, intent):
        if self._boundary_dispatches is None:
            return None
        dispatch = self._boundary_dispatches.get(intent['stage'])
        if dispatch is not None:
            core.require(type(dispatch) is DurableDispatch and
                dispatch.store.root == Path(root).absolute() and dispatch.candidate.raw == candidate.raw and
                dispatch.admission.raw == admission.raw and dispatch.commands == tuple(commands) and
                dispatch.stage_intent == intent and candidate.raw == self.candidate.raw and
                admission.raw == self.admission.raw, 'BOUNDARY_HISTORY_DEPENDENCY_SCOPE')
            if dispatch._boundary_history is None or not dispatch._boundary_history['active']:
                return None
        return dispatch

    def _collect_boundary(self, stage, *, pending_dispatch, history_scopes):
        started_monotonic_ns = time.monotonic_ns()
        core.require(type(self.native) is primitives.PinnedPrimitives and self.native.scoped is not None,
                     'NATIVE_BOUNDARY_COLLECTOR_REQUIRED')
        self.native.verify_sources()
        state = self.store.inspect_operation(self.candidate.value['operation'])
        position = adapter.STAGES.index(stage)
        journal = state['effective_terminals'][:position]
        core.require(not state['unknown'] and len(journal) == position and
                     all(terminal['outcome'] == 'APPLIED' for terminal in journal), 'NATIVE_BOUNDARY_STAGE_UNKNOWN')
        transition.verify_journal(journal, self.candidate, self.admission, int(time.time()))
        generation = self.candidate.value['generation']
        catalog = transition.resource_catalog(generation)
        switched = adapter.STAGES.index('SWITCH_CONSUMERS')
        if position > switched:
            core.require(journal[switched]['effect_at'] < self.admission.value['expires_at'],
                         'SWITCH_OUTSIDE_ADMISSION')
        evidence = self.root / 'boundary-observations' / str(time.time_ns())
        evidence.mkdir(mode=0o700, parents=True)
        boundary_directory = evidence
        parent = primitives.preflight.observe_boundary(self.previous.descriptor.value, generation,
            self.native.tools, self.native.predecessor_root, self.native.login_source, evidence,
            verify_parent=position <= switched)
        parent_finished_ns = time.monotonic_ns()
        observations = {host: value['occupied'] for host, value in
            [('RU', parent['RU']), *parent['NL_inventory'].items()]}
        observations['OWNER'] = {category: [] for category in ('ports', 'units', 'sockets', 'directories')}
        for spec in catalog.values():
            if spec['host'] != 'OWNER':
                continue
            present = (primitives.preflight.unit_state(spec['name']).get('LoadState') != 'not-found'
                       if spec['category'] == 'units' else os.path.lexists(spec['path']))
            if present:
                observations['OWNER'][spec['category']].append(spec['name'])
        pending = []
        requests = []
        dispatches = {}
        read_states = {}
        command_catalog = None
        for index, intent in enumerate(state['intents'][:position + 1]):
            selected = intent['stage']
            if command_catalog is None:
                command_catalog = self.native.commands(self.candidate)
            commands = command_catalog[selected]
            dispatch = (pending_dispatch if index == position and pending_dispatch is not None else
                DurableDispatch(self.root / (str(index).zfill(2) + '-dispatch'), self.candidate, self.admission,
                    commands, acceptance=self.native.command_acceptance(intent), stage_intent=intent))
            if index == position and pending_dispatch is not None:
                core.require(type(dispatch) is DurableDispatch and dispatch.candidate.raw == self.candidate.raw and
                             dispatch.admission.raw == self.admission.raw and dispatch.stage_intent == intent and
                             dispatch.commands == tuple(commands) and
                             dispatch.store.root == self.root / (str(index).zfill(2) + '-dispatch'),
                             'NATIVE_BOUNDARY_DISPATCH_SCOPE')
            if dispatch is not pending_dispatch:
                history_scopes.enter_context(dispatch.executing())
            history_scopes.enter_context(dispatch.verified_boundary_history())
            if dispatch._boundary_history is not None:
                self._boundary_dispatches[selected] = dispatch
            dispatch_state = dispatch.inspect()
            core.require(not dispatch_state['unknown'], 'NATIVE_BOUNDARY_COMMAND_UNKNOWN')
            if index < position:
                dispatch.bound_stage_proof(journal[index])
                core.require(dispatch_state['effective'] == ['APPLIED'] * len(commands),
                             'NATIVE_BOUNDARY_COMMAND_UNKNOWN')
            if not intent['resource_expectations']:
                continue
            for command_index in dispatch.refresh_indexes(dispatch_state, pending=index == position):
                requests.append(dict(command=commands[command_index],
                    intent=dispatch_state['intents'][command_index], stage_intent=intent))
                pending.append((dispatch, command_index))
            dispatches[selected] = dispatch
            read_states[selected] = dispatch_state
        reads_started_ns = time.monotonic_ns()
        readbacks = self.native.read_command_batch(requests)
        reads_finished_ns = time.monotonic_ns()
        timer_observation = self.native.read_timer_holds() if stage == 'RESTORE_OWN_TIMERS' else None
        core.require(type(readbacks) is list and len(readbacks) == len(pending), 'NATIVE_BOUNDARY_READBACK_COUNT')
        for selected, dispatch in dispatches.items():
            readings = [(index, evidence) for (owner, index), evidence in zip(pending, readbacks)
                        if owner is dispatch]
            resolutions = dispatch.refresh_readbacks(readings, read_states[selected],
                reserved=True, pending=adapter.STAGES.index(selected) == position)
            core.require(all(record['evaluation']['outcome'] == 'APPLIED' for record in resolutions),
                         'NATIVE_BOUNDARY_RESOURCE_UNKNOWN')
        now = int(time.time())
        proofs, facts = {}, {}
        for selected, dispatch in dispatches.items():
            index = adapter.STAGES.index(selected)
            if index < position:
                proofs[selected] = dispatch.resource_readback(journal[index], now)
                facts.update(json.loads(proofs[selected].raw)['resources'])
            else:
                facts.update(dispatch.pending_resource_readback(now))
        resources = {}
        occupied = {category: set() for category in ('ports', 'units', 'sockets', 'directories')}
        for identity, spec in catalog.items():
            present = spec['name'] in observations[spec['host']][spec['category']]
            observation = dict(observed_at=now, present=present)
            if present:
                occupied[spec['category']].add(spec['name'])
                observation.update(operation=None, plan_sha256=None, facts={})
                if identity in facts:
                    observation.update(operation=self.candidate.value['operation'], plan_sha256=self.candidate.sha256,
                        facts=facts[identity])
                    index = adapter.STAGES.index(spec['stage'])
                    if index < position:
                        observation.update(terminal_sha256=journal[index]['terminal_sha256'],
                            intent_sha256=journal[index]['intent_sha256'])
            resources[identity] = observation
        result = dict(operation=self.candidate.value['operation'], plan_sha256=self.candidate.sha256,
            observed_at=now, predecessor=transition.stable_predecessor(
                parent if position <= switched else self.inventory['collector']),
            predecessor_scope='FRESH_LIVE' if position <= switched else 'ADMISSION_BASELINE_ONLY_POST_SWITCH',
            predecessor_sha256=self.previous.descriptor.sha256, journal=journal, resources=resources,
            occupied={category: sorted(values) for category, values in occupied.items()},
            native_resource_readbacks=proofs)
        if position > switched:
            carriers = dispatches['STAGE_CONSUMERS'].inspect()['resolutions'][-1]['evaluation']['facts']
            core.require(carriers['installed'] is True, 'NATIVE_BOUNDARY_BINDINGS_UNKNOWN')
            terminal = journal[switched]
            invocation = terminal['native_switch']['worker_invocation']
            bindings = {role: self.candidate.value['operation'] for role in adapter.CONSUMERS}
            independent = dict(operation=self.candidate.value['operation'], plan_sha256=self.candidate.sha256,
                admission_sha256=self.admission.sha256, invocation_id=invocation, bindings=bindings)
            result['switch_receipt'] = dict(independent, acknowledged=True,
                acknowledgement_kind='SEMANTIC_WORKER_AND_BINDINGS', independent=independent,
                old_operation=self.previous.descriptor.value['operation'], terminal=dict(terminal, read_at=now))
            owner = next(value for value in facts.values() if value['host'] == 'OWNER' and
                         value['category'] == 'units' and value['name'] == generation['paths']['owner_unit'])
            result.update(bindings=self.candidate.value['consumer_bindings'], authority='UNCHANGED_RU_ONLY',
                unresolved_intents=[], owner_invocation=owner['unit_readback']['invocation_id'])
            if timer_observation is not None:
                primitives.verify_native_timer_holds(timer_observation, self.candidate.value['operation'],
                    self.native.scoped_composition()['plan']['_sha256'], restored=False)
                originals = {unit: dict(active_state=value['ActiveState'], unit_file_state=value['UnitFileState'])
                             for unit, value in timer_observation['records']['timers-hold-intent']['timers'].items()}
                core.require(originals == terminal['intent']['timer_originals'] and
                             timer_observation['definitions'] == terminal['intent']['timer_definitions'],
                             'NATIVE_BOUNDARY_TIMER_ORIGINAL_CHANGED')
                result['own_holds'] = terminal['timer_holds']
        core.require(state == self.store.inspect_operation(self.candidate.value['operation']),
                     'NATIVE_BOUNDARY_STAGE_CHAIN_CHANGED')
        sandbox_timing = dict(scope='DIAGNOSTIC_NOT_ADMISSION', stage=stage,
            started_monotonic_ns=started_monotonic_ns, parent_finished_monotonic_ns=parent_finished_ns,
            command_reads_started_monotonic_ns=reads_started_ns,
            command_reads_finished_monotonic_ns=reads_finished_ns, command_reads=len(requests),
            finished_monotonic_ns=time.monotonic_ns())
        (boundary_directory / 'timing.json').write_bytes(core.canonical(sandbox_timing))
        result.update(collection_completed_at=int(time.time()), collection_completed_monotonic_ns=time.monotonic_ns())
        return result

    def fresh_boundary(self, stage, now, current, switch_receipt, *, pending_dispatch=None):
        collected = current is None or callable(current)
        completion_ns = None
        if current is None:
            current = self.collect_boundary(stage, pending_dispatch=pending_dispatch)
            now = current['observed_at']
            switch_receipt = current.get('switch_receipt', switch_receipt)
        elif callable(current):
            current = current()
            now = int(time.time())
            completion_ns = time.monotonic_ns()
        if adapter.STAGES.index(stage) <= adapter.STAGES.index('SWITCH_CONSUMERS'):
            contract.validate_admission(self.admission, self.candidate, self.inventory, self.previous,
                                        int(time.time()) if collected else now)
        if collected:
            completed_at = now
            if completion_ns is None:
                completed_at = current.get('collection_completed_at')
                completion_ns = current.get('collection_completed_monotonic_ns')
            core.require(type(completed_at) is int and type(completion_ns) is int and
                         0 <= int(time.time()) - completed_at < 2 and
                         0 <= time.monotonic_ns() - completion_ns < 2_000_000_000,
                         'NATIVE_BOUNDARY_COMPLETION_STALE')
        return now, current, switch_receipt

    def reserve(self, now):
        contract.validate_admission(self.admission, self.candidate, self.inventory, self.previous, now)
        if type(self.native) is primitives.PinnedPrimitives and self.native.scoped is not None:
            live = self.native.live_inventory
            core.require(type(live) is primitives.preflight.LiveInventory, 'DIRECT_LIVE_COLLECTION_REQUIRED')
            live.verify(self.inventory['collector'], contract.SOURCE_HASHES['owner_week_preflight.py'])
            clock = live.value['local_clock']
            core.require(clock == dict(boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                started_monotonic_ns=live._started_monotonic_ns) and
                0 <= time.monotonic_ns() - clock['started_monotonic_ns'] < 120_000_000_000,
                'NATIVE_CONTEXT_COLLECTOR_CLOCK')
            context = self.native_context()
            with self.store.locked() as directory:
                self.store.write(directory, 'native-context--' + self.candidate.value['operation'] + '.json', context)
        return self.store.reserve_operation_id(self.candidate.value['operation'], self.candidate.sha256,
                                              self.admission.sha256)

    def native_context(self):
        return dict(schema='fc-owner-native-execution-context-v1', operation=self.candidate.value['operation'],
            candidate=self.candidate.value, previous=dict(descriptor=self.previous.descriptor.value,
                origin=self.previous.origin, lineage=list(self.previous.lineage),
                plan_sha256=self.previous.plan_sha256, evidence_sha256=self.previous.evidence_sha256),
            inventory=self.inventory, admission=self.admission.value, sources=source_manifest(),
            native_sources=self.native.scoped['sources'], authorization=self.authorization_context(),
            native_parameters=dict(tools=str(self.native.tools), predecessor_root=str(self.native.predecessor_root),
                successor_root=str(self.native.successor_root), login_source=str(self.native.login_source)),
            native_plan_sha256=self.native.scoped_composition()['plan']['_sha256'])

    def restore_live_inventory(self):
        core.require(type(self.native) is primitives.PinnedPrimitives and self.native.scoped is not None,
                     'NATIVE_CONTEXT_READER_REQUIRED')
        name = 'native-context--' + self.candidate.value['operation'] + '.json'
        with self.store.locked() as directory:
            context = self.store.read(directory, name)
        core.require(context == self.native_context(), 'NATIVE_CONTEXT_CHANGED')
        state = self.store.inspect_operation(self.candidate.value['operation'])
        core.require(not state['unknown'] and state['reservation'] is not None and
                     state['reservation']['plan_sha256'] == self.candidate.sha256 and
                     state['reservation']['admission_sha256'] == self.admission.sha256,
                     'NATIVE_CONTEXT_RESERVATION')
        contract.validate_admission(self.admission, self.candidate, self.inventory, self.previous,
                                    self.admission.value['admitted_at'])
        document = self.inventory['collector']
        clock = document['local_clock']
        core.require(set(clock) == {'boot_id', 'started_monotonic_ns'} and
                     re.fullmatch(r'[a-f0-9-]{36}', clock['boot_id']) and
                     type(clock['started_monotonic_ns']) is int and clock['started_monotonic_ns'] > 0,
                     'NATIVE_CONTEXT_COLLECTOR_CLOCK')
        restored = primitives.preflight.LiveInventory(document, contract.SOURCE_HASHES['owner_week_preflight.py'],
            clock['started_monotonic_ns'], primitives.preflight._LIVE_COLLECTION_TOKEN)
        contract.validate_final_inventory(self.inventory, self.candidate, self.previous, restored,
                                           self.admission.value['admitted_at'])
        self.native.live_inventory = restored
        return restored

    def persist_intent(self, stage, now, current, switch_receipt=None):
        self.check_boundary(stage, now, current, switch_receipt)
        catalog = transition.resource_catalog(self.candidate.value['generation'])
        selected = {name: spec for name, spec in catalog.items() if spec['stage'] == stage}
        ports = {name for name, spec in selected.items() if spec['category'] == 'ports'}
        runtime_units = current.get('runtime_units', {}) if ports else {}
        controller_chain = bool(ports) and type(self.native) is primitives.PinnedPrimitives and self.native.scoped is not None
        if controller_chain:
            runtime_units = {identity: self.candidate.value['generation']['paths']['owner_unit'] for identity in ports}
        core.require(type(runtime_units) is dict and set(runtime_units) == ports and
                     all(type(unit) is str and unit for unit in runtime_units.values()), 'RUNTIME_UNITS_READBACK_REQUIRED')
        intent = dict(operation=self.candidate.value['operation'], plan_sha256=self.candidate.sha256,
            admission_sha256=self.admission.sha256, stage=stage, ledger_id=self.admission.sha256,
            sequence=adapter.STAGES.index(stage) * 10 + 1, recorded_at=now,
            preserve_sha256=contract.sha(self.candidate.value['cleanup']['preserve']),
            resource_expectations=selected, runtime_units=runtime_units)
        if controller_chain:
            intent['runtime_unit_binding'] = 'OWNER_SESSION_CHAIN_V1'
        if stage == 'SWITCH_CONSUMERS' and type(self.native) is primitives.PinnedPrimitives and self.native.scoped is not None:
            timers = self.native.read_timer_holds()
            core.require(not timers['records'], 'SWITCH_ALREADY_HAS_NATIVE_INTENT')
            originals = {unit: dict(active_state=value['ActiveState'], unit_file_state=value['UnitFileState'])
                         for unit, value in timers['timers'].items()}
            if getattr(self.native, '_full_timer_binding', None) == full_timers.SCHEMA:
                originals = full_timers.intent_originals(timers, self.candidate.value['operation'],
                    self.native.scoped_composition()['plan']['_sha256'])
                intent['ordered_timer_prestate'] = timers['ordered_prestate']
            core.require(set(originals) == {adapter.UNITS[role].replace('.service', '.timer')
                         for role in ('renewal', 'directory')} and all(value['active_state'] == 'active'
                         for value in originals.values()), 'SWITCH_ORIGINAL_TIMERS')
            intent['timer_originals'] = originals
            intent['timer_definitions'] = timers['definitions']
        if stage == 'RESTORE_OWN_TIMERS' and type(self.native) is primitives.PinnedPrimitives and self.native.scoped is not None:
            composition = self.native.scoped_composition()
            material = composition['verifier'].strict_verify_current(composition['plan'])
            baseline = composition['verifier'].scheduled_status(composition['plan'])
            composition['verifier'].check_scheduled_baseline(baseline, composition['plan'])
            observed_at = int(time.time())
            sequence = contract.verify_material(material, observed_at)
            intent.update(recorded_at=observed_at, scheduled_baseline=baseline,
                material_baseline=dict(operation_id=material['operation_id'], crl_sequence=sequence,
                    material_sha256=contract.sha(material),
                    directories={node: material['nodes'][node]['directory']['sha256'] for node in ('NL1', 'NL2')},
                    nodes={node: value['material'] for node, value in material['nodes'].items()}))
        self.store.persist_intent(intent)
        return intent

    def observe_natural_receipt(self, baseline, current, material, now, *, stage_readback, switch_receipt):
        self.check_boundary('OBSERVE_SCHEDULED_SERVICES', now, stage_readback, switch_receipt)
        plan = dict(operation=self.candidate.value['operation'], _sha256=self.candidate.sha256)
        evaluation = self.native.verifier.evaluate_scheduled(baseline, current, plan)
        if evaluation['pending']:
            return dict(contract.waiting_state(self.candidate, self.previous, now), scheduled=evaluation,
                        issuance_proven=False)
        if material is None or material.get('operation_id') == self.inventory['collector']['health']['operation_id']:
            return dict(contract.waiting_state(self.candidate, self.previous, now), scheduled=evaluation,
                        issuance_proven=False, reason='NO_NEW_SCHEDULED_ISSUANCE')
        sequence = contract.verify_material(material, now)
        baseline_sequence = contract.verify_material(self.inventory['collector']['health'],
                                                     self.inventory['collector']['health']['observed_at'])
        core.require(material['operation_id'].startswith('scheduled-') and sequence > baseline_sequence,
                     'SCHEDULED_MATERIAL_DID_NOT_ADVANCE')
        return dict(phase='SCHEDULED_MATERIAL_OBSERVED', scheduled=evaluation, material=material,
                    issuance_proven=False, required='INDEPENDENT_LAUNCHER_CHILD_AND_STAGE_ACCEPTANCE')

    def execute_native_stage(self, stage, now, current=None, switch_receipt=None):
        core.require(stage in adapter.STAGES, 'UNKNOWN_STAGE')
        if getattr(self.native, 'scoped', None) is not None:
            state = self.store.inspect_operation(self.candidate.value['operation'])
            core.require(not state['unknown'], 'NATIVE_STAGE_CHAIN_UNKNOWN')
            if len(state['intents']) > adapter.STAGES.index(stage):
                return self.dispatch_reserved_native_stage(stage, now, current, switch_receipt)
        self.authorize()
        checked_at, snapshot, confirmed = self.fresh_boundary(stage, now, current, switch_receipt)
        self.persist_intent(stage, checked_at, snapshot, confirmed)
        return self.dispatch_reserved_native_stage(stage, now, current, switch_receipt,
            prepared_boundary=(checked_at, snapshot, confirmed) if current is None else None)

    def continue_native_execution(self, *, technical=False):
        core.require(type(self.native) is primitives.PinnedPrimitives and self.native.scoped is not None,
                     'NATIVE_CONTINUATION_EXECUTOR_REQUIRED')
        core.require(type(technical) is bool and (not technical or
            type(self.authorization) is operator_approval.DisposableApprovalRequest and
            self.authorization.configuration.value.get('technical_pre_switch') is True),
            'NATIVE_TECHNICAL_DISPOSABLE_ONLY')
        while True:
            state = self.store.inspect_operation(self.candidate.value['operation'])
            core.require(not state['unknown'] and state['reservation'] is not None, 'NATIVE_CONTINUATION_LEDGER_UNKNOWN')
            terminals = state['effective_terminals']
            confirmed = terminals[:-1] if terminals and terminals[-1]['outcome'] != 'APPLIED' else terminals
            transition.verify_journal(confirmed, self.candidate, self.admission, int(time.time()))
            pending = len(state['intents']) > len(terminals) or (terminals and terminals[-1]['outcome'] != 'APPLIED')
            index = len(state['intents']) - 1 if pending else len(state['intents'])
            if technical and not pending and index == adapter.STAGES.index('OBSERVE_SCHEDULED_SERVICES'):
                cleanup = full_login.close(self) if getattr(self.native, '_full_login_binding', None) else None
                if getattr(self.native, '_full_login_binding', None):
                    core.require(type(cleanup) is dict and cleanup.get('cleanup_confirmed') is True and
                        type(cleanup.get('os_exit')) is int and cleanup['os_exit'] == 0,
                        'NATIVE_TECHNICAL_LOGIN_CLEANUP_UNKNOWN')
                return dict(state=state, technical_complete=True, physical_qualification=False, login_cleanup=cleanup)
            if index == len(adapter.STAGES):
                return state
            core.require(0 <= index < len(adapter.STAGES), 'NATIVE_CONTINUATION_STAGE_POSITION')
            result = self.execute_native_stage(adapter.STAGES[index], int(time.time()))
            after = self.store.inspect_operation(self.candidate.value['operation'])
            if len(after['effective_terminals']) <= index or after['effective_terminals'][index]['outcome'] != 'APPLIED':
                return dict(state=after, recovery=result, continuation='INDEPENDENT_RESOLUTION_REQUIRED', replay='FORBIDDEN')

    def native_actions(self):
        actions = {
            'PREPARE_NEW_GENERATION': (self.native.install_successor_grants,),
            'STAGE_NEW_ROUTE': (self.native.install_ru_route, self.native.start_parallel_owner),
            'VERIFY_NEW_ROUTE': (self.native.verify_new_route,),
            'STAGE_CONSUMERS': (self.native.stage_consumers,),
            'QUALIFY_CONSUMERS': (self.native.qualify_consumers,),
            'PREPARE_LOGIN_LAUNCHER': (self.native.prepare_login_launcher,),
            'SWITCH_CONSUMERS': (self.native.switch_consumers_once,),
            'VERIFY_BINDINGS': (self.native.verify_live_bindings,),
            'RESTORE_OWN_TIMERS': (self.native.restore_owned_timers,),
        }
        if getattr(self.native, 'scoped', None) is not None:
            actions['PREPARE_NEW_GENERATION'] = tuple(partial(self.native.install_successor_grant, node)
                                                    for node in ('NL1', 'NL2'))
            actions['VALIDATE_PREDECESSOR'] = (lambda: self.native.read_predecessor()[0].descriptor.value,)
            actions['LIVE_PREFLIGHT'] = (lambda: self.native.live_inventory.value,)
            actions['OBSERVE_SCHEDULED_SERVICES'] = (self.native.observe_native_scheduled,)
            actions['VERIFY_CURRENT_MATERIAL'] = (self.native.observe_native_current_material,)
            actions['ACCEPT_NEW_GENERATION'] = (self.write_native_generation,)
        return actions

    def native_issuance_observer_configuration(self):
        core.require(type(self.authorization) is operator_approval.DisposableApprovalRequest,
                     'NATIVE_OBSERVER_DISPOSABLE_AUTHORIZATION_REQUIRED')
        self.native.native_plan()
        state = self.store.inspect_operation(self.candidate.value['operation'])
        index = adapter.STAGES.index('RESTORE_OWN_TIMERS')
        core.require(not state['unknown'] and len(state['intents']) > index and
                     len(state['effective_terminals']) >= index, 'NATIVE_OBSERVER_RESTORE_INTENT_REQUIRED')
        transition.verify_journal(state['effective_terminals'][:index], self.candidate, self.admission, int(time.time()))
        restore = state['intents'][index]
        core.require(restore['stage'] == 'RESTORE_OWN_TIMERS' and restore.get('material_baseline') and
                     restore.get('scheduled_baseline'), 'NATIVE_OBSERVER_BASELINE_REQUIRED')
        configuration = self.authorization.configuration.value
        fixture_operation = configuration['fixture_operation']
        core.require(re.fullmatch(r'preview-sandbox-[a-f0-9]{16}', fixture_operation), 'NATIVE_OBSERVER_FIXTURE_OPERATION')
        generation = self.candidate.value['generation']
        plan = self.native.scoped_composition()['plan']
        wrapper = generation['carriers']['files'][generation['carriers']['roots']['root'] + '/ssh']['sha256']
        return dict(scope=operator_approval.DISPOSABLE_SCOPE, fixture_operation=fixture_operation,
            operation=plan['operation'], candidate_sha256=self.candidate.sha256, native_plan_sha256=plan['_sha256'],
            admission_sha256=self.admission.sha256, restore_intent_sha256=contract.sha(restore),
            source_capsule=configuration['source_capsule'],
            sources={Path(module.__file__).name: core.digest(Path(module.__file__).read_bytes())
                     for module in (command_acceptance.processes, command_acceptance.lifecycle_reader)},
            consumer=dict(operation=plan['operation'], candidate_sha256=self.candidate.sha256,
                native_plan_sha256=plan['_sha256'], wrapper_sha256=wrapper, sockets=generation['paths']['sockets']))

    def disposable_interruption(self, stage, index, boundary, context):
        if type(self.authorization) is not operator_approval.DisposableApprovalRequest:
            return
        point = dict(stage=stage, index=index, boundary=boundary)
        config = self.authorization.configuration.value
        if point not in config.get('interruptions', []):
            return
        signed = operator_approval.verify_disposable_signature(self.authorization, int(time.time()))
        core.require(Path('/etc/fc-owner-kvm-test').read_text().strip() == 'NO_PRODUCTION_AUTHORITY' and
            Path('/etc/fc-fixture-role').read_text().strip() == 'RU' and
            Path('/proc/sys/kernel/random/boot_id').read_text().strip() == config['targets']['RU']['boot_id'] and
            context['operation'] == self.candidate.value['operation'] and
            context['plan_sha256'] == self.candidate.sha256 and context['admission_sha256'] == self.admission.sha256,
            'DISPOSABLE_INTERRUPTION_VM_OR_CONTEXT')
        expected = dict(scope=operator_approval.DISPOSABLE_SCOPE, point=point, command_context=context,
            authorization_sha256=signed['statement_sha256'], source_sha256=contract.sha(source_manifest()),
            production_effects=False, replay='FORBIDDEN')
        name = 'disposable-interruption--' + stage + '--' + str(index) + '--' + boundary + '.json'
        path = self.root / name
        if path.exists():
            previous = json.loads(private_read(self.root, name))
            core.require(all(previous.get(key) == value for key, value in expected.items()),
                         'DISPOSABLE_INTERRUPTION_RECEIPT_CHANGED')
            return
        descriptor = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            write_file(descriptor, name, core.canonical(dict(expected, at=int(time.time()),
                monotonic_ns=time.monotonic_ns(), pid=os.getpid(),
                starttime=Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19],
                boot_id=config['targets']['RU']['boot_id'], signal='SIGKILL',
                concurrency_pause=config.get('concurrency_probe') == point,
                effect_acceptance='REQUIRES_INDEPENDENT_CONTINUATION')))
        finally:
            os.close(descriptor)
        if config.get('concurrency_probe') == point:
            os.kill(os.getpid(), signal.SIGSTOP)
        os.kill(os.getpid(), signal.SIGKILL)
        raise core.Rejected('DISPOSABLE_INTERRUPTION_DID_NOT_TERMINATE')

    def dispatch_reserved_native_stage(self, stage, now, current, switch_receipt=None, *, prepared_boundary=None):
        state = self.store.inspect_operation(self.candidate.value['operation'])
        stage_index = adapter.STAGES.index(stage)
        core.require(not state['unknown'] and len(state['intents']) > stage_index and
                     state['intents'][stage_index]['stage'] == stage, 'NATIVE_DISPATCH_WITHOUT_EXACT_INTENT')
        already_applied = (len(state['effective_terminals']) > stage_index and
                           state['effective_terminals'][stage_index]['outcome'] == 'APPLIED')
        core.require(already_applied or stage_index == len(state['intents']) - 1,
                     'NATIVE_PENDING_STAGE_ORDER')
        actions = self.native_actions()
        core.require(stage in actions, 'STAGE_REQUIRES_SPECIALIZED_INPUTS')
        commands = self.native.commands(self.candidate)[stage]
        directory = self.root / (str(adapter.STAGES.index(stage)).zfill(2) + '-dispatch')
        if not directory.exists():
            directory.mkdir(mode=0o700)
        if getattr(self.native, 'scoped', None) is not None:
            stage_intent = state['intents'][stage_index]
            dispatch = DurableDispatch(directory, self.candidate, self.admission, commands,
                acceptance=self.native.command_acceptance(stage_intent), stage_intent=stage_intent)
            if already_applied:
                return self.accept_command_stage(dispatch)
            def observe(index):
                intent = dispatch.inspect()['intents'][index]
                return self.native.read_command(commands[index], intent, stage_intent=stage_intent)
            def boundary(index, checked_at):
                nonlocal prepared_boundary
                self.authorize()
                core.require(current is None or callable(current), 'CONTINUATION_FRESH_BOUNDARY_PROVIDER_REQUIRED')
                prepared, prepared_boundary = prepared_boundary, None
                snapshot = prepared[1] if prepared is not None else {}
                completed_at = snapshot.get('collection_completed_at')
                completed_ns = snapshot.get('collection_completed_monotonic_ns')
                no_pending_intent = index == 0 and current is None and not dispatch.inspect()['intents']
                prepared_wall_age = int(time.time()) - completed_at if type(completed_at) is int else None
                prepared_age_ns = time.monotonic_ns() - completed_ns if type(completed_ns) is int else None
                prepared_reason = ('USED' if (no_pending_intent and
                    type(completed_at) is int and type(completed_ns) is int and
                    0 <= prepared_wall_age < 2 and
                    0 <= prepared_age_ns < 2_000_000_000) else
                    'ABSENT' if prepared is None else 'NOT_FIRST_COMMAND' if index != 0 else
                    'PROVIDER_REQUIRED' if current is not None else 'PENDING_INTENT' if not no_pending_intent else
                    'MISSING_CLOCK' if completed_at is None or completed_ns is None else 'EXPIRED_OR_FUTURE')
                if prepared_reason == 'USED':
                    checked_at, snapshot, confirmed = prepared
                    if stage_index <= adapter.STAGES.index('SWITCH_CONSUMERS'):
                        contract.validate_admission(self.admission, self.candidate, self.inventory,
                            self.previous, int(time.time()))
                else:
                    checked_at, snapshot, confirmed = self.fresh_boundary(stage, checked_at, current, switch_receipt,
                        pending_dispatch=dispatch)
                contract.check_stage_boundary(stage, self.admission, self.candidate, self.inventory,
                    self.previous, checked_at, snapshot, confirmed,
                    command_resources=dispatch.accepted_resources())
            def effect(index, action):
                response = action()
                self.disposable_interruption(stage, index, 'AFTER_EFFECT_BEFORE_DURABLE_ACK', dispatch.context())
                return response
            def accepted(index):
                self.disposable_interruption(stage, index, 'COMMAND_ACCEPTED_BEFORE_STAGE_TERMINAL', dispatch.context())
            selected = tuple(partial(effect, index, action) for index, action in enumerate(actions[stage]))
            result = dispatch.continue_commands(selected, observe, boundary, accepted=accepted)
            if result['substantive_acceptance']:
                return self.accept_command_stage(dispatch)
            return dict(stage=stage, commands=result['dispatch'], substantive_acceptance=False,
                command_acceptance_complete=result['substantive_acceptance'], phase=result['state'],
                automatic_replay=False, stage_terminal_required=True)
        self.authorize()
        core.require(not already_applied and len(state['intents']) == len(state['terminals']) + 1,
                     'LEGACY_STAGE_UNKNOWN_NO_REPLAY')
        dispatch = DurableDispatch(directory, self.candidate, self.admission, commands)
        results = []
        for index, action in enumerate(actions[stage]):
            self.check_boundary(stage, int(time.time()), current, switch_receipt)
            result = dispatch.invoke(index, action, lambda: self.native.readback(stage), int(time.time()))
            results.append(result)
            if result['outcome'] != 'OBSERVED' or result['effect_outcome'] == 'UNKNOWN':
                break
        return dict(stage=stage, commands=results, substantive_acceptance=False,
                    phase=dispatch.recovery()['state'], automatic_replay=False)

    def accept_command_stage(self, dispatch):
        core.require(type(self.native) is primitives.PinnedPrimitives and type(dispatch) is DurableDispatch and
                     (type(dispatch.acceptance) is command_acceptance.NativeCommandAcceptance or
                      full_login.verifier_allowed(self, dispatch.acceptance) or
                      consumer_batch.verifier_allowed(self, dispatch.acceptance)),
                     'STAGE_NATIVE_PROOF_REQUIRED')
        operation = self.candidate.value['operation']
        intent = dispatch.stage_intent
        stage = intent['stage']
        stage_index = adapter.STAGES.index(stage)
        core.require(dispatch.candidate.raw == self.candidate.raw and dispatch.admission.raw == self.admission.raw,
                     'STAGE_COMMAND_INTENT_CHANGED')
        core.require(dispatch.commands == tuple(self.native.commands(self.candidate)[stage]) and
                     dispatch.store.root == self.root / (str(adapter.STAGES.index(stage)).zfill(2) + '-dispatch'),
                     'STAGE_COMMAND_CATALOG_CHANGED')
        with dispatch.executing(), dispatch.verified_boundary_history():
            state = self.store.inspect_operation(operation)
            core.require(not state['unknown'] and len(state['intents']) > stage_index and
                         intent == state['intents'][stage_index], 'STAGE_COMMAND_INTENT_CHANGED')
            proof = dispatch.recovery()
            core.require(proof['substantive_acceptance'] is True, 'STAGE_COMMANDS_NOT_ACCEPTED')
            previous_terminal = (state['effective_terminals'][stage_index]
                if len(state['effective_terminals']) > stage_index else None)
            if previous_terminal is not None and previous_terminal['outcome'] == 'APPLIED':
                dispatch.bound_stage_proof(previous_terminal)
                transition.verify_journal(state['effective_terminals'][:stage_index + 1],
                                          self.candidate, self.admission, int(time.time()))
                return dict(stage=stage, commands=proof['dispatch'], substantive_acceptance=True,
                    terminal=previous_terminal, phase='STAGE_ALREADY_APPLIED', automatic_replay=False)
            core.require(stage_index == len(state['intents']) - 1, 'STAGE_RESOLUTION_ORDER')
            commands_before = dispatch.inspect()
            readbacks = self.native.read_command_batch([dict(command=command,
                intent=commands_before['intents'][index], stage_intent=intent)
                for index, command in enumerate(dispatch.commands)])
            core.require(dispatch.inspect() == commands_before, 'STAGE_COMMANDS_CHANGED_DURING_READBACK')
            for index, evidence in enumerate(readbacks):
                dispatch.resolve_locked(index, evidence, int(time.time()))
            proof = dispatch.recovery()
            core.require(proof['substantive_acceptance'] is True, 'STAGE_FINAL_READBACK_UNKNOWN')
            resources = dispatch.accepted_resources()
            core.require(set(resources) == set(intent['resource_expectations']), 'STAGE_RESOURCE_PROOF_INCOMPLETE')
            for identity, spec in intent['resource_expectations'].items():
                transition.validate_resource_facts(spec, resources[identity], operation)
            now = int(time.time())
            effect_bound = max(dispatch.effect_upper_bounds().values())
            terminal = dict(operation=operation, plan_sha256=self.candidate.sha256,
                admission_sha256=self.admission.sha256, stage=stage, ledger_id=self.admission.sha256,
                intent=intent, intent_sha256=contract.sha(intent), outcome='APPLIED', independent_readback=True,
                effect_sequence=intent['sequence'] + 1, terminal_sequence=intent['sequence'] + 2,
                effect_at=effect_bound, terminal_at=now, observed_at=now, resources=resources,
                command_context=dispatch.context(), command_chain_sha256=contract.sha(proof['dispatch']),
                command_resolution_counts=[sum(record['index'] == index for record in proof['dispatch']['resolutions'])
                                           for index in range(len(dispatch.commands))],
                effect_time_kind='INDEPENDENT_OBSERVATION_UPPER_BOUND')
            if all(not command.modifying for command in dispatch.commands):
                terminal.update(event_kind='READ_ONLY_OBSERVATION',
                    observation_at=terminal.pop('effect_at'), observation_sequence=terminal.pop('effect_sequence'))
                terminal.pop('effect_time_kind')
            if stage == 'SWITCH_CONSUMERS':
                facts = proof['dispatch']['resolutions'][-1]['evaluation']['facts']['switch']
                holds = {unit: dict(operation=operation, plan_sha256=self.candidate.sha256,
                    admission_sha256=self.admission.sha256, intent_sha256=contract.sha(intent),
                    original_sha256=contract.sha(original), independent_readback=True, state='held',
                    sequence=intent['sequence'] + index + 1) for index, (unit, original) in
                    enumerate(sorted(intent['timer_originals'].items()))}
                terminal.update(effect_at=facts['completed_at'], effect_sequence=intent['sequence'] + 5,
                    terminal_sequence=intent['sequence'] + 9, effect_time_kind='NATIVE_OVERRIDE_COMPLETION',
                    timer_holds=holds, native_switch=facts)
            if stage == 'RESTORE_OWN_TIMERS':
                facts = proof['dispatch']['resolutions'][-1]['evaluation']['facts']
                final = {unit: dict(original, independent_readback=True,
                    sequence=intent['sequence'] + index + 2, observed_at=now,
                    invocation_id=facts['timers'][unit]['InvocationID']) for index, (unit, original) in
                    enumerate(sorted(facts['originals'].items()))}
                terminal.update(terminal_sequence=intent['sequence'] + 4, timer_restorations=final,
                    switch_terminal_sha256=facts['switch_terminal_sha256'])
            terminal['terminal_sha256'] = contract.sha(terminal)
            terminal['read_at'] = now
            if stage == full_login.STAGE and type(dispatch.acceptance) is full_login.FullLoginAcceptance:
                full_login.terminal_gate(self)
            if previous_terminal is None:
                self.persist_terminal(terminal, state['effective_terminals'] + [terminal], now)
            else:
                transition.verify_journal(state['effective_terminals'][:-1] + [terminal],
                                          self.candidate, self.admission, now)
                self.store.persist_resolution(terminal, dict(command_context=dispatch.context(),
                    command_chain=proof['dispatch'], semantic_source_sha256=dispatch.acceptance.source_sha256))
        return dict(stage=stage, commands=proof['dispatch'], substantive_acceptance=True,
                    terminal=terminal, phase='STAGE_APPLIED', automatic_replay=False)

    def persist_terminal(self, terminal, journal, now):
        operation = self.candidate.value['operation']
        state = self.store.inspect_operation(operation)
        core.require(not state['unknown'] and len(state['intents']) == len(state['terminals']) + 1,
                     'STAGE_TERMINAL_WITHOUT_INTENT')
        core.require(terminal['intent'] == state['intents'][-1] and
                     terminal['intent_sha256'] == contract.sha(state['intents'][-1]), 'STAGE_INTENT_CHANGED')
        core.require(journal == state['effective_terminals'] + [terminal], 'STAGE_JOURNAL_CHANGED')
        transition.verify_journal(journal, self.candidate, self.admission, now)
        self.store.persist_terminal(terminal)
        return self.store.inspect_operation(operation)

    def resolve_stage_terminal(self, terminal, journal, now, dispatch):
        operation = self.candidate.value['operation']
        state = self.store.inspect_operation(operation)
        core.require(not state['unknown'] and state['terminals'] and
                     len(state['intents']) == len(state['terminals']) and
                     terminal == state['effective_terminals'][-1] and journal == state['effective_terminals'] and
                     terminal['outcome'] in ('UNKNOWN', 'PARTIAL', 'NOT_APPLIED') and
                     type(now) is int and state['intents'][-1]['recorded_at'] <= now <= int(time.time()),
                     'STAGE_RESOLUTION_SNAPSHOT_REQUIRED')
        core.require(type(dispatch) is DurableDispatch and dispatch.stage_intent == state['intents'][-1],
                     'STAGE_RESOLUTION_COMMAND_SCOPE')
        self.accept_command_stage(dispatch)
        return self.store.inspect_operation(operation)

    def recovery(self):
        return self.store.classify_recovery(self.candidate.value['operation'])


class Backend:
    def __init__(self, executor, observations):
        self.executor = executor
        core.require(isinstance(observations, contract.FrozenDocument) and
                     observations.value.get('scope') == contract.SCOPE and
                     observations.value.get('execution_authorization') == 'NONE', 'OFFLINE_OBSERVATION_SCOPE')
        self.observations = observations

    def validate_intent(self, intent):
        core.require(isinstance(intent, contract.Intent) and intent == contract.build_intent(
            self.executor.candidate, intent.stage, intent.recorded_at), 'BACKEND_INTENT_SCOPE')

    def inspect(self, intent):
        self.validate_intent(intent)
        return contract.FrozenDocument.freeze(dict(scope=contract.SCOPE, execution_authorization='NONE',
            ledger=self.executor.store.inspect_operation(intent.operation),
            recovery=self.executor.recovery(), native_state='NOT_READ_NO_PRODUCTION_AUTHORIZATION'))

    def persist_intent(self, intent):
        self.validate_intent(intent)
        observed = self.observations.value
        core.require(observed['now'] == intent.recorded_at, 'INTENT_OBSERVATION_TIME')
        self.executor.persist_intent(intent.stage, intent.recorded_at, observed['current'],
                                     observed.get('switch_receipt'))

    def execute_once(self, intent, owner_authorization):
        self.validate_intent(intent)
        contract.authorize_production(owner_authorization, self.executor.candidate)
        observed = self.observations.value
        self.executor.dispatch_reserved_native_stage(intent.stage, int(time.time()), observed['current'],
                                                     observed.get('switch_receipt'))

    def verify_readback(self, intent, observations):
        self.validate_intent(intent)
        core.require(isinstance(observations, contract.FrozenDocument), 'READBACK_DOCUMENT_REQUIRED')
        receipt = observations.value
        core.require(receipt['scope'] == contract.SCOPE and receipt['execution_authorization'] == 'NONE',
                     'OFFLINE_READBACK_SCOPE')
        terminal, journal, now = receipt['terminal'], receipt['journal'], receipt['now']
        state = self.executor.store.inspect_operation(intent.operation)
        core.require(not state['unknown'] and len(state['intents']) == len(state['terminals']) + 1 and
                     terminal['stage'] == intent.stage and terminal['intent'] == state['intents'][-1] and
                     terminal['intent']['recorded_at'] == intent.recorded_at and
                     journal == state['terminals'] + [terminal], 'READBACK_LEDGER_BINDING')
        transition.verify_journal(journal, self.executor.candidate, self.executor.admission, now)
        return observations

    def persist_terminal(self, intent, receipt):
        value = self.verify_readback(intent, receipt).value
        self.executor.persist_terminal(value['terminal'], value['journal'], value['now'])


def prepare_review(trust_path, trust_sha256, inventory_path, tools, login_source, root, operation, ports):
    trust = contract.read_private_document(trust_path, core.binding(trust_path)['sha256'])
    core.require(contract.sha(trust) == trust_sha256, 'TRUST_HASH')
    raw_inventory = core.read_bound(inventory_path, core.binding(inventory_path))
    inventory = json.loads(raw_inventory)
    historical_time = contract.timestamp(inventory['finished_at'])
    previous = contract.load_legacy_predecessor(trust['root'], tools, trust, trust_sha256, historical_time)
    candidate = contract.issue_candidate(previous, inventory['started_at'] - 1, operation, ports,
                                         inventory['RU']['units'], tools, trust['root'])
    root = adapter.private_root(root)
    store = ledger.DurableLedger(root)
    with store.locked() as directory:
        core.require(set(os.listdir(directory)) == {'.writer-lock'}, 'REVIEW_ALREADY_ATTEMPTED')
        store.write(directory, 'review.intent.json', dict(operation=operation, scope=contract.SCOPE,
            inventory_sha256=core.digest(raw_inventory), source_manifest=source_manifest(),
            production_authorization='NONE'))
        os.mkdir('package', mode=0o700, dir_fd=directory)
    package = prepare_package(root / 'package', candidate, previous, tools, trust['root'])
    native = primitives.PinnedPrimitives(tools, trust['root'], root / 'not-an-issued-production-plan', login_source)
    review = dict(schema=SCHEMA, scope=contract.SCOPE, execution_authorization='NONE',
        readiness=native.compatibility(previous, candidate), package=package,
        historical_inventory_observed_at=historical_time, fresh_live_inventory=False,
        sources=source_manifest(), pinned_helpers=core.TOOL_HASHES,
        source_custody='WORKTREE_SNAPSHOT_NOT_EXECUTION_AUTHORIZATION',
        commands={stage: [asdict(command) for command in commands]
                  for stage, commands in native.commands(candidate).items()},
        login_preimage=primitives.login_preimage(login_source),
        command_status='DIAGNOSTIC_RECIPES_NOT_AN_APPLICABLE_PLAN',
        command_authorization='NONE', production_connections=0, production_mutations=0)
    with store.locked() as directory:
        store.write(directory, 'review.json', review)
    core.require(private_read(root, 'review.json') == core.canonical(review), 'REVIEW_READBACK_CHANGED')
    return review


def main(argv=None):
    parser = argparse.ArgumentParser(description='SOURCE/OFFLINE review only; never authorize or dispatch native effects.')
    parser.add_argument('--trust', required=True, type=Path)
    parser.add_argument('--trust-sha256', required=True)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--tools', required=True, type=Path)
    parser.add_argument('--login-source', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--operation', required=True)
    parser.add_argument('--nl1-port', required=True, type=int)
    parser.add_argument('--nl2-port', required=True, type=int)
    args = parser.parse_args(argv)
    os.umask(0o077)
    sys.addaudithook(core.no_external_effects)
    try:
        result = prepare_review(args.trust, args.trust_sha256, args.inventory, args.tools,
            args.login_source, args.output, args.operation, dict(nl1=args.nl1_port, nl2=args.nl2_port))
        print(json.dumps(dict(status='NOT_READY', scope=contract.SCOPE,
            review_sha256=contract.sha(result), blockers=result['readiness']['blockers'],
            production_connections=0, production_mutations=0), sort_keys=True))
        return 0
    except Exception as error:
        print(json.dumps(dict(status='REJECTED', reason=safe_reason(error), production_authorization='NONE')))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
