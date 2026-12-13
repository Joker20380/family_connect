import json
import os
from pathlib import Path
import subprocess
import sys
import threading

import pytest

from scripts import owner_week_combined_runtime as runtime
from scripts import owner_week_service_sandbox as sandbox


@pytest.mark.parametrize('kind', ['ready', 'permit', 'result'])
def test_reader_sees_only_complete_publication(tmp_path, monkeypatch, kind):
    target = tmp_path / (kind + '.json')
    opened, release = threading.Event(), threading.Event()
    original = os.fdopen
    errors = []

    class PausedWriter:
        def __init__(self, descriptor, mode):
            self.output = original(descriptor, mode)

        def __enter__(self):
            return self

        def __exit__(self, *arguments):
            return self.output.__exit__(*arguments)

        def write(self, raw):
            opened.set()
            if not release.wait(5):
                raise TimeoutError('test writer was not released')
            return self.output.write(raw)

        def flush(self):
            return self.output.flush()

        def fileno(self):
            return self.output.fileno()

    monkeypatch.setattr(sandbox.os, 'fdopen', PausedWriter)

    def publish():
        try:
            sandbox.save(target, dict(kind=kind, status='PASS'))
        except Exception as error:
            errors.append(error)

    writer = threading.Thread(target=publish)
    writer.start()
    try:
        assert opened.wait(5)
        assert not target.exists(), 'reader can observe an incomplete final file'
    finally:
        release.set()
        writer.join(5)
    assert not writer.is_alive() and not errors
    assert runtime.wait_file(target) == dict(kind=kind, status='PASS')
    assert target.stat().st_mode & 0o777 == 0o600
    assert sorted(path.name for path in tmp_path.iterdir()) == [target.name]


@pytest.mark.parametrize('failure', ['write', 'file_fsync', 'link'])
def test_failed_publication_leaves_no_receipt_or_temporary(tmp_path, monkeypatch, failure):
    target = tmp_path / 'result.json'
    original = os.fdopen

    def refuse(*arguments, **keywords):
        raise OSError('injected publication failure')

    if failure == 'write':
        class FailedWriter:
            def __init__(self, descriptor, mode):
                self.output = original(descriptor, mode)

            def __enter__(self):
                return self

            def __exit__(self, *arguments):
                return self.output.__exit__(*arguments)

            write = refuse

        monkeypatch.setattr(sandbox.os, 'fdopen', FailedWriter)
    else:
        monkeypatch.setattr(sandbox.os, 'fsync' if failure == 'file_fsync' else 'link', refuse)
    with pytest.raises(OSError, match='injected publication failure'):
        sandbox.save(target, dict(status='PASS'))
    assert list(tmp_path.iterdir()) == []


def test_duplicate_publication_preserves_immutable_receipt(tmp_path):
    target = tmp_path / 'result.json'
    sandbox.save(target, dict(status='UNKNOWN'))
    original = target.read_bytes(), target.stat().st_ino
    with pytest.raises(FileExistsError):
        sandbox.save(target, dict(status='PASS'))
    assert (target.read_bytes(), target.stat().st_ino) == original
    assert list(tmp_path.iterdir()) == [target]


def test_concurrent_publication_has_one_winner(tmp_path):
    target = tmp_path / 'result.json'
    start = threading.Barrier(2)
    results = []

    def publish(attempt):
        start.wait(timeout=5)
        try:
            sandbox.save(target, dict(attempt=attempt))
            results.append(('published', attempt))
        except FileExistsError:
            results.append(('refused', attempt))

    workers = [threading.Thread(target=publish, args=(attempt,)) for attempt in (1, 2)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(5)
    assert all(not worker.is_alive() for worker in workers)
    assert sorted(status for status, attempt in results) == ['published', 'refused']
    assert json.loads(target.read_bytes())['attempt'] == next(attempt for status, attempt in results if status == 'published')
    assert list(tmp_path.iterdir()) == [target]


def test_file_fsync_precedes_link_and_directory_fsync_follows_cleanup(tmp_path, monkeypatch):
    target = tmp_path / 'ready.json'
    original_sync, original_link = os.fsync, os.link
    events = []

    def sync(descriptor):
        events.append('directory' if os.path.isdir('/proc/self/fd/' + str(descriptor)) else 'file')
        if events[-1] == 'directory':
            assert list(tmp_path.iterdir()) == [target]
        return original_sync(descriptor)

    def link(source, destination):
        events.append('publish')
        return original_link(source, destination)

    monkeypatch.setattr(sandbox.os, 'fsync', sync)
    monkeypatch.setattr(sandbox.os, 'link', link)
    sandbox.save(target, dict(status='PASS'))
    assert events == ['file', 'publish', 'directory']


def test_directory_fsync_failure_keeps_complete_immutable_evidence(tmp_path, monkeypatch):
    target = tmp_path / 'result.json'
    original = os.fsync

    def sync(descriptor):
        if os.path.isdir('/proc/self/fd/' + str(descriptor)):
            raise OSError('directory fsync failed')
        return original(descriptor)

    monkeypatch.setattr(sandbox.os, 'fsync', sync)
    with pytest.raises(OSError, match='directory fsync failed'):
        sandbox.save(target, dict(status='UNKNOWN'))
    assert json.loads(target.read_bytes()) == dict(status='UNKNOWN')
    with pytest.raises(FileExistsError):
        sandbox.save(target, dict(status='PASS'))
    assert list(tmp_path.iterdir()) == [target]


def test_load_permit_has_final_mode_before_atomic_publish(tmp_path, monkeypatch):
    target = tmp_path / 'permit.json'
    original = os.link
    observations = []

    def publish(source, destination):
        observations.append((Path(source).stat().st_mode & 0o777, json.loads(Path(source).read_bytes())))
        assert Path(source).parent == target.parent
        assert not target.exists()
        return original(source, destination)

    monkeypatch.setattr(sandbox.os, 'link', publish)
    sandbox.save(target, dict(consumer='load'), mode=0o644)
    assert observations == [(0o644, dict(consumer='load'))]
    assert target.stat().st_mode & 0o777 == 0o644


def test_real_load_uid994_can_read_only_public_permit(tmp_path):
    image = os.environ.get('FC_TEST_PUBLICATION_IMAGE')
    if not image:
        pytest.skip('explicit pinned networkless runtime required')
    tmp_path.chmod(0o755)
    program = """
import json, os, sys
from pathlib import Path
sys.path.insert(0, '/src')
from scripts import owner_week_service_sandbox as sandbox
assert os.getuid() == 0
sandbox.save('/proof/permit.json', dict(consumer='load'), mode=0o644)
sandbox.save('/proof/private.json', dict(status='UNKNOWN'))
assert Path('/proof/permit.json').stat().st_uid == 0
os.setgroups([])
os.setgid(982)
os.setuid(994)
assert os.getuid() == 994 and os.getgid() == 982
assert json.load(open('/proof/permit.json')) == {'consumer':'load'}
try:
    open('/proof/private.json').read()
except PermissionError:
    pass
else:
    raise AssertionError('private receipt readable by LOAD')
"""
    subprocess.run(['docker', 'run', '--rm', '--network', 'none', '--user', '0:0',
        '--read-only', '-v', str(tmp_path) + ':/proof', '-v', str(sandbox.SOURCE) + ':/src:ro',
        '--entrypoint', 'python3', image,
        '-I', '-c', program], check=True, capture_output=True, timeout=30)


@pytest.mark.parametrize('negative', [True, False])
def test_real_path_entrypoint_refusal_identity_and_no_replay(tmp_path, negative):
    program = r'''
import argparse, inspect, json, runpy, sys
from pathlib import Path
class Finished(Exception): pass
def arguments(parser):
    entry = inspect.currentframe().f_back.f_globals
    from scripts import owner_week_combined_runtime as runtime
    class Channel:
        def settimeout(self, value): pass
        def sendall(self, value): self.request = json.loads(value)
        def recv(self, size):
            if not NEGATIVE:
                raise TimeoutError('lost ACK after dispatch')
            return json.dumps(dict(request_id=self.request['request_id'], action=self.request['action'],
                ok=False, error='CONTROLLED_REFUSAL')).encode() + b'\n'
    guest = object.__new__(entry['Guest'])
    guest.channel = Channel()
    rpc = runtime.Rpc(Path(sys.argv[1]))
    try: rpc.call(guest, 'combined-dispatch', generation='old', consumer='load', node='nl1')
    except Exception: pass
    try: rpc.call(guest, 'combined-dispatch', generation='old', consumer='load', node='nl1')
    except ValueError as error: assert str(error) == 'COMBINED_HOST_NO_REPLAY'
    else: raise AssertionError('replayed')
    print(json.dumps(dict(same_class=entry['GuestRefusal'] is runtime.sandbox.GuestRefusal,
        receipt=next(iter(rpc.attempts.values())))))
    raise Finished()
argparse.ArgumentParser.parse_args = arguments
try: runpy.run_path(SOURCE, run_name='__main__')
except Finished: pass
'''
    program = 'NEGATIVE=' + repr(negative) + '\nSOURCE=' + repr(str(Path(sandbox.__file__))) + '\n' + program
    result = subprocess.run([sys.executable, '-c', program, str(tmp_path)], capture_output=True,
        text=True, timeout=10, check=True)
    value = json.loads(result.stdout)
    assert value['same_class']
    assert value['receipt']['dispatched']
    assert value['receipt']['acknowledged'] is negative
    assert value['receipt']['outcome'] == ('REFUSED' if negative else 'UNKNOWN')
