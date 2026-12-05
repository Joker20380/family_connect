"""Synthetic provenance regressions, not PID1 or native successor acceptance."""

import ast
import copy
import importlib.util
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


pytest.importorskip('fcntl', reason='successor helper requires Linux runtime facilities')
SIDECAR = Path(__file__).resolve().parent / 'fixtures/mesh_transfer_successor_check.py'
specification = importlib.util.spec_from_file_location('successor_check_fixture', SIDECAR)
check = importlib.util.module_from_spec(specification)
previous_bytecode_policy = sys.dont_write_bytecode
try:
    specification.loader.exec_module(check)
finally:
    sys.dont_write_bytecode = previous_bytecode_policy


def replace_field(value, fields, replacement):
    for field in fields[:-1]:
        value = value[field]
    value[fields[-1]] = replacement


class SyntheticEvidence:
    def __init__(self):
        self.files = {}
        self.context = dict(
            root=Path('/synthetic-chain'), runtime=Path('/synthetic-runtime'),
            built=dict(operation_plan=dict(path='/synthetic-master.json', sha256='a' * 64)),
            master=dict(operation='operation-one', source_sha256=check.digest(b'composer')),
            binding=dict(path='/synthetic-child.json', sha256='b' * 64),
            active=dict(admitted_at=105.0, admission_sha256='e' * 64),
            mapping=dict(root='mapped/access'),
            receipt=dict(effect_id='c' * 64, source_sha256='d' * 64,
                         runtime_sha256='f' * 64, expires_at=110.0, pins=dict(artifacts={})))
        self.config = dict(
            root='/synthetic-runtime', target_root='/synthetic-projection', unit_prefix='fc-synthetic',
            load_publisher={}, operational_files={'/synthetic/RNS.py': '1' * 64,
                                                 '/synthetic/crypto.py': '2' * 64},
            runtime_namespace=dict(
                python='/synthetic/venv/bin/python', executable='/synthetic/python3.14',
                prefix='/synthetic/venv', uid=0, gid=0,
                chat_root_adapter='PINNED_CHAT_SYNC_ROOT_BEFORE_ORIGINAL_74234'),
            publishers=dict(chat=dict(imports={'control/friends/chat_sync.py': dict(sha256='3' * 64)})))
        self.context['config'] = self.config
        self.context['target'] = SimpleNamespace(
            operational_digest=lambda name: self.config['operational_files'][name])
        self.unit = 'fc-synthetic-namespace-probe.service'
        self.evidence = self.context['root'] / 'evidence/fault-harness'
        self.put(self.evidence / 'intent.json', dict(operation_plan=self.context['built']['operation_plan']))
        self.files[self.context['runtime'] / 'units' / self.unit] = b'synthetic unit bytes'
        checksum = check.digest(b'synthetic unit bytes')
        self.context['receipt']['pins']['artifacts']['units/' + self.unit] = checksum
        self.put(self.context['runtime'] / 'staged.json', dict(
            plan_sha256='b' * 64, effect_id='c' * 64, source_sha256='d' * 64, runtime_sha256='f' * 64))
        self.put(self.evidence / 'units-installed-inactive.json', dict(
            staged_sha256=check.digest(self.files[self.context['runtime'] / 'staged.json']),
            files={'/etc/systemd/system/' + self.unit: checksum}))
        self.put(self.evidence / 'namespace-probe-intent.json', dict(
            unit=self.unit, unit_sha256=checksum, at=100.0))
        self.response = dict(
            result='RUNTIME_NAMESPACE_OBSERVED', operation='operation-one', plan_sha256='b' * 64,
            effect_id='c' * 64, business_effect=False,
            process=dict(pid=234, start_ticks='456', boot_id='boot-one', invocation_id='4' * 32),
            identity=self.identity(self.unit),
            api_module='/synthetic-runtime/application/friends-http.pyz/control/friends/chat_sync.py',
            publisher=dict(identity=self.identity(self.unit), chat=dict(
                module='/synthetic-runtime/chat-imports/control/friends/chat_sync.py', sha256='3' * 64,
                root='/synthetic-projection/mapped/access',
                adapter=self.config['runtime_namespace']['chat_root_adapter'])))
        self.probe_observation = dict(command_returncode=0, at=101.0, properties=dict(
            Result='success', ExecMainStatus='0', MainPID='0', ActiveState='inactive', InvocationID='4' * 32))
        self.sync_probe()
        self.observed = {}
        self.properties = {}
        self.processes = {}
        for role, pid, invocation in [('api', 321, '5' * 32), ('signer', 322, '6' * 32)]:
            name = 'fc-synthetic-' + role + '.service'
            values = dict(LoadState='loaded', ActiveState='active', MainPID=str(pid), InvocationID=invocation)
            self.observed[role] = copy.deepcopy(values)
            self.properties[name] = values
            identity = self.identity(name)
            process = dict(pid=pid, start_ticks='12345', boot_id='boot-one', invocation_id=invocation)
            self.put(self.start_path(role), dict(
                effect_id='c' * 64, business_replay=False, process=process, runtime_identity=identity))
            self.processes[pid] = dict(pid=pid, start_ticks='12345', boot_id='boot-one', **{
                key: identity[key] for key in ('uid', 'gid', 'executable_realpath', 'mount_namespace', 'cgroup')})
        for key, name in [('schedule', 'coordinator'), ('paid.timer', 'paid'), ('chat.timer', 'chat'),
                          ('directory.timer', 'directory'), ('tls-reload.timer', 'tls-reload'),
                          ('load.timer', 'load')]:
            timer = 'fc-synthetic-' + name + '.timer'
            self.properties[timer] = dict(
                LoadState='loaded', ActiveState='active', SubState='waiting', InvocationID='7' * 32,
                Unit='fc-synthetic-' + name + '.service', Result='success', ConditionResult='yes',
                TimersMonotonic='{ OnUnitInactiveUSec=1min; next_elapse=3h }',
                NextElapseUSecMonotonic='3h', NextElapseUSecRealtime='n/a')
            self.observed[key] = dict(ActiveState='active', InvocationID='7' * 32)
        self.current = dict(result='ACTIVATION_DISPATCHED', units=self.observed,
                            initial_publications=dict(result='CONFIRMED'), publications={},
                            first_effect=dict(result='SIGNER_DISPATCH'))

    def identity(self, unit):
        return dict(
            schema='fc-mesh-runtime-identity-v1', executable=self.config['runtime_namespace']['python'],
            executable_realpath=self.config['runtime_namespace']['executable'],
            prefix=self.config['runtime_namespace']['prefix'], base_prefix='/synthetic', uid=0, gid=0,
            mount_namespace='mnt:[1234]', cgroup='0::/system.slice/' + unit + '\n',
            operational_files_sha256=check.digest(check.canonical(self.config['operational_files'])),
            modules={'RNS': dict(path='/synthetic/RNS.py', sha256='1' * 64),
                     'cryptography': dict(path='/synthetic/crypto.py', sha256='2' * 64)})

    def put(self, path, value):
        self.files[Path(path)] = check.canonical(value) + b'\n'

    def change_file(self, path, fields, replacement):
        value = json.loads(self.files[path])
        replace_field(value, fields, replacement)
        self.put(path, value)

    def sync_probe(self):
        journal = check.canonical(self.response) + b'\n'
        self.files[self.evidence / 'namespace-probe-journal.private.log'] = journal
        self.probe_observation['journal_sha256'] = check.digest(journal)
        self.put(self.evidence / 'namespace-probe-observation.json', self.probe_observation)

    def start_path(self, role):
        invocation = self.properties['fc-synthetic-' + role + '.service']['InvocationID']
        return self.context['runtime'] / 'records' / (role + '-start-' + invocation + '.json')


@pytest.fixture
def evidence(monkeypatch):
    value = SyntheticEvidence()
    monkeypatch.setattr(check, 'read', lambda name: value.files[Path(name)])
    monkeypatch.setattr(check, 'unit_properties', lambda name, fields: {
        key: item for key, item in value.properties[name].items() if key in fields})
    monkeypatch.setattr(check, 'live_process', lambda pid: copy.deepcopy(value.processes[pid]))
    return value


def test_namespace_success(evidence):
    result = check.namespace_probe(evidence.context)
    assert result['result'] == 'VERIFIED'
    assert result['plan_sha256'] == 'b' * 64
    assert result['runtime_sha256'] == 'f' * 64


@pytest.mark.parametrize('role', ['api', 'signer'])
def test_live_start_success(evidence, role):
    assert check.live_start(evidence.context, role, evidence.observed)['result'] == 'VERIFIED'


def test_all_timers_waiting_success_without_mainpid(evidence):
    assert len(check.active_timers(evidence.context, evidence.observed)['units']) == 6


def test_timer_running_active_trigger(evidence):
    evidence.properties['fc-synthetic-chat.timer']['SubState'] = 'running'
    evidence.properties['fc-synthetic-chat.service'] = dict(LoadState='loaded', ActiveState='activating')
    assert check.active_timers(evidence.context, evidence.observed)['result'] == 'VERIFIED'


def test_timer_running_inactive_trigger(evidence):
    evidence.properties['fc-synthetic-chat.timer']['SubState'] = 'running'
    evidence.properties['fc-synthetic-chat.service'] = dict(LoadState='loaded', ActiveState='inactive')
    with pytest.raises(ValueError, match='CHECK_TIMER_TRIGGER_NOT_RUNNING'):
        check.active_timers(evidence.context, evidence.observed)


def test_runtime_readiness_success_is_not_production_acceptance(evidence):
    result = check.runtime_readiness(evidence.context, evidence.current, {}, dict(result='OBSERVED'))
    assert result['result'] == 'RUNTIME_READINESS_VERIFIED'
    assert result['production_qualified'] is False
    assert result['old_writer_reopen_permitted'] is False


def test_changed_process_during_observation(evidence, monkeypatch):
    original = evidence.processes[321]
    responses = iter([original, dict(original, start_ticks='changed')])
    monkeypatch.setattr(check, 'live_process', lambda pid: next(responses))
    with pytest.raises(ValueError, match='CHECK_START_CONCURRENT_CHANGE'):
        check.live_start(evidence.context, 'api', evidence.observed)


def test_changed_unit_during_observation(evidence, monkeypatch):
    original = evidence.properties['fc-synthetic-api.service']
    responses = iter([original, dict(original, InvocationID='8' * 32)])
    monkeypatch.setattr(check, 'unit_properties', lambda name, fields: next(responses))
    with pytest.raises(ValueError, match='CHECK_START_CONCURRENT_CHANGE'):
        check.live_start(evidence.context, 'api', evidence.observed)


def test_sanitized_unknown_diagnostic():
    def fail():
        raise ValueError('/synthetic/private/key synthetic-sensitive-value')

    assert check.proof_observation(fail) == dict(
        result='NOT_VERIFIED', reason='CHECK_PROOF_UNAVAILABLE_OR_INVALID', exception_type='ValueError')


def test_pure_observe_retains_unknown_no_effects(evidence, monkeypatch):
    evidence.context['target'].status = lambda *args: evidence.current
    evidence.context['target'].load_observation = lambda *args: dict(current=False)
    evidence.files[check.REPO / 'scripts/mesh_transfer_operation.py'] = b'composer'
    evidence.files[SIDECAR] = b'synthetic-sidecar'
    intent = evidence.context['root'] / 'evidence/successor-check/issue/intent.json'
    evidence.put(intent, dict(result='INTENT'))
    calls = []

    def command(arguments, timeout=15):
        calls.append([str(value) for value in arguments])
        if str(arguments[0]) == '/usr/bin/journalctl':
            return b''
        assert str(arguments[0]) == '/usr/bin/python3.14'
        assert 'status' in arguments and '--history' in arguments
        return b'{"result":"UNKNOWN_RETAINED_NO_REPLAY"}'

    def forbidden(*args, **kwargs):
        pytest.fail('observe must not write evidence or invoke a real command')

    monkeypatch.setattr(check, 'command', command)
    monkeypatch.setattr(check, 'http', lambda *args: (503, b'{}'))
    monkeypatch.setattr(check, 'certificate', lambda *args: '9' * 64)
    monkeypatch.setattr(check, 'cycles', lambda *args: dict(result='UNKNOWN'))
    for name in ('save', 'directory', 'synchronize'):
        monkeypatch.setattr(check, name, forbidden)
    monkeypatch.setattr(check.subprocess, 'run', forbidden)
    before = copy.deepcopy(evidence.files)
    with monkeypatch.context() as paths:
        paths.setattr(Path, 'exists', lambda name: name == intent)
        result = check.observe(evidence.context)
    assert evidence.files == before
    assert result['actions']['issue']['result'] == 'UNKNOWN_NO_REPLAY'
    assert result['runtime_readiness']['result'] == 'NOT_QUALIFIED'
    assert 'EARLIER_UNKNOWN_RETAINED' in result['runtime_readiness']['blockers']
    assert result['old_writer_reopen_permitted'] is False
    assert all(not {'start', 'restart', 'enable', 'daemon-reload'}.intersection(call) for call in calls)


@pytest.mark.parametrize('fields,replacement', [
    (('operation',), 'different'),
    (('plan_sha256',), '0' * 64),
    (('effect_id',), '0' * 64),
    (('business_effect',), True),
    (('process', 'invocation_id'), '0' * 32),
    (('identity', 'uid'), 993),
    (('identity', 'prefix'), '/other'),
    (('identity', 'executable'), '/usr/bin/python'),
    (('publisher', 'identity', 'mount_namespace'), 'mnt:[999]'),
    (('identity', 'cgroup'), '0::/system.slice/other.service\n'),
    (('identity', 'modules', 'RNS', 'sha256'), '0' * 64),
    (('publisher', 'chat', 'root'), '/old-captured-state'),
    (('publisher', 'chat', 'sha256'), '0' * 64),
    (('api_module',), '/other/archive/control/friends/chat_sync.py'),
], ids=['operation', 'c-plan', 'effect', 'business-effect', 'invocation', 'uid', 'prefix', 'python',
        'mount', 'cgroup', 'import-pin', 'chat-root', 'chat-sha', 'http-archive'])
def test_probe_response_binding_refuses(evidence, fields, replacement):
    replace_field(evidence.response, fields, replacement)
    evidence.sync_probe()
    result = check.proof_observation(lambda: check.namespace_probe(evidence.context))
    assert result['result'] == 'NOT_VERIFIED'
    assert result['exception_type'] == 'ValueError'
    assert result['reason'].startswith('CHECK_')


@pytest.mark.parametrize('filename,fields,replacement', [
    ('intent.json', ('operation_plan', 'sha256'), '0' * 64),
    ('namespace-probe-intent.json', ('unit_sha256',), '0' * 64),
    ('namespace-probe-observation.json', ('at',), 106),
    ('namespace-probe-observation.json', ('at',), 'nan'),
    ('namespace-probe-observation.json', ('journal_sha256',), '0' * 64),
    ('namespace-probe-observation.json', ('command_returncode',), 1),
    ('namespace-probe-observation.json', ('properties', 'MainPID'), '234'),
    ('units-installed-inactive.json', ('staged_sha256',), '0' * 64),
], ids=['master', 'unit-pin', 'late-probe', 'nonfinite-probe', 'journal-pin',
        'failed-probe', 'incomplete-probe', 'changed-stage'])
def test_probe_receipt_binding_refuses(evidence, filename, fields, replacement):
    evidence.change_file(evidence.evidence / filename, fields, replacement)
    result = check.proof_observation(lambda: check.namespace_probe(evidence.context))
    assert result['result'] == 'NOT_VERIFIED'
    assert result['exception_type'] == 'ValueError'
    assert result['reason'].startswith('CHECK_')


@pytest.mark.parametrize('field,replacement', [
    ('start_ticks', 'different'), ('boot_id', 'other-boot'), ('uid', 993), ('gid', 980),
    ('executable_realpath', '/other/python'), ('mount_namespace', 'mnt:[999]'),
    ('cgroup', '0::/other.service\n'),
])
def test_live_process_changed_refuses(evidence, field, replacement):
    evidence.processes[321][field] = replacement
    with pytest.raises(ValueError, match='CHECK_START_LIVE_PROCESS'):
        check.live_start(evidence.context, 'api', evidence.observed)


@pytest.mark.parametrize('field,replacement', [
    ('effect_id', '0' * 64), ('business_replay', True),
    ('process', dict(pid=321, start_ticks='12345', boot_id='boot-one', invocation_id='0' * 32)),
])
def test_start_receipt_binding_refuses(evidence, field, replacement):
    evidence.change_file(evidence.start_path('api'), (field,), replacement)
    with pytest.raises(ValueError, match='CHECK_START_CURRENT_INVOCATION'):
        check.live_start(evidence.context, 'api', evidence.observed)


@pytest.mark.parametrize('field,replacement', [
    ('ActiveState', 'inactive'), ('InvocationID', '0' * 32), ('MainPID', '0'),
])
def test_live_unit_binding_refuses(evidence, field, replacement):
    evidence.properties['fc-synthetic-api.service'][field] = replacement
    with pytest.raises(ValueError, match='CHECK_LIVE_UNIT_CHANGED'):
        check.live_start(evidence.context, 'api', evidence.observed)


@pytest.mark.parametrize('field,replacement', [
    ('ActiveState', 'inactive'), ('InvocationID', '0' * 32), ('Unit', 'old-fenced.service'),
    ('Result', 'resources'), ('ConditionResult', 'no'), ('TimersMonotonic', ''),
    ('SubState', 'elapsed'), ('NextElapseUSecMonotonic', 'n/a'),
])
def test_timer_readiness_refuses(evidence, field, replacement):
    evidence.properties['fc-synthetic-chat.timer'][field] = replacement
    result = check.proof_observation(lambda: check.active_timers(evidence.context, evidence.observed))
    assert result['result'] == 'NOT_VERIFIED'
    assert result['exception_type'] == 'ValueError'
    assert result['reason'].startswith('CHECK_TIMER_')


@pytest.mark.parametrize('unknown_kind', ['cycle', 'action', 'publication', 'first_effect'])
def test_earlier_unknown_is_retained(evidence, unknown_kind):
    cycles, actions = dict(result='OBSERVED'), {}
    if unknown_kind == 'cycle':
        cycles['result'] = 'UNKNOWN'
    if unknown_kind == 'action':
        actions['issue'] = dict(result='UNKNOWN_NO_REPLAY')
    if unknown_kind == 'publication':
        evidence.current['publications']['chat'] = dict(result='UNKNOWN')
    if unknown_kind == 'first_effect':
        evidence.current['first_effect']['result'] = 'UNKNOWN_RETAINED'
    result = check.runtime_readiness(evidence.context, evidence.current, actions, cycles)
    assert result['result'] == 'NOT_QUALIFIED'
    assert 'EARLIER_UNKNOWN_RETAINED' in result['blockers']


@pytest.mark.skipif(sys.platform != 'linux' or not Path('/proc/self/stat').exists(),
                    reason='real read-only proc-self observation requires Linux procfs')
def test_real_proc_self():
    actual = check.live_process(os.getpid())
    assert actual['pid'] == os.getpid()
    assert actual['uid'] == os.geteuid()
    assert actual['gid'] == os.getegid()
    assert actual['executable_realpath'] == os.readlink('/proc/self/exe')
    assert actual['start_ticks'].isdigit()


def test_source_ast():
    ast.parse(SIDECAR.read_bytes())


def test_unit_property_parser_exact_timer_shape(monkeypatch):
    monkeypatch.setattr(check, 'command', lambda *args, **kwargs: b'LoadState=loaded\nActiveState=active\n')
    assert check.unit_properties('test.timer', ('LoadState', 'ActiveState')) == dict(
        LoadState='loaded', ActiveState='active')


def test_unit_property_parser_duplicate_rejected(monkeypatch):
    monkeypatch.setattr(check, 'command', lambda *args, **kwargs: b'ActiveState=active\nActiveState=inactive\n')
    with pytest.raises(ValueError, match='CHECK_UNIT_PROPERTIES_SCHEMA'):
        check.unit_properties('test.timer', ('ActiveState',))
