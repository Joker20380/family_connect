"""Local-only fork/exec and synthetic strict acceptance; no physical qualification."""

import copy
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time

import pytest

from scripts import owner_week_issuance_validator as validator
from scripts import owner_week_issuance_execution as execution
from scripts import owner_week_issuance_acceptance as acceptance
from scripts import owner_week_process_evidence as processes
from test_owner_week_issuance_launch import composition
from test_owner_week_issuance_publication import monitor_boundaries


@pytest.fixture(autouse=True)
def no_external_effects(monkeypatch):
    original = subprocess.Popen
    def forbidden(*args, **kwargs):
        raise AssertionError('EXTERNAL_EFFECT_FORBIDDEN')
    def local_process(command, *args, **kwargs):
        assert command[:2] == [sys.executable, '-u']
        assert Path(command[2]) == Path(__file__).parent / 'fixtures/local_fork_exec.py'
        return original(command, *args, **kwargs)
    monkeypatch.setattr(subprocess, 'Popen', local_process)
    monkeypatch.setattr(subprocess, 'run', forbidden)
    monkeypatch.setattr(os, 'system', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)


def enriched(monkeypatch):
    report = composition(monkeypatch)
    image = dict(device=1, inode=2, size=3, sha256='e' * 64)
    for row in report['runtime_processes']:
        row.update(observation_start_ns=row['observed_monotonic_ns'] - 1000, executable=image,
                   fork_no_exec=False, exec_evidence='LINUX_PROC_STABLE_V1', memory_sha256='a' * 64)
    report['timer_observation']['expected_executable'] = image
    report['timer_observation']['transactions'][-1]['commit_decided'] = True
    for sample in report['timer_observation']['samples'][2:]:
        sample['units'][execution.RENEWAL]['ExecMainPID'] = '100'
    return report


def test_native_namespace_collects_actual_socket_inodes(tmp_path, monkeypatch):
    directory = tmp_path / 'proc/123'
    root = directory / 'root'
    wrapper = root / 'usr/bin/ssh'
    wrapper.parent.mkdir(parents=True)
    wrapper.write_bytes(b'isolated wrapper bytes')
    wrapper.chmod(0o755)
    namespace = directory / 'ns/mnt'
    namespace.parent.mkdir()
    namespace.symlink_to('mnt:[12345]')
    targets = root / 'run/fc-mesh-owner-control-20261202'
    targets.mkdir(parents=True)
    sources = {node: '/run/native-test/' + node + '.sock' for node in ('nl1', 'nl2')}
    paths = {source: targets / (node + '.sock') for node, source in sources.items()}
    monkeypatch.setattr(processes, 'Path', lambda value: paths.get(str(value), Path(value)))
    sockets = []
    try:
        monkeypatch.chdir(targets)
        for path in paths.values():
            connection = socket.socket(socket.AF_UNIX)
            connection.bind(path.name)
            sockets.append(connection)
        configuration = dict(operation='offline-namespace', candidate_sha256='a' * 64,
            native_plan_sha256='b' * 64, wrapper_sha256=processes.executable(wrapper)['sha256'], sockets=sources)
        result = processes.native_consumer_snapshot(directory, configuration)
        assert result['wrapper']['sha256'] == configuration['wrapper_sha256']
        assert result['mount_namespace'] == 'mnt:[12345]'
        for node, source in sources.items():
            assert result['sockets'][node]['actual'] == result['sockets'][node]['host']
            assert result['sockets'][node]['actual']['st_ino'] == paths[source].stat().st_ino
        paths[sources['nl1']].unlink()
        paths[sources['nl1']].write_bytes(b'not a socket')
        with pytest.raises(ValueError, match='PROCESS_NATIVE_SOCKET_TYPE'):
            processes.native_consumer_snapshot(directory, configuration)
    finally:
        for connection in sockets:
            connection.close()


def test_three_inherited_children_have_unknown_future(monkeypatch):
    report = enriched(monkeypatch)
    parent = report['runtime_processes'][0]
    for pid in (102, 103, 104):
        report['runtime_processes'].append(dict(parent, pid=pid, ppid=100, starttime='930', fork_no_exec=True,
            observation_start_ns=9400000000, observed_monotonic_ns=9400001000))
    with pytest.raises(ValueError, match='LIFECYCLE_PROC_IDENTITY_UNKNOWN'):
        validator.validate_substantive(report)


def test_missing_exec_evidence_is_not_acceptance(monkeypatch):
    report = enriched(monkeypatch)
    del report['runtime_processes'][0]['exec_evidence']
    with pytest.raises(Exception):
        validator.validate_substantive(report)


def test_committed_survives_independent_failure(monkeypatch):
    report = enriched(monkeypatch)
    report.update(status='FAIL', actual_scheduled_issuance='NOT_RUN')
    result = acceptance.classify(1, report, report['cleanup'])
    assert result.get('transaction_observation') == 'COMMITTED'
    assert result['overall_acceptance'] == 'NOT_ACCEPTED'


@pytest.mark.parametrize('dispatched', [False, True])
def test_not_dispatched_and_lost_response_are_distinct(dispatched):
    report = dict(renewal_dispatch_attempted=dispatched)
    result = acceptance.classify(1, report, {})
    assert result['transaction_observation'] == ('UNKNOWN' if dispatched else 'NOT_RUN')
    assert result['replay'] == 'FORBIDDEN' and result['launcher_exit_code'] == 1


def test_missing_producer_cannot_claim_no_dispatch(tmp_path):
    from scripts import owner_week_issuance_launch as launch
    assert launch.complete_host(tmp_path, 1, 'preview-sandbox-test', {}, {}, ['forbidden']) == 1
    result = json.loads((tmp_path / 'acceptance.json').read_text())
    assert result['transaction_observation'] == 'UNKNOWN' and result['replay'] == 'FORBIDDEN'


def test_committed_cleanup_unconfirmed_is_not_cleaned(monkeypatch):
    report = enriched(monkeypatch)
    del report['final_snapshots']['NL2']['terminal']
    result = acceptance.classify(1, report, {})
    assert result['transaction_observation'] == 'COMMITTED'
    assert result['transaction_cleanup'] == 'UNCONFIRMED' and result['launcher_exit_code'] == 1


def test_preexec_then_controller_exec_is_one_execution(monkeypatch):
    report = enriched(monkeypatch)
    parent, child = report['runtime_processes']
    before = dict(child, argv=parent['argv'], fork_no_exec=True,
                  observation_start_ns=9200000000, observed_monotonic_ns=9200001000)
    report['runtime_processes'].insert(1, before)
    events = []
    execution.process_evidence.retain_batch({}, events, dict(schema='process-batch-v2',
        observations=report['runtime_processes'], events=[]))
    report['process_journal'].update(events=events, sha256=execution.process_evidence.digest(events))
    assert validator.validate_substantive(report)


def test_repeated_observations_are_not_repeated_executions(monkeypatch):
    report = enriched(monkeypatch)
    report['runtime_processes'].append(dict(report['runtime_processes'][0],
        observation_start_ns=9400000000, observed_monotonic_ns=9400001000))
    assert validator.validate_substantive(report)


def test_actual_monitor_keeps_exec_state_transition(tmp_path, monkeypatch):
    monitor_boundaries(tmp_path, monkeypatch)
    report = enriched(monkeypatch)
    after = report['runtime_processes'][0]
    before = dict(after, fork_no_exec=True)
    samples = iter([[before], [after]])
    monkeypatch.setattr(execution, 'process_sample', lambda: dict(schema='process-batch-v2', observations=next(samples, []), events=[]))
    failures = []
    def run():
        try:
            execution.monitor('preview-sandbox-test')
        except Exception as error:
            failures.append(error)
    worker = threading.Thread(target=run)
    worker.start()
    deadline = time.monotonic() + 2
    while not (tmp_path / 'issuance-monitor.ready.json').exists():
        assert worker.is_alive() and time.monotonic() < deadline
        time.sleep(.005)
    time.sleep(.05)
    identity = json.loads((tmp_path / 'issuance-monitor.ready.json').read_text())['identity']
    execution.sandbox.save(tmp_path / 'issuance-monitor.stop.json', identity)
    worker.join(3)
    assert not worker.is_alive() and not failures
    result = json.loads((tmp_path / 'issuance-monitor.result.json').read_text())
    assert [row['fork_no_exec'] for row in result['runtime_processes']] == [True, False]


@pytest.mark.parametrize('defect', ['two-launchers', 'two-controllers', 'foreign', 'mainpid', 'execmainpid',
    'invocation', 'boot', 'cgroup', 'reuse', 'starttime', 'ambiguous-exec', 'operation', 'causality',
    'divergence', 'reexec', 'preexec-foreign', 'cleanup', 'unknown', 'repeat', 'executable', 'interval'])
def test_strict_negative(monkeypatch, defect):
    report = enriched(monkeypatch)
    rows = report['runtime_processes']
    parent, child = rows
    if defect == 'two-launchers':
        rows.append(dict(parent, pid=102))
    elif defect == 'two-controllers':
        rows.append(dict(child, pid=102))
    elif defect == 'foreign':
        rows.append(dict(parent, pid=102, ppid=999, invocation_id='b' * 32))
    elif defect in ('mainpid', 'execmainpid'):
        report['timer_observation']['samples'][2]['units'][execution.RENEWAL][
            'MainPID' if defect == 'mainpid' else 'ExecMainPID'] = '999'
    elif defect in ('invocation', 'boot', 'cgroup'):
        parent[dict(invocation='invocation_id', boot='boot_id', cgroup='cgroup')[defect]] = 'foreign'
    elif defect == 'reuse':
        rows.append(dict(parent, starttime='920'))
    elif defect == 'starttime':
        parent['starttime'] = '1'
    elif defect == 'ambiguous-exec':
        parent['fork_no_exec'] = 'false'
    elif defect == 'operation':
        report['timer_observation']['transactions'][0]['operation_id'] = 'foreign'
    elif defect == 'causality':
        report['timer_observation']['transactions'][0]['monotonic_ns'] = 1
    elif defect == 'divergence':
        report['runtime_processes'] = copy.deepcopy(rows[:-1])
    elif defect == 'reexec':
        rows.append(dict(parent, observation_start_ns=9400000000, observed_monotonic_ns=9400001000,
                         memory_sha256='b' * 64))
    elif defect == 'preexec-foreign':
        rows.append(dict(parent, pid=102, ppid=999, fork_no_exec=True))
    elif defect == 'cleanup':
        report['cleanup']['authority_removed'] = False
    elif defect == 'unknown':
        report['unknown_dispatches'] = ['lost-response']
    elif defect == 'repeat':
        report['receiver_records']['NL1']['readback-7']['action'] = 'acquire'
    elif defect == 'executable':
        parent['executable'] = dict(parent['executable'], inode=999)
    elif defect == 'interval':
        parent['observation_start_ns'] = parent['observed_monotonic_ns'] + 1
    with pytest.raises(Exception):
        validator.validate_physical(report)


def test_real_fork_exec_same_argv_preserves_transition(tmp_path):
    script = Path(__file__).parent / 'fixtures/local_fork_exec.py'
    argv = [sys.executable, '-u', str(script), str(tmp_path)]
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, text=True, start_new_session=True,
                               env={'PATH': '/usr/bin:/bin', 'INVOCATION_ID': 'a' * 32})
    try:
        deadline = time.monotonic() + 8
        while not (tmp_path / 'ready').exists():
            assert process.poll() is None and time.monotonic() < deadline
            time.sleep(.01)
        pids = [int(value) for value in (tmp_path / 'ready').read_text().split()]
        boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        before = [processes.read_process(Path('/proc') / str(pid), [argv], boot) for pid in pids]
        assert [row['fork_no_exec'] for row in before] == [False, True, True, True]
        (tmp_path / 'go').touch()
        while not (tmp_path / 'executed').exists():
            assert time.monotonic() < deadline
            time.sleep(.01)
        after = processes.read_process(Path('/proc') / str(pids[1]), [argv], boot)
        assert after['fork_no_exec'] is False
        assert all(before[1][name] == after[name] for name in ('pid', 'ppid', 'starttime', 'argv'))
        assert processes.transition_key(before[1]) != processes.transition_key(after)
        retained = {}
        original = {}
        for row in (before[1], after):
            retained.setdefault(processes.transition_key(row), row)
            original.setdefault((row['pid'], row['starttime'], tuple(row['argv'])), row)
        assert len(retained) == 2
        assert len(original) == 1 and next(iter(original.values()))['fork_no_exec'] is True
        (tmp_path / 'real-exec-evidence.json').write_text(json.dumps(dict(before=before, after=after)))
    finally:
        (tmp_path / 'stop').touch()
        try:
            process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate(timeout=5)
    assert all(not Path('/proc', str(pid)).exists() for pid in pids)


def test_stat_comm_parentheses_and_flag_position():
    fields = ['S', '12'] + ['0'] * 50
    fields[6], fields[19] = str(processes.PF_FORKNOEXEC), '987'
    value = processes.stat_identity('99 (a ) confusing (comm)) ' + ' '.join(fields))
    assert value['ppid'] == 12 and value['starttime'] == '987' and value['fork_no_exec'] is True


@pytest.mark.parametrize('defect', ['disappear', 'reuse', 'exec', 'argv'])
def test_unstable_proc_snapshot_refused(tmp_path, monkeypatch, defect):
    directory = tmp_path / '100'
    directory.mkdir()
    fields = ['S', '1'] + ['0'] * 50
    fields[19] = '100'
    raw = '100 (python) ' + ' '.join(fields)
    (directory / 'stat').write_text(raw)
    (directory / 'cmdline').write_bytes(b'python\0script\0')
    (directory / 'environ').write_bytes(b'INVOCATION_ID=abc\0SECRET=not-saved\0')
    (directory / 'cgroup').write_text('0::/test')
    calls = []
    def image(path):
        calls.append(path)
        if len(calls) == 2:
            if defect == 'disappear':
                (directory / 'stat').unlink()
            elif defect == 'argv':
                (directory / 'cmdline').write_bytes(b'changed\0')
            else:
                fields[19 if defect == 'reuse' else 6] = '200' if defect == 'reuse' else '64'
                (directory / 'stat').write_text('100 (python) ' + ' '.join(fields))
        return dict(device=1, inode=2, size=3, sha256='a' * 64)
    monkeypatch.setattr(processes, 'executable', image)
    with pytest.raises((ValueError, FileNotFoundError)):
        processes.read_process(directory, [['python', 'script']], 'boot')
