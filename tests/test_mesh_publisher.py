import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import pytest

from scripts import mesh_normal_target as target


SECRET = 'SYNTHETIC_SECRET_MUST_NOT_LEAK'
SOURCE = Path(__file__).resolve().parents[1]/'deploy/friends/mesh-successor/publisher.py'


@pytest.fixture
def publisher():
    previous_umask = os.umask(0o077)
    os.umask(previous_umask)
    specification = importlib.util.spec_from_file_location('tested_publisher', SOURCE)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    try:
        yield module
    finally:
        os.umask(previous_umask)


@pytest.fixture
def cycle(tmp_path):
    if os.geteuid() != 0:
        pytest.skip('real root-owned command receipt reads')
    root = tmp_path/'root'
    folder = root/'records/publications/chat/cycle'
    folder.mkdir(parents=True, mode=0o700)
    (root/'config').mkdir()
    target.save(root/'config/publishers.json', {})
    now = time.time()
    target.save(folder/'intent.json', dict(role='chat', effect_id='test-effect', transfer_operation='test-operation',
        created_at=now, expires_at=now+60))
    return root, folder


def diagnostics(folder):
    values = [json.loads(path.read_bytes()) for path in folder.glob('command-*.diagnostic.json')]
    allowed = {'schema', 'sequence', 'utc', 'stage', 'exception_category', 'monotonic_elapsed',
               'effective_timeout', 'budget_remaining', 'returncode', 'completion'}
    for value in values:
        assert set(value) <= allowed and SECRET not in json.dumps(value)
        assert value['schema'] == 'fc-mesh-command-diagnostic-v1'
        assert value['monotonic_elapsed'] >= 0 and value['utc'].endswith('+00:00')
    return sorted(values, key=lambda value: value['sequence'])


@pytest.mark.parametrize('fault,stage,dispatches', [
    ('request', 'request_persistence', 1), ('intent', 'intent_persistence', 1),
    ('spawn', 'subprocess_invocation', 2), ('timeout', 'subprocess_timeout', 2),
    ('checked_nonzero', 'subprocess_failure', 2), ('read', 'response_read', 2),
    ('response', 'response_persistence', 2), ('result', 'result_persistence', 2),
])
def test_attempt_indexes_survive_failures_without_replay(publisher, cycle, monkeypatch, fault, stage, dispatches):
    root, folder = cycle
    budget = target.Budget(time.time()+10)
    payload, response = SECRET.encode(), b'private response '+SECRET.encode()
    calls = []
    first = True
    original_error = (subprocess.TimeoutExpired([SECRET], 20, output=payload, stderr=payload) if fault == 'timeout'
        else subprocess.CalledProcessError(255, [SECRET], output=payload, stderr=payload) if fault == 'checked_nonzero'
        else OSError(SECRET))
    write, save = target.write_bytes, target.save
    def write_fault(path, raw, *args, **kwargs):
        if first and path.name == 'command-0.'+fault:
            raise original_error
        return write(path, raw, *args, **kwargs)
    def save_fault(path, value):
        if first and path.name == 'command-0.'+fault+'.json':
            raise original_error
        return save(path, value)
    def native(arguments, **options):
        index = 0 if first else 1
        assert (folder/('command-'+str(index)+'.request')).read_bytes() == payload
        assert json.loads((folder/('command-'+str(index)+'.intent.json')).read_bytes())['expires_at'] == budget.expires_at
        calls.append(options['timeout'])
        if first:
            budget.monotonic_end -= 1
            if fault in ('timeout', 'spawn', 'checked_nonzero'):
                raise original_error
        if options['stdout'] != subprocess.PIPE:
            options['stdout'].write(response)
        return subprocess.CompletedProcess(arguments, 0, stdout=response if options['stdout'] == subprocess.PIPE else None)
    monkeypatch.setattr(target, 'write_bytes', write_fault)
    monkeypatch.setattr(target, 'save', save_fault)
    monkeypatch.setattr(publisher.subprocess, 'run', native)
    original, invoke, receipts = publisher.command_recorder(folder, budget)
    with tempfile.TemporaryFile() as output:
        class BrokenRead:
            def __getattr__(self, name):
                return getattr(output, name)
            def read(self, size):
                raise original_error
        with pytest.raises(type(original_error)) as caught:
            invoke(['/usr/bin/ssh', SECRET], input=payload, stdout=BrokenRead() if fault == 'read' else subprocess.PIPE, timeout=20)
        assert caught.value is original_error
    first = False
    completed = invoke(['/usr/bin/ssh', SECRET], input=payload, stdout=subprocess.PIPE, timeout=20)
    assert completed.returncode == 0 and len(calls) == dispatches and invoke.attempts == 2
    assert len(receipts) == 1 and receipts[0]['prefix'] == str(folder/'command-1')
    assert not (folder/'command-0.result.json').exists()
    assert (folder/'command-1.response').read_bytes() == response
    assert receipts[0]['response_sha256'] == target.digest(response)
    assert all(0 < timeout <= 20 for timeout in calls) and calls[-1] <= calls[0]
    observed = diagnostics(folder)[0]
    assert observed['stage'] == stage and observed['completion'] == 'INCOMPLETE'
    assert observed.get('returncode') == (255 if fault == 'checked_nonzero' else 0 if fault in ('read', 'response', 'result') else None)
    if dispatches == 2:
        assert calls[-1] < calls[0]


@pytest.mark.parametrize('code', [0, 255])
@pytest.mark.parametrize('file_output', [False, True])
def test_complete_native_receipts_keep_format_and_sequential_indexes(publisher, cycle, monkeypatch, code, file_output):
    root, folder = cycle
    calls = []
    def native(arguments, **options):
        calls.append(arguments)
        if file_output:
            options['stdout'].write(b'private response')
        return subprocess.CompletedProcess(arguments, code if len(calls) == 1 else 0,
            stdout=None if file_output else b'private response')
    monkeypatch.setattr(publisher.subprocess, 'run', native)
    _, invoke, receipts = publisher.command_recorder(folder, target.Budget(time.time()+60))
    for index in range(2):
        with tempfile.TemporaryFile() as output:
            invoke(['/usr/bin/ssh', SECRET], input=b'private request', stdout=output if file_output else subprocess.PIPE)
        assert receipts[index]['prefix'] == str(folder/('command-'+str(index)))
        value = json.loads((folder/('command-'+str(index)+'.result.json')).read_bytes())
        assert dict(receipts[index], prefix=None) == dict(value, prefix=None)
    assert len(calls) == invoke.attempts == len(receipts) == 2
    if code:
        assert diagnostics(folder)[0]['completion'] == 'RECORDED'
    else:
        assert diagnostics(folder) == []


@pytest.mark.parametrize('diagnostic_failure', [False, True])
def test_two_errors_and_diagnostic_failure_preserve_original_exception(publisher, cycle, monkeypatch, diagnostic_failure):
    root, folder = cycle
    error = subprocess.TimeoutExpired([SECRET], 20, output=SECRET.encode())
    calls = []
    def native(*args, **kwargs):
        calls.append(True)
        raise error
    save = target.save
    def faulty_save(path, value):
        if diagnostic_failure and path.name.endswith('.diagnostic.json'):
            raise RuntimeError('different '+SECRET)
        save(path, value)
    monkeypatch.setattr(target, 'save', faulty_save)
    monkeypatch.setattr(publisher.subprocess, 'run', native)
    _, invoke, receipts = publisher.command_recorder(folder, target.Budget(time.time()+60))
    for index in range(2):
        with pytest.raises(subprocess.TimeoutExpired) as caught:
            invoke(['/usr/bin/ssh', SECRET], input=SECRET.encode(), stdout=subprocess.PIPE)
        assert caught.value is error and (folder/('command-'+str(index)+'.intent.json')).exists()
    assert len(calls) == invoke.attempts == 2 and not receipts
    assert len(diagnostics(folder)) == (0 if diagnostic_failure else 2)


def test_budget_exhaustion_after_dispatch_cannot_start_second_command(publisher, cycle, monkeypatch):
    root, folder = cycle
    budget = target.Budget(time.time()+60)
    calls = []
    def native(arguments, **options):
        calls.append(True)
        budget.monotonic_end = time.monotonic()-1
        return subprocess.CompletedProcess(arguments, 0, stdout=b'response')
    monkeypatch.setattr(publisher.subprocess, 'run', native)
    _, invoke, receipts = publisher.command_recorder(folder, budget)
    for index in range(2):
        with pytest.raises(ValueError, match='DEADLINE_EXCEEDED'):
            invoke(['/usr/bin/ssh', SECRET], input=b'request', stdout=subprocess.PIPE)
    assert len(calls) == 1 and not receipts and invoke.attempts == 2
    assert all(value['stage'] == 'budget_exhaustion' and value['budget_remaining'] == 0 for value in diagnostics(folder))


@pytest.mark.parametrize('outcome', ['incomplete', 'complete', 'skipped', 'incomplete-skipped'])
def test_main_never_settles_an_incomplete_attempt(publisher, cycle, monkeypatch, outcome):
    root, folder = cycle
    calls = []
    def native(arguments, **options):
        calls.append(True)
        if len(calls) == 1 and outcome.startswith('incomplete'):
            raise subprocess.TimeoutExpired([SECRET], 20)
        return subprocess.CompletedProcess(arguments, 0, stdout=b'response')
    monkeypatch.setattr(publisher.subprocess, 'run', native)
    def business(settings, location):
        if outcome != 'skipped':
            try:
                subprocess.run(['/usr/bin/ssh', SECRET], input=b'request', stdout=subprocess.PIPE)
            except subprocess.TimeoutExpired:
                pass
            if outcome != 'incomplete-skipped':
                subprocess.run(['/usr/bin/ssh', SECRET], input=b'request', stdout=subprocess.PIPE)
        return dict(result='SKIPPED_MAINTENANCE' if outcome.endswith('skipped') else 'CHAT_PUBLISHED')
    monkeypatch.setattr(publisher, 'chat', business)
    monkeypatch.setattr(sys, 'argv', ['publisher', '--root', str(root), '--cycle', str(folder), 'chat'])
    if outcome.startswith('incomplete'):
        with pytest.raises(ValueError, match='TARGET_PUBLICATION_UNKNOWN_NO_REPLAY'):
            publisher.main()
        assert not (folder/'native-result.json').exists() and not (folder/'result.json').exists()
        with pytest.raises(ValueError, match='TARGET_PUBLICATION_UNKNOWN_NO_REPLAY'):
            target.publication_history(root, 'chat', 'test-effect')
        assert target.publication_history(root, 'chat', 'test-effect', allow_unknown=True)['result'] == 'UNKNOWN'
    else:
        publisher.main()
        observed = json.loads(target.read(folder/'native-result.json'))
        assert len(observed['commands']) == (0 if outcome == 'skipped' else 2)
    assert publisher.subprocess.run is native
    assert len(calls) == (0 if outcome == 'skipped' else 1 if outcome == 'incomplete-skipped' else 2)


@pytest.mark.parametrize('raw,expected', [
    (json.dumps(dict(result='GATEWAY_CHECK_REQUIRED', gateways={
        'nl-amsterdam-1': dict(result='FAIL_CLOSED', cause='GATEWAY_READ_UNAVAILABLE', payload=SECRET),
        'nl-amsterdam-2': dict(result='FAIL_CLOSED', cause='GATEWAY_AUTHORITY_BINDING', profile=SECRET)})),
        ('GATEWAY_READ_UNAVAILABLE', 'GATEWAY_AUTHORITY_BINDING')),
    ('', ('UNKNOWN', 'UNKNOWN')), ('{bad '+SECRET, ('UNKNOWN', 'UNKNOWN')),
    ('[]', ('UNKNOWN', 'UNKNOWN')), ('null', ('UNKNOWN', 'UNKNOWN')),
    (json.dumps(dict(result=SECRET, gateways={SECRET: dict(cause=SECRET)})), ('UNKNOWN', 'UNKNOWN')),
    (json.dumps(dict(result='GATEWAY_CHECK_REQUIRED', gateways={
        'nl-amsterdam-1': dict(result=SECRET, cause='GATEWAY_READ_UNAVAILABLE'),
        'nl-amsterdam-2': dict(result='FAIL_CLOSED', cause=SECRET)})), ('UNKNOWN', 'UNKNOWN')),
])
def test_directory_exit75_retains_only_safe_per_gateway_results(publisher, tmp_path, monkeypatch, raw, expected):
    def scheduled(*args, **kwargs):
        print(raw)
        raise SystemExit(75)
    monkeypatch.setattr(publisher.runpy, 'run_path', scheduled)
    monkeypatch.setattr(sys, 'path', list(sys.path))
    monkeypatch.setattr(sys, 'argv', list(sys.argv))
    with pytest.raises(ValueError, match='^TARGET_DIRECTORY_PUBLICATION_FAILED$'):
        publisher.directory(dict(primary_ssh=dict(key=SECRET, known_hosts=SECRET)), tmp_path, cycle=tmp_path)
    for role, cause in zip(('NL1', 'NL2'), expected):
        value = json.loads((tmp_path/('directory-'+role+'.diagnostic.json')).read_bytes())
        assert value['role'] == role and value['cause'] == cause
        assert set(value) == {'schema', 'role', 'result', 'cause'} and SECRET not in json.dumps(value)


def test_directory_diagnostic_write_error_does_not_replace_exit75(publisher, tmp_path, monkeypatch):
    def scheduled(*args, **kwargs):
        raise SystemExit(75)
    def refuse(*args, **kwargs):
        raise PermissionError(SECRET)
    monkeypatch.setattr(publisher.runpy, 'run_path', scheduled)
    monkeypatch.setattr(target, 'save', refuse)
    monkeypatch.setattr(sys, 'path', list(sys.path))
    monkeypatch.setattr(sys, 'argv', list(sys.argv))
    with pytest.raises(ValueError, match='^TARGET_DIRECTORY_PUBLICATION_FAILED$'):
        publisher.directory(dict(primary_ssh=dict(key=SECRET, known_hosts=SECRET)), tmp_path, cycle=tmp_path)


@pytest.mark.parametrize('maintenance', [False, True])
def test_directory_success_and_maintenance_skip_remain_unchanged(publisher, cycle, monkeypatch, maintenance):
    root, folder = cycle
    live = root/'live'
    (live/'gateways/nl-amsterdam-2').mkdir(parents=True)
    target.write_bytes(live/'directory.json', b'first directory')
    target.write_bytes(live/'gateways/nl-amsterdam-2/directory.json', b'second directory')
    target.save(root/'config/node.json', dict(live=str(live)))
    value = (dict(result='MAINTENANCE_IN_PROGRESS', mutations=0) if maintenance else
        dict(result='DIRECTORIES_SYNCED', gateways={
            'nl-amsterdam-1': dict(directory_sha256=target.digest(b'first directory')),
            'nl-amsterdam-2': dict(directory_sha256=target.digest(b'second directory'))}))
    def scheduled(*args, **kwargs):
        print(json.dumps(value))
    monkeypatch.setattr(publisher.runpy, 'run_path', scheduled)
    monkeypatch.setattr(sys, 'path', list(sys.path))
    monkeypatch.setattr(sys, 'argv', list(sys.argv))
    result = publisher.directory(dict(primary_ssh=dict(key=SECRET, known_hosts=SECRET)), root, cycle=folder)
    assert result['result'] == ('SKIPPED_MAINTENANCE' if maintenance else 'DIRECTORY_PUBLISHED')
    assert not list(folder.glob('*.diagnostic.json'))


def test_request_exclusive_create_never_overwrites_or_dispatches(publisher, cycle, monkeypatch):
    root, folder = cycle
    target.write_bytes(folder/'command-0.request', b'original evidence')
    monkeypatch.setattr(publisher.subprocess, 'run', lambda *args, **kwargs: pytest.fail('must not dispatch'))
    _, invoke, receipts = publisher.command_recorder(folder, target.Budget(time.time()+60))
    with pytest.raises(FileExistsError):
        invoke(['/usr/bin/ssh', SECRET], input=b'replacement', stdout=subprocess.PIPE)
    assert (folder/'command-0.request').read_bytes() == b'original evidence' and not receipts
    assert diagnostics(folder)[0]['stage'] == 'request_persistence'


@pytest.mark.parametrize('raw', ['', '{broken', '[]', '{}'])
def test_unexpected_directory_success_output_is_unknown(publisher, tmp_path, monkeypatch, raw):
    def scheduled(*args, **kwargs):
        print(raw)
    monkeypatch.setattr(publisher.runpy, 'run_path', scheduled)
    monkeypatch.setattr(sys, 'path', list(sys.path))
    monkeypatch.setattr(sys, 'argv', list(sys.argv))
    with pytest.raises(ValueError):
        publisher.directory(dict(primary_ssh=dict(key=SECRET, known_hosts=SECRET)), tmp_path, cycle=tmp_path)
    assert all(json.loads(path.read_bytes())['result'] == 'UNKNOWN' for path in tmp_path.glob('directory-*.diagnostic.json'))
    assert len(list(tmp_path.glob('directory-*.diagnostic.json'))) == 2
