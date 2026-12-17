import ast
import hashlib
import inspect
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import types

import pytest

from scripts import owner_week_issuance_execution as execution
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_native_plan as native
from scripts import owner_week_tail_component as tail
from scripts import owner_week_timer_coordination as timers
from test_owner_week_native_plan import offline_runtime_profile


def test_frozen_serializer_identity_and_finally_protocol_unchanged():
    raw = Path('scripts/run_serialized_renewal.py').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == timers.SERIALIZER_SHA256
    assert "finally:\n        if restore:" in raw.decode()


def test_restored_reader_uses_native_projection_and_bounded_readonly_confirmation():
    source = timers.restored_readback_source()
    compile(source, 'ordered-restored-reader', 'exec')
    assert 'tc_before=tc_readback(True)' in source
    assert 'tc_after=tc_readback(True)' in source
    assert 'backend_timer_public' in source
    assert '20000000000' in source
    assert "if str(error)!='TC_RESTORE_CONFIRMATION_PENDING_WRITER':raise" in source
    assert not any(command in source for command in ('systemctl', 'durable_json', 'r1_switch_guard'))


def test_native_timer_schedule_matches_restore_runtime_fixture():
    units = runtime.renewal_units(dict(exec_argv={kind: ['/usr/bin/true'] for kind in ('renewal', 'directory')}),
                                  {kind: {} for kind in ('renewal', 'directory')}, native_mode=True)
    assert 'OnActiveSec=3s\nOnUnitInactiveSec=30s' in units['family-connect-credential-renewal.timer']
    assert 'OnActiveSec=1s\nOnUnitInactiveSec=30s' in units['family-connect-restricted-directory-sync.timer']


def test_restore_pending_cannot_authorize_inactive_timer():
    tree = ast.parse(timers.REMOTE)
    functions = {item.name: item for item in tree.body if isinstance(item, ast.FunctionDef)}
    predicate = ast.unparse(functions['tc_restored_states'])
    assert "state['ActiveState'] == 'active'" in predicate
    assert 'TC_RESTORED_STATE_UNKNOWN' in predicate
    assert "raise RuntimeError('TC_RESTORE_CONFIRMATION_PENDING_WRITER')" in predicate
    assert 'run(' not in predicate and 'durable_json' not in predicate


def test_ordered_program_has_original_clock_and_no_new_wait_deadline():
    compile(native.SWITCH_GUARD + timers.REMOTE + timers.READBACK, 'ordered-timers', 'exec')
    tree = ast.parse(timers.REMOTE)
    functions = {item.name: item for item in tree.body if isinstance(item, ast.FunctionDef)}
    acquire = ast.unparse(functions['tc_acquire'])
    assert acquire.index("tc_stop('renewal-stop'") < acquire.index('tc_wait(TC_WRITERS[0]')
    assert acquire.index('TC_DIRECTORY_NOT_RESTORED_BY_RENEWAL') < acquire.index("tc_stop('directory-stop'")
    stop = ast.unparse(functions['tc_stop'])
    assert stop.count('r1_switch_guard()') == 2
    assert stop.index('durable_json') < stop.rindex('r1_switch_guard()') < stop.index('run(')
    assert 'time.monotonic()+' not in timers.REMOTE
    assert "'timers']=timers" not in acquire


def test_component_binding_cannot_select_production(monkeypatch):
    for origin in ('SCOPED_FINITE_EMERGENCY', 'NATIVE_ACCEPTED_GENERATION', 'OFFLINE_ACCEPTED_GENERATION'):
        with pytest.raises(Exception, match='ORDERED_TIMERS_DISPOSABLE_ONLY'):
            timers.bind_component({}, types.SimpleNamespace(origin=origin))
    assert 'timers.bind_component(composition, previous)' in inspect.getsource(tail.setup)
    assert 'scripts/owner_week_timer_coordination.py' in runtime.SOURCE_FILES


def test_actual_frozen_composition_compiles_and_keeps_production_module(tmp_path):
    location = os.environ.get('FC_TIMER_TOOLS')
    if not location:
        pytest.skip('Exact frozen bundle required')
    route, services, unused = timers.core.legacy_components(Path(location))
    accepted_hold = services.HOLD_TIMERS
    native_route, consumer, unused, unused_again = route.load_components(Path(location).parent/'frozen')
    private = types.ModuleType('private_timer_derivative')
    private.__dict__.update(services.__dict__)
    recovery = object.__new__(services.Recovery)
    recovery.route = native_route
    recovery.remote_source = services.week_remote(services.corrected_remote(consumer.REMOTE))
    recovery.stage_source = services.corrected_stage(consumer.STAGE)
    recovery.qualify_source = services.corrected_qualify(consumer.QUALIFY)
    recovery.probe_source = services.corrected_probe(consumer.PROBE)
    recovery.finish_source = services.corrected_finish(consumer.RESTORE)
    recovery.status_source = consumer.STATUS
    recovery.rebind_start_source = services.week_rebind_start(consumer.REBIND_START)
    recovery.rebind_worker_source = native.switch_worker(services, consumer.REBIND_WORKER)
    recovery.provenance = {}
    recovery.manifest = dict(successor_provenance=recovery.provenance)
    previous = types.SimpleNamespace(origin='DISPOSABLE_BASELINE', descriptor=types.SimpleNamespace(
        value=dict(disposable_runtime=offline_runtime_profile(), simulation_only=True)))
    result = timers.bind_component(dict(recovery=recovery, services=private), previous)
    assert services.HOLD_TIMERS == accepted_hold
    assert private.HOLD_TIMERS != accepted_hold
    assert result['frozen_hold_sha256'] == timers.FROZEN_HOLD_SHA256
    assert 'tc_restore(restore)' in recovery.finish_source
    assert 'tc_readback()' in recovery.rebind_start_source
    assert "r1_switch_guard()\nrun(['systemd-run','--quiet','--no-block'" in recovery.rebind_start_source
    assert 'SWITCH_ADMISSION_EXPIRED' in recovery.rebind_worker_source
    assert recovery.rebind.__func__ is timers.ordered_rebind
    assert 'tc_stage(tc_stage_inventory)' in recovery.stage_source
    with pytest.raises(Exception, match='ORDERED_TIMERS_ALREADY_BOUND'):
        timers.bind_component(dict(recovery=recovery, services=private), previous)


@pytest.mark.parametrize('returncode', [0, 23, -signal.SIGTERM])
def test_outer_runner_actual_exit_is_from_own_process_handle(tmp_path, monkeypatch, returncode):
    monkeypatch.setattr(execution, 'boot', lambda: 'offline-boot')
    program = 'import os,signal;os.kill(os.getpid(),signal.SIGTERM)' if returncode < 0 else 'raise SystemExit('+str(returncode)+')'
    process = subprocess.Popen([sys.executable, '-I', '-c', program])
    destination = tmp_path/'os-exit.json'
    entry = execution.native_runner_watch(process, destination)
    entry['worker'].join(5)
    assert not entry['worker'].is_alive()
    result = execution.native_runner_exit(destination)
    assert result['result']['returncode'] == returncode
    assert result['result']['signal'] == (signal.SIGTERM if returncode < 0 else None)
    assert result['result']['reaped'] is True
    assert json.loads(destination.read_text()) == result['result']
    with pytest.raises(ChildProcessError):
        os.waitpid(process.pid, os.WNOHANG)


def test_exit_publication_failure_does_not_replace_primary_child_exit(tmp_path, monkeypatch):
    monkeypatch.setattr(execution, 'boot', lambda: 'offline-boot')
    monkeypatch.setattr(execution.sandbox, 'save', lambda *args: (_ for _ in ()).throw(OSError('diagnostic disk failure')))
    process = subprocess.Popen([sys.executable, '-I', '-c', 'raise SystemExit(23)'])
    destination = tmp_path/'unpublished.json'
    entry = execution.native_runner_watch(process, destination)
    entry['worker'].join(5)
    result = execution.native_runner_exit(destination)
    assert result['result']['returncode'] == 23 and result['worker_stopped']
    assert 'diagnostic disk failure' in result['publication_error']
    assert not destination.exists()


def test_missing_outer_handle_is_unknown_not_inferred_from_worker(tmp_path):
    destination = tmp_path/'no-os-exit.json'
    (tmp_path/'worker-result.json').write_text('{"exit":0}')
    assert execution.native_runner_exit(destination)['outcome'] == 'UNKNOWN_NO_PROCESS_HANDLE'


@pytest.mark.parametrize('defect', ['foreign-operation','foreign-plan','foreign-boot','expired','future','extended'])
def test_original_component_clock_cannot_be_replaced(monkeypatch, defect):
    monkeypatch.setattr(timers.time, 'monotonic_ns', lambda: 2000000000)
    plan = dict(operation='offline-only', _sha256='a'*64)
    admission = dict(operation=plan['operation'], plan_sha256=plan['_sha256'],
        boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        collected_monotonic_ns=1000000000, expires_monotonic_ns=121000000000)
    if defect == 'foreign-operation': admission['operation']='foreign'
    elif defect == 'foreign-plan': admission['plan_sha256']='b'*64
    elif defect == 'foreign-boot': admission['boot_id']='foreign'
    elif defect == 'expired': admission['expires_monotonic_ns']=2000000000
    elif defect == 'future': admission['collected_monotonic_ns']=3000000000
    else: admission['expires_monotonic_ns']+=1
    recovery=types.SimpleNamespace(plan=plan,payload=lambda: dict(switch_admission=admission))
    with pytest.raises(timers.core.Rejected):
        timers.remaining(recovery)
