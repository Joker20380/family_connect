import json
from contextlib import nullcontext
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from scripts import owner_week_issuance_execution as execution
from scripts import owner_week_production_backend as backend


@pytest.mark.parametrize('failure', [False, True])
def test_private_native_timing_records_nested_intervals_and_restores_hooks(tmp_path, monkeypatch, failure):
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: tmp_path))
    request = tmp_path / 'request.json'
    request.write_text('{}')
    request.chmod(0o600)
    previous, threads = sys.getprofile(), threading.getprofile()
    with pytest.raises(RuntimeError) if failure else nullcontext():
        with execution.native_execution_timing(request):
            descriptor = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY)
            try:
                backend.write_file(descriptor, 'private-result', b'not-for-diagnostics')
            finally:
                os.close(descriptor)
            subprocess.run(['/usr/bin/true'], check=True)
            if failure:
                raise RuntimeError('test')
    assert sys.getprofile() is previous and threading.getprofile() is threads
    output = next(tmp_path.glob('execution-timing-*.jsonl'))
    assert output.stat().st_mode & 0o777 == 0o600
    records = [json.loads(line) for line in output.read_text().splitlines()]
    assert all(record['finished_monotonic_ns'] >= record['started_monotonic_ns'] for record in records)
    assert all(record['scope'] == 'DIAGNOSTIC_NOT_AUTHORITY' for record in records)
    assert any(record['name'] == 'os.fsync' and record['parent'] is not None for record in records)
    assert any(record['name'] == 'subprocess.py:run' for record in records)
    assert 'not-for-diagnostics' not in output.read_text()


def test_native_timing_covers_direct_entrypoint_and_frozen_remote_calls(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: tmp_path))
    request = tmp_path / 'request.json'
    request.write_text('{}')
    request.chmod(0o600)
    direct = {'__name__': '__main__'}
    frozen = {'__name__': '_r1_scoped_native_route'}
    exec(compile('def native_executor_request(filename): return None', execution.__file__, 'exec'), direct)
    exec(compile('def remote_json(plan, node, program): return None',
        str(tmp_path / 'fc_route_recovery.py'), 'exec'), frozen)
    with execution.native_execution_timing(request):
        direct['native_executor_request'](request)
        for node in ('RU', 'NL1', 'NL2'):
            worker = threading.Thread(target=frozen['remote_json'],
                args=({'operation': 'offline-only'}, node, 'not-for-diagnostics'))
            worker.start()
            worker.join()
    records = [json.loads(line) for line in next(tmp_path.glob('execution-timing-*.jsonl')).read_text().splitlines()]
    assert any(record['name'].endswith(':native_executor_request') for record in records)
    remote = [record for record in records if record['name'].endswith(':remote_json')]
    assert {record['binding']['node'] for record in remote} == {'RU', 'NL1', 'NL2'}
    assert len({record['span'] for record in records}) == len(records)
    assert all(record['binding']['operation'] == 'offline-only' for record in remote)


def test_prepared_boundary_diagnostics_keep_both_clocks(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: tmp_path))
    request = tmp_path / 'request.json'
    request.write_text('{}')
    request.chmod(0o600)
    scope = {'__name__': backend.__name__}
    exec(compile('def boundary(stage):\n prepared_reason="EXPIRED_OR_FUTURE"\n prepared_age_ns=1300000000\n prepared_wall_age=2\n',
        backend.__file__, 'exec'), scope)
    with execution.native_execution_timing(request):
        scope['boundary']('VERIFY_NEW_ROUTE')
    records = [json.loads(line) for line in next(tmp_path.glob('execution-timing-*.jsonl')).read_text().splitlines()]
    boundary = next(record for record in records if record['name'].endswith(':boundary'))
    assert boundary['binding']['stage'] == 'VERIFY_NEW_ROUTE'
    assert boundary['prepared_boundary'] == dict(prepared_reason='EXPIRED_OR_FUTURE',
        prepared_age_ns=1300000000, prepared_wall_age=2)


@pytest.mark.parametrize('failed', [False, True])
def test_refresh_diagnostics_distinguish_incomplete_read_from_empty_prefix(tmp_path, monkeypatch, failed):
    monkeypatch.setattr(Path, 'home', classmethod(lambda cls: tmp_path))
    request = tmp_path/'request.json'
    request.write_text('{}')
    request.chmod(0o600)
    scope = {'__name__': backend.__name__}
    source = '''
def inspect_locked(self):
 return dict(intents=[],results=[],effective=[],unknown=[],resolutions=[],private="not-for-diagnostics")
def refresh_readbacks(self, readings, pending, failed):
 if failed: raise RuntimeError("read failed")
 return []
def boundary(index, failed, dispatch):
 inspect_locked(dispatch)
 refresh_readbacks(dispatch, [], True, failed)
'''
    exec(compile(source, backend.__file__, 'exec'), scope)
    with pytest.raises(RuntimeError) if failed else nullcontext():
        with execution.native_execution_timing(request):
            dispatch = type('DispatchDiagnosticShape', (), {'stage_intent': dict(
                operation='test-operation', stage='PREPARE_NEW_GENERATION',
                plan_sha256='1'*64, admission_sha256='2'*64)})()
            scope['boundary'](0, failed, dispatch)
    output = next(tmp_path.glob('execution-timing-*.jsonl'))
    records = [json.loads(line) for line in output.read_text().splitlines()]
    refresh = next(record for record in records if record['name'].endswith(':refresh_readbacks'))
    assert refresh['readback_refresh'] == dict(pending=True, requested_indexes=[], accepted_indexes=[], completed=not failed)
    inspected = next(record for record in records if record['name'].endswith(':inspect_locked'))
    assert inspected['dispatch_state']['intents'] == inspected['dispatch_state']['results'] == 0
    assert inspected['dispatch_state']['effective'] == []
    assert len(inspected['dispatch_state']['sha256']) == 64
    assert inspected['dispatch_binding'] == refresh['dispatch_binding'] == dispatch.stage_intent
    assert 'not-for-diagnostics' not in output.read_text()
