"""Offline filesystem integration; synthetic VM boundaries, never physical acceptance."""

import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import threading
import time
from types import SimpleNamespace

import pytest

from scripts import owner_week_issuance_execution as execution
from scripts import owner_week_issuance_launch as launch
from test_owner_week_issuance_launch import composition


@pytest.mark.parametrize('defect', [None, 'missing-uid', 'root-owner', 'writable', 'changed-source'])
@pytest.mark.parametrize('technical', [False, True])
def test_native_configuration_preserves_guest_runner_metadata_for_bound_read(tmp_path, monkeypatch, defect, technical):
    from scripts import owner_week_operator_approval as approval
    capsule = {'scripts/owner_week_issuance_execution.py': launch.sha(execution.__file__)}
    source = tmp_path / 'runner.py'
    source.write_bytes(Path(execution.__file__).read_bytes())
    source.chmod(0o644)
    runner = dict(path='/opt/fc-source/scripts/owner_week_issuance_execution.py',
        **execution.issuance.core.binding(source))
    if defect == 'missing-uid':
        del runner['uid']
    elif defect == 'root-owner':
        runner['uid'] = 0
    elif defect == 'writable':
        runner['mode'] = 0o666
    elif defect == 'changed-source':
        runner['sha256'] = '0' * 64
    roles = {}
    observations = {}
    for role in launch.issuance.ROLES:
        private = ['offline-test-key']
        roles[role] = dict(source_capsule=capsule,
            custody=dict(native_disposable=True, foreign_private_keys=False, private_key_files=private),
            offline=dict(native_disposable=True, foreign_private_keys=False, private_key_files=private,
                hashes={'etc/fc-native-authority.pem': 'a' * 64, 'etc/fc-native-host.pub': 'b' * 64}))
        observations[role] = dict(boot_id='offline-' + role)
    observations['RU'].update(runner=runner, operator_public_key={'scope': 'OFFLINE_ONLY'})
    custody = dict(network={'mode': 'none'}, mounts=[], approved_mounts=[])
    monkeypatch.setattr(launch, 'native_image_custody', lambda root: (dict(roles=roles), capsule, custody))
    monkeypatch.setattr(launch.runtime, 'executor_source_manifest', lambda value: {'offline.py': 'c' * 64})
    monkeypatch.setattr(approval, 'verify_disposable_network', lambda *args: None)
    (tmp_path / 'launch.intent.json').write_text(json.dumps(dict(images={role: 'd' * 64 for role in roles})))
    (tmp_path / 'issuance-mode.json').write_text(json.dumps(dict(operation='offline-only')))
    (tmp_path / 'native-executor.json').write_text(json.dumps(dict(technical_pre_switch=technical)))
    if defect:
        with pytest.raises(ValueError, match='ISSUANCE_NATIVE_RUNNER_BINDING'):
            launch.native_configuration(tmp_path, observations, {}, 'offline-operation')
        return
    result = launch.native_configuration(tmp_path, observations, {}, 'offline-operation')
    assert result['runner'] == runner
    assert len(result['interruptions']) == (0 if technical else 4)
    assert (result['concurrency_probe'] is None) is technical
    assert execution.issuance.core.read_bound(source, result['runner']) == source.read_bytes()


@pytest.mark.parametrize('label,operation', [('initial', None), ('admission', 'offline-operation')])
def test_native_boundary_readbacks_are_retained_before_validation_refusal(tmp_path, monkeypatch, label, operation):
    observations = {role: dict(scope='OFFLINE_ONLY', role=role) for role in launch.issuance.ROLES}
    guests = {role: SimpleNamespace(request=lambda action, role=role: observations[role])
              for role in launch.issuance.ROLES}
    def reject(root, observed, profile, selected_operation):
        assert observed == observations and selected_operation == operation
        raise ValueError('OFFLINE_BOUNDARY_REFUSAL')
    monkeypatch.setattr(launch, 'native_configuration', reject)
    with pytest.raises(ValueError, match='OFFLINE_BOUNDARY_REFUSAL'):
        launch.native_boundary_configuration(tmp_path, guests, {}, label, operation)
    assert json.loads((tmp_path / ('native-' + label + '-boundaries.json')).read_bytes()) == observations


def test_actual_root_reader_uses_capsule_owner_without_relaxing_backend_custody(tmp_path):
    image = os.environ.get('FC_TEST_PUBLICATION_IMAGE')
    if not image:
        pytest.skip('Pinned isolated publication image required')
    launch.runtime.stage_capsule(tmp_path / 'source')
    program = r'''
import json,os,shutil,subprocess,sys
from pathlib import Path
def probe(source, expected_uid):
 code = "import json,sys;sys.path.insert(0,sys.argv[1]);from scripts import owner_week_issuance_runtime as runtime;from scripts import owner_week_production_backend as backend;\ntry: backend.source_manifest()\nexcept Exception as error: assert str(error)=='SOURCE_SNAPSHOT_FILE'\nelse: raise AssertionError('root bypassed source ownership')\ncapsule=json.load(open(sys.argv[1]+'/issuance-sources.json'));value=runtime.executor_source_manifest(capsule);assert 'owner_week_production_backend.py' in value;print(json.dumps(value))"
 result=subprocess.run([sys.executable,'-I','-B','-c',code,source],capture_output=True,timeout=30)
 assert result.returncode==0,result.stderr.decode()
 assert Path(source+'/scripts/owner_week_production_backend.py').stat().st_uid==expected_uid
 return json.loads(result.stdout)
mounted=probe('/source',int(sys.argv[1]))
shutil.copytree('/source','/tmp/guest-source')
for location in Path('/tmp/guest-source').rglob('*'):
 if location.is_file():os.chown(location,993,993)
guest=probe('/tmp/guest-source',993)
assert mounted==guest
code="import json,sys;sys.path.insert(0,'/tmp/guest-source');from scripts import owner_week_issuance_runtime as runtime;runtime.executor_source_manifest(json.load(open('/tmp/guest-source/issuance-sources.json')))"
rejected=subprocess.run([sys.executable,'-I','-B','-c',code],user=1001,group=1001,extra_groups=(),capture_output=True,timeout=15)
assert rejected.returncode!=0 and b'ISSUANCE_SOURCE_READER_IDENTITY' in rejected.stderr
print(json.dumps(dict(scope='ISOLATED_SOURCE_CUSTODY_ONLY',host_owner=int(sys.argv[1]),guest_owner=993,foreign_nonroot_rejected=True,production_authorization=False)))
'''
    command = ['docker', 'run', '--rm', '--network', 'none', '--read-only', '--tmpfs', '/tmp:rw,size=32m',
        '--cpus', '1', '--memory', '512m', '--pids-limit', '64', '-v', str(tmp_path / 'source') + ':/source:ro',
        '--entrypoint', '/usr/bin/python3.14', image, '-I', '-B', '-c', program, str(os.getuid())]
    result = subprocess.run(command, capture_output=True, timeout=90)
    assert result.returncode == 0, result.stderr.decode()
    assert json.loads(result.stdout)['foreign_nonroot_rejected'] is True


@pytest.mark.parametrize('failed_read', [False, True])
def test_snapshot_holds_inactive_units_during_dbus_read_and_releases_connection(monkeypatch, failed_read):
    held, calls = set(), []
    class ReadBus:
        def call(self, member, unit):
            calls.append((member, unit))
            assert member == 'RefUnit'
            held.add(unit)

        def close(self):
            calls.append(('closed', None))
            held.clear()
    monkeypatch.setattr(execution.references, 'Bus', ReadBus)
    monkeypatch.setattr(execution, 'boot', lambda: 'offline-boot')
    def show(arguments):
        assert arguments[:2] == ['systemctl', 'show']
        records = [dict(Id=name, LoadState='loaded', ActiveState='inactive', SubState='dead')
                   for name in execution.UNITS]
        return SimpleNamespace(stdout='\n\n'.join('\n'.join(key + '=' + value for key, value in record.items())
            for record in records).encode())
    def dbus(*arguments):
        assert held == set(execution.UNITS), 'INACTIVE_UNITS_UNLOADED_AFTER_SYSTEMCTL_SHOW'
        if failed_read:
            raise RuntimeError('INDEPENDENT_DBUS_READ_FAILED')
        return '/offline/unit' if arguments[0] == 'call' else 0
    monkeypatch.setattr(execution.sandbox, 'run', show)
    monkeypatch.setattr(execution, 'dbus', dbus)
    if failed_read:
        with pytest.raises(RuntimeError, match='INDEPENDENT_DBUS_READ_FAILED'):
            execution.unit_snapshot()
    else:
        snapshot = execution.unit_snapshot()
        assert all(record['ActiveState'] == 'inactive' for record in snapshot['units'].values())
    assert calls == [('RefUnit', name) for name in execution.UNITS] + [('closed', None)]
    assert not held


def monitor_boundaries(tmp_path, monkeypatch):
    monkeypatch.setattr(execution, 'TEST', tmp_path)
    monkeypatch.setattr(execution.runtime, 'ROOT', tmp_path)
    monkeypatch.setattr(execution.sandbox, 'guest_boundary', lambda: 'RU')
    monkeypatch.setattr(execution, 'marker', lambda: dict(operation='preview-sandbox-test'))
    monkeypatch.setattr(execution.references, 'request', lambda: {})
    monkeypatch.setattr(execution, 'process_sample', lambda: dict(schema='process-batch-v2', observations=[], events=[]))
    monkeypatch.setattr(execution.process_evidence, 'executable',
                        lambda path: dict(device=1, inode=2, size=3, sha256='e' * 64))
    class LocalCollector:
        def __init__(self, operation):
            self.ready = time.monotonic_ns()
            self.config = dict(scope='TEST_DOUBLE_NOT_KERNEL_EVIDENCE')

        def close(self):
            return dict(scope='TEST_DOUBLE_NOT_KERNEL_EVIDENCE')
    monkeypatch.setattr(execution.lifecycle_source, 'Collector', LocalCollector)
    monkeypatch.setattr(execution.lifecycle_source, 'executable_catalog', lambda paths: [])
    samples = []
    def snapshot():
        samples.append(time.monotonic_ns())
        return dict(monotonic_ns=samples[-1], units={'test': dict(ActiveState='inactive', sequence=len(samples))})
    monkeypatch.setattr(execution, 'unit_snapshot', snapshot)
    return samples


def test_real_monitor_worker_three_iterations(tmp_path, monkeypatch):
    samples = monitor_boundaries(tmp_path, monkeypatch)
    failures = []
    def run():
        try:
            execution.monitor('preview-sandbox-test')
        except BaseException as error:
            failures.append(error)
    worker = threading.Thread(target=run)
    worker.start()
    deadline = time.monotonic() + 3
    while len(samples) < 4 and worker.is_alive() and time.monotonic() < deadline:
        time.sleep(.025)
    ready = launch.issuance.read(tmp_path / 'issuance-monitor.ready.json')
    launch.sandbox.save(tmp_path / 'issuance-monitor.stop.json', ready['identity'])
    worker.join(3)
    assert not worker.is_alive() and not failures
    result = launch.issuance.read(tmp_path / 'issuance-monitor.result.json')
    assert result['status'] == 'PASS' and result['sample_count'] >= 4
    assert len(result['samples']) >= 4


def test_ready_collision_stops_real_worker(tmp_path, monkeypatch):
    monitor_boundaries(tmp_path, monkeypatch)
    path = tmp_path / 'issuance-monitor.ready.json'
    launch.sandbox.save(path, {'original': True})
    original = path.read_bytes()
    before = set(threading.enumerate())
    with pytest.raises(FileExistsError):
        execution.monitor('preview-sandbox-test')
    deadline = time.monotonic() + 2
    while set(threading.enumerate()) - before and time.monotonic() < deadline:
        time.sleep(.025)
    assert not set(threading.enumerate()) - before
    assert path.read_bytes() == original
    assert launch.issuance.read(tmp_path / 'issuance-monitor.result.json')['status'] == 'UNKNOWN'


@pytest.mark.parametrize('stage', ['close', 'pack'])
def test_lifecycle_failure_preserves_monitor_batches(tmp_path, monkeypatch, stage):
    monitor_boundaries(tmp_path, monkeypatch)
    retained = dict(pid=77, argv=['fixture'], starttime='12')
    monkeypatch.setattr(execution.process_evidence, 'retain_batch',
                        lambda processes, events, batch: processes.update({77: retained}))
    def failed(*arguments):
        raise ValueError('CONTROLLED_LIFECYCLE_FAILURE')
    if stage == 'close':
        monkeypatch.setattr(execution.lifecycle_source.Collector, 'close', failed)
    else:
        monkeypatch.setattr(execution.lifecycle_source, 'pack', failed)
    def sampled():
        ready = launch.issuance.read(tmp_path / 'issuance-monitor.ready.json')
        launch.sandbox.save(tmp_path / 'issuance-monitor.stop.json', ready['identity'])
        return dict(schema='process-batch-v2', observations=[], events=[])
    monkeypatch.setattr(execution, 'process_sample', sampled)
    execution.monitor('preview-sandbox-test')
    result = launch.issuance.read(tmp_path / 'issuance-monitor.result.json')
    assert result['status'] == 'UNKNOWN' and result['runtime_processes'] == [retained]
    assert result['process_journal']['sample_count'] == 1 and result['process_journal']['complete'] is False
    assert result['process_lifecycle']['schema'] == 'guest-lifecycle-error-v1'
    if stage == 'pack':
        assert launch.issuance.read(tmp_path / 'issuance-lifecycle.raw.json')['scope'] == 'TEST_DOUBLE_NOT_KERNEL_EVIDENCE'


def completion_fixture(tmp_path, monkeypatch, failed=False):
    report = composition(monkeypatch)
    report.pop('validator', None)
    report['status'] = 'SUBSTANTIVE_PASS'
    if failed:
        report['status'] = 'FAIL'
        report['first_failure'] = {'stage': 'SETUP_GUESTS', 'outcome': 'UNKNOWN', 'replay': 'FORBIDDEN'}
    launch.sandbox.save(tmp_path / 'result.json', report)
    original = (tmp_path / 'result.json').read_bytes()
    value = dict(report=report, producer_sha256=launch.issuance.core.digest(original), operation=report['sandbox_operation'])
    launch.sandbox.save(tmp_path / 'pre-cleanup-input.json', value)
    launch.sandbox.save(tmp_path / 'pre-cleanup-validation.json', dict(status='PASS', scope='PRE_CLEANUP_ONLY',
        operation=report['sandbox_operation'], report_sha256=launch.acceptance.report_digest(value),
        producer_sha256=value['producer_sha256'], replay='FORBIDDEN'))
    cleanup = report['cleanup']
    preserved = report['preservation']
    def external(command, **kwargs):
        assert command[-1] == '/work/validation-input.json'
        verdict = launch.validate_file(tmp_path / 'validation-input.json')
        return subprocess.CompletedProcess(command, 0, json.dumps(verdict).encode(), b'')
    monkeypatch.setattr(launch.sandbox, 'run', external)
    return report, original, cleanup, preserved


@pytest.mark.parametrize('failed,inside_code', [(False, 0), (True, 1), (False, 7)])
def test_producer_to_final_report_real_files(tmp_path, monkeypatch, failed, inside_code):
    report, original, cleanup, preserved = completion_fixture(tmp_path, monkeypatch, failed)
    code = launch.complete_host(tmp_path, inside_code, report['sandbox_operation'], preserved, cleanup,
                                ['validator', '/work/validation-input.json'])
    assert code == (1 if failed or inside_code else 0)
    assert (tmp_path / 'result.json').read_bytes() == original
    final = launch.issuance.read(tmp_path / 'host-report.json')
    checked = launch.issuance.read(tmp_path / 'validation-input.json')
    assert {name: value for name, value in final.items() if name != 'validator'} == checked
    assert launch.issuance.read(tmp_path / 'acceptance.json')['launcher_exit_code'] == code
    if failed:
        assert final['first_failure'] == report['first_failure']


def test_hypothetical_exit_zero_verdict_cannot_hide_actual_exit(tmp_path, monkeypatch):
    report, original, cleanup, preserved = completion_fixture(tmp_path, monkeypatch)
    def external(command, **kwargs):
        value = launch.issuance.read(tmp_path / 'validation-input.json')
        verdict = dict(status='PASS', scope='COMPLETE_THREE_VM', inside_exit_code=0,
            classification=dict(launcher_exit_code=0, overall_acceptance='PASS', reason='PASS'),
            report_sha256=launch.acceptance.report_digest(value), gates=dict.fromkeys(launch.acceptance.GATES, 'PASS'))
        return subprocess.CompletedProcess(command, 0, json.dumps(verdict).encode(), b'')
    monkeypatch.setattr(launch.sandbox, 'run', external)
    assert launch.complete_host(tmp_path, 9, report['sandbox_operation'], preserved, cleanup,
                                ['validator', '/work/validation-input.json']) == 1
    assert (tmp_path / 'result.json').read_bytes() == original


@pytest.mark.parametrize('failure', ['missing', 'timeout', 'nonzero', 'malformed', 'digest', 'collision', 'mutated', 'status-mutated'])
def test_finalization_fail_closed_real_receipts(tmp_path, monkeypatch, failure):
    report, original, cleanup, preserved = completion_fixture(tmp_path, monkeypatch)
    if failure == 'missing':
        (tmp_path / 'result.json').unlink()
    if failure == 'collision':
        launch.sandbox.save(tmp_path / 'host-report.json', {'previous': 'UNKNOWN'})
        final_original = (tmp_path / 'host-report.json').read_bytes()
    def external(command, **kwargs):
        if failure == 'timeout':
            raise subprocess.TimeoutExpired(command, 20)
        if failure == 'nonzero':
            return subprocess.CompletedProcess(command, 5, b'', b'failure')
        if failure == 'malformed':
            return subprocess.CompletedProcess(command, 0, b'not-json', b'')
        value = launch.issuance.read(tmp_path / 'validation-input.json')
        verdict = dict(status='PASS', scope='COMPLETE_THREE_VM', gates={name: 'PASS' for name in launch.acceptance.GATES},
                       report_sha256=launch.acceptance.report_digest(value))
        if failure == 'digest':
            verdict['report_sha256'] = '0' * 64
        if failure == 'mutated':
            value['cleanup']['authority_removed'] = False
            (tmp_path / 'validation-input.json').write_text(json.dumps(value))
        if failure == 'status-mutated':
            value['status'] = 'UNKNOWN'
            (tmp_path / 'validation-input.json').write_text(json.dumps(value))
        return subprocess.CompletedProcess(command, 0, json.dumps(verdict).encode(), b'')
    monkeypatch.setattr(launch.sandbox, 'run', external)
    assert launch.complete_host(tmp_path, 0, report['sandbox_operation'], preserved, cleanup,
                                ['validator', '/work/validation-input.json']) == 1
    if failure != 'missing':
        assert (tmp_path / 'result.json').read_bytes() == original
    if failure == 'collision':
        assert (tmp_path / 'host-report.json').read_bytes() == final_original
    else:
        final = launch.issuance.read(tmp_path / 'host-report.json')
        if failure == 'missing':
            assert final['first_failure']['outcome'] == 'UNKNOWN'
    assert launch.issuance.read(tmp_path / 'acceptance.json')['launcher_exit_code'] == 1


@pytest.mark.parametrize('state', ['success', 'failure', 'missing', 'inside-nonzero', 'post-audit'])
def test_actual_host_filesystem_completion(tmp_path, monkeypatch, state):
    implementation = launch
    revision = os.environ.get('FC_ISSUANCE_REGRESSION_REVISION')
    if revision:
        source = tmp_path / 'original-launch.py'
        source.write_bytes(subprocess.check_output(['git', 'show', revision + ':scripts/owner_week_issuance_launch.py']))
        spec = importlib.util.spec_from_file_location('original_launch', source)
        implementation = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(implementation)
    root = tmp_path / 'run'
    root.mkdir()
    report = composition(monkeypatch)
    report['status'] = 'SUBSTANTIVE_PASS' if state != 'failure' else 'FAIL'
    substantive = copy.deepcopy(report)
    for key in ('cleanup_stop', 'journal_final_confirmation', 'flush', 'cleanup', 'process_cleanup'):
        substantive.pop(key, None)
    expected = launch.acceptance.report_digest(substantive)
    report['substantive_validation'] = dict(status='PASS', scope='SUBSTANTIVE_ONLY', report_sha256=expected,
        gates=launch.validator.validate_substantive(substantive))
    if state == 'failure':
        report['first_failure'] = dict(stage='SETUP', outcome='UNKNOWN', replay='FORBIDDEN')
    launch.runtime.stage_capsule(root / 'source')
    def save(name, value):
        launch.sandbox.save(root / name, value)
    save('substantive.json', substantive)
    save('substantive-ready.json', dict(report_sha256=expected))
    save('substantive-validation.json', report['substantive_validation'])
    save('final-images.json', dict(final_role_images='PASS', physical_attempts=0))
    save('fresh-initial.json', dict(nodes={'test': dict(leaf_expires_at=time.time() + 2500, crl_expires_at=time.time() + 2500)}))
    save('issuance-mode.json', dict(operation=report['sandbox_operation']))
    for role in launch.issuance.ROLES:
        (root / (role + '.img')).write_bytes(b'offline-not-an-image')
        (root / (role + '.img')).chmod(0o600)
    save('image-seals.json', {role: launch.sha(root / (role + '.img')) for role in launch.issuance.ROLES})
    (root / 'boot').mkdir()
    for filename in ('vmlinuz-test', 'initrd-test'):
        (root / 'boot' / filename).write_bytes(b'offline-not-a-kernel')
    save('boot-assets.json', {path.name: launch.sha(path) for path in (root / 'boot').iterdir()})
    def preserve(*args):
        if state == 'post-audit' and len(args) == 3:
            raise TimeoutError('TEST_POST_AUDIT')
        return dict(digest='b' * 64, retained_failure_images=3)
    monkeypatch.setattr(implementation, 'preservation', preserve)
    monkeypatch.setattr(launch.sandbox, 'resource_admission', lambda *args: {})
    monkeypatch.setattr(launch.sandbox, 'image_preflight', lambda *args: {})
    captured = []
    producer = []
    class Process:
        def __init__(self, command, **kwargs):
            captured.append(command)
            save('boot.intent.json', dict(operation=report['sandbox_operation'], replay='FORBIDDEN'))
            if state != 'missing':
                save('result.json', report)
                producer.append((root / 'result.json').read_bytes())
            self.returncode = 0 if state in ('success', 'missing', 'post-audit') else 7
        def poll(self):
            return self.returncode
    def external(command, **kwargs):
        if '--validate' in command:
            path = root / Path(command[command.index('--validate') + 1]).name
            try:
                verdict = launch.validate_file(path, pre_cleanup='--pre-cleanup' in command)
                return subprocess.CompletedProcess(command, 0, json.dumps(verdict).encode(), b'')
            except Exception as error:
                return subprocess.CompletedProcess(command, 1, b'', str(error).encode())
        raw = b'image' if command[:3] == ['docker', 'image', 'inspect'] else b''
        if command[:2] == ['git', 'rev-parse']:
            raw = b'75a744ee57401b1e8112231a6b6dabfa001e0e38'
        return subprocess.CompletedProcess(command, 0, raw, b'')
    monkeypatch.setattr(implementation.subprocess, 'Popen', Process)
    monkeypatch.setattr(launch.sandbox, 'run', external)
    args = SimpleNamespace(host=str(root), package=str(tmp_path), dependencies=str(tmp_path),
                           trust='not-read', tools='not-read', historical_list=[])
    try:
        assert implementation.host(args) == (0 if state == 'success' else 1)
        assert all((root / (role + '.img')).exists() is (state != 'success') for role in launch.issuance.ROLES)
        final = launch.issuance.read(root / 'host-report.json')
        assert final['inside_exit_code'] == (0 if state in ('success', 'missing', 'post-audit') else 7)
        if state == 'post-audit':
            assert final['preservation']['unchanged'] is False
            assert final['cleanup']['unknown_images_retained'] is True
            assert (root / 'post-audit-failure.json').exists()
        if state == 'failure':
            assert final['first_failure'] == report['first_failure']
        with pytest.raises(Exception, match='ISSUANCE_NEW_LAUNCH_ONLY'):
            implementation.host(args)
        assert len(captured) == 1
    finally:
        if producer:
            assert (root / 'result.json').read_bytes() == producer[0]
