"""Bounded guest evidence producers for actual issuance, never a controller substitute."""

import hashlib
import base64
import ast
import copy
from contextlib import contextmanager
import itertools
from dataclasses import asdict
import json
import os
import re
import select
import shlex
import signal
from pathlib import Path
import stat
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import owner_week_issuance_runtime as runtime
from scripts import owner_week_issuance_sandbox as issuance
from scripts import owner_week_issuance_observer as routes
from scripts import owner_week_issuance_validator as validator
from scripts import owner_week_timer_observer as references
from scripts import owner_week_service_sandbox as sandbox
from scripts import owner_week_process_evidence as process_evidence
from scripts import owner_week_lifecycle as lifecycle_source

TEST = Path('/opt/fc-test')
RENEWAL = 'family-connect-credential-renewal.service'
DIRECTORY = 'family-connect-restricted-directory-sync.service'
UNITS = references.UNITS
FIELDS = ('Id', 'LoadState', 'ActiveState', 'SubState', 'MainPID', 'InvocationID', 'ControlGroup',
          'Result', 'ExecMainStatus', 'TriggeredBy', 'ExecMainPID')
LIMIT = 300
EXPORT_FILE_LIMIT = 200000
EXPORT_TOTAL_LIMIT = 512000
EVIDENCE_HASH_LIMIT = 32 * 1024 * 1024
NATIVE_LOGIN_PIDFDS = {}


def boot():
    return Path('/proc/sys/kernel/random/boot_id').read_text().strip()


def marker():
    value = issuance.read(TEST / 'issuance-mode.json')
    sandbox.require(value['scope'] == 'FRESH_TEST_ONLY' and time.time() < value['expires_at'], 'ISSUANCE_GUEST_SCOPE')
    return value


def once(name, value):
    path = TEST / ('issuance-' + name + '.intent.json')
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        raw = issuance.core.canonical(dict(value, replay='FORBIDDEN', outcome='UNKNOWN'))
        with os.fdopen(descriptor, 'wb', closefd=False) as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(descriptor)
    directory = os.open(TEST, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def dbus(*arguments):
    value = json.loads(sandbox.run(['busctl', '--json=short', *arguments]).stdout)['data']
    return value[0] if isinstance(value, list) and len(value) == 1 else value


def unit_snapshot(attempt=0):
    bus = references.Bus()
    try:
        for name in UNITS:
            bus.call('RefUnit', name)
        return referenced_unit_snapshot(attempt)
    finally:
        bus.close()


def referenced_unit_snapshot(attempt=0):
    arguments = ['systemctl', 'show', *UNITS, '--no-pager', '-p', ','.join(FIELDS)]
    values = {}
    for paragraph in sandbox.run(arguments).stdout.decode().strip().split('\n\n'):
        entry = dict(line.split('=', 1) for line in paragraph.splitlines() if '=' in line)
        if entry:
            values[entry['Id']] = entry
    sandbox.require(set(values) == set(UNITS), 'ISSUANCE_FOUR_UNITS_REQUIRED')
    for name, state in values.items():
        sandbox.require(state['LoadState'] == 'loaded', 'ISSUANCE_UNIT_REFERENCE_GAP')
        path = dbus('call', 'org.freedesktop.systemd1', '/org/freedesktop/systemd1',
                    'org.freedesktop.systemd1.Manager', 'GetUnit', 's', name)
        interface = 'Timer' if name.endswith('.timer') else 'Service'
        properties = ('LastTriggerUSecMonotonic',) if interface == 'Timer' else (
            'ExecMainStartTimestampMonotonic', 'ExecMainExitTimestampMonotonic')
        for field in properties:
            state[field] = str(dbus('get-property', 'org.freedesktop.systemd1', path,
                                   'org.freedesktop.systemd1.' + interface, field))
    confirmation = {}
    for paragraph in sandbox.run(arguments).stdout.decode().strip().split('\n\n'):
        entry = dict(line.split('=', 1) for line in paragraph.splitlines() if '=' in line)
        if entry:
            confirmation[entry['Id']] = entry
    original = {name: {field: value for field, value in entry.items() if field in FIELDS}
                for name, entry in values.items()}
    if confirmation != original:
        sandbox.require(attempt < 3, 'ISSUANCE_UNSTABLE_TIMER_READBACK')
        return referenced_unit_snapshot(attempt + 1)
    return dict(monotonic_ns=time.monotonic_ns(), boot_id=boot(), units=values)


def validate_native_material_readback(reports, clocks, current):
    sandbox.require(type(clocks) is dict and set(reports) == set(clocks) == set(issuance.ROLES),
                    'ISSUANCE_NATIVE_MATERIAL_CLOCK_SET')
    for role, report in reports.items():
        clock = clocks[role]
        sandbox.require(clock['role'] == report['role'] == role and clock['boot_id'] == report['boot_id'] and
            type(clock['monotonic_ns']) is int and type(report['observed_monotonic_ns']) is int and
            0 <= clock['monotonic_ns'] - report['observed_monotonic_ns'] < 15_000_000_000,
            'ISSUANCE_NATIVE_MATERIAL_CLOCK_STALE')
    sandbox.require(current['boot_id'] == reports['RU']['boot_id'] and
        reports['RU']['observed_monotonic_ns'] <= clocks['RU']['monotonic_ns'] <= current['observed_monotonic_ns'] and
        0 <= time.monotonic_ns() - reports['RU']['observed_monotonic_ns'] < 15_000_000_000,
        'ISSUANCE_NATIVE_MATERIAL_RU_WINDOW')
    for field in ('authority', 'directories', 'transaction'):
        sandbox.require(current.get(field) == reports['RU'].get(field),
                        'ISSUANCE_NATIVE_MATERIAL_CHANGED_' + field.upper())


def process_sample(native_consumer=None):
    interpreter = '/opt/apps/family_connect/friends-access/venv/bin/python'
    allowed = [[interpreter, '-I', issuance.LAUNCHER, '--runtime', runtime.native.RUNTIME,
                '--config', runtime.native.BASE + '/controller-fleet.json'],
               [interpreter, '-E', '-s', '-B', runtime.native.RUNTIME + '/runtime_controller.py',
                '--config', runtime.native.BASE + '/controller-fleet.json', '--mode', 'scheduled']]
    if runtime.mixed_runtime.selected() is not None:
        allowed = [runtime.mixed_runtime.renewal_argv(), runtime.mixed_runtime.child_argv()]
    boot_id = boot()
    result = process_evidence.sample(Path('/proc').iterdir(), allowed, boot_id, native_consumer=native_consumer)
    if boot() != boot_id:
        result['events'].append(dict(kind='BOOT_CHANGED', outcome='UNKNOWN', boot_id=boot_id,
                                    observed_monotonic_ns=time.monotonic_ns()))
        result['fatal'] = True
    return result


def failure_detail(error, stage):
    reason = str(error).split(':', 1)[0]
    if not re.fullmatch('[A-Z][A-Z0-9_]{0,127}', reason):
        reason = 'UNCLASSIFIED_ERROR'
    return dict(stage=stage, error_type=type(error).__name__, reason=reason,
                monotonic_ns=time.monotonic_ns())


def failure_log(detail):
    try:
        print(json.dumps(detail, sort_keys=True), flush=True)
    except (OSError, ValueError):
        pass


def monitor(operation, *, native_mode=False):
    sandbox.require(sandbox.guest_boundary() == 'RU', 'ISSUANCE_MONITOR_SCOPE')
    evidence_root = native_observation_root(operation) if native_mode else TEST
    native = issuance.read(evidence_root / 'configuration.json') if native_mode else None
    if native is not None:
        native_observation_binding(native)
        sandbox.require(native['operation'] == operation,
                        'ISSUANCE_NATIVE_MONITOR_SCOPE')
    else:
        sandbox.require(marker()['operation'] == operation, 'ISSUANCE_MONITOR_SCOPE')
    identity = dict(pid=os.getpid(), starttime=sandbox.process_start(os.getpid()), boot=boot(), operation=operation)
    initial = unit_snapshot()
    sandbox.require(all(value['ActiveState'] == 'inactive' for value in initial['units'].values()),
                    'ISSUANCE_TIMERS_ALREADY_RUNNING')
    result = dict(identity=identity, samples=[initial], runtime_processes=[], transactions=[], status='UNKNOWN', sample_count=1)
    if native is not None:
        baseline = issuance.read(runtime.ROOT / 'coordinator/transaction.json')
        sandbox.require(baseline['state'] == 'COMMITTED' and baseline['commit_decided'] is True,
                        'ISSUANCE_NATIVE_BASELINE_UNFINISHED')
        result['baseline_transaction'] = {name: baseline[name] for name in ('operation_id', 'state', 'commit_decided')}
    result['process_lifecycle'] = dict(schema='guest-lifecycle-error-v1', failure='NOT_STARTED')
    result['expected_executable'] = process_evidence.executable('/opt/apps/family_connect/friends-access/venv/bin/python')
    stop = threading.Event()
    failures = []
    failure_lock = threading.Lock()
    def primary_failure(error, stage):
        with failure_lock:
            if 'primary_failure' in result:
                return
            detail = dict(failure_detail(error, stage), identity=identity, status='UNKNOWN', replay='FORBIDDEN',
                          process_journal_events=len(events), process_observations=len(processes),
                          process_samples=process_samples)
            result.update(status='UNKNOWN', failure=detail['reason'], primary_failure=detail)
            try:
                sandbox.save(evidence_root / 'issuance-monitor.failure.json', detail)
            except Exception as publication_error:
                result.setdefault('finalization_errors', []).append(failure_detail(publication_error, 'primary_publication'))
            failure_log(detail)

    def finalization_failure(error, stage):
        result['status'] = 'UNKNOWN'
        detail = failure_detail(error, stage)
        result.setdefault('failure', detail['reason'])
        result.setdefault('finalization_errors', []).append(detail)
        receipt = dict(identity=identity, status='UNKNOWN', replay='FORBIDDEN',
                       primary_failure=result.get('primary_failure'), errors=list(result['finalization_errors']))
        failure_log(receipt)
        try:
            filename = evidence_root / 'issuance-monitor.finalization-failure.json'
            if filename.exists():
                filename = evidence_root / ('issuance-monitor.finalization-' + stage + '.json')
            sandbox.save(filename, receipt)
        except Exception as publication_error:
            failure_log(failure_detail(publication_error, 'finalization_failure_publication'))

    def timer_worker():
        try:
            while not stop.wait(.1):
                if native is None:
                    references.request()
                else:
                    references.request(root=evidence_root)
                current = unit_snapshot()
                result['sample_count'] += 1
                if current['units'] != result['samples'][-1]['units']:
                    result['samples'].append(current)
        except BaseException as error:
            primary_failure(error, 'timer_worker')
            failures.append(failure_detail(error, 'timer_worker'))
            stop.set()
    worker = threading.Thread(target=timer_worker)
    deadline = time.monotonic() + LIMIT
    processes = {}
    events = []
    process_samples = 0
    lifecycle = None
    try:
        result['executable_catalog'] = lifecycle_source.executable_catalog([
            '/opt/apps/family_connect/friends-access/venv/bin/python', '/usr/bin/systemctl', '/usr/bin/ssh',
            '/usr/lib/systemd/systemd-executor'])
        lifecycle = lifecycle_source.Collector(operation)
        worker.start()
        ready = dict(identity=identity, initial=initial, lifecycle_ready_ns=lifecycle.ready,
            lifecycle_config_sha256=process_evidence.digest(lifecycle.config))
        if native is not None:
            ready['baseline_operation'] = result['baseline_transaction']['operation_id']
        sandbox.save(evidence_root / 'issuance-monitor.ready.json', ready)
        while not (evidence_root / 'issuance-monitor.stop.json').exists():
            sandbox.require(not failures and time.monotonic() < deadline, 'ISSUANCE_MONITOR_GAP_OR_TIMEOUT:' + str(failures))
            batch = process_sample(native['consumer']) if native is not None else process_sample()
            process_evidence.retain_batch(processes, events, batch)
            process_samples += 1
            sandbox.require(not batch.get('fatal', False), 'ISSUANCE_PROCESS_FATAL_OBSERVER_FAILURE')
            transaction = runtime.ROOT / 'coordinator/transaction.json'
            if transaction.exists():
                value = issuance.read(transaction)
                entry = {name: value[name] for name in ('operation_id', 'state', 'commit_decided')}
                previous = native is not None and entry['operation_id'] == result['baseline_transaction']['operation_id']
                if not previous and (not result['transactions'] or any(
                        result['transactions'][-1][name] != value for name, value in entry.items())):
                    result['transactions'].append(dict(entry, monotonic_ns=time.monotonic_ns(), boot_id=boot()))
            time.sleep(.005)
        expected = issuance.read(evidence_root / 'issuance-monitor.stop.json')
        sandbox.require(expected == identity, 'ISSUANCE_MONITOR_STOP_IDENTITY')
        stop.set()
        if worker.ident is not None:
            worker.join(timeout=25)
        if worker.is_alive():
            result['status'] = 'UNKNOWN'
            result.setdefault('failure', 'ISSUANCE_MONITOR_WORKER_NOT_EXITED')
        sandbox.require(not worker.is_alive() and not failures, 'ISSUANCE_MONITOR_INCOMPLETE')
        result['samples'].append(unit_snapshot())
        result['status'] = 'PASS'
    except BaseException as error:
        primary_failure(error, 'monitor')
        raise
    finally:
        stop.set()
        if worker.ident is not None:
            worker.join(timeout=25)
        if worker.is_alive():
            finalization_failure(ValueError('ISSUANCE_MONITOR_WORKER_NOT_EXITED'), 'worker_join')
        result['runtime_processes'] = list(processes.values())
        if lifecycle is not None:
            try:
                lifecycle_receipt = lifecycle.close()
                sandbox.save(evidence_root / 'issuance-lifecycle.raw.json', lifecycle_receipt)
                result['process_lifecycle'] = lifecycle_source.pack(lifecycle_receipt)
            except BaseException as error:
                finalization_failure(error, 'lifecycle_finalization')
                result['process_lifecycle'] = dict(schema='guest-lifecycle-error-v1',
                    failure=failure_detail(error, 'lifecycle_finalization')['reason'])
        try:
            result['process_journal'] = dict(schema='process-journal-v2', events=events,
                sha256=process_evidence.digest(events), sample_count=process_samples, complete=result['status'] == 'PASS')
            sandbox.save(evidence_root / 'issuance-monitor.result.json', result)
        except BaseException as error:
            finalization_failure(error, 'result_publication')
            if 'primary_failure' not in result:
                raise


def wait_file(path, timeout=5):
    deadline = time.monotonic() + timeout
    while not path.exists():
        sandbox.require(time.monotonic() < deadline, 'ISSUANCE_EVIDENCE_TIMEOUT:' + path.name)
        time.sleep(.05)
    return issuance.read(path)


def start_observation():
    spec = marker()
    once('observation', dict(operation=spec['operation']))
    reference = references.start(spec['operation'], timeout=LIMIT)
    for module in ('owner_week_issuance_observer', 'owner_week_issuance_execution'):
        arguments = ['/usr/bin/python3.14', '-B', '/opt/fc-source/scripts/' + module + '.py', spec['operation']]
        with (TEST / (module + '.log')).open('xb') as output:
            subprocess.Popen(arguments, stdin=subprocess.DEVNULL, stdout=output, stderr=output, start_new_session=True)
    route = wait_file(TEST / 'issuance-observer.ready.json')
    observed = wait_file(TEST / 'issuance-monitor.ready.json', timeout=15)
    sandbox.require(route['first_sample']['flows'] == [] and route['identity']['boot'] == observed['identity']['boot'],
                    'ISSUANCE_OBSERVATION_READINESS')
    result = dict(references=reference, route=route, monitor=observed, ready_monotonic_ns=time.monotonic_ns())
    sandbox.save(TEST / 'issuance-observation.ack.json', result)
    return result


def native_observation_root(operation):
    sandbox.require(type(operation) is str and re.fullmatch(r'recovery-\d{8}-\d{6}-[a-f0-9]{8}', operation),
                    'ISSUANCE_NATIVE_OPERATION')
    return TEST / 'native-issuance' / operation


def native_executor_request(filename):
    from scripts import owner_week_production_backend as backend
    from scripts import owner_week_production_contract as contract
    from scripts import owner_week_backend_primitives as primitives
    from scripts import owner_week_native_plan as native
    from scripts import owner_week_operator_approval as approval
    from scripts import owner_week_preflight as preflight
    core = issuance.core
    preparation_started = time.monotonic_ns()
    filename = Path(filename).absolute()
    binding = core.binding(filename)
    core.require(os.geteuid() != 0 and binding['uid'] == os.geteuid() and binding['mode'] == 0o600 and
                 filename.is_relative_to(Path.home()), 'NATIVE_RUNNER_PRIVATE_INPUT')
    value = json.loads(core.read_bound(filename, binding))
    core.require(not value.get('tail_component', False), 'COMPONENT_IS_NOT_FULL_R2_EXECUTION')
    core.require(value['scope'] == approval.DISPOSABLE_SCOPE and value['production_effects'] is False,
                 'NATIVE_RUNNER_DISPOSABLE_ONLY')
    config = value['configuration']
    runtime.verify_capsule('/opt/fc-source', config['source_capsule'])
    core.require(config['source_capsule']['scripts/owner_week_issuance_execution.py'] ==
                 core.digest(Path(__file__).read_bytes()), 'NATIVE_RUNNER_SEALED_ENTRYPOINT')
    local = subprocess.run(['/usr/bin/python3', '-I', '-c', approval.DISPOSABLE_READBACK],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=15,
        env={'PATH': '/usr/bin:/bin', 'LANG': 'C'})
    approval.verify_disposable_network(json.loads(local.stdout), config['targets']['RU'],
                                      config['authority_sha256'], int(time.time()))
    root = Path(value['ledger_root']).absolute()
    core.require(root.is_relative_to(Path.home()) and root.parent.resolve() == root.parent, 'NATIVE_RUNNER_LEDGER_ROOT')
    context = root / ('native-context--' + config['operation'] + '.json')
    if context.exists():
        executor = backend.StageExecutor.from_native_context(root, config['operation'])
        core.require(type(executor.authorization) is approval.DisposableApprovalRequest and
                     executor.authorization.configuration.value == config, 'NATIVE_RUNNER_CONTEXT_CHANGED')
        return executor
    core.require(not root.exists(), 'NATIVE_RUNNER_PARTIAL_PREPARATION_NO_REPLAY')
    root.mkdir(mode=0o700)
    sandbox.save(root / 'runner-preparation.intent.json', dict(scope=approval.DISPOSABLE_SCOPE,
        input_sha256=core.digest(core.read_bound(filename, binding)), operation=config['operation'], replay=False))
    previous_root = Path(value['predecessor_root']).absolute()
    manifest = issuance.read(previous_root / 'bootstrap-manifest.json')
    previous = contract.load_disposable_predecessor(previous_root, value['tools'], manifest,
        value['predecessor_manifest_sha256'], int(time.time()))
    created = int(time.time())
    generation = core.prepare_generation(previous.descriptor.value, created, config['operation'], value['ports'])
    evidence = root / 'preflight'
    evidence.mkdir(mode=0o700)
    live = preflight.collect_authenticated(previous.descriptor.value, generation, value['tools'], previous_root,
                                          value['login_source'], evidence)
    collection_finished = time.monotonic_ns()
    sandbox.save(root / 'runner-collection-timing.json', dict(scope='DIAGNOSTIC_NOT_ADMISSION', boot_id=boot(),
        preparation_started_monotonic_ns=preparation_started,
        collection_started_monotonic_ns=live._started_monotonic_ns,
        collection_finished_monotonic_ns=collection_finished,
        collection_duration_ns=collection_finished - live._started_monotonic_ns))
    candidate = contract.issue_candidate(previous, created, config['operation'], value['ports'],
        live.value['RU']['units'], value['tools'], previous_root)
    observations = native.collect_inputs(previous, candidate, value['tools'], previous_root, evidence)
    sources = backend.source_manifest()
    successor_root = root / 'native-plan'
    plan = native.issue(previous, candidate, issuance.read(previous_root / 'plan.json'), observations, successor_root, sources)
    successor_root.mkdir(mode=0o700)
    for name in ('journal', 'receipts', 'evidence'):
        (successor_root / name).mkdir(mode=0o700)
    sandbox.save(successor_root / 'plan.json', plan)
    descriptor = os.open(successor_root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        backend.write_file(descriptor, 'plan.sha256', (core.digest(core.canonical(plan)) + '\n').encode())
    finally:
        os.close(descriptor)
    inventory = contract.bind_collector_inventory(live.value, candidate, previous)
    admission = contract.issue_offline_admission(candidate, inventory, previous, live, int(time.time()),
                                                value['tools'], previous_root)
    pinned = primitives.PinnedPrimitives(value['tools'], previous_root, successor_root, value['login_source'],
        scoped=dict(previous=previous, candidate=candidate, sources=sources), live_inventory=live)
    backend.full_timers.bind(pinned)
    backend.full_login.bind(pinned)
    signing_key = Path(value['test_signing_key']).absolute()
    core.require(signing_key.is_relative_to(Path.home()) and core.binding(signing_key)['mode'] == 0o600,
                 'NATIVE_RUNNER_TEST_SIGNER_CUSTODY')
    public = signing_key.with_suffix('.pub')
    request = approval.DisposableApprovalRequest(root / 'disposable-approval.json', root / 'disposable-approval.json.sig',
        dict(path=str(public), **core.binding(public)), candidate, previous,
        {stage: [asdict(command) for command in commands] for stage, commands in pinned.commands(candidate).items()},
        sources, core.digest(Path(__file__).read_bytes()), contract.FrozenDocument.freeze(config), root)
    statement = approval.disposable_statement(request, created, min(created + 600,
        previous.descriptor.value['forward_expires_at'] - core.MIN_HEADROOM))
    sandbox.save(request.statement_path, statement)
    subprocess.run(['/usr/bin/ssh-keygen', '-Y', 'sign', '-f', str(signing_key), '-n', approval.DISPOSABLE_NAMESPACE,
                    str(request.statement_path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=10)
    request.signature_path.chmod(0o600)
    pinned.authorization = request
    executor = backend.StageExecutor(pinned, candidate, previous, inventory, admission, root, authorization=request)
    executor.authorize()
    executor.reserve(int(time.time()))
    sandbox.save(root / 'runner-preparation-timing.json', dict(scope='DIAGNOSTIC_NOT_STAGE_TERMINAL', boot_id=boot(),
        collection_started_monotonic_ns=live._started_monotonic_ns,
        prepared_monotonic_ns=time.monotonic_ns(), operation=config['operation']))
    return executor


@contextmanager
def native_execution_timing(filename):
    from scripts import owner_week_successor as core
    filename = Path(filename).absolute()
    bound = core.binding(filename)
    core.require(os.geteuid() != 0 and bound['uid'] == os.geteuid() and bound['mode'] == 0o600 and
                 filename.is_relative_to(Path.home()), 'NATIVE_TIMING_PRIVATE_INPUT')
    descriptor = os.open(filename.parent / ('execution-timing-' + str(os.getpid()) + '.jsonl'),
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    selected = {
        'owner_week_issuance_execution': {'native_executor_request', '_run_native_executor'},
        'owner_week_production_backend': {'authorize', 'native_preboot', 'execute_native_stage',
            'continue_native_execution', 'collect_boundary', 'fresh_boundary', 'persist_intent',
            'dispatch_reserved_native_stage', 'boundary', 'accept_command_stage', 'inspect_locked',
            'evaluate', 'resolve_locked', 'refresh_readbacks', 'invoke_locked', 'write_file', 'source_manifest',
            'inspect', 'resource_readback', 'pending_resource_readback', '_bound_stage_proof_from_state',
            '_checked_history', '_history_files', '_history_additions'},
        'owner_week_backend_primitives': {'isolated_readiness', 'authorize_disposable', 'native_plan',
            'verify_sources', 'scoped_composition', '_build_scoped_composition', 'commands',
            '_commands', 'command_acceptance', '_command_acceptance', 'command_dependencies',
            '_command_dependencies', 'resolved_native_receipt', 'read_command', '_read_command', 'read_command_batch'},
        'owner_week_operator_approval': {'verify_disposable_environment', 'verify_disposable_signature',
            'read_disposable_targets', 'read_target'},
        'owner_week_native_plan': {'load_bound_plan', 'composition'},
        'owner_week_full_timer_binding': {'build_composition', 'commands', 'read_holds', 'original_admission'},
        'owner_week_full_login': {'prepare', 'read_observation', 'serve', 'verify', 'verify_live', 'check_history',
            'request', 'exchange', 'terminal_gate', 'persisted_ack', 'close'},
        'owner_week_full_login_protocol': {'signature_verify', 'sign', 'validate_live'},
        'owner_week_login_contract': {'__init__', 'run_child', 'read', 'check', 'verify_readback', 'close', 'write_new'},
        'owner_week_login_systemd_probe': {'capture', 'properties', 'typed'},
        'owner_week_timer_coordination': {'ordered_rebind', 'remaining', 'verify_restored'},
        'owner_week_durable_ledger': {'read', 'write', 'inspect_operation', 'inspect_locked'},
        'owner_week_command_acceptance': {'__init__', 'verify'},
        'owner_week_successor': {'legacy_components'},
        'subprocess': {'run', 'communicate', 'wait'},
        'json': {'loads'},
    }
    local = threading.local()
    write_lock = threading.Lock()
    code_selected = {}
    sequence = itertools.count(1)
    def profile(frame, event, argument):
        code = frame.f_code
        if event.startswith('c_'):
            if argument is not os.fsync:
                return
            name, entering = 'os.fsync', event == 'c_call'
        else:
            if event not in ('call', 'return'):
                return
            if code not in code_selected:
                module = frame.f_globals.get('__name__', '').rsplit('.', 1)[-1]
                code_selected[code] = (code.co_name in selected.get(module, ()) or
                    code.co_name in selected.get(Path(code.co_filename).stem, ()) or
                    code.co_name in ('remote_json', 'remote', 'qualify', '_source_proofs', 'fresh') and
                    Path(code.co_filename).name.startswith(('fc_', 'owner_week_')))
            if not code_selected[code]:
                return
            name, entering = Path(code.co_filename).name + ':' + code.co_name, event == 'call'
        stack = getattr(local, 'stack', None)
        if stack is None:
            stack = local.stack = []
        timestamp = time.monotonic_ns()
        if entering:
            values = frame.f_locals
            binding = dict(stack[-1]['binding']) if stack else {}
            for key in ('stage', 'index', 'role', 'node'):
                value = values.get(key)
                if type(value) in (str, int):
                    binding[key] = value
            command = values.get('command')
            if command is not None and type(getattr(command, 'stage', None)) is str:
                binding.update(stage=command.stage, command_sha256=core.digest(core.canonical(asdict(command))))
            for key in ('stage_intent', 'intent', 'plan', 'config'):
                value = values.get(key)
                if type(value) is dict:
                    for field in ('operation', 'stage', 'index'):
                        if type(value.get(field)) in (str, int):
                            binding[field] = value[field]
            program = values.get('program')
            if type(program) is str:
                binding['program_sha256'] = core.digest(program.encode())
            stack.append(dict(scope='DIAGNOSTIC_NOT_AUTHORITY', pid=os.getpid(), thread=threading.get_ident(),
                span=next(sequence), parent=stack[-1]['span'] if stack else None, name=name,
                started_monotonic_ns=timestamp, binding=binding))
        elif stack:
            record = stack.pop()
            record['finished_monotonic_ns'] = timestamp
            if name.endswith(':evaluate'):
                record['historical'] = frame.f_locals.get('historical', False)
            if name.endswith((':resource_readback', ':pending_resource_readback')):
                record['resource_freshness'] = frame.f_locals.get('freshness_diagnostic')
            if name.endswith(':boundary'):
                record['prepared_boundary'] = {key: frame.f_locals.get(key) for key in
                    ('prepared_reason', 'prepared_age_ns', 'prepared_wall_age')}
            if (name.endswith(':inspect_locked') and type(argument) is dict and 'effective' in argument and
                    any(value['name'].endswith(':boundary') or value['name'].endswith(':collect_boundary')
                        for value in stack)):
                record['dispatch_state'] = dict(sha256=core.digest(core.canonical(argument)),
                    intents=len(argument['intents']), results=len(argument['results']),
                    effective=list(argument['effective']), unknown=list(argument['unknown']),
                    resolutions=len(argument['resolutions']))
            if name.endswith(':refresh_readbacks'):
                values = frame.f_locals
                record['readback_refresh'] = dict(pending=values.get('pending'),
                    requested_indexes=[index for index, _ in values.get('readings', ())],
                    accepted_indexes=[value['index'] for value in (argument or ())
                        if value['evaluation']['outcome'] == 'APPLIED'],
                    completed=type(argument) is list)
            if 'dispatch_state' in record or 'readback_refresh' in record:
                dispatch_intent = getattr(frame.f_locals.get('self'), 'stage_intent', None)
                if type(dispatch_intent) is dict:
                    record['dispatch_binding'] = {key: dispatch_intent.get(key) for key in
                        ('operation', 'stage', 'plan_sha256', 'admission_sha256')}
            raw = core.canonical(record) + b'\n'
            with write_lock:
                written = os.write(descriptor, raw)
                core.require(written == len(raw), 'NATIVE_TIMING_SHORT_WRITE')
    previous, previous_threads = sys.getprofile(), threading.getprofile()
    try:
        threading.setprofile(profile)
        sys.setprofile(profile)
        yield
    finally:
        sys.setprofile(previous)
        threading.setprofile(previous_threads)
        os.close(descriptor)


def run_native_executor(filename):
    with native_execution_timing(filename):
        return _run_native_executor(filename)


def _run_native_executor(filename):
    from scripts import owner_week_operator_approval as approval
    from scripts import owner_week_production_contract as contract
    executor = native_executor_request(filename)
    preboot = executor.native_preboot()
    technical = executor.authorization.configuration.value.get('technical_pre_switch', False)
    result = executor.continue_native_execution(technical=True) if technical else executor.continue_native_execution()
    if result.get('continuation') == 'INDEPENDENT_RESOLUTION_REQUIRED':
        return dict(scope=approval.DISPOSABLE_SCOPE, status='UNKNOWN', replay='FORBIDDEN',
                    operation=executor.candidate.value['operation'], production_effects=False)
    if technical:
        sandbox.require(result.get('technical_complete') is True, 'ISSUANCE_NATIVE_TECHNICAL_INCOMPLETE')
        terminal = result['state']['effective_terminals'][contract.adapter.STAGES.index('SWITCH_CONSUMERS')]
        return dict(scope=approval.DISPOSABLE_SCOPE, status='NATIVE_TECHNICAL_COMPLETE_NOT_QUALIFIED',
            operation=executor.candidate.value['operation'], preboot=preboot,
            native_switch=terminal['native_switch'],
            collection_started_monotonic_ns=executor.inventory['collector']['local_clock']['started_monotonic_ns'],
            production_effects=False, physical_qualification=False, natural_renewal_acceptance=False)
    proof = executor.read_native_generation(expected_scope=approval.DISPOSABLE_SCOPE)
    return dict(scope=approval.DISPOSABLE_SCOPE, status='NATIVE_CHAIN_ACCEPTED',
        operation=executor.candidate.value['operation'], generation_readback=proof,
        preboot=preboot, physical_qualification='REQUIRES_EXTERNAL_REPORT_AND_RECOVERY_GATES', production_effects=False)


def read_native_executor(filename, *, next_boundary=False):
    from scripts import owner_week_operator_approval as approval
    from scripts import owner_week_production_backend as backend
    filename = Path(filename).absolute()
    bound = issuance.core.binding(filename)
    sandbox.require(os.geteuid() != 0 and bound['uid'] == os.geteuid() and bound['mode'] == 0o600 and
        filename.is_relative_to(Path.home()), 'NATIVE_READER_PRIVATE_INPUT')
    value = json.loads(issuance.core.read_bound(filename, bound))
    sandbox.require(value['scope'] == approval.DISPOSABLE_SCOPE and value['production_effects'] is False,
                    'NATIVE_READER_DISPOSABLE_ONLY')
    config = value['configuration']
    runtime.verify_capsule('/opt/fc-source', config['source_capsule'])
    executor = backend.StageExecutor.from_native_context(Path(value['ledger_root']), config['operation'])
    sandbox.require(type(executor.authorization) is approval.DisposableApprovalRequest and
        executor.authorization.configuration.value == config, 'NATIVE_READER_CONTEXT_CHANGED')
    observation = executor.read_native_generation_observation()
    previous, proof = executor.native_predecessor_from_observation(observation, expected_scope=approval.DISPOSABLE_SCOPE)
    state, dispatches = executor.generation_prefix()
    commands = {stage: dispatch.inspect() for stage, dispatch in dispatches.items()}
    switch = commands['SWITCH_CONSUMERS']['resolutions'][-1]['evaluation']['facts']['switch']
    result = dict(scope=approval.DISPOSABLE_SCOPE, operation=config['operation'], proof=proof,
        predecessor=dict(origin=previous.origin, descriptor=previous.descriptor.value,
            plan_sha256=previous.plan_sha256, evidence_sha256=previous.evidence_sha256),
        observation=observation, stage_ledger=state, command_ledgers=commands, switch=switch, context=executor.native_context(),
        reader=dict(pid=os.getpid(), starttime=sandbox.process_start(os.getpid()), boot_id=boot(),
            source_sha256=issuance.core.digest(Path(__file__).read_bytes()), observed_at=time.time()),
        production_authorization=False, read_only=True)
    if next_boundary:
        from scripts import owner_week_preflight as preflight
        from scripts import owner_week_production_contract as contract
        created = int(time.time())
        operation = 'recovery-' + time.strftime('%Y%m%d-%H%M%S', time.gmtime(created)) + '-' + os.urandom(4).hex()
        ports = dict(nl1=53212, nl2=53196)
        generation = issuance.core.prepare_generation(previous.descriptor.value, created, operation, ports)
        evidence = Path(value['ledger_root']) / 'next-week-fresh-preflight'
        evidence.mkdir(mode=0o700)
        live = preflight.collect_authenticated(previous.descriptor.value, generation, value['tools'],
            executor.native.successor_root, value['login_source'], evidence)
        candidate = contract.issue_candidate(previous, created, operation, ports, live.value['RU']['units'],
            value['tools'], executor.native.successor_root)
        inventory = contract.bind_collector_inventory(live.value, candidate, previous)
        admission = contract.issue_offline_admission(candidate, inventory, previous, live, int(time.time()),
            value['tools'], executor.native.successor_root)
        original = observation['receipt']['material']['material']
        health = live.value['health']
        sandbox.require(health['operation_id'] != original['operation_id'] and
            health['operation_id'] == proof['current_material']['material']['operation_id'] and
            proof['current_material']['crl_sequence'] > observation['receipt']['material']['crl_sequence'],
            'ISSUANCE_NATIVE_NEXT_WEEK_REQUIRES_INTERMEDIATE_RENEWAL')
        result['next_week'] = dict(scope=approval.DISPOSABLE_SCOPE, candidate=candidate.value,
            inventory=inventory, admission=admission.value, predecessor_receipt_sha256=proof['receipt_sha256'],
            creation_health_operation=original['operation_id'], fresh_health_operation=health['operation_id'],
            production_authorization=False, effects_executed=False)
        sandbox.save(evidence / 'next-week-readiness.json', result['next_week'])
    artifact = Path(value['ledger_root']) / ('native-readback-' + os.urandom(8).hex() + '.json')
    native_initial_file(artifact, result)
    receipt = executor.native.successor_root / 'accepted-native.json'
    def reference(path):
        return dict(path=str(path), sha256=issuance.core.binding(path)['sha256'], bytes=path.stat().st_size)
    return dict(scope=result['scope'], operation=result['operation'], reader=result['reader'], switch=switch,
        accepted_generation=proof['accepted_generation'], receipt_sha256=proof['receipt_sha256'],
        current_material=proof['current_material'], lineage=proof['lineage'],
        predecessor_origin=previous.origin, production_authorization=False, read_only=True,
        artifacts=dict(reader=reference(artifact), receipt=reference(receipt)),
        next_week=None if not next_boundary else dict(
            operation=result['next_week']['candidate']['operation'], effects_executed=False,
            creation_health_operation=result['next_week']['creation_health_operation'],
            fresh_health_operation=result['next_week']['fresh_health_operation']))


def native_read_artifact(filename, record, offset):
    from scripts import owner_week_login_sandbox as login
    native_fixture_guard()
    filename = Path(filename)
    sandbox.require(filename.parent == login.HOME / 'native' and filename.resolve() == filename,
                    'ISSUANCE_NATIVE_RUNNER_PATH')
    value = issuance.read(filename)
    root = Path(value['ledger_root'])
    path = Path(record['path'])
    sandbox.require(path.resolve() == path and (path == root / 'native-plan/accepted-native.json' or
        path.parent == root and re.fullmatch(r'native-readback-[a-f0-9]{16}\.json', path.name)),
        'ISSUANCE_NATIVE_ARTIFACT_SCOPE')
    binding = issuance.core.binding(path)
    sandbox.require(binding['uid'] == login.UID and binding['mode'] == 0o600 and
        binding['sha256'] == record['sha256'] and path.stat().st_size == record['bytes'] and
        0 < record['bytes'] <= 32 * 1024**2 and type(offset) is int and 0 <= offset < record['bytes'],
        'ISSUANCE_NATIVE_ARTIFACT_BINDING')
    raw = issuance.core.read_bound(path, binding)[offset:offset + 65536]
    return dict(offset=offset, data=base64.b64encode(raw).decode(),
        next_offset=offset + len(raw) if offset + len(raw) < record['bytes'] else None,
        sha256=record['sha256'])


def native_observation_binding(configuration):
    spec = marker()
    sandbox.require(sandbox.guest_boundary() == 'RU' and configuration['fixture_operation'] == spec['operation'] and
                    configuration['scope'] == 'DISPOSABLE_NATIVE_QUALIFICATION_ONLY' and
                    configuration['consumer']['operation'] == configuration['operation'], 'ISSUANCE_NATIVE_OBSERVATION_SCOPE')
    native_observation_root(configuration['operation'])
    runtime.verify_capsule('/opt/fc-source', configuration['source_capsule'])
    sandbox.require(configuration['consumer']['candidate_sha256'] == configuration['candidate_sha256'] and
                    configuration['consumer']['native_plan_sha256'] == configuration['native_plan_sha256'],
                    'ISSUANCE_NATIVE_OBSERVATION_BINDING')
    audit = Path('/root/fc-mesh-route-' + configuration['operation'])
    sandbox.require(audit.resolve() == audit and audit.is_dir() and audit.stat().st_uid == 0 and
                    stat.S_IMODE(audit.stat().st_mode) == 0o700, 'ISSUANCE_NATIVE_AUDIT_CUSTODY')
    operation = issuance.read(audit / 'route-operation-intent.json')
    installation = issuance.read(audit / 'route-install-intent.json')
    consumer = issuance.read(audit / 'consumers/manifest.json')
    native_observation_inputs(configuration, operation, installation, consumer)
    return audit / 'consumers'


def native_observation_inputs(configuration, operation, installation, consumer):
    sandbox.require(all(value['operation'] == configuration['operation'] and
                        value['plan_sha256'] == configuration['native_plan_sha256']
                        for value in (operation, installation, consumer)) and
                    operation['paths']['sockets'] == configuration['consumer']['sockets'], 'ISSUANCE_NATIVE_INSTALLED_PLAN')
    sandbox.require(
                    consumer['files'][consumer['roots']['root'] + '/ssh']['sha256'] == configuration['consumer']['wrapper_sha256'],
                    'ISSUANCE_NATIVE_INSTALLED_CARRIER')


def start_native_observation(configuration):
    native_observation_binding(configuration)
    root = native_observation_root(configuration['operation'])
    root.parent.mkdir(mode=0o700, exist_ok=True)
    root.mkdir(mode=0o700)
    sandbox.save(root / 'start.intent.json', dict(operation=configuration['operation'], replay='FORBIDDEN'))
    sandbox.save(root / 'configuration.json', configuration)
    reference = references.start(configuration['operation'], timeout=LIMIT, root=root)
    arguments = ['/usr/bin/python3.14', '-B', '/opt/fc-source/scripts/owner_week_issuance_execution.py',
                 '--native', configuration['operation']]
    with (root / 'monitor.log').open('xb') as output:
        subprocess.Popen(arguments, stdin=subprocess.DEVNULL, stdout=output, stderr=output, start_new_session=True)
    observed = wait_file(root / 'issuance-monitor.ready.json', timeout=15)
    result = dict(references=reference, monitor=observed, ready_monotonic_ns=time.monotonic_ns())
    sandbox.save(root / 'ready.json', result)
    return result


def finish_native_observation(configuration):
    audit = native_observation_binding(configuration)
    root = native_observation_root(configuration['operation'])
    sandbox.require(configuration == issuance.read(root / 'configuration.json'),
                    'ISSUANCE_NATIVE_OBSERVATION_CHANGED')
    ready = issuance.read(root / 'ready.json')
    transaction = issuance.read(runtime.ROOT / 'coordinator/transaction.json')
    sandbox.require(transaction['operation_id'].startswith('scheduled-') and transaction['state'] == 'COMMITTED' and
                    transaction['commit_decided'] is True, 'ISSUANCE_NATIVE_TRANSACTION_UNFINISHED')
    stopped = root / 'issuance-monitor.stop.json'
    if stopped.exists():
        sandbox.require(issuance.read(stopped) == ready['monitor']['identity'], 'ISSUANCE_NATIVE_STOP_CHANGED')
    else:
        sandbox.save(stopped, ready['monitor']['identity'])
    timeline = wait_file(root / 'issuance-monitor.result.json', timeout=30)
    sandbox.require(timeline['status'] == 'PASS' and timeline['identity'] == ready['monitor']['identity'],
                    'ISSUANCE_NATIVE_MONITOR_INCOMPLETE')
    release_path = root / 'timer-observer-release.ack.json'
    if not release_path.exists():
        sandbox.require(not (root / 'timer-observer-release.intent.json').exists(), 'ISSUANCE_NATIVE_REFERENCE_RELEASE_UNKNOWN')
        references.release(root=root)
    released = issuance.read(release_path)
    sandbox.require(released['identity'] == ready['references']['identity'] and released['exited'] is True and
                    released['referenced'] == [] and not (root / 'timer-observer.sock').exists(),
                    'ISSUANCE_NATIVE_REFERENCE_NOT_RELEASED')
    report = dict(sandbox_operation=configuration['operation'], operation=transaction['operation_id'],
        initial_snapshots=dict(RU=dict(boot_id=ready['monitor']['initial']['boot_id'])),
        activations=[dict(ready_monotonic_ns=ready['ready_monotonic_ns'])], timer_observation=timeline,
        runtime_processes=timeline['runtime_processes'], process_journal=timeline['process_journal'],
        process_lifecycle=timeline['process_lifecycle'])
    record = {key: configuration[key] for key in ('scope', 'operation', 'candidate_sha256', 'native_plan_sha256',
                                                'admission_sha256', 'restore_intent_sha256', 'sources')}
    record.update(schema='fc-native-scheduled-process-evidence-v1', report=report)
    destination = audit / 'native-issuance-evidence.json'
    if destination.exists():
        sandbox.require(destination.read_bytes() == issuance.core.canonical(record), 'ISSUANCE_NATIVE_EVIDENCE_CHANGED')
    else:
        sandbox.save(destination, record)
    return record


def inspect_native_observation(configuration):
    native_observation_binding(configuration)
    root = native_observation_root(configuration['operation'])
    sandbox.require(configuration == issuance.read(root / 'configuration.json'), 'ISSUANCE_NATIVE_OBSERVATION_CHANGED')
    ready = issuance.read(root / 'ready.json')
    identity = ready['monitor']['identity']
    sandbox.require(identity['boot'] == boot() and sandbox.process_start(identity['pid']) == identity['starttime'],
                    'ISSUANCE_NATIVE_MONITOR_LOST')
    sandbox.require(not any((root / name).exists() for name in ('issuance-monitor.failure.json',
        'issuance-monitor.finalization-failure.json', 'issuance-monitor.result.json')),
        'ISSUANCE_NATIVE_MONITOR_FAILED_OR_STOPPED')
    remaining = LIMIT - (time.monotonic_ns() - ready['ready_monotonic_ns']) / 1000000000
    sandbox.require(0 < remaining <= LIMIT, 'ISSUANCE_NATIVE_OBSERVATION_WINDOW_EXPIRED')
    baseline = issuance.read(root / 'issuance-monitor.ready.json')['baseline_operation']
    transaction = issuance.read(runtime.ROOT / 'coordinator/transaction.json')
    current = transaction['operation_id']
    sandbox.require(current.startswith('scheduled-') and transaction['state'] not in ('ABORTED', 'FAILED'),
                    'ISSUANCE_NATIVE_SCHEDULE_FAILED')
    service = unit_snapshot()['units'][RENEWAL]
    sandbox.require(service['ActiveState'] != 'failed', 'ISSUANCE_NATIVE_RENEWAL_SERVICE_FAILED')
    completed = service['ActiveState'] == 'inactive' and service['MainPID'] == '0' and service['Result'] == 'success'
    return dict(read_only=True, operation=configuration['operation'], baseline_operation=baseline,
        current_operation=current, remaining_seconds=remaining,
        state='COMMITTED_NEW_TRANSACTION' if completed and current != baseline and transaction['state'] == 'COMMITTED' and
            transaction['commit_decided'] is True else 'WAITING_FOR_NATURAL_ISSUANCE')


def observation_refusal(reason, name):
    primary = 'UNAVAILABLE'
    try:
        filename = TEST / 'issuance-monitor.failure.json'
        if filename.stat().st_size < 8192:
            candidate = issuance.read(filename)['reason']
            if type(candidate) is str and re.fullmatch('[A-Z][A-Z0-9_]{0,127}', candidate):
                primary = candidate
    except (OSError, ValueError, KeyError, TypeError):
        pass
    raise ValueError(reason + ':' + name + ':primary=' + primary + ':issuance-evidence')


def observation_health():
    ready = issuance.read(TEST / 'issuance-observation.ack.json')
    for name in ('observer', 'monitor'):
        if (TEST / ('issuance-' + name + '.result.json')).exists():
            observation_refusal('ISSUANCE_OBSERVER_EARLY_EXIT', name)
    for name in ('route', 'monitor'):
        identity = ready[name]['identity']
        try:
            alive = sandbox.process_start(identity['pid']) == identity['starttime'] and identity['boot'] == boot()
        except (OSError, ValueError, IndexError):
            alive = False
        if not alive:
            observation_refusal('ISSUANCE_OBSERVER_LOST', name)
    references.request()
    return ready


def diagnostic_snapshot():
    before = time.monotonic_ns()
    answer = sandbox.run(['systemctl', 'show', *UNITS, '--no-pager', '-p', ','.join(FIELDS)], timeout=3)
    values = {}
    for paragraph in answer.stdout.decode().strip().split('\n\n'):
        entry = dict(line.split('=', 1) for line in paragraph.splitlines() if '=' in line)
        if entry.get('Id') in UNITS:
            values[entry['Id']] = {name: entry[name] for name in FIELDS if name in entry}
    return dict(scope='UNCONFIRMED_DIAGNOSTIC_ONLY', before_monotonic_ns=before,
                monotonic_ns=time.monotonic_ns(), boot_id=boot(), units=values)


def evidence_export(role):
    result = dict(records=journal_records(), files={}, file_manifest={})
    filenames = set(TEST.glob('issuance-*.json')) | {TEST / ('issuance-monitor.' + suffix + '.json')
        for suffix in ('ready', 'result', 'stop', 'failure', 'finalization-failure')} | {TEST / 'issuance-lifecycle.raw.json'}
    remaining = EXPORT_TOTAL_LIMIT
    for filename in sorted(filenames):
        entry = dict(state='READ_UNKNOWN')
        result['file_manifest'][filename.name] = entry
        try:
            with filename.open('rb') as source:
                before = os.fstat(source.fileno())
                entry['bytes'] = before.st_size
                if before.st_size > EVIDENCE_HASH_LIMIT:
                    entry.update(reason='HASH_READ_BOUND', sha256=None)
                    continue
                digest = hashlib.sha256()
                raw = bytearray()
                include = before.st_size < EXPORT_FILE_LIMIT and before.st_size <= remaining
                for block in iter(lambda: source.read(65536), b''):
                    digest.update(block)
                    if include:
                        raw.extend(block)
                    sandbox.require(source.tell() <= EVIDENCE_HASH_LIMIT, 'EVIDENCE_READ_BOUND')
                after = os.fstat(source.fileno())
                sandbox.require((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
                                'EVIDENCE_CHANGED_DURING_READ')
            entry['sha256'] = digest.hexdigest()
            if include:
                result['files'][filename.name] = json.loads(raw)
                remaining -= len(raw)
                entry['state'] = 'PRESENT'
            else:
                entry.update(state='OMITTED_FROM_EXPORT', reason='FILE_SIZE_LIMIT' if before.st_size >= EXPORT_FILE_LIMIT
                             else 'EXPORT_TOTAL_LIMIT')
        except FileNotFoundError:
            entry['state'] = 'ABSENT_ON_DISK'
        except Exception as error:
            entry['error'] = failure_detail(error, 'evidence_read')
    if role == 'RU':
        diagnostic = dict(outcome='UNKNOWN', acceptance=False, replay='FORBIDDEN')
        result['observation_diagnostics'] = diagnostic
        try:
            diagnostic['snapshot'] = diagnostic_snapshot()
        except Exception as error:
            diagnostic['snapshot_error'] = failure_detail(error, 'diagnostic_snapshot')
        try:
            filename = runtime.ROOT / 'coordinator/transaction.json'
            sandbox.require(filename.stat().st_size < EXPORT_FILE_LIMIT, 'DIAGNOSTIC_TRANSACTION_BOUND')
            transaction = issuance.read(filename)
            diagnostic['transaction'] = {name: transaction[name] for name in ('operation_id', 'state', 'commit_decided')}
        except Exception as error:
            diagnostic['transaction_error'] = failure_detail(error, 'diagnostic_transaction')
    return result


def finish_observation():
    ready = observation_health()
    sandbox.save(TEST / 'issuance-observer.stop.json', dict(identity=ready['route']['identity']))
    sandbox.save(TEST / 'issuance-monitor.stop.json', ready['monitor']['identity'])
    route = wait_file(TEST / 'issuance-observer.result.json', timeout=15)
    timer = wait_file(TEST / 'issuance-monitor.result.json', timeout=30)
    sandbox.require(route['status'] == timer['status'] == 'PASS', 'ISSUANCE_OBSERVATION_FAILED')
    for identity in (route['identity'], timer['identity']):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            try:
                waited, wait_status = os.waitpid(identity['pid'], os.WNOHANG)
                if waited == identity['pid']:
                    sandbox.require(wait_status == 0, 'ISSUANCE_OBSERVER_EXIT_STATUS')
                    break
            except ChildProcessError:
                sandbox.require(not Path('/proc/' + str(identity['pid'])).exists(), 'ISSUANCE_OBSERVER_NOT_REAPED')
                break
            time.sleep(.025)
        else:
            raise ValueError('ISSUANCE_OBSERVER_NOT_EXITED')
    held = references.request()
    return dict(route=route, timer=dict(timer, references=ready['references'], held=held,
                held_monotonic_ns=time.monotonic_ns(), monitors_exited=True), ready=ready)


def journal_records():
    return {path.name: issuance.read(path) for path in runtime.JOURNAL.glob('*.json')}


def publisher_ready(role, initial, *, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        snapshot = validator.snapshot_role(role)
        state = snapshot['publisher']
        sandbox.require(state['ActiveState'] != 'failed', 'ISSUANCE_PUBLISHER_FAILED')
        if state['ActiveState'] == 'active' and snapshot['directory'] != initial:
            return dict(snapshot=snapshot, confirmed_at=time.monotonic_ns())
        time.sleep(.1)
    raise TimeoutError('ISSUANCE_PUBLISHER_NOT_CURRENT')


def window(action, role):
    sandbox.require(role in ('NL1', 'NL2'), 'ISSUANCE_NL_WINDOW')
    records = journal_records()
    hashes = {name: issuance.core.digest(issuance.core.canonical(value)) for name, value in records.items()}
    if action == 'open':
        once('receiver-window', dict(operation=marker()['operation']))
        sandbox.require(not any(name.endswith('.intent.json') for name in records), 'ISSUANCE_PREWINDOW_EFFECT')
        result = dict(role=role, operation=marker()['operation'], boot_id=boot(), started_at=time.time(), started_monotonic_ns=time.monotonic_ns(),
                      initial_record_count=len(records), initial_records=hashes)
        sandbox.save(TEST / 'issuance-window.json', result)
        return result
    result = issuance.read(TEST / 'issuance-window.json')
    sandbox.require(all(hashes.get(name) == digest for name, digest in result['initial_records'].items()),
                    'ISSUANCE_BASELINE_CHANGED')
    result.update(stopped_at=time.time(), stopped_monotonic_ns=time.monotonic_ns(), final_records=hashes)
    sandbox.save(TEST / 'issuance-window-closed.json', result)
    return dict(window=result, records=records)


def predecessor():
    sandbox.require(not (TEST / 'issuance-observation.intent.json').exists(), 'ISSUANCE_PREDECESSOR_INSIDE_WINDOW')
    spec = issuance.read(TEST / 'old.json')
    runtime.native.imports()
    from production_transport import snapshot_command
    from scripts.owner_week_combined_runtime import trace_dispatch
    result = {}
    for node in sandbox.GATEWAYS:
        chain = sandbox.route_chain(spec, node, 'old')
        route = dict(key=runtime.native.KEY, known_hosts=runtime.native.HOSTS,
                     target='family-restricted@' + sandbox.GATEWAYS[node])
        argv = snapshot_command(route)
        proxy = '/usr/bin/python3.14 -B /opt/fc-source/scripts/owner_week_service_sandbox.py --proxy ' + spec['paths']['sockets'][node]
        argv[1:1] = ['-o', 'ProxyCommand=' + proxy]
        traced = trace_dispatch('old', node, lambda: sandbox.run(argv,
            data=issuance.core.canonical(dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT'))))
        answer = traced['result']
        sandbox.require(bool(json.loads(answer.stdout)), 'ISSUANCE_PREDECESSOR_EMPTY')
        result[node] = dict(chain=chain, dispatch=traced['dispatch'], response_sha256=issuance.core.digest(answer.stdout),
                            returncode=answer.returncode)
    sandbox.save(TEST / 'issuance-predecessor.json', result)
    return result


def native_consumer_units(load_specification, http_specification):
    from scripts import owner_week_adapter as adapter
    from scripts import owner_week_load_sandbox as load
    from scripts import owner_week_http_sandbox as http
    result = {}
    for consumer, specification in (('load', load_specification), ('http', http_specification)):
        core = issuance.core
        properties = specification['properties']
        core.require('ExecStart' not in properties and properties['User'] in (('fc-load',) if consumer == 'load' else ('', 'root')),
                     'ISSUANCE_NATIVE_INITIAL_CONSUMER_IDENTITY')
        if consumer == 'http':
            identity = specification['installed_metadata']['identity']
            core.require(identity['Uid'] == identity['Gid'] == [0, 0, 0, 0] and set(identity['Groups']) <= {0} and
                properties['Group'] in ('', 'root'), 'ISSUANCE_NATIVE_INITIAL_CONSUMER_IDENTITY')
        lines = ['[Unit]', 'Description=Disposable initial ' + consumer + ' consumer', '[Service]', 'Restart=no']
        for name, value in properties.items():
            if name in ('EnvironmentFiles', 'SystemCallFilter'):
                core.require(value in (None, '', '~'), 'ISSUANCE_NATIVE_INITIAL_CONSUMER_PROPERTY')
            elif value is not None:
                lines.append(name + '=' + value)
        if consumer == 'load':
            command = ['/usr/bin/python3.14', '-I', '-B', load.MONITOR, load.CONFIG]
        else:
            http.environment_files(specification['installed_metadata'])
            command = [str(http.ROOT / 'venv/bin/python'), '-I', '-B', str(http.ARCHIVE),
                       '--port', '18086', '--capture-gate', str(http.ARCHIVE.parent / 'gate')]
            lines += ['KillMode=mixed', 'KillSignal=SIGTERM', 'SendSIGKILL=no', 'TimeoutStopSec=infinity']
        lines.append('ExecStart=' + shlex.join(command))
        override = base64.b64decode(specification['transition']['override_b64'], validate=True)
        core.require(core.digest(override) == specification['transition']['sha256'],
                     'ISSUANCE_NATIVE_INITIAL_CONSUMER_OVERRIDE')
        result[adapter.UNITS[consumer]] = dict(definition='\n'.join(lines) + '\n', override=override.decode())
    return result


def native_initial_grant_specs(public_keys):
    from scripts import owner_week_load_sandbox as load
    from scripts import owner_week_http_sandbox as http
    core = issuance.core
    core.require(set(public_keys) == {'root', 'load', 'http'}, 'ISSUANCE_NATIVE_INITIAL_KEY_SET')
    commands = dict(root='/usr/bin/python3.14 -I -B /opt/fc-source/scripts/owner_week_issuance_runtime.py',
        load='/usr/bin/cat ' + load.BASE + '/snapshot/snapshot.json',
        http='/usr/bin/python3 ' + str(http.AWG / 'awg-gateway.py') + ' register')
    specifications = []
    for role, command in commands.items():
        words = public_keys[role].strip().split()
        core.require(len(words) in (2, 3) and words[0] == 'ssh-ed25519', 'ISSUANCE_NATIVE_INITIAL_PUBLIC_KEY')
        blob = base64.b64decode(words[1], validate=True)
        core.require(len(blob) == 51 and blob[:19] == b'\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20',
                     'ISSUANCE_NATIVE_INITIAL_PUBLIC_KEY')
        fingerprint = hashlib.sha256(blob).hexdigest()
        path = '/var/lib/family-connect-restricted/.ssh/authorized_keys' if role == 'root' else '/root/.ssh/authorized_keys'
        specifications.append(dict(path=path, command=command, fingerprint=fingerprint))
    core.require(len({value['fingerprint'] for value in specifications}) == 3, 'ISSUANCE_NATIVE_INITIAL_DUPLICATE_KEY')
    return {role: copy.deepcopy(specifications) for role in ('NL1', 'NL2')}


def native_initial_seed_documents(template, observation, public_keys, owner, local, login_source):
    from scripts import owner_week_generation as generation
    core = issuance.core
    core.require(template['scope'] == 'DISPOSABLE_INITIAL_INSTALLATION_TEMPLATE_ONLY' and
                 template['accepted_generation'] is False and template['production_credentials'] == [] and
                 observation['read_only'] is True and observation['accepted_generation'] is False,
                 'ISSUANCE_NATIVE_INITIAL_SEED_SCOPE')
    carriers = core.validate_carriers(copy.deepcopy(observation['carriers']))
    core.require(carriers['operation'] == template['operation'] and carriers['roots'] == template['carrier_roots'] and
                 carriers['load_view'] == template['load_view'] and
                 core.helper_hashes(carriers) == template['approved_helpers'], 'ISSUANCE_NATIVE_INITIAL_SEED_CARRIERS')
    core.require(core.digest(login_source) == core.LOGIN_SOURCE_SHA256, 'ISSUANCE_NATIVE_INITIAL_LOGIN_SOURCE')
    functions = [ast.get_source_segment(login_source.decode(), node) for node in ast.parse(login_source).body
        if isinstance(node, ast.FunctionDef) and node.name in ('require', 'read_file', 'usable_agent')]
    core.require(len(functions) == 3, 'ISSUANCE_NATIVE_INITIAL_AGENT_FUNCTIONS')
    agent = ('import hashlib\nimport os\nfrom pathlib import Path\nimport stat\nimport subprocess\n\n' +
             '\n\n'.join(functions) + '\n').encode()
    core.require(owner['schema'] == 1 and owner['role'] == 'owner' and
                 owner['issued_at'] == template['created_at'] and owner['expires_at'] == template['forward_expires_at'] and
                 owner['ports'] == [template['ports'][node] for node in core.NODES] and
                 owner['host'] == 'root@185.251.89.19' and owner['ssh_port'] == 22,
                 'ISSUANCE_NATIVE_INITIAL_SEED_OWNER')
    core.require(owner['key'] == local['public_identity_binding'] and owner['pins'] == local['pins_binding'] and
                 owner['ssh'] == local['ssh_binding'] and
                 local['owner_config_input']['sha256'] == core.digest(core.canonical(owner)),
                 'ISSUANCE_NATIVE_INITIAL_SEED_BINDINGS')
    root = Path(local['root'])
    core.require(root.is_absolute() and local['owner_config_input']['path'] == str(root / 'owner-package/owner.json'),
                 'ISSUANCE_NATIVE_INITIAL_SEED_ROOT')
    grant_specs = native_initial_grant_specs(public_keys)
    plan = dict(schema='fc-owner-disposable-initial-installation-v1', execution_authorization='NONE',
        scope='OFFLINE_RENDERING_SEED_ONLY', accepted_generation=False, production_credentials=[],
        operation=template['operation'], created_at=template['created_at'], expires_at=template['expires_at'],
        forward_expires_at=template['forward_expires_at'], paths=template['paths'], runtime=template['runtime'],
        carriers=carriers, grant_specs=grant_specs, local=local, successor=dict(bundle=template['helper_bundle']),
        source_sha256=template['helper_source_sha256'])
    if observation.get('runtime_bindings') is not None:
        plan['disposable_runtime'] = observation['runtime_bindings']
    previous = dict(operation=template['operation'], plan_sha256=core.digest(core.canonical(plan)),
        created_at=template['created_at'], expires_at=template['expires_at'],
        forward_expires_at=template['forward_expires_at'], ports=template['ports'], paths=template['paths'],
        owner=owner, runtime=template['runtime'], carriers=carriers, approved_helpers=template['approved_helpers'],
        destinations=dict(zip(core.NODES, owner['targets'])), agent_module_b64=base64.b64encode(agent).decode(),
        agent_module_sha256=core.digest(agent), grant_specs=grant_specs, simulation_only=True,
        acceptance_scope=generation.DISPOSABLE_BASELINE, rendering_only=True, accepted_generation=False,
        accepted_evidence_sha256=core.digest(core.canonical(observation)))
    if plan.get('disposable_runtime') is not None:
        from scripts import owner_week_native_plan as native
        from scripts import owner_week_production_contract as contract
        previous['disposable_runtime'] = plan['disposable_runtime']
        native.disposable_runtime_profile(contract.Predecessor(contract.FrozenDocument.freeze(previous),
            previous['plan_sha256'], previous['accepted_evidence_sha256'], (previous['operation'],),
            'OFFLINE_ACCEPTED_GENERATION'))
    core.validate_destinations(previous)
    return dict(scope='OFFLINE_RENDERING_SEED_ONLY', accepted_generation=False, production_authorization=False,
        plan=plan, rendering_seed=dict(descriptor=previous, plan_sha256=previous['plan_sha256'],
            evidence_sha256=previous['accepted_evidence_sha256'], lineage=[previous['operation']],
            origin='OFFLINE_ACCEPTED_GENERATION'))


def native_initial_readback_source(original, ports):
    from scripts import owner_week_native_plan as native
    core = issuance.core
    core.require(set(ports) == set(core.NODES) and len(set(ports.values())) == 2 and
                 all(type(port) is int and 1024 < port < 65536 for port in ports.values()),
                 'ISSUANCE_NATIVE_INITIAL_READBACK_PORTS')
    source = native.replace_once(original, "'carrier-plan.private.json'", "'initial-consumers/manifest.json'")
    for node, before in (('nl1', '48212'), ('nl2', '48196')):
        core.require(before in source, 'ISSUANCE_NATIVE_INITIAL_PORT_PREIMAGE')
        source = re.sub(r'\b' + before + r'\b', str(ports[node]), source)
    observation = r'''
import shlex
audit=carrier_path.parent
staged_path=audit/'initial-carriers.json';bound_path=audit/'initial-bindings.json'
stage=json.loads(secure_read(staged_path));installed=json.loads(secure_read(bound_path))
require(old['operation']==P['expected_operation'] and old['plan_sha256']==P['expected_plan_sha256'],'INITIAL_SCOPE')
for receipt in (stage,installed):
 require(receipt['operation']==old['operation'] and receipt['plan_sha256']==old['plan_sha256'] and
  receipt['manifest_sha256']==binding(carrier_path)['sha256'] and receipt['accepted_generation'] is False,'INITIAL_RECORD_SCOPE')
 require(receipt['boot_id']==Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'INITIAL_BOOT_CHANGED')
require(stage['result']=='INITIAL_CARRIERS_OBSERVED' and installed['result']=='INITIAL_BINDINGS_OBSERVED','INITIAL_NOT_TRANSITION_ACCEPTANCE')
for entry in stage['load_view_files']:require(binding(entry['path'])==entry,'INITIAL_LOAD_VIEW_CHANGED')
for unit,entry in stage['dropin_bindings'].items():
 require(binding(entry['path'])==entry and entry['path'] in shlex.split(unit_state(unit,['DropInPaths'])['DropInPaths']),'INITIAL_DROPIN_CHANGED')
for unit in ('family-connect-server-load.service','family-connect-friends-http-candidate.service'):
 require(units[unit]['ActiveState']=='active' and int(units[unit]['MainPID'])>0 and
  units[unit]['InvocationID']==installed['units'][unit]['InvocationID'],'INITIAL_DAEMON_CHANGED')
predecessor=dict(operation=old['operation'],plan_sha256=old['plan_sha256'],expires_at=old['expires_at'],
 audit=P['old_audit'],consumer_manifest_binding=binding(carrier_path),consumer_manifest_sha256=binding(carrier_path)['sha256'],
 consumer_staged_binding=binding(staged_path),consumers_rebound_binding=binding(bound_path),
 load_view=old['load_view'],load_view_files=stage['load_view_files'],dropin_bindings=stage['dropin_bindings'],
 initial_installation=True,accepted_generation=False)
print(json.dumps(dict(prestate=result,predecessor=predecessor,
 carriers=dict(plan_binding=binding(carrier_path),files=files,roots=P['carrier_roots']),
 boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),observed_monotonic_ns=time.monotonic_ns())))
'''
    source = native.replace_once(source,
        "print(json.dumps(dict(prestate=result,carriers=dict(plan_binding=binding(carrier_path),files=files,roots=P['carrier_roots']))))",
        observation)
    compile(source, '<disposable-initial-readback>', 'exec')
    return source


def collect_native_initial_inputs(previous, candidate, tools, seed_root, evidence, configuration):
    from scripts import owner_week_operator_approval as approval
    core = issuance.core
    core.require(configuration['scope'] == approval.DISPOSABLE_SCOPE and
                 previous.origin == 'OFFLINE_ACCEPTED_GENERATION' and
                 previous.descriptor.value.get('rendering_only') is True and
                 previous.descriptor.value['accepted_generation'] is False, 'ISSUANCE_NATIVE_INITIAL_RENDERING_ONLY')
    boundary = subprocess.run(['/usr/bin/python3', '-I', '-c', approval.DISPOSABLE_READBACK],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=15,
        env={'PATH': '/usr/bin:/bin', 'LANG': 'C'})
    approval.verify_disposable_network(json.loads(boundary.stdout), configuration['targets']['RU'],
                                      configuration['authority_sha256'], int(time.time()))
    plan = issuance.read(Path(seed_root) / 'plan.json')
    core.require(core.digest(core.canonical(plan)) == previous.plan_sha256 and
                 plan['scope'] == 'OFFLINE_RENDERING_SEED_ONLY' and plan['accepted_generation'] is False,
                 'ISSUANCE_NATIVE_INITIAL_PLAN_CHANGED')
    route, unused_services, unused_verifier = core.legacy_components(tools)
    frozen, unused_consumers, unused_renewal, unused_root = route.load_components(plan['successor']['bundle'])
    source = native_initial_readback_source(frozen.READ_RU, candidate.value['generation']['ports'])
    old = previous.descriptor.value
    started = time.monotonic_ns()
    ru = frozen.remote_json(plan, 'RU', source, dict(old_audit=old['paths']['audit'], carrier_roots=old['carriers']['roots'],
        owner_config=old['owner'], runtime_sha256=old['runtime']['sha256'], socket_parent='/run/fc-mesh-owner-control-20261202',
        expected_operation=old['operation'], expected_plan_sha256=previous.plan_sha256), timeout=30, evidence_dir=evidence)
    result = {'RU': ru}
    for role in ('NL1', 'NL2'):
        result[role] = frozen.remote_json(plan, role, frozen.READ_NL,
            dict(operation=ru['prestate']['transaction']['operation_id'], specs=old['grant_specs'][role]),
            timeout=30, evidence_dir=evidence)
    core.require(time.monotonic_ns() - started < 120_000_000_000, 'ISSUANCE_NATIVE_INITIAL_COLLECTION_EXPIRED')
    return result


def read_native_initial_carriers(template, *, filesystem=Path('/')):
    core = issuance.core
    core.require(template['scope'] == 'DISPOSABLE_INITIAL_INSTALLATION_TEMPLATE_ONLY' and
                 template['accepted_generation'] is False and template['production_credentials'] == [],
                 'ISSUANCE_NATIVE_INITIAL_TEMPLATE_SCOPE')
    core.require(set(template['carrier_roots']) == {'root', 'load', 'http'} and
                 len(set(template['carrier_roots'].values())) == 3, 'ISSUANCE_NATIVE_INITIAL_CARRIER_ROOTS')
    core.require(Path(template['load_view']).parent == Path('/opt/apps/family_connect/server-load') and
                 Path(template['load_view']).name == 'owner-control-view-' + template['operation'],
                 'ISSUANCE_NATIVE_INITIAL_LOAD_VIEW_PATH')
    files, configs, view = {}, {}, {}
    for role, parent in template['carrier_roots'].items():
        core.require(Path(parent).parent == Path('/var/lib/fc-profile-control') and
                     template['operation'] in Path(parent).name, 'ISSUANCE_NATIVE_INITIAL_CARRIER_PATH')
        names = ('carrier.pyz', 'route.json', 'ssh') if role == 'http' else (
            'owner_control_ssh.py', 'owner_control_stream.py', 'route.json', 'ssh')
        directory = filesystem / parent.lstrip('/')
        core.require(directory.resolve() == directory and directory.is_dir() and
                     {path.name for path in directory.iterdir()} == set(names), 'ISSUANCE_NATIVE_INITIAL_FILE_SET')
        for name in names:
            path = directory / name
            observed = core.binding(path)
            core.require(observed['uid'] == observed['gid'] == 0 and observed['mode'] in (0o644, 0o755),
                         'ISSUANCE_NATIVE_INITIAL_FILE_OWNER')
            raw = core.read_bound(path, observed)
            spelling = parent + '/' + name
            files[spelling] = dict(observed, path=spelling, bytes_b64=base64.b64encode(raw).decode())
            if name == 'route.json':
                configs[role] = json.loads(raw)
            if role == 'load':
                view_path = Path(template['load_view']) / Path(parent).name / name
                actual_view_path = filesystem / str(view_path).lstrip('/')
                core.require(actual_view_path.parent.resolve() == actual_view_path.parent,
                             'ISSUANCE_NATIVE_INITIAL_LOAD_VIEW_PATH')
                view_observed = core.binding(actual_view_path)
                core.require(all(view_observed[field] == observed[field] for field in ('uid', 'gid', 'mode', 'sha256')),
                             'ISSUANCE_NATIVE_INITIAL_LOAD_VIEW_CHANGED')
                view[str(view_path)] = dict(view_observed, path=str(view_path))
    carriers = dict(schema='fc-consumer-recovery-v1', operation=template['operation'],
        issued_at=template['created_at'], expires_at=template['expires_at'], roots=template['carrier_roots'],
        load_view=template['load_view'], files=files, configs=configs)
    core.validate_carriers(carriers)
    core.require(core.helper_hashes(carriers) == template['approved_helpers'], 'ISSUANCE_NATIVE_INITIAL_HELPER_CHANGED')
    for role, config in configs.items():
        core.require(config['issued_at'] == template['created_at'] and config['expires_at'] == template['expires_at'],
                     'ISSUANCE_NATIVE_INITIAL_CARRIER_WINDOW')
        wrapper = base64.b64decode(files[template['carrier_roots'][role] + '/ssh']['bytes_b64'], validate=True)
        core.require(wrapper.count(core.digest(core.canonical(config)).encode()) == 1,
                     'ISSUANCE_NATIVE_INITIAL_WRAPPER_BINDING')
    return dict(carriers=carriers, load_view_files=view, read_only=True, accepted_generation=False)


def native_initial_routes():
    role, specification = native_fixture_guard()
    sandbox.require(role == 'RU', 'ISSUANCE_RU_ONLY')
    old = issuance.read(TEST / 'old.json')
    template = issuance.read('/opt/fc-native/initial-template.json')
    sandbox.require(all(template[name] == old[name] for name in ('operation', 'ports', 'paths', 'expires_at')),
                    'ISSUANCE_NATIVE_INITIAL_TEMPLATE_BINDING')
    runtime.native.imports()
    from production_transport import snapshot_command
    once('native-initial-routes', dict(operation=old['operation'], scope=specification['scope'],
        request='READ_ONLY_SECURITY_SNAPSHOT', scheduled_issuance=False))
    observations = {}
    for node in issuance.core.NODES:
        route = dict(key=runtime.native.KEY, known_hosts=runtime.native.HOSTS,
                     target='family-restricted@' + sandbox.GATEWAYS[node])
        proxy = ['/usr/bin/python3.14', '-I', '-B', '/opt/fc-source/scripts/owner_week_service_sandbox.py',
                 '--proxy', old['paths']['sockets'][node]]
        command = snapshot_command(route)
        command[1:1] = ['-o', 'ProxyCommand=' + shlex.join(proxy)]
        answer = sandbox.run(command, timeout=20,
            data=issuance.core.canonical(dict(schema=1, operation='READ_ONLY_SECURITY_SNAPSHOT')))
        sandbox.require(len(answer.stdout) <= 65536, 'ISSUANCE_NATIVE_INITIAL_ROUTE_RESPONSE_SIZE')
        value = json.loads(answer.stdout)
        sandbox.require(set(value) == {'schema', 'profile', 'directory'} and value['schema'] == 1 and
            type(value['profile']) is dict and 'private_key' not in value['profile'],
            'ISSUANCE_NATIVE_INITIAL_ROUTE_RESPONSE')
        socket_state = sandbox.unit_state(old['paths']['socket_units'][node])
        proxy_state = sandbox.unit_state(old['paths']['proxy_units'][node])
        sandbox.require(socket_state['ActiveState'] == 'active' and
            socket_state['Listen'] == old['paths']['sockets'][node] + ' (Stream)' and
            socket_state['Triggers'].split() == [old['paths']['proxy_units'][node]] and
            proxy_state['ActiveState'] == 'active' and int(proxy_state['MainPID']) > 0 and
            proxy_state['InvocationID'] and re.findall(r'127\.0\.0\.1:[0-9]+', proxy_state['ExecStart']) ==
            ['127.0.0.1:' + str(old['ports'][node])], 'ISSUANCE_NATIVE_INITIAL_ROUTE_NOT_ACTIVE')
        observations[node] = dict(socket=socket_state, proxy=proxy_state, command=command,
            response_sha256=issuance.core.digest(answer.stdout), observed_monotonic_ns=time.monotonic_ns())
    result = dict(scope=specification['scope'], operation=old['operation'], observations=observations,
        boot_id=boot(), result='INITIAL_READ_ONLY_ROUTE_OBSERVATIONS', accepted_generation=False,
        scheduled_issuance=False, production_authorization=False)
    sandbox.save(TEST / 'issuance-native-initial-routes.result.json', result)
    return result


def validate_native_initial_units(previous, states):
    from scripts import owner_week_adapter as adapter
    from scripts import owner_week_preflight as preflight
    timers = {name.replace('.service', '.timer') for name in (RENEWAL, DIRECTORY)}
    expected = set(adapter.UNITS.values()) | timers | set(previous['paths']['proxy_units'].values())
    sandbox.require(set(states) == expected and all(state['Id'] == name and state['LoadState'] == 'loaded'
        for name, state in states.items()), 'ISSUANCE_NATIVE_INITIAL_UNIT_SET')
    sandbox.require(all(states[name]['ActiveState'] == 'inactive' and states[name]['SubState'] == 'dead'
        for name in timers | {RENEWAL, DIRECTORY}) and all(states[name]['MainPID'] == '0'
        for name in (RENEWAL, DIRECTORY)) and all('MainPID' not in states[name] or states[name]['MainPID'] == '0'
        for name in timers),
        'ISSUANCE_NATIVE_INITIAL_SCHEDULE_ALREADY_STARTED')
    preflight.validate_bindings(previous, {name: state for name, state in states.items() if name not in timers})


def observe_native_initial_consumers():
    from scripts import owner_week_adapter as adapter
    from scripts import owner_week_load_sandbox as load
    from scripts import owner_week_http_sandbox as http
    sandbox.require(sandbox.guest_boundary() == 'RU', 'ISSUANCE_RU_ONLY')
    marker()
    specification = issuance.read(TEST / 'native-executor.json')
    sandbox.require(specification['scope'] == 'DISPOSABLE_NATIVE_QUALIFICATION_ONLY' and
                    specification['production_credentials'] == [], 'ISSUANCE_NATIVE_INITIAL_SCOPE')
    runtime.verify_capsule('/opt/fc-source', issuance.read(TEST / 'source-manifest.json'))
    template = issuance.read('/opt/fc-native/initial-template.json')
    old = issuance.read(TEST / 'old.json')
    sandbox.require(all(template[name] == old[name] for name in ('operation', 'expires_at', 'paths', 'ports')) and
                    template['created_at'] == old['issued_at'] and
                    template['runtime']['sha256'] == old['runtime_sha256'], 'ISSUANCE_NATIVE_INITIAL_TEMPLATE_BINDING')
    result = read_native_initial_carriers(template)
    names = [*adapter.UNITS.values(), RENEWAL.replace('.service', '.timer'), DIRECTORY.replace('.service', '.timer')]
    names += list(template['paths']['proxy_units'].values())
    properties = 'Id,LoadState,ActiveState,SubState,MainPID,InvocationID,ControlGroup,ExecStart,FragmentPath,DropInPaths,BindPaths,BindReadOnlyPaths'
    states, definitions = {}, {}
    for name in names:
        raw = sandbox.run(['systemctl', 'show', name, '--no-pager', '-p', properties]).stdout.decode()
        state = dict(line.split('=', 1) for line in raw.splitlines() if '=' in line)
        sandbox.require(state['LoadState'] == 'loaded' and state['Id'] == name, 'ISSUANCE_NATIVE_INITIAL_UNIT_MISSING')
        states[name] = state
        paths = [state['FragmentPath'], *shlex.split(state['DropInPaths'])]
        sandbox.require(all(paths) and len(paths) == len(set(paths)), 'ISSUANCE_NATIVE_INITIAL_DEFINITION_PATHS')
        definitions[name] = {path: dict(binding=dict(path=path, **issuance.core.binding(path)), bytes_b64=base64.b64encode(
            issuance.core.read_bound(path, issuance.core.binding(path))).decode()) for path in paths}
    validate_native_initial_units(dict(carriers=result['carriers'], paths=template['paths']), states)
    for consumer, entrypoint in (('load', load.MONITOR), ('http', str(http.ARCHIVE))):
        state = states[adapter.UNITS[consumer]]
        sandbox.require(state['ActiveState'] == 'active' and int(state['MainPID']) > 0 and state['InvocationID'],
                        'ISSUANCE_NATIVE_INITIAL_DAEMON_INACTIVE')
        command = Path('/proc', state['MainPID'], 'cmdline').read_bytes().split(b'\0')
        sandbox.require(entrypoint.encode() in command and b'--client' not in command,
                        'ISSUANCE_NATIVE_INITIAL_DAEMON_ENTRYPOINT')
    result.update(scope='DISPOSABLE_INITIAL_RESOURCE_OBSERVATION_ONLY', units=states, definitions=definitions,
        operation=template['operation'], boot_id=boot(), observed_monotonic_ns=time.monotonic_ns(),
        template_binding=dict(path='/opt/fc-native/initial-template.json',
            **issuance.core.binding('/opt/fc-native/initial-template.json')), production_authorization=False,
        grant_specs=native_initial_grant_specs(issuance.read('/opt/fc-native/consumer-public-keys.json')))
    return result


def publish_native_initial_catalog(seed_filename):
    from scripts import owner_week_login_sandbox as login
    core = issuance.core
    observed = observe_native_initial_consumers()
    filename = Path(seed_filename).absolute()
    core.require(filename.name == 'plan.json' and filename.is_relative_to(login.HOME / 'native') and
                 filename.parent.resolve() == filename.parent and not filename.is_symlink(),
                 'ISSUANCE_NATIVE_INITIAL_SEED_LOCATION')
    bound = dict(path=str(filename), **core.binding(filename))
    core.require(bound['uid'] == bound['gid'] == login.UID and bound['mode'] in (0o400, 0o600),
                 'ISSUANCE_NATIVE_INITIAL_SEED_CUSTODY')
    plan = json.loads(core.read_bound(filename, bound))
    core.require(plan['schema'] == 'fc-owner-disposable-initial-installation-v1' and
                 plan['scope'] == 'OFFLINE_RENDERING_SEED_ONLY' and plan['accepted_generation'] is False and
                 plan['execution_authorization'] == 'NONE' and plan['production_credentials'] == [],
                 'ISSUANCE_NATIVE_INITIAL_SEED_SCOPE')
    template = issuance.read('/opt/fc-native/initial-template.json')
    core.require(all(plan[name] == template[name] for name in ('operation', 'created_at', 'expires_at',
        'forward_expires_at', 'paths', 'runtime')) and plan['local']['root'] == str(filename.parent) and
        plan['carriers'] == observed['carriers'] and plan['grant_specs'] == observed['grant_specs'],
        'ISSUANCE_NATIVE_INITIAL_SEED_CHANGED')
    audit = Path(template['paths']['audit'])
    metadata = audit.lstat()
    core.require(audit.resolve() == audit and stat.S_ISDIR(metadata.st_mode) and
                 metadata.st_uid == metadata.st_gid == 0 and stat.S_IMODE(metadata.st_mode) == 0o700,
                 'ISSUANCE_NATIVE_INITIAL_AUDIT_OWNER')
    directory = audit / 'initial-consumers'
    core.require(not os.path.lexists(directory), 'ISSUANCE_NATIVE_INITIAL_CATALOG_EXISTS_NO_REPLAY')
    dropins = {}
    from scripts import owner_week_adapter as adapter
    for unit in adapter.UNITS.values():
        overrides = [entry['binding'] for path, entry in observed['definitions'][unit].items()
                     if path.endswith('/route.conf')]
        core.require(len(overrides) == 1, 'ISSUANCE_NATIVE_INITIAL_OVERRIDE_SCOPE')
        dropins[unit] = overrides[0]
    once('native-initial-catalog', dict(seed_binding=bound, operation=template['operation'],
        observed_sha256=core.digest(core.canonical(observed)), scope='INITIAL_INSTALLATION_NOT_ACCEPTED_GENERATION'))
    directory.mkdir(mode=0o700)
    manifest = dict(observed['carriers'], plan_sha256=bound['sha256'])
    stamp = dict(operation=template['operation'], plan_sha256=bound['sha256'],
        manifest_sha256=core.digest(core.canonical(manifest)), boot_id=observed['boot_id'],
        observed_monotonic_ns=observed['observed_monotonic_ns'], accepted_generation=False)
    sandbox.save(directory / 'manifest.json', manifest)
    sandbox.save(directory / 'initial-carriers.json', dict(stamp, result='INITIAL_CARRIERS_OBSERVED',
        load_view_files=list(observed['load_view_files'].values()), dropin_bindings=dropins))
    sandbox.save(directory / 'initial-bindings.json', dict(stamp, result='INITIAL_BINDINGS_OBSERVED',
        units=observed['units'], definitions=observed['definitions']))
    confirmed = observe_native_initial_consumers()
    core.require(dict(path=str(filename), **core.binding(filename)) == bound and all(confirmed[field] == observed[field]
                 for field in ('carriers', 'load_view_files', 'units', 'definitions', 'grant_specs', 'boot_id')),
                 'ISSUANCE_NATIVE_INITIAL_CHANGED_DURING_PUBLICATION')
    return dict(scope='INITIAL_INSTALLATION_NOT_ACCEPTED_GENERATION', operation=template['operation'],
        plan_sha256=bound['sha256'], accepted_generation=False, production_authorization=False,
        files={path.name: dict(path=str(path), **core.binding(path)) for path in directory.iterdir()})


def native_initial_primitive(name):
    import ast
    core = issuance.core
    core.require(name in ('ROUTE_CLEANUP', 'GRANT_CLEANUP', 'VERIFY_RU', 'VERIFY_GRANTS'),
                 'ISSUANCE_NATIVE_INITIAL_PRIMITIVE')
    route, unused_services, unused_verifier = core.legacy_components('/opt/fc-native/tools')
    path = Path('/opt/fc-native/frozen/fc_route_recovery.py')
    raw = core.read_bound(path, dict(core.binding(path), sha256=route.COMPONENT_HASHES[path.name]))
    values = [ast.literal_eval(node.value) for node in ast.parse(raw).body if isinstance(node, ast.Assign) and
        len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and node.targets[0].id == name]
    core.require(len(values) == 1 and type(values[0]) is str, 'ISSUANCE_NATIVE_INITIAL_PRIMITIVE_SHAPE')
    compile(values[0], '<initial-pinned-primitive>', 'exec')
    return values[0]


def native_initial_file(path, value, mode=0o600):
    from scripts import owner_week_production_backend as backend
    path = Path(path).absolute()
    issuance.core.require(mode in (0o400, 0o600) and path.parent.resolve() == path.parent,
                          'ISSUANCE_NATIVE_INITIAL_FILE_SCOPE')
    raw = value if type(value) is bytes else issuance.core.canonical(value)
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        backend.write_file(descriptor, path.name, raw)
        os.chmod(path.name, mode, dir_fd=descriptor, follow_symlinks=False)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    issuance.core.require(issuance.core.binding(path)['sha256'] == issuance.core.digest(raw),
                          'ISSUANCE_NATIVE_INITIAL_FILE_CHANGED')


def native_initial_plan_guard(plan, plan_sha256, role):
    core = issuance.core
    sandbox.require(sandbox.guest_boundary() == role, 'ISSUANCE_NATIVE_INITIAL_GUEST')
    marker()
    runtime.verify_capsule('/opt/fc-source', issuance.read(TEST / 'source-manifest.json'))
    scope = issuance.read(TEST / 'native-executor.json')
    core.require(scope['scope'] == 'DISPOSABLE_NATIVE_QUALIFICATION_ONLY' and scope['production_credentials'] == [],
                 'ISSUANCE_NATIVE_INITIAL_ONLY')
    template = issuance.read('/opt/fc-native/initial-template.json')
    core.require(core.digest(core.canonical(plan)) == plan_sha256 and
        plan['schema'] == 'fc-owner-disposable-initial-installation-v1' and
        plan['scope'] == 'OFFLINE_RENDERING_SEED_ONLY' and plan['accepted_generation'] is False and
        plan['production_credentials'] == [] and all(plan[name] == template[name] for name in
            ('operation', 'created_at', 'expires_at', 'forward_expires_at', 'paths', 'runtime')),
        'ISSUANCE_NATIVE_INITIAL_PLAN_CHANGED')
    core.require(plan['disposable_runtime'][role] == runtime.native_runtime_binding(role),
                 'ISSUANCE_NATIVE_INITIAL_RUNTIME_CHANGED')
    core.require(plan['created_at'] <= time.time() < plan['forward_expires_at'] - 300,
                 'ISSUANCE_NATIVE_INITIAL_WINDOW')
    return template


def native_initial_timer(unit, expires_at, source, audit):
    for suffix in ('.service', '.timer'):
        sandbox.require(sandbox.unit_state(unit + suffix)['LoadState'] == 'not-found',
                        'ISSUANCE_NATIVE_INITIAL_TIMER_EXISTS_NO_REPLAY')
    calendar = time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime(expires_at))
    command = ['systemd-run', '--quiet', '--unit=' + unit, '--on-calendar=' + calendar,
        '-p', 'Type=oneshot', '-p', 'UMask=0077', '/usr/bin/python3', '-I', '-B', str(source), str(audit)]
    sandbox.run(command)
    state = sandbox.unit_state(unit + '.timer')
    sandbox.require(state['ActiveState'] == 'active', 'ISSUANCE_NATIVE_INITIAL_TIMER_UNKNOWN')
    return dict(command=command, expires_at=expires_at, state=state)


def prepare_native_initial_expiry(plan, plan_sha256):
    core = issuance.core
    role = sandbox.guest_boundary()
    native_initial_plan_guard(plan, plan_sha256, role)
    audit = Path(plan['paths']['audit'] if role == 'RU' else plan['paths']['grants_audit'])
    stamp = dict(operation=plan['operation'], plan_sha256=plan_sha256, expires_at=plan['expires_at'],
        scope='DISPOSABLE_INITIAL_INSTALLATION_ONLY', accepted_generation=False,
        boot_id=boot(), observed_monotonic_ns=time.monotonic_ns())
    if role == 'RU':
        specification = issuance.read(TEST / 'old.json')
        core.require(specification['paths'] == plan['paths'] and
            (audit / 'initial-consumers/manifest.json').is_file(), 'ISSUANCE_NATIVE_INITIAL_ROUTE_REQUIRED')
        files = []
        for expected in specification['components'].values():
            actual = dict(path=expected['path'], **core.binding(expected['path']))
            core.require(actual['sha256'] == core.digest(base64.b64decode(expected['bytes_b64'], validate=True)) and
                (actual['uid'], actual['gid'], actual['mode']) == (0, 0, expected['mode']),
                'ISSUANCE_NATIVE_INITIAL_ROUTE_FILE_CHANGED')
            files.append(actual)
        sockets = {}
        for node, filename in plan['paths']['sockets'].items():
            value = Path(filename).lstat()
            core.require(stat.S_ISSOCK(value.st_mode) and
                (value.st_uid, value.st_gid, stat.S_IMODE(value.st_mode)) == (0, 982, 0o660),
                'ISSUANCE_NATIVE_INITIAL_SOCKET_CHANGED')
            sockets[node] = dict(path=filename, dev=value.st_dev, inode=value.st_ino,
                uid=value.st_uid, gid=value.st_gid, mode=stat.S_IMODE(value.st_mode))
        cleanup = native_initial_primitive('ROUTE_CLEANUP')
        intent = dict(stamp, forward_expires_at=plan['forward_expires_at'],
            unit_files=[entry for entry in files if entry['path'].startswith('/run/systemd/system/')],
            units=[*plan['paths']['socket_units'].values(), *plan['paths']['proxy_units'].values()])
        core.require(not any(os.path.lexists(audit / name) for name in
            ('route-install-intent.json', 'route_cleanup.py', 'initial-route.json')),
            'ISSUANCE_NATIVE_INITIAL_ROUTE_CATALOG_EXISTS_NO_REPLAY')
        once('native-initial-expiry', dict(stamp, cleanup_sha256=core.digest(cleanup.encode()), intent=intent))
        sandbox.save(audit / 'route-install-intent.json', intent)
        native_initial_file(audit / 'route_cleanup.py', cleanup.encode())
        timer = native_initial_timer(plan['paths']['expiry_base'], plan['forward_expires_at'],
            audit / 'route_cleanup.py', audit)
        config = issuance.read(Path(plan['paths']['guard_package']) / 'watchdog.json')
        result = dict(stamp, result='INITIAL_ROUTE_OBSERVED', package=plan['paths']['guard_package'],
            source_sha256=plan['runtime']['sha256'], config=config, config_sha256=core.digest(core.canonical(config)),
            files=files, sockets=sockets, expiry_timer=timer['state'])
        sandbox.save(audit / 'initial-route.json', result)
    else:
        from scripts import owner_week_issuance_images as images
        public = issuance.read('/opt/fc-native/consumer-public-keys.json')
        core.require(plan['grant_specs'] == native_initial_grant_specs(public), 'ISSUANCE_NATIVE_INITIAL_GRANT_SPECS')
        rows = images.native_initial_authorized_lines(public, plan['expires_at'])
        entries = []
        for filename, expected in rows.items():
            bound = core.binding(filename)
            raw = core.read_bound(filename, bound)
            actual = raw.decode().splitlines()
            core.require(all(actual.count(row) == 1 for row in expected), 'ISSUANCE_NATIVE_INITIAL_GRANT_ROW_UNKNOWN')
            owned = [core.digest(row.encode()) for row in expected if row.startswith('expiry-time=')]
            core.require(len(owned) * 2 == len(expected), 'ISSUANCE_NATIVE_INITIAL_GRANT_OWNERSHIP')
            entries.append(dict(path=filename, uid=bound['uid'], gid=bound['gid'], mode=bound['mode'],
                added_sha256=owned, baseline_sha256=bound['sha256'], bytes_b64=base64.b64encode(raw).decode()))
        core.require(not os.path.lexists(audit), 'ISSUANCE_NATIVE_INITIAL_GRANT_CATALOG_EXISTS_NO_REPLAY')
        cleanup = native_initial_primitive('GRANT_CLEANUP')
        result = dict(stamp, result='INITIAL_GRANTS_OBSERVED', entries=entries)
        once('native-initial-expiry', dict(stamp, cleanup_sha256=core.digest(cleanup.encode()), entries=entries))
        audit.mkdir(mode=0o700)
        sandbox.save(audit / 'grant-intent.json', dict(stamp, entries=entries))
        native_initial_file(audit / 'grant_cleanup.py', cleanup.encode())
        timer = native_initial_timer(plan['paths']['grant_expiry_base'], plan['expires_at'], audit / 'grant_cleanup.py', audit)
        sandbox.save(audit / 'initial-grants.json', result)
    return dict(stamp, record=result, timer=timer, cleanup_sha256=core.digest(cleanup.encode()),
        resource_binding=dict(path=str(audit / ('initial-route.json' if role == 'RU' else 'initial-grants.json')),
            **core.binding(audit / ('initial-route.json' if role == 'RU' else 'initial-grants.json'))))


def native_initial_user_command(arguments):
    from scripts import owner_week_login_sandbox as login
    return ['runuser', '-u', login.USER, '--', 'env', 'XDG_RUNTIME_DIR=/run/user/' + str(login.UID),
        'DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/' + str(login.UID) + '/bus',
        'SSH_AUTH_SOCK=' + login.AGENT, *arguments]


def native_initial_owner_unit(package, config_sha256):
    from scripts import owner_week_login_sandbox as login
    package = Path(package)
    command = ['/usr/bin/python3.14', '-I', '-B', str(package / 'continuity_transport.py'),
        '--config', str(package / 'owner.json'), '--sha256', config_sha256]
    return ('[Unit]\nDescription=Initial disposable finite OWNER\nRequires=fc-native-test-agent.service\n'
        'After=fc-native-test-agent.service\nStartLimitIntervalSec=0\n[Service]\nType=exec\n'
        'Environment=SSH_AUTH_SOCK=' + login.AGENT + '\nExecStart=' + shlex.join(command) + '\n'
        'Restart=on-failure\nRestartSec=5\nRestartPreventExitStatus=78\nUMask=0077\n'
        'KillMode=mixed\nSendSIGKILL=no\nTimeoutStopSec=infinity\n[Install]\nWantedBy=default.target\n')


def start_native_initial_owner(specification, configuration):
    from scripts import owner_week_login_sandbox as login
    core = issuance.core
    sandbox.require(sandbox.guest_boundary() == 'RU', 'ISSUANCE_RU_ONLY')
    marker()
    native = issuance.read(TEST / 'native-executor.json')
    core.require(native['scope'] == 'DISPOSABLE_NATIVE_QUALIFICATION_ONLY' and native['production_credentials'] == [] and
                 specification == issuance.read(TEST / 'old.json'), 'ISSUANCE_NATIVE_INITIAL_OWNER_SCOPE')
    runtime.verify_capsule('/opt/fc-source', issuance.read(TEST / 'source-manifest.json'))
    template = issuance.read('/opt/fc-native/initial-template.json')
    core.require(template['operation'] == specification['operation'] and template['paths'] == specification['paths'],
                 'ISSUANCE_NATIVE_INITIAL_TEMPLATE_BINDING')
    parent = login.HOME / 'native'
    metadata = parent.lstat()
    core.require(parent.resolve() == parent and stat.S_ISDIR(metadata.st_mode) and
                 metadata.st_uid == metadata.st_gid == login.UID and stat.S_IMODE(metadata.st_mode) == 0o700,
                 'ISSUANCE_NATIVE_INITIAL_OPERATOR_HOME')
    agent = Path(login.AGENT).lstat()
    core.require(stat.S_ISSOCK(agent.st_mode) and agent.st_uid == login.UID, 'ISSUANCE_NATIVE_INITIAL_OPERATOR_AGENT')
    root = parent / ('initial-fixture-' + template['operation'])
    core.require(not os.path.lexists(root), 'ISSUANCE_NATIVE_INITIAL_OWNER_EXISTS_NO_REPLAY')
    key, pins = login.HOME / 'identity.pub', login.HOME / 'native-known-hosts'
    owner = dict(configuration, key=dict(path=str(key), **core.binding(key)),
        pins=dict(path=str(pins), **core.binding(pins)), host='root@185.251.89.19')
    core.require(all(owner[name]['uid'] == login.UID and owner[name]['mode'] == 0o600 for name in ('key', 'pins')) and
                 owner['expires_at'] == template['forward_expires_at'] and owner['issued_at'] == template['created_at'] and
                 owner['ports'] == [template['ports'][node] for node in core.NODES], 'ISSUANCE_NATIVE_INITIAL_OWNER_BINDINGS')
    source = core.read_bound(owner['guard'], core.binding(owner['guard']))
    core.require(core.digest(source) == template['runtime']['sha256'] == specification['runtime_sha256'],
                 'ISSUANCE_NATIVE_INITIAL_RUNTIME_CHANGED')
    encoded = core.canonical(owner)
    unit = specification['paths']['owner_unit']
    package = root / 'owner-package'
    command = native_initial_user_command(['systemctl', '--user', 'start', unit])
    unit_file = login.HOME / '.config/systemd/user' / unit
    enablement = unit_file.parent / 'default.target.wants' / unit
    core.require(not any(os.path.lexists(path) for path in (unit_file, enablement)),
                 'ISSUANCE_NATIVE_INITIAL_OWNER_FOREIGN_UNIT')
    once('native-initial-owner', dict(operation=specification['operation'], root=str(root), command=command,
        scope='DISPOSABLE_INITIAL_INSTALLATION_ONLY', expires_at=owner['expires_at'], config_sha256=core.digest(encoded)))
    root.mkdir(mode=0o700)
    package.mkdir(mode=0o700)
    native_initial_file(package / 'owner.json', encoded, mode=0o400)
    native_initial_file(package / 'continuity_transport.py', source, mode=0o400)
    for path in (root, package, *package.iterdir()):
        os.chown(path, login.UID, login.UID)
    native_initial_file(unit_file, native_initial_owner_unit(package, core.digest(encoded)).encode())
    os.chown(unit_file, login.UID, login.UID)
    enablement.symlink_to('../' + unit)
    os.lchown(enablement, login.UID, login.UID)
    sandbox.run(native_initial_user_command(['systemctl', '--user', 'daemon-reload']))
    sandbox.run(command)
    deadline = time.monotonic() + 8
    sessions = Path(specification['paths']['audit']) / 'sessions'
    while not list(sessions.glob('*-attached.json')) and time.monotonic() < deadline:
        time.sleep(.1)
    core.require(len(list(sessions.glob('*-attached.json'))) == 1, 'ISSUANCE_NATIVE_INITIAL_SESSION_UNKNOWN')
    state = sandbox.run(native_initial_user_command(['systemctl', '--user', 'show', unit, '--no-pager',
        '-p', 'Id,MainPID,InvocationID,ActiveState,ExecStart'])).stdout.decode()
    result = dict(scope='DISPOSABLE_INITIAL_INSTALLATION_ONLY', operation=specification['operation'],
        unit_binding=dict(path=str(unit_file), **core.binding(unit_file)),
        enablement=dict(path=str(enablement), target=os.readlink(enablement), uid=enablement.lstat().st_uid),
        owner_unit=unit, config_binding=dict(path=str(package / 'owner.json'), **core.binding(package / 'owner.json')),
        source_binding=dict(path=str(package / 'continuity_transport.py'), **core.binding(package / 'continuity_transport.py')),
        state=state, accepted_generation=False)
    sandbox.save(TEST / 'native-initial-owner.result.json', result)
    return result


def prepare_native_initial_seed(runtime_bindings):
    from scripts import owner_week_login_sandbox as login
    core = issuance.core
    observed = observe_native_initial_consumers()
    current = runtime.native_runtime_binding('RU')
    core.require(runtime_bindings['RU'] == current, 'ISSUANCE_NATIVE_INITIAL_RUNTIME_CHANGED')
    observed['runtime_bindings'] = runtime_bindings
    template = issuance.read('/opt/fc-native/initial-template.json')
    public = issuance.read('/opt/fc-native/consumer-public-keys.json')
    parent = login.HOME / 'native'
    metadata = parent.lstat()
    core.require(parent.resolve() == parent and stat.S_ISDIR(metadata.st_mode) and
                 metadata.st_uid == metadata.st_gid == login.UID and stat.S_IMODE(metadata.st_mode) == 0o700,
                 'ISSUANCE_NATIVE_INITIAL_OPERATOR_HOME')
    agent = Path(login.AGENT).lstat()
    core.require(stat.S_ISSOCK(agent.st_mode) and agent.st_uid == login.UID,
                 'ISSUANCE_NATIVE_INITIAL_OPERATOR_AGENT')
    root = parent / ('initial-fixture-' + template['operation'])
    core.require(not os.path.lexists(root / 'plan.json') and (TEST / 'native-initial-owner.result.json').is_file(),
                 'ISSUANCE_NATIVE_INITIAL_OWNER_REQUIRED')
    key = login.HOME / 'identity.pub'
    pins = login.HOME / 'native-known-hosts'
    owner = dict(schema=1, role='owner', issued_at=template['created_at'], expires_at=template['forward_expires_at'],
        ports=[template['ports'][node] for node in core.NODES], ssh=dict(path='/usr/bin/ssh', **core.binding('/usr/bin/ssh')),
        key=dict(path=str(key), **core.binding(key)), pins=dict(path=str(pins), **core.binding(pins)),
        host='root@185.251.89.19', ssh_port=22, targets=[sandbox.GATEWAYS[node] + ':22' for node in core.NODES],
        guard=template['paths']['guard_package'] + '/continuity_transport.py',
        guard_config=template['paths']['guard_package'] + '/watchdog.json', interpreter='/usr/bin/python3.14')
    core.require(all(owner[name]['uid'] == login.UID and owner[name]['mode'] == 0o600 for name in ('key', 'pins')),
                 'ISSUANCE_NATIVE_INITIAL_OPERATOR_FILES')
    source = base64.b64decode(template['runtime']['source_b64'], validate=True)
    core.require(core.digest(source) == template['runtime']['sha256'] == core.binding(owner['guard'])['sha256'],
                 'ISSUANCE_NATIVE_INITIAL_RUNTIME_CHANGED')
    owner['guard_sha256'] = core.binding(owner['guard_config'])['sha256']
    package = root / 'owner-package'
    owner_binding = core.binding(package / 'owner.json')
    core.require(owner_binding['uid'] == owner_binding['gid'] == login.UID and owner_binding['mode'] == 0o400 and
                 core.read_bound(package / 'owner.json', owner_binding) == core.canonical(owner) and
                 core.read_bound(package / 'continuity_transport.py', core.binding(package / 'continuity_transport.py')) == source,
                 'ISSUANCE_NATIVE_INITIAL_OWNER_PACKAGE_CHANGED')
    login_source = Path('/opt/fc-native/login/fc_owner_autostart.py').read_bytes()
    core.require(core.digest(login_source) == core.LOGIN_SOURCE_SHA256, 'ISSUANCE_NATIVE_INITIAL_LOGIN_SOURCE')
    once('native-initial-seed', dict(operation=template['operation'], root=str(root),
        scope='OFFLINE_RENDERING_SEED_ONLY', accepted_generation=False,
        observed_sha256=core.digest(core.canonical(observed))))
    local = dict(root=str(root), agent_socket=login.AGENT, nl_admin_identity=str(login.HOME / '.ssh/id_ed25519'),
        owner_config_input=dict(path=str(package / 'owner.json'), **core.binding(package / 'owner.json')),
        ssh_binding=owner['ssh'], pins_binding=owner['pins'], public_identity_binding=owner['key'])
    documents = native_initial_seed_documents(template, observed, public, owner, local, login_source)
    for name, value in (('plan.json', documents['plan']),
                        ('plan.sha256', documents['rendering_seed']['plan_sha256'].encode()),
                        ('rendering-seed.json', documents)):
        native_initial_file(root / name, value, mode=0o400)
        os.chown(root / name, login.UID, login.UID)
    catalog = publish_native_initial_catalog(root / 'plan.json')
    return dict(scope='INITIAL_INSTALLATION_NOT_ACCEPTED_GENERATION', seed_root=str(root), catalog=catalog,
        plan=documents['plan'], plan_sha256=documents['rendering_seed']['plan_sha256'],
        rendering_seed_sha256=core.binding(root / 'rendering-seed.json')['sha256'], accepted_generation=False,
        production_authorization=False, effect_admission='NOT_GRANTED')


def prepare_native_initial_baseline(seed_filename, expiry_observations):
    from scripts import owner_week_login_sandbox as login
    core = issuance.core
    filename = Path(seed_filename).absolute()
    core.require(filename.name == 'plan.json' and filename.is_relative_to(login.HOME / 'native') and
        filename.resolve() == filename, 'ISSUANCE_NATIVE_INITIAL_BASELINE_PATH')
    bound = core.binding(filename)
    core.require(bound['uid'] == login.UID and bound['mode'] == 0o400, 'ISSUANCE_NATIVE_INITIAL_BASELINE_OWNER')
    plan = json.loads(core.read_bound(filename, bound))
    native_initial_plan_guard(plan, bound['sha256'], 'RU')
    core.require(set(expiry_observations) == {'RU', 'NL1', 'NL2'}, 'ISSUANCE_NATIVE_INITIAL_BASELINE_ROLES')
    actual = Path(plan['paths']['audit']) / 'initial-route.json'
    core.require(core.read_bound(actual, core.binding(actual)) == core.canonical(expiry_observations['RU']['record']),
                 'ISSUANCE_NATIVE_INITIAL_ROUTE_RECORD_CHANGED')
    root = filename.parent
    once('native-initial-baseline', dict(operation=plan['operation'], plan_sha256=bound['sha256'],
        scope='DISPOSABLE_INITIAL_NATIVE_INSTALLATION', evidence_sha256=core.digest(core.canonical(expiry_observations))))
    for role, value in expiry_observations.items():
        destination = root / ('initial-expiry-' + role + '.json')
        native_initial_file(destination, value, 0o400)
        os.chown(destination, login.UID, login.UID, follow_symlinks=False)
    program = "import json,sys,time;sys.path.insert(0,'/opt/fc-source');from scripts import owner_week_generation as generation;"
    program += "from scripts import owner_week_successor as core;"
    program += "previous,manifest=generation.seal_disposable_initial(sys.argv[1],'/opt/fc-native/tools',"
    program += "'/opt/fc-native/login/fc_owner_autostart.py',int(time.time()));"
    program += "print(json.dumps(dict(scope=manifest['acceptance_scope'],manifest_sha256=core.digest(core.canonical(manifest)),"
    program += "accepted_generation=False,production_authorization=False)))"
    answer = sandbox.run(native_initial_user_command(['/usr/bin/python3.14', '-I', '-B', '-c', program, str(root)]))
    result = json.loads(answer.stdout)
    core.require(result['manifest_sha256'] == core.binding(root / 'bootstrap-manifest.json')['sha256'] and
        result['accepted_generation'] is False, 'ISSUANCE_NATIVE_INITIAL_BASELINE_UNKNOWN')
    return dict(result, root=str(root), operation=plan['operation'])


def prepare_native_consumers():
    from scripts import owner_week_load_sandbox as load
    from scripts import owner_week_http_sandbox as http
    from scripts.owner_week_issuance_images import native_specification
    role = sandbox.guest_boundary()
    specification = native_specification(TEST)
    sandbox.require(specification is not None and os.geteuid() == 0, 'ISSUANCE_NATIVE_FIXTURE_ONLY')
    runtime.verify_capsule('/opt/fc-source', issuance.read(TEST / 'source-manifest.json'))
    once('native-initial-consumers', dict(role=role, scope='INITIAL_FIXTURE_NOT_ACCEPTED_GENERATION'))
    if role != 'RU':
        name = 'family-connect-server-load.service'
        configuration = Path(load.BASE) / 'native-snapshot.json'
        unit = Path('/run/systemd/system') / name
        sandbox.require(sandbox.unit_state(name, allow_missing=True)['LoadState'] == 'not-found' and
            not configuration.exists() and not unit.exists() and
            issuance.core.digest(Path(load.MONITOR).read_bytes()) == load.MONITOR_SHA,
            'ISSUANCE_NATIVE_INITIAL_SNAPSHOT_SCOPE')
        (Path(load.BASE) / 'snapshot').mkdir(mode=0o755)
        sandbox.put(configuration, issuance.core.canonical(load.native_snapshot_configuration(role)), 0o644)
        sandbox.put(unit, '[Service]\nUser=root\nRestart=no\nExecStart=' + shlex.join([
            '/usr/bin/python3.14', '-I', '-B', load.MONITOR, str(configuration)]) + '\n', 0o644)
        once('native-initial-snapshot-files', dict(configuration=sandbox.binding(configuration), unit=sandbox.binding(unit)))
        sandbox.run(['systemctl', 'daemon-reload'])
        sandbox.run(['systemctl', 'start', name])
        http.gateway_setup()
        path = Path(load.BASE) / 'snapshot/snapshot.json'
        deadline = time.monotonic() + 20
        while not path.exists() and time.monotonic() < deadline:
            time.sleep(.1)
        snapshot = issuance.read(path)
        sandbox.require(snapshot['gateway_id'] == 'nl-amsterdam-' + role[-1] and
                        0 <= time.time() - snapshot['observed_at'] < 20, 'ISSUANCE_NATIVE_SNAPSHOT_NOT_CURRENT')
        return dict(role=role, snapshot=snapshot, gateway=http.gateway_readback(),
                    monitor=sandbox.unit_state(name), snapshot_binding=sandbox.binding(path),
                    result='INITIAL_GATEWAY_REQUIRES_INDEPENDENT_BASELINE_READBACK')
    load_specification = issuance.read(TEST / 'load.json')
    http_specification = issuance.read(TEST / 'http.json')
    units = native_consumer_units(load_specification, http_specification)
    for unit in units:
        sandbox.require(sandbox.unit_state(unit, allow_missing=True)['LoadState'] == 'not-found' and
                        not Path('/run/systemd/system', unit).exists() and
                        not Path('/run/systemd/system', unit + '.d').exists(), 'ISSUANCE_NATIVE_INITIAL_UNIT_EXISTS')
    sandbox.run(['useradd', '-u', '994', '-g', '982', '-M', '-s', '/usr/sbin/nologin', 'fc-load'])
    sandbox.require(issuance.read(load.CONFIG) == load.native_monitor_configuration(),
                    'ISSUANCE_NATIVE_INITIAL_MONITOR_CONFIG')
    installed = {}
    for unit, rendered in units.items():
        path = Path('/run/systemd/system') / unit
        override = Path(str(path) + '.d/route.conf')
        sandbox.put(path, rendered['definition'], 0o644)
        sandbox.put(override, rendered['override'], 0o644)
        installed[unit] = dict(unit=sandbox.binding(path), override=sandbox.binding(override))
    once('native-initial-consumer-files', dict(installed=installed))
    sandbox.run(['systemctl', 'daemon-reload'])
    sandbox.run(['systemctl', 'start', *units])
    return dict(role=role, installed=installed, units={unit: sandbox.unit_state(unit) for unit in units},
                result='INITIAL_BINDINGS_STARTED_INDEPENDENT_BASELINE_READ_REQUIRED')


def native_fixture_guard():
    from scripts.owner_week_issuance_images import native_specification
    specification = native_specification(TEST)
    sandbox.require(specification is not None and os.geteuid() == 0, 'ISSUANCE_NATIVE_FIXTURE_ONLY')
    role = sandbox.guest_boundary()
    marker()
    runtime.verify_capsule('/opt/fc-source', issuance.read(TEST / 'source-manifest.json'))
    ephemeral = Path('/proc/sys/net/ipv4/ip_local_port_range').read_text().split()
    sandbox.require(len(ephemeral) == 2 and all(value.isdecimal() for value in ephemeral),
                    'ISSUANCE_NATIVE_EPHEMERAL_PORT_RANGE')
    lower, upper = map(int, ephemeral)
    sandbox.require(0 < lower <= upper <= 65535, 'ISSUANCE_NATIVE_EPHEMERAL_PORT_RANGE')
    route_ports = specification.get('route_ports')
    sandbox.require(type(route_ports) is dict and set(route_ports) == {'old', 'new'} and
                    all(type(value) is dict and set(value) == {'nl1', 'nl2'} for value in route_ports.values()),
                    'ISSUANCE_NATIVE_PORT_METADATA')
    if role == 'RU':
        sandbox.require(route_ports == {generation: issuance.read(TEST / (generation + '.json'))['ports']
                                       for generation in ('old', 'new')}, 'ISSUANCE_NATIVE_PORT_INPUT_CHANGED')
    ports = [port for generation in route_ports.values() for port in generation.values()]
    sandbox.require(all(type(port) is int and 0 < port <= 65535 and not lower <= port <= upper for port in ports),
                    'ISSUANCE_NATIVE_EPHEMERAL_PORT_OVERLAP')
    return role, specification


def native_login_ready():
    from scripts import owner_week_login_sandbox as login
    native_fixture_guard()
    manager = sandbox.unit_state('user@993.service', allow_missing=True)
    agent = sandbox.unit_state('fc-login-sshd.service')
    if manager.get('ActiveState') != 'active' or manager.get('MainPID', '0') == '0' or not Path(login.AGENT).exists():
        return dict(status='WAITING_FOR_PAM_USER_MANAGER_AND_AGENT', manager=manager, sshd=agent)
    metadata = Path(login.AGENT).lstat()
    sandbox.require(stat.S_ISSOCK(metadata.st_mode) and metadata.st_uid == login.UID,
                    'ISSUANCE_NATIVE_LOGIN_AGENT_OWNERSHIP')
    result = sandbox.run(native_initial_user_command(['/usr/bin/ssh-add', '-L']), check=False)
    if result.returncode == 1:
        return dict(status='WAITING_FOR_PAM_USER_MANAGER_AND_AGENT', manager=manager, sshd=agent)
    expected = b' '.join((login.HOME / 'identity.pub').read_bytes().split()[:2])
    sandbox.require(result.returncode == 0 and [b' '.join(line.split()[:2]) for line in result.stdout.splitlines()] == [expected],
                    'ISSUANCE_NATIVE_LOGIN_AGENT_FOREIGN_KEY')
    return dict(status='PAM_AND_TEST_AGENT_OBSERVED', pam=login.pam_observation(manager),
        agent=dict(uid=metadata.st_uid, inode=metadata.st_ino, device=metadata.st_dev), boot_id=boot())


def native_login_capture(filename, attempt):
    from scripts import owner_week_login_sandbox as login
    native_fixture_guard()
    filename = Path(filename)
    sandbox.require(type(attempt) is int and attempt in (1, 2) and filename.parent == login.HOME / 'native' and
        filename.resolve() == filename, 'ISSUANCE_NATIVE_LOGIN_CAPTURE_SCOPE')
    value = issuance.read(filename)
    operation = value['configuration']['operation']
    scheduled = unit_snapshot()
    if any(scheduled['units'][name]['MainPID'] != '0' for name in (RENEWAL, DIRECTORY)):
        return dict(status='WAITING_FOR_WRITER_DRAIN', scheduled=scheduled)
    ready = native_login_ready()
    sandbox.require(ready['status'] == 'PAM_AND_TEST_AGENT_OBSERVED', 'ISSUANCE_NATIVE_LOGIN_NOT_READY')
    plans = {label: issuance.read(Path(path) / 'plan.json') for label, path in
        (('old', value['predecessor_root']), ('new', str(Path(value['ledger_root']) / 'native-plan')))}
    initial = issuance.read(TEST / 'native-initial-owner.result.json')
    unit_binding = initial['unit_binding']
    sandbox.require(issuance.core.binding(unit_binding['path']) == {key: item for key, item in unit_binding.items() if key != 'path'},
                    'ISSUANCE_NATIVE_OLD_LOGIN_UNIT_CHANGED')
    link = initial['enablement']
    sandbox.require(Path(link['path']).is_symlink() and os.readlink(link['path']) == link['target'] and
        Path(link['path']).lstat().st_uid == link['uid'], 'ISSUANCE_NATIVE_OLD_LOGIN_ENABLEMENT_CHANGED')
    states, descriptors = {}, {}
    sandbox.require((operation, attempt) not in NATIVE_LOGIN_PIDFDS, 'ISSUANCE_NATIVE_LOGIN_CAPTURE_EXISTS')
    try:
        for label, plan in plans.items():
            name = plan['paths']['owner_unit']
            raw = sandbox.run(native_initial_user_command(['systemctl', '--user', 'show', name, '--no-pager',
                '-p', 'Id,MainPID,ActiveState,SubState,InvocationID,ControlGroup,ExecStart,NRestarts'])).stdout.decode()
            state = dict(line.split('=', 1) for line in raw.splitlines() if '=' in line)
            pid = int(state['MainPID'])
            if state['ActiveState'] in ('activating', 'inactive') or pid == 0:
                for descriptor in descriptors.values():
                    os.close(descriptor)
                return dict(status='WAITING_FOR_LOGIN_OWNERS', owner=label, unit=state)
            sandbox.require(state['Id'] == name and state['ActiveState'] == 'active' and pid > 1 and
                state['InvocationID'] and state['ControlGroup'].startswith('/user.slice/'), 'ISSUANCE_NATIVE_LOGIN_OWNER_NOT_RUNNING')
            start = sandbox.process_start(pid)
            descriptor = os.pidfd_open(pid)
            descriptors[label] = descriptor
            sandbox.require(sandbox.process_start(pid) == start and
                Path('/proc', str(pid)).stat().st_uid == login.UID, 'ISSUANCE_NATIVE_LOGIN_OWNER_PID_CHANGED')
            command = Path('/proc', str(pid), 'cmdline').read_bytes()
            matches = []
            for process in Path('/proc').iterdir():
                if not process.name.isdecimal():
                    continue
                try:
                    if process.stat().st_uid == login.UID and (process / 'cmdline').read_bytes() == command:
                        matches.append(int(process.name))
                except FileNotFoundError:
                    continue
            sandbox.require(command and matches == [pid], 'ISSUANCE_NATIVE_DUPLICATE_OWNER_PROCESS')
            states[label] = dict(unit=state, pid=pid, starttime=start, boot_id=boot(), operation=plan['operation'],
                matching_processes=matches, command_sha256=issuance.core.digest(command),
                expires_at=plan['forward_expires_at'], ports=plan['ports'], plan_sha256=issuance.core.digest(issuance.core.canonical(plan)))
        receipt = dict(scope=value['scope'], operation=operation, attempt=attempt, owners=states, pam=ready,
            scheduled=scheduled, initial_unit=initial['unit_binding'], initial_enablement=link,
            captured_at=time.time(), captured_monotonic_ns=time.monotonic_ns(), production_effects=False)
        sandbox.save(TEST / ('native-login-' + operation + '-capture-' + str(attempt) + '.json'), receipt)
        NATIVE_LOGIN_PIDFDS[(operation, attempt)] = descriptors
        return dict(status='LIVE_OWNERS_AND_PAM_CAPTURED', **receipt)
    except BaseException:
        for descriptor in descriptors.values():
            os.close(descriptor)
        raise


def native_login_closed(filename, attempt):
    from scripts import owner_week_login_sandbox as login
    native_fixture_guard()
    filename = Path(filename)
    sandbox.require(type(attempt) is int and attempt in (1, 2) and filename.parent == login.HOME / 'native' and
        filename.resolve() == filename, 'ISSUANCE_NATIVE_LOGIN_CAPTURE_SCOPE')
    value = issuance.read(filename)
    operation = value['configuration']['operation']
    before = issuance.read(TEST / ('native-login-' + operation + '-capture-' + str(attempt) + '.json'))
    descriptors = NATIVE_LOGIN_PIDFDS[(operation, attempt)]
    exited = {}
    for label, descriptor in descriptors.items():
        poller = select.poll()
        poller.register(descriptor, select.POLLIN)
        exited[label] = bool(poller.poll(0))
        sandbox.require(before['owners'][label]['boot_id'] == boot(), 'ISSUANCE_NATIVE_LOGIN_BOOT_CHANGED')
    manager = sandbox.unit_state('user@993.service', allow_missing=True)
    listeners = {line.split()[1] for line in Path('/proc/net/tcp').read_text().splitlines()[1:] if line.split()[3] == '0A'}
    ports = {port for owner in before['owners'].values() for port in owner['ports'].values()}
    absent = all('0100007F:' + format(port, '04X') not in listeners for port in ports)
    if not all(exited.values()) or not absent or manager.get('MainPID', '0') != '0' or manager.get('ActiveState') != 'inactive':
        return dict(status='WAITING_FOR_PAM_AND_OWNER_DRAIN', pidfd_exited=exited, listeners_absent=absent, manager=manager)
    closed = login.guest_action('login-native-closed', dict(attempt=attempt))
    sandbox.require(not os.path.lexists(login.AGENT), 'ISSUANCE_NATIVE_LOGIN_AGENT_REMAINS')
    receipt = dict(status='PAM_LOGOUT_AND_BOTH_OWNERS_EXITED', scope=value['scope'], operation=operation,
        attempt=attempt, before_sha256=issuance.core.digest(issuance.core.canonical(before)),
        pidfd_exited=exited, listeners_absent=absent, pam=closed, manager=manager,
        observed_at=time.time(), observed_monotonic_ns=time.monotonic_ns(), boot_id=boot(), production_effects=False)
    sandbox.save(TEST / ('native-login-' + operation + '-closed-' + str(attempt) + '.json'), receipt)
    for descriptor in descriptors.values():
        os.close(descriptor)
    del NATIVE_LOGIN_PIDFDS[(operation, attempt)]
    return receipt


def native_initial_schedule(consumer):
    role, specification = native_fixture_guard()
    sandbox.require(role == 'RU' and consumer in ('renewal', 'directory'), 'ISSUANCE_NATIVE_INITIAL_TIMER')
    unit = (RENEWAL if consumer == 'renewal' else DIRECTORY).replace('.service', '.timer')
    before = unit_snapshot()
    sandbox.require(before['units'][unit]['ActiveState'] == 'inactive', 'ISSUANCE_NATIVE_INITIAL_TIMER_ACTIVE')
    if consumer == 'renewal':
        transaction = runtime.ROOT / 'coordinator/transaction.json'
        sandbox.require(not transaction.exists(), 'ISSUANCE_NATIVE_INITIAL_TRANSACTION_EXISTS')
        sandbox.require(before['units'][DIRECTORY]['Result'] == 'success' and
            int(before['units'][DIRECTORY]['ExecMainExitTimestampMonotonic']) > 0,
            'ISSUANCE_NATIVE_INITIAL_DIRECTORY_NOT_RUN')
    once('native-initial-schedule-' + consumer, dict(operation=specification['fixture_operation'],
        unit=unit, baseline=before, replay='FORBIDDEN'))
    command = ['systemctl', 'start', unit]
    sandbox.run(command)
    return dict(command=command, after_monotonic_ns=time.monotonic_ns(), boot_id=boot(),
                scope='INITIAL_SCHEDULE_NOT_ACCEPTED_GENERATION', state=unit_snapshot())


def prepare_native_runner_input(value):
    from scripts import owner_week_login_sandbox as login
    from scripts import owner_week_operator_approval as approval
    from scripts import owner_week_production_backend as backend
    role, specification = native_fixture_guard()
    sandbox.require(role == 'RU' and value['scope'] == approval.DISPOSABLE_SCOPE and
        value['production_effects'] is False, 'ISSUANCE_NATIVE_RUNNER_INPUT_SCOPE')
    config = value['configuration']
    sandbox.require(config['fixture_operation'] == specification['fixture_operation'] and
        config['scope'] == approval.DISPOSABLE_SCOPE and config['production_credentials'] == [] and
        config.get('technical_pre_switch', False) == specification.get('technical_pre_switch', False) and
        re.fullmatch(r'recovery-\d{8}-\d{6}-[a-f0-9]{8}', config['operation']), 'ISSUANCE_NATIVE_RUNNER_INPUT_OPERATION')
    sandbox.require(type(value.get('tail_component', False)) is bool and
        value.get('tail_component', False) == specification.get('tail_component', False), 'TAIL_INPUT_MODE_BINDING')
    capsule = issuance.read(TEST / 'source-manifest.json')
    runner = '/opt/fc-source/scripts/owner_week_issuance_execution.py'
    sandbox.require(config['source_capsule'] == capsule and config['runner'] ==
        dict(path=runner, **issuance.core.binding(runner)) and
        config['runner']['sha256'] == capsule['scripts/owner_week_issuance_execution.py'] and
        config['runtime_bindings']['RU'] == runtime.native_runtime_binding('RU'), 'ISSUANCE_NATIVE_RUNNER_INPUT_SOURCE')
    root = Path(value['predecessor_root'])
    sandbox.require(root.parent == login.HOME / 'native' and root.name.startswith('initial-fixture-') and
        root.resolve() == root and root.stat().st_uid == login.UID and
        issuance.core.binding(root / 'bootstrap-manifest.json')['sha256'] == value['predecessor_manifest_sha256'],
        'ISSUANCE_NATIVE_RUNNER_INPUT_BASELINE')
    source_digest = issuance.core.digest(issuance.core.canonical(runtime.executor_source_manifest(capsule)))
    for node in ('RU', 'NL1', 'NL2'):
        custody = config['image_preboot'][node]
        sandbox.require(custody['source_capsule_sha256'] == source_digest and
            custody['runner_sha256'] == config['runner']['sha256'] and
            custody['boot_id'] == config['targets'][node]['boot_id'] and custody['foreign_credentials'] == [],
            'ISSUANCE_NATIVE_RUNNER_INPUT_IMAGE')
    sandbox.require(value['tools'] == '/opt/fc-native/tools' and
        value['login_source'] == '/opt/fc-native/login/fc_owner_autostart.py' and
        value['test_signing_key'] == str(login.HOME / 'test-signing-key') and
        value['ledger_root'] == str(login.HOME / 'native' / config['operation']) and
        config['credential_public_keys'] == [dict(path=str(login.HOME / 'identity.pub'),
            **issuance.core.binding(login.HOME / 'identity.pub'))], 'ISSUANCE_NATIVE_RUNNER_INPUT_PATHS')
    filename = login.HOME / 'native' / (config['operation'] + '.request.json')
    native_initial_file(filename, value)
    os.chown(filename, login.UID, login.UID, follow_symlinks=False)
    return dict(path=str(filename), sha256=issuance.core.binding(filename)['sha256'], operation=config['operation'])


NATIVE_RUNNER_HANDLES = {}


def native_runner_watch(process, destination):
    entry = dict(process=process, result=None, publication_error=None)
    sandbox.require(str(destination) not in NATIVE_RUNNER_HANDLES, 'NATIVE_RUNNER_HANDLE_ALREADY_REGISTERED')
    NATIVE_RUNNER_HANDLES[str(destination)] = entry

    def observe_exit():
        returncode = process.wait()
        result = dict(pid=process.pid, returncode=returncode,
            signal=-returncode if returncode < 0 else None, reaped=True,
            source='OWN_POPEN_WAIT_NOT_WORKER_RECEIPT', observed_monotonic_ns=time.monotonic_ns(), boot_id=boot())
        entry['result'] = result
        try:
            sandbox.save(destination, result)
        except Exception as error:
            entry['publication_error'] = type(error).__name__ + ':' + str(error)

    worker = threading.Thread(target=observe_exit, name='native-runner-exit-' + str(process.pid), daemon=True)
    entry['worker'] = worker
    worker.start()
    return entry


def native_runner_exit(destination, *, finished=False):
    entry = NATIVE_RUNNER_HANDLES.get(str(destination))
    if entry is not None:
        entry['worker'].join(timeout=1 if finished else 0)
        return dict(outcome='OBSERVED' if entry['result'] else 'PENDING', result=entry['result'],
            worker_stopped=not entry['worker'].is_alive(), publication_error=entry['publication_error'])
    if destination.exists():
        return dict(outcome='RETAINED_OBSERVATION', result=issuance.read(destination), worker_stopped=None)
    return dict(outcome='UNKNOWN_NO_PROCESS_HANDLE', result=None, worker_stopped=None)


def native_runner_start(filename, attempt=0):
    from scripts import owner_week_login_sandbox as login
    native_fixture_guard()
    filename = Path(filename)
    sandbox.require(filename.parent == login.HOME / 'native' and filename.resolve() == filename and
        issuance.core.binding(filename)['uid'] == login.UID, 'ISSUANCE_NATIVE_RUNNER_PATH')
    value = issuance.read(filename)
    operation = value['configuration']['operation']
    sandbox.require(type(attempt) is int and 0 <= attempt <= 4, 'ISSUANCE_NATIVE_RUNNER_ATTEMPT')
    if attempt:
        prior = native_runner_status(filename, attempt - 1)
        sandbox.require(not prior['running'] and prior['result'] is None and
            len(prior['interruptions']) == attempt and all(value['process_exited'] for value in prior['interruptions']),
            'ISSUANCE_NATIVE_RESTART_WITHOUT_CONFIRMED_TEST_INTERRUPTION')
        context = Path(value['ledger_root']) / ('native-context--' + operation + '.json')
        sandbox.require(context.is_file(), 'ISSUANCE_NATIVE_RESTART_WITHOUT_CONTEXT')
    suffix = '.attempt-' + str(attempt)
    once('native-runner-' + operation + '-' + str(attempt), dict(operation=operation, attempt=attempt,
        request_sha256=issuance.core.binding(filename)['sha256'], continuation='SAME_DURABLE_CONTEXT_NO_REPLAY'))
    output = filename.with_suffix(suffix + '.stdout')
    error = filename.with_suffix(suffix + '.stderr')
    with output.open('xb') as stdout, error.open('xb') as stderr:
        component = value.get('tail_component', False)
        sandbox.require(not component or attempt == 0 and
            issuance.read(TEST/'native-executor.json').get('tail_component') is True, 'TAIL_SINGLE_ATTEMPT_ONLY')
        entry = '--tail-component' if component else '--native-executor'
        process = subprocess.Popen(native_initial_user_command(['/usr/bin/python3.14', '-I', '-B',
            '/opt/fc-source/scripts/owner_week_issuance_execution.py', entry, str(filename), str(attempt)]),
            stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, start_new_session=True)
    exit_path = TEST / ('native-runner-' + operation + '-' + str(attempt) + '.os-exit.json')
    native_runner_watch(process, exit_path)
    try:
        starttime = sandbox.process_start(process.pid)
    except FileNotFoundError:
        starttime = None
    identity = dict(pid=process.pid, starttime=starttime, boot_id=boot(), operation=operation, attempt=attempt,
        os_exit_path=str(exit_path))
    sandbox.save(TEST / ('native-runner-' + operation + '-' + str(attempt) + '.identity.json'), identity)
    return identity


def native_runner_status(filename, attempt=0):
    from scripts import owner_week_login_sandbox as login
    native_fixture_guard()
    filename = Path(filename)
    sandbox.require(filename.parent == login.HOME / 'native' and filename.resolve() == filename,
                    'ISSUANCE_NATIVE_RUNNER_PATH')
    sandbox.require(type(attempt) is int and 0 <= attempt <= 4, 'ISSUANCE_NATIVE_RUNNER_ATTEMPT')
    value = issuance.read(filename)
    config = value['configuration']
    operation = config['operation']
    identity = issuance.read(TEST / ('native-runner-' + operation + '-' + str(attempt) + '.identity.json'))
    sandbox.require(identity['boot_id'] == boot(), 'ISSUANCE_NATIVE_RUNNER_BOOT_CHANGED')
    try:
        running = sandbox.process_start(identity['pid']) == identity['starttime']
        state = Path('/proc', str(identity['pid']), 'stat').read_text().rsplit(')', 1)[1].split()[0]
        running = running and state != 'Z'
    except FileNotFoundError:
        running = False
    result_path = filename.with_suffix('.attempt-' + str(attempt) + '.result.json')
    result = issuance.read(result_path) if result_path.exists() else None
    interruptions = []
    for path in sorted(Path(value['ledger_root']).glob('disposable-interruption--*.json')):
        record = issuance.read(path)
        sandbox.require(record['scope'] == config['scope'] and record['production_effects'] is False and
            record['point'] in config.get('interruptions', []) and record['command_context']['operation'] == operation and
            record['boot_id'] == boot() and record['signal'] == 'SIGKILL', 'ISSUANCE_NATIVE_INTERRUPTION_UNBOUND')
        try:
            dead = str(sandbox.process_start(record['pid'])) != str(record['starttime'])
            state = Path('/proc', str(record['pid']), 'stat').read_text().rsplit(')', 1)[1].split()[0]
            dead = dead or state == 'Z'
        except FileNotFoundError:
            dead = True
            state = 'ABSENT'
        interruptions.append(dict(path=str(path), sha256=issuance.core.binding(path)['sha256'], record=record,
            process_exited=dead, process_state=state))
    os_exit = native_runner_exit(TEST / ('native-runner-' + operation + '-' + str(attempt) + '.os-exit.json'), finished=not running)
    return dict(identity=identity, running=running, result=result, interruptions=interruptions, os_exit=os_exit,
        status='RUNNING' if running else 'TERMINAL_REQUIRES_INDEPENDENT_READER' if result else 'UNKNOWN',
        replay='FORBIDDEN', result_sha256=issuance.core.binding(result_path)['sha256'] if result else None)


def native_concurrency_probe(filename, attempt):
    from scripts import owner_week_adapter as adapter
    native_fixture_guard()
    filename = Path(filename)
    before = native_runner_status(filename, attempt)
    value = issuance.read(filename)
    config = value['configuration']
    sandbox.require(before['running'] and len(before['interruptions']) == 1, 'ISSUANCE_NATIVE_PROBE_PROCESS')
    stopped = before['interruptions'][0]
    record = stopped['record']
    sandbox.require(stopped['process_state'] == 'T' and not stopped['process_exited'] and
        record['concurrency_pause'] is True and config['concurrency_probe'] == record['point'],
        'ISSUANCE_NATIVE_PROBE_NOT_PAUSED')
    folder = Path(value['ledger_root']) / (str(adapter.STAGES.index(record['point']['stage'])).zfill(2) + '-dispatch')
    def files():
        return {path.name: issuance.core.binding(path)['sha256'] for path in sorted(folder.glob('*.json'))}
    original = files()
    sandbox.require(original, 'ISSUANCE_NATIVE_PROBE_COMMAND_INTENT_MISSING')
    once('native-concurrent-' + config['operation'], dict(operation=config['operation'],
        paused=stopped, command_files=original, input_sha256=issuance.core.binding(filename)['sha256']))
    descriptor = os.pidfd_open(record['pid'])
    try:
        sandbox.require(str(sandbox.process_start(record['pid'])) == str(record['starttime']),
                        'ISSUANCE_NATIVE_PROBE_PID_REUSED')
        result = sandbox.run(native_initial_user_command(['/usr/bin/python3.14', '-I', '-B',
            '/opt/fc-source/scripts/owner_week_issuance_execution.py', '--native-concurrent', str(filename)]), timeout=30)
        rejected = json.loads(result.stdout)
        sandbox.require(rejected == dict(operation=config['operation'], scope=config['scope'],
            result='CONTENDER_REFUSED_EXECUTION_LOCK', production_effects=False) and files() == original,
            'ISSUANCE_NATIVE_CONTENDER_CHANGED_COMMAND_CHAIN')
        receipt = dict(scope=config['scope'], operation=config['operation'], paused=stopped,
            contender=rejected, before=original, after=files(), readback_monotonic_ns=time.monotonic_ns(),
            boot_id=boot(), original_deadline='UNCHANGED', production_effects=False)
        sandbox.save(TEST / ('native-concurrent-' + config['operation'] + '.result.json'), receipt)
        signal.pidfd_send_signal(descriptor, signal.SIGCONT)
        return receipt
    finally:
        os.close(descriptor)


def native_concurrent_entry(filename):
    from scripts import owner_week_operator_approval as approval
    executor = native_executor_request(filename)
    sandbox.require(type(executor.authorization) is approval.DisposableApprovalRequest and
        executor.authorization.configuration.value.get('concurrency_probe'), 'ISSUANCE_NATIVE_CONTENDER_SCOPE')
    try:
        executor.continue_native_execution()
    except BlockingIOError as error:
        sandbox.require(error.errno == 11, 'ISSUANCE_NATIVE_CONTENDER_UNEXPECTED_LOCK_ERROR')
        return dict(operation=executor.candidate.value['operation'], scope=approval.DISPOSABLE_SCOPE,
            result='CONTENDER_REFUSED_EXECUTION_LOCK', production_effects=False)
    raise ValueError('ISSUANCE_NATIVE_CONTENDER_NOT_REFUSED')


def guest_action(action, request):
    role = sandbox.guest_boundary()
    spec = marker()
    if action == 'issuance-native-boundary':
        from scripts import owner_week_operator_approval as approval
        from scripts import owner_week_login_sandbox as login
        native_fixture_guard()
        result = json.loads(sandbox.run(['/usr/bin/python3', '-I', '-c', approval.DISPOSABLE_READBACK]).stdout)
        if role == 'RU':
            result['operator_public_key'] = dict(path=str(login.HOME / 'identity.pub'),
                **issuance.core.binding(login.HOME / 'identity.pub'))
            result['runner'] = dict(path=str(Path(__file__).resolve()), **issuance.core.binding(__file__))
        return result
    if action == 'issuance-native-initial-schedule':
        return native_initial_schedule(request['consumer'])
    if action == 'issuance-native-initial-routes':
        return native_initial_routes()
    if action == 'issuance-native-login-ready':
        return native_login_ready()
    if action == 'issuance-native-login-capture':
        return native_login_capture(request['filename'], request['attempt'])
    if action == 'issuance-native-login-closed':
        return native_login_closed(request['filename'], request['attempt'])
    if action == 'issuance-native-status':
        native_fixture_guard()
        return unit_snapshot()
    if action == 'issuance-native-clock':
        clock_role, specification = native_fixture_guard()
        return dict(role=clock_role, scope=specification['scope'], boot_id=boot(), monotonic_ns=time.monotonic_ns())
    if action == 'issuance-native-materials':
        native_fixture_guard()
        sandbox.require(role == 'RU', 'ISSUANCE_NATIVE_MATERIAL_RU_ONLY')
        reports = request['reports']
        current = validator.snapshot_role('RU', operation=reports['RU'].get('transaction', {}).get('operation_id'))
        sandbox.save(TEST / ('issuance-native-material-observation-' + str(time.monotonic_ns()) + '.json'),
            dict(scope='UNCONFIRMED_INDEPENDENT_MATERIAL_READBACK', reports=reports,
                clocks=request.get('clocks'), current=current, accepted_generation=False))
        validate_native_material_readback(reports, request.get('clocks'), current)
        material = validator.public_materials(reports)
        from credential_renewal import THRESHOLD
        due = min(node[field] - THRESHOLD[kind] for node in material['nodes'].values()
            for kind, field in (('leaf', 'leaf_expires_at'), ('crl', 'crl_expires_at')))
        initial = validator.distributed_materials(request['before'], reports,
            current['transaction']['operation_id']) if request.get('before') is not None else None
        return dict(material=material, next_due=due, initial=initial, accepted_generation=False)
    if action == 'issuance-native-runner-prepare':
        return prepare_native_runner_input(request['value'])
    if action == 'issuance-native-runner-start':
        return native_runner_start(request['filename'], request.get('attempt', 0))
    if action == 'issuance-native-runner-status':
        return native_runner_status(request['filename'], request.get('attempt', 0))
    if action == 'issuance-native-concurrency-probe':
        return native_concurrency_probe(request['filename'], request['attempt'])
    if action == 'issuance-native-artifact-read':
        return native_read_artifact(request['filename'], request['record'], request['offset'])
    if action in ('issuance-native-generation-read', 'issuance-native-next-week-read'):
        from scripts import owner_week_login_sandbox as login
        native_fixture_guard()
        filename = Path(request['filename'])
        sandbox.require(filename.parent == login.HOME / 'native' and filename.resolve() == filename,
                        'ISSUANCE_NATIVE_RUNNER_PATH')
        option = '--native-reader-next' if action == 'issuance-native-next-week-read' else '--native-reader'
        result = sandbox.run(native_initial_user_command(['/usr/bin/python3.14', '-I', '-B',
            '/opt/fc-source/scripts/owner_week_issuance_execution.py', option, str(filename)]), timeout=120)
        return json.loads(result.stdout)
    if action == 'issuance-native-initial-consumers':
        return prepare_native_consumers()
    if action == 'issuance-native-initial-observation':
        return observe_native_initial_consumers()
    if action == 'issuance-native-initial-catalog':
        return publish_native_initial_catalog(request['seed_filename'])
    if action == 'issuance-native-initial-seed':
        return prepare_native_initial_seed(request['runtime_bindings'])
    if action == 'issuance-native-runtime-binding':
        return runtime.native_runtime_binding(role)
    if action == 'issuance-native-initial-expiry':
        return prepare_native_initial_expiry(request['plan'], request['plan_sha256'])
    if action == 'issuance-native-initial-baseline':
        return prepare_native_initial_baseline(request['seed_filename'], request['expiry_observations'])
    if action == 'issuance-bindings':
        return dict(role=role, boot_id=boot(), pid1='systemd', acceleration='kvm',
                    bindings=issuance.read(TEST / 'boot-bindings.json'))
    if action == 'issuance-start-components':
        once('components', dict(role=role))
        initial = validator.snapshot_role(role)['directory'] if role != 'RU' else None
        names = ['fc-test-api.service', 'fc-test-chat.service', 'fc-test-chat.timer'] if role == 'RU' else ['fc-test-gateway.service']
        sandbox.run(['systemctl', 'start', *names])
        result = dict(units={name: sandbox.unit_state(name) for name in names})
        if role != 'RU':
            result['publication_ready'] = publisher_ready(role, initial)
        return result
    if action == 'issuance-snapshot':
        return validator.snapshot_role(role, operation=request.get('operation'))
    if action == 'issuance-window-open':
        return window('open', role)
    if action == 'issuance-window-close':
        return window('close', role)
    if action == 'issuance-window-confirm':
        closed = issuance.read(TEST / 'issuance-window-closed.json')
        sandbox.require(closed['final_records'] == {name: issuance.core.digest(issuance.core.canonical(value))
            for name, value in journal_records().items()}, 'ISSUANCE_REQUEST_AFTER_WINDOW')
        return dict(unchanged=True, role=role, operation=spec['operation'], scheduled_operation=request['operation'],
            boot_id=boot(), observed_monotonic_ns=time.monotonic_ns(),
            closed_window_sha256=issuance.core.digest(issuance.core.canonical(closed)),
            records_sha256=issuance.core.digest(issuance.core.canonical(closed['final_records'])))
    if action == 'issuance-evidence':
        return evidence_export(role)
    sandbox.require(role == 'RU', 'ISSUANCE_RU_ONLY')
    if action == 'issuance-cleanup-stop':
        references.request()
        once('cleanup-stop', dict(operation=spec['operation']))
        before = time.monotonic_ns()
        command = ['systemctl', 'stop', RENEWAL.replace('.service', '.timer'), DIRECTORY.replace('.service', '.timer')]
        sandbox.run(command)
        snapshot = unit_snapshot()
        sandbox.require(all(snapshot['units'][name]['MainPID'] == '0' for name in (RENEWAL, DIRECTORY)), 'ISSUANCE_CLEANUP_WRITER_ACTIVE')
        return dict(command=command, states=snapshot['units'], operation=spec['operation'], boot_id=snapshot['boot_id'],
                    before_monotonic_ns=before, monotonic_ns=snapshot['monotonic_ns'])
    if action == 'issuance-predecessor':
        return predecessor()
    if action == 'issuance-routes':
        return {generation: {node: sandbox.route_chain(issuance.read(TEST / (generation + '.json')), node, generation)
            for node in sandbox.GATEWAYS} for generation in ('old', 'new')}
    if action == 'issuance-observe-start':
        return start_observation()
    if action == 'issuance-native-observe-start':
        return start_native_observation(request['configuration'])
    if action == 'issuance-native-observe-finish':
        return finish_native_observation(request['configuration'])
    if action == 'issuance-observe-stop':
        return finish_observation()
    if action == 'issuance-references-release':
        sandbox.require(type(request.get('journal_sha256')) is str and re.fullmatch('[a-f0-9]{64}',
            request['journal_sha256']), 'ISSUANCE_RELEASE_JOURNAL_BINDING')
        once('references-release', dict(operation=spec['operation']))
        sandbox.require((TEST / 'issuance-cleanup-stop.intent.json').exists(), 'ISSUANCE_RELEASE_BEFORE_STOP')
        before = time.monotonic_ns()
        held = references.request()
        states = unit_snapshot()
        sandbox.require(set(states['units']) == set(UNITS) and all(value['ActiveState'] == 'inactive' and
            (name.endswith('.timer') or value['MainPID'] == '0') for name, value in states['units'].items()),
            'ISSUANCE_RELEASE_WITH_ACTIVE_UNITS')
        released = references.release()
        return dict(operation=spec['operation'], boot_id=boot(), before_monotonic_ns=before,
                    monotonic_ns=time.monotonic_ns(), states=states, held=held, release=released,
                    journal_sha256=request['journal_sha256'])
    if action == 'issuance-status':
        observation_health()
        return unit_snapshot()
    if action == 'issuance-activate':
        ready = observation_health()
        consumer = request['consumer']
        sandbox.require(consumer in ('directory', 'renewal'), 'ISSUANCE_TIMER_ALLOWLIST')
        unit = (DIRECTORY if consumer == 'directory' else RENEWAL).replace('.service', '.timer')
        if consumer == 'renewal':
            reports = request['snapshots']
            current_ru = validator.snapshot_role('RU')
            sandbox.require(current_ru['authority'] == reports['RU']['authority'] and current_ru['directories'] == reports['RU']['directories'],
                            'ISSUANCE_ADMISSION_RU_CHANGED')
            admission = validator.public_materials(reports, require_due=True, minimum_remaining=LIMIT + 60)
            sandbox.require(all(time.time() - entry['observed_at'] < 15 for entry in reports.values()), 'ISSUANCE_STALE_ADMISSION')
            sandbox.save(TEST / 'issuance-freshness.json', dict(admission, monotonic_ns=time.monotonic_ns(), boot_id=boot()))
        once('activate-' + consumer, dict(operation=spec['operation'], monotonic_ns=time.monotonic_ns()))
        command = ['systemctl', 'start', unit]
        result = dict(command=command, boot_id=boot(), before_monotonic_ns=time.monotonic_ns(),
                      ready_monotonic_ns=ready['ready_monotonic_ns'])
        sandbox.run(command)
        result['after_monotonic_ns'] = time.monotonic_ns()
        if consumer == 'renewal':
            result['freshness'] = issuance.read(TEST / 'issuance-freshness.json')
        sandbox.save(TEST / ('issuance-activate-' + consumer + '.ack.json'), result)
        return result
    raise ValueError('ISSUANCE_ACTION_NOT_ALLOWED')


if __name__ == '__main__':
    os.umask(0o077)
    if len(sys.argv) == 3 and sys.argv[1] == '--full-login-controller':
        from scripts import owner_week_full_login
        with native_execution_timing(sys.argv[2]):
            owner_week_full_login.serve(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == '--tail-component':
        from scripts import owner_week_tail_component as tail
        sandbox.require(sys.argv[3] == '0', 'TAIL_SINGLE_ATTEMPT_ONLY')
        try:
            result = tail.run(sys.argv[2])
        except Exception as error:
            result = dict(scope=tail.SCOPE, status='TAIL_COMPONENT_TECHNICAL_FAILURE',
                reason=type(error).__name__+':'+str(error)[:2000], full_r2_acceptance=False,
                replay=False, production_effects=False)
        native_initial_file(Path(sys.argv[2]).with_suffix('.attempt-0.result.json'), result)
        print(json.dumps(result, sort_keys=True))
        raise SystemExit(0 if result['status'] == 'EXACT_TAIL_COMPONENT_OBSERVED' else 1)
    elif len(sys.argv) in (3, 4) and sys.argv[1] == '--native-executor':
        attempt = int(sys.argv[3]) if len(sys.argv) == 4 else 0
        sandbox.require(0 <= attempt <= 4, 'ISSUANCE_NATIVE_RUNNER_ATTEMPT')
        result = run_native_executor(sys.argv[2])
        native_initial_file(Path(sys.argv[2]).with_suffix('.attempt-' + str(attempt) + '.result.json'), result)
        print(json.dumps(result, sort_keys=True))
    elif len(sys.argv) == 3 and sys.argv[1] in ('--native-reader', '--native-reader-next'):
        print(json.dumps(read_native_executor(sys.argv[2], next_boundary=sys.argv[1] == '--native-reader-next'), sort_keys=True))
    elif len(sys.argv) == 3 and sys.argv[1] == '--native-concurrent':
        print(json.dumps(native_concurrent_entry(sys.argv[2]), sort_keys=True))
    elif len(sys.argv) == 3 and sys.argv[1] == '--native':
        monitor(sys.argv[2], native_mode=True)
    else:
        sandbox.require(len(sys.argv) == 2, 'ISSUANCE_MONITOR_ARGUMENTS')
        monitor(sys.argv[1])
