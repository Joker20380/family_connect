import copy
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import pytest

from scripts import owner_week_issuance_validator as validator
from scripts import owner_week_issuance_launch as launch
from scripts import owner_week_issuance_execution as execution
from test_owner_week_issuance_launch import composition


@pytest.fixture(autouse=True)
def isolated_effects(monkeypatch):
    original = subprocess.Popen
    def forbidden(*args, **kwargs):
        raise AssertionError('EXTERNAL_EFFECT_FORBIDDEN')
    def local_only(command, *args, **kwargs):
        assert Path(command[2]) == Path(__file__).parent / 'fixtures/local_short_exec.py'
        assert kwargs['executable'] == sys.executable
        return original(command, *args, **kwargs)
    monkeypatch.setattr(subprocess, 'Popen', local_only)
    monkeypatch.setattr(subprocess, 'run', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(os, 'system', forbidden)


def final_receipts(report):
    units = copy.deepcopy(report['timer_observation']['samples'][-1]['units'])
    for name in execution.UNITS:
        units[name]['ActiveState'] = 'inactive'
        if name.endswith('.service'):
            units[name]['ControlGroup'] = ''
    report['cleanup_stop'] = dict(command=['systemctl', 'stop', execution.RENEWAL.replace('.service', '.timer'),
        execution.DIRECTORY.replace('.service', '.timer')], operation=report['sandbox_operation'],
        before_monotonic_ns=16000000000, monotonic_ns=17000000000,
        boot_id=report['initial_snapshots']['RU']['boot_id'], states=units)
    report['journal_final_confirmation'] = {}
    observation = report['timer_observation']
    identity = observation['references']['identity']
    observation.update(held=dict(status='PASS', identity=identity, referenced=list(execution.UNITS)),
                       held_monotonic_ns=15700000000, monitors_exited=True)
    for role in ('NL1', 'NL2'):
        window = report['route_observation']['receiver_windows'][role]
        window.update(operation=report['sandbox_operation'], stopped_monotonic_ns=16000000000,
            final_records={name: launch.issuance.core.digest(launch.issuance.core.canonical(value))
                           for name, value in report['receiver_records'][role].items()})
        report['journal_final_confirmation'][role] = dict(unchanged=True, role=role,
            operation=report['sandbox_operation'], scheduled_operation=report['operation'], boot_id=window['boot_id'],
            closed_window_sha256=launch.issuance.core.digest(launch.issuance.core.canonical(window)),
            records_sha256=launch.issuance.core.digest(launch.issuance.core.canonical(window['final_records'])),
            observed_monotonic_ns=18000000000)
    report['reference_release'] = dict(operation=report['sandbox_operation'], boot_id=report['initial_snapshots']['RU']['boot_id'],
        before_monotonic_ns=19000000000, monotonic_ns=20000000000,
        states=dict(monotonic_ns=19500000000, boot_id=report['initial_snapshots']['RU']['boot_id'], units=copy.deepcopy(units)),
        held=copy.deepcopy(observation['held']), release=dict(status='PASS', identity=identity,
            released=list(execution.UNITS), referenced=[], exited=True),
        journal_sha256=launch.issuance.core.digest(launch.issuance.core.canonical(report['journal_final_confirmation'])))
    return report


DEFECTS = ['missing-stop', 'missing-confirm', 'changed', 'string-unchanged', 'int-unchanged',
    'missing-nl', 'writer', 'empty-command', 'wrong-command', 'wrong-binding', 'ack-int',
    'ack-False', 'ack-zero', 'flush-fail', 'missing-role', 'extra-role', 'stop-boot',
    'journal-hash', 'journal-operation', 'late-dispatch']


@pytest.mark.parametrize('defect', DEFECTS)
def test_final_counterexamples(monkeypatch, defect):
    report = final_receipts(composition(monkeypatch))
    if defect == 'missing-stop': del report['cleanup_stop']
    elif defect == 'missing-confirm': del report['journal_final_confirmation']
    elif defect in ('changed', 'string-unchanged', 'int-unchanged'):
        report['journal_final_confirmation']['NL1']['unchanged'] = {'changed': False, 'string-unchanged': 'false', 'int-unchanged': 1}[defect]
    elif defect == 'missing-nl': del report['journal_final_confirmation']['NL2']
    elif defect == 'writer': report['cleanup_stop']['states'][execution.RENEWAL]['MainPID'] = '4'
    elif defect == 'empty-command': report['cleanup_stop']['command'] = []
    elif defect == 'wrong-command': report['cleanup_stop']['command'][1] = 'start'
    elif defect == 'wrong-binding': report['cleanup_stop']['states'][execution.RENEWAL]['Id'] = 'foreign'
    elif defect.startswith('ack-'): report['flush']['RU']['acknowledged'] = {'ack-int': 1, 'ack-False': 'False', 'ack-zero': '0'}[defect]
    elif defect == 'flush-fail': report['flush']['RU']['result'] = 'FAIL'
    elif defect == 'missing-role': del report['flush']['NL2']
    elif defect == 'extra-role': report['flush']['foreign'] = dict(result='PASS', acknowledged=True)
    elif defect == 'stop-boot': report['cleanup_stop']['boot_id'] = 'foreign'
    elif defect == 'journal-hash': report['journal_final_confirmation']['NL1']['records_sha256'] = '0' * 64
    elif defect == 'journal-operation': report['journal_final_confirmation']['NL1']['scheduled_operation'] = 'foreign'
    elif defect == 'late-dispatch': report['cleanup_stop']['states'][execution.RENEWAL]['InvocationID'] = 'f' * 32
    with pytest.raises(Exception):
        validator.validate_physical(report)


def test_final_positive(monkeypatch):
    validator.validate_physical(final_receipts(composition(monkeypatch)))


def disposable(root, monkeypatch):
    report = composition(monkeypatch)
    report['status'] = 'SUBSTANTIVE_PASS'
    substantive = copy.deepcopy(report)
    for key in ('cleanup_stop', 'journal_final_confirmation', 'flush', 'cleanup', 'process_cleanup'):
        substantive.pop(key, None)
    expected = launch.acceptance.report_digest(substantive)
    verdict = dict(status='PASS', scope='SUBSTANTIVE_ONLY', report_sha256=expected,
                   gates=validator.validate_substantive(substantive))
    report['substantive_validation'] = verdict
    for name, value in (('substantive.json', substantive), ('substantive-ready.json', dict(report_sha256=expected)),
                        ('substantive-validation.json', verdict), ('issuance-mode.json', dict(operation=report['sandbox_operation']))):
        launch.sandbox.save(root / name, value)
    for role in launch.issuance.ROLES:
        (root / (role + '.img')).write_bytes(b'disposable-not-a-vm-authority')
        (root / (role + '.img')).chmod(0o600)
    launch.sandbox.save(root / 'launch.intent.json', dict(operation=report['sandbox_operation'], image_identity=launch.image_bindings(root)))
    return report


@pytest.mark.parametrize('defect', ['none', 'missing-producer', 'lost-ack', 'write-failure', 'foreign-operation',
    'foreign-image', 'extra-image', 'symlink-image', 'bad-stop', 'bad-substantive', 'producer-mutated', 'preservation',
    'running', 'unknown', 'runtime', 'production-scope', 'guest-identity', 'inside-nonzero'])
def test_real_pre_cleanup_filesystem(tmp_path, monkeypatch, defect):
    report = disposable(tmp_path, monkeypatch)
    if defect == 'bad-stop': report['cleanup_stop']['command'] = []
    if defect == 'bad-substantive': report['substantive_validation']['report_sha256'] = 'f' * 64
    if defect == 'unknown': report['unconfirmed_effects'] = ['UNKNOWN']
    if defect == 'runtime': report['runtime']['modules'] = 13
    if defect == 'production-scope': report['production_connections'] = 1
    if defect == 'guest-identity': report['guests']['NL1']['boot_id'] = report['guests']['NL2']['boot_id']
    if defect == 'extra-image': (tmp_path / 'foreign.img').write_bytes(b'foreign')
    if defect == 'foreign-image':
        (tmp_path / 'RU.img').rename(tmp_path / 'retained-foreign.img')
        (tmp_path / 'RU.img').write_bytes(b'foreign')
        (tmp_path / 'RU.img').chmod(0o600)
    if defect == 'symlink-image':
        (tmp_path / 'RU.img').rename(tmp_path / 'foreign.img')
        (tmp_path / 'RU.img').symlink_to(tmp_path / 'foreign.img')
    if defect != 'missing-producer': launch.sandbox.save(tmp_path / 'result.json', report)
    original = {role: (tmp_path / (role + '.img')).read_bytes() for role in launch.issuance.ROLES}
    preserved = dict(report['preservation'])
    if defect == 'preservation': preserved['unchanged'] = False
    shutdown = dict(container_absent=True, runner_exited=defect != 'running', errors=[])
    def external(command, **kwargs):
        assert command == ['isolated-independent-reader']
        try:
            value = launch.validate_file(tmp_path / 'pre-cleanup-input.json', pre_cleanup=True)
            if defect == 'producer-mutated': (tmp_path / 'result.json').write_text('{}')
            return subprocess.CompletedProcess(command, 1 if defect == 'lost-ack' else 0, json.dumps(value).encode(), b'')
        except Exception as error:
            return subprocess.CompletedProcess(command, 1, b'', str(error).encode())
    monkeypatch.setattr(launch.sandbox, 'run', external)
    if defect == 'write-failure':
        original_save = launch.sandbox.save
        def failed_write(path, value, **kwargs):
            if path.name == 'pre-cleanup-input.json': raise OSError('TEST_WRITE_FAILURE')
            return original_save(path, value, **kwargs)
        monkeypatch.setattr(launch.sandbox, 'save', failed_write)
    operation = 'foreign' if defect == 'foreign-operation' else report['sandbox_operation']
    passed = launch.pre_cleanup_gate(tmp_path, 1 if defect == 'inside-nonzero' else 0, operation, preserved, shutdown, ['isolated-independent-reader'])
    assert passed is (defect == 'none')
    if passed:
        launch.remove_authorized_images(tmp_path, operation)
        assert not any((tmp_path / (role + '.img')).exists() for role in launch.issuance.ROLES)
        with pytest.raises(Exception): launch.remove_authorized_images(tmp_path, operation)
    else:
        assert original == {role: (tmp_path / (role + '.img')).read_bytes() for role in launch.issuance.ROLES}


def test_committed_final_refusal_remains_committed(monkeypatch):
    report = composition(monkeypatch)
    report['flush']['RU']['acknowledged'] = 1
    result = launch.acceptance.classify(0, report, report['cleanup'])
    assert result['transaction_observation'] == 'COMMITTED'
    assert result['launcher_exit_code'] == 1 and result['replay'] == 'FORBIDDEN'


@pytest.mark.parametrize('defect', ['foreign', 'symlink', 'missing', 'changed-proof'])
def test_image_change_after_independent_gate_is_retained(tmp_path, monkeypatch, defect):
    report = disposable(tmp_path, monkeypatch)
    launch.sandbox.save(tmp_path / 'result.json', report)
    def independent(command, **kwargs):
        verdict = launch.validate_file(tmp_path / 'pre-cleanup-input.json', pre_cleanup=True)
        return subprocess.CompletedProcess(command, 0, json.dumps(verdict).encode(), b'')
    monkeypatch.setattr(launch.sandbox, 'run', independent)
    assert launch.pre_cleanup_gate(tmp_path, 0, report['sandbox_operation'], report['preservation'],
        dict(container_absent=True, runner_exited=True, errors=[]), ['isolated-independent-reader'])
    if defect == 'changed-proof':
        (tmp_path / 'pre-cleanup-validation.json').write_text('{}')
    else:
        (tmp_path / 'RU.img').rename(tmp_path / 'foreign.img')
        if defect == 'foreign': (tmp_path / 'RU.img').write_bytes(b'foreign')
        if defect == 'symlink': (tmp_path / 'RU.img').symlink_to(tmp_path / 'foreign.img')
    with pytest.raises(Exception): launch.remove_authorized_images(tmp_path, report['sandbox_operation'])
    assert (tmp_path / 'NL1.img').read_bytes() == b'disposable-not-a-vm-authority'
    assert (tmp_path / 'NL2.img').read_bytes() == b'disposable-not-a-vm-authority'
    if defect != 'changed-proof': assert (tmp_path / 'foreign.img').exists()


def test_only_own_socket_names_removed(tmp_path, monkeypatch):
    report = disposable(tmp_path, monkeypatch)
    own = socket.socket(socket.AF_UNIX)
    foreign = socket.socket(socket.AF_UNIX)
    try:
        own.bind(str(tmp_path / 'RU.serial.sock'))
        foreign.bind(str(tmp_path / 'foreign.sock'))
        launch.remove_own_sockets(tmp_path, report['sandbox_operation'])
        assert not (tmp_path / 'RU.serial.sock').exists()
        assert (tmp_path / 'foreign.sock').is_socket()
    finally:
        own.close()
        foreign.close()


@pytest.mark.parametrize('phase', ['exec', 'exit'])
def test_real_short_helper_race_is_fail_closed(tmp_path, monkeypatch, phase):
    fixture = str(Path(__file__).parent / 'fixtures/local_short_exec.py')
    interpreter = '/opt/apps/family_connect/friends-access/venv/bin/python'
    monkeypatch.setattr(launch.issuance, 'LAUNCHER', fixture)
    monkeypatch.setattr(launch.runtime.native, 'BASE', str(tmp_path))
    command = [interpreter, '-I', fixture, '--runtime', launch.runtime.native.RUNTIME,
               '--config', str(tmp_path / 'controller-fleet.json')]
    process = subprocess.Popen(command, executable=sys.executable, env={'PATH': '/usr/bin:/bin'})
    original = execution.process_evidence.executable
    try:
        deadline = time.monotonic() + 4
        while not (tmp_path / 'child').exists():
            assert time.monotonic() < deadline
            time.sleep(.005)
        child = int((tmp_path / 'child').read_text())
        def transition(path, *args, **kwargs):
            directory = Path(path).parent
            if directory.name == str(child) and not (tmp_path / 'go').exists():
                assert execution.process_evidence.stat_identity((directory / 'stat').read_text())['fork_no_exec'] is True
                (tmp_path / 'go').touch()
                if phase == 'exit': process.wait(timeout=4)
                else:
                    while (directory / 'cmdline').read_bytes().split(b'\0')[0] != b'/bin/sleep':
                        assert time.monotonic() < deadline
                        time.sleep(.001)
            return original(path, *args, **kwargs)
        monkeypatch.setattr(execution.process_evidence, 'executable', transition)
        batch = execution.process_sample()
        assert any(row['pid'] == process.pid for row in batch['observations'])
        assert any(event['pid'] == child and event['outcome'] == 'UNKNOWN' for event in batch['events'])
    finally:
        (tmp_path / 'go').touch()
        process.wait(timeout=4)
