"""Synthetic provenance regressions, not PID1 or native successor acceptance."""

import ast
import copy
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import socket
import stat
import struct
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


@pytest.mark.parametrize('peer,accepted', [
    ((57, 0, 0), True), ((56, 0, 0), False), ((57, 993, 0), False), ((57, 0, 980), False),
])
def test_signer_listener_uses_kernel_peer_identity_not_recyclable_inode(monkeypatch, peer, accepted):
    calls = []
    context = dict(runtime=Path('/synthetic-runtime'), config=dict(runtime_namespace=dict(uid=0, gid=0)))
    observed = dict(signer=dict(MainPID='57', InvocationID='b' * 32))

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def settimeout(self, value):
            assert value == 2

        def connect(self, path):
            calls.append(path)

        def getsockopt(self, level, option, size):
            assert (level, option, size) == (socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
            return struct.pack('3i', *peer)

    monkeypatch.setattr(check.socket, 'socket', lambda family, kind: Connection())
    monkeypatch.setattr(Path, 'lstat', lambda path: SimpleNamespace(st_mode=stat.S_IFSOCK | 0o600, st_ino=12))
    if accepted:
        assert check.signer_listener(context, observed, 2) == dict(pid=57, uid=0, gid=0, business_request_sent=False)
    else:
        with pytest.raises(ValueError, match='CHECK_SIGNER_LISTENER_PROCESS'):
            check.signer_listener(context, observed, 2)
    assert calls == ['/synthetic-runtime/records/signer.sock']


def test_signer_listener_rejects_non_socket_without_connecting(monkeypatch):
    context = dict(runtime=Path('/synthetic-runtime'))
    monkeypatch.setattr(Path, 'lstat', lambda path: SimpleNamespace(st_mode=stat.S_IFREG | 0o600))
    monkeypatch.setattr(check.socket, 'socket', lambda *args: pytest.fail('must not connect'))
    with pytest.raises(ValueError, match='CHECK_SIGNER_SOCKET_TYPE'):
        check.signer_listener(context, {}, 2)


def replace_field(value, fields, replacement):
    for field in fields[:-1]:
        value = value[field]
    value[fields[-1]] = replacement


@pytest.mark.parametrize('denial', [None, 'device', 'invite', 'grant', 'family', 'revision', 'missing'])
def test_snapshot_uses_real_activated_eligibility_without_inventing_grants(tmp_path, denial):
    from control.friends.restricted import activated_grant
    from control.friends.access import Rejected

    root = tmp_path / 'access'
    root.mkdir()
    path = root / 'access.db'
    with sqlite3.connect(path) as database:
        database.executescript('''
            CREATE TABLE devices(device TEXT, revoked INTEGER);
            CREATE TABLE invites(device TEXT, revoked INTEGER);
            CREATE TABLE restricted_grants(device TEXT, family TEXT, revision INTEGER, revoked INTEGER);
            CREATE TABLE restricted_certificates(device TEXT, revision INTEGER, serial TEXT, expires INTEGER, certificate TEXT);
        ''')
        if denial != 'missing':
            database.execute('INSERT INTO devices VALUES (?,?)', ('existing', int(denial == 'device')))
        database.execute('INSERT INTO invites VALUES (?,?)', ('existing', int(denial == 'invite')))
        if denial in ('grant', 'family', 'revision'):
            database.execute('INSERT INTO restricted_grants VALUES (?,?,?,?)',
                ('existing', 'foreign' if denial == 'family' else 'family', 1 if denial == 'revision' else 2,
                 int(denial == 'grant')))
    before = path.read_bytes()
    context = dict(config=dict(target_root=str(tmp_path)), mapping=dict(root='access'))
    def eligibility(database):
        return activated_grant(database, 'existing', 'family', 2)
    if denial is None:
        assert check.snapshot(context, 'existing', eligibility) == dict(revision=2, certificates=[], counters={})
    else:
        with pytest.raises(Rejected):
            check.snapshot(context, 'existing', eligibility)
    assert path.read_bytes() == before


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
            unit=self.unit, unit_sha256=checksum, at=100.0, operation='operation-one',
            plan_sha256='b' * 64, effect_id='c' * 64, source_sha256='d' * 64, runtime_sha256='f' * 64,
            manager=dict(pid=1, executable='/usr/lib/systemd/systemd', sha256=check.digest(b'systemd'),
                         boot_id='8' * 32), checker=dict(path=str(SIDECAR), sha256=check.digest(b'synthetic-sidecar'))))
        self.files[Path('/proc/sys/kernel/random/boot_id')] = ('8' * 32).encode()
        self.files[Path('/usr/lib/systemd/systemd')] = b'systemd'
        self.files[SIDECAR] = b'synthetic-sidecar'
        self.response = dict(
            result='RUNTIME_NAMESPACE_OBSERVED', operation='operation-one', plan_sha256='b' * 64,
            effect_id='c' * 64, business_effect=False,
            process=dict(pid=234, start_ticks='456', boot_id='8' * 32, invocation_id='4' * 32),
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
                TimersMonotonic=['{ OnUnitInactiveUSec=1min; next_elapse=3h }'],
                NextElapseUSecMonotonic='3h', NextElapseUSecRealtime='n/a')
            self.observed[key] = dict(ActiveState='active', InvocationID='7' * 32)
        self.current = dict(result='ACTIVATION_DISPATCHED', units=self.observed,
                            initial_publications=dict(result='CONFIRMED'), publications={},
                            first_effect=dict(result='SIGNER_DISPATCH'))
        self.add_load_probe()

    def add_load_probe(self):
        unit = 'fc-synthetic-load-probe.service'
        self.config['load_publisher'] = dict(identity=dict(uid=993, gid=980),
            script=dict(sha256='a' * 64), config=dict(sha256='b' * 64))
        raw_unit = b'synthetic load probe unit bytes'
        checksum = check.digest(raw_unit)
        self.files[self.context['runtime'] / 'units' / unit] = raw_unit
        self.context['receipt']['pins']['artifacts']['units/' + unit] = checksum
        installed_path = self.evidence / 'units-installed-inactive.json'
        installed = json.loads(self.files[installed_path])
        installed['files']['/etc/systemd/system/' + unit] = checksum
        self.put(installed_path, installed)
        for path, raw in tuple(self.files.items()):
            if path.parent == self.evidence and path.name.startswith('namespace-probe-'):
                self.files[path.with_name(path.name.replace('namespace-probe-', 'load-probe-'))] = raw.replace(
                    self.unit.encode(), unit.encode()).replace(('4' * 32).encode(), ('9' * 32).encode())
        self.change_file(self.evidence / 'load-probe-intent.json', ('unit_sha256',), checksum)
        response = copy.deepcopy(self.response)
        response.pop('api_module')
        response.pop('publisher')
        response.update(result='LOAD_SANDBOX_OBSERVED', identity=self.identity(unit), load=dict(
            result='LOAD_EXEC_INPUTS_VERIFIED_NO_SAMPLE', business_effect=False, uid=993, gid=980, groups=[],
            capabilities=dict(CapInh=0, CapEff=0, CapPrm=0, CapBnd=0, CapAmb=0), no_new_privileges=True,
            executable='/synthetic/python3.14', script_sha256='a' * 64, config_sha256='b' * 64, pid=235,
            cgroup='0::/system.slice/' + unit + '\n'))
        response['process']['invocation_id'] = '9' * 32
        journal_path = self.evidence / 'load-probe-journal.private.log'
        rows = [json.loads(line) for line in self.files[journal_path].splitlines()]
        rows[1]['MESSAGE'] = check.canonical(response).decode()
        self.files[journal_path] = b''.join(check.canonical(row) + b'\n' for row in rows)
        journal_pin = check.digest(self.files[journal_path])
        for name in ('load-probe-raw-observation.json', 'load-probe-observation.json'):
            self.change_file(self.evidence / name, ('journal_sha256',), journal_pin)
        self.change_file(self.evidence / 'load-probe-observation.json', ('terminal_provenance', 'journal_sha256'), journal_pin)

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
        manager = dict(_PID='1', _UID='0', _GID='0', _EXE='/usr/lib/systemd/systemd',
                       _TRANSPORT='journal', _SYSTEMD_UNIT='init.scope', UNIT=self.unit, INVOCATION_ID='4' * 32)
        rows = [dict(manager, MESSAGE_ID='7d4958e842da4a758f6c1cdc7b36dcc5', JOB_TYPE='start', JOB_ID='17'),
                dict(_PID='234', _UID='0', _GID='0', _EXE='/synthetic/python3.14', _TRANSPORT='stdout',
                     _SYSTEMD_UNIT=self.unit, _SYSTEMD_INVOCATION_ID='4' * 32,
                     MESSAGE=check.canonical(self.response).decode()),
                dict(manager, MESSAGE_ID='7ad2d189f7e94e70a38c781354912448'),
                dict(manager, MESSAGE_ID='39f53479d3a045ac8e11786248231fbf', JOB_TYPE='start', JOB_ID='17', JOB_RESULT='done')]
        for index, row in enumerate(rows):
            row.update(__CURSOR='cursor-' + str(index), __REALTIME_TIMESTAMP=str(100100000 + index * 100000),
                       __MONOTONIC_TIMESTAMP=str(5000000 + index * 100000), _BOOT_ID='8' * 32)
        self.sync_journal(rows)

    def sync_journal(self, rows):
        journal = b''.join(check.canonical(row) + b'\n' for row in rows)
        self.files[self.evidence / 'namespace-probe-journal.private.log'] = journal
        self.probe_observation['journal_sha256'] = check.digest(journal)
        self.probe_observation.pop('terminal_provenance', None)
        self.put(self.evidence / 'namespace-probe-raw-observation.json', self.probe_observation)
        self.probe_observation['terminal_provenance'] = dict(schema='fc-mesh-namespace-terminal-v1',
            provenance='TRUSTED_PID1_JOURNAL_AND_RUNNER_STDOUT', invocation_id='4' * 32, pid=234,
            boot_id='8' * 32, job_id='17', journal_sha256=check.digest(journal),
            manager_sha256=check.digest(b'systemd'), cursors=[row['__CURSOR'] for row in rows],
            raw_properties_preserved=True)
        self.put(self.evidence / 'namespace-probe-observation.json', self.probe_observation)

    def start_path(self, role):
        invocation = self.properties['fc-synthetic-' + role + '.service']['InvocationID']
        return self.context['runtime'] / 'records' / (role + '-start-' + invocation + '.json')


@pytest.fixture
def evidence(monkeypatch):
    value = SyntheticEvidence()
    monkeypatch.setattr(check, 'boot_id', lambda: '8' * 32)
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


def resource_accounting_rows(evidence):
    rows = [json.loads(line) for line in evidence.files[
        evidence.evidence / 'namespace-probe-journal.private.log'].splitlines()]
    accounting = dict(rows[-1], MESSAGE_ID='ae8f7b866b0347b9af31fe1c80b127c0',
                      __CURSOR='cursor-4', __REALTIME_TIMESTAMP='100500000',
                      __MONOTONIC_TIMESTAMP='5400000', CPU_USAGE_NSEC='2980000000')
    rows.append(accounting)
    return rows


def test_namespace_accepts_bound_pid1_resource_accounting_without_discarding_it(evidence):
    evidence.sync_journal(resource_accounting_rows(evidence))
    before = copy.deepcopy(evidence.files)
    result = check.namespace_probe(evidence.context)
    assert result['result'] == 'VERIFIED'
    assert result['terminal_provenance']['cursors'] == ['cursor-' + str(index) for index in range(5)]
    assert evidence.files == before


@pytest.mark.parametrize('field,replacement', [
    ('_PID', '234'), ('_UID', '993'), ('_GID', '980'), ('_EXE', '/untrusted/systemd'),
    ('_TRANSPORT', 'stdout'), ('_SYSTEMD_UNIT', 'other.service'), ('UNIT', 'other.service'),
    ('INVOCATION_ID', '0' * 32), ('_BOOT_ID', '0' * 32), ('MESSAGE_ID', '0' * 32),
    ('__CURSOR', 'cursor-3'), ('__MONOTONIC_TIMESTAMP', '5000000'),
    ('__REALTIME_TIMESTAMP', '102000000'),
])
def test_namespace_resource_accounting_cannot_spoof_terminal_provenance(evidence, field, replacement):
    rows = resource_accounting_rows(evidence)
    rows[-1][field] = replacement
    evidence.sync_journal(rows)
    with pytest.raises(ValueError, match='CHECK_PROBE_'):
        check.namespace_probe(evidence.context)


@pytest.mark.parametrize('change', ['duplicate', 'before-finish', 'replace-finish'])
def test_namespace_resource_accounting_cannot_replace_required_records(evidence, change):
    rows = resource_accounting_rows(evidence)
    if change == 'duplicate':
        rows.append(dict(rows[-1], __CURSOR='cursor-5'))
    elif change == 'before-finish':
        rows[-1], rows[-2] = rows[-2], rows[-1]
    else:
        rows.pop(-2)
    evidence.sync_journal(rows)
    with pytest.raises(ValueError, match='CHECK_PROBE_'):
        check.namespace_probe(evidence.context)


def test_load_sandbox_proof_is_readonly_and_exact(evidence):
    before = copy.deepcopy(evidence.files)
    result = check.namespace_probe(evidence.context, 'load')
    assert result['result'] == 'VERIFIED'
    assert result['invocation_id'] == '9' * 32
    assert result['load']['capabilities'] == dict(CapInh=0, CapEff=0, CapPrm=0, CapBnd=0, CapAmb=0)
    assert result['load']['uid'] == 993 and result['load']['gid'] == 980
    assert evidence.files == before


@pytest.mark.parametrize('fields,replacement', [
    (('uid',), 0), (('gid',), 982), (('groups',), [0]),
    (('capabilities', 'CapInh'), 256), (('capabilities', 'CapEff'), 128),
    (('capabilities', 'CapPrm'), 128), (('capabilities', 'CapBnd'), 128),
    (('capabilities', 'CapAmb'), 128), (('no_new_privileges',), False),
    (('script_sha256',), '0' * 64), (('config_sha256',), '0' * 64),
    (('executable',), '/private/venv/python'), (('pid',), 234),
    (('business_effect',), True), (('cgroup',), '0::/system.slice/other.service\n'),
])
def test_load_sandbox_response_refuses_wrong_identity_or_capability(evidence, fields, replacement):
    rows = [json.loads(line) for line in evidence.files[evidence.evidence / 'load-probe-journal.private.log'].splitlines()]
    response = json.loads(rows[1]['MESSAGE'])
    replace_field(response['load'], fields, replacement)
    with pytest.raises(ValueError, match='CHECK_LOAD_SANDBOX_IDENTITY|CHECK_PROCESS_UNIT_CGROUP'):
        check.load_probe_response(evidence.config, response, 'fc-synthetic-load-probe.service')


def test_missing_load_sandbox_proof_prevents_qualification(evidence):
    del evidence.files[evidence.evidence / 'load-probe-observation.json']
    result = check.runtime_readiness(evidence.context, evidence.current, {}, dict(result='OBSERVED'))
    assert result['result'] == 'NOT_QUALIFIED'
    assert 'load_sandbox' in result['blockers']


def test_namespace_collected_oneshot_keeps_raw_properties(evidence):
    evidence.probe_observation['properties'].update(InvocationID='', ExecMainPID='0')
    evidence.sync_probe()
    before = copy.deepcopy(evidence.files)
    result = check.namespace_probe(evidence.context)
    assert result['result'] == 'VERIFIED'
    assert result['invocation_id'] == '4' * 32
    assert result['raw_properties']['InvocationID'] == ''
    assert result['raw_properties']['ExecMainPID'] == '0'
    assert result['terminal_provenance']['pid'] == 234
    assert result['terminal_provenance']['provenance'] == 'TRUSTED_PID1_JOURNAL_AND_RUNNER_STDOUT'
    assert evidence.files == before


@pytest.mark.parametrize('row,field,replacement', [
    (0, '_PID', '234'), (0, '_UID', '993'), (0, '_GID', '980'),
    (0, '_EXE', '/untrusted/systemd'), (0, '_TRANSPORT', 'stdout'),
    (0, '_SYSTEMD_UNIT', 'other.service'), (0, 'UNIT', 'other.service'),
    (0, 'INVOCATION_ID', '0' * 32), (0, 'MESSAGE_ID', '0' * 32),
    (0, 'JOB_TYPE', 'stop'), (0, 'JOB_ID', '0'),
    (1, '_PID', '235'), (1, '_UID', '993'), (1, '_GID', '980'),
    (1, '_EXE', '/untrusted/python'), (1, '_TRANSPORT', 'journal'),
    (1, '_SYSTEMD_UNIT', 'other.service'), (1, '_SYSTEMD_INVOCATION_ID', '0' * 32),
    (2, 'INVOCATION_ID', '0' * 32), (2, '_PID', '234'),
    (3, 'JOB_ID', '18'), (3, 'JOB_RESULT', 'failed'), (3, '_PID', '234'),
    (3, 'MESSAGE_ID', '0' * 32), (3, '_BOOT_ID', '0' * 32),
    (3, '__CURSOR', 'cursor-0'), (3, '__MONOTONIC_TIMESTAMP', '5000000'),
    (3, '__REALTIME_TIMESTAMP', '102000000'), (0, '__REALTIME_TIMESTAMP', '99000000'),
])
def test_namespace_journal_trust_boundary(evidence, row, field, replacement):
    rows = [json.loads(line) for line in evidence.files[
        evidence.evidence / 'namespace-probe-journal.private.log'].splitlines()]
    rows[row][field] = replacement
    evidence.sync_journal(rows)
    result = check.proof_observation(lambda: check.namespace_probe(evidence.context))
    assert result['result'] == 'NOT_VERIFIED'
    assert result['reason'].startswith('CHECK_PROBE_')


@pytest.mark.parametrize('count', [0, 1, 2, 3, 5])
def test_namespace_journal_incomplete_or_foreign_records(evidence, count):
    rows = [json.loads(line) for line in evidence.files[
        evidence.evidence / 'namespace-probe-journal.private.log'].splitlines()]
    evidence.sync_journal((rows + [dict(rows[-1], UNIT='foreign.service')])[:count])
    with pytest.raises(ValueError, match='CHECK_PROBE_TERMINAL_RECORD_COUNT'):
        check.namespace_probe(evidence.context)


@pytest.mark.parametrize('property_name,replacement', [('InvocationID', '0' * 32), ('ExecMainPID', '235')])
def test_namespace_raw_properties_conflicting_identity(evidence, property_name, replacement):
    evidence.probe_observation['properties'][property_name] = replacement
    evidence.sync_probe()
    with pytest.raises(ValueError, match='CHECK_PROBE_RAW_'):
        check.namespace_probe(evidence.context)


def test_namespace_raw_receipt_not_rewritten(evidence):
    evidence.change_file(evidence.evidence / 'namespace-probe-raw-observation.json',
                         ('properties', 'InvocationID'), '')
    with pytest.raises(ValueError, match='CHECK_PROBE_RAW_OBSERVATION'):
        check.namespace_probe(evidence.context)


def test_namespace_terminal_provenance_not_self_attested(evidence):
    evidence.change_file(evidence.evidence / 'namespace-probe-observation.json',
                         ('terminal_provenance', 'pid'), 235)
    with pytest.raises(ValueError, match='CHECK_PROBE_TERMINAL_PROVENANCE'):
        check.namespace_probe(evidence.context)


@pytest.mark.parametrize('fields,replacement', [
    (('operation',), 'other'), (('plan_sha256',), '0' * 64), (('effect_id',), '0' * 64),
    (('source_sha256',), '0' * 64), (('runtime_sha256',), '0' * 64),
    (('checker', 'sha256'), '0' * 64), (('manager', 'boot_id'), '0' * 32),
    (('manager', 'sha256'), '0' * 64), (('manager', 'pid'), 234),
])
def test_namespace_full_intent_and_manager_binding(evidence, fields, replacement):
    evidence.change_file(evidence.evidence / 'namespace-probe-intent.json', fields, replacement)
    result = check.proof_observation(lambda: check.namespace_probe(evidence.context))
    assert result['result'] == 'NOT_VERIFIED'
    assert result['reason'].startswith('CHECK_PROBE_')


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


@pytest.mark.parametrize('role', ['namespace', 'load'])
def test_original_probe_checker_is_explicit_and_never_relabelled(evidence, role):
    original = dict(path='/synthetic-original-checker.py', sha256=check.digest(b'original checker'))
    evidence.files[Path(original['path'])] = b'original checker'
    evidence.context['probe_checker'] = original
    intent_path = evidence.evidence / (role + '-probe-intent.json')
    intent = json.loads(evidence.files[intent_path])
    intent['checker'] = original
    evidence.put(intent_path, intent)
    result = check.namespace_probe(evidence.context, role)
    assert result['result'] == 'VERIFIED' and result['checker'] == original
    assert result['checker']['path'] != str(SIDECAR)


@pytest.mark.parametrize('change', ['bytes', 'path', 'intent-sha256'])
def test_original_probe_checker_must_match_bytes_and_historical_intent(evidence, change):
    original = dict(path='/synthetic-original-checker.py', sha256=check.digest(b'original checker'))
    evidence.files[Path(original['path'])] = b'original checker'
    evidence.context['probe_checker'] = original
    intent_path = evidence.evidence / 'namespace-probe-intent.json'
    intent = json.loads(evidence.files[intent_path])
    intent['checker'] = copy.deepcopy(original)
    if change == 'bytes':
        evidence.files[Path(original['path'])] = b'changed original checker'
    elif change == 'path':
        intent['checker']['path'] = '/different-checker.py'
    else:
        intent['checker']['sha256'] = '0' * 64
    evidence.put(intent_path, intent)
    with pytest.raises(ValueError, match='CHECK_PIN_CHANGED|CHECK_PROBE_C_PINS'):
        check.namespace_probe(evidence.context)


@pytest.mark.parametrize('binding', [dict(path='/public', sha256='wrong'), dict(path='/public'),
    dict(path='/public', sha256='a' * 64, unbound=True), []])
def test_probe_checker_schema_is_finite(binding):
    with pytest.raises(ValueError, match='CHECK_PROBE_CHECKER_SCHEMA'):
        check.probe_checker_binding(binding)


@pytest.mark.parametrize('method,payload,status,raw', [
    ('GET', None, 503, b'{"state":"unavailable"}'),
    ('POST', {'signed': 'synthetic'}, 200, b'{"accepted":"unchanged"}'),
])
def test_actual_http_helper_not_shadowed_by_its_function_name(monkeypatch, method, payload, status, raw):
    calls = []
    tls = object()
    class Connection:
        def __init__(self, host, port, **kwargs):
            calls.append(('connect', host, port, kwargs))
        def request(self, *args, **kwargs):
            calls.append(('request', args, kwargs))
        def getresponse(self):
            return SimpleNamespace(status=status, read=lambda maximum: raw)
        def close(self):
            calls.append(('close',))
    monkeypatch.setattr(check.ssl, 'create_default_context', lambda *, cafile: tls if cafile == '/pinned-cert.pem' else None)
    monkeypatch.setattr(check.http_client, 'HTTPSConnection', Connection)
    context = dict(config=dict(tls=dict(certificate='/pinned-cert.pem')))
    assert check.http(context, method, '/status/server-load.json', payload) == (status, raw)
    assert calls[0] == ('connect', 'localhost', 8443, dict(timeout=10, context=tls))
    assert calls[1][2]['body'] == (None if payload is None else check.canonical(payload))
    assert calls[-1] == ('close',)


def test_actual_http_helper_closes_on_response_bound_failure(monkeypatch):
    closed = []
    connection = SimpleNamespace(request=lambda *args, **kwargs: None,
        getresponse=lambda: SimpleNamespace(status=200, read=lambda maximum: b'x' * maximum),
        close=lambda: closed.append(True))
    monkeypatch.setattr(check.ssl, 'create_default_context', lambda **kwargs: object())
    monkeypatch.setattr(check.http_client, 'HTTPSConnection', lambda *args, **kwargs: connection)
    with pytest.raises(ValueError, match='CHECK_HTTP_SIZE'):
        check.http(dict(config=dict(tls=dict(certificate='/public.pem'))), 'GET', '/status/server-load.json')
    assert closed == [True]


def test_actual_shaped_systemd_timer_vector_keeps_both_deadlines(monkeypatch):
    entries = ['{ OnUnitInactiveUSec=1min; next_elapse=3h }', '{ OnActiveUSec=1min; next_elapse=2h }']
    raw = ('ActiveState=active\n' + ''.join('TimersMonotonic=' + item + '\n' for item in entries)).encode()
    monkeypatch.setattr(check, 'command', lambda *args, **kwargs: raw)
    value = check.unit_properties('synthetic.timer', ('ActiveState', 'TimersMonotonic'))
    assert value == dict(ActiveState='active', TimersMonotonic=entries)


@pytest.mark.parametrize('raw', [
    b'ActiveState=active\nActiveState=active\n',
    b'Unrequested=active\n', b'TimersMonotonic=not-a-typed-vector\n',
    b'TimersMonotonic={ OnActiveUSec=1min; next_elapse=2h }\n' * 2,
    b'TimersMonotonic={ OnUnknownUSec=1min; next_elapse=2h }\n',
])
def test_other_duplicates_and_malformed_timer_vectors_refuse(monkeypatch, raw):
    monkeypatch.setattr(check, 'command', lambda *args, **kwargs: raw)
    with pytest.raises(ValueError, match='CHECK_UNIT_PROPERTIES_SCHEMA|CHECK_TIMER_VECTOR_'):
        check.unit_properties('synthetic.timer', ('ActiveState', 'TimersMonotonic'))


@pytest.mark.skipif(sys.platform != 'linux', reason='procfs-only fixed kernel source')
def test_real_boot_id_read_is_bounded_at_128(monkeypatch):
    original = os.read
    sizes = []
    def bounded(descriptor, size):
        sizes.append(size)
        return original(descriptor, size)
    monkeypatch.setattr(check.os, 'read', bounded)
    actual = check.boot_id()
    assert actual == Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    assert sizes == [128]


@pytest.mark.parametrize('raw', [b'', b'x' * 128, b'8' * 32, b'8' * 36 + b'\n',
    b'88888888-8888-8888-8888-888888888888\nforeign'])
def test_fixed_boot_id_rejects_non_uuid_data(monkeypatch, raw):
    monkeypatch.setattr(check.os, 'read', lambda descriptor, size: raw)
    with pytest.raises(ValueError, match='CHECK_BOOT_ID_UUID'):
        check.boot_id()


def test_boot_id_rejects_non_root_source(monkeypatch):
    original = os.fstat
    def foreign(descriptor):
        info = original(descriptor)
        return SimpleNamespace(st_mode=info.st_mode, st_uid=1000, st_gid=0, st_dev=info.st_dev)
    monkeypatch.setattr(check.os, 'fstat', foreign)
    with pytest.raises(ValueError, match='CHECK_BOOT_ID_SOURCE'):
        check.boot_id()
