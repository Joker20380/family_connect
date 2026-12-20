"""Explicit RU-only closure of a proven empty, marked pre-owner transaction.

This module is not a scheduled entrypoint and does not change the pinned runtime.
The operator supplies a fresh, root-custodied scope with independently collected
participant evidence. A caller must keep its renewal hold until wrapper exit,
timer restoration and terminal readback have all been confirmed.
"""
import copy
import json
from pathlib import Path
import re
import sys
import time
import subprocess
import os
import contextlib
import secrets

from runtime14_preacquire_verifier import (BASELINE, CANDIDATE, MODULES, SERIALIZER, canonical, digest,
    read_root_file, require, verify_closure, verify_controller)

PURPOSE = 'RUNTIME14_MARKED_PREOWNER_DB_DRIFT_CLOSURE_V1'
SOURCES = {'RU': CANDIDATE, 'NL': BASELINE, 'NL2': BASELINE}
EMPTY = {'operation.lock', 'archive', 'completed.json'}
RECORD_FIELDS = {'schema', 'operation_id', 'state', 'first_cause', 'before_sha256', 'before',
    'previous', 'previous_secondary', 'acquired', 'quiesced', 'commit_decided', 'gate', 'acquire_protocol'}
SERIALIZER_WRAPPER = ('import hashlib,importlib.util,pathlib,subprocess,sys;'
    'path=pathlib.Path(sys.argv[1]);assert hashlib.sha256(path.read_bytes()).hexdigest()==sys.argv[2];'
    'spec=importlib.util.spec_from_file_location("accepted_serializer",path);'
    'module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);'
    'sys.exit(module.run_serialized(lambda:subprocess.run(sys.argv[3:],check=False).returncode))')


@contextlib.contextmanager
def lock_boundary(controller, node, scope):
    from credential_renewal import atomic
    requested = time.monotonic_ns()
    acquired = None
    failed = False
    try:
        with controller.operation.lock(), node.operation.lock():
            acquired = time.monotonic_ns()
            yield
    except BaseException:
        failed = True
        raise
    finally:
        released = time.monotonic_ns()
        try:
            atomic(controller.root / ('preowner-lock-timing-' + secrets.token_hex(16) + '.json'),
                canonical(dict(operation=scope['operation'], scope_sha256=digest(canonical(scope)),
                    requested_ns=requested, acquired_ns=acquired, released_ns=released,
                    elapsed_ns=released - acquired if acquired is not None else None,
                    diagnostic_only=True, failed=failed)))
        except Exception:
            if not failed:
                raise


def empty_state(state, operation):
    from credential_renewal import parse, read_private
    require(not state.is_symlink() and {path.name for path in state.iterdir()} <= EMPTY,
            'OWNERSHIP_OR_PARTIAL_EFFECT')
    completed = state / 'completed.json'
    require(not completed.exists() or operation not in parse(read_private(completed)), 'COMPLETION_PRESENT')
    require(not (state / 'archive' / operation).exists(), 'ARCHIVE_PRESENT')


def eligible(record, operation):
    require(set(record) == RECORD_FIELDS and record['schema'] == 1, 'TRANSACTION_SCHEMA')
    require(record['operation_id'] == operation, 'OPERATION_MISMATCH')
    require(record['acquire_protocol'] == 'local-validated-intent-v1', 'PROTOCOL_MISMATCH')
    require((record['state'], record['first_cause']) in (
        ('ACQUIRING', None), ('RECOVERY_REQUIRED', 'CONTROLLER_INTERRUPTED')), 'STATE_OR_CAUSE_MISMATCH')
    require(record['acquired'] == record['quiesced'] == [] and record['commit_decided'] is False,
            'PARTICIPANT_EFFECT_POSSIBLE')
    require(digest(canonical(record['before'])) == record['before_sha256'], 'BEFORE_BINDING')


def check_scope(scope, controller, node, now):
    require(set(scope) == {'schema', 'purpose', 'operation', 'transaction_sha256', 'created_at', 'expires_at',
        'nonce', 'sources', 'coordinator', 'node_state', 'controller_config_sha256', 'participants',
        'controller_exit', 'renewal_hold', 'observer'}, 'SCOPE_SCHEMA')
    require(scope['schema'] == 1 and scope['purpose'] == PURPOSE, 'OPERATOR_SCOPE')
    require(re.fullmatch('[a-z0-9-]{16,96}', scope['operation']) is not None, 'OPERATION_ID')
    require(re.fullmatch('[0-9a-f]{32}', scope['nonce']) is not None, 'NONCE')
    require(scope['sources'] == SOURCES, 'MIXED_SOURCE_SCOPE')
    require(scope['coordinator'] == str(controller.root) and scope['node_state'] == str(node.state), 'STATE_PATH')
    require(scope['created_at'] <= now < scope['expires_at'] <= scope['created_at'] + 30, 'SCOPE_EXPIRED')
    exit_proof = scope['controller_exit']
    require(set(exit_proof) == {'unit', 'invocation', 'pid', 'active', 'observed_at'}
        and exit_proof['unit'] == 'family-connect-credential-renewal.service'
        and exit_proof['pid'] == 0 and exit_proof['active'] in ('inactive', 'failed')
        and scope['created_at'] <= exit_proof['observed_at'] <= now, 'CONTROLLER_NOT_FINISHED')
    hold = scope['renewal_hold']
    require(set(hold) == {'unit', 'intent_path', 'intent_sha256', 'active', 'observed_at'}
        and hold['unit'] == 'family-connect-credential-renewal.timer' and hold['active'] == 'inactive'
        and re.fullmatch('[0-9a-f]{64}', hold['intent_sha256']) is not None
        and scope['created_at'] <= hold['observed_at'] <= now, 'OWN_RENEWAL_HOLD_REQUIRED')


def check_observations(scope, current, record, now):
    require(set(scope['participants']) == set(SOURCES) == set(current), 'PARTICIPANTS')
    for role, reading in scope['participants'].items():
        nonce = reading.get('delivery', {}).get('binding', {}).get('challenge', scope['nonce'])
        require(reading['operation'] == scope['operation'] and reading['nonce'] == nonce
            and reading['role'] == role and reading['source'] == SOURCES[role]
            and scope['created_at'] <= reading['observed_at'] <= now < scope['expires_at'], 'OBSERVATION_BINDING')
        proof = reading['verification']
        require(proof['source_sha256'] == SOURCES[role] and set(proof['source_files']) == MODULES
            and digest(canonical(proof['source_files'])) == SOURCES[role]
            and proof['config_sha256'] == reading['config_sha256']
            and proof['result'] == 'SOURCE_SCOPE_VERIFIED_NOT_ADMISSION', 'SOURCE_PROOF')
        require(set(reading['entries']) <= EMPTY and reading['completed'] is None
            and reading['archived'] is False, 'PARTICIPANT_EFFECT_POSSIBLE')
        require(reading['inspect'] == current[role], 'OBSERVATION_CHANGED')
        expected, actual = copy.deepcopy(record['before'][role]), copy.deepcopy(current[role])
        if role == 'RU':
            expected.pop('database_sha256')
            actual.pop('database_sha256')
        require(actual == expected, 'NON_DATABASE_FACT_CHANGED')
    require(current['RU']['database_sha256'] != record['before']['RU']['database_sha256'], 'NO_DATABASE_DRIFT')


def close_preowner(controller, node, scope, *, observe, environment, fault=lambda event: None):
    from credential_renewal import atomic, parse, read_private
    require(node.role == 'RU' and controller.multiple and controller.validator.all_activated
        and list(controller.nodes) == ['RU', 'NL', 'NL2'] and controller.nodes['RU'].node is node,
        'NATIVE_LOCAL_RU_REQUIRED')
    check_scope(scope, controller, node, controller.clock())
    wrapper = environment(scope)
    operation = scope['operation']
    marker = controller.root / 'transaction.json'
    intent_path = controller.root / ('preowner-closure-' + operation + '.json')
    with lock_boundary(controller, node, scope):
        require(not intent_path.exists(), 'CLOSURE_INTENT_EXISTS_NO_REPLAY')
        raw = read_private(marker)
        require(digest(raw) == scope['transaction_sha256'], 'TRANSACTION_CHANGED')
        record = parse(raw)
        eligible(record, operation)
        empty_state(node.state, operation)
        plan = controller.root / 'plan.json'
        require(not plan.exists() or parse(read_private(plan))['operation_id'] != operation, 'PREPARATION_PRESENT')
        previous, gateway, current, pending = controller.read(operation)
        require(previous == record['previous'] and gateway['secondary_snapshot'] == record['previous_secondary'],
                'PREDECESSOR_CHANGED')
        controller.check_admission(current)
        check_observations(scope, current, record, controller.clock())
        require(read_private(marker) == raw, 'TRANSACTION_CHANGED')
        intent = dict(schema=1, purpose=PURPOSE, scope=scope, original=record, wrapper=wrapper,
                      current=current, pending_registry_change=pending, created_at=controller.clock())
        atomic(intent_path, canonical(intent))
        fault('intent')
        require(read_private(marker) == raw, 'TRANSACTION_CHANGED')
        empty_state(node.state, operation)
        check_scope(scope, controller, node, controller.clock())
        repeated = {role: participant.call('inspect', operation) for role, participant in controller.nodes.items()}
        require(repeated == current, 'STATE_CHANGED_DURING_CLOSURE')
        fresh = observe(scope)
        require(set(fresh) == {'NL', 'NL2'}, 'FRESH_PARTICIPANTS')
        empty_state(node.state, operation)
        fresh['RU'] = dict(scope['participants']['RU'], inspect=node.inspect(), observed_at=controller.clock(),
            entries=sorted(path.name for path in node.state.iterdir()), completed=None, archived=False)
        check_observations(dict(scope, participants=fresh), repeated, record, controller.clock())
        environment(scope)
        require(read_private(marker) == raw, 'TRANSACTION_CHANGED')
        check_scope(scope, controller, node, controller.clock())
        terminal = dict(record, state='ABORTED', terminal_result='MARKED_PREOWNER_CLOSED_NO_PARTICIPANT_EFFECTS',
            operator_terminal_reason='EXPLICIT_PROVEN_PREOWNER_DATABASE_DRIFT',
            preowner_closure_sha256=digest(canonical(intent)))
        atomic(marker, canonical(terminal))
        fault('terminal')
        check_scope(scope, controller, node, controller.clock())
        require(controller.receipts(terminal), 'TERMINAL_RECEIPT_UNKNOWN')
        fault('receipt')
        return dict(result=terminal['terminal_result'], terminal_sha256=digest(canonical(terminal)),
                    participant_cleanup='NOT_APPLICABLE_NO_OWNERSHIP', wrapper_restore='NOT_YET_CONFIRMED')


def live_environment(scope):
    hold = scope['renewal_hold']
    hold_raw = read_root_file(hold['intent_path'], 0o600)
    require(digest(hold_raw) == hold['intent_sha256'] and json.loads(hold_raw)['operation'] == scope['operation'],
            'HOLD_INTENT_CHANGED')
    reading = scope['participants']['RU']
    raw = read_root_file(reading['config_path'], 0o600)
    require(digest(raw) == reading['config_sha256'], 'NODE_CONFIG_CHANGED')
    verify_closure('RU', reading['runtime'], reading['config_path'], raw, json.loads(raw)['api_archive'])
    for service, states in [(scope['controller_exit']['unit'], ('inactive', 'failed')),
                            (hold['unit'], ('inactive',)),
                            ('family-connect-restricted-directory-sync.timer', ('inactive',)),
                            ('family-connect-restricted-directory-sync.service', ('inactive', 'failed'))]:
        result = subprocess.run(['/usr/bin/systemctl', 'show', service,
            '--property=ActiveState,MainPID,ControlGroup'], capture_output=True, timeout=5, check=True)
        actual = dict(line.split('=', 1) for line in result.stdout.decode().splitlines())
        require(actual['ActiveState'] in states and actual.get('MainPID', '0') == '0', 'LIVE_CONTROLLER_OR_TIMER')
        group = actual.get('ControlGroup')
        if group:
            location = Path('/sys/fs/cgroup') / group.lstrip('/')
            require(not location.exists() or all(not path.read_text().strip()
                for path in location.rglob('cgroup.procs')), 'CONTROLLER_WORKER_PRESENT')
    proof = serializer_parent()
    expected_unit = scope['observer']['wrapper_unit']
    require(any(line.endswith('/' + expected_unit) for line in (Path('/proc') / str(proof['pid']) / 'cgroup').read_text().splitlines()),
        'SERIALIZER_UNIT_BINDING')
    return dict(proof, unit=expected_unit)


def serializer_parent():
    parent = Path('/proc') / str(os.getppid())
    before = (parent / 'stat').read_bytes().split(b') ', 1)[1].split()[19]
    argv = (parent / 'cmdline').read_bytes().rstrip(b'\0').decode().split('\0')
    require(len(argv) > 10 and argv[:4] == [sys.executable, '-I', '-c', SERIALIZER_WRAPPER], 'SERIALIZER_PARENT_REQUIRED')
    require(argv[5] == SERIALIZER and digest(read_root_file(argv[4])) == SERIALIZER, 'SERIALIZER_BINDING')
    require(argv[6:] == [sys.executable, '-E', '-s', '-B', *sys.argv], 'SERIALIZER_CHILD_ARGV')
    require((parent / 'stat').read_bytes().split(b') ', 1)[1].split()[19] == before, 'SERIALIZER_IDENTITY_CHANGED')
    return dict(pid=int(parent.name), start_ticks=before.decode(), argv_sha256=digest(canonical(argv)),
        invocation=os.environ.get('INVOCATION_ID'))


def fresh_observations(scope):
    if isinstance(scope['observer'], dict) and 'protocol' in scope['observer']:
        from runtime14_preowner_delivery import wait_observations
        return wait_observations(scope)
    from credential_renewal import atomic
    observer = scope['observer']
    require(set(observer) == {'program', 'sha256', 'python'} and Path(observer['program']).is_absolute(), 'OBSERVER_SCOPE')
    require(digest(read_root_file(observer['program'])) == observer['sha256'], 'OBSERVER_SOURCE_CHANGED')
    argv = [observer['python'], '-E', '-s', '-B', observer['program']]
    try:
        result = subprocess.run(argv, input=canonical(scope), capture_output=True,
            timeout=max(0.1, scope['expires_at'] - time.time()))
        diagnostic = dict(exit=result.returncode, stderr=result.stderr[:4096].decode(errors='replace'),
            stderr_truncated=len(result.stderr) > 4096, stdout_sha256=digest(result.stdout))
    except subprocess.TimeoutExpired as error:
        diagnostic = dict(exit=None, cause='OBSERVER_TIMEOUT', stderr=(error.stderr or b'')[:4096].decode(errors='replace'))
        atomic(Path(scope['coordinator']) / ('preowner-observation-' + scope['operation'] + '.json'),
            canonical(dict(diagnostic, argv_sha256=digest(canonical(argv)), operation=scope['operation'])))
        raise ValueError('FRESH_OBSERVATION_UNKNOWN') from None
    atomic(Path(scope['coordinator']) / ('preowner-observation-' + scope['operation'] + '.json'),
        canonical(dict(diagnostic, argv_sha256=digest(canonical(argv)), operation=scope['operation'])))
    require(result.returncode == 0 and len(result.stdout) < 2_000_000, 'FRESH_OBSERVATION_UNKNOWN')
    return json.loads(result.stdout)


def confirmed_terminal(controller, scope, intent):
    from credential_renewal import parse, read_private
    require(intent['scope'] == scope, 'CLOSURE_SCOPE_MISMATCH')
    require(intent['schema'] == 1 and intent['purpose'] == PURPOSE, 'CLOSURE_INTENT_PURPOSE')
    check_scope(scope, controller, controller.nodes['RU'].node, intent['created_at'])
    original = intent['original']
    eligible(original, scope['operation'])
    require(digest(canonical(original)) == scope['transaction_sha256'], 'ORIGINAL_TRANSACTION_BINDING')
    terminal = dict(original, state='ABORTED', terminal_result='MARKED_PREOWNER_CLOSED_NO_PARTICIPANT_EFFECTS',
        operator_terminal_reason='EXPLICIT_PROVEN_PREOWNER_DATABASE_DRIFT',
        preowner_closure_sha256=digest(canonical(intent)))
    actual = parse(read_private(controller.root / 'transaction.json'))
    if 'preowner_reconciliation' in actual:
        reference = actual['preowner_reconciliation']
        require(set(reference) == {'name', 'sha256'} and re.fullmatch('preowner-reconcile-proof-[0-9a-f]{32}\\.json',
            reference['name']) is not None, 'RECONCILIATION_REFERENCE')
        raw = read_private(controller.root / reference['name'])
        decision = parse(raw)
        require(digest(raw) == reference['sha256'] and decision['action'] == 'A'
            and decision['original_intent_sha256'] == digest(canonical(intent))
            and decision['transaction_sha256'] == scope['transaction_sha256']
            and decision['result'] == 'PRE_EFFECT_ABSENCE_RECONFIRMED', 'RECONCILIATION_CHAIN')
        admission = decision['scope']
        decision_intent = parse(read_private(controller.root / ('preowner-reconcile-' + admission['nonce'] + '.json')))
        require(digest(canonical(decision_intent)) == decision['intent_sha256']
            and decision_intent == {key: value for key, value in decision.items()
                if key not in ('participants', 'intent_sha256', 'confirmed_at', 'result', 'wrapper')} | {'result': 'INTENT'},
            'RECONCILIATION_INTENT_CHAIN')
        check_scope(admission, controller, controller.nodes['RU'].node, decision['confirmed_at'])
        check_observations(dict(admission, participants=decision['participants']), decision['current'],
            original, decision['confirmed_at'])
        terminal['preowner_reconciliation'] = reference
    require(actual == terminal, 'TERMINAL_UNCONFIRMED')
    return terminal


def read_terminal(controller, scope):
    from credential_renewal import parse, read_private
    intent = parse(read_private(controller.root / ('preowner-closure-' + scope['operation'] + '.json')))
    terminal = confirmed_terminal(controller, scope, intent)
    receipt = parse(read_private(controller.root / 'last-receipt.json'))
    require(all(receipt.get(key) == terminal[key] for key in ('operation_id', 'state', 'first_cause',
        'before_sha256', 'terminal_result')), 'TERMINAL_RECEIPT_UNKNOWN')
    return dict(result='HISTORICAL_CLOSURE_CONFIRMED_NOT_CURRENT_ADMISSION',
                terminal_sha256=digest(canonical(terminal)))


def reconcile(controller, node, scope, original_intent_sha256, action, *, observe, environment,
              fault=lambda event: None):
    from credential_renewal import atomic, parse, read_private
    require(action in ('A', 'B', 'C'), 'RECONCILIATION_ACTION')
    require(node.role == 'RU' and controller.multiple and controller.validator.all_activated
        and controller.nodes['RU'].node is node, 'NATIVE_LOCAL_RU_REQUIRED')
    check_scope(scope, controller, node, controller.clock())
    environment(scope)
    with lock_boundary(controller, node, scope):
        marker = controller.root / 'transaction.json'
        raw = read_private(marker)
        require(digest(raw) == scope['transaction_sha256'], 'TRANSACTION_CHANGED')
        intent_raw = read_private(controller.root / ('preowner-closure-' + scope['operation'] + '.json'))
        require(digest(intent_raw) == original_intent_sha256, 'ORIGINAL_INTENT_CHANGED')
        original = parse(intent_raw)
        eligible(original['original'], scope['operation'])
        old_scope = original['scope']
        require(digest(canonical(original['original'])) == old_scope['transaction_sha256'], 'ORIGINAL_INTENT_CHAIN')
        for field in ('operation', 'sources', 'coordinator', 'node_state', 'controller_config_sha256'):
            require(scope[field] == old_scope[field], 'RECONCILIATION_SCOPE_CHANGED')
        require(scope['nonce'] != old_scope['nonce'] and scope['created_at'] >= original['created_at'], 'NEW_ADMISSION_REQUIRED')
        for role in SOURCES:
            for field in ('runtime', 'config_path', 'config_sha256', 'state', 'source'):
                require(scope['participants'][role].get(field) == old_scope['participants'][role].get(field),
                    'PARTICIPANT_BINDING_CHANGED')
        if action == 'A':
            require(raw == canonical(original['original']), 'RECONCILIATION_A_NOT_PRETERMINAL')
        else:
            confirmed_terminal(controller, old_scope, original)
            if action == 'B':
                receipt_path = controller.root / 'last-receipt.json'
                receipt = parse(read_private(receipt_path)) if receipt_path.exists() else {}
                terminal = parse(raw)
                require(not all(receipt.get(key) == terminal[key] for key in ('operation_id', 'state',
                    'first_cause', 'before_sha256', 'terminal_result')), 'RECEIPT_ALREADY_CONFIRMED_USE_C')
            if action == 'C':
                read_terminal(controller, old_scope)
        empty_state(node.state, scope['operation'])
        plan = controller.root / 'plan.json'
        require(not plan.exists() or parse(read_private(plan))['operation_id'] != scope['operation'], 'PREPARATION_PRESENT')
        previous, gateway, current, pending = controller.read(scope['operation'])
        require(previous == original['original']['previous']
            and gateway['secondary_snapshot'] == original['original']['previous_secondary'], 'PREDECESSOR_CHANGED')
        controller.check_admission(current)
        check_observations(scope, current, original['original'], controller.clock())
        decision_path = controller.root / ('preowner-reconcile-' + scope['nonce'] + '.json')
        require(not decision_path.exists(), 'RECONCILIATION_NO_REPLAY')
        decision = dict(schema=1, action=action, scope=scope, original_intent_sha256=original_intent_sha256,
            transaction_sha256=digest(raw), current=current, created_at=controller.clock(), result='INTENT')
        atomic(decision_path, canonical(decision))
        fault('reconciliation-intent')
        fresh = observe(scope)
        require(set(fresh) == {'NL', 'NL2'}, 'FRESH_PARTICIPANTS')
        empty_state(node.state, scope['operation'])
        fresh['RU'] = dict(scope['participants']['RU'], inspect=node.inspect(), observed_at=controller.clock(),
            entries=sorted(path.name for path in node.state.iterdir()), completed=None, archived=False)
        check_observations(dict(scope, participants=fresh), current, original['original'], controller.clock())
        wrapper = environment(scope)
        require(read_private(marker) == raw and read_private(controller.root /
            ('preowner-closure-' + scope['operation'] + '.json')) == intent_raw, 'TRANSACTION_OR_INTENT_CHANGED')
        check_scope(scope, controller, node, controller.clock())
        proof_path = controller.root / ('preowner-reconcile-proof-' + scope['nonce'] + '.json')
        require(not proof_path.exists(), 'RECONCILIATION_PROOF_EXISTS')
        proof = dict(decision, result='PRE_EFFECT_ABSENCE_RECONFIRMED', participants=fresh, wrapper=wrapper,
            intent_sha256=digest(canonical(decision)), confirmed_at=controller.clock())
        atomic(proof_path, canonical(proof))
        fault('reconciliation-proof')
        require(read_private(marker) == raw, 'TRANSACTION_CHANGED')
        check_scope(scope, controller, node, controller.clock())
        if action == 'A':
            terminal = dict(original['original'], state='ABORTED',
                terminal_result='MARKED_PREOWNER_CLOSED_NO_PARTICIPANT_EFFECTS',
                operator_terminal_reason='EXPLICIT_PROVEN_PREOWNER_DATABASE_DRIFT',
                preowner_closure_sha256=original_intent_sha256,
                preowner_reconciliation=dict(name=proof_path.name, sha256=digest(canonical(proof))))
            atomic(marker, canonical(terminal))
            fault('terminal')
        else:
            terminal = parse(raw)
        if action in ('A', 'B'):
            check_scope(scope, controller, node, controller.clock())
            require(controller.receipts(terminal), 'TERMINAL_RECEIPT_UNKNOWN')
            fault('receipt')
        read_terminal(controller, old_scope)
        return dict(result='RECONCILED_' + action, credential_effects=0,
            terminal_rewritten=action == 'A', receipt_written=action in ('A', 'B'),
            wrapper_restore='NOT_YET_CONFIRMED', renewal_hold='RETAINED_PENDING_WRAPPER_READBACK')


def restore_directory(controller, node, scope, original_intent_sha256):
    from credential_renewal import atomic, parse, read_private
    check_scope(scope, controller, node, controller.clock())
    with lock_boundary(controller, node, scope):
        raw = read_private(controller.root / ('preowner-closure-' + scope['operation'] + '.json'))
        require(digest(raw) == original_intent_sha256, 'ORIGINAL_INTENT_CHANGED')
        original_intent = parse(raw)
        original_scope = original_intent['scope']
        terminal = read_terminal(controller, original_scope)
        require(terminal['terminal_sha256'] == scope['transaction_sha256'], 'TERMINAL_CHANGED')
        proof_raw = read_private(controller.root / ('preowner-reconcile-proof-' + scope['nonce'] + '.json'))
        proof = parse(proof_raw)
        require(proof['action'] == 'C' and proof['scope'] == scope
            and proof['original_intent_sha256'] == original_intent_sha256
            and proof['result'] == 'PRE_EFFECT_ABSENCE_RECONFIRMED', 'CLEANUP_PROOF')
        empty_state(node.state, scope['operation'])
        renewal = subprocess.run(['/usr/bin/systemctl', 'show', scope['renewal_hold']['unit'],
            '--property=ActiveState', '--value'], capture_output=True, timeout=5, check=True)
        require(renewal.stdout.strip() == b'inactive', 'RENEWAL_HOLD_LOST')
        wrapper_unit = scope['observer']['cleanup_unit']
        require(re.fullmatch('fc-preowner-[a-zA-Z0-9-]+\\.service', wrapper_unit) is not None, 'CLEANUP_UNIT')
        result = subprocess.run(['/usr/bin/systemctl', 'show', wrapper_unit,
            '--property=ActiveState,SubState,MainPID,ExecMainStatus,InvocationID,ControlGroup'],
            capture_output=True, timeout=5, check=True)
        actual = dict(line.split('=', 1) for line in result.stdout.decode().splitlines())
        require((actual['ActiveState'], actual['SubState']) == ('active', 'exited') and actual['MainPID'] == '0'
            and actual['ExecMainStatus'] == '0' and actual['InvocationID'] == proof['wrapper']['invocation'],
            'WRAPPER_EXIT_UNCONFIRMED')
        group = Path('/sys/fs/cgroup') / actual['ControlGroup'].lstrip('/') if actual['ControlGroup'] else None
        require(group is None or not group.exists() or all(not path.read_text().strip()
            for path in group.rglob('cgroup.procs')), 'WRAPPER_WORKER_PRESENT')
        hold = original_scope['renewal_hold']
        hold_raw = read_root_file(hold['intent_path'], 0o600)
        require(digest(hold_raw) == hold['intent_sha256'], 'ORIGINAL_HOLD_CHANGED')
        directory = json.loads(hold_raw)['directory']
        require(directory['unit'] == 'family-connect-restricted-directory-sync.timer'
            and directory['prestate']['ActiveState'] == 'active', 'OWN_DIRECTORY_HOLD_REQUIRED')
        require(digest(read_root_file(directory['definition'])) == directory['definition_sha256'], 'TIMER_DEFINITION_CHANGED')
        before = subprocess.run(['/usr/bin/systemctl', 'show', directory['unit'], '--property=ActiveState,UnitFileState'],
            capture_output=True, timeout=5, check=True)
        state = dict(line.split('=', 1) for line in before.stdout.decode().splitlines())
        require(state['UnitFileState'] == directory['prestate']['UnitFileState']
            and state['ActiveState'] in ('active', 'inactive'), 'TIMER_PRESTATE_CHANGED')
        path = controller.root / ('preowner-restore-' + scope['nonce'] + '.json')
        require(not path.exists(), 'RESTORE_INTENT_EXISTS_READBACK_ONLY')
        check_scope(scope, controller, node, controller.clock())
        atomic(path, canonical(dict(scope_sha256=digest(canonical(scope)), proof_sha256=digest(proof_raw),
            original_intent_sha256=original_intent_sha256, before=state, directory=directory)))
        if state['ActiveState'] == 'inactive':
            check_scope(scope, controller, node, controller.clock())
            subprocess.run(['/usr/bin/systemctl', 'start', directory['unit']], timeout=5, check=True)
        after = subprocess.run(['/usr/bin/systemctl', 'show', directory['unit'], '--property=ActiveState,UnitFileState'],
            capture_output=True, timeout=5, check=True)
        final = dict(line.split('=', 1) for line in after.stdout.decode().splitlines())
        require(final == dict(ActiveState='active', UnitFileState=directory['prestate']['UnitFileState']), 'RESTORE_UNKNOWN')
        receipt = dict(result='OWN_DIRECTORY_RESTORED', before=state, after=final, credential_effects=0,
            terminal_sha256=terminal['terminal_sha256'], intent_sha256=digest(read_private(path)))
        atomic(controller.root / ('preowner-restore-receipt-' + scope['nonce'] + '.json'), canonical(receipt))
        cleaned = []
        for owned in (original_intent['wrapper'], proof['wrapper']):
            require(isinstance(owned, dict) and owned.get('unit') and owned.get('invocation'), 'OWN_WRAPPER_PROOF_MISSING')
            name = owned['unit']
            stop = subprocess.run(['/usr/bin/systemctl', 'show', name, '--all',
                '--property=MainPID,InvocationID,ControlGroup,ActiveState,SubState,ExecMainStatus,ExecMainCode,LoadState'],
                capture_output=True, timeout=5, check=True)
            properties = dict(line.split('=', 1) for line in stop.stdout.decode().splitlines())
            require(properties['MainPID'] == '0'
                and properties['InvocationID'] == owned['invocation'], 'OWN_WRAPPER_CHANGED')
            address = subprocess.run(['/usr/bin/busctl', '--json=short', 'call', 'org.freedesktop.systemd1',
                '/org/freedesktop/systemd1', 'org.freedesktop.systemd1.Manager', 'GetUnit', 's', name],
                capture_output=True, timeout=5, check=True)
            address = json.loads(address.stdout)
            require(address['type'] == 'o' and len(address['data']) == 1, 'WRAPPER_DBUS_IDENTITY')
            for property_name in ('ExecStop', 'ExecStopPost'):
                property_value = subprocess.run(['/usr/bin/busctl', '--json=short', 'get-property',
                    'org.freedesktop.systemd1', address['data'][0], 'org.freedesktop.systemd1.Service', property_name],
                    capture_output=True, timeout=5, check=True)
                require(json.loads(property_value.stdout) == {'type': 'a(sasbttttuii)', 'data': []}, 'WRAPPER_STOP_COMMAND_CHANGED')
            group = Path('/sys/fs/cgroup') / properties['ControlGroup'].lstrip('/') if properties['ControlGroup'] else None
            require(group is None or not group.exists() or all(not path.read_text().strip()
                for path in group.rglob('cgroup.procs')), 'OWN_WRAPPER_WORKER_PRESENT')
            check_scope(scope, controller, node, controller.clock())
            cleanup_intent = controller.root / ('preowner-wrapper-cleanup-' + scope['nonce'] + '-' + digest(name.encode())[:16] + '.json')
            require(not cleanup_intent.exists(), 'CLEANUP_INTENT_EXISTS_READBACK_ONLY')
            atomic(cleanup_intent, canonical(dict(unit=name, before=properties, owned=owned,
                proof_sha256=digest(proof_raw), scope_sha256=digest(canonical(scope)))))
            subprocess.run(['/usr/bin/systemctl', 'stop', name], timeout=5, check=True)
            if properties['ActiveState'] == 'failed':
                check_scope(scope, controller, node, controller.clock())
                subprocess.run(['/usr/bin/systemctl', 'reset-failed', name], timeout=5, check=True)
            stopped = subprocess.run(['/usr/bin/systemctl', 'show', name, '--property=ActiveState,MainPID'],
                capture_output=True, timeout=5, check=True)
            require(dict(line.split('=', 1) for line in stopped.stdout.decode().splitlines()) == dict(ActiveState='inactive', MainPID='0'),
                'WRAPPER_CLEANUP_UNKNOWN')
            cleaned.append(dict(unit=name, invocation=owned['invocation']))
        atomic(controller.root / ('preowner-cleanup-receipt-' + scope['nonce'] + '.json'),
            canonical(dict(wrappers=cleaned, result='OWN_WRAPPERS_STOPPED',
                restore_receipt_sha256=digest(canonical(receipt)))))
        return receipt


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True, type=Path)
    parser.add_argument('--config', required=True, type=Path)
    parser.add_argument('--scope', required=True, type=Path)
    parser.add_argument('--scope-sha256', required=True)
    parser.add_argument('--read-terminal', action='store_true')
    parser.add_argument('--reconcile', choices=['A', 'B', 'C'])
    parser.add_argument('--original-intent-sha256')
    parser.add_argument('--restore-directory', action='store_true')
    args = parser.parse_args()
    raw = read_root_file(args.scope, 0o600)
    require(digest(raw) == args.scope_sha256, 'SCOPE_HASH')
    scope = json.loads(raw)
    if not args.read_terminal:
        from runtime14_preowner_delivery import PROTOCOL
        require(isinstance(scope['observer'], dict) and scope['observer'].get('protocol') == PROTOCOL,
            'QUALIFIED_OPERATOR_DELIVERY_REQUIRED')
        require(scope['observer']['recovery_sha256'] == digest(read_root_file(__file__)), 'RECOVERY_SOURCE_BINDING')
    config_raw = read_root_file(args.config, 0o600)
    require(digest(config_raw) == scope['controller_config_sha256'], 'CONTROLLER_BINDING')
    config = json.loads(config_raw)
    verify_controller(config_raw, config_raw, config['node_config'], {'NL1': BASELINE, 'NL2': BASELINE})
    node_raw = read_root_file(config['node_config'], 0o600)
    verify_closure('RU', args.runtime, config['node_config'], node_raw, json.loads(node_raw)['api_archive'])
    require(digest(node_raw) == scope['participants']['RU']['config_sha256'], 'NODE_CONFIG_BINDING')
    sys.path.insert(0, str(args.runtime))
    from node import construct
    from runtime_controller import LocalNode
    from production_controller import ProductionController
    from production_transport import SshNode
    for name in MODULES:
        import importlib
        loaded = importlib.import_module(name[:-3])
        require(Path(loaded.__file__).resolve() == args.runtime / name, 'IMPORT_ORIGIN')
    node, source = construct(Path(config['node_config']))
    nodes = {'RU': LocalNode(node, source), 'NL': SshNode('NL', BASELINE, forced=config['ssh']),
        'NL2': SshNode('NL', BASELINE, forced=config['secondary']['ssh'])}
    controller = ProductionController(Path(config['coordinator_state']), nodes, node.validator)
    if not args.read_terminal and not args.restore_directory:
        serializer_parent()
    require(sum((args.read_terminal, bool(args.reconcile), args.restore_directory)) <= 1, 'EXCLUSIVE_ACTION_REQUIRED')
    if args.restore_directory:
        result = restore_directory(controller, node, scope, args.original_intent_sha256)
    elif args.reconcile:
        from runtime14_preowner_delivery import wait_observations
        require(args.original_intent_sha256 is not None, 'ORIGINAL_INTENT_REQUIRED')
        result = reconcile(controller, node, scope, args.original_intent_sha256, args.reconcile,
            observe=lambda current: wait_observations(current, 'reconcile-' + args.reconcile), environment=live_environment)
    else:
        result = read_terminal(controller, scope) if args.read_terminal else close_preowner(controller, node, scope,
            observe=fresh_observations, environment=live_environment)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
