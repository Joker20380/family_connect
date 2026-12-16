"""Offline host integration with real hashes, subprocess deadlines and create-only receipts."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from scripts import owner_week_preservation_audit as audit
from scripts import owner_week_issuance_launch as launch
from test_owner_week_issuance_launch import composition


def files(root):
    entries = []
    for name in ('regular', 'sparse'):
        path = root / name
        with path.open('wb') as stream:
            stream.write(b'bounded audit')
            if name == 'sparse':
                stream.seek(9 * 1024 * 1024)
            stream.write(b'end')
        entries.append(dict(path=str(path), category='retained',
                            expected=dict(sha256=subprocess.check_output(['sha256sum', str(path)]).decode().split()[0])))
    return entries


def test_real_sparse_and_regular(tmp_path):
    entries = files(tmp_path)
    events = []
    result = audit.scan(entries, 3, events.append)
    assert result['status'] == 'PASS'
    for entry, observed in zip(entries, result['completed']):
        assert observed['sha256'] == entry['expected']['sha256']
        assert observed['bytes_read'] == Path(entry['path']).stat().st_size
        assert observed['before'] == observed['after']
    assert result['completed'][1]['allocated_bytes'] < result['completed'][1]['logical_bytes']
    assert all('sha256' not in event['file'] for event in events if event['event'] == 'progress')


@pytest.mark.parametrize('defect', [None, 'chunk', 'full-digest', 'length', 'deadline'])
def test_retained_cas_decodes_and_hashes_full_stream_without_restore(tmp_path, defect):
    original = b'private retained bytes' * 1024
    checksum = hashlib.sha256(original).hexdigest()
    chunk = tmp_path/(checksum+'.zst')
    chunk.write_bytes(subprocess.check_output(['zstd', '-q', '-c'], input=original))
    expected = hashlib.sha256(original+original).hexdigest()
    if defect == 'chunk':
        chunk.write_bytes(subprocess.check_output(['zstd', '-q', '-c'], input=b'corrupt'))
    if defect == 'full-digest': expected = '0'*64
    size = len(original)*2+(1 if defect == 'length' else 0)
    manifest = tmp_path/'manifest.json'
    manifest.write_text(json.dumps(dict(decoded_sha256=expected, decoded_bytes=size, chunks=[checksum]*2)))
    entry = dict(path=str(manifest), category='retained_cas', cas_store=str(tmp_path),
        expected=dict(sha256=expected, decoded_bytes=size))
    before = sorted(path.name for path in tmp_path.iterdir())
    result = audit.scan([entry], 0 if defect == 'deadline' else 3, lambda event: None)
    assert result['status'] == ('PASS' if defect is None else 'FAIL')
    assert sorted(path.name for path in tmp_path.iterdir()) == before
    if defect is None:
        assert result['completed'][0]['sha256'] == expected
        assert result['completed'][0]['bytes_read'] == len(original)*2


@pytest.mark.parametrize('defect', [None, 'pointer', 'manifest', 'store', 'original', 'length', 'chunk', 'missing', 'changed'])
def test_historical_cas_representation_preserves_manifest_and_every_chunk(tmp_path, monkeypatch, defect):
    monkeypatch.setattr(audit, 'BASE', tmp_path)
    original = tmp_path / 'case/RU.img'
    original.parent.mkdir()
    store = tmp_path / 'physical-successor-20261210/retained-image-chunks-v1'
    store.mkdir(parents=True)
    checksum = '1' * 64
    chunk = store / (checksum + '.zst')
    chunk.write_bytes(b'opaque historical representation, not a decoded-content qualification')
    manifest_path = store.parent / 'RU.img.cas.json'
    manifest = dict(schema='fc-private-retained-disk-cas-v1', store=str(store), original_archive=str(original),
        decoded_bytes=2147483648, decoded_sha256='2' * 64, chunks=[checksum] * 512)
    if defect == 'store': manifest['store'] += '-foreign'
    elif defect == 'original': manifest['original_archive'] += '-foreign'
    elif defect == 'length': manifest['decoded_bytes'] -= 1
    elif defect == 'chunk': manifest['chunks'][0] = '../foreign'
    raw = json.dumps(manifest).encode()
    manifest_path.write_bytes(raw)
    pointer = original.with_name('RU.storage-cleanup-evening.cas.json')
    pointer.write_text(json.dumps(dict(manifest=str(manifest_path), manifest_sha256=hashlib.sha256(raw).hexdigest())))
    if defect == 'pointer': pointer.unlink()
    elif defect == 'manifest': manifest_path.write_bytes(raw + b' ')
    if defect in ('pointer', 'manifest', 'store', 'original', 'length', 'chunk'):
        with pytest.raises((OSError, ValueError)):
            launch.historical_image_entries('/e/case/RU.img')
        return
    entries = launch.historical_image_entries('/e/case/RU.img')
    assert len(entries) == 3
    for entry in entries:
        entry['path'] = str(tmp_path / Path(entry['path']).relative_to('/e'))
    before = audit.scan(entries, 3, lambda event: None)
    assert before['status'] == 'PASS'
    if defect == 'missing': chunk.unlink()
    elif defect == 'changed': chunk.write_bytes(b'changed')
    after = audit.scan(entries, 3, lambda event: None)
    if defect == 'missing': assert after['status'] == 'FAIL'
    elif defect == 'changed': assert before['completed'][-1]['after'] != after['completed'][-1]['after']
    else: assert before['completed'][-1]['after'] == after['completed'][-1]['after']


@pytest.mark.parametrize('fault', ['mid-file', 'between-files', 'mutation', 'disappearance', 'unlinked-reader'])
def test_real_reader_failure(tmp_path, fault):
    entries = files(tmp_path)
    original = [Path(entry['path']).read_bytes() for entry in entries]
    def emit(event):
        if fault == 'mid-file' and event['event'] == 'progress':
            time.sleep(.025)
        if fault == 'between-files' and event['event'] == 'complete':
            time.sleep(.025)
        if fault == 'mutation' and event['event'] == 'progress':
            with Path(event['file']['path']).open('r+b') as stream:
                stream.write(b'changed')
        if fault == 'disappearance' and event['event'] == 'complete':
            Path(entries[1]['path']).unlink()
        if fault == 'unlinked-reader' and event['event'] == 'progress':
            Path(event['file']['path']).unlink()
    result = audit.scan(entries, .02 if fault in ('mid-file', 'between-files') else 2, emit)
    assert result['status'] == 'FAIL'
    if fault in ('mid-file', 'mutation'):
        assert not result['completed'] and 'sha256' not in result['progress']
    if fault in ('mid-file', 'between-files'):
        assert [Path(entry['path']).read_bytes() for entry in entries] == original


def local_helper(monkeypatch, mode='normal', cleanup_unknown=False):
    real_popen = subprocess.Popen
    real_run = subprocess.run
    processes = []
    commands = []
    def popen(command, **kwargs):
        commands.append(command)
        assert '--network' in command and '--read-only' in command and '--device' not in command and '-B' in command and '-i' in command
        program = ('import json,sys,time; from scripts import owner_week_preservation_audit as audit; '
                   'request=json.load(sys.stdin); '
                   'emit=lambda event: (print(json.dumps(event),flush=True),time.sleep(2) if event["event"]=="progress" else None); '
                   'audit.scan(request["entries"],request["budget"],emit)')
        actual = [sys.executable, '-B', str(Path(audit.__file__).resolve())]
        if mode == 'timeout':
            actual = [sys.executable, '-B', '-c', program]
        if mode == 'malformed':
            actual = [sys.executable, '-B', '-c',
                'import sys,json; sys.stdin.read(); print(json.dumps(dict(event="progress",file=dict(bytes_read=5,started=0)))); print("not-json")']
        child = real_popen(actual, **kwargs)
        processes.append(child)
        return child
    def run(command, **kwargs):
        if command[0] == 'docker':
            for child in processes:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=2)
            return subprocess.CompletedProcess(command, 0, b'owned-helper' if cleanup_unknown and command[1] == 'ps' else b'', b'')
        return real_run(command, **kwargs)
    monkeypatch.setattr(audit.subprocess, 'Popen', popen)
    monkeypatch.setattr(audit.subprocess, 'run', run)
    monkeypatch.setattr(audit, 'HARD_GRACE_SECONDS', .1)
    return processes, commands


@pytest.mark.parametrize('mode', ['normal', 'timeout', 'malformed', 'cleanup-unknown', 'collision', 'intent-collision'])
def test_actual_subprocess_and_receipts(tmp_path, monkeypatch, mode):
    entries = files(tmp_path)
    processes, commands = local_helper(monkeypatch, mode, mode == 'cleanup-unknown')
    saved = None
    if mode == 'intent-collision':
        launch.sandbox.save(tmp_path / 'audit-test.intent.json', dict(first='immutable'))
        original = (tmp_path / 'audit-test.intent.json').read_bytes()
        with pytest.raises(FileExistsError):
            audit.execute(tmp_path, 'test', 'sha256:pinned', entries, budget=1)
        assert not processes and (tmp_path / 'audit-test.intent.json').read_bytes() == original
        return
    if mode == 'collision':
        launch.sandbox.save(tmp_path / 'audit-test.receipt.json', dict(first='immutable'))
        saved = (tmp_path / 'audit-test.receipt.json').read_bytes()
    if mode == 'normal':
        assert audit.execute(tmp_path, 'test', 'sha256:pinned', entries, budget=1)['status'] == 'PASS'
    else:
        with pytest.raises(Exception):
            audit.execute(tmp_path, 'test', 'sha256:pinned', entries, budget=.1 if mode == 'timeout' else 1)
    assert processes and all(process.poll() is not None for process in processes)
    assert len(commands) == 1
    if saved:
        assert (tmp_path / 'audit-test.receipt.json').read_bytes() == saved
    else:
        result = launch.issuance.read(tmp_path / 'audit-test.receipt.json')
        assert result['status'] == ('PASS' if mode == 'normal' else 'FAIL')
        if mode == 'malformed':
            assert result['progress']['bytes_read'] == 5
        if mode == 'timeout':
            assert 'TimeoutExpired' in result['reason'] and result['progress']['bytes_read'] > 0
            assert 'sha256' not in result['progress']
    for entry in entries:
        assert hashlib.sha256(Path(entry['path']).read_bytes()).hexdigest() == entry['expected']['sha256']


def host_root(tmp_path, monkeypatch):
    launch.runtime.stage_capsule(tmp_path / 'source')
    for name, value in {'issuance-mode.json': dict(operation='preview-sandbox-host-test'),
                        'final-images.json': dict(final_role_images='PASS', physical_attempts=0),
                        'fresh-initial.json': dict(nodes={'test': dict(leaf_expires_at=time.time()+1800, crl_expires_at=time.time()+1800)})}.items():
        launch.sandbox.save(tmp_path / name, value)
    for role in launch.issuance.ROLES:
        (tmp_path / (role+'.img')).write_bytes(b'test-only')
    launch.sandbox.save(tmp_path / 'image-seals.json', {role: launch.sha(tmp_path/(role+'.img')) for role in launch.issuance.ROLES})
    (tmp_path / 'boot').mkdir()
    for name in ('kernel', 'initrd'):
        (tmp_path / 'boot' / name).write_bytes(b'test-only')
    launch.sandbox.save(tmp_path / 'boot-assets.json', {name:launch.sha(tmp_path/'boot'/name) for name in ('kernel','initrd')})
    monkeypatch.setattr(launch.sandbox, 'resource_admission', lambda root: {})
    monkeypatch.setattr(launch.sandbox, 'image_preflight', lambda *args: {})
    monkeypatch.setattr(launch.sandbox, 'run', lambda command, **kwargs: subprocess.CompletedProcess(command, 0,
        b'sha256:pinned' if command[:3] == ['docker','image','inspect'] else b'checkpoint' if command[:2] == ['git','rev-parse'] else b'', b''))
    return SimpleNamespace(host=str(tmp_path), package=str(tmp_path), dependencies=str(tmp_path))


@pytest.mark.parametrize('fault', ['timeout', 'stale'])
def test_host_refusal_no_vm_and_no_replay(tmp_path, monkeypatch, fault):
    args = host_root(tmp_path, monkeypatch)
    entries = files(tmp_path)
    processes, commands = local_helper(monkeypatch, 'timeout' if fault == 'timeout' else 'normal')
    def preserve(*args):
        result = audit.execute(tmp_path, 'before', 'sha256:pinned', entries, budget=.1 if fault == 'timeout' else 1)
        if fault == 'stale':
            monkeypatch.setattr(launch.time, 'time', lambda: real_now + 1000)
        return dict(pins=42, historical_images=19, retained_failure_images=3,
                    digest=hashlib.sha256(json.dumps(result['completed']).encode()).hexdigest())
    real_now = time.time()
    monkeypatch.setattr(launch, 'preservation', preserve)
    assert launch.host(args) == 1
    receipt = tmp_path / 'host-admission.json'
    original = receipt.read_bytes()
    value = json.loads(original)
    assert value['physical_attempts'] == 0 and value['host_invocations'] == 1
    assert value['actual_scheduled_issuance'] == 'NOT_RUN' and value['exit'] == 1
    assert value['stage'] == ('PRESERVATION' if fault == 'timeout' else 'FINAL_FRESHNESS')
    assert not any((tmp_path/name).exists() for name in ('launch.intent.json','run.intent.json','boot.intent.json','result.json'))
    with pytest.raises(ValueError, match='ISSUANCE_NEW_LAUNCH_ONLY'):
        launch.host(args)
    assert receipt.read_bytes() == original and len(commands) == 1
    assert all(process.poll() is not None for process in processes)


def test_post_audit_failure_preserves_first_failure(tmp_path, monkeypatch):
    report = composition(monkeypatch)
    report.update(status='FAIL', first_failure=dict(stage='ORIGINAL', outcome='UNKNOWN', replay='FORBIDDEN'))
    launch.sandbox.save(tmp_path/'result.json', report)
    original = (tmp_path/'result.json').read_bytes()
    entries = files(tmp_path)
    local_helper(monkeypatch, 'timeout')
    monkeypatch.setattr(launch, 'preservation', lambda *args: audit.execute(tmp_path, 'after', 'sha256:pinned', entries, budget=.1))
    result = launch.post_preservation(SimpleNamespace(host=str(tmp_path)), 'sha256:pinned', dict(digest='initial'))
    assert result['unchanged'] is False and result['after_sha256'] is None
    assert (tmp_path/'post-audit-failure.json').exists()
    assert launch.complete_host(tmp_path, 7, report['sandbox_operation'], result, {}, ['false']) == 1
    assert (tmp_path/'result.json').read_bytes() == original
    assert launch.issuance.read(tmp_path/'host-report.json')['first_failure'] == report['first_failure']


@pytest.mark.parametrize('count', [None, 0, 2, 4])
def test_validator_requires_retained_three(monkeypatch, count):
    report = composition(monkeypatch)
    if count is None:
        del report['preservation']['retained_failure_images']
    else:
        report['preservation']['retained_failure_images'] = count
    with pytest.raises(ValueError, match='PREDECESSOR_NOT_PRESERVED'):
        launch.validator.validate_substantive(report)
